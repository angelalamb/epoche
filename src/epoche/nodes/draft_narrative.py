"""draft_narrative node: writes the MDR narrative for reportable complaints only.

Runs after determine_clock, before record. Not a tool call -- narrative
drafting is free text generation from the already-decided record, so it is a
plain LLM node like extract_elements and decide.
"""

import logging

from langchain_anthropic import ChatAnthropic

from epoche.config import MODEL_NAME
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """Draft a concise MDR event narrative suitable for an FDA filing, \
based on the redacted complaint text, the element assessments, and the decision \
rationale provided. Plain factual prose, no PII, no speculation beyond what the \
record and rationale support."""


def draft_narrative(state: ComplaintState) -> dict:
    """Generate the filed-report narrative text for a reportable complaint."""
    logger.debug("draft_narrative enter complaint_id=%s", state.get("complaint_id"))

    elements_summary = "\n".join(
        f"- {name}: {a['status']} -- {a['evidence']}" for name, a in state["elements"].items()
    )
    human_prompt = (
        f"Redacted complaint:\n{state['redacted_text']}\n\n"
        f"Elements:\n{elements_summary}\n\n"
        f"Decision rationale:\n{state['rationale']}"
    )

    llm = ChatAnthropic(model=MODEL_NAME)  # type: ignore[call-arg]
    response = llm.invoke([("system", _SYSTEM_PROMPT), ("human", human_prompt)])

    logger.info("draft_narrative complaint_id=%s", state.get("complaint_id"))
    return {"narrative": response.content}
