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
        after_doctor_id: str | None = None,
    ) -> list[DoctorDirectoryItem]:
        if not doctors:
            return []

        query = (name_query or "").strip()
        if not query:
            ranked = sorted(
                doctors,
                key=lambda doctor: (doctor.name.casefold(), doctor.doctor_id),
            )
            return DoctorDiscoveryRanker._page(
                ranked, limit=limit, after_doctor_id=after_doctor_id
            )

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
        return DoctorDiscoveryRanker._page(
            [doctor for _, doctor in ranked],
            limit=limit,
            after_doctor_id=after_doctor_id,
        )

    @staticmethod
    def _page(
        doctors: Sequence[DoctorDirectoryItem],
        *,
        limit: int,
        after_doctor_id: str | None,
    ) -> list[DoctorDirectoryItem]:
        start = 0
        if after_doctor_id is not None:
            cursor_index = next(
                (
                    index
                    for index, doctor in enumerate(doctors)
                    if doctor.doctor_id == after_doctor_id
                ),
                None,
            )
            if cursor_index is None:
                return []
            start = cursor_index + 1
        return list(doctors[start : start + limit])
