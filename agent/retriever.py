from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import chromadb

from agent.reranker import rerank
from agent.state import GraphState

logger = logging.getLogger(__name__)

DB_DIR          = Path(__file__).parent.parent / "db"
COLLECTION_NAME = "thelivu"

RETRIEVAL_CONFIG: dict[str, dict] = {
    "factual":     {"n_results": 20, "strategy": "similarity"},
    "temporal":    {"n_results": 8,  "strategy": "per_lok_sabha"},   # 8×4=32 candidates
    "comparative": {"n_results": 8,  "strategy": "per_lok_sabha"},   # 8×4=32 candidates
    "exploratory": {"n_results": 20, "strategy": "similarity"},
    "filtered":    {"n_results": 20, "strategy": "similarity"},
}

RERANK_TOP_N = 10   # final chunks returned to synthesiser after reranking

LOK_SABHAS = ["13", "14", "15", "16"]


def _get_collection() -> chromadb.Collection:
    """Open the ChromaDB collection from disk."""
    client = chromadb.PersistentClient(path=str(DB_DIR))
    return client.get_collection(COLLECTION_NAME)


def _build_where(conditions: dict[str, str]) -> dict | None:
    """Build a ChromaDB where clause from a flat {field: value} dict.

    Returns None when there are no conditions (omit where entirely).
    Returns a single equality filter for one condition.
    Returns an $and compound filter for two or more conditions.
    Never returns an empty dict — ChromaDB rejects where={}.
    """
    items = [(k, v) for k, v in conditions.items() if v is not None]
    if not items:
        return None
    if len(items) == 1:
        k, v = items[0]
        return {k: v}
    return {"$and": [{k: v} for k, v in items]}


def _parse_results(results: dict) -> list[dict]:
    """Flatten a ChromaDB query result dict into a list of chunk dicts."""
    chunks = []
    ids        = results.get("ids",        [[]])[0]
    documents  = results.get("documents",  [[]])[0]
    metadatas  = results.get("metadatas",  [[]])[0]
    distances  = results.get("distances",  [[]])[0]

    for chunk_id, doc, meta, dist in zip(ids, documents, metadatas, distances):
        chunks.append({
            "id":       chunk_id,
            "document": doc,
            "metadata": meta,
            "distance": dist,
        })
    return chunks


def _query_similarity(
    collection: chromadb.Collection,
    query: str,
    n_results: int,
    filters: dict,
) -> list[dict]:
    """Single cosine-similarity query; apply all available filters if set."""
    conditions: dict[str, str] = {}
    if filters.get("ministry"):
        conditions["ministry"] = filters["ministry"]
    if filters.get("lok_sabha_number"):
        conditions["lok_sabha_number"] = filters["lok_sabha_number"]
    if filters.get("state"):
        conditions["state"] = filters["state"]
    if filters.get("party"):
        conditions["party"] = filters["party"]

    where = _build_where(conditions)
    kwargs: dict = {"query_texts": [query], "n_results": n_results,
                    "include": ["documents", "metadatas", "distances"]}
    if where:
        kwargs["where"] = where

    logger.debug("_query_similarity: where=%r n_results=%d", where, n_results)
    try:
        results = _parse_results(collection.query(**kwargs))
    except Exception as e:
        logger.warning("_query_similarity: ChromaDB raised %s: %s", type(e).__name__, e)
        return []
    logger.debug("_query_similarity: returned %d chunks", len(results))
    if len(results) == 0:
        logger.warning("_query_similarity: ChromaDB returned 0 results for where=%r", where)
    return results


def _query_per_lok_sabha(
    collection: chromadb.Collection,
    query: str,
    n_results: int,
    filters: dict,
) -> list[dict]:
    """Four queries, one per Lok Sabha; merge ministry filter if present.

    Ignores any lok_sabha_number filter from the classifier — we iterate all terms.
    Deduplicates by id and sorts chronologically by date.
    """
    seen:   set[str]   = set()
    chunks: list[dict] = []

    for ls in LOK_SABHAS:
        conditions: dict[str, str] = {"lok_sabha_number": ls}
        if filters.get("ministry"):
            conditions["ministry"] = filters["ministry"]
        if filters.get("state"):
            conditions["state"] = filters["state"]
        if filters.get("party"):
            conditions["party"] = filters["party"]

        where = _build_where(conditions)
        kwargs: dict = {"query_texts": [query], "n_results": n_results,
                        "include": ["documents", "metadatas", "distances"]}
        if where:
            kwargs["where"] = where

        logger.debug("_query_per_lok_sabha: ls=%s where=%r n_results=%d", ls, where, n_results)
        try:
            batch = _parse_results(collection.query(**kwargs))
        except Exception as e:
            logger.warning("_query_per_lok_sabha: ls=%s ChromaDB raised %s: %s", ls, type(e).__name__, e)
            continue
        logger.debug("_query_per_lok_sabha: ls=%s returned %d chunks", ls, len(batch))
        if len(batch) == 0:
            logger.warning("_query_per_lok_sabha: ChromaDB returned 0 results for where=%r", where)
            continue
        for chunk in batch:
            if chunk["id"] not in seen:
                seen.add(chunk["id"])
                chunks.append(chunk)

    # Sort chronologically so temporal/comparative context reads in order
    chunks.sort(key=lambda c: c["metadata"].get("date", ""))
    return chunks


async def retrieve(state: GraphState) -> GraphState:
    """Retrieve relevant chunks from ChromaDB based on query type and classifier filters."""
    query      = state["query"]
    query_type = state.get("query_type", "exploratory")
    filters    = state.get("filters", {}) or {}

    config    = RETRIEVAL_CONFIG.get(query_type, RETRIEVAL_CONFIG["exploratory"])
    strategy  = config["strategy"]
    n_results = config["n_results"]

    logger.debug("retrieve: type=%s strategy=%s n=%d filters=%r",
                 query_type, strategy, n_results, filters)

    collection = await asyncio.to_thread(_get_collection)

    if strategy == "per_lok_sabha":
        chunks = await asyncio.to_thread(
            _query_per_lok_sabha, collection, query, n_results, filters
        )
    else:
        chunks = await asyncio.to_thread(
            _query_similarity, collection, query, n_results, filters
        )

    logger.debug("retrieve: %d candidates before reranking", len(chunks))

    # Rerank candidates — cross-encoder re-scores each (query, chunk) pair
    chunks = await asyncio.to_thread(rerank, query, chunks, RERANK_TOP_N)

    logger.debug("retrieve: returned %d chunks after reranking", len(chunks))
    return {**state, "chunks": chunks, "retrieval_mode": "dense+rerank", "reranking_applied": True}
