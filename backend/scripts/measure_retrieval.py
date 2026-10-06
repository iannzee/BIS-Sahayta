"""
RAG Retrieval Quality Evaluator.

Measures Top-1, Top-3, Top-5 retrieval relevance against the evaluation set.
Run BEFORE and AFTER knowledge base changes to track improvement.

Usage (from backend/):
    python scripts/measure_retrieval.py

Output: Prints a result table and saves results to scripts/retrieval_results.json
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from scripts.rag_eval_set import EVALUATION_SET


def _check_relevance(chunk: dict, question_entry: dict) -> bool:
    """
    Heuristic relevance check: a chunk is considered relevant if:
    1. Its text contains at least one keyword from expected_keywords, OR
    2. Its metadata source_type or is_number matches expected_source.
    """
    text = chunk.get("text", "").lower()
    meta = chunk.get("metadata", {})

    # Keyword check
    keywords = question_entry.get("relevant_keywords", [])
    for kw in keywords:
        if kw.lower() in text:
            return True

    # Metadata match
    expected = question_entry.get("expected_source")
    if expected:
        if meta.get("source_type") == expected:
            return True
        if meta.get("is_number") == expected:
            return True

    return False


def measure_retrieval(k_values=(1, 3, 5)) -> dict:
    """Run the evaluation and return metrics."""
    from app.services.rag_service import RAGService, get_vector_store

    # Force load the vector store
    vs = get_vector_store()
    if not vs.available:
        print("ERROR: Vector store not available.")
        sys.exit(1)

    print(f"Vector store loaded: {vs._index.ntotal} chunks")
    print(f"Evaluating {len(EVALUATION_SET)} questions...\n")

    results = []
    for entry in EVALUATION_SET:
        q = entry["question"]
        expected_in_db = entry["expected_in_db"]

        chunks = RAGService.retrieve_with_metadata(q, k=max(k_values))
        found = {
            f"top{k}": any(_check_relevance(chunks[i], entry) for i in range(min(k, len(chunks))))
            for k in k_values
        }

        results.append({
            "id": entry["id"],
            "question": q,
            "expected_in_db": expected_in_db,
            "top1": found["top1"],
            "top3": found["top3"],
            "top5": found["top5"],
            "top_chunk_source": chunks[0].get("metadata", {}).get("source_type") or chunks[0].get("metadata", {}).get("is_number") if chunks else None,
            "top_chunk_score": round(chunks[0].get("score", 0), 4) if chunks else None,
        })

    return results


def print_report(results: list[dict]) -> None:
    in_db = [r for r in results if r["expected_in_db"]]
    gap = [r for r in results if not r["expected_in_db"]]

    def pct(matches, total):
        return f"{sum(matches)}/{total} ({100 * sum(matches) // total if total else 0}%)"

    print("=" * 70)
    print("BIS RAG RETRIEVAL EVALUATION REPORT")
    print("=" * 70)
    print(f"\nQuestions expected IN database: {len(in_db)}")
    print(f"  Top-1 relevant: {pct([r['top1'] for r in in_db], len(in_db))}")
    print(f"  Top-3 relevant: {pct([r['top3'] for r in in_db], len(in_db))}")
    print(f"  Top-5 relevant: {pct([r['top5'] for r in in_db], len(in_db))}")

    print(f"\nGap questions (answer NOT expected in DB): {len(gap)}")
    print(f"  Top-1 incorrectly matched: {pct([r['top1'] for r in gap], len(gap))}")
    print(f"  (Lower is better — shows false-positive risk)")

    print("\n" + "-" * 70)
    print(f"{'ID':<10} {'Top1':<6} {'Top3':<6} {'Top5':<6} {'Score':<8} {'Question'}")
    print("-" * 70)
    for r in results:
        mark = lambda b: "PASS" if b else "FAIL"
        flag = "" if r["expected_in_db"] else " [GAP]"
        score = r["top_chunk_score"] or 0
        print(f"{r['id']:<10} {mark(r['top1']):<6} {mark(r['top3']):<6} {mark(r['top5']):<6} {score:<8.4f} {r['question'][:40]}{flag}")
    print("=" * 70)


if __name__ == "__main__":
    start = time.time()
    results = measure_retrieval()
    elapsed = time.time() - start
    print_report(results)
    print(f"\nTotal evaluation time: {elapsed:.1f}s")

    # Save results
    out_file = Path(__file__).parent / "retrieval_results.json"
    with open(out_file, "w") as f:
        json.dump({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "results": results}, f, indent=2)
    print(f"Results saved to: {out_file}")
