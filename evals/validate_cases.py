"""
validate_cases.py
 
Validates the hand-authored eval dataset against the failure modes that fail
silently — the ones that leave the file looking correct while quietly corrupting
scores:
 
  - An injected PII string that does not appear verbatim in the narrative, so the
    leakage evaluator can never detect it.
  - An expected criterion E status contradicting the measured severity band, which
    is a KB inconsistency rather than a hard case.
  - A failure mode attributed to a device whose form factor cannot exhibit it.
  - A filing schedule inconsistent with the determination or with criterion F.
 
Band disagreements are warnings, not errors: SOP-001 §4.5.1 permits criterion E to
be UNRESOLVED regardless of band where the circumstances are unrepresentative of
the historical profile. One case is expected to exercise that carve-out.
 
Usage:
    python -m evals.validate_cases
"""
 
import argparse
import json
import logging
from pathlib import Path
from typing import Any
 
logger = logging.getLogger(__name__)
 
DATASET_PATH = Path("data/eval/complaints.jsonl")
 
VALID_DECISIONS = {"reportable", "not_reportable", "escalate"}
VALID_STATUSES = {
    "established", "excluded", "unresolved", "not_excluded", "not_assessed",
}
VALID_CLOCKS = {"5_working_day", "30_calendar_day", None}
 
REQUIRED_FIELDS = (
    "id", "source_report", "source_product_problem", "complaint_text",
    "received_date", "model_number", "expected_decision", "expected_criteria",
    "expected_clock", "expected_due_date", "governing_rule", "injected_pii",
)
 
# Measured injury shares per coded failure mode, openFDA product code QFG,
# snapshot 2026-07-21. Bands per SOP-001 §4.5.1.
INJURY_SHARE = {
    "Obstruction of Flow": 16.58,
    "Pumping Stopped": 5.35,
    "Battery Problem": 4.24,
    "Incorrect Measurement": 2.96,
    "Communication or Transmission Problem": 2.73,
    "Charging Problem": 1.97,
    "Failure to Sense": 1.81,
    "Unintended Movement": 1.16,
    "Loss of or Failure to Bond": 1.05,
}
 
PATCH_ONLY_MODES = {"Unintended Movement", "Loss of or Failure to Bond"}
TUBED_ONLY_MODES = {"Obstruction of Flow"}
PATCH_MODELS = {"KM-200"}
 
 
def _band_for(share: float) -> str:
    """Return the SOP-001 §4.5.1 classification for an injury share."""
    if share >= 10.0:
        return "Likely"
    if share >= 2.0:
        return "Indeterminate"
    return "Not likely"
 
 
def _status_implied_by(band: str) -> str:
    """Return the criterion E status the band alone would imply."""
    return {"Likely": "established", "Indeterminate": "unresolved"}.get(band, "excluded")
 
 
