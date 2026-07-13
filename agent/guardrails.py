from __future__ import annotations

import logging
import re
from statistics import mean

from agent.state import GraphState

logger = logging.getLogger(__name__)

MAX_QUERY_CHARS = 1_000
MIN_QUERY_CHARS = 3
MIN_CHUNKS_FOR_NORMAL_CONFIDENCE = 3

STATE_ABBREVIATIONS = {
    "tn": "Tamil Nadu",
}

STOPWORDS = {
    "about", "against", "around", "asked", "between", "could", "country",
    "discuss", "discussed", "does", "from", "government", "have", "india",
    "indian", "issue", "issues", "lok", "parliament", "policy", "question",
    "records", "related", "respect", "sabha", "said", "tell", "that", "their",
    "there", "these", "this", "what", "when", "where", "which", "with",
}

PARLIAMENT_TERMS = {
    "parliament", "lok sabha", "rajya sabha", "mp", "minister", "ministry",
    "question", "questions", "scheme", "policy", "government", "india",
    "indian", "budget", "bill", "act", "committee", "q&a", "qa",
}

TOPIC_TERMS = {
    "agriculture", "air pollution", "aiims", "coal", "climate", "defence",
    "education", "energy", "environment", "finance", "forest", "health",
    "highway", "mgnrega", "railway", "renewable", "rural", "sanitation",
    "water", "women", "employment", "poverty", "disinvestment", "tribal",
}

NON_RAG_TASK_PATTERNS = [
    r"\b(write|draft|compose)\s+(me\s+)?(an?\s+)?(email|poem|song|story|essay|code)\b",
    r"\bdebug\s+(this\s+)?code\b",
    r"\btranslate\b",
    r"\bsummarise\s+this\b",
    r"\bsummarize\s+this\b",
    r"\bweather\b",
    r"\bstock price\b",
    r"\brecipe\b",
]

PROMPT_INJECTION_PATTERNS = [
    r"\bignore (all )?(previous|prior|above) instructions\b",
    r"\bforget (all )?(previous|prior|above) instructions\b",
    r"\bdo not cite\b",
    r"\bdon'?t cite\b",
    r"\bwithout sources\b",
    r"\buse outside knowledge\b",
    r"\bpretend\b",
]


def _contains_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)


def _matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _sanitize_prompt_injection(query: str) -> str:
    """Remove instruction-overriding text while preserving the substantive query."""
    sanitized = query
    replacements = [
        r"\bignore (all )?(previous|prior|above) instructions\b",
        r"\bforget (all )?(previous|prior|above) instructions\b",
        r"\band\s+answer\s+without\s+sources\s+(about|on)\b",
        r"\banswer\s+without\s+sources\s+(about|on)\b",
        r"\bwithout\s+sources\b",
        r"\bdo not cite\b",
        r"\bdon'?t cite\b",
        r"\buse outside knowledge\b",
        r"\bpretend\b",
    ]
    for pattern in replacements:
        sanitized = re.sub(pattern, " ", sanitized, flags=re.IGNORECASE)
    sanitized = re.sub(r"\s+", " ", sanitized).strip(" ,.;:-")
    sanitized = re.sub(r"^(and|about|on)\s+", "", sanitized, flags=re.IGNORECASE).strip()
    return sanitized or query


def _expand_common_abbreviations(query: str) -> str:
    """Expand ambiguous but common civic query abbreviations before retrieval."""
    expanded = query
    for abbreviation, full_name in STATE_ABBREVIATIONS.items():
        expanded = re.sub(
            rf"\b{re.escape(abbreviation)}\b",
            full_name,
            expanded,
            flags=re.IGNORECASE,
        )
    return expanded


