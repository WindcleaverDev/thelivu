"""eval/evaluate.py — LLM-as-judge retrieval evaluation for Thelivu.

Runs each query in eval_set.json through the production retriever pipeline,
judges each retrieved chunk with Groq, and computes recall@10 + MRR.

Usage:
    cd <project root>
    uv run python eval/evaluate.py
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from groq import AsyncGroq

# ── path setup ────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from agent.classifier import classify_query
from agent.retriever import retrieve
from agent.state import GraphState

# ── constants ─────────────────────────────────────────────────────────────────
EVAL_SET_PATH   = Path(__file__).parent / "eval_set.json"
JUDGE_MODEL     = "llama-3.3-70b-versatile"
TOP_K           = 10
# Groq free tier: 30 RPM limit. Each call takes ~1s inference + 2s delay = ~3s
# per call = 20 RPM, safely under the limit. 250 calls ≈ 12 minutes total.
JUDGE_DELAY_S   = 2.0

logger = logging.getLogger(__name__)

JUDGE_PROMPT = """\
You are evaluating retrieval quality for an Indian parliamentary Q&A system.

Query: {query}

Retrieved chunk:
Title: {title}
Ministry: {ministry}
Date: {date}
Content: {text}

Is this chunk relevant to answering the query? Consider a chunk relevant if it \
contains information that would help answer the query, even partially.

