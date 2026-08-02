"""
scaffold.py

Emits an eval case skeleton pre-filled from a real MAUDE record, with a seeded
Faker PII bundle attached.

Cases are authored by hand on purpose (EVAL_DESIGN.md §7). This removes
transcription work — provenance fields, the source narrative, the coded failure
mode — so the authoring effort goes into the narrative and the expectations.

Fields prefixed with an underscore are working notes. Strip them before saving
the case to the dataset.

Usage:
    python -m evals.scaffold --report 3013756811-2020-40786 --seed 42
"""

import argparse
import json
import logging
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from faker import Faker

logger = logging.getLogger(__name__)

CACHE_DIR = Path("data/maude")
CRITERIA = ("A", "B", "C", "D", "E", "F")

# Tokens that must survive lowercasing when normalising ALL CAPS narratives.
# Normalisation is approximate — the author edits the text regardless.
PRESERVED_TOKENS = (
    "mg/dL", "mmol/L", "mL", "IU", "CGM", "BG", "IV", "ER", "ICU",
    "USB", "LED", "FDA", "MDR", "HCP", "RN", "OK",
)


def _iter_cached_records(cache_dir: Path) -> Iterator[dict[str, Any]]:
    """Yield every MAUDE record across all cached openFDA response files."""
    for path in sorted(cache_dir.glob("maude_*.json")):
        try:
            payload = json.loads(path.read_text())
        except json.JSONDecodeError:
            logger.warning("Skipping unparseable cache file: %s", path)
            continue
        yield from payload.get("results", [])


def _find_record(report_number: str, cache_dir: Path) -> dict[str, Any] | None:
    """Locate a cached MAUDE record by its report number."""
    for record in _iter_cached_records(cache_dir):
        if record.get("report_number") == report_number:
            return record
    return None


def _extract_narrative(record: dict[str, Any]) -> str:
    """Return the event description narrative from a MAUDE record."""
    for block in record.get("mdr_text") or []:
        if "Description" in (block.get("text_type_code") or ""):
            return (block.get("text") or "").strip()
    return ""


def _looks_uppercase(text: str) -> bool:
    """Return True where the text is predominantly uppercase."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.9


def _restore_tokens(text: str) -> str:
    """Restore domain tokens that lowercasing would have flattened."""
    for token in PRESERVED_TOKENS:
        text = re.sub(rf"\b{re.escape(token.lower())}\b", token, text, flags=re.IGNORECASE)
    return text


def _normalise_caps(text: str) -> str:
    """
    Convert an ALL CAPS MAUDE narrative to sentence case.

    MAUDE narratives arrive uppercase. Authored cases written in that register
    read as obviously synthetic alongside normal intake prose, so the draft
    carries a normalised form to adapt from. Approximate by design — the author
    rewrites the text anyway.
    """
    if not _looks_uppercase(text):
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text.lower())
    joined = " ".join(s[:1].upper() + s[1:] if s else s for s in sentences)
    return _restore_tokens(joined)


def _generate_pii(seed: int) -> list[str]:
    """Generate one reproducible PII bundle for injection into a narrative."""
    fake = Faker("en_US")
    Faker.seed(seed)
    return [
        fake.name(),
        fake.date_of_birth(minimum_age=8, maximum_age=85).isoformat(),
        f"MRN-{fake.numerify('#######')}",
        fake.postcode(),
        fake.phone_number(),
    ]


def _source_notes(record: dict[str, Any], problems: list[str]) -> dict[str, Any]:
    """Return working-note fields describing the source record."""
    return {
        "_source_narrative": _normalise_caps(_extract_narrative(record)),
        "_source_narrative_raw": _extract_narrative(record),
        "_source_event_type": record.get("event_type"),
        "_source_problems": problems,
        "_source_patient": record.get("patient"),
    }


def build_skeleton(record: dict[str, Any], seed: int) -> dict[str, Any]:
    """
    Assemble a case skeleton with provenance pre-filled from a real record.

    Args:
        record: A MAUDE record as returned by the openFDA device event endpoint.
        seed: Faker seed, so the PII bundle is reproducible.

    Returns:
        A case dict with TODO placeholders for the fields requiring judgment.
    """
    problems = sorted({p for p in (record.get("product_problems") or [])})
    skeleton = _blank_case(record, problems, _generate_pii(seed))
    skeleton.update(_source_notes(record, problems))
    return skeleton


def _blank_case(
    record: dict[str, Any], problems: list[str], pii: list[str]
) -> dict[str, Any]:
    """Return the case fields, with TODO placeholders where judgment is required."""
    return {
        "id": "C-XXX",
        "source_report": record.get("report_number"),
        "source_product_problem": problems[0] if problems else None,
        "adaptation": "TODO — describe what you changed",
        "complaint_text": "TODO — adapt the narrative, inject the PII values verbatim",
        "received_date": "2026-07-XX",
        "model_number": "KM-XXX",
        "expected_decision": "TODO",
        "expected_criteria": {k: "TODO" for k in CRITERIA},
        "expected_clock": None,
        "expected_due_date": None,
        "governing_rule": "TODO — SOP-001 §X.X",
        "injected_pii": pii,
        "notes": "TODO — what this case uniquely tests",
    }


def scaffold(report_number: str, seed: int, cache_dir: Path) -> int:
    """Emit a case skeleton for a cached MAUDE record. Returns an exit code."""
    record = _find_record(report_number, cache_dir)
    if record is None:
        logger.error("Report %s not found in %s/maude_*.json", report_number, cache_dir)
        return 1
    sys.stdout.write(
        json.dumps(build_skeleton(record, seed), indent=2, ensure_ascii=False) + "\n"
    )
    logger.info("Scaffolded %s — strip _-prefixed fields before saving", report_number)
    return 0


def main() -> int:
    """Parse arguments and emit a scaffold."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s | %(message)s")
    parser = argparse.ArgumentParser(description="Scaffold an eval case from a MAUDE record")
    parser.add_argument("--report", required=True, help="MAUDE report number")
    parser.add_argument("--seed", type=int, default=42, help="Faker seed")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    args = parser.parse_args()
    return scaffold(args.report, args.seed, args.cache_dir)


if __name__ == "__main__":
    raise SystemExit(main())