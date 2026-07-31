"""StateGraph assembly ONLY -- no node logic lives here.

A reader should understand the whole flow from this one file. Deterministic
where the process must be auditable (redaction, clock, record), agentic only
in investigate -- a bounded ReAct loop, capped at MAX_INVESTIGATION_ITERATIONS.
"""

import logging

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from epoche.config import MAX_INVESTIGATION_ITERATIONS
from epoche.nodes.clock import determine_clock
from epoche.nodes.decision import decide
from epoche.nodes.draft_narrative import draft_narrative
from epoche.nodes.elements import extract_elements
from epoche.nodes.escalate import escalate
from epoche.nodes.intake import intake
from epoche.nodes.investigate import investigate
from epoche.nodes.record import record
from epoche.nodes.redaction import redact_pii
from epoche.nodes.retrieval import retrieve_procedure
from epoche.nodes.retrieve_definitions import retrieve_definitions
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)


def _route_after_sufficiency_check(state: ComplaintState) -> str:
    """Loop into investigate while any element is unresolved and under the cap."""
    any_unresolved = any(a["status"] == "unresolved" for a in state["elements"].values())
    if any_unresolved and state["iteration"] < MAX_INVESTIGATION_ITERATIONS:
        return "investigate"
    if any_unresolved:
        logger.warning("investigation cap hit complaint_id=%s", state.get("complaint_id"))
    return "retrieve_procedure"


def _route_after_decision(state: ComplaintState) -> str:
    """Fan out on the three-way decision made by the decide node."""
    if state["decision"] == "reportable":
        return "determine_clock"
    if state["decision"] == "escalate":
        return "escalate"
    return "record"


def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    """Assemble and compile the triage graph."""
    builder = StateGraph(ComplaintState)

    builder.add_node("intake", intake)
    builder.add_node("redact_pii", redact_pii)
    builder.add_node("retrieve_definitions", retrieve_definitions)
    builder.add_node("extract_elements", extract_elements)
    builder.add_node("investigate", investigate)
    builder.add_node("retrieve_procedure", retrieve_procedure)
    builder.add_node("decide", decide)
    builder.add_node("determine_clock", determine_clock)
    builder.add_node("draft_narrative", draft_narrative)
    builder.add_node("escalate", escalate)
    builder.add_node("record", record)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "redact_pii")
    builder.add_edge("redact_pii", "retrieve_definitions")
    builder.add_edge("retrieve_definitions", "extract_elements")
    builder.add_conditional_edges(
        "extract_elements",
        _route_after_sufficiency_check,
        {"investigate": "investigate", "retrieve_procedure": "retrieve_procedure"},
    )
    builder.add_edge("investigate", "extract_elements")
    builder.add_edge("retrieve_procedure", "decide")
    builder.add_conditional_edges(
        "decide",
        _route_after_decision,
        {"determine_clock": "determine_clock", "escalate": "escalate", "record": "record"},
    )
    builder.add_edge("determine_clock", "draft_narrative")
    builder.add_edge("draft_narrative", "record")
    builder.add_edge("escalate", "record")
    builder.add_edge("record", END)

    checkpointer_name = type(checkpointer).__name__ if checkpointer else None
    logger.debug("graph assembled with checkpointer=%s", checkpointer_name)
    return builder.compile(checkpointer=checkpointer)