#!/usr/bin/env python3
"""Load TCPD-IPD TSV into per-chunk JSON files under data/chunks/."""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

from ingestion.source_links import resolve_current_source_url

DATA_DIR    = Path(__file__).parent.parent / "data"
TSV_PATH    = DATA_DIR / "raw" / "tcpd_ipd.tsv"
CHUNKS_DIR  = DATA_DIR / "chunks"
JSONL_PATH  = CHUNKS_DIR / "chunks.jsonl"

# ── Ministry name normalisation ───────────────────────────────────────────────
# Keys: raw names from TSV  |  Values: canonical uppercase name
# Goal: merge renamed ministries so cross-session retrieval works
MINISTRY_MAP: dict[str, str] = {
    # Environment (three variants across LS 13–16)
    "Environment and Forests":                          "ENVIRONMENT AND FORESTS",
    "Environment, Forests and Climate Change":          "ENVIRONMENT AND FORESTS",
    "Environment, Forest and Climate Change":           "ENVIRONMENT AND FORESTS",

    # Coal (split / merged with Mines)
    "Coal":                                             "COAL",
    "Coal and Mines":                                   "COAL",

    # Renewable energy (renamed LS 13→14)
    "Non-conventional Energy Sources":                  "NEW AND RENEWABLE ENERGY",
    "New and Renewable Energy":                         "NEW AND RENEWABLE ENERGY",

    # Agriculture
    "Agriculture":                                      "AGRICULTURE",
    "Agriculture and Farmers Welfare":                  "AGRICULTURE",

    # MSMEs (multiple variants + legacy small industries)
    "Micro, Small and Medium Enterprises":              "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "Micro,small and Medium Enterprises":               "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "Small Scale Industries":                           "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "Small Scale Industries and Rural and Agro Industr":"MICRO, SMALL AND MEDIUM ENTERPRISES",
    "Agro and Rural Industries":                        "MICRO, SMALL AND MEDIUM ENTERPRISES",

    # Finance
    "Finance":                                          "FINANCE",
    "Finance and Company Affairs":                      "FINANCE",

    # Law
    "Law and Justice":                                  "LAW AND JUSTICE",
    "Law , Justice and Company Affairs":                "LAW AND JUSTICE",

    # Corporate / company affairs
    "Company Affairs":                                  "CORPORATE AFFAIRS",
    "Corporate Affairs":                                "CORPORATE AFFAIRS",

    # Consumer affairs
    "Consumer Affairs and Public Distribution":         "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "Consumer Affairs, Food and Public Distribution":   "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",

    # Housing / urban
    "Urban Development":                                "HOUSING AND URBAN AFFAIRS",
    "Urban Development and Poverty Allevation":         "HOUSING AND URBAN AFFAIRS",
    "Housing and Urban Poverty Alleviation":            "HOUSING AND URBAN AFFAIRS",
    "Housing and Urban Affairs":                        "HOUSING AND URBAN AFFAIRS",

    # Personnel / pensions
    "Personnel, Public Grievances and Pensions":        "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",
    "Personnel,public Grievances and Pensions":         "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",

    # Communications / IT
    "Communications":                                   "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "Information Technology":                           "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "Communications and Information Technology":        "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "Electronics and Information Technology":           "COMMUNICATIONS AND INFORMATION TECHNOLOGY",

    # Shipping / surface transport
    "Surface Transport":                                "ROAD TRANSPORT AND HIGHWAYS",
    "Shipping, Road Transport and Highways":            "ROAD TRANSPORT AND HIGHWAYS",
    "Road Transport and Highways":                      "ROAD TRANSPORT AND HIGHWAYS",

    # Skill development
    "Skill Development and Entrepreneurship":           "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",
    "Skill Development, Entrepreneurship,youth Affairs and Sports":
                                                        "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",

    # Mines (standalone ministry, separate from Coal)
    "Mines":                                            "MINES",
    "Mines and Minerals":                               "MINES",

    # Labour
    "Labour":                                           "LABOUR AND EMPLOYMENT",
    "Labour and Employment":                            "LABOUR AND EMPLOYMENT",

    # Overseas / NRI affairs
    "Non-resident Indians Affairs":                     "OVERSEAS INDIAN AFFAIRS",
    "Overseas Indian Affairs":                          "OVERSEAS INDIAN AFFAIRS",

    # HRD (renamed to Education — but not in this corpus)
    "Human Resource Development":                       "HUMAN RESOURCE DEVELOPMENT",

    # Tourism
    "Tourism":                                          "TOURISM",
    "Tourism and Culture":                              "TOURISM",

    # AYUSH
    "Ayurveda,yoga & Naturopathy,unani,siddha and Homeopathy (ayush)": "AYUSH",
}


