from __future__ import annotations

import os
import time
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.logger import run as agent_run
from api.cache import CACHE_VERSION, get_cached_response, set_cached_response

app = FastAPI(title="Thelivu API", version="0.1.0")

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "THELIVU_CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1_000)
    use_cache: bool = True


def _build_sources(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Return structured citation data for API clients."""
    sources: list[dict[str, Any]] = []
    for citation in result.get("chunk_citations", []) or []:
        sources.append(
            {
                "index": citation.get("index"),
                "title": citation.get("title", ""),
                "ministry": citation.get("ministry", ""),
                "date": citation.get("date", ""),
                "lok_sabha_number": citation.get("lok_sabha_number", ""),
                "mp_name": citation.get("mp_name", ""),
                "party": citation.get("party", ""),
                "state": citation.get("state", ""),
                "question_type": citation.get("question_type", ""),
                "source_url": citation.get("source_url", ""),
                "source_link_status": citation.get("source_link_status", ""),
                "excerpt": citation.get("excerpt", ""),
            }
        )
    return sources


def _build_response(
    *,
    query: str,
    result: dict[str, Any],
    latency_ms: int,
    cache_hit: bool,
) -> dict[str, Any]:
    """Build the public API response shape from graph state."""
    return {
        "query": query,
        "sanitized_query": result.get("query", query),
        "answer": result.get("final_answer", ""),
        "sources": _build_sources(result),
        "guardrails": {
            "status": result.get("guardrail_status", ""),
            "reason": result.get("guardrail_reason", ""),
            "flags": result.get("guardrail_flags", []),
            "retrieval_confidence": result.get("retrieval_confidence", ""),
        },
        "llm": {
            "used": result.get("llm_used", ""),
            "fallback_reason": result.get("fallback_reason"),
            "classification_llm": result.get("classification_llm", ""),
        },
        "retrieval": {
            "query_type": result.get("query_type", ""),
            "filters": result.get("filters", {}),
            "chunks": len(result.get("chunks", []) or []),
            "mode": result.get("retrieval_mode", ""),
            "fallbacks": result.get("retrieval_fallbacks", []),
        },
        "cache": {
            "hit": cache_hit,
            "version": CACHE_VERSION,
        },
        "latency_ms": latency_ms,
    }


@app.get("/health")
async def health() -> dict[str, str]:
    """Basic deployment health check."""
    return {"status": "ok", "service": "thelivu-api"}


@app.get("/")
async def root() -> dict[str, Any]:
    """Small root response for hosted Space landing checks."""
    return {
        "service": "thelivu-api",
        "status": "ok",
        "endpoints": {
            "health": "/health",
            "query": "/query",
        },
    }


@app.post("/query")
async def query(request: QueryRequest) -> dict[str, Any]:
    """Run one question through the RAG graph and return structured JSON."""
    started = time.perf_counter()

    if request.use_cache:
        cached = get_cached_response(request.query)
        if cached:
            cached["cache"]["hit"] = True
            cached["latency_ms"] = round((time.perf_counter() - started) * 1000)
            return cached

    result = await agent_run(request.query)
    latency_ms = round((time.perf_counter() - started) * 1000)
    response = _build_response(
        query=request.query,
        result=result,
        latency_ms=latency_ms,
        cache_hit=False,
    )

    if request.use_cache and response["llm"]["used"] != "":
        set_cached_response(request.query, response)

    return response
