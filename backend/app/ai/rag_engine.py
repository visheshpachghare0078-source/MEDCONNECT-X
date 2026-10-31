"""Fast, light-footprint RAG engine utilizing ChromaDB and local sentence embeddings."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class MedicalRAGEngine:
    """Document chunking, vector indexing, and isolated semantic retrieval."""

    def __init__(self, persist_directory: str = "/Users/vishesh/Projects/MEDCONNECT-X/backend/data/chroma_db"):
        self.persist_directory = persist_directory
        self._client = None
        self._collection = None

    def _init_db(self):
        if self._client is not None:
            return
        try:
            import chromadb
            from chromadb.config import Settings

            self._client = chromadb.Client(Settings(persist_directory=self.persist_directory, is_persistent=True))
            self._collection = self._client.get_or_create_collection(
                name="clinical_knowledge_base",
                metadata={"description": "Validated clinical guidelines and isolated patient notes"}
            )
        except Exception as exc:
            logger.error("Failed to initialize ChromaDB RAG vector store: %s", exc)

    def ingest_document(
        self,
        doc_id: str,
        text: str,
        metadata: dict[str, Any],
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ) -> int:
        """Split text into overlapping passages and index with tenant/patient metadata filters."""
        self._init_db()
        if self._collection is None:
            return 0

        chunks: list[str] = []
        chunk_ids: list[str] = []
        metadatas: list[dict[str, Any]] = []

        start = 0
        idx = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
                chunk_ids.append(f"{doc_id}_chunk_{idx}")
                metadatas.append({**metadata, "doc_id": doc_id, "chunk_index": idx})
                idx += 1
            start += chunk_size - chunk_overlap

        if chunks:
            self._collection.upsert(
                ids=chunk_ids,
                documents=chunks,
                metadatas=metadatas,
            )
        return len(chunks)

    def search(
        self,
        query: str,
        patient_id: str | None = None,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant context with strict patient data isolation filters."""
        self._init_db()
        if self._collection is None:
            return []

        # Enforce metadata filtering: retrieve either public guidelines or current patient's private records
        where_filter: dict[str, Any] = {}
        if patient_id:
            where_filter = {
                "$or": [
                    {"is_public_guideline": True},
                    {"patient_id": patient_id},
                ]
            }
        else:
            where_filter = {"is_public_guideline": True}

        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=top_k,
                where=where_filter,
            )
            hits: list[dict[str, Any]] = []
            if results and results.get("documents"):
                docs = results["documents"][0]
                metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)
                distances = results["distances"][0] if results.get("distances") else [0.0] * len(docs)
                for doc, meta, dist in zip(docs, metas, distances, strict=False):
                    hits.append({
                        "content": doc,
                        "metadata": meta,
                        "relevance_distance": dist,
                    })
            return hits
        except Exception as exc:
            logger.error("RAG query failed: %s", exc)
            return []
