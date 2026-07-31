"""determine_clock node: plain arithmetic, no LLM (BUILD_PLAN.md Sec 6).

Due-date math is deliberately not a tool call -- it is deterministic and
auditable by inspection.

The clock is NOT derived from severity. Under 21 CFR 803.50, deaths, serious
injuries, and malfunctions are all 30-calendar-day reports by default. The
5-working-day clock (803.53) turns on a separate question -- does the event
require remedial action to prevent unreasonable risk of substantial harm to
public health -- captured by the remedial_action_required element.
"""

import logging
from datetime import date, datetime, timedelta

from epoche.state import Clock, ComplaintState

logger = logging.getLogger(__name__)

STANDARD_CLOCK_DAYS = 30
EXPEDITED_CLOCK_WORKING_DAYS = 5


class ClockDeterminationError(RuntimeError):
    """Raised if determine_clock is reached with remedial_action_required unresolved.

    This must never happen: check_sufficiency should have routed an unresolved
    remedial_action_required element back into investigate (or, capped, into
    escalate via decide). Reaching this node in that state is an upstream bug,
    not something to paper over with a default clock.
    """


def _add_calendar_days(start: date, days: int) -> date:
    return start + timedelta(days=days)


def _add_working_days(start: date, days: int) -> date:
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:  # Mon-Fri
            remaining -= 1
    return current


def determine_clock(state: ComplaintState) -> dict:
    """Compute which filing clock applies and the resulting due date.

    Reads elements["remedial_action_required"]: "established" -> 5-day clock,
    "excluded" -> 30-day clock, "unresolved" -> raises (see ClockDeterminationError).
    """
    logger.debug("determine_clock enter complaint_id=%s", state.get("complaint_id"))

    status = state["elements"]["remedial_action_required"]["status"]
    received = datetime.fromisoformat(state["received_date"]).date()

    if status == "unresolved":
        logger.error(
            "determine_clock reached with remedial_action_required unresolved complaint_id=%s",
            state.get("complaint_id"),
        )
        raise ClockDeterminationError(
            f"complaint {state.get('complaint_id')}: remedial_action_required is "
            "unresolved but decide routed to reportable; this should have escalated"
        )

    if status == "established":
        clock: Clock = "5_day"
        due = _add_working_days(received, EXPEDITED_CLOCK_WORKING_DAYS)
    else:
        clock = "30_day"
        due = _add_calendar_days(received, STANDARD_CLOCK_DAYS)

    logger.info(
        "determine_clock complaint_id=%s clock=%s due_date=%s",
        state.get("complaint_id"),
        clock,
        due,
    )
    return {"clock": clock, "due_date": due.isoformat()}
