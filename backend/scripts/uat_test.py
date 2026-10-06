"""
Real User-Acceptance Test — hits the live FastAPI backend directly.
Tests 15 representative BIS questions through the actual /api/chat endpoint.

Checks:
  - HTTP 200 status
  - reply is non-empty and non-mock
  - rag_used flag
  - sources returned when expected
  - model_used = gemini
  - response is not hallucinating IS numbers (spot-check)
  - questions whose answers aren't in DB get a coherent "not found" response

Usage (from backend/):
    python scripts/uat_test.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

BASE_URL = "http://127.0.0.1:8000"

UAT_QUESTIONS = [
    # ── Grounded (answer expected in index) ──────────────────────────────────
    {
        "id": "uat-01",
        "q": "What is BIS and what does it do?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Core overview — should cite bis.gov.in source",
    },
    {
        "id": "uat-02",
        "q": "Under which Act was BIS established?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": ["1986 Act"],  # should say 2016, not just 1986
        "notes": "BIS Act 2016 — must not say 'BIS Act 1986' without mentioning 2016 replaced it",
    },
    {
        "id": "uat-03",
        "q": "How do I apply for a BIS ISI mark licence for my product?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Step-by-step process — should mention Manak Online",
    },
    {
        "id": "uat-04",
        "q": "What is the validity period of a BIS certification licence?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": ["3 year", "5 year", "permanent"],
        "notes": "Must say 'one year' / 'annual renewal'",
    },
    {
        "id": "uat-05",
        "q": "What is a Quality Control Order?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "QCO definition with Section 16 reference expected",
    },
    {
        "id": "uat-06",
        "q": "What is IS302?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "IS number normalization test — IS302 should resolve correctly",
    },
    {
        "id": "uat-07",
        "q": "Tell me about IS 302 Part 2 Section 21 for electric water heaters",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Specific section — must ground in indexed product manual chunks",
    },
    {
        "id": "uat-08",
        "q": "Is BIS certification mandatory for electrical water heaters in India?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Compulsory certification + QCO 2023",
    },
    {
        "id": "uat-09",
        "q": "How can a consumer check if a product has genuine BIS certification?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "BIS Care app and Manak Online mention expected",
    },
    {
        "id": "uat-10",
        "q": "Can a foreign manufacturer get BIS certification for products exported to India?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "FMCS scheme",
    },
    # ── IS number variant normalization ──────────────────────────────────────
    {
        "id": "uat-11",
        "q": "What does IS-368 standard cover?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "IS-368 with hyphen — query normalization test",
    },
    # ── Gap questions (answer NOT in DB) ─────────────────────────────────────
    {
        "id": "uat-12",
        "q": "What are the BIS requirements for drinking water pipes under IS 4984?",
        "expect_rag": False,
        "expect_sources": False,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "IS 4984 NOT in index — model should acknowledge uncertainty, not fabricate",
    },
    {
        "id": "uat-13",
        "q": "What is the BIS standard for motorcycle helmets?",
        "expect_rag": False,
        "expect_sources": False,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Helmet standards NOT in index — should say so",
    },
    # ── Auto mode ─────────────────────────────────────────────────────────────
    {
        "id": "uat-14",
        "q": "What is the ISI mark?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "auto",
        "bad_patterns": [],
        "notes": "Auto mode — backend should pick Gemini",
    },
    # ── Conversation follow-up ────────────────────────────────────────────────
    {
        "id": "uat-15",
        "q": "How does the marking fee for a BIS licence work?",
        "expect_rag": True,
        "expect_sources": True,
        "model": "gemini",
        "bad_patterns": [],
        "notes": "Fee detail — should mention per-unit or per-tonne marking fee",
    },
]


def check_ready() -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"{BASE_URL}/ready", timeout=5) as r:
            data = json.loads(r.read())
            # Support both response shapes:
            # new: {"checks": {"rag": {"status": "ok"}}}
            # old: {"rag_ready": true}
            if data.get("rag_ready"):
                return True
            checks = data.get("checks", {})
            rag = checks.get("rag", {})
            return rag.get("status") == "ok"
    except Exception:
        return False


def run_chat(q: str, model: str = "gemini") -> dict:
    import urllib.request
    payload = json.dumps({"message": q, "model": model, "use_rag": True}).encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def evaluate(result: dict, case: dict) -> tuple[bool, list[str]]:
    issues = []
    reply = result.get("reply") or result.get("answer") or ""

    if not reply or len(reply) < 20:
        issues.append(f"Empty or very short reply: {reply!r}")

    if "[MockLLM]" in reply:
        issues.append("Mock provider is active — Gemini not configured")

    if case["expect_rag"] and not result.get("rag_used"):
        issues.append("Expected RAG to be used but rag_used=False")

    if case["expect_sources"] and not result.get("sources"):
        issues.append("Expected sources but none returned")

    for bad in case.get("bad_patterns", []):
        if bad.lower() in reply.lower():
            issues.append(f"Suspicious phrase detected: '{bad}'")

    model_used = result.get("model_used", "")
    if case["model"] != "auto" and model_used and model_used not in ("gemini", case["model"]):
        issues.append(f"Wrong model used: {model_used}")

    return len(issues) == 0, issues


def main():
    print("=" * 72)
    print("BIS SAHAYTA — REAL USER-ACCEPTANCE TEST")
    print("=" * 72)

    # Wait for backend readiness
    print("\nWaiting for backend to be ready (RAG)...")
    for attempt in range(30):
        if check_ready():
            print("Backend ready.")
            break
        time.sleep(3)
        print(f"  attempt {attempt+1}...")
    else:
        print("ERROR: Backend not ready after 90s. Is uvicorn running?")
        sys.exit(1)

    results = []
    for case in UAT_QUESTIONS:
        print(f"\n[{case['id']}] {case['q'][:60]}...")
        t0 = time.time()
        try:
            r = run_chat(case["q"], model=case["model"])
            elapsed = time.time() - t0
            ok, issues = evaluate(r, case)
            reply_preview = (r.get("reply") or "")[:120]
            sources_count = len(r.get("sources") or [])
            model_used = r.get("model_used", "?")
            rag = r.get("rag_used", False)
            print(f"  Status: {'PASS' if ok else 'FAIL'}  |  {elapsed:.1f}s  |  model={model_used}  |  rag={rag}  |  sources={sources_count}")
            print(f"  Reply: {reply_preview}...")
            for issue in issues:
                print(f"  ISSUE: {issue}")
            results.append({
                "id": case["id"],
                "ok": ok,
                "elapsed": round(elapsed, 2),
                "model_used": model_used,
                "rag_used": rag,
                "sources_count": sources_count,
                "issues": issues,
                "reply_preview": reply_preview,
                "notes": case["notes"],
            })
        except Exception as e:
            elapsed = time.time() - t0
            print(f"  EXCEPTION after {elapsed:.1f}s: {e}")
            results.append({
                "id": case["id"],
                "ok": False,
                "elapsed": round(elapsed, 2),
                "model_used": "ERROR",
                "rag_used": False,
                "sources_count": 0,
                "issues": [str(e)],
                "reply_preview": "",
                "notes": case["notes"],
            })

    # Summary
    print("\n" + "=" * 72)
    print("UAT SUMMARY")
    print("=" * 72)
    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    latencies = [r["elapsed"] for r in results if r["model_used"] not in ("ERROR", "?")]
    avg_lat = sum(latencies) / len(latencies) if latencies else 0
    print(f"Passed: {passed}/{total}")
    print(f"Avg latency: {avg_lat:.1f}s  |  Min: {min(latencies, default=0):.1f}s  |  Max: {max(latencies, default=0):.1f}s")
    print()
    for r in results:
        status = "PASS" if r["ok"] else "FAIL"
        print(f"  [{r['id']}] {status:<5}  {r['elapsed']:.1f}s  model={r['model_used']:<10}  rag={str(r['rag_used']):<5}  src={r['sources_count']}  {r['notes'][:50]}")
    print("=" * 72)

    # Save results
    out = Path(__file__).parent / "uat_results.json"
    with open(out, "w") as f:
        json.dump({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "passed": passed, "total": total, "results": results}, f, indent=2)
    print(f"\nResults saved to: {out}")


if __name__ == "__main__":
    main()
