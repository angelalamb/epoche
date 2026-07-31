"""Intake node: assigns identifiers and extracts what's mechanically extractable.

No LLM call -- complaint_id/received_date/model_number are either provided by
the caller or pulled by simple pattern matching, not judgment.
"""

import logging
import re
from datetime import date

from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

MODEL_NUMBER_PATTERN = re.compile(r"\bKM-(?:100|200|50)\b")


def intake(state: ComplaintState) -> dict:
    """Populate complaint_id, received_date, and model_number if not already set."""
    logger.debug("intake enter complaint_id=%s", state.get("complaint_id"))

    received_date = state.get("received_date") or date.today().isoformat()
    match = MODEL_NUMBER_PATTERN.search(state["raw_text"])
    model_number = state.get("model_number") or (match.group(0) if match else None)

    logger.debug("intake exit received_date=%s model_number=%s", received_date, model_number)
    return {"received_date": received_date, "model_number": model_number}
