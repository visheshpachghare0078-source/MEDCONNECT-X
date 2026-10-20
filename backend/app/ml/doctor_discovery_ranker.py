"""Character n-gram retrieval for explicit doctor-name searches.

This ranks verified directory entries by name similarity. It does not infer a
specialty from symptoms or make clinical recommendations.
"""

from __future__ import annotations

from collections.abc import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas.verification import DoctorDirectoryItem


class DoctorDiscoveryRanker:
    """Rank verified doctors for a patient-entered doctor-name query."""

    # Conservative development cutoff. Recalibrate with an approved, reviewed
    # relevance set before relying on this threshold beyond the pilot.
    MIN_SIMILARITY = 0.15

    @staticmethod
    def rank(
        doctors: Sequence[DoctorDirectoryItem],
        *,
        name_query: str | None,
        limit: int,
    ) -> list[DoctorDirectoryItem]:
        if not doctors:
            return []

        query = (name_query or "").strip()
        if not query:
            return sorted(
                doctors,
                key=lambda doctor: (doctor.name.casefold(), doctor.doctor_id),
            )[:limit]

        # Character n-grams tolerate small spelling differences while keeping
        # matching lexical and limited to the name the user explicitly entered.
        vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 5),
            lowercase=True,
            strip_accents="unicode",
        )
        names = [doctor.name for doctor in doctors]
        try:
            name_vectors = vectorizer.fit_transform(names)
            query_vector = vectorizer.transform([query])
        except ValueError:
            return []

        if query_vector.nnz == 0:
            return []

        scores = cosine_similarity(query_vector, name_vectors).ravel()
        ranked = [
            (float(score), doctor)
            for score, doctor in zip(scores, doctors, strict=True)
            if score >= DoctorDiscoveryRanker.MIN_SIMILARITY
        ]
        ranked.sort(
            key=lambda item: (
                -item[0],
                item[1].name.casefold(),
                item[1].doctor_id,
            )
        )
        return [doctor for _, doctor in ranked[:limit]]
