#!/usr/bin/env python3
"""Split Q&A chunks by (a)(b)(c) sub-structure into chunks_structured.jsonl."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DATA_DIR    = Path(__file__).parent.parent / "data"
INPUT_PATH  = DATA_DIR / "chunks" / "chunks.jsonl"
OUTPUT_PATH = DATA_DIR / "chunks" / "chunks_structured.jsonl"


# ── Regex patterns ────────────────────────────────────────────────────────────

# Non-splittable combined answer markers: "(a) and (b)" or "(a) & (b)"
# Presence means multiple parts share one unified response — keep as single chunk.
COMBINED_RE = re.compile(r'\([a-h]\)\s*(?:and|&)\s*\([a-h]\)', re.IGNORECASE)

# Non-splittable range markers: "(a) to (c)"
# Presence means a contiguous range of parts share one response.
RANGE_RE = re.compile(r'\([a-h]\)\s+to\s+\([a-h]\)', re.IGNORECASE)

# Sub-part boundary detector.
# Restricted to (a)–(h): avoids colliding with roman numerals (i)(ii)(iii).
# Requires preceding whitespace or start-of-string so mid-sentence references
# like "Article 19(1)(b)" (no space before paren) are not matched.
# \(? makes the opening paren optional — handles both "(a)" and "a)" styles
# found in parliamentary answers (especially LS 13/14).
BOUNDARY_RE = re.compile(
    r'(?:^|(?<=\s))\(?([a-h])\)\s*:?',
    re.IGNORECASE | re.MULTILINE,
)


# ── Core splitting logic ──────────────────────────────────────────────────────

def extract_parts(text: str) -> list[tuple[str, str]] | None:
    """Split text into [(label, content), ...] at (a)(b)(c) boundaries.

    Returns:
        None  — combined/range pattern found; caller keeps Q&A as single chunk.
        []    — no sub-part boundaries detected; caller keeps as single chunk.
        list  — N ≥ 2 sequential parts successfully extracted.
    """
    if COMBINED_RE.search(text) or RANGE_RE.search(text):
        return None

    matches = list(BOUNDARY_RE.finditer(text))
    if len(matches) < 2:
        return []

    # Labels must form a sequential run from 'a': a,b,c not a,c,e.
    # Non-sequential means COMBINED_RE missed a merged response — fall back.
    labels = [m.group(1).lower() for m in matches]
    expected = [chr(ord("a") + i) for i in range(len(labels))]
    if labels != expected:
        return None

    # Any text before the first boundary (e.g. "The Minister stated as follows:")
    # is prepended to part (a) so it is not silently dropped.
    preamble = text[: matches[0].start()].strip()

    parts: list[tuple[str, str]] = []
    for i, m in enumerate(matches):
        start   = m.end()
        end     = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if i == 0 and preamble:
            content = f"{preamble} {content}"
        parts.append((labels[i], content))

    return parts


def _assemble(
    chunk_id: str,
    subject_line: str,
    q_body: str,
    a_body: str,
    meta: dict,
    *,
    is_sub: bool,
    sub_part: str | None,
    parent_id: str,
    total: int,
) -> dict:
    """Assemble one output chunk dict."""
    return {
        "text": f"{subject_line}\n{q_body}\nA: {a_body}",
        "metadata": {
            **meta,
            "is_sub_chunk": is_sub,
            "sub_part":     sub_part,
            "parent_id":    parent_id,
            "total_parts":  total,
        },
        "id": chunk_id,
    }


def split_chunk(chunk: dict) -> tuple[list[dict], str]:
    """Split one chunk into sub-question chunks where (a)(b)(c) structure exists.

    Returns (chunks_list, outcome) where outcome is one of:
        'split'    — successfully split into N ≥ 2 sub-chunks
        'single'   — no sub-structure; kept as one chunk
        'fallback' — ambiguous/malformed; kept as one chunk
    """
    raw_text  = chunk["text"]
    parent_id = chunk["id"]
    meta      = chunk["metadata"]

    # Parse "Q: {subject}\n{q_body}\nA: {a_body}"
    first_nl     = raw_text.index("\n")
    subject_line = raw_text[:first_nl]           # "Q: {subject}"
    rest         = raw_text[first_nl + 1:]
    q_body, _, a_body = rest.partition("\nA: ")
    q_body = q_body.strip()
    a_body = a_body.strip()

    q_parts = extract_parts(q_body)
    a_parts = extract_parts(a_body)

    def _single(fallback: bool = False) -> tuple[list[dict], str]:
        return (
            [_assemble(parent_id, subject_line, q_body, a_body, meta,
                       is_sub=False, sub_part=None, parent_id=parent_id, total=1)],
            "fallback" if fallback else "single",
        )

    # Either side has combined/range — keep whole Q&A intact
    if q_parts is None or a_parts is None:
        return _single()

    # No sub-structure in either side
    if not q_parts and not a_parts:
        return _single()

    # Answer has parts, question does not — split answer; full question in every chunk
    if not q_parts and a_parts:
        total = len(a_parts)
        return (
            [
                _assemble(
                    f"{parent_id}_{label}",
                    subject_line,
                    q_body,                  # full question body preserved for context
                    f"({label}) {content}",
                    meta,
                    is_sub=True, sub_part=label, parent_id=parent_id, total=total,
                )
                for label, content in a_parts
            ],
            "split",
        )

    # Both have parts — labels must match exactly
    if q_parts and a_parts:
        q_labels = [lbl for lbl, _ in q_parts]
        a_labels = [lbl for lbl, _ in a_parts]
        if q_labels != a_labels:
            return _single(fallback=True)
        total = len(q_parts)
        return (
            [
                _assemble(
                    f"{parent_id}_{label}",
                    subject_line,
                    f"({label}) {q_content}",
                    f"({label}) {a_content}",
                    meta,
                    is_sub=True, sub_part=label, parent_id=parent_id, total=total,
                )
                for (label, q_content), (_, a_content) in zip(q_parts, a_parts)
            ],
            "split",
        )

    # Question has parts but answer does not — ambiguous
    return _single(fallback=True)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    """Read chunks_with_topics.jsonl, split by sub-structure, write chunks_structured.jsonl."""
    if OUTPUT_PATH.exists():
        print(f"Output already exists: {OUTPUT_PATH}")
        print("Delete it to rerun.")
        sys.exit(0)

    if not INPUT_PATH.exists():
        print(f"ERROR: {INPUT_PATH} not found — run load_tcpd.py first.")
        sys.exit(1)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    n_processed    = 0
    n_split        = 0
    n_split_chunks = 0
    n_single       = 0
    n_fallback     = 0
    n_written      = 0

    with INPUT_PATH.open(encoding="utf-8") as fin, \
         OUTPUT_PATH.open("w", encoding="utf-8") as fout:

        for line in fin:
            line = line.strip()
            if not line:
                continue

            chunk = json.loads(line)
            n_processed += 1

            sub_chunks, outcome = split_chunk(chunk)

            for c in sub_chunks:
                fout.write(json.dumps(c, ensure_ascii=False) + "\n")
                n_written += 1

            if outcome == "split":
                n_split        += 1
                n_split_chunks += len(sub_chunks)
            elif outcome == "single":
                n_single += 1
            else:
                n_fallback += 1

            if n_processed % 50_000 == 0:
                print(f"  {n_processed:,} processed  →  {n_written:,} chunks written...")

    avg_parts = n_split_chunks / n_split if n_split else 0.0

    print(f"\nTotal Q&As processed:        {n_processed:,}")
    print(f"Successfully split:           {n_split:,} ({n_split / n_processed:.1%})")
    print(f"  → chunks produced:          {n_split_chunks:,}")
    print(f"Single chunk (no structure):  {n_single:,} ({n_single / n_processed:.1%})")
    print(f"Fallback (ambiguous):         {n_fallback:,} ({n_fallback / n_processed:.1%})")
    print(f"Total chunks written:         {n_written:,}")
    print(f"Average parts per split Q&A:  {avg_parts:.2f}")
    print(f"\nOutput: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
