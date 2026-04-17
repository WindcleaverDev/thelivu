from __future__ import annotations

from typing import Optional, TypedDict


class GraphState(TypedDict):
    # Input
    query: str

    # After classify_query
    query_type: str                # temporal | factual | comparative | exploratory
    filters: dict                  # {ministry, lok_sabha_number, date_from, date_to, state, party}
    classification_reasoning: str
    classification_llm: str        # "groq-llama-3.3-70b" or "gemini-2.5-flash-lite" (fallback)

    # After retrieve
    chunks: list[dict]             # raw ChromaDB results
    retrieval_mode: str            # "dense+rerank"
    reranking_applied: bool        # always True in production

    # After build_context
    context: str                   # formatted context string for LLM
    chunk_citations: list[dict]    # structured citation data

    # After synthesise
    answer: str
    llm_used: str                  # "gemini-2.5-flash" or "groq-llama-3.3-70b"
    fallback_reason: Optional[str] # set if Gemini failed

    # After format_response
    final_answer: str
    citations_block: str
