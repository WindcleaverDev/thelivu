from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
CACHE_DIR = ROOT / "data" / "cache"
CACHE_PATH = CACHE_DIR / "responses.sqlite3"

CACHE_VERSION = "rag-api-v4"


def normalise_query(query: str) -> str:
    """Return a stable cache form for user queries."""
    text = query.casefold().strip()
    text = re.sub(r"\s+", " ", text)
    return text


def cache_key(query: str) -> str:
    """Build a versioned cache key for one query."""
    payload = f"{CACHE_VERSION}:{normalise_query(query)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _connect() -> sqlite3.Connection:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CACHE_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS response_cache (
            cache_key TEXT PRIMARY KEY,
            query TEXT NOT NULL,
            response_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    return conn


def get_cached_response(query: str) -> dict[str, Any] | None:
    """Return cached API response for query, if present."""
    key = cache_key(query)
    with _connect() as conn:
        row = conn.execute(
            "SELECT response_json FROM response_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
    if not row:
        return None
    return json.loads(row[0])


def set_cached_response(query: str, response: dict[str, Any]) -> None:
    """Persist an API response for future identical queries."""
    key = cache_key(query)
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO response_cache (cache_key, query, response_json)
            VALUES (?, ?, ?)
            """,
            (key, normalise_query(query), json.dumps(response, ensure_ascii=False)),
        )
