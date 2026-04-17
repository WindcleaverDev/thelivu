from __future__ import annotations

from langgraph.graph import StateGraph, START, END

from agent.state import GraphState
from agent.classifier import classify_query
from agent.retriever import retrieve
from agent.context_builder import build_context
from agent.synthesiser import synthesise
from agent.formatter import format_response

# ── Build graph ───────────────────────────────────────────────────────────────

_builder = StateGraph(GraphState)

_builder.add_node("classify_query",   classify_query)
_builder.add_node("retrieve",         retrieve)
_builder.add_node("build_context",    build_context)
_builder.add_node("synthesise",       synthesise)
_builder.add_node("format_response",  format_response)

_builder.add_edge(START,            "classify_query")
_builder.add_edge("classify_query", "retrieve")
_builder.add_edge("retrieve",       "build_context")
_builder.add_edge("build_context",  "synthesise")
_builder.add_edge("synthesise",     "format_response")
_builder.add_edge("format_response", END)

graph = _builder.compile()
