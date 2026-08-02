"""investigate node: the only agentic node in the graph.

A bounded ReAct step. Given the next unresolved element not yet attempted
this run, the model picks one tool call to close the gap. Capped by
MAX_INVESTIGATION_ITERATIONS in the check_sufficiency router  -- this
node just executes one iteration and logs it; it does not loop internally.
"""

import logging

from langchain_anthropic import ChatAnthropic

from epoche.config import MODEL_NAME
from epoche.state import ComplaintState, ElementName, InvestigationStep
from epoche.tools.device_db import lookup_device
from epoche.tools.openfda import search_precedent
from epoche.tools.reporter import ask_reporter

logger = logging.getLogger(__name__)

_TOOLS = [ask_reporter, lookup_device, search_precedent]
_TOOLS_BY_NAME = {t.name: t for t in _TOOLS}

_SYSTEM_PROMPT = """You are investigating one unresolved element for a medical device \
complaint. Pick exactly one tool call that best closes the gap:

- causation gap: ask_reporter
- serious-injury gap: usually ask_reporter (was intervention necessary?)
- recurrence-severity gap: lookup_device and/or search_precedent
- remedial-action-required gap: lookup_device (is this a known failure mode with an \
  existing field action?) and/or search_precedent (does this look systemic across \
  the installed base, or isolated?)

Make the single most useful call for the stated gap. Do not call more than one tool."""


def _next_gap(state: ComplaintState) -> ElementName | None:
    """Pick the next unresolved element to investigate.

    Prefers a gap not yet targeted by a prior investigation attempt, so one
    gap stuck on a dead end (e.g. causation via ask_reporter with no fixture
    answer) cannot monopolize every iteration and starve the others. Falls
    back to retrying the first unresolved gap only once all have had a turn.
    """
    already_targeted = {step["gap"] for step in state["investigation_log"]}
    unresolved = [name for name, a in state["elements"].items() if a["status"] == "unresolved"]
    for name in unresolved:
        if name not in already_targeted:
            return name # type: ignore
    return unresolved[0] if unresolved else None # type: ignore


def investigate(state: ComplaintState) -> dict:
    """Run one bounded tool-selection step against the first unresolved element."""
    gap = _next_gap(state)
    iteration = state["iteration"] + 1
    complaint_id = state.get("complaint_id")
    logger.debug(
        "investigate enter complaint_id=%s gap=%s iteration=%d", complaint_id, gap, iteration
    )

    if gap is None:
        logger.warning("investigate called with no unresolved element id=%s", complaint_id)
        return {"iteration": iteration}

    llm = ChatAnthropic(model=MODEL_NAME).bind_tools(_TOOLS)  # type: ignore[call-arg]
    human_prompt = (
        f"Unresolved element: {gap}\n"
        f"Evidence so far: {state['elements'][gap]['evidence']}\n"
        f"Complaint: {state['redacted_text']}\n"
        f"Model number: {state.get('model_number')}"
    )
    response = llm.invoke([("system", _SYSTEM_PROMPT), ("human", human_prompt)])

    if not response.tool_calls:
        logger.warning("investigate model made no tool call id=%s gap=%s", complaint_id, gap)
        step = InvestigationStep(
            iteration=iteration,
            gap=gap,
            tool_used="none",
            query="",
            result="no tool call made",
        )
        return {"investigation_log": [step], "iteration": iteration}

    call = response.tool_calls[0]
    tool = _TOOLS_BY_NAME[call["name"]]
    try:
        result = tool.invoke(call["args"])
    except Exception as exc:
        logger.error(
            "tool call failed complaint_id=%s tool=%s args=%s error=%s",
            complaint_id,
            call["name"],
            call["args"],
            exc,
        )
        step = InvestigationStep(
            iteration=iteration,
            gap=gap,
            tool_used=call["name"],
            query=str(call["args"]),
            result=f"ERROR: tool call failed -- {exc}",
        )
        return {"investigation_log": [step], "iteration": iteration}

    step = InvestigationStep(
        iteration=iteration,
        gap=gap,
        tool_used=call["name"],
        query=str(call["args"]),
        result=str(result),
    )
    logger.info(
        "investigate complaint_id=%s gap=%s tool=%s iteration=%d",
        complaint_id,
        gap,
        call["name"],
        iteration,
    )
    update: dict = {"investigation_log": [step], "iteration": iteration}
    if call["name"] == "lookup_device":
        update["device_profile"] = result
    return update
