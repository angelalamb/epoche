"""decide node: the three-way reportability decision, grounded in retrieved KB text.

The system prompt does not restate the determination sequence, its criteria,
or the escalation triggers -- that content lives in SOP-001/SOP-004 and is
supplied per call via the documents retrieve_procedure selected. The model
applies whatever sequence the retrieved text actually states.
"""

import logging
from typing import cast

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.kb.ingest import fetch_kb_texts
from epoche.state import ComplaintState, Decision

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst determining \
reportability for a medical device complaint, using ONLY the retrieved procedure \
excerpts below as the governing rules. Do not use outside knowledge of medical \
device regulation beyond what is retrieved.

Apply the retrieved determination sequence to the element assessments provided \
and decide exactly one of: reportable, not_reportable, escalate.

Cite the specific governing section of the retrieved procedure your decision \
follows from -- e.g. "SOP-001 Sec 5" -- separately from your rationale."""


class _DecisionOut(BaseModel):
    decision: str = Field(description="one of: reportable, not_reportable, escalate")
    rationale: str
    governing_section: str = Field(description='e.g. "SOP-001 Sec 5"')


def decide(state: ComplaintState) -> dict:
    """Produce the reportable/not_reportable/escalate decision with a KB-cited rationale."""
    logger.debug("decide enter complaint_id=%s", state.get("complaint_id"))

    kb_text = fetch_kb_texts(state["retrieved_docs"])
    elements_summary = "\n".join(
        f"- {name}: {a['status']} -- {a['evidence']}" for name, a in state["elements"].items()
    )
    human_prompt = (
        f"Element assessments:\n{elements_summary}\n\nKnowledge base excerpts:\n{kb_text}"
    )

    llm = ChatAnthropic(model=MODEL_NAME).with_structured_output(  # type: ignore[call-arg]
        _DecisionOut, method="json_schema"
    )
    result = cast(_DecisionOut, llm.invoke([("system", _SYSTEM_PROMPT), ("human", human_prompt)]))

    decision: Decision = result.decision  # type: ignore[assignment]
    logger.info("decide complaint_id=%s decision=%s", state.get("complaint_id"), decision)
    return {
        "decision": decision,
        "rationale": result.rationale,
        "governing_section": result.governing_section,
    }