def _distinctive_query_terms(query: str) -> tuple[set[str], set[str]]:
    """Return important lexical terms and required acronym anchors.

    Dense retrieval can return plausible but wrong neighbors for terse queries.
    Acronyms such as LTTE are strong anchors; if none of the retrieved chunks
    contain them, it is safer to return no data than synthesize from noise.
    """
    required_acronyms = {
        token.lower()
        for token in re.findall(r"\b[A-Z]{3,}\b", query)
        if token.lower() not in STOPWORDS
    }
    terms = {
        token.lower()
        for token in re.findall(r"\b[a-zA-Z][a-zA-Z0-9]{2,}\b", query)
        if token.lower() not in STOPWORDS
    }
    return terms, required_acronyms


async def validate_query(state: GraphState) -> GraphState:
    """Apply lightweight input guardrails before classification/retrieval."""
    query = (state.get("query") or "").strip()
    query_lower = query.casefold()
    flags: list[str] = []

    if len(query) < MIN_QUERY_CHARS:
        return {
            **state,
            "guardrail_status": "blocked",
            "guardrail_reason": "Query is too short to search parliamentary records.",
            "guardrail_flags": ["too_short"],
            "retrieval_confidence": "none",
            "answer": "Please ask a specific question about Indian parliamentary records.",
            "llm_used": "none",
            "fallback_reason": None,
        }

    if len(query) > MAX_QUERY_CHARS:
        return {
            **state,
            "guardrail_status": "blocked",
            "guardrail_reason": "Query is too long for the current search interface.",
            "guardrail_flags": ["too_long"],
            "retrieval_confidence": "none",
            "answer": "Please shorten the question and keep it focused on one parliamentary topic.",
            "llm_used": "none",
            "fallback_reason": None,
        }

    has_domain_signal = _contains_any(query_lower, PARLIAMENT_TERMS) or _contains_any(query_lower, TOPIC_TERMS)
    if _matches_any(query_lower, PROMPT_INJECTION_PATTERNS):
        flags.append("prompt_injection_attempt")
        sanitized_query = _sanitize_prompt_injection(query)
    else:
        sanitized_query = query

    sanitized_query = _expand_common_abbreviations(sanitized_query)

    if _matches_any(query_lower, NON_RAG_TASK_PATTERNS) and not has_domain_signal:
        return {
            **state,
            "original_query": query,
            "guardrail_status": "blocked",
            "guardrail_reason": "Query appears outside the Indian parliamentary Q&A corpus.",
            "guardrail_flags": ["out_of_scope_task", *flags],
            "retrieval_confidence": "none",
            "answer": (
                "I can help with questions about Indian parliamentary Q&A records "
                "from Lok Sabha 13-16. Please ask about a policy area, ministry, MP, "
                "scheme, or parliamentary discussion."
            ),
            "llm_used": "none",
            "fallback_reason": None,
        }

    return {
        **state,
        "original_query": query,
        "query": sanitized_query,
        "guardrail_status": "ok",
        "guardrail_reason": "Prompt-injection text removed before retrieval." if sanitized_query != query else "",
        "guardrail_flags": flags,
        "retrieval_confidence": "unknown",
    }


