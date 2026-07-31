"""escalate node: pauses the graph for a human adjudicator via interrupt().

No LLM call, no tool call -- this is the deterministic handoff point. The
resumed value becomes human_override; decision is fixed to "escalate"
regardless of what the adjudicator ultimately decides offline, since that
downstream decision happens outside this graph run.
"""

import logging

from langgraph.types import interrupt

from epoche.state import ComplaintState

logger = logging.getLogger(__name__)


def escalate(state: ComplaintState) -> dict:
    """Interrupt for human review; resumes with the adjudicator's note."""
    logger.warning(
        "escalate complaint_id=%s iteration=%d", state.get("complaint_id"), state["iteration"]
    )

    unresolved = [
        name for name, a in state["elements"].items() if a["status"] == "unresolved"
    ]
    payload = {
        "complaint_id": state["complaint_id"],
        "redacted_text": state["redacted_text"],
        "unresolved_elements": unresolved,
        "investigation_log": state["investigation_log"],
    }
    adjudicator_note = interrupt(payload)

    logger.info("escalate resumed complaint_id=%s", state.get("complaint_id"))
    return {"decision": "escalate", "human_override": adjudicator_note}
