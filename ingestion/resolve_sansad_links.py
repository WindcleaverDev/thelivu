#!/usr/bin/env python3
"""Resolve current Sansad eLibrary links for TCPD question records.

The resolver is conservative:
1. Fetch public eLibrary discovery records for each sitting date.
2. Build exact metadata keys from eLibrary:
   lok_sabha_number + question_type + question_number.
3. Match TCPD rows only when that key resolves to one item.

Output is JSONL so the run is resumable and easy to audit.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"
TSV_PATH = DATA_DIR / "raw" / "tcpd_ipd.tsv"
OUT_DIR = DATA_DIR / "source_links"
CACHE_DIR = OUT_DIR / "cache"

DISCOVERY_URL = "https://elibrary.sansad.in/server/api/discover/search/objects"
ELIBRARY_PREFIX = "https://elibrary.sansad.in/handle/"
USER_AGENT = "thelivu-link-resolver/0.1"

PAGE_SIZE = 100
REQUEST_DELAY_S = 0.2
MAX_RETRIES = 3

QNUM_RE = re.compile(
    r"(?:STARRED|UNSTARRED)\s+QUESTION\s+NO\.?\s*(\d+)",
    re.IGNORECASE,
)


def parse_date(raw: str) -> str:
    """Convert TCPD date values to YYYY-MM-DD."""
    return raw[:10] if raw else ""


def normalise_question_type(raw: str | None) -> str:
    """Normalise question type for matching."""
    return (raw or "").strip().lower()


def normalise_title(raw: str | None) -> str:
    """Normalise title for optional ambiguity reduction."""
    return re.sub(r"\s+", " ", (raw or "").strip()).casefold()


def extract_question_number(answer_text: str) -> str | None:
    """Extract parliamentary question number from the ministerial answer."""
    match = QNUM_RE.search(answer_text or "")
    return match.group(1) if match else None


def metadata_value(metadata: dict[str, Any], field: str) -> str | None:
    """Return the first DSpace metadata value for a field."""
    values = metadata.get(field) or []
    if not values:
        return None
    value = values[0].get("value")
    return str(value).strip() if value is not None else None


def metadata_values(metadata: dict[str, Any], field: str) -> list[str]:
    """Return all DSpace metadata values for a field."""
    values = metadata.get(field) or []
    return [
        str(v.get("value")).strip()
        for v in values
        if v.get("value") is not None and str(v.get("value")).strip()
    ]


def load_tcpd_rows(ls_number: str) -> list[dict[str, str]]:
    """Load TCPD rows for one Lok Sabha number."""
    if not TSV_PATH.exists():
        print(f"ERROR: TSV not found at {TSV_PATH}", file=sys.stderr)
        sys.exit(1)

    rows: list[dict[str, str]] = []
    with TSV_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["ls_number"].strip() != ls_number:
                continue
            row["_date"] = parse_date(row["date"])
            row["_question_number"] = extract_question_number(row.get("answer_text", "")) or ""
            rows.append(row)
    return rows


def load_existing_ids(path: Path) -> set[str]:
    """Return TCPD ids already written to an output JSONL."""
    if not path.exists():
        return set()
    ids: set[str] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            ids.add(json.loads(line)["id"])
    return ids


def load_existing_counts(path: Path) -> dict[str, int]:
    """Count statuses already written to an output JSONL."""
    counts: dict[str, int] = defaultdict(int)
    if not path.exists():
        return counts
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            status = json.loads(line).get("status", "unknown")
            counts[status] += 1
    return counts


def request_json(session: requests.Session, params: dict[str, str | int]) -> dict[str, Any]:
    """GET discovery JSON with retries."""
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(DISCOVERY_URL, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
            sleep_for = attempt * 2
            print(f"  request failed ({type(exc).__name__}); retrying in {sleep_for}s")
            time.sleep(sleep_for)
    raise RuntimeError(f"Discovery request failed after {MAX_RETRIES} attempts: {last_error}")


def parse_discovery_objects(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract DSpace item records from a discovery response."""
    return (
        payload.get("_embedded", {})
        .get("searchResult", {})
        .get("_embedded", {})
        .get("objects", [])
    )


def parse_page(payload: dict[str, Any]) -> dict[str, int]:
    """Return DSpace page metadata from a discovery response."""
    return (
        payload.get("_embedded", {})
        .get("searchResult", {})
        .get("page", {})
    )


