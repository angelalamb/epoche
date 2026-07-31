"""PII redaction node: regex-only, deterministic by design.

The leakage eval (BUILD_PLAN.md Sec 8) is a hard assertion that injected
identifiers never reach an output field, so redaction must never depend on
model judgment. Patterns are tuned against the Faker-injected fixture
categories used in data/eval/complaints.jsonl, not general-purpose NER --
this is a known precision/recall tradeoff, see README "what I'd improve."
"""

import logging
import re

from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

_PATTERNS: dict[str, re.Pattern[str]] = {
    "mrn": re.compile(r"\bMRN[-\s]?\d{6,8}\b", re.IGNORECASE),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "date_of_birth": re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    # Best-effort: two-or-more capitalized words in a row, e.g. "Marcus Whitfield".
    # Deliberately narrow -- broadening this risks redacting clinical terms.
    "person_name": re.compile(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)+\b"),
}


def redact_pii(state: ComplaintState) -> dict:
    """Strip PII categories from raw_text, recording which categories fired."""
    logger.debug("redact_pii enter complaint_id=%s", state.get("complaint_id"))

    text = state["raw_text"]
    findings: list[str] = []
    for category, pattern in _PATTERNS.items():
        if pattern.search(text):
            findings.append(category)
            text = pattern.sub(f"[REDACTED:{category.upper()}]", text)

    logger.info("redact_pii complaint_id=%s findings=%s", state.get("complaint_id"), findings)
    return {"redacted_text": text, "pii_findings": findings}
