"""record node: terminal side effect, writes the decided complaint to the register.

No LLM. Always executes the same way regardless of which branch (reportable /
not_reportable / escalate) produced the decision -- recordkeeping must not be
non-deterministic (BUILD_PLAN.md Sec 5).
"""

import logging
from datetime import date

from epoche.state import ComplaintState
from epoche.tools.register import RegisterEntry, record_decision

logger = logging.getLogger(__name__)


def _clock_basis(state: ComplaintState) -> str | None:
    """Basis for Filing Schedule (SOP-007 Sec 2.3): required only for the 5-day clock."""
    if state.get("clock") != "5_day":
        return None
    return state["elements"]["remedial_action_required"]["evidence"]


def _unresolved_criterion(state: ComplaintState) -> str | None:
    """Unresolved Criterion (SOP-007 Sec 2.4): required on every escalated record."""
    if state.get("decision") != "escalate":
        return None
    unresolved = [name for name, a in state["elements"].items() if a["status"] == "unresolved"]
    return ", ".join(unresolved) or None


def record(state: ComplaintState) -> dict:
    """Persist the final decision to the complaint register."""
    logger.debug(
        "record enter complaint_id=%s decision=%s", state.get("complaint_id"), state.get("decision")
    )

    entry = RegisterEntry(
        complaint_id=state["complaint_id"],
        awareness_date=state["received_date"],
        device_model=state.get("model_number"),
        determination=state["decision"] or "escalate",
        governing_section=state.get("governing_section"),
        rationale=state.get("rationale") or "escalated for human review",
        clock=state.get("clock"),
        clock_basis=_clock_basis(state),
        due_date=state.get("due_date"),
        unresolved_criterion=_unresolved_criterion(state),
        pii_findings=state["pii_findings"],
        iterations=state["iteration"],
    )
    record_decision(entry, register_entry_date=date.today().isoformat())
    return {}
