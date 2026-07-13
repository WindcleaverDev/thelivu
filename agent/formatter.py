from __future__ import annotations

import logging
from datetime import datetime

from agent.state import GraphState

logger = logging.getLogger(__name__)

VERIFY_FOOTER = (
    "-----------------------------------------\n"
    "To verify: open the source URL where present, or search sansad.in/ls/questions with the MP name and date."
)

TRUST_NOTES = {
    "low_confidence": "Note: The retrieved parliamentary records are limited, so treat this answer as a partial reading of the corpus.",
    "no_data": "Note: No relevant parliamentary records were retrieved for this query.",
}


def _fmt_date(iso: str) -> str:
    """Convert 'YYYY-MM-DD' to '19 Apr 2000'; return raw string on parse failure."""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %b %Y")
    except (ValueError, TypeError):
        return iso or "?"


def _format_citations_block(citations: list[dict]) -> str:
    """Build a human-readable Sources block from chunk_citations."""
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
        source   = c.get("source_url") or ""
        excerpt  = c.get("excerpt") or ""

        lines.append(f"[{c['index']}] {title}")
        lines.append(f"    Ministry of {ministry.title()} | {date} | Lok Sabha {ls_num} | {q_type}")
        lines.append(f"    Asked by: {mp_name} ({party}, {state})")
        if source:
            lines.append(f"    Source: {source}")
        if excerpt:
            lines.append(f"    Excerpt: {excerpt}")
        lines.append("")

    lines.append(VERIFY_FOOTER)
    return "\n".join(lines)


async def format_response(state: GraphState) -> GraphState:
    """Build final_answer and citations_block from synthesiser output."""
    citations_block = _format_citations_block(state.get("chunk_citations", []))
    final_answer = state.get("answer", "")
    trust_note = TRUST_NOTES.get(state.get("guardrail_status", ""))
    if trust_note and final_answer and trust_note not in final_answer:
        final_answer = f"{trust_note}\n\n{final_answer}"

    logger.debug(
        "format_response: %d citations, final_answer %d chars",
        len(state.get("chunk_citations", [])),
        len(final_answer),
    )

    return {
        **state,
        "final_answer":    final_answer,
        "citations_block": citations_block,
    }
