#!/usr/bin/env python3
"""Split Sansad link resolver output into production and review files.

The resolver intentionally keeps three statuses:
`matched`, `ambiguous`, and `no_match`.

This utility applies the enrichment policy:
- promote only `matched` rows into the production link file
- send unresolved rows to a separate audit file
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Load a JSONL file into memory."""
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """Write records to JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_summary(path: Path, counts: dict[str, int], total: int) -> None:
    """Write a small JSON summary next to an output file."""
    summary_path = path.with_suffix(".summary.json")
    payload = {
        "output": str(path),
        "total": total,
        "counts": dict(sorted(counts.items())),
    }
    summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def split_file(path: Path) -> tuple[Path, Path]:
    """Split one resolver output file into matched and review JSONL files."""
    records = load_jsonl(path)
    matched = [record for record in records if record.get("status") == "matched"]
    review = [record for record in records if record.get("status") != "matched"]

    stem = path.with_suffix("")
    matched_path = stem.with_name(f"{stem.name}.matched.jsonl")
    review_path = stem.with_name(f"{stem.name}.review.jsonl")

    write_jsonl(matched_path, matched)
    write_jsonl(review_path, review)

    matched_counts: dict[str, int] = defaultdict(int)
    review_counts: dict[str, int] = defaultdict(int)
    for record in matched:
        matched_counts[record.get("status", "unknown")] += 1
    for record in review:
        review_counts[record.get("status", "unknown")] += 1

    write_summary(matched_path, matched_counts, len(matched))
    write_summary(review_path, review_counts, len(review))

    print(f"{path}: {len(matched):,} matched -> {matched_path}")
    print(f"{path}: {len(review):,} review   -> {review_path}")

    return matched_path, review_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Split Sansad resolver output into production and audit files"
    )
    parser.add_argument("paths", nargs="+", type=Path, help="Resolver JSONL files to split")
    args = parser.parse_args()

    for path in args.paths:
        split_file(path)


if __name__ == "__main__":
    main()
