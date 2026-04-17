"""agent/bm25_index.py — BM25 sparse index over ChromaDB display_text fields.

EVALUATED: BM25 hybrid search was investigated to address scheme name acronym
recall gaps (F002 MGNREGA: recall@10=0.30). Finding: dense retrieval already
handles parliamentary terminology well — MGNREGA chunks were being retrieved
correctly. Low F002 recall reflects a query-corpus mismatch, not an acronym gap.
BM25 hybrid added no improvement (baseline 0.86 vs hybrid 0.85).
Kept for reference. Not used in production pipeline.
"""
from __future__ import annotations

import logging
import pickle
from pathlib import Path

import chromadb
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

PICKLE_PATH = Path(__file__).parent.parent / "db" / "bm25_index.pkl"
BATCH_SIZE  = 5_000


def _tokenise(text: str) -> list[str]:
    """Lowercase whitespace tokenisation — no stemming needed."""
    return text.lower().split()


def build_bm25_index(collection: chromadb.Collection) -> tuple[BM25Okapi, list[str]]:
    """Build BM25 index from ChromaDB display_text metadata fields."""
    total = collection.count()
    print(f"Building BM25 index over {total:,} chunks...")

    chunk_ids:  list[str]       = []
    tokenised:  list[list[str]] = []
    offset = 0

    while offset < total:
        batch = collection.get(
            limit   = BATCH_SIZE,
            offset  = offset,
            include = ["metadatas"],
        )
        ids       = batch["ids"]
        metadatas = batch["metadatas"]

        for chunk_id, meta in zip(ids, metadatas):
            text = meta.get("display_text") or ""
            chunk_ids.append(chunk_id)
            tokenised.append(_tokenise(text))

        offset += len(ids)
        print(f"  {offset:>7,} / {total:,} chunks processed...", end="\r")

    print()  # newline after progress
    bm25 = BM25Okapi(tokenised)
    logger.info("BM25 index built over %d chunks", len(chunk_ids))
    return bm25, chunk_ids


def save_bm25_index(bm25: BM25Okapi, chunk_ids: list[str]) -> None:
    """Save BM25 index and chunk IDs to disk as a pickle tuple."""
    PICKLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PICKLE_PATH.open("wb") as f:
        pickle.dump((bm25, chunk_ids), f)
    print(f"BM25 index saved to {PICKLE_PATH}")


def load_bm25_index() -> tuple[BM25Okapi, list[str]] | None:
    """Load BM25 index from pickle. Returns None if file not found."""
    if not PICKLE_PATH.exists():
        return None
    with PICKLE_PATH.open("rb") as f:
        bm25, chunk_ids = pickle.load(f)
    print(f"BM25 index loaded from disk ({len(chunk_ids):,} chunks)")
    return bm25, chunk_ids


def get_or_build_index(
    collection: chromadb.Collection,
) -> tuple[BM25Okapi, list[str]]:
    """Load BM25 index from pickle if it exists, otherwise build and save."""
    cached = load_bm25_index()
    if cached is not None:
        return cached
    bm25, chunk_ids = build_bm25_index(collection)
    save_bm25_index(bm25, chunk_ids)
    return bm25, chunk_ids


def bm25_query(
    bm25:      BM25Okapi,
    chunk_ids: list[str],
    query:     str,
    n:         int = 20,
) -> list[tuple[str, float]]:
    """Query BM25 index. Returns list of (chunk_id, score) sorted descending."""
    tokens = _tokenise(query)
    scores = bm25.get_scores(tokens)
    # pair each id with its score, sort descending, take top n
    ranked = sorted(
        zip(chunk_ids, scores),
        key=lambda x: x[1],
        reverse=True,
    )
    return ranked[:n]
