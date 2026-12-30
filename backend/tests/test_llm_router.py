"""
Tests for LLMRouter — circuit breaker, fallback chain, explicit model selection,
<think> tag stripping, concurrency semaphore. All mocked — no real API keys or GPU.

Architecture note: LLMRouter now stores its own _gemini_provider instance (not via
get_llm_provider() factory), so tests inject it directly via router._gemini_provider.
"""
from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

import app.services.llm_service as llm_mod
from app.services.llm_service import (
    GeminiProvider,
    LLMRouter,
    LocalOpenAIProvider,
    _strip_think_tags,
    get_llm_router,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_router(gemini_provider=None, local_cfg: dict | None = None) -> LLMRouter:
    """Return a fresh LLMRouter with injected mock providers (no real API calls)."""
    router = LLMRouter.__new__(LLMRouter)
    router._gemini_cooldown_until = 0.0
    router._sem = asyncio.Semaphore(2)

    # Inject Gemini provider directly (new architecture: no legacy factory)
    if gemini_provider is None:
        mock_p = AsyncMock()
        mock_p.name = "mock"
        mock_p.complete = AsyncMock(return_value="mock answer")
        gemini_provider = mock_p
    router._gemini_provider = gemini_provider

    # Build local provider map (qwen-3b, qwen-7b)
    local_cfg = local_cfg or {}
    router._local = {}
    for key in ("qwen-3b", "qwen-7b"):
        if key in local_cfg:
            router._local[key] = local_cfg[key]
        else:
            lp = MagicMock(spec=LocalOpenAIProvider)
            lp.available = False
            lp.name = key
            lp.complete = AsyncMock(side_effect=HTTPException(
                status_code=503,
                detail={"error_code": "LLM_NOT_CONFIGURED", "message": f"{key} not configured"},
            ))
            router._local[key] = lp
    return router


def _make_local(key: str, response: str | Exception) -> MagicMock:
    lp = MagicMock(spec=LocalOpenAIProvider)
    lp.available = True
    lp.name = key
    if isinstance(response, Exception):
        lp.complete = AsyncMock(side_effect=response)
    else:
        lp.complete = AsyncMock(return_value=response)
    return lp


def _make_gemini(response: str | Exception) -> AsyncMock:
    m = AsyncMock()
    m.name = "gemini"
    if isinstance(response, Exception):
        m.complete = AsyncMock(side_effect=response)
    else:
        m.complete = AsyncMock(return_value=response)
    return m


# ---------------------------------------------------------------------------
# _strip_think_tags
# ---------------------------------------------------------------------------

def test_strip_think_tags_removes_block():
    raw = "<think>internal reasoning here</think>Final answer."
    assert _strip_think_tags(raw) == "Final answer."


def test_strip_think_tags_multiline():
    raw = "<think>\nline1\nline2\n</think>  Answer text"
    assert _strip_think_tags(raw) == "Answer text"


def test_strip_think_tags_no_block():
    raw = "Normal answer without any tags."
    assert _strip_think_tags(raw) == raw


def test_strip_think_tags_case_insensitive():
    raw = "<THINK>hidden</THINK>visible"
    assert _strip_think_tags(raw) == "visible"


# ---------------------------------------------------------------------------
# LocalOpenAIProvider — unconfigured
# ---------------------------------------------------------------------------

def test_local_provider_unconfigured_marks_unavailable():
    lp = LocalOpenAIProvider(key="qwen-3b", base_url="", model_name="", api_key="")
    assert lp.available is False


def test_local_provider_blank_base_url_marks_unavailable():
    """Blank BASE_URL (the new default) must immediately mark the model unavailable."""
    lp = LocalOpenAIProvider(key="qwen-7b", base_url="", model_name="qwen2.5:7b", api_key="")
    assert lp.available is False


@pytest.mark.asyncio
async def test_local_provider_unconfigured_raises_503():
    lp = LocalOpenAIProvider(key="qwen-3b", base_url="", model_name="", api_key="")
    with pytest.raises(HTTPException) as exc_info:
        await lp.complete("hello")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail["error_code"] == "LLM_NOT_CONFIGURED"


# ---------------------------------------------------------------------------
# LLMRouter — Gemini not configured
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_gemini_not_configured_raises_503():
    """If _gemini_provider is None, explicit gemini selection must raise 503."""
    router = make_router(gemini_provider=None)
    # Override the fallback make_router default
    router._gemini_provider = None

    with pytest.raises(HTTPException) as exc_info:
        await router.generate("q", model="gemini")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail["error_code"] == "LLM_NOT_CONFIGURED"


# ---------------------------------------------------------------------------
# LLMRouter — Gemini success (no fallback)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_gemini_success_no_fallback():
    gemini = _make_gemini("Gemini answer")
    router = make_router(gemini_provider=gemini)

    result = await router.generate("question", model="auto")

    assert result["text"] == "Gemini answer"
    assert result["model_used"] == "gemini"
    assert result["fallback_used"] is False
    assert result["fallback_reason"] is None


# ---------------------------------------------------------------------------
# LLMRouter — Gemini 429 → fallback to Qwen 3B
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_gemini_429_falls_back_to_qwen3b():
    gemini = _make_gemini(
        HTTPException(status_code=429, detail={"error_code": "LLM_RATE_LIMITED", "message": "quota"})
    )
    qwen3b = _make_local("qwen-3b", "Qwen 3B answer")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b})

    result = await router.generate("question", model="auto")

    assert result["text"] == "Qwen 3B answer"
    assert result["model_used"] == "qwen-3b"
    assert result["fallback_used"] is True
    assert result["fallback_reason"] is not None


