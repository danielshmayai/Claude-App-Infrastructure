"""
LangGraph StateGraph construction.

Pipeline:
  check_sdp_access
    ├─[no access]─► sdp_manual_hitl ─────────────────────────┐
    └─[ok]────────────────────────────────────────────────────┤
                                                              ▼
                                                    load_knowledge_base
                                                              │
                                                    detect_missing_domains
                                                              │
                                                          hitl_node  ◄──────────┐
                                                              │                  │
                                                    evaluate_hitl_node           │
                                                      ├─[insufficient]───────────┘
                                                      └─[sufficient]─► gap_analyzer
                                                                              │
                                                                      architect_guard
                                                                              │
                                                                        tech_writer
                                                                              │
                                                                             END
"""
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from graph.state import TechDesignState
from graph.nodes import (
    check_sdp_access_node,
    sdp_manual_hitl_node,
    load_knowledge_base_node,
    detect_missing_domains_node,
    hitl_node,
    evaluate_hitl_node,
)
from agents import gap_analyzer_node, architect_guard_node, tech_writer_node


def _route_after_sdp_check(state: TechDesignState) -> str:
    if state.get("sdp_accessible", False):
        return "load_knowledge_base"
    return "sdp_manual_hitl"


def _route_after_hitl_evaluation(state: TechDesignState) -> str:
    if state.get("hitl_sufficient", True) or not state.get("missing_domains"):
        return "gap_analyzer"
    return "hitl"


def build_graph() -> StateGraph:
    """
    Compile the full Tech Design Generator graph with a MemorySaver checkpointer.
    The compiled graph is stored in st.session_state so MemorySaver
    persists interrupt checkpoints across Streamlit reruns within a session.
    """
    checkpointer = MemorySaver()
    builder = StateGraph(TechDesignState)

    # Register nodes
    builder.add_node("check_sdp_access",       check_sdp_access_node)
    builder.add_node("sdp_manual_hitl",         sdp_manual_hitl_node)
    builder.add_node("load_knowledge_base",     load_knowledge_base_node)
    builder.add_node("detect_missing_domains",  detect_missing_domains_node)
    builder.add_node("hitl",                    hitl_node)
    builder.add_node("evaluate_hitl",           evaluate_hitl_node)
    builder.add_node("gap_analyzer",            gap_analyzer_node)
    builder.add_node("architect_guard",         architect_guard_node)
    builder.add_node("tech_writer",             tech_writer_node)

    # Entry point
    builder.set_entry_point("check_sdp_access")

    # SDP check → branch
    builder.add_conditional_edges(
        "check_sdp_access",
        _route_after_sdp_check,
        {"load_knowledge_base": "load_knowledge_base", "sdp_manual_hitl": "sdp_manual_hitl"},
    )

    # Manual HITL → rejoin main pipeline
    builder.add_edge("sdp_manual_hitl", "load_knowledge_base")

    # Main pipeline (linear)
    builder.add_edge("load_knowledge_base",    "detect_missing_domains")
    builder.add_edge("detect_missing_domains", "hitl")
    builder.add_edge("hitl",                   "evaluate_hitl")

    # Evaluate HITL → loop or continue
    builder.add_conditional_edges(
        "evaluate_hitl",
        _route_after_hitl_evaluation,
        {"gap_analyzer": "gap_analyzer", "hitl": "hitl"},
    )

    # Agent pipeline (linear)
    builder.add_edge("gap_analyzer",    "architect_guard")
    builder.add_edge("architect_guard", "tech_writer")
    builder.add_edge("tech_writer",     END)

    return builder.compile(checkpointer=checkpointer)