def fetch_items_for_date_from_network(session: requests.Session, date: str) -> list[dict[str, Any]]:
    """Fetch all public eLibrary discovery items for one date from eLibrary."""
    items: list[dict[str, str]] = []
    page = 0
    total_pages = 1

    while page < total_pages:
        payload = request_json(
            session,
            {
                "f.dateIssued": f"{date},equals",
                "size": PAGE_SIZE,
                "page": page,
            },
        )

        page_meta = parse_page(payload)
        total_pages = int(page_meta.get("totalPages") or 0)
        if total_pages == 0:
            break

        for obj in parse_discovery_objects(payload):
            item = obj.get("_embedded", {}).get("indexableObject", {})
            metadata = item.get("metadata", {})
            handle = item.get("handle") or ""
            uri = metadata_value(metadata, "dc.identifier.uri")
            if not uri and handle:
                uri = ELIBRARY_PREFIX + handle

            items.append(
                {
                    "handle": str(handle),
                    "uuid": str(item.get("uuid") or item.get("id") or ""),
                    "title": str(item.get("name") or ""),
                    "date": metadata_value(metadata, "dc.date.issued") or "",
                    "lok_sabha_number": metadata_value(metadata, "dc.identifier.loksabhanumber") or "",
                    "question_number": metadata_value(metadata, "dc.identifier.questionnumber") or "",
                    "question_type": metadata_value(metadata, "dc.identifier.questiontype") or "",
                    "session_number": metadata_value(metadata, "dc.identifier.sessionnumber") or "",
                    "source_url": uri or "",
                    "ministry": metadata_value(metadata, "dc.relation.ministry") or "",
                    "members": metadata_values(metadata, "dc.contributor.members"),
                }
            )

        page += 1
        time.sleep(REQUEST_DELAY_S)

    return items


def cache_path_for_date(ls_number: str, date: str) -> Path:
    """Return the cache file path for one Lok Sabha/date fetch."""
    return CACHE_DIR / f"ls{ls_number}" / f"{date}.json"


def fetch_items_for_date(
    session: requests.Session,
    *,
    ls_number: str,
    date: str,
    refresh_cache: bool = False,
) -> tuple[list[dict[str, Any]], str]:
    """Fetch eLibrary items for one date, using a local cache when available."""
    cache_path = cache_path_for_date(ls_number, date)
    if cache_path.exists() and not refresh_cache:
        return json.loads(cache_path.read_text(encoding="utf-8")), "cache"

    items = fetch_items_for_date_from_network(session, date)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items, "network"


def build_index(items: list[dict[str, str]]) -> dict[tuple[str, str, str], list[dict[str, str]]]:
    """Index eLibrary items by LS + question type + question number."""
    index: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for item in items:
        key = (
            item["lok_sabha_number"],
            normalise_question_type(item["question_type"]),
            item["question_number"],
        )
        if all(key):
            index[key].append(item)
    return index


def build_title_index(items: list[dict[str, Any]]) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    """Index eLibrary items by LS + question type + normalised title."""
    index: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        key = (
            item["lok_sabha_number"],
            normalise_question_type(item["question_type"]),
            normalise_title(item["title"]),
        )
        if all(key):
            index[key].append(item)
    return index


def normalise_name(raw: str | None) -> str:
    """Normalise a member name for loose overlap checks."""
    return re.sub(r"[^a-z0-9]+", " ", (raw or "").casefold()).strip()


def candidate_payload(candidate: dict[str, Any]) -> dict[str, Any]:
    """Return compact candidate data for ambiguous audit records."""
    return {
        "source_url": candidate["source_url"],
        "title": candidate["title"],
        "handle": candidate["handle"],
        "question_number": candidate["question_number"],
        "session_number": candidate["session_number"],
        "members": candidate.get("members", []),
    }


