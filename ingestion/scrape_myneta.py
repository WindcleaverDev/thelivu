#!/usr/bin/env python3
"""Scrape candidate data from myneta.info and save to data/candidates.csv."""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

from curl_cffi import requests
from bs4 import BeautifulSoup

# ── swap this one constant to switch elections ────────────────────────────────
ELECTION_KEY = "TamilNadu2021"

BASE_URL = f"https://myneta.info/{ELECTION_KEY}"
DATA_DIR = Path(__file__).parent.parent / "data"
CSV_PATH = DATA_DIR / "candidates.csv"
DELAY = 2  # seconds between every HTTP request — do not lower

CSV_FIELDS = [
    "candidate_id",
    "name",
    "party",
    "constituency",
    "district",
    "criminal_cases_count",
    "education",
    "total_assets",
    "total_liabilities",
    "affidavit_url",
]


def parse_rupees(value: str) -> int:
    """Convert 'Rs 1,46,71,830 ~1 Crore+' to a plain integer; return 0 for blank/Nil."""
    if not value:
        return 0
    if value.strip().lower() in ("nil", "n/a", "-", ""):
        return 0
    # Truncate at '~' to drop the approximate label (e.g. '~1 Crore+')
    # which would otherwise contribute stray digits
    precise = value.split("~")[0]
    digits = re.sub(r"[^\d]", "", precise)
    return int(digits) if digits else 0


def load_existing_ids(csv_path: Path) -> set[int]:
    """Return the set of candidate_ids already saved in the CSV for idempotent re-runs."""
    if not csv_path.exists():
        return set()
    with csv_path.open(newline="", encoding="utf-8") as f:
        return {int(row["candidate_id"]) for row in csv.DictReader(f)}


def get_constituencies(session: requests.Session) -> list[tuple[str, str, int]]:
    """Fetch the main page and return (district, constituency_name, constituency_id) tuples."""
    resp = session.get(f"{BASE_URL}/")
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    results: list[tuple[str, str, int]] = []

    # Each district is a <div class="w3-dropdown-click w3-block">.
    # The district name is in a <button class="dropbtnJS"> (direct text, ignoring the caret span).
    # Constituency links live in the sibling <div class="w3-dropdown-content">.
    for dropdown in soup.find_all("div", class_="w3-dropdown-click"):
        btn = dropdown.find("button", class_="dropbtnJS")
        if not btn:
            continue

        # Direct text node inside the button (excludes the <span> caret icon)
        district_text = btn.find(string=True, recursive=False)
        if not district_text:
            continue
        district = district_text.strip().title()

        content = dropdown.find("div", class_="w3-dropdown-content")
        if not content:
            continue

        for link in content.find_all("a", href=re.compile(r"constituency_id=\d+")):
            m = re.search(r"constituency_id=(\d+)", link["href"])
            if not m:
                continue
            cname = link.get_text(strip=True).title()
            results.append((district, cname, int(m.group(1))))

    # Deduplicate by constituency_id (shouldn't be needed but defensive)
    seen: set[int] = set()
    unique: list[tuple[str, str, int]] = []
    for item in results:
        if item[2] not in seen:
            seen.add(item[2])
            unique.append(item)

    return unique