def normalise_ministry(raw: str) -> str:
    """Return canonical ministry name; fall back to UPPER of input if not mapped."""
    return MINISTRY_MAP.get(raw, raw.upper())


def parse_date(raw: str) -> str:
    """Convert '2017-08-02T00:00:00' or '2017-08-02' to 'YYYY-MM-DD'."""
    return raw[:10] if raw else ""


# ── Text cleaning ─────────────────────────────────────────────────────────────

# Matches "Will the Minister of X be pleased to state" preamble.
# Handles: "Will the PRIME MINISTER", "WITH THE MINISTER", colon optional.
_PREAMBLE_RE = re.compile(
    r"(?:Will the|WITH THE)\s+(?:\w+\s+)?MINISTER\b.+?be pleased to state\s*[:;]?-?\s*",
    re.IGNORECASE | re.DOTALL,
)

# Matches "No. 1234 FULL NAME MP:" prefix that sometimes precedes the preamble
_NO_PREFIX_RE = re.compile(r"^No\.\s*\d+\s+[A-Z][^:]+:\s*", re.DOTALL)

# Matches the minister attribution group (NAME) that IMMEDIATELY precedes content.
# The lookahead anchors the match to the true header-content boundary:
#   \s{2,}          — double-space separator (most LS 14-16 answers)
#   \s*\([a-h]\)    — optional space then (a) label (LS 13 single-space style)
#   \s+[A-Z][a-z]   — space then Title Case word (content starting as a sentence)
# No re.IGNORECASE: deliberate — all-caps words like "OF" "THE" "FOR" (attribution)
# do NOT match [A-Z][a-z] (uppercase then lowercase = title case), so they never
# prematurely end the header scan.  Content abbreviations like (MosPI) or (PLFS)
# that fall within the same character window are skipped because they are followed
# by more all-caps attribution text, not by a content boundary.
_HEADER_END_RE = re.compile(
    r"(?:\([^)]{2,}\)|\[[^\]]+\]|\{[^}]+\})"   # attribution name group
    r"[ \t:*_\-]*"                               # flexible separator: spaces, colons,
                                                 # stars or underscores (rule/divider lines)
    r"(?=[ \t]*\(?[a-h]\)|[A-Z][a-z])",         # content start: (a)/a) label OR Title Case
    # No re.IGNORECASE — deliberate: all-caps words like "OF"/"FOR" don't match
    # [A-Z][a-z] (requires uppercase then lowercase = Title Case), so they never
    # prematurely end the header scan mid-attribution.
)

# Fallback for headers with no name in parens (e.g. "THE MINISTER OF FINANCE  a)")
_HEADER_NO_PAREN_RE = re.compile(r"\s{2,}(?=[a-z(])")


def clean_question(text: str) -> str:
    """Strip 'Will the Minister...be pleased to state:' preamble; keep (a)(b)(c) body."""
    text = text.strip()
    # Strip optional "No. XXXX NAME:" prefix
    text = _NO_PREFIX_RE.sub("", text)
    # Strip preamble up to and including "state:" / "state:-"
    m = _PREAMBLE_RE.search(text)
    if m:
        text = text[m.end():]
    return text.strip()