Answer with exactly one word: Yes or No"""


# ── judge ─────────────────────────────────────────────────────────────────────

async def judge_chunk(
    client: AsyncGroq,
    query: str,
    chunk: dict,
) -> bool:
    """Ask Groq whether a retrieved chunk is relevant to the query."""
    meta = chunk.get("metadata", {})
    # display_text has Q+A; fall back to raw document
    text = meta.get("display_text") or chunk.get("document", "")
    prompt = JUDGE_PROMPT.format(
        query    = query,
        title    = meta.get("title", "?"),
        ministry = meta.get("ministry", "?"),
        date     = meta.get("date", "?"),
        text     = text[:800],          # keep prompt small
    )
    try:
        response = await client.chat.completions.create(
            model    = JUDGE_MODEL,
            messages = [{"role": "user", "content": prompt}],
            temperature = 0,
            max_tokens  = 5,
        )
        verdict = response.choices[0].message.content.strip().lower()
        return verdict.startswith("yes")
    except Exception as e:
        logger.warning("Judge call failed: %s", e)
        return False


# ── metrics ───────────────────────────────────────────────────────────────────

def compute_metrics(relevance: list[bool]) -> dict:
    """Compute recall@K and MRR from an ordered relevance list."""
    relevant_count    = sum(relevance)
    recall_at_k       = relevant_count / len(relevance) if relevance else 0.0
    first_relevant    = next((i + 1 for i, r in enumerate(relevance) if r), None)
    mrr               = (1.0 / first_relevant) if first_relevant else 0.0
    return {
        "recall_at_10":       round(recall_at_k, 4),
        "mrr":                round(mrr, 4),
        "relevant_count":     relevant_count,
        "first_relevant_rank": first_relevant,
    }


# ── per-query eval ────────────────────────────────────────────────────────────

async def evaluate_query(
    client:     AsyncGroq,
    entry:      dict,
) -> dict:
    """Run one eval entry: retrieve → judge each chunk → compute metrics."""
    query      = entry["query"]
    query_type = entry["query_type"]

    # Build minimal GraphState and run through classifier + retriever
    state: GraphState = {
        "query":                    query,
        "query_type":               "",
        "filters":                  {},
        "classification_reasoning": "",
        "classification_llm":       "",
        "chunks":                   [],
        "context":                  "",
        "chunk_citations":          [],
        "answer":                   "",
        "llm_used":                 "",
        "fallback_reason":          None,
        "final_answer":             "",
        "citations_block":          "",
    }

    state = await classify_query(state)
    state = await retrieve(state)

    chunks   = state.get("chunks", [])[:TOP_K]
    n_chunks = len(chunks)

    # Judge each chunk sequentially to avoid Groq RPM bursts
    relevance: list[bool] = []
    judgements: list[dict] = []
    for rank, chunk in enumerate(chunks, start=1):
        is_relevant = await judge_chunk(client, query, chunk)
        relevance.append(is_relevant)
        meta = chunk.get("metadata", {})
        judgements.append({
            "rank":      rank,
            "relevant":  is_relevant,
            "title":     meta.get("title", "?"),
            "ministry":  meta.get("ministry", "?"),
            "date":      meta.get("date", "?"),
            "ls":        meta.get("lok_sabha_number", "?"),
        })
        await asyncio.sleep(JUDGE_DELAY_S)

    metrics = compute_metrics(relevance)

    return {
        "id":            entry["id"],
        "query":         query,
        "query_type":    query_type,
        "n_chunks":      n_chunks,
        "filters_used":  state.get("filters", {}),
        "judgements":    judgements,
        **metrics,
    }


# ── aggregate ─────────────────────────────────────────────────────────────────

def aggregate(results: list[dict]) -> dict:
    """Compute mean recall@10 and MRR across all queries and by type."""
    def mean(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    overall_recall = mean([r["recall_at_10"] for r in results])
    overall_mrr    = mean([r["mrr"]          for r in results])

    by_type: dict[str, dict] = {}
    for r in results:
        qt = r["query_type"]
        by_type.setdefault(qt, {"recall": [], "mrr": []})
        by_type[qt]["recall"].append(r["recall_at_10"])
        by_type[qt]["mrr"].append(r["mrr"])

    type_summary = {
        qt: {"recall_at_10": mean(v["recall"]), "mrr": mean(v["mrr"])}
        for qt, v in by_type.items()
    }

    return {
        "mean_recall_at_10": overall_recall,
        "mean_mrr":          overall_mrr,
        "total_queries":     len(results),
        "by_type":           type_summary,
    }


# ── report ────────────────────────────────────────────────────────────────────

def print_report(results: list[dict], agg: dict) -> None:
    """Print formatted evaluation report to stdout."""
    SEP = "─" * 60
    print()
    print("=" * 60)
    print("THELIVU RAG EVALUATION — BASELINE (MiniLM + no reranking)")
    print("=" * 60)
    print()
    print("Per-query results:")
    print(SEP)
    for r in results:
        q_short = r["query"][:50] + "..." if len(r["query"]) > 50 else r["query"]
        print(
            f"{r['id']:<6} | {r['query_type']:<11} | "
            f"recall@10={r['recall_at_10']:.2f} | "
            f"MRR={r['mrr']:.2f} | "
            f"chunks={r['n_chunks']:>2} | "
            f"{q_short}"
        )

    print()
    print("By query type:")
    print(SEP)
    for qt, m in agg["by_type"].items():
        print(f"{qt:<12} | recall@10={m['recall_at_10']:.2f} | MRR={m['mrr']:.2f}")

    print()
    print("AGGREGATE:")
    print(SEP)
    print(f"Mean recall@10 : {agg['mean_recall_at_10']:.2f}")
    print(f"Mean MRR       : {agg['mean_mrr']:.2f}")
    print(f"Total queries  : {agg['total_queries']}")
    print(f"LLM judge      : {JUDGE_MODEL}")
    print(f"Embeddings     : all-MiniLM-L6-v2 (ChromaDB built-in)")
    print(f"Top-K          : {TOP_K}")
    print()


# ── main ──────────────────────────────────────────────────────────────────────

async def main() -> None:
    """Load eval set, evaluate all queries, save and print results."""
    parser = argparse.ArgumentParser(description="Thelivu RAG evaluation")
    parser.add_argument(
        "--output", "-o",
        type    = Path,
        default = Path(__file__).parent / "results_baseline.json",
        help    = "Path to write results JSON (default: eval/results_baseline.json)",
    )
    args = parser.parse_args()
    results_path: Path = args.output

    logging.basicConfig(
        level  = logging.WARNING,
        format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("ERROR: GROQ_API_KEY not set in .env")
        sys.exit(1)

    eval_set: list[dict] = json.loads(EVAL_SET_PATH.read_text())
    client   = AsyncGroq(api_key=api_key)

    print(f"Running evaluation on {len(eval_set)} queries...")
    t0 = time.perf_counter()

    results: list[dict] = []
    for i, entry in enumerate(eval_set, start=1):
        print(f"  [{i:>2}/{len(eval_set)}] {entry['id']} — {entry['query'][:55]}...")
        result = await evaluate_query(client, entry)
        results.append(result)

    elapsed = time.perf_counter() - t0
    agg     = aggregate(results)

    # Save results
    results_path.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "metadata": {
            "judge_model":  JUDGE_MODEL,
            "embeddings":   "all-MiniLM-L6-v2",
            "top_k":        TOP_K,
            "elapsed_s":    round(elapsed, 1),
        },
        "aggregate": agg,
        "queries":   results,
    }
    results_path.write_text(json.dumps(output, indent=2))
    print(f"\nResults saved to {results_path}")

    print_report(results, agg)


if __name__ == "__main__":
    asyncio.run(main())
