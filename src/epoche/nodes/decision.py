"""decide node: the three-way reportability decision, grounded in retrieved KB text.

The system prompt does not restate the determination sequence, its criteria,
or the escalation triggers -- that content lives in SOP-001/SOP-004 and is
supplied per call via the documents retrieve_procedure selected. The model
applies whatever sequence the retrieved text actually states.
"""

import logging

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.kb.ingest import get_store
from epoche.state import ComplaintState, Decision

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst determining \
reportability for a medical device complaint, using ONLY the retrieved procedure \
excerpts below as the governing rules. Do not use outside knowledge of medical \
device regulation beyond what is retrieved.

Apply the retrieved determination sequence to the element assessments provided \
and decide exactly one of: reportable, not_reportable, escalate.

Cite the specific governing section of the retrieved procedure your decision \
follows from."""


class _DecisionOut(BaseModel):
    decision: str = Field(description="one of: reportable, not_reportable, escalate")
    rationale: str
    kb_citation: str


def _fetch_kb_texts(doc_ids: list[str]) -> str:
    if not doc_ids:
        return "(no documents retrieved)"
    fetched = get_store().get(ids=doc_ids)
    pairs = zip(fetched["ids"], fetched["documents"], strict=True)
    return "\n\n---\n\n".join(f"[{doc_id}]\n{text}" for doc_id, text in pairs)


def decide(state: ComplaintState) -> dict:
    """Produce the reportable/not_reportable/escalate decision with a KB-cited rationale."""
    logger.debug("decide enter complaint_id=%s", state.get("complaint_id"))

    kb_text = _fetch_kb_texts(state["retrieved_docs"])
    elements_summary = "\n".join(
        f"- {name}: {a['status']} -- {a['evidence']}" for name, a in state["elements"].items()
    )
    human_prompt = (
        f"Element assessments:\n{elements_summary}\n\nKnowledge base excerpts:\n{kb_text}"
    )

    llm = ChatAnthropic(model=MODEL_NAME, temperature=0).with_structured_output(_DecisionOut)
    result = llm.invoke([("system", _SYSTEM_PROMPT), ("human", human_prompt)])

    decision: Decision = result.decision  # type: ignore[assignment]
    rationale = f"{result.rationale} (per {result.kb_citation})"
    logger.info("decide complaint_id=%s decision=%s", state.get("complaint_id"), decision)
    return {"decision": decision, "rationale": rationale}
