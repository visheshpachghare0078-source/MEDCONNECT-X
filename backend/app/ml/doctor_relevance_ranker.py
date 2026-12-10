"""Experimental TF-IDF/logistic relevance ranking for verified doctor profiles.

This demo model is trained on synthetic query/profile pairs. It uses only the
patient's search text and public, verified profile fields; its scores are not
calibrated and do not represent clinical suitability.
"""

from __future__ import annotations

from functools import lru_cache
import re
from collections.abc import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.schemas.verification import DoctorDirectoryItem


_TRAINING_PAIRS: tuple[tuple[str, str, int], ...] = (
    ("heart doctor", "cardiology heart specialist", 1),
    ("heart doctor", "dermatology skin specialist", 0),
    ("cardiologist", "cardiology heart specialist", 1),
    ("cardiologist", "pediatrics children specialist", 0),
    ("skin doctor", "dermatology skin specialist", 1),
    ("skin doctor", "neurology brain specialist", 0),
    ("dermatologist", "dermatology skin specialist", 1),
    ("dermatologist", "orthopedics bone joint specialist", 0),
    ("child doctor", "pediatrics children specialist", 1),
    ("child doctor", "cardiology heart specialist", 0),
    ("pediatrician", "pediatrics children specialist", 1),
    ("pediatrician", "gynecology women's health specialist", 0),
    ("brain doctor", "neurology brain specialist", 1),
    ("brain doctor", "dermatology skin specialist", 0),
    ("neurologist", "neurology brain specialist", 1),
    ("neurologist", "cardiology heart specialist", 0),
    ("bone doctor", "orthopedics bone joint specialist", 1),
    ("bone doctor", "pediatrics children specialist", 0),
    ("orthopedic doctor", "orthopedics bone joint specialist", 1),
    ("orthopedic doctor", "neurology brain specialist", 0),
    ("women's health doctor", "gynecology women's health specialist", 1),
    ("women's health doctor", "cardiology heart specialist", 0),
    ("gynecologist", "gynecology women's health specialist", 1),
    ("gynecologist", "dermatology skin specialist", 0),
)


def _pair_text(query: str, profile: str) -> str:
    query_terms = re.findall(r"[\w']+", query.casefold())
    profile_terms = re.findall(r"[\w']+", profile.casefold())
    interactions = [f"pair_{q}_{p}" for q in query_terms for p in profile_terms]
    return f"query {query.casefold()} profile {profile.casefold()} {' '.join(interactions)}"


@lru_cache(maxsize=1)
def _model() -> Pipeline:
    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)),
        ]
    )
    texts = [_pair_text(query, profile) for query, profile, _ in _TRAINING_PAIRS]
    labels = [label for _, _, label in _TRAINING_PAIRS]
    return model.fit(texts, labels)


class DoctorRelevanceRanker:
    """Order verified directory entries by lexical query/profile relevance."""

    MODEL_VERSION = "doctor-relevance-tfidf-logreg-synthetic-v1"

    @staticmethod
    def rank(
        doctors: Sequence[DoctorDirectoryItem], *, query: str
    ) -> list[DoctorDirectoryItem]:
        if not doctors or not query.strip():
            return list(doctors)
        model = _model()
        profiles = [
            _pair_text(query, " ".join(part for part in (doctor.specialty, doctor.bio or "") if part))
            for doctor in doctors
        ]
        scores = model.predict_proba(profiles)[:, 1]
        return [
            doctor
            for _, _, doctor in sorted(
                (
                    (float(score), doctor.name.casefold(), doctor)
                    for score, doctor in zip(scores, doctors, strict=True)
                ),
                key=lambda item: (-item[0], item[1], item[2].doctor_id),
            )
        ]