def reduce_candidates(row: dict[str, str], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reduce title matches using ministry and MP names when possible."""
    if len(candidates) <= 1:
        return candidates

    ministry = (row.get("ministry") or "").strip().casefold()
    if ministry:
        ministry_matches = [
            c for c in candidates
            if (c.get("ministry") or "").strip().casefold() == ministry
        ]
        if len(ministry_matches) == 1:
            return ministry_matches
        if ministry_matches:
            candidates = ministry_matches

    row_members = {
        normalise_name(name)
        for name in re.split(r",| and ", row.get("member") or "", flags=re.IGNORECASE)
        if normalise_name(name)
    }
    if row_members:
        member_matches = []
        for candidate in candidates:
            candidate_members = {normalise_name(name) for name in candidate.get("members", [])}
            if row_members & candidate_members:
                member_matches.append(candidate)
        if len(member_matches) == 1:
            return member_matches
        if member_matches:
            candidates = member_matches

    return candidates


def matched_record(
    row: dict[str, str],
    base: dict[str, Any],
    item: dict[str, Any],
    *,
    match_method: str,
) -> dict[str, Any]:
    """Build a matched output record."""
    return {
        **base,
        "status": "matched",
        "question_number": base.get("question_number") or item["question_number"],
        "source_url": item["source_url"],
        "handle": item["handle"],
        "dspace_uuid": item["uuid"],
        "session_number": item["session_number"],
        "elibrary_title": item["title"],
        "elibrary_ministry": item["ministry"],
        "elibrary_members": item.get("members", []),
        "match_method": match_method,
        "confidence": "high",
    }


def match_row(
    row: dict[str, str],
    question_index: dict[tuple[str, str, str], list[dict[str, Any]]],
    title_index: dict[tuple[str, str, str], list[dict[str, Any]]],
) -> dict[str, Any]:
    """Resolve one TCPD row against a per-date eLibrary index."""
    question_number = row.get("_question_number") or ""
    base = {
        "id": row["id"],
        "lok_sabha_number": row["ls_number"].strip(),
        "date": row["_date"],
        "question_type": row["question_type"].strip(),
        "question_number": question_number,
        "title": row["subject"].strip(),
        "mp_name": row["member"].strip(),
        "legacy_source_url": row["link"].strip(),
    }

    if question_number:
        key = (
            row["ls_number"].strip(),
            normalise_question_type(row["question_type"]),
            question_number,
        )
        candidates = reduce_candidates(row, question_index.get(key, []))
        if len(candidates) == 1:
            return matched_record(
                row,
                base,
                candidates[0],
                match_method="date_ls_question_type_question_number",
            )
        if len(candidates) > 1:
            return {
                **base,
                "status": "ambiguous",
                "candidate_count": len(candidates),
                "candidates": [candidate_payload(c) for c in candidates[:5]],
            }

    title_key = (
        row["ls_number"].strip(),
        normalise_question_type(row["question_type"]),
        normalise_title(row["subject"]),
    )
    candidates = reduce_candidates(row, title_index.get(title_key, []))
    if len(candidates) == 1:
        return matched_record(
            row,
            base,
            candidates[0],
            match_method="date_ls_question_type_title",
        )
    if len(candidates) > 1:
        return {
            **base,
            "status": "ambiguous",
            "candidate_count": len(candidates),
            "candidates": [candidate_payload(c) for c in candidates[:5]],
        }

    return {**base, "status": "no_match"}


def write_summary(path: Path, counts: dict[str, int], total: int) -> None:
    """Write a small JSON summary next to the JSONL output."""
    summary_path = path.with_suffix(".summary.json")
    payload = {
        "output": str(path),
        "total": total,
        "counts": dict(sorted(counts.items())),
    }
    summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve current Sansad eLibrary links")
    parser.add_argument("--ls", default="16", help="Lok Sabha number to resolve")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSONL path. Defaults to data/source_links/sansad_links_ls{N}.jsonl",
    )
    parser.add_argument(
        "--refresh-cache",
        action="store_true",
        help="Refetch date-level eLibrary records even when cached.",
    )
    args = parser.parse_args()

    output_path = args.output or OUT_DIR / f"sansad_links_ls{args.ls}.jsonl"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = load_tcpd_rows(args.ls)
    existing_ids = load_existing_ids(output_path)
    existing_counts = load_existing_counts(output_path)
    rows_to_process = [row for row in rows if row["id"] not in existing_ids]

    print(f"Loaded {len(rows):,} TCPD rows for LS{args.ls}")
    print(f"Already resolved: {len(existing_ids):,}")
    print(f"Remaining: {len(rows_to_process):,}")
    print(f"Output: {output_path}")

    if not rows_to_process:
        print("Nothing to do.")
        return

    by_date: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows_to_process:
        by_date[row["_date"]].append(row)

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    counts: dict[str, int] = defaultdict(int, existing_counts)
    processed = len(existing_ids)

    with output_path.open("a", encoding="utf-8") as out:
        for i, date in enumerate(sorted(by_date), start=1):
            date_rows = by_date[date]
            print(f"[{i:>3}/{len(by_date):>3}] {date}: {len(date_rows):>4} TCPD rows", flush=True)

            items, source = fetch_items_for_date(
                session,
                ls_number=args.ls,
                date=date,
                refresh_cache=args.refresh_cache,
            )
            question_index = build_index(items)
            title_index = build_title_index(items)
            print(
                f"      {source:<7} {len(items):>4} eLibrary items, "
                f"indexed {len(question_index):>4} question keys, "
                f"{len(title_index):>4} title keys"
            )

            for row in date_rows:
                record = match_row(row, question_index, title_index)
                counts[record["status"]] += 1
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                processed += 1

            out.flush()
            write_summary(output_path, counts, processed)

    print("\nDone.")
    print(f"Processed total: {processed:,}")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count:,}")
    write_summary(output_path, counts, processed)


if __name__ == "__main__":
    main()
