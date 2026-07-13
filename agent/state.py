from __future__ import annotations

from typing import Optional, TypedDict


class GraphState(TypedDict):
    # Input
    query: str
    original_query: str

    # After validate_query / assess_retrieval
    guardrail_status: str          # ok | blocked | no_data | low_confidence
    guardrail_reason: str
    guardrail_flags: list[str]
    retrieval_confidence: str      # unknown | none | low | normal

    # After classify_query
    query_type: str                # temporal | factual | comparative | exploratory
    filters: dict                  # {ministry, lok_sabha_number, date_from, date_to, state, party}
    classification_reasoning: str
    classification_llm: str        # "groq-llama-3.3-70b" or "gemini-2.5-flash-lite" (fallback)

    # After retrieve
    chunks: list[dict]             # raw ChromaDB results
    retrieval_mode: str            # "dense+rerank"
    reranking_applied: bool        # always True in production
    retrieval_fallbacks: list[str] # notes about relaxed retrieval filters

    # After build_context
    context: str                   # formatted context string for LLM
    chunk_citations: list[dict]    # structured citation data

    # After synthesise
    answer: str
    llm_used: str                  # "gemini-2.5-flash" or "groq-llama-3.3-70b"
    fallback_reason: Optional[str] # set if Groq failed and Gemini fallback was used

    # After format_response
    final_answer: str
    citations_block: str
