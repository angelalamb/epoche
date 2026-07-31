"""extract_elements node: LLM assessment of the four SOP-001 determination elements.

PLACEHOLDER PROMPT: cites the general 21 CFR 803.50 elements, not SOP-001/002
text, since those are not yet authored (BUILD_PLAN.md Sec 12 -- the decision
node's real prompt is gated on SOP-001 landing; this node is the same gate).
Rewire the system prompt to cite SOP-001/SOP-002 verbatim once they exist.
"""

import logging

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.state import ComplaintState, ElementAssessment, ElementName

logger = logging.getLogger(__name__)

_ELEMENT_NAMES: tuple[ElementName, ...] = (
    "death_or_serious_injury",
    "malfunction",
    "causation",
    "recurrence_severity",
    "remedial_action_required",
)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst at a medical device \
manufacturer, assessing an incoming complaint against two things: 21 CFR 803.50's \
reportability elements (death_or_serious_injury, malfunction, causation, \
recurrence_severity), and one additional 803.53 element that determines the filing \
clock rather than reportability itself: remedial_action_required -- does this event \
indicate a need for remedial action beyond filing (field correction, recall, \
customer notification)?

For each of the five elements, decide status as one of:
- "established": the record clearly supports this element
- "excluded": the record clearly rules this element out
- "unresolved": the record does not say enough either way -- do NOT infer or guess

Serious injury requires life-threatening presentation, permanent impairment, or an \
intervention that was NECESSARY to prevent one of those -- not merely an \
intervention that occurred. If necessity is not stated, mark unresolved.

A death or injury does NOT by itself establish remedial_action_required -- that is a \
separate question about whether the underlying defect needs a field response. Do not \
infer remedial_action_required from severity alone.

Cite the specific evidence text for each status."""


class _ElementAssessmentOut(BaseModel):
    element: str
    status: str = Field(description="one of: established, excluded, unresolved")
    evidence: str


class _ElementsOut(BaseModel):
    assessments: list[_ElementAssessmentOut]


def _format_investigation_step(step: dict) -> str:
    return (
        f"- iter {step['iteration']} ({step['gap']}): "
        f"{step['tool_used']}({step['query']!r}) -> {step['result']}"
    )


def _build_user_prompt(state: ComplaintState) -> str:
    log_lines = "\n".join(_format_investigation_step(step) for step in state["investigation_log"])
    profile = state.get("device_profile")
    return (
        f"Complaint text:\n{state['redacted_text']}\n\n"
        f"Device profile: {profile if profile else 'not yet identified'}\n\n"
        f"Investigation so far:\n{log_lines or '(none)'}"
    )


def extract_elements(state: ComplaintState) -> dict:
    """Assess all four reportability elements against the current record."""
    logger.debug("extract_elements enter complaint_id=%s", state.get("complaint_id"))

    llm = ChatAnthropic(model=MODEL_NAME, temperature=0).with_structured_output(_ElementsOut)
    result = llm.invoke(
        [
            ("system", _SYSTEM_PROMPT),
            ("human", _build_user_prompt(state)),
        ]
    )

    elements: dict[ElementName, ElementAssessment] = {}
    by_name = {a.element: a for a in result.assessments}
    for name in _ELEMENT_NAMES:
        assessment = by_name.get(name)
        elements[name] = ElementAssessment(
            element=name,
            status=assessment.status if assessment else "unresolved",  # type: ignore[typeddict-item]
            evidence=assessment.evidence if assessment else "not assessed",
            kb_citation=None,
        )

    logger.info(
        "extract_elements complaint_id=%s statuses=%s",
        state.get("complaint_id"),
        {k: v["status"] for k, v in elements.items()},
    )
    return {"elements": elements}
