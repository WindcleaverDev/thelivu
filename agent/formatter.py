from __future__ import annotations

import logging
from datetime import datetime

from agent.state import GraphState

logger = logging.getLogger(__name__)

VERIFY_FOOTER = (
    "─────────────────────────────────────────\n"
    "To verify: search sansad.in/ls/questions with the MP name and date"
)


def _fmt_date(iso: str) -> str:
    """Convert 'YYYY-MM-DD' to '19 Apr 2000'; return raw string on parse failure."""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %b %Y")
    except (ValueError, TypeError):
        return iso or "?"


def _format_citations_block(citations: list[dict]) -> str:
    """Build a human-readable Sources block from chunk_citations; no URLs."""
    if not citations:
        return ""

    lines: list[str] = ["Sources", "-------"]
    for c in citations:
        title    = c.get("title", "?")
        ministry = c.get("ministry", "?")
        date     = _fmt_date(c.get("date", ""))
        ls_num   = c.get("lok_sabha_number", "?")
        q_type   = c.get("question_type", "?")
        mp_name  = c.get("mp_name", "?")
        party    = c.get("party", "?")
        state    = c.get("state", "?")

        lines.append(f"[{c['index']}] {title}")
        lines.append(f"    Ministry of {ministry.title()} | {date} | Lok Sabha {ls_num} | {q_type}")
        lines.append(f"    Asked by: {mp_name} ({party}, {state})")
        lines.append("")

    lines.append(VERIFY_FOOTER)
    return "\n".join(lines)


async def format_response(state: GraphState) -> GraphState:
    """Build final_answer and citations_block from synthesiser output."""
    citations_block = _format_citations_block(state.get("chunk_citations", []))

    logger.debug(
        "format_response: %d citations, final_answer %d chars",
        len(state.get("chunk_citations", [])),
        len(state.get("answer", "")),
    )

    return {
        **state,
        "final_answer":    state.get("answer", ""),
        "citations_block": citations_block,
    }
