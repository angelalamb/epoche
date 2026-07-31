"""decide node: the three-way reportability decision, grounded in retrieved KB text.

PLACEHOLDER PROMPT pending SOP-001 (BUILD_PLAN.md Sec 12) -- rewire once the
real procedure document exists in data/kb/. Structure (decision + rationale +
citation) should not need to change, only the system prompt content.
"""

import logging

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from epoche.config import CHROMA_DIR, MODEL_NAME
from epoche.kb.ingest import COLLECTION_NAME, EMBEDDING_MODEL
from epoche.state import ComplaintState, Decision

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst deciding whether a \
medical device complaint is reportable under 21 CFR 803.50, using ONLY the provided \
knowledge-base excerpts as the governing procedure.

Decide exactly one of: reportable, not_reportable, escalate.
- escalate if any required element is unresolved, or the KB procedure itself says \
the case must go to a human adjudicator.
Cite the specific KB document id your decision follows from."""


class _DecisionOut(BaseModel):
    decision: str = Field(description="one of: reportable, not_reportable, escalate")
    rationale: str
    kb_citation: str


def _fetch_kb_texts(doc_ids: list[str]) -> str:
    from langchain_chroma import Chroma
    from langchain_community.embeddings import FastEmbedEmbeddings

    if not doc_ids:
        return "(no documents retrieved)"
    store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=FastEmbedEmbeddings(model_name=EMBEDDING_MODEL),
        persist_directory=str(CHROMA_DIR),
    )
    fetched = store.get(ids=doc_ids)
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
