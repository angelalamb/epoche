"""extract_elements node: LLM assessment of the six SOP-001 determination criteria.

Reads the KB text the retrieve_definitions node already fetched (definition_docs)
rather than retrieving for itself -- retrieval is a separate, visible graph node
so the diagram matches the code (BUILD_PLAN.md Sec 5).

The system prompt names criteria A-F as identifiers only and does not restate
what any of them mean -- that content lives in SOP-001/SOP-002 and is supplied
per call via the retrieved text. A prompt that embeds the procedure would make
the KB decorative.
"""

import logging
from typing import cast

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.kb.ingest import fetch_kb_texts
from epoche.state import ComplaintState, ElementAssessment, ElementName

logger = logging.getLogger(__name__)

_ELEMENT_NAMES: tuple[ElementName, ...] = (
    "death_or_serious_injury",
    "malfunction",
    "causation",
    "recurrence_severity",
    "remedial_action_required",
)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst assessing a \
complaint against the reportability criteria A through F, using ONLY the \
retrieved procedure excerpts below as the governing definitions and rules. Do \
not use outside knowledge of medical device regulation beyond what is retrieved.

Map your assessment onto exactly these five keys, per the retrieved procedure's \
own treatment of criteria A and B as a single fact:
- death_or_serious_injury (criteria A and B)
- causation (criterion C)
- malfunction (criterion D)
- recurrence_severity (criterion E)
- remedial_action_required (criterion F)

For each key, decide status as one of:
- "established": the retrieved procedure's standard for this criterion is met
- "excluded": the retrieved procedure affirmatively rules it out
- "unresolved": the retrieved procedure's sequence does reach this criterion, \
but the record does not say enough either way under its standard
- "not_assessed": the retrieved procedure's own sequence does not reach this \
criterion at all, given the status of the criteria that precede it in that \
sequence -- distinct from "unresolved," which means the sequence was reached \
but not resolved
- "not_excluded": causation only -- the retrieved procedure resolves this \
criterion forward after investigation produces no affirmative evidence of \
exclusion, per SOP-001 §4.3, rather than leaving it unresolved

Do not infer a status the retrieved procedure would not support. Cite the \
specific complaint text you relied on for each status."""


class _ElementAssessmentOut(BaseModel):
    element: str
    status: str = Field(
        description="one of: established, excluded, unresolved, not_assessed, not_excluded"
    )
    evidence: str
    kb_citation: str = Field(
        description="the specific SOP section relied on, e.g. 'SOP-003 §3.1' "
        "or 'SOP-002 §2.11 limb (c)'"
    )


class _ElementsOut(BaseModel):
    assessments: list[_ElementAssessmentOut]


def _format_investigation_step(step: dict) -> str:
    return (
        f"- iter {step['iteration']} ({step['gap']}): "
        f"{step['tool_used']}({step['query']!r}) -> {step['result']}"
    )


def _build_user_prompt(state: ComplaintState, procedure_text: str) -> str:
    log_lines = "\n".join(_format_investigation_step(step) for step in state["investigation_log"])
    profile = state.get("device_profile")
    return (
        f"Retrieved procedure:\n{procedure_text}\n\n"
        f"Complaint text:\n{state['redacted_text']}\n\n"
        f"Device profile: {profile if profile else 'not yet identified'}\n\n"
        f"Investigation so far:\n{log_lines or '(none)'}"
    )


def extract_elements(state: ComplaintState) -> dict:
    """Assess all five state elements against the retrieved governing procedure."""
    logger.debug("extract_elements enter complaint_id=%s", state.get("complaint_id"))

    procedure_text = fetch_kb_texts(state["definition_docs"])
    llm = ChatAnthropic(model=MODEL_NAME).with_structured_output(  # type: ignore[call-arg]
        _ElementsOut, method="json_schema"
    )
    result = cast(
        _ElementsOut,
        llm.invoke(
            [
                ("system", _SYSTEM_PROMPT),
                ("human", _build_user_prompt(state, procedure_text)),
            ]
        ),
    )

    elements: dict[ElementName, ElementAssessment] = {}
    by_name = {a.element: a for a in result.assessments}
    for name in _ELEMENT_NAMES:
        assessment = by_name.get(name)
        elements[name] = ElementAssessment(
            element=name,
            status=assessment.status if assessment else "unresolved",  # type: ignore[typeddict-item]
            evidence=assessment.evidence if assessment else "not assessed",
            kb_citation=assessment.kb_citation if assessment else None,
        )

    logger.info(
        "extract_elements complaint_id=%s statuses=%s",
        state.get("complaint_id"),
        {k: v["status"] for k, v in elements.items()},
    )
    return {"elements": elements}
