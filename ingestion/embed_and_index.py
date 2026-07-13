#!/usr/bin/env python3
"""Embed chunks_structured.jsonl with ChromaDB's built-in MiniLM and index into ChromaDB."""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

import chromadb

DATA_DIR    = Path(__file__).parent.parent / "data"
CHUNKS_PATH = DATA_DIR / "chunks" / "chunks_structured.jsonl"
DB_DIR      = Path(__file__).parent.parent / "db"

COLLECTION_NAME = "thelivu"
BATCH_SIZE      = 500


def build_embed_text(chunk: dict) -> str:
    """Build metadata-prefixed text for embedding."""
    meta = chunk["metadata"]

    parts_info = ""
    if meta.get("is_sub_chunk"):
        parts_info = f" | Part {meta['sub_part']} of {meta['total_parts']}"

    prefix = (
        f"Ministry: {meta['ministry']} | "
        f"Date: {meta['date']} | "
        f"LS{meta['lok_sabha_number']} | "
        f"{meta['question_type']}"
        f"{parts_info}"
    )

    return f"{prefix}\n{chunk['text']}"


def sanitise_metadata(meta: dict, display_text: str, answer_length: int) -> dict:
    """Sanitise metadata for ChromaDB storage (str, int, float only — no None/bool/list)."""
    return {
        "title":            str(meta.get("title") or ""),
        "ministry":         str(meta.get("ministry") or ""),
        "date":             str(meta.get("date") or ""),
        "mp_name":          str(meta.get("mp_name") or ""),
        "party":            str(meta.get("party") or ""),
        "state":            str(meta.get("state") or ""),
        "constituency":     str(meta.get("constituency") or ""),
        "question_type":    str(meta.get("question_type") or ""),
        "lok_sabha_number": str(meta.get("lok_sabha_number") or ""),
        "source_url":       str(meta.get("source_url") or ""),
        "legacy_source_url": str(meta.get("legacy_source_url") or ""),
        "source_link_status": str(meta.get("source_link_status") or ""),
        "is_sub_chunk":     int(bool(meta.get("is_sub_chunk", False))),
        "sub_part":         str(meta.get("sub_part") or ""),
        "parent_id":        str(meta.get("parent_id") or ""),
        "total_parts":      int(meta.get("total_parts") or 1),
        "display_text":     display_text,
        "answer_length":    answer_length,
    }


def get_answer_length(chunk_text: str) -> int:
    """Return character count of the answer portion of a chunk's text."""
    _, _, answer = chunk_text.partition("\nA: ")
    return len(answer)


def flush(
    collection: chromadb.Collection,
    ids: list[str],
    documents: list[str],
    metadatas: list[dict],
) -> None:
    """Upsert accumulated batch into ChromaDB and clear the lists in-place."""
    collection.add(ids=ids, documents=documents, metadatas=metadatas)
    ids.clear()
    documents.clear()
    metadatas.clear()


def main() -> None:
    """Read chunks_structured.jsonl line by line, embed via MiniLM, index into ChromaDB."""
    if not CHUNKS_PATH.exists():
        print(f"ERROR: {CHUNKS_PATH} not found — run chunk_structure.py first.")
        sys.exit(1)

    DB_DIR.mkdir(parents=True, exist_ok=True)
    client     = chromadb.PersistentClient(path=str(DB_DIR))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    existing_ids = set(collection.get(include=[])["ids"])
    print(f"Found {len(existing_ids):,} already indexed")

    ids:       list[str]  = []
    documents: list[str]  = []
    metadatas: list[dict] = []

    total_in_file = 0
    newly_indexed = 0
    skipped       = 0
    answer_lengths: list[int] = []

    t_start = time.time()

    with CHUNKS_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            chunk = json.loads(line)
            total_in_file += 1

            if chunk["id"] in existing_ids:
                skipped += 1
                continue

            display_text = chunk["text"]
            answer_len   = get_answer_length(display_text)
            embed_text   = build_embed_text(chunk)
            meta         = sanitise_metadata(chunk["metadata"], display_text, answer_len)

            ids.append(chunk["id"])
            documents.append(embed_text)
            metadatas.append(meta)
            answer_lengths.append(answer_len)
            newly_indexed += 1

            if len(ids) >= BATCH_SIZE:
                flush(collection, ids, documents, metadatas)
                print(f"[{newly_indexed + skipped}/{total_in_file}] indexed...")

    if ids:
        flush(collection, ids, documents, metadatas)

    elapsed  = time.time() - t_start
    total_in = collection.count()

    mean_al   = statistics.mean(answer_lengths)   if answer_lengths else 0
    median_al = statistics.median(answer_lengths) if answer_lengths else 0
    min_al    = min(answer_lengths)               if answer_lengths else 0
    max_al    = max(answer_lengths)               if answer_lengths else 0

    print(f"\n✓ Indexing complete")
    print(f"\nTotal chunks in file:       {total_in_file:>10,}")
    print(f"Skipped (already indexed):  {skipped:>10,}")
    print(f"Newly indexed:              {newly_indexed:>10,}")
    print(f"Total in collection:        {total_in:>10,}")
    print(f"Answer length stats:")
    print(f"  Mean:   {mean_al:>6.0f} chars")
    print(f"  Median: {median_al:>6.0f} chars")
    print(f"  Min:    {min_al:>6,} chars")
    print(f"  Max:    {max_al:>6,} chars")
    print(f"\nTime elapsed: {elapsed / 60:.1f} min")


if __name__ == "__main__":
    main()
