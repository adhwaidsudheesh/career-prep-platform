from __future__ import annotations

import uuid
from dataclasses import dataclass
from app.core.config import Settings
from app.services.embedding_service import cosine_similarity


@dataclass
class VectorRecord:
    id: str
    text: str
    embedding: list[float]
    metadata: dict


class VectorStore:
    """Lightweight in-memory vector store (ChromaDB removed to stay low-memory)."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._memory: dict[str, list[VectorRecord]] = {}

    def upsert(
        self,
        collection: str,
        texts: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict],
    ) -> list[str]:
        ids = [str(uuid.uuid4()) for _ in texts]
        records = [
            VectorRecord(id=item_id, text=text, embedding=embedding, metadata=metadata)
            for item_id, text, embedding, metadata in zip(ids, texts, embeddings, metadatas)
        ]
        self._memory.setdefault(collection, []).extend(records)
        return ids

    def query(
        self,
        collection: str,
        query_embedding: list[float],
        n_results: int = 5,
        where: dict | None = None,
    ) -> list[dict]:
        records = self._memory.get(collection, [])
        if where:
            records = [
                record for record in records
                if all(record.metadata.get(k) == v for k, v in where.items())
            ]
        ranked = sorted(
            records,
            key=lambda record: cosine_similarity(query_embedding, record.embedding),
            reverse=True,
        )
        return [
            {
                "text": record.text,
                "metadata": record.metadata,
                "similarity": cosine_similarity(query_embedding, record.embedding),
            }
            for record in ranked[:n_results]
        ]