def clean_answer(text: str) -> str:
    """Strip minister attribution header and trailing *** separator marks."""
    text = text.strip()
    if re.match(r"^(?:THE\s+)?MINISTER\b", text):
        # Find the attribution group (NAME) immediately before content starts.
        # _HEADER_END_RE uses a lookahead so the boundary character (double-space,
        # leading (a), or Title Case word) is NOT consumed — it stays in the output.
        m = _HEADER_END_RE.search(text)
        if m:
            remainder = text[m.end():]
            remainder = re.sub(r"^[ \t:*]+", "", remainder)  # strip separator only
            if remainder:
                text = remainder
        else:
            # No name in parens/brackets — strip up to first double-space before content
            m2 = _HEADER_NO_PAREN_RE.search(text)
            if m2:
                text = text[m2.end():]
    # Strip trailing *** or ***** (document separator, not mid-text statement breaks)
    text = re.sub(r"\s*\*{3,}\s*$", "", text)
    return text.strip()


def build_chunk(row: dict) -> dict:
    """Assemble one chunk dict from a TSV row."""
    subject = row["subject"].strip()
    q = clean_question(row["question_text"])
    a = clean_answer(row["answer_text"])
    legacy_source_url = row["link"].strip()
    current_source_url, source_link_status = resolve_current_source_url(row["id"])
    return {
        "text": f"Q: {subject}\n{q}\nA: {a}",
        "metadata": {
            "title":            subject,
            "ministry":         normalise_ministry(row["ministry"].strip()),
            "date":             parse_date(row["date"]),
            "mp_name":          row["member"].strip(),
            "party":            row["party"].strip(),
            "state":            row["state"].strip(),
            "constituency":     row["constituency"].strip(),
            "question_type":    row["question_type"].strip(),
            "lok_sabha_number": row["ls_number"].strip(),
            "source_url":       current_source_url,
            "legacy_source_url": legacy_source_url,
            "source_link_status": source_link_status,
        },
    }


def load_existing_ids(jsonl_path: Path) -> set[str]:
    """Return row IDs already in chunks.jsonl for idempotent re-runs."""
    if not jsonl_path.exists():
        return set()
    ids: set[str] = set()
    with jsonl_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                ids.add(json.loads(line)["id"])
    return ids


def main() -> None:
    """Read TSV, clean text, append new records to data/chunks/chunks.jsonl."""
    if not TSV_PATH.exists():
        print(f"ERROR: TSV not found at {TSV_PATH}")
        print("Place tcpd_ipd.tsv in data/raw/ then re-run.")
        sys.exit(1)

    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    existing_ids = load_existing_ids(JSONL_PATH)
    print(f"Found {len(existing_ids):,} existing records in chunks.jsonl")

    written = skipped = dropped = 0

    with TSV_PATH.open(newline="", encoding="utf-8") as tsv, \
         JSONL_PATH.open("a", encoding="utf-8") as out:

        reader = csv.DictReader(tsv, delimiter="\t")
        rows = list(reader)
        total = len(rows)
        print(f"Loaded {total:,} rows from TSV — processing...\n")

        for i, row in enumerate(rows, 1):
            row_id = row["id"]

            if row_id in existing_ids:
                skipped += 1
                continue

            if not row["question_text"].strip() or not row["answer_text"].strip():
                dropped += 1
                continue

            chunk = build_chunk(row)
            chunk["id"] = row_id  # embed id in the record for resume support

            # Drop if cleaning ate the entire question or answer body
            if not chunk["text"].strip():
                dropped += 1
                continue

            out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
            existing_ids.add(row_id)
            written += 1

            if written % 10_000 == 0:
                print(f"  {written:,} written  ({i:,}/{total:,} rows processed)...")

    print(f"\nDone.")
    print(f"  Written:  {written:,}")
    print(f"  Skipped:  {skipped:,}  (already in jsonl)")
    print(f"  Dropped:  {dropped:,}  (empty question or answer)")
    print(f"  Output:   {JSONL_PATH}")


if __name__ == "__main__":
    main()