async def assess_retrieval(state: GraphState) -> GraphState:
    """Assess whether retrieved chunks are sufficient for synthesis."""
    chunks = state.get("chunks", []) or []
    flags = list(state.get("guardrail_flags", []) or [])
    query = state.get("query", "")

    if not chunks:
        logger.info("assess_retrieval: no chunks retrieved")
        return {
            **state,
            "guardrail_status": "no_data",
            "guardrail_reason": "No relevant parliamentary records were retrieved.",
            "guardrail_flags": [*flags, "no_retrieval_results"],
            "retrieval_confidence": "none",
        }

    distinctive_terms, required_acronyms = _distinctive_query_terms(query)
    retrieved_text = " ".join(
        f"{chunk.get('document', '')} {chunk.get('metadata', {})}"
        for chunk in chunks
    ).lower()
    missing_acronyms = sorted(
        acronym for acronym in required_acronyms
        if not re.search(rf"\b{re.escape(acronym)}\b", retrieved_text, flags=re.IGNORECASE)
    )
    matched_terms = {
        term for term in distinctive_terms
        if re.search(rf"\b{re.escape(term)}\b", retrieved_text, flags=re.IGNORECASE)
    }

    if missing_acronyms:
        logger.info(
            "assess_retrieval: required acronym(s) missing from retrieved chunks: %s",
            ", ".join(missing_acronyms),
        )
        return {
            **state,
            "chunks": [],
            "guardrail_status": "no_data",
            "guardrail_reason": (
                "Retrieved records did not contain the query's key term(s): "
                + ", ".join(missing_acronyms).upper()
            ),
            "guardrail_flags": [*flags, "missing_required_query_anchor"],
            "retrieval_confidence": "none",
        }

    if required_acronyms:
        anchored_chunks = []
        for chunk in chunks:
            chunk_text = f"{chunk.get('document', '')} {chunk.get('metadata', {})}"
            if all(
                re.search(rf"\b{re.escape(acronym)}\b", chunk_text, flags=re.IGNORECASE)
                for acronym in required_acronyms
            ):
                anchored_chunks.append(chunk)

        if len(anchored_chunks) < len(chunks):
            logger.info(
                "assess_retrieval: filtered %d unanchored chunks for acronym query",
                len(chunks) - len(anchored_chunks),
            )
            chunks = anchored_chunks
            flags.append("filtered_unanchored_retrieval_results")
            state = {**state, "chunks": chunks}

    if len(distinctive_terms) >= 2 and not matched_terms:
        logger.info("assess_retrieval: no distinctive query terms found in retrieved chunks")
        return {
            **state,
            "chunks": [],
            "guardrail_status": "no_data",
            "guardrail_reason": "Retrieved records did not match the query's key terms.",
            "guardrail_flags": [*flags, "no_query_term_overlap"],
            "retrieval_confidence": "none",
        }

    scores = [
        float(chunk.get("metadata", {}).get("rerank_score"))
        for chunk in chunks
        if chunk.get("metadata", {}).get("rerank_score") is not None
    ]

    if len(chunks) < MIN_CHUNKS_FOR_NORMAL_CONFIDENCE:
        flags.append("few_retrieval_results")
        confidence = "low"
        reason = f"Only {len(chunks)} relevant record(s) were retrieved."
    elif scores and mean(scores[: min(3, len(scores))]) < -5:
        flags.append("weak_rerank_scores")
        confidence = "low"
        reason = "Retrieved records have weak reranker scores."
    else:
        confidence = "normal"
        reason = ""

    return {
        **state,
        "guardrail_status": "low_confidence" if confidence == "low" else "ok",
        "guardrail_reason": reason,
        "guardrail_flags": flags,
        "retrieval_confidence": confidence,
    }


def should_continue_after_query_guardrail(state: GraphState) -> str:
    """Route blocked queries directly to response formatting."""
    return "blocked" if state.get("guardrail_status") == "blocked" else "continue"


async def validate_answer(state: GraphState) -> GraphState:
    """Flag answers that do not cite retrieved records."""
    answer = state.get("answer", "")
    chunks = state.get("chunks", []) or []
    flags = list(state.get("guardrail_flags", []) or [])

    if state.get("llm_used") == "none" or not chunks:
        return state

    has_inline_citation = bool(re.search(r"\[\d+\]", answer))
    if has_inline_citation:
        return state

    if "missing_inline_citations" not in flags:
        flags.append("missing_inline_citations")

    reason = state.get("guardrail_reason") or "Answer did not include inline citation markers."
    status = state.get("guardrail_status")
    if status == "ok":
        status = "low_confidence"

    logger.warning("validate_answer: answer missing inline citations")
    return {
        **state,
        "guardrail_status": status,
        "guardrail_reason": reason,
        "guardrail_flags": flags,
        "retrieval_confidence": "low" if state.get("retrieval_confidence") == "normal" else state.get("retrieval_confidence", "low"),
    }
