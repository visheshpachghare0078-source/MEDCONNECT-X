"""Reviewed, non-clinical MEDCONNECT X help content for the care navigator."""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import sqrt

from app.ml.care_navigator_intent_classifier import (
    CareNavigatorIntentClassifier,
    OUT_OF_SCOPE_INTENT,
)


@dataclass(frozen=True)
class CareGuide:
    key: str
    title: str
    content: str
    keywords: frozenset[str]
    action_tab: str | None = None
    action_label: str | None = None


CARE_GUIDES = (
    CareGuide(
        key="find_care",
        title="Find a doctor",
        content=(
            "Open Find care to search for a doctor by name or specialty. Open a doctor "
            "profile to review the listed details, then send a connection request if you "
            "want to connect. The doctor appears in Connected after accepting."
        ),
        keywords=frozenset(
            {
                "find", "care", "doctor", "doctors", "search", "specialty",
                "speciality", "profile", "connect", "connection", "verified",
            }
        ),
        action_tab="find_care",
        action_label="Open Find care",
    ),
    CareGuide(
        key="requests",
        title="Connection and support requests",
        content=(
            "Open Requests to see connection requests and the status of submitted support "
            "requests. To ask for help with an app workflow, choose Sort a support request, "
            "select the best category, and submit it for the care team to review."
        ),
        keywords=frozenset(
            {
                "request", "requests", "status", "support", "help", "connection",
                "connect", "accepted", "pending", "submit", "category", "team",
            }
        ),
        action_tab="requests",
        action_label="Open Requests",
    ),
    CareGuide(
        key="account_help",
        title="Account or access help",
        content=(
            "For account-access or app-permission help, open Requests, choose Sort a "
            "support request, select Account or doctor-connection help, and submit it "
            "for the care team to review. Do not share your password or sign-in code."
        ),
        keywords=frozenset(
            {
                "account", "login", "logins", "signin", "sign", "password", "access",
                "permission", "error", "trouble", "locked",
            }
        ),
        action_tab="requests",
        action_label="Open Requests",
    ),
    CareGuide(
        key="appointments",
        title="Book or manage an appointment",
        content=(
            "To request an appointment, open Connected and use the calendar button on an "
            "accepted doctor's card to choose an available time. Open Visits to see "
            "appointment requests and confirmed visits. Available actions can include "
            "requesting a new time or cancelling, depending on the appointment status."
        ),
        keywords=frozenset(
            {
                "appointment", "appointments", "visit", "visits", "book", "booking",
                "schedule", "reschedule", "cancel", "calendar", "time", "meeting",
            }
        ),
        action_tab="visits",
        action_label="Open Visits",
    ),
    CareGuide(
        key="doctor_chat",
        title="Message a connected doctor",
        content=(
            "Open Connected and tap the message icon on an accepted doctor's card to "
            "start or continue a conversation with that doctor. This is the "
            "doctor-patient chat, not the AI Care Navigator."
        ),
        keywords=frozenset(
            {
                "message", "messages", "chat", "doctor", "connected", "connection",
                "talk", "contact",
            }
        ),
        action_tab="connected",
        action_label="Open Connected",
    ),
    CareGuide(
        key="records",
        title="Health records and documents",
        content=(
            "Open Records to view your health records, add a record, or use the lab "
            "report OCR scanner to read structured values from a report image. The "
            "app's record and document controls determine what can be shared with a "
            "connected doctor. Do not send medical details or document contents in "
            "this assistant chat."
        ),
        keywords=frozenset(
            {
                "record", "records", "document", "documents", "file", "files", "upload",
                "share", "sharing", "lab", "report", "prescription", "ocr", "scan",
                "scanner", "camera", "image", "photo",
            }
        ),
        action_tab="records",
        action_label="Open Records",
    ),
    CareGuide(
        key="privacy",
        title="Privacy requests",
        content=(
            "Open Privacy to view the available privacy request options and submit a "
            "request about your account data. The status of your submitted request is "
            "shown in the Privacy section."
        ),
        keywords=frozenset(
            {
                "privacy", "private", "data", "export", "delete", "deletion", "erase",
                "account", "information", "request",
            }
        ),
        action_tab="privacy",
        action_label="Open Privacy",
    ),
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_EMAIL_PATTERN = re.compile(
    r"(?<![\w.+-])[\w.!#$%&'*+/=?^`{|}~-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])",
    re.IGNORECASE,
)
_PHONE_PATTERN = re.compile(r"(?<![A-Za-z0-9])\+?\d[\d\s().-]{5,}\d(?![A-Za-z0-9])")
_STOP_WORDS = frozenset(
    {
        "a", "about", "an", "and", "are", "can", "do", "for", "from", "get",
        "how", "i", "in", "is", "it", "me", "my", "of", "on", "please", "the",
        "to", "what", "where", "with", "would", "you", "your",
    }
)
_CLINICAL_TERMS = frozenset(
    {
        "ache", "allergy", "allergies", "blood", "breath", "breathing", "chest",
        "asthma", "cancer", "cold", "condition", "cough", "diabetes", "diagnose",
        "diagnosis", "diarrhea", "diarrhoea", "disease", "dizzy", "dosage", "dose",
        "drug", "fever", "headache", "ill", "illness", "injury", "medicine",
        "medication", "nausea",
        "pain", "prescribe", "rash", "sick", "symptom", "symptoms",
        "treat", "treatment", "vomit",
    }
)


def is_clinical_request(text: str) -> bool:
    """Conservatively keep symptom, diagnosis, and treatment questions out of chat."""
    tokens = set(_TOKEN_PATTERN.findall(text.lower()))
    return bool(tokens & _CLINICAL_TERMS)


def redact_contact_details(text: str) -> str:
    """Remove recognizable email and phone-like strings before external LLM use."""
    without_emails = _EMAIL_PATTERN.sub("[email removed]", text)

    def redact_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "[phone number removed]" if 8 <= len(digits) <= 15 else match.group(0)

    return _PHONE_PATTERN.sub(redact_phone, without_emails)


def retrieve_care_guides(
    query: str,
    *,
    limit: int = 2,
    use_intent_model: bool = False,
) -> list[CareGuide]:
    """Select a reviewed help article with ML, falling back to lexical retrieval."""
    if use_intent_model:
        prediction = CareNavigatorIntentClassifier.classify(query)
        if prediction["intent"] == OUT_OF_SCOPE_INTENT:
            return []
        predicted_intent = prediction["intent"]
        if predicted_intent:
            guide = next((item for item in CARE_GUIDES if item.key == predicted_intent), None)
            if guide is not None:
                return [guide]

    # Keep the established guide matching as the rollback and low-margin path.
    terms = set(_TOKEN_PATTERN.findall(query.lower())) - _STOP_WORDS
    if not terms:
        return []

    ranked: list[tuple[float, CareGuide]] = []
    for guide in CARE_GUIDES:
        article_terms = set(
            _TOKEN_PATTERN.findall(f"{guide.title} {guide.content}".lower())
        ) - _STOP_WORDS
        searchable = guide.keywords | article_terms
        matches = terms & searchable
        if not matches:
            continue
        score = len(matches) / sqrt(len(terms) * len(searchable))
        ranked.append((score, guide))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return [guide for score, guide in ranked[:limit] if score >= 0.04]