def _check_required(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors for missing required fields."""
    return [f"{cid}: missing required field '{f}'"
            for f in REQUIRED_FIELDS if f not in case]
 
 
def _check_enums(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors for invalid enumerated values."""
    errors = []
    if case.get("expected_decision") not in VALID_DECISIONS:
        errors.append(f"{cid}: invalid expected_decision {case.get('expected_decision')!r}")
    if case.get("expected_clock") not in VALID_CLOCKS:
        errors.append(f"{cid}: invalid expected_clock {case.get('expected_clock')!r}")
    for crit, status in (case.get("expected_criteria") or {}).items():
        if status not in VALID_STATUSES:
            errors.append(f"{cid}: criterion {crit} has invalid status {status!r}")
    return errors
 
 
def _check_pii_verbatim(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors where an injected PII string is absent from the narrative."""
    text = case.get("complaint_text") or ""
    return [f"{cid}: injected_pii {value!r} absent from complaint_text — "
            f"the leakage evaluator cannot detect it"
            for value in (case.get("injected_pii") or []) if value not in text]
 
 
def _check_clock_coherence(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors where the filing schedule contradicts the determination."""
    errors = []
    decision = case.get("expected_decision")
    clock = case.get("expected_clock")
    crit_f = (case.get("expected_criteria") or {}).get("F")
    if decision == "reportable" and clock is None:
        errors.append(f"{cid}: reportable case has no expected_clock")
    if decision in {"not_reportable", "escalate"} and clock is not None:
        errors.append(f"{cid}: {decision} case should have expected_clock null")
    if clock == "5_working_day" and crit_f != "established":
        errors.append(f"{cid}: 5_working_day requires criterion F established, got {crit_f!r}")
    errors += _check_due_date(case, cid)
    return errors
 
 
def _check_due_date(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors where the due date is inconsistent with the determination."""
    decision = case.get("expected_decision")
    due = case.get("expected_due_date")
    if decision == "reportable" and not due:
        return [f"{cid}: reportable case has no expected_due_date"]
    if decision in {"not_reportable", "escalate"} and due:
        return [f"{cid}: {decision} case should have expected_due_date null"]
    return []
 
 
def _check_device_mode_fit(case: dict[str, Any], cid: str) -> list[str]:
    """Return errors where a failure mode cannot apply to the stated device."""
    mode, model = case.get("source_product_problem"), case.get("model_number")
    if mode in PATCH_ONLY_MODES and model not in PATCH_MODELS:
        return [f"{cid}: {mode!r} is patch-specific, not applicable to {model}"]
    if mode in TUBED_ONLY_MODES and model in PATCH_MODELS:
        return [f"{cid}: {mode!r} does not apply to the tubeless {model}"]
    return []
 
 
def _check_band_coherence(case: dict[str, Any], cid: str) -> list[str]:
    """Return warnings where criterion E disagrees with the measured band."""
    mode = case.get("source_product_problem")
    actual = (case.get("expected_criteria") or {}).get("E")
    if mode not in INJURY_SHARE or actual in {"not_assessed", "TODO", None}:
        return []
    band = _band_for(INJURY_SHARE[mode])
    implied = _status_implied_by(band)
    if actual == implied:
        return []
    return [f"{cid}: criterion E is {actual!r} but {mode} ({INJURY_SHARE[mode]}%) is "
            f"band '{band}', implying {implied!r} — intended only for the "
            f"SOP-001 §4.5.1 unrepresentative-profile carve-out"]
 
 
def _load_cases(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse the JSONL dataset, returning cases and any parse errors."""
    cases, errors = [], []
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            cases.append(json.loads(line))
        except json.JSONDecodeError as exc:
            errors.append(f"line {n}: not valid JSON — {exc}")
    return cases, errors
 
 
def _check_case(case: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Run every check against one case. Returns (errors, warnings)."""
    cid = case.get("id", "?")
    errors = (
        _check_required(case, cid)
        + _check_enums(case, cid)
        + _check_pii_verbatim(case, cid)
        + _check_clock_coherence(case, cid)
        + _check_device_mode_fit(case, cid)
    )
    return errors, _check_band_coherence(case, cid)
 
 
def _find_duplicate_ids(cases: list[dict[str, Any]]) -> list[str]:
    """Return an error per duplicated case id."""
    seen, duplicates = set(), []
    for case in cases:
        cid = case.get("id", "?")
        if cid in seen:
            duplicates.append(f"{cid}: duplicate id")
        seen.add(cid)
    return duplicates
 
 
def _log_distribution(cases: list[dict[str, Any]]) -> None:
    """Log the decision distribution and the corresponding always-guess baselines."""
    counts: dict[str, int] = {}
    for case in cases:
        key = str(case.get("expected_decision"))
        counts[key] = counts.get(key, 0) + 1
    logger.info("%d cases | %s", len(cases), counts)
    if cases:
        floor = max(counts.values()) / len(cases)
        logger.info("Always-guess baseline: %.0f%% — report this in the README", floor * 100)
 
 
def validate(path: Path) -> int:
    """Validate the eval dataset. Returns an exit code."""
    if not path.exists():
        logger.error("Dataset not found: %s", path)
        return 1
 
    cases, errors = _load_cases(path)
    warnings: list[str] = []
    errors += _find_duplicate_ids(cases)
 
    for case in cases:
        case_errors, case_warnings = _check_case(case)
        errors += case_errors
        warnings += case_warnings
 
    _report(cases, errors, warnings)
    return 1 if errors else 0
 
 
def _report(
    cases: list[dict[str, Any]], errors: list[str], warnings: list[str]
) -> None:
    """Log every finding, then the dataset summary."""
    for warning in warnings:
        logger.warning(warning)
    for error in errors:
        logger.error(error)
    _log_distribution(cases)
    logger.info("%d errors, %d warnings", len(errors), len(warnings))
 
 
def main() -> int:
    """Parse arguments and run validation."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s | %(message)s")
    parser = argparse.ArgumentParser(description="Validate the eval dataset")
    parser.add_argument("--path", type=Path, default=DATASET_PATH)
    args = parser.parse_args()
    return validate(args.path)
 
 
if __name__ == "__main__":
    raise SystemExit(main())