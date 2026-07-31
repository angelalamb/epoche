"""record node: terminal side effect, writes the decided complaint to the register.

No LLM. Always executes the same way regardless of which branch (reportable /
not_reportable / escalate) produced the decision -- recordkeeping must not be
non-deterministic (BUILD_PLAN.md Sec 5).
"""

import logging

from epoche.state import ComplaintState
from epoche.tools.register import record_decision

logger = logging.getLogger(__name__)


def record(state: ComplaintState) -> dict:
    """Persist the final decision to the complaint register."""
    logger.debug(
        "record enter complaint_id=%s decision=%s", state.get("complaint_id"), state.get("decision")
    )

    record_decision(
        complaint_id=state["complaint_id"],
        received_date=state["received_date"],
        decision=state["decision"] or "escalate",
        rationale=state.get("rationale") or "escalated for human review",
        clock=state.get("clock"),
        due_date=state.get("due_date"),
        pii_findings=state["pii_findings"],
        iterations=state["iteration"],
    )
    return {}
