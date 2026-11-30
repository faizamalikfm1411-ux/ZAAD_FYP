"""Persistent taste memory keyed to the authenticated customer (FR-MEM-05). ChromaDB is the proposed vector store.

One record per customer: the taste vector as the embedding (supplied explicitly, so ChromaDB never downloads an
embedding model) and the full fingerprint as the document. The event log itself is not kept here."""
from __future__ import annotations

import json
from typing import Any, Protocol

from .fingerprint import VECTOR_DIM, to_vector

COLLECTION = "taste_fingerprints"


class FingerprintStore(Protocol):
    def get(self, user_id: str) -> dict[str, Any] | None: ...
    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None: ...
    def delete(self, user_id: str) -> None: ...


class InMemoryFingerprintStore:
    def __init__(self):
        self._d: dict[str, dict] = {}

    def get(self, user_id):
        fp = self._d.get(user_id)
        return None if fp is None else json.loads(json.dumps(fp))

    def put(self, user_id, fingerprint):
        self._d[user_id] = json.loads(json.dumps(fingerprint))

    def delete(self, user_id):
        self._d.pop(user_id, None)


class ChromaFingerprintStore:
    def __init__(self, client, collection: str = COLLECTION):
        # l2 space: a taste vector can be all zeros (no positive events yet), which cosine cannot handle
        self._c = client.get_or_create_collection(collection, metadata={"hnsw:space": "l2"})

    @classmethod
    def persistent(cls, path: str) -> "ChromaFingerprintStore":
        import chromadb
        from chromadb.config import Settings
        return cls(chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False)))

    def get(self, user_id):
        r = self._c.get(ids=[user_id], include=["documents"])
        docs = r.get("documents") or []
        return json.loads(docs[0]) if docs else None

    def put(self, user_id, fingerprint):
        vec = to_vector(fingerprint)
        assert len(vec) == VECTOR_DIM
        self._c.upsert(ids=[user_id], embeddings=[vec], documents=[json.dumps(fingerprint, sort_keys=True)],
                       metadatas=[{"customerId": user_id, "version": int(fingerprint.get("version", 1))}])

    def delete(self, user_id):
        self._c.delete(ids=[user_id])


def default_store() -> "ChromaFingerprintStore":
    """The deployed store: ChromaDB on disk at CHROMA_PATH (default ./chroma_data)."""
    from app.config import settings
    return ChromaFingerprintStore.persistent(settings.chroma_path or "./chroma_data")
