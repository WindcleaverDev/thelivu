from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from agent.graph import graph
from agent.state import GraphState

logger = logging.getLogger(__name__)

LOG_DIR  = Path(__file__).parent.parent / "logs"
LOG_PATH = LOG_DIR / "queries.jsonl"


def _build_log_record(result: GraphState, latency_ms: float) -> dict:
    """Extract a flat, serialisable log record from a completed GraphState."""
    filters = {k: v for k, v in (result.get("filters") or {}).items() if v is not None}

    ls_sessions = sorted({
        c["metadata"].get("lok_sabha_number", "")
        for c in result.get("chunks", [])
        if c.get("metadata", {}).get("lok_sabha_number")
    })

    return {
        "ts":                 datetime.now(timezone.utc).isoformat(),
        "query":              result.get("query", ""),
        "original_query":     result.get("original_query", result.get("query", "")),
        "query_type":         result.get("query_type", ""),
        "filters":            filters,
        "classification_llm": result.get("classification_llm", ""),
        "guardrail_status":   result.get("guardrail_status", ""),
        "guardrail_reason":   result.get("guardrail_reason", ""),
        "guardrail_flags":    result.get("guardrail_flags", []),
        "retrieval_confidence": result.get("retrieval_confidence", ""),
        "n_chunks":           len(result.get("chunks", [])),
        "ls_sessions":        ls_sessions,
        "llm_used":           result.get("llm_used", ""),
        "fallback_reason":    result.get("fallback_reason"),
        "answer_length":      len(result.get("final_answer", "")),
        "latency_ms":         round(latency_ms),
    }


def _append_log(record: dict) -> None:
    """Append one JSON record to logs/queries.jsonl."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


async def run(query: str) -> GraphState:
    """Invoke the full graph, log the result, and return the completed state."""
    t0     = time.perf_counter()
    result = await graph.ainvoke({"query": query})
    latency_ms = (time.perf_counter() - t0) * 1000

    record = _build_log_record(result, latency_ms)
    _append_log(record)

    logger.info(
        "query=%r type=%s guardrail=%s confidence=%s chunks=%d llm=%s fallback=%s latency=%.0fms",
        record["query"][:60],
        record["query_type"],
        record["guardrail_status"],
        record["retrieval_confidence"],
        record["n_chunks"],
        record["llm_used"],
        record["fallback_reason"] or "none",
        record["latency_ms"],
    )

    return result
