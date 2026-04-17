#!/usr/bin/env python3
"""Fetch Lok Sabha 16-18 Q&A records from Internet Archive and save as JSON."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import requests

# ── Archive.org endpoints ─────────────────────────────────────────────────────
SEARCH_URL   = "https://archive.org/advancedsearch.php"
METADATA_URL = "https://archive.org/metadata/{identifier}"
DOWNLOAD_URL = "https://archive.org/download/{identifier}/{filename}"

# ── Query — all ministries, Lok Sabha 16 / 17 / 18, Q&A only ─────────────────
QUERY = 'eparlib_lok_sabha_number:(16 OR 17 OR 18) AND eparlib_type:"Part 1"'

SEARCH_FIELDS = [
    "identifier",
    "eparlib_title",
    "eparlib_date",
    "eparlib_members",
    "eparlib_session_number",
    "eparlib_lok_sabha_number",
    "eparlib_question_type",
    "eparlib_question_number",
    "eparlib_relation_ministry",
]

PAGE_SIZE = 500
OCR_DELAY = 1  # seconds between OCR text fetches — do not lower

DATA_DIR = Path(__file__).parent.parent / "data"
RAW_DIR  = DATA_DIR / "raw"


def load_existing_ids(raw_dir: Path) -> set[str]:
    """Return identifiers already saved to disk for idempotent re-runs."""
    if not raw_dir.exists():
        return set()
    # Stem of "eparlib.nic.in.683223.json" → "eparlib.nic.in.683223"
    return {p.name[: -len(".json")] for p in raw_dir.glob("*.json")}


def search_page(session: requests.Session, start: int) -> tuple[int, list[dict]]:
    """Fetch one page of search results; return (numFound, docs)."""
    resp = session.get(
        SEARCH_URL,
        params={
            "q":      QUERY,
            "fl":     ",".join(SEARCH_FIELDS),
            "output": "json",
            "rows":   PAGE_SIZE,
            "start":  start,
        },
        timeout=30,
    )
    resp.raise_for_status()
    body = resp.json()["response"]
    return body["numFound"], body["docs"]


def get_djvu_filename(session: requests.Session, identifier: str) -> tuple[str | None, str]:
    """Fetch item metadata; return (djvu_txt_filename, source_url)."""
    resp = session.get(METADATA_URL.format(identifier=identifier), timeout=30)
    resp.raise_for_status()
    data = resp.json()

    # Find the plain-text OCR file (e.g. "36010_djvu.txt")
    djvu_file: str | None = None
    for f in data.get("files", []):
        if f.get("name", "").endswith("_djvu.txt"):
            djvu_file = f["name"]
            break

    # Source URL is in the metadata sub-object; fall back to constructing it
    meta = data.get("metadata", {})
    source = meta.get("source") or ""
    if isinstance(source, list):
        source = source[0]
    if not source:
        suffix = identifier.rsplit(".", 1)[-1]
        source = f"https://eparlib.sansad.in/handle/123456789/{suffix}"

    return djvu_file, source


def fetch_ocr_text(session: requests.Session, identifier: str, filename: str) -> str:
    """Download and return the OCR plain text from Archive.org."""
    url = DOWNLOAD_URL.format(identifier=identifier, filename=filename)
    resp = session.get(url, timeout=60, allow_redirects=True)
    if resp.status_code == 404:
        return ""
    resp.raise_for_status()
    return resp.text


def build_record(doc: dict, source_url: str, ocr_text: str) -> dict:
    """Assemble the final JSON record from search metadata + OCR text."""
    identifier = doc["identifier"]
    return {
        "identifier":       identifier,
        "title":            doc.get("eparlib_title", ""),
        "ministry":         doc.get("eparlib_relation_ministry", ""),
        "date":             doc.get("eparlib_date", ""),
        "lok_sabha_number": doc.get("eparlib_lok_sabha_number", ""),
        "session":          doc.get("eparlib_session_number", ""),
        "question_type":    doc.get("eparlib_question_type", ""),
        "question_number":  doc.get("eparlib_question_number", ""),
        "mp_names":         doc.get("eparlib_members", ""),
        "source_url":       source_url,
        "archive_url":      f"https://archive.org/details/{identifier}",
        "ocr_text":         ocr_text,
    }


def save_record(raw_dir: Path, record: dict) -> None:
    """Write a record to data/raw/{identifier}.json."""
    path = raw_dir / f"{record['identifier']}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


def main(test_mode: bool = False) -> None:
    """Orchestrate full fetch: search → metadata → OCR → JSON files."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    existing_ids = load_existing_ids(RAW_DIR)
    print(f"Found {len(existing_ids)} existing records on disk")

    session = requests.Session()
    session.headers["User-Agent"] = "thelivu-parliament-fetcher/1.0 (civic research)"

    # ── Phase 1: collect full record list from search API ────────────────────
    print("Fetching record list from Archive.org search API...")
    all_docs: list[dict] = []
    start = 0
    total: int | None = None

    while True:
        num_found, docs = search_page(session, start)

        if total is None:
            total = num_found
            pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
            print(f"Total records: {total:,}  ({pages} pages of {PAGE_SIZE})")

        all_docs.extend(docs)
        start += PAGE_SIZE

        if not docs or start >= total:
            break
        if test_mode and len(all_docs) >= 5:
            break

    if test_mode:
        all_docs = all_docs[:5]
        print(f"TEST MODE: capped at {len(all_docs)} records")

    # ── Phase 2: fetch metadata + OCR text for new records only ─────────────
    to_fetch = [d for d in all_docs if d["identifier"] not in existing_ids]
    skipped  = len(all_docs) - len(to_fetch)
    print(f"\n{len(to_fetch)} new records to fetch  ({skipped} already cached)\n")

    fetched = 0
    for i, doc in enumerate(to_fetch, 1):
        identifier = doc["identifier"]
        title      = doc.get("eparlib_title", "?")[:55]
        date       = doc.get("eparlib_date", "?")

        print(f"[{i:5}/{len(to_fetch)}] Fetching: {title} ({date})", end="  ", flush=True)

        # Metadata fetch — no delay (Archive.org metadata servers handle this fine)
        try:
            djvu_file, source_url = get_djvu_filename(session, identifier)
        except requests.RequestException as e:
            print(f"METADATA ERROR: {e}")
            continue

        if not djvu_file:
            print("no _djvu.txt — skipping")
            continue

        # OCR fetch — rate-limited as required
        time.sleep(OCR_DELAY)
        try:
            ocr_text = fetch_ocr_text(session, identifier, djvu_file)
        except requests.RequestException as e:
            print(f"OCR ERROR: {e}")
            continue

        record = build_record(doc, source_url, ocr_text)
        save_record(RAW_DIR, record)
        existing_ids.add(identifier)
        fetched += 1
        print(f"saved ({len(ocr_text):,} chars)")

    print(f"\nDone. {fetched} new records written to {RAW_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch Lok Sabha Q&A from Archive.org")
    parser.add_argument("--test", action="store_true", help="Fetch first 5 records only")
    args = parser.parse_args()
    main(test_mode=args.test)
