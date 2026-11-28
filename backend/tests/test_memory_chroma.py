"""ChromaDB store (MEMORY_STORE=chroma). Skipped when chromadb is not installed."""
import json
import uuid

import pytest

chromadb = pytest.importorskip("chromadb")

from app.memory import ChromaFingerprintStore, derive_fingerprint, empty_fingerprint, get_fingerprint, record_event  # noqa: E402
from app.memory.service import InMemoryEventLog  # noqa: E402

from .test_memory import ev, get_dish  # noqa: E402

@pytest.fixture
def chroma():
    return ChromaFingerprintStore(chromadb.EphemeralClient(), collection=f"t_{uuid.uuid4().hex[:8]}")


def test_chroma_roundtrip_keyed_by_customer(chroma):
    fp = derive_fingerprint([ev("consumed", "bir")], get_dish)
    assert chroma.get("u1") is None
    chroma.put("u1", fp)
    assert chroma.get("u1") == json.loads(json.dumps(fp))
    assert chroma.get("u2") is None


def test_chroma_put_replaces_not_duplicates(chroma):
    chroma.put("u1", derive_fingerprint([ev("consumed", "bir")], get_dish))
    chroma.put("u1", derive_fingerprint([ev("consumed", "gul")], get_dish))
    assert chroma.get("u1")["topCuisine"] == "Desserts"
    assert chroma._c.count() == 1


def test_chroma_accepts_an_all_zero_vector(chroma):
    chroma.put("u1", empty_fingerprint())
    assert chroma.get("u1") == empty_fingerprint()


def test_chroma_delete(chroma):
    chroma.put("u1", empty_fingerprint())
    chroma.delete("u1")
    assert chroma.get("u1") is None


def test_fingerprint_survives_a_new_session(tmp_path):
    path = str(tmp_path / "chroma")
    a = ChromaFingerprintStore.persistent(path)
    record_event("u1", ev("consumed", "bir"), InMemoryEventLog(), a, get_dish)
    b = ChromaFingerprintStore.persistent(path)  # a fresh store object, as after a restart (FR-MEM-05)
    assert get_fingerprint("u1", b)["topCuisine"] == "Pakistani Food"
