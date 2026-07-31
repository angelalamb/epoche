"""extract_elements node: LLM assessment of the six SOP-001 determination criteria.

Runs before retrieve_procedure in the graph (BUILD_PLAN.md Sec 5), so this node
retrieves for itself: a similarity search against the same KB index, scoped to
the governing procedure and definitions, rather than the case-specific
retrieval retrieve_procedure performs later for the decide node's citation.

The system prompt names criteria A-F as identifiers only and does not restate
what any of them mean -- that content lives in SOP-001/SOP-002 and is supplied
per call via retrieval. A prompt that embeds the procedure would make the KB
decorative.
"""

import logging

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.kb.ingest import get_store
from epoche.state import ComplaintState, ElementAssessment, ElementName

logger = logging.getLogger(__name__)

_ELEMENT_NAMES: tuple[ElementName, ...] = (
    "death_or_serious_injury",
    "malfunction",
    "causation",
    "recurrence_severity",
    "remedial_action_required",
)

# Fixed, not case-specific: this node always needs the same governing documents
# (the determination sequence and its definitions), unlike retrieve_procedure's
# per-case query. k is set above the default RETRIEVAL_TOP_K to make it more
# likely both SOP-001 and SOP-002 land in the result set.
_PROCEDURE_QUERY = (
    "reportability determination criteria A through F: death, serious injury, "
    "causation, malfunction, recurrence prong, remedial action -- status "
    "established, excluded, or unresolved"
)
_PROCEDURE_RETRIEVAL_K = 4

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
- "unresolved": the record does not say enough either way under that standard

Do not infer a status the retrieved procedure would not support. Cite the \
specific complaint text you relied on for each status."""


class _ElementAssessmentOut(BaseModel):
    element: str
    status: str = Field(description="one of: established, excluded, unresolved")
    evidence: str


class _ElementsOut(BaseModel):
    assessments: list[_ElementAssessmentOut]


def _retrieve_procedure_text() -> str:
    results = get_store().similarity_search(_PROCEDURE_QUERY, k=_PROCEDURE_RETRIEVAL_K)
    return "\n\n---\n\n".join(f"[{doc.metadata['doc_id']}]\n{doc.page_content}" for doc in results)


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

    procedure_text = _retrieve_procedure_text()
    llm = ChatAnthropic(model=MODEL_NAME, temperature=0).with_structured_output(_ElementsOut)
    result = llm.invoke(
        [
            ("system", _SYSTEM_PROMPT),
            ("human", _build_user_prompt(state, procedure_text)),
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
