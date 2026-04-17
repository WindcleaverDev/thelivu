"""agent/reranker.py — Cross-encoder reranking for two-stage retrieval.

Stage 1: dense retrieval (bi-encoder MiniLM) for recall — top 20-32 candidates.
Stage 2: cross-encoder reranking for precision — re-scores each (query, chunk)
pair jointly, returns top 10.

Model: cross-encoder/ms-marco-MiniLM-L-6-v2
  - 80MB, Apache 2.0, trained on MS MARCO passage ranking
  - ~1-2s on CPU for 20-32 pairs — acceptable latency
  - No GPU needed, fully local, no API cost
"""
from __future__ import annotations

import logging

from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
TEXT_LIMIT = 512   # cross-encoder token budget; truncate display_text here

# Cached at module level — loaded once on first call
_reranker: CrossEncoder | None = None


def get_reranker() -> CrossEncoder:
    """Load cross-encoder model once and cache for the process lifetime."""
    global _reranker
    if _reranker is None:
        logger.info("Loading cross-encoder model %s...", MODEL_NAME)
        _reranker = CrossEncoder(MODEL_NAME)
        logger.info("Cross-encoder loaded")
    return _reranker


def rerank(
    query:  str,
    chunks: list[dict],
    top_n:  int = 10,
) -> list[dict]:
    """Rerank chunks using cross-encoder. Returns top_n most relevant chunks."""
    if not chunks:
        return chunks

    reranker = get_reranker()

    # Build (query, text) pairs — use display_text, truncated to model limit
    pairs = [
        [query, (chunk["metadata"].get("display_text") or chunk.get("document", ""))[:TEXT_LIMIT]]
        for chunk in chunks
    ]

    scores = reranker.predict(pairs)

    scored = sorted(
        zip(scores, chunks),
        key=lambda x: x[0],
        reverse=True,
    )

    result = []
    for score, chunk in scored[:top_n]:
        chunk["metadata"]["rerank_score"] = float(score)
        result.append(chunk)

    logger.debug("rerank: scored %d chunks, returning top %d", len(chunks), len(result))
    return result
