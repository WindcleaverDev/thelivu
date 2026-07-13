from __future__ import annotations

from langgraph.graph import StateGraph, START, END

from agent.state import GraphState
from agent.classifier import classify_query
from agent.guardrails import (
    assess_retrieval,
    should_continue_after_query_guardrail,
    validate_answer,
    validate_query,
)
from agent.retriever import retrieve
from agent.context_builder import build_context
from agent.synthesiser import synthesise
from agent.formatter import format_response

# ── Build graph ───────────────────────────────────────────────────────────────

_builder = StateGraph(GraphState)

_builder.add_node("validate_query",   validate_query)
_builder.add_node("classify_query",   classify_query)
_builder.add_node("retrieve",         retrieve)
_builder.add_node("assess_retrieval", assess_retrieval)
_builder.add_node("build_context",    build_context)
_builder.add_node("synthesise",       synthesise)
_builder.add_node("validate_answer",  validate_answer)
_builder.add_node("format_response",  format_response)

_builder.add_edge(START, "validate_query")
_builder.add_conditional_edges(
    "validate_query",
    should_continue_after_query_guardrail,
    {
        "blocked": "format_response",
        "continue": "classify_query",
    },
)
_builder.add_edge("classify_query", "retrieve")
_builder.add_edge("retrieve",       "assess_retrieval")
_builder.add_edge("assess_retrieval", "build_context")
_builder.add_edge("build_context",  "synthesise")
_builder.add_edge("synthesise",     "validate_answer")
_builder.add_edge("validate_answer", "format_response")
_builder.add_edge("format_response", END)

graph = _builder.compile()
