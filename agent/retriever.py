from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import chromadb

from agent.reranker import rerank
from agent.state import GraphState

logger = logging.getLogger(__name__)

DB_DIR          = Path(os.getenv("THELIVU_DB_DIR", Path(__file__).parent.parent / "db"))
COLLECTION_NAME = "thelivu"

RETRIEVAL_CONFIG: dict[str, dict] = {
    "factual":     {"n_results": 20, "strategy": "similarity"},
    "temporal":    {"n_results": 8,  "strategy": "per_lok_sabha"},   # 8×4=32 candidates
    "comparative": {"n_results": 8,  "strategy": "per_lok_sabha"},   # 8×4=32 candidates
    "exploratory": {"n_results": 20, "strategy": "similarity"},
    "filtered":    {"n_results": 20, "strategy": "similarity"},
}

RERANK_TOP_N = 10   # final chunks returned to synthesiser after reranking
MIN_CANDIDATES_BEFORE_FALLBACK = 5
DATE_FILTER_FETCH_MULTIPLIER = 5
MAX_DATE_FILTER_FETCH = 100

LOK_SABHAS = ["13", "14", "15", "16"]


def _get_collection() -> chromadb.Collection:
    """Open the ChromaDB collection from disk."""
    client = chromadb.PersistentClient(path=str(DB_DIR))
    return client.get_collection(COLLECTION_NAME)


def _build_where(clauses: list[dict]) -> dict | None:
    """Build a ChromaDB where clause from a list of filter clauses.

    Returns None when there are no conditions (omit where entirely).
    Returns a single clause for one condition.
    Returns an $and compound filter for two or more conditions.
    Never returns an empty dict — ChromaDB rejects where={}.
    """
    clauses = [c for c in clauses if c]
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _build_filter_clauses(
    filters: dict,
    *,
    lok_sabha_number: str | None = None,
    include_soft_filters: bool = True,
) -> list[dict]:
    """Convert classifier filters into ChromaDB clauses.

    State and party are treated as soft filters because they commonly overfit
    user wording and can starve retrieval. Date filters are applied after the
    Chroma query because Chroma only allows range operators on numeric metadata.
    """
    clauses: list[dict] = []
    if filters.get("ministry"):
        clauses.append({"ministry": filters["ministry"]})

    ls = lok_sabha_number or filters.get("lok_sabha_number")
    if ls:
        clauses.append({"lok_sabha_number": str(ls)})

    if include_soft_filters:
        if filters.get("state"):
            clauses.append({"state": filters["state"]})
        if filters.get("party"):
            clauses.append({"party": filters["party"]})

    return clauses


def _has_date_filter(filters: dict) -> bool:
    """Return True when a classifier supplied date bounds."""
    return bool(filters.get("date_from") or filters.get("date_to"))


def _date_filter_n_results(n_results: int, filters: dict) -> int:
    """Over-fetch when date filtering must happen after Chroma retrieval."""
    if not _has_date_filter(filters):
        return n_results
    return min(max(n_results * DATE_FILTER_FETCH_MULTIPLIER, n_results), MAX_DATE_FILTER_FETCH)


def _apply_date_filters(chunks: list[dict], filters: dict) -> list[dict]:
    """Apply ISO YYYY-MM-DD date bounds to retrieved chunks."""
    date_from = filters.get("date_from")
    date_to = filters.get("date_to")
    if not date_from and not date_to:
        return chunks

    filtered: list[dict] = []
    for chunk in chunks:
        date = chunk.get("metadata", {}).get("date", "")
        if not date:
            continue
        if date_from and date < date_from:
            continue
        if date_to and date > date_to:
            continue
        filtered.append(chunk)
    return filtered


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
    *,
    include_soft_filters: bool = True,
) -> list[dict]:
    """Single cosine-similarity query; apply all available filters if set."""
    where = _build_where(_build_filter_clauses(filters, include_soft_filters=include_soft_filters))
    query_n = _date_filter_n_results(n_results, filters)
    kwargs: dict = {"query_texts": [query], "n_results": query_n,
                    "include": ["documents", "metadatas", "distances"]}
    if where:
        kwargs["where"] = where

    logger.debug("_query_similarity: where=%r n_results=%d", where, query_n)
    try:
        results = _apply_date_filters(_parse_results(collection.query(**kwargs)), filters)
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
    *,
    include_soft_filters: bool = True,
) -> list[dict]:
    """Four queries, one per Lok Sabha; merge ministry filter if present.

    Ignores any lok_sabha_number filter from the classifier — we iterate all terms.
    Deduplicates by id and sorts chronologically by date.
    """
    seen:   set[str]   = set()
    chunks: list[dict] = []

    for ls in LOK_SABHAS:
        where = _build_where(_build_filter_clauses(
            filters,
            lok_sabha_number=ls,
            include_soft_filters=include_soft_filters,
        ))
        query_n = _date_filter_n_results(n_results, filters)
        kwargs: dict = {"query_texts": [query], "n_results": query_n,
                        "include": ["documents", "metadatas", "distances"]}
        if where:
            kwargs["where"] = where

        logger.debug("_query_per_lok_sabha: ls=%s where=%r n_results=%d", ls, where, query_n)
        try:
            batch = _apply_date_filters(_parse_results(collection.query(**kwargs)), filters)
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

    fallback_notes: list[str] = []

    if strategy == "per_lok_sabha":
        chunks = await asyncio.to_thread(
            _query_per_lok_sabha, collection, query, n_results, filters
        )
    else:
        chunks = await asyncio.to_thread(
            _query_similarity, collection, query, n_results, filters
        )

    has_soft_filters = bool(filters.get("state") or filters.get("party"))
    if has_soft_filters and len(chunks) < MIN_CANDIDATES_BEFORE_FALLBACK:
        logger.info(
            "retrieve: only %d candidates with state/party filters; retrying without soft filters",
            len(chunks),
        )
        fallback_notes.append("Dropped state/party filters because they returned too few candidates.")
        if strategy == "per_lok_sabha":
            chunks = await asyncio.to_thread(
                _query_per_lok_sabha,
                collection,
                query,
                n_results,
                filters,
                include_soft_filters=False,
            )
        else:
            chunks = await asyncio.to_thread(
                _query_similarity,
                collection,
                query,
                n_results,
                filters,
                include_soft_filters=False,
            )

    logger.debug("retrieve: %d candidates before reranking", len(chunks))

    # Rerank candidates — cross-encoder re-scores each (query, chunk) pair
    chunks = await asyncio.to_thread(rerank, query, chunks, RERANK_TOP_N)

    logger.debug("retrieve: returned %d chunks after reranking", len(chunks))
    return {
        **state,
        "chunks": chunks,
        "retrieval_mode": "dense+rerank",
        "reranking_applied": True,
        "retrieval_fallbacks": fallback_notes,
    }
