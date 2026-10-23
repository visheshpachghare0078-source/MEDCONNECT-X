"""Conservative natural-language aliases for verified-doctor discovery.

This maps explicit specialty phrases to directory labels. It does not parse
symptoms, infer medical needs, or recommend a provider.
"""

from __future__ import annotations

import re


_FILLER_WORDS = {
    "a",
    "an",
    "area",
    "find",
    "for",
    "i",
    "in",
    "am",
    "looking",
    "me",
    "need",
    "near",
    "please",
    "the",
    "to",
    "want",
    "doctor",
    "doctors",
    "physician",
    "physicians",
    "specialist",
    "specialists",
}

_SPECIALTY_ALIASES = {
    "cardiology": {
        "cardiology",
        "cardiologist",
        "cardiac",
        "heart",
        "heart care",
    },
    "dermatology": {
        "dermatology",
        "dermatologist",
        "skin",
        "skin care",
    },
    "pediatrics": {
        "pediatrics",
        "pediatric",
        "pediatrician",
        "paediatrics",
        "paediatrician",
        "children",
        "child",
        "child care",
    },
    "ophthalmology": {
        "ophthalmology",
        "ophthalmologist",
        "eye",
        "eye care",
    },
    "orthopedics": {
        "orthopedics",
        "orthopaedics",
        "orthopedic",
        "orthopaedic",
        "bone",
        "joint",
    },
    "neurology": {
        "neurology",
        "neurologist",
        "brain and nerve",
    },
    "dentistry": {
        "dentistry",
        "dentist",
        "dental",
        "teeth",
    },
    "gynecology": {
        "gynecology",
        "gynaecology",
        "gynecologist",
        "gynaecologist",
        "women s health",
    },
    "psychiatry": {
        "psychiatry",
        "psychiatrist",
    },
    "family medicine": {
        "family medicine",
        "family doctor",
        "family",
        "primary care",
        "general practitioner",
        "gp",
    },
}


def specialty_from_natural_language(query: str | None) -> str | None:
    """Return a specialty only when the entire query clearly names one.

    Unknown or mixed queries return ``None`` and continue through the existing
    doctor-name search behavior.
    """
    if not query:
        return None

    normalized = re.sub(r"[^a-z0-9\s]", " ", query.casefold())
    tokens = [token for token in normalized.split() if token not in _FILLER_WORDS]
    candidate = " ".join(tokens).strip()
    if not candidate:
        return None

    for specialty, aliases in _SPECIALTY_ALIASES.items():
        if candidate in aliases:
            return specialty
    return None
