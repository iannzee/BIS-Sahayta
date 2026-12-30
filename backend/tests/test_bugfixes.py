"""Regression tests for production-readiness bug fixes."""
import asyncio
import time
from unittest.mock import MagicMock

import fitz
import pytest

from app.routers import chat as chat_mod
from app.services.cache_service import _InMemoryCache
from app.services.llm_service import LLMRouter
from app.services.ocr_service import OCRProvider, OCRService
from app.services.rag_service import _VectorStore


def test_demo_registry_uses_word_boundaries():
    reply, sources, _ = chat_mod._demo_registry_answer("How do I destroy old stock?")
    assert reply is None
    assert sources == []

    reply2, sources2, _ = chat_mod._demo_registry_answer("Explain standards for a horseshoe.")
    assert reply2 is None
    assert sources2 == []

    reply3, sources3, _ = chat_mod._demo_registry_answer("What standards apply to plastic toys?")
    assert reply3 is not None
    assert len(sources3) == 1


def test_in_memory_cache_respects_ttl():
    cache = _InMemoryCache(max_entries=2)
    cache.set("a", {"reply": "hello", "model_used": "mock"}, ttl=1)
    assert cache.get("a") == {"reply": "hello", "model_used": "mock"}
    time.sleep(1.05)
    assert cache.get("a") is None


def test_in_memory_cache_evicts_oldest_when_full():
    cache = _InMemoryCache(max_entries=2)
    cache.set("k1", "v1", ttl=60)
    cache.set("k2", "v2", ttl=60)
    cache.set("k3", "v3", ttl=60)
    assert cache.get("k1") is None
    assert cache.get("k2") == "v2"
    assert cache.get("k3") == "v3"


def test_qwen7b_label_is_accurate():
    router = LLMRouter()
    records = {m["key"]: m for m in router.model_status()}
    assert records["qwen-7b"]["label"] == "Qwen 2.5 7B (Local)"


def test_scanned_pdf_renders_pages_before_ocr():
    doc = fitz.open()
    doc.new_page(width=200, height=200)
    pdf_bytes = doc.tobytes()
    doc.close()

    received_headers = []

    class FakeImageOCR(OCRProvider):
        name = "fake-tesseract"

        async def extract_text(self, image_bytes: bytes, lang: str = "eng") -> str:
            received_headers.append(image_bytes[:8])
            return "OCR text from rendered page"

    text = asyncio.run(
        OCRService.extract_text(pdf_bytes, mime_type="application/pdf", provider=FakeImageOCR())
    )
    assert text == "OCR text from rendered page"
    assert received_headers == [b"\x89PNG\r\n\x1a\n"]


def test_vector_store_key_list_uses_instance_path(tmp_path):
    vs = object.__new__(_VectorStore)
    vs._vectorstore_path = tmp_path
    vs._documents = {"b": "doc b", "a": "doc a"}
    import pickle
    (tmp_path / "bis_documents_ids.pkl").write_bytes(pickle.dumps(["a", "b"]))
    assert vs._key_list() == ["a", "b"]
