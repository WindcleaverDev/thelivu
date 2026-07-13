#!/usr/bin/env python3
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).parent.parent
DEFAULT_DB_DIR = ROOT / "db"
INDEX_REPO_ID = os.getenv("THELIVU_INDEX_REPO_ID", "krishww/thelivu-index")
DB_DIR = Path(os.getenv("THELIVU_DB_DIR", DEFAULT_DB_DIR))


def ensure_index() -> None:
    """Ensure the Chroma index exists before starting the API."""
    chroma_path = DB_DIR / "chroma.sqlite3"
    if chroma_path.exists():
        print(f"Using existing Chroma index at {DB_DIR}", flush=True)
        return

    print(f"Chroma index not found at {DB_DIR}", flush=True)
    print(f"Downloading index from dataset {INDEX_REPO_ID}", flush=True)
    DB_DIR.parent.mkdir(parents=True, exist_ok=True)

    snapshot_download(
        repo_id=INDEX_REPO_ID,
        repo_type="dataset",
        allow_patterns=["db/**"],
        local_dir=ROOT,
        local_dir_use_symlinks=False,
    )

    if not chroma_path.exists():
        raise RuntimeError(f"Downloaded index, but {chroma_path} was not found")

    print(f"Downloaded Chroma index to {DB_DIR}", flush=True)


def main() -> None:
    ensure_index()
    port = os.getenv("PORT", "7860")
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        port,
    ]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