# ---------------------------------------------------------------------------
# LLMRouter — Gemini + Qwen 3B both down → falls back to Qwen 7B
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_gemini_and_qwen3b_fail_falls_back_to_qwen9b():
    gemini = _make_gemini(
        HTTPException(status_code=503, detail={"error_code": "LLM_PROVIDER_ERROR", "message": "down"})
    )
    qwen3b = _make_local(
        "qwen-3b",
        HTTPException(status_code=503, detail={"error_code": "LLM_PROVIDER_OFFLINE", "message": "offline"}),
    )
    qwen9b = _make_local("qwen-7b", "Qwen 7B answer")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b, "qwen-7b": qwen9b})

    result = await router.generate("question", model="auto")

    assert result["text"] == "Qwen 7B answer"
    assert result["model_used"] == "qwen-7b"
    assert result["fallback_used"] is True


# ---------------------------------------------------------------------------
# LLMRouter — all models fail → raises 503
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_all_models_fail_raises_503():
    gemini = _make_gemini(
        HTTPException(status_code=429, detail={"error_code": "LLM_RATE_LIMITED", "message": "quota"})
    )
    qwen3b = _make_local(
        "qwen-3b",
        HTTPException(status_code=503, detail={"error_code": "LLM_PROVIDER_OFFLINE", "message": "offline"}),
    )
    qwen9b = _make_local(
        "qwen-7b",
        HTTPException(status_code=504, detail={"error_code": "LLM_TIMEOUT", "message": "timeout"}),
    )
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b, "qwen-7b": qwen9b})

    with pytest.raises(HTTPException) as exc_info:
        await router.generate("question", model="auto")

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail["error_code"] == "LLM_ALL_FAILED"


# ---------------------------------------------------------------------------
# LLMRouter — explicit model selection (no silent fallback)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_explicit_gemini_success():
    gemini = _make_gemini("Explicit Gemini")
    router = make_router(gemini_provider=gemini)

    result = await router.generate("q", model="gemini")

    assert result["model_used"] == "gemini"
    assert result["fallback_used"] is False


@pytest.mark.asyncio
async def test_explicit_qwen3b_success():
    gemini = _make_gemini("should not be called")
    qwen3b = _make_local("qwen-3b", "Qwen 3B explicit")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b})

    result = await router.generate("q", model="qwen-3b")

    assert result["text"] == "Qwen 3B explicit"
    assert result["model_used"] == "qwen-3b"
    assert result["fallback_used"] is False
    # Gemini must NOT have been called
    gemini.complete.assert_not_called()


@pytest.mark.asyncio
async def test_explicit_qwen9b_success():
    gemini = _make_gemini("should not be called")
    qwen9b = _make_local("qwen-7b", "Qwen 7B explicit")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-7b": qwen9b})

    result = await router.generate("q", model="qwen-7b")

    assert result["text"] == "Qwen 7B explicit"
    assert result["model_used"] == "qwen-7b"
    assert result["fallback_used"] is False
    gemini.complete.assert_not_called()


# ---------------------------------------------------------------------------
# LLMRouter — circuit breaker cooldown
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_circuit_breaker_skips_gemini_during_cooldown():
    gemini = _make_gemini("should not be reached")
    qwen3b = _make_local("qwen-3b", "Fallback while cooling")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b})
    # Pre-trip the circuit breaker
    router._gemini_cooldown_until = time.monotonic() + 60.0

    result = await router.generate("q", model="auto")

    assert result["model_used"] == "qwen-3b"
    assert result["fallback_used"] is True
    gemini.complete.assert_not_called()


