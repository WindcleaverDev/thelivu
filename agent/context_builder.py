from __future__ import annotations

import logging

from ingestion.source_links import load_matched_source_links
from agent.state import GraphState

logger = logging.getLogger(__name__)

Q_TRUNCATE = 150   # max chars for the question line in context
A_TRUNCATE = 600   # max chars for the answer block in context
SOURCE_EXCERPT_LIMIT = 900

SORT_CHRONOLOGICALLY = {"temporal", "comparative"}
_MATCHED_SOURCE_LINKS = load_matched_source_links()


def _truncate(text: str, limit: int) -> str:
    """Truncate text to limit chars, appending '…' if cut."""
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def _split_display_text(display_text: str) -> tuple[str, str]:
    """Split display_text on '\\nA: ' into (question_body, answer_body)."""
    q_part, sep, a_part = display_text.partition("\nA: ")
    if not sep:
        # Malformed — treat whole text as answer, empty question
        return "", display_text
    # q_part starts with "Q: {subject}\n{question_body}" — drop the subject line
    lines = q_part.split("\n", 1)
    q_body = lines[1].strip() if len(lines) > 1 else lines[0].strip()
    return q_body, a_part.strip()


def _format_chunk(index: int, chunk: dict) -> str:
    """Format one chunk as a numbered context block for the LLM."""
    meta = chunk["metadata"]
    display_text = meta.get("display_text", chunk.get("document", ""))

    q_body, a_body = _split_display_text(display_text)

    header = (
        f"[{index}] {meta.get('date', '?')} | "
        f"{meta.get('ministry', '?')} | "
        f"LS{meta.get('lok_sabha_number', '?')} | "
        f"{meta.get('question_type', '?')}"
    )
    q_line = f"Q: {_truncate(q_body, Q_TRUNCATE)}" if q_body else "Q: —"
    a_line = f"A: {_truncate(a_body, A_TRUNCATE)}"

    return f"{header}\n{q_line}\n{a_line}\n---"


def _build_citation(index: int, chunk: dict) -> dict:
    """Build a structured citation dict from one chunk's metadata."""
    meta = chunk["metadata"]
    display_text = meta.get("display_text", chunk.get("document", ""))
    current_source_url = _MATCHED_SOURCE_LINKS.get(str(chunk.get("id") or ""), "")
    return {
        "index":            index,
        "title":            meta.get("title", ""),
        "ministry":         meta.get("ministry", ""),
        "date":             meta.get("date", ""),
        "lok_sabha_number": meta.get("lok_sabha_number", ""),
        "mp_name":          meta.get("mp_name", ""),
        "party":            meta.get("party", ""),
        "state":            meta.get("state", ""),
        "question_type":    meta.get("question_type", ""),
        "source_url":       current_source_url,
        "legacy_source_url": meta.get("legacy_source_url", ""),
        "source_link_status": "matched" if current_source_url else "unresolved",
        "answer_length":    meta.get("answer_length", 0),
        "excerpt":          _truncate(display_text, SOURCE_EXCERPT_LIMIT),
    }


async def build_context(state: GraphState) -> GraphState:
    """Format retrieved chunks into a context string and structured citation list."""
    chunks     = state.get("chunks", [])
    query_type = state.get("query_type", "exploratory")

    if not chunks:
        logger.warning("build_context: no chunks to format")
        return {**state, "context": "", "chunk_citations": []}

    # Sort chronologically for temporal/comparative queries
    ordered = chunks
    if query_type in SORT_CHRONOLOGICALLY:
        ordered = sorted(chunks, key=lambda c: c["metadata"].get("date", ""))

    blocks:      list[str]  = []
    citations:   list[dict] = []

    for i, chunk in enumerate(ordered, start=1):
        blocks.append(_format_chunk(i, chunk))
        citations.append(_build_citation(i, chunk))

    context = "\n\n".join(blocks)

    logger.debug(
        "build_context: %d chunks → %d context chars (query_type=%s)",
        len(ordered), len(context), query_type,
    )

    return {**state, "context": context, "chunk_citations": citations}
