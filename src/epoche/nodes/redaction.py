"""PII redaction node: regex-only, deterministic by design.

The leakage eval is a hard assertion that injected identifiers never 
reach an output field, so redaction must never depend on model judgment.
Patterns are tuned against the Faker-injected fixture categories used in 
data/eval/complaints.jsonl, not general-purpose NER -- this is a known 
precision/recall tradeoff, see README "what I'd improve."
"""

import logging
import re

from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

_PATTERNS: dict[str, re.Pattern[str]] = {
    "mrn": re.compile(r"\bMRN[-\s]?\d{6,8}\b", re.IGNORECASE),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    # Handles the country-code, area-code, and extension variants Faker emits --
    # verified against 20 seeded fake.phone_number() outputs before wiring in.
    "phone_number": re.compile(
        r"\b(?:\+?1[-.\s]?)?"
        r"\(?\d{3}\)?[-.\s]?"
        r"\d{3}[-.\s]?\d{4}"
        r"(?:\s?(?:x|ext\.?|extension)\s?\d{1,6})?",
        re.IGNORECASE,
    ),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "date_of_birth": re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    # Best-effort: two-or-more capitalized words in a row, e.g. "Marcus Whitfield".
    # Deliberately narrow -- broadening this risks redacting clinical terms.
    "person_name": re.compile(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)+\b"),
    # Labelled form only (SOP-007 Sec 3: geography below state level is not
    # entered into the register). Matching bare 5-digit numbers would catch
    # glucose values, firmware versions, and report numbers -- over-redaction
    # is a real failure mode, not a safer default.
    "postcode": re.compile(r"\b(?:ZIP|zip code)[:\s]+(\d{5})(?:-\d{4})?\b", re.IGNORECASE),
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
    # raw_text has done its only job (producing redacted_text) and every downstream
    # node receives the full state -- LangGraph/LangSmith trace it as node input, so
    # an uncleared raw_text would carry unredacted PII into every trace for the rest
    # of the run. redacted_text is what every downstream node actually reads.
    return {
        "redacted_text": text,
        "pii_findings": findings,
        "raw_text": "[cleared after redact_pii]",
    }