@pytest.mark.asyncio
async def test_circuit_breaker_resets_after_gemini_success():
    gemini = _make_gemini("Recovered")
    router = make_router(gemini_provider=gemini)
    # Expire the cooldown
    router._gemini_cooldown_until = time.monotonic() - 1.0

    result = await router.generate("q", model="auto")

    assert result["model_used"] == "gemini"
    assert router._gemini_cooldown_until == 0.0


@pytest.mark.asyncio
async def test_explicit_model_failure_no_fallback():
    """When an explicit model (e.g. qwen-3b) fails, it must raise directly without falling back."""
    gemini = _make_gemini("Gemini response")
    qwen3b = _make_local(
        "qwen-3b",
        HTTPException(status_code=503, detail={"error_code": "LLM_PROVIDER_OFFLINE", "message": "Qwen 3B offline"}),
    )
    qwen9b = _make_local("qwen-7b", "Qwen 7B response")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b, "qwen-7b": qwen9b})

    with pytest.raises(HTTPException) as exc_info:
        await router.generate("q", model="qwen-3b")

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail["error_code"] == "LLM_PROVIDER_OFFLINE"
    # Neither Gemini nor Qwen 7B should have been called
    gemini.complete.assert_not_called()
    qwen9b.complete.assert_not_called()


# ---------------------------------------------------------------------------
# LLMRouter — non-transient error is NOT swallowed & does NOT trip circuit breaker
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_non_transient_error_propagates_immediately():
    """A 400 Bad Request from Gemini must NOT trigger fallback and MUST NOT trip the circuit breaker."""
    gemini = _make_gemini(
        HTTPException(status_code=400, detail={"error_code": "BAD_REQUEST", "message": "bad request"})
    )
    qwen3b = _make_local("qwen-3b", "should not be reached")
    router = make_router(gemini_provider=gemini, local_cfg={"qwen-3b": qwen3b})

    with pytest.raises(HTTPException) as exc_info:
        await router.generate("q", model="auto")

    assert exc_info.value.status_code == 400
    qwen3b.complete.assert_not_called()
    # Circuit breaker must NOT be tripped
    assert router._gemini_cooldown_until == 0.0


# ---------------------------------------------------------------------------
# model_status
# ---------------------------------------------------------------------------

def test_model_status_all_unavailable():
    """When no providers are configured, all models should be unavailable."""
    router = make_router(gemini_provider=None)
    router._gemini_provider = None  # explicitly unconfigured

    statuses = router.model_status()
    gemini_status = next(s for s in statuses if s["key"] == "gemini")
    assert gemini_status["available"] is False
    assert "not set" in gemini_status["reason"].lower() or "not configured" in gemini_status["reason"].lower()


def test_model_status_gemini_available():
    """When Gemini is configured and not in cooldown, it should be available."""
    gemini = _make_gemini("ok")
    router = make_router(gemini_provider=gemini)
    router._gemini_cooldown_until = 0.0

    statuses = router.model_status()
    gemini_status = next(s for s in statuses if s["key"] == "gemini")
    assert gemini_status["available"] is True
    assert gemini_status["reason"] is None


def test_model_status_gemini_in_cooldown():
    """When Gemini circuit is open, it should be marked unavailable with reason."""
    gemini = _make_gemini("ok")
    router = make_router(gemini_provider=gemini)
    router._gemini_cooldown_until = time.monotonic() + 60.0

    statuses = router.model_status()
    gemini_status = next(s for s in statuses if s["key"] == "gemini")
    assert gemini_status["available"] is False
    assert "circuit" in gemini_status["reason"].lower() or "rate" in gemini_status["reason"].lower()


def test_model_status_includes_qwen_models():
    """model_status must include qwen-3b and qwen-7b entries."""
    router = make_router()
    statuses = router.model_status()
    keys = [s["key"] for s in statuses]
    assert "qwen-3b" in keys
    assert "qwen-7b" in keys
    # Labels should reflect model size
    qwen3b = next(s for s in statuses if s["key"] == "qwen-3b")
    qwen7b = next(s for s in statuses if s["key"] == "qwen-7b")
    assert "3B" in qwen3b["label"] or "3b" in qwen3b["label"].lower()
    assert "7B" in qwen7b["label"] or "7b" in qwen7b["label"].lower()


# ---------------------------------------------------------------------------
# get_llm_router singleton
# ---------------------------------------------------------------------------

def test_get_llm_router_returns_same_instance():
    r1 = get_llm_router()
    r2 = get_llm_router()
    assert r1 is r2
