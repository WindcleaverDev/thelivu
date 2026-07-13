from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
SOURCE_LINKS_DIR = DATA_DIR / "source_links"


@lru_cache(maxsize=1)
def load_matched_source_links() -> dict[str, str]:
    """Load matched Sansad source links keyed by TCPD row id."""
    links: dict[str, str] = {}
    for path in sorted(SOURCE_LINKS_DIR.glob("*.matched.jsonl")):
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                row_id = str(record.get("id") or "")
                source_url = str(record.get("source_url") or "").strip()
                if row_id and source_url:
                    links[row_id] = source_url
    return links


def resolve_current_source_url(row_id: str) -> tuple[str, str]:
    """Return (current_source_url, status) for a TCPD row id."""
    current = load_matched_source_links().get(str(row_id), "").strip()
    if current:
        return current, "matched"
    return "", "unresolved"
