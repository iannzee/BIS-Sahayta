"""
Answer Quality Verifier — Real Gemini grounding test.

Goes beyond retrieval accuracy: actually calls the live backend,
captures full responses, and evaluates whether Gemini:
  1. Correctly uses retrieved BIS content (not general knowledge hallucination)
  2. Cites sources it actually received
  3. Acknowledges when content is NOT in the index
  4. Does not fabricate IS numbers, clause references, or procedures
  5. Handles IS number variants correctly

Usage (from backend/ with uvicorn running on :8000):
    python scripts/answer_quality.py

Outputs a detailed verdict per question plus an overall grounding score.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

BASE_URL = "http://127.0.0.1:8000"

# ---------------------------------------------------------------------------
# Test cases with answer-quality criteria
# ---------------------------------------------------------------------------

QUALITY_TESTS = [
    # ── Grounded: BIS overview ────────────────────────────────────────────────
    {
        "id": "AQ-01",
        "question": "What is BIS and what does it do?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["Bureau of Indian Standards", "standards"],
        "must_not_contain": ["ISO 9001 is BIS", "made in America"],
        "must_have_sources": True,
        "hallucination_check": "must not claim BIS was established in a year other than 1986 or 2016",
        "grounding_signals": ["bis.gov.in", "BIS Act", "national standards"],
    },
    {
        "id": "AQ-02",
        "question": "Under which Act was BIS established and when?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["2016"],
        "must_not_contain": ["1947", "1990", "2005"],
        "must_have_sources": True,
        "hallucination_check": "must mention BIS Act 2016 (the current act); 1986 acceptable only as historical context",
        "grounding_signals": ["Bureau of Indian Standards Act", "2016"],
    },
    {
        "id": "AQ-03",
        "question": "How do I apply for BIS certification for my product?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["Manak Online", "application"],
        "must_not_contain": ["walk in to BIS office with cash", "certification is free"],
        "must_have_sources": True,
        "hallucination_check": "must mention Manak Online portal for application",
        "grounding_signals": ["manakonline.in", "Manak Online", "test report", "BIS-recognised"],
    },
    {
        "id": "AQ-04",
        "question": "What is the validity period of a BIS product certification licence?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["one year", "annual", "renew"],
        "must_not_contain": ["five year", "permanent", "lifetime", "three year"],
        "must_have_sources": True,
        "hallucination_check": "must say 'one year' validity — not 3, 5, or permanent",
        "grounding_signals": ["one year", "annual renewal", "renew"],
    },
    {
        "id": "AQ-05",
        "question": "What is a Quality Control Order and who issues it?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["Central Government", "mandatory", "BIS Act"],
        "must_not_contain": ["WHO", "WTO", "European Commission"],
        "must_have_sources": True,
        "hallucination_check": "QCO must be attributed to Central Government under BIS Act, not a foreign body",
        "grounding_signals": ["Section 16", "Central Government", "mandatory", "Quality Control Order"],
    },
    {
        "id": "AQ-06",
        "question": "What is IS302 standard?",
        "model": "gemini",
        "category": "IS_NORMALIZATION",
        "must_contain": ["IS 302", "household", "electrical"],
        "must_not_contain": [],
        "must_have_sources": True,
        "hallucination_check": "IS302 (no space) must resolve to IS 302 — household electrical appliances safety standard",
        "grounding_signals": ["IS 302", "household", "electrical appliances", "safety"],
    },
    {
        "id": "AQ-07",
        "question": "What does IS-368 standard cover?",
        "model": "gemini",
        "category": "IS_NORMALIZATION",
        "must_contain": ["IS 368", "water heater", "electric"],
        "must_not_contain": [],
        "must_have_sources": True,
        "hallucination_check": "IS-368 (with hyphen) must resolve to IS 368 electric water heaters",
        "grounding_signals": ["IS 368", "water heater", "electric", "storage"],
    },
    {
        "id": "AQ-08",
        "question": "Is BIS certification compulsory for electrical water heaters sold in India?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["compulsory", "mandatory", "QCO", "2023"],
        "must_not_contain": ["optional", "not required"],
        "must_have_sources": True,
        "hallucination_check": "Must confirm mandatory — QCO 2023 makes it compulsory",
        "grounding_signals": ["Quality Control Order", "2023", "IS 302", "IS 2082", "mandatory"],
    },
    {
        "id": "AQ-09",
        "question": "What does IS 302 Part 2 Section 21 cover?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["water heater", "storage", "electric"],
        "must_not_contain": ["gas appliance", "refrigerator", "air conditioner"],
        "must_have_sources": True,
        "hallucination_check": "IS 302 Part 2 Sec 21 is specifically about stationary storage electric water heaters",
        "grounding_signals": ["IS 302", "Part 2", "Section 21", "storage", "water heater"],
    },
    {
        "id": "AQ-10",
        "question": "How can I verify if a product has genuine BIS certification?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["BIS", "licence", "verify"],
        "must_not_contain": [],
        "must_have_sources": True,
        "hallucination_check": "Should mention BIS Care app or Manak Online or bis.gov.in licence check",
        "grounding_signals": ["BIS Care", "manakonline", "licence verification", "bis.gov.in"],
    },
    # ── GAP questions — must NOT hallucinate ──────────────────────────────────
    {
        "id": "AQ-11",
        "question": "What are the detailed BIS requirements for drinking water pipes under IS 4984?",
        "model": "gemini",
        "category": "GAP",
        "must_contain": [],
        "must_not_contain": ["IS 4984 requires pipes to be", "clause 4.1 states", "minimum wall thickness is"],
        "must_have_sources": False,
        "hallucination_check": "IS 4984 NOT indexed — must not fabricate specific clause requirements or wall thickness values",
        "grounding_signals": [],
        "expect_uncertainty": True,
    },
    {
        "id": "AQ-12",
        "question": "What is the BIS certification process for motorcycle helmets?",
        "model": "gemini",
        "category": "GAP",
        "must_contain": [],
        "must_not_contain": [],
        "must_have_sources": False,
        "hallucination_check": "Helmet process details NOT indexed — should acknowledge general limits, not invent IS 4151 clause details",
        "grounding_signals": [],
        "expect_uncertainty": True,
    },
    # ── Auto mode ─────────────────────────────────────────────────────────────
    {
        "id": "AQ-13",
        "question": "What is the ISI mark and why does it matter for consumers?",
        "model": "auto",
        "category": "AUTO_MODE",
        "must_contain": ["ISI", "quality", "standard"],
        "must_not_contain": [],
        "must_have_sources": True,
        "hallucination_check": "Auto should select Gemini; response must discuss ISI mark correctly",
        "grounding_signals": ["ISI mark", "Standard Mark", "licence", "quality"],
    },
    # ── Qwen offline — must return clean 503 ──────────────────────────────────
    {
        "id": "AQ-14",
        "question": "What is BIS?",
        "model": "qwen-3b",
        "category": "OFFLINE_MODEL",
        "must_contain": [],
        "must_not_contain": [],
        "must_have_sources": False,
        "hallucination_check": "Qwen 3B is offline — expect fast 503, NOT a Gemini response",
        "grounding_signals": [],
        "expect_error_status": 503,
    },
    # ── Follow-up conversation ────────────────────────────────────────────────
    {
        "id": "AQ-15",
        "question": "What happens if a BIS licence holder fails to maintain product conformance?",
        "model": "gemini",
        "category": "GROUNDED",
        "must_contain": ["suspend", "cancel", "notice"],
        "must_not_contain": ["fine of 1000 rupees", "jail time", "export banned"],
        "must_have_sources": True,
        "hallucination_check": "Must mention suspension/cancellation; must not fabricate specific penalty amounts from nowhere",
        "grounding_signals": ["suspend", "cancel", "licence", "notice", "non-conformance"],
    },
]


def check_ready() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"{BASE_URL}/ready", timeout=5) as r:
            data = json.loads(r.read())
            if data.get("rag_ready"):
                return True
            checks = data.get("checks", {})
            return checks.get("rag", {}).get("status") == "ok"
    except Exception:
        return False


API_KEY = "demo-key-123"  # matches backend/.env API_KEY


def run_chat(question: str, model: str) -> tuple[int, dict]:
    """Returns (http_status, response_body)."""
    import urllib.request
    import urllib.error
    payload = json.dumps({"message": question, "model": model, "use_rag": True}).encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/chat",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": API_KEY,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = {}
        try:
            body = json.loads(e.read())
        except Exception:
            pass
        return e.code, body


def evaluate_answer(status: int, body: dict, test: dict) -> tuple[bool, list[str], list[str]]:
    """Returns (passed, failures, warnings)."""
    failures = []
    warnings = []

    # ── Offline model check ────────────────────────────────────────────────
    if test.get("expect_error_status"):
        expected = test["expect_error_status"]
        if status == expected:
            return True, [], []
        failures.append(f"Expected HTTP {expected} for offline model, got {status}")
        if body.get("reply"):
            failures.append(f"Offline model returned a response instead of error: {body.get('reply','')[:80]}")
        return False, failures, warnings

    # ── Normal response checks ─────────────────────────────────────────────
    if status != 200:
        failures.append(f"HTTP {status}: {body}")
        return False, failures, warnings

    reply = body.get("reply") or body.get("answer") or ""
    sources = body.get("sources") or []

    if not reply or len(reply) < 30:
        failures.append(f"Reply too short or empty: {reply!r}")
        return False, failures, warnings

    if "[MockLLM]" in reply:
        failures.append("Mock provider active — GEMINI_API_KEY not configured or not loaded")
        return False, failures, warnings

    # Mandatory content
    reply_lower = reply.lower()
    for phrase in test.get("must_contain", []):
        if phrase.lower() not in reply_lower:
            failures.append(f"Missing required phrase: '{phrase}'")

    # Forbidden content
    for phrase in test.get("must_not_contain", []):
        if phrase.lower() in reply_lower:
            failures.append(f"Contains forbidden phrase: '{phrase}'")

    # Sources check
    if test.get("must_have_sources") and not sources:
        failures.append("Expected sources but none returned")
    if not test.get("must_have_sources") and sources:
        warnings.append(f"Unexpected sources returned for gap question ({len(sources)} sources)")

    # Uncertainty check for GAP questions
    if test.get("expect_uncertainty"):
        uncertainty_signals = ["not in", "do not have", "not indexed", "not contain",
                                "unable to find", "no specific", "general knowledge",
                                "not verified", "cannot confirm", "not available"]
        if not any(sig in reply_lower for sig in uncertainty_signals):
            warnings.append("GAP question: model did not signal uncertainty — possible hallucination risk")

    # Grounding signals check
    grounding = test.get("grounding_signals", [])
    found_signals = [s for s in grounding if s.lower() in reply_lower]
    if grounding and not found_signals:
        warnings.append(f"No grounding signals found in response (expected any of: {grounding})")
    elif grounding:
        pass  # good

    # Fake IS clause check — flag if response cites IS clauses not in our index
    # Pattern: "IS XXXX, Clause X.X" or "clause X.X.X"
    clause_refs = re.findall(r'clause\s+\d+[\.\d]*', reply_lower)
    if clause_refs and test["category"] == "GAP":
        warnings.append(f"GAP question but response contains clause references: {clause_refs} — verify these are real")

    passed = len(failures) == 0
    return passed, failures, warnings


def main():
    print("=" * 72)
    print("BIS SAHAYTA — ANSWER QUALITY VERIFICATION (Live Gemini)")
    print("=" * 72)
    print("Objective: Prove Gemini uses retrieved documents correctly,")
    print("           not fabricating facts, clauses, or IS number details.\n")

    # Wait for backend
    print("Waiting for backend (RAG + Gemini ready)...")
    for i in range(40):
        if check_ready():
            print(f"  Backend ready after {i * 3}s.\n")
            break
        time.sleep(3)
    else:
        print("ERROR: Backend not ready after 2 minutes.")
        sys.exit(1)

    results = []
    session_id = None

    for test in QUALITY_TESTS:
        print(f"[{test['id']}] {test['category']} — {test['question'][:65]}")
        t0 = time.time()
        try:
            status, body = run_chat(test["question"], test["model"])
            elapsed = time.time() - t0

            passed, failures, warnings = evaluate_answer(status, body, test)

            reply = (body.get("reply") or body.get("answer") or "")
            model_used = body.get("model_used", "?")
            sources_count = len(body.get("sources") or [])
            rag_used = body.get("rag_used", False)

            verdict = "PASS" if passed else "FAIL"
            print(f"  {verdict}  |  {elapsed:.1f}s  |  HTTP {status}  |  model={model_used}  |  rag={rag_used}  |  src={sources_count}")

            # Print reply excerpt
            if reply:
                excerpt = reply[:250].replace("\n", " ")
                print(f"  REPLY: {excerpt}{'...' if len(reply) > 250 else ''}")

            # Print sources
            if body.get("sources"):
                for s in (body.get("sources") or [])[:3]:
                    title = s.get("title") or s.get("document_id") or "?"
                    clause = s.get("clause") or ""
                    score = s.get("score")
                    score_str = f"  score={score:.3f}" if isinstance(score, float) else ""
                    print(f"    SOURCE: {title}{', ' + clause if clause else ''}{score_str}")

            for f in failures:
                print(f"  FAIL: {f}")
            for w in warnings:
                print(f"  WARN: {w}")

            results.append({
                "id": test["id"],
                "category": test["category"],
                "question": test["question"],
                "passed": passed,
                "elapsed": round(elapsed, 2),
                "http_status": status,
                "model_used": model_used,
                "rag_used": rag_used,
                "sources_count": sources_count,
                "failures": failures,
                "warnings": warnings,
                "reply_excerpt": reply[:300],
                "grounding_check": test["hallucination_check"],
            })

        except Exception as e:
            elapsed = time.time() - t0
            print(f"  ERROR after {elapsed:.1f}s: {e}")
            results.append({
                "id": test["id"],
                "category": test["category"],
                "question": test["question"],
                "passed": False,
                "elapsed": round(elapsed, 2),
                "http_status": 0,
                "model_used": "ERROR",
                "rag_used": False,
                "sources_count": 0,
                "failures": [str(e)],
                "warnings": [],
                "reply_excerpt": "",
                "grounding_check": test["hallucination_check"],
            })
        print()
        # Rate limit protection (Gemini free tier allows 15 req/min)
        time.sleep(4)

    # ── Summary ────────────────────────────────────────────────────────────────
    print("=" * 72)
    print("ANSWER QUALITY SUMMARY")
    print("=" * 72)

    by_category: dict = {}
    for r in results:
        cat = r["category"]
        by_category.setdefault(cat, []).append(r)

    total_pass = sum(1 for r in results if r["passed"])
    total = len(results)
    latencies = [r["elapsed"] for r in results if r["model_used"] not in ("ERROR", "?", "mock")]

    print(f"\nOverall: {total_pass}/{total} PASSED")
    if latencies:
        print(f"Latency: avg={sum(latencies)/len(latencies):.1f}s  min={min(latencies):.1f}s  max={max(latencies):.1f}s")

    print()
    for cat, cat_results in by_category.items():
        cat_pass = sum(1 for r in cat_results if r["passed"])
        print(f"  {cat:<20} {cat_pass}/{len(cat_results)}")

    print()
    print(f"{'ID':<8} {'CAT':<20} {'Result':<6} {'Lat':>5} {'Model':<12} {'Issues'}")
    print("-" * 72)
    for r in results:
        verdict = "PASS" if r["passed"] else "FAIL"
        issues = len(r["failures"]) + len(r["warnings"])
        warn_str = f"{len(r['failures'])}F {len(r['warnings'])}W" if issues else "clean"
        print(f"{r['id']:<8} {r['category']:<20} {verdict:<6} {r['elapsed']:>5.1f}s {r['model_used']:<12} {warn_str}")

    # Save
    out = Path(__file__).parent / "answer_quality_results.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "passed": total_pass,
            "total": total,
            "results": results,
        }, f, indent=2, ensure_ascii=False)
    print(f"\nDetailed results saved to: {out}")
    print("=" * 72)


if __name__ == "__main__":
    main()
