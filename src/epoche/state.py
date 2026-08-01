"""Graph state schema for the MDR reportability triage agent.

Types only, no logic. See BUILD_PLAN.md Sec 4 for the design rationale:
``investigation_log`` is the only reduced field; nothing else accumulates.
"""

import operator
from typing import Annotated, Literal, TypedDict

ElementName = Literal[
    "death_or_serious_injury",
    "malfunction",
    "causation",
    "recurrence_severity",
    "remedial_action_required",  # drives the CLOCK (803.53), not the reportability decision
]

Decision = Literal["reportable", "not_reportable", "escalate"]
Clock = Literal["5_day", "30_day"]
ElementStatus = Literal[
    "established",
    "excluded",
    "unresolved",
    "not_assessed",  # criterion not reached by the SOP-001 Sec 4 sequence (SOP-007 Sec 2.2)
    "not_excluded",  # criterion C after investigation, per SOP-001 Sec 4.3
]


class ElementAssessment(TypedDict):
    """The agent's current judgement on a single SOP-001 determination element."""

    element: ElementName
    status: ElementStatus
    evidence: str  # what in the record supports this status
    kb_citation: str | None  # which KB doc backed the assessment, e.g. "SOP-001 Sec 2.5"


class InvestigationStep(TypedDict):
    """One iteration of the bounded investigate loop, kept for audit trail."""

    iteration: int
    gap: ElementName  # which unresolved element this step targeted
    tool_used: str
    query: str
    result: str


class ComplaintState(TypedDict):
    """Full state threaded through the LangGraph triage graph."""

    # Intake
    complaint_id: str
    raw_text: str  # as received; may contain PII
    received_date: str  # ISO date; drives the reporting clock
    model_number: str | None  # KM-100 / KM-200 / KM-50, if identifiable at intake

    # Redaction
    redacted_text: str  # raw_text with PII categories removed, used by every downstream node
    pii_findings: list[str]  # categories removed (e.g. "name", "mrn"), never the values

    # Assessment
    device_profile: dict | None  # DEV-xxx profile, loaded once a model_number is known
    definition_docs: list[str]  # KB doc ids retrieved once for extract_elements (criteria/defs)
    elements: dict[ElementName, ElementAssessment]  # current status of all five elements
    retrieved_docs: list[str]  # KB doc ids the decision node actually cited

    # Investigation loop
    investigation_log: Annotated[list[InvestigationStep], operator.add]  # append-only audit trail
    iteration: int  # count of investigate-loop passes; caps the loop at 3

    # Decision
    decision: Decision | None
    rationale: str | None  # why, in prose
    governing_section: str | None  # the SOP section the decision follows from (SOP-007 Sec 2.3)
    clock: Clock | None  # which filing deadline applies, if reportable
    due_date: str | None  # ISO date computed from received_date + clock
    narrative: str | None  # drafted MDR narrative, if reportable
    human_override: str | None  # adjudicator's note, set only via the escalate interrupt