def scrape_constituency(
    district: str,
    constituency: str,
    constituency_id: int,
    existing_ids: set[int],
) -> list[dict]:
    """Scrape all candidate rows from one constituency page; skip ids already in CSV."""
    url = f"{BASE_URL}/index.php?action=show_candidates&constituency_id={constituency_id}"
    # Fresh session per request: the server throttles on reused sessions
    with requests.Session(impersonate="chrome110") as session:
        resp = session.get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # Locate the candidates table by its column headers
    target_table = None
    for table in soup.find_all("table"):
        header_texts = [th.get_text(strip=True).lower() for th in table.find_all("th")]
        if "candidate" in header_texts and "party" in header_texts:
            target_table = table
            break

    if not target_table:
        print(f"  WARNING: no candidates table found for {constituency}")
        return []

    # Build column-name → index map; fall back to positional defaults
    headers = [th.get_text(strip=True).lower() for th in target_table.find_all("th")]
    col: dict[str, int] = {h: i for i, h in enumerate(headers)}

    IDX_CAND   = col.get("candidate", 1)
    IDX_PARTY  = col.get("party", 2)
    IDX_CASES  = col.get("criminal cases", 3)
    IDX_EDU    = col.get("education", 4)
    IDX_ASSETS = col.get("total assets", 6)
    IDX_LIAB   = col.get("liabilities", 7)

    candidates: list[dict] = []

    for row in target_table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) <= IDX_ASSETS:
            continue

        link = cells[IDX_CAND].find("a", href=re.compile(r"candidate_id=\d+"))
        if not link:
            continue

        m = re.search(r"candidate_id=(\d+)", link["href"])
        if not m:
            continue

        cid = int(m.group(1))
        if cid in existing_ids:
            continue

        def cell(idx: int) -> str:
            """Return stripped text of a cell by index, or empty string if out of range."""
            return cells[idx].get_text(strip=True) if idx < len(cells) else ""

        criminal_raw = cell(IDX_CASES)
        try:
            cases = int(re.sub(r"[^\d]", "", criminal_raw) or "0")
        except ValueError:
            cases = 0

        candidates.append({
            "candidate_id": cid,
            "name": link.get_text(strip=True),
            "party": cell(IDX_PARTY),
            "constituency": constituency,
            "district": district,
            "criminal_cases_count": cases,
            "education": cell(IDX_EDU),
            "total_assets": parse_rupees(cell(IDX_ASSETS)),
            "total_liabilities": parse_rupees(cell(IDX_LIAB)),
            "affidavit_url": (
                f"https://myneta.info/{ELECTION_KEY}/candidate.php?candidate_id={cid}"
            ),
        })

    return candidates


def write_rows(csv_path: Path, rows: list[dict], write_header: bool) -> None:
    """Append rows to the CSV file; write the header only when creating a new file."""
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def main(test_mode: bool = False) -> None:
    """Orchestrate the full scrape: constituencies → candidates → CSV."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    existing_ids = load_existing_ids(CSV_PATH)
    print(f"Loaded {len(existing_ids)} existing candidate IDs from CSV")

    print("Fetching constituency list...")
    time.sleep(DELAY)
    with requests.Session(impersonate="chrome110") as session:
        constituencies = get_constituencies(session)

    if not constituencies:
        print("ERROR: no constituencies found — check the main page structure")
        sys.exit(1)

    if test_mode:
        constituencies = constituencies[:5]
        print(f"TEST MODE: limiting to first 5 constituencies")

    total = len(constituencies)
    print(f"Found {total} constituencies to scrape\n")

    write_header = not CSV_PATH.exists()
    total_written = 0

    for i, (district, cname, cid) in enumerate(constituencies, 1):
        print(f"[{i:3}/{total}] Scraping: {cname} ({district})...", end="  ", flush=True)
        time.sleep(DELAY)

        try:
            rows = scrape_constituency(district, cname, cid, existing_ids)
        except requests.RequestException as e:
            print(f"ERROR: {e}")
            continue

        if rows:
            write_rows(CSV_PATH, rows, write_header=write_header)
            write_header = False
            for row in rows:
                existing_ids.add(row["candidate_id"])
            total_written += len(rows)
            print(f"{len(rows)} candidates")
        else:
            print("0 new")

    print(f"\nDone. {total_written} new candidates written to {CSV_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape myneta.info candidate data")
    parser.add_argument(
        "--test",
        action="store_true",
        help="Scrape first 5 constituencies only (sanity check before full run)",
    )
    args = parser.parse_args()
    main(test_mode=args.test)
