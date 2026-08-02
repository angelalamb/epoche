"""
run_baseline.py

The baseline arm: one LLM call per case, the entire knowledge base in context,
no graph, no retrieval, no tools, no investigation loop. Built to measure what
the graph buys over a single well-prompted call -- at 10 KB documents, "paste
it all in and ask" is a legitimate competing design, not a strawman.

Both arms differ ONLY in retrieval, tools, and the investigation loop:
- Redaction reuses epoche.nodes.redaction.redact_pii verbatim (deterministic,
  no dependency on the graph).
- The clock/due-date computation reuses epoche.nodes.clock.determine_clock
  verbatim, applied to this call's own remedial_action_required assessment --
  date arithmetic is not a place to introduce a second difference between
  arms. Unlike the graph, nothing prevented this call from landing on
  "reportable" with remedial_action_required still unresolved (there is no
  investigation loop to force resolution first); when that happens
  determine_clock raises by design, and this script records the failure
  rather than crashing the whole pass -- itself a data point about what the
  investigation loop buys.
- The prompt gets the same procedural framing extract_elements and decide
  get (the five-key mapping, the status glossary, citation requirements) but
  never the criteria, definitions, or severity bands themselves -- those
  come from the KB text below, same as the graph's retrieval.

Usage:
    python -m evals.run_baseline --id C-017
    python -m evals.run_baseline --all
"""

import argparse
import json
import logging
import time
import uuid
from pathlib import Path
from typing import cast

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.runnables import RunnableConfig
from langsmith import Client
from pydantic import BaseModel, Field

from epoche.config import MODEL_NAME
from epoche.kb.ingest import fetch_kb_texts, get_store
from epoche.nodes.clock import ClockDeterminationError, determine_clock
from epoche.nodes.redaction import redact_pii
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

DATASET_PATH = Path("data/eval/complaints.jsonl")
OUT_PATH = Path("data/eval/baseline_results.json")

_ELEMENT_NAMES = (
    "death_or_serious_injury",
    "malfunction",
    "causation",
    "recurrence_severity",
    "remedial_action_required",
)

_SYSTEM_PROMPT = """You are a post-market surveillance analyst determining MDR \
reportability for a medical device complaint under 21 CFR 803, using ONLY the \
knowledge base excerpts below as the governing definitions, criteria, and \
determination sequence. Do not use outside knowledge of medical device \
regulation beyond what is provided.

FIRST, assess the complaint against reportability criteria A through F. Map \
your assessment onto exactly these five keys, per the KB's own treatment of \
criteria A and B as a single fact:
- death_or_serious_injury (criteria A and B)
- causation (criterion C)
- malfunction (criterion D)
- recurrence_severity (criterion E)
- remedial_action_required (criterion F)

For each key, decide status as one of:
- "established": the KB's standard for this criterion is met
- "excluded": the KB affirmatively rules it out
- "unresolved": the KB's sequence does reach this criterion, but the record \
does not say enough either way under its standard
- "not_assessed": the KB's own sequence does not reach this criterion at \
all, given the status of the criteria that precede it in that sequence -- \
distinct from "unresolved," which means the sequence was reached but not \
resolved
- "not_excluded": causation only -- the KB resolves this criterion forward \
where the record raises no affirmative evidence of exclusion, per SOP-001 \
§4.3, rather than leaving it unresolved

Do not infer a status the KB would not support. Cite the specific complaint \
text you relied on for each status, and the specific KB section you relied \
on (e.g. "SOP-003 §3.1").

THEN, apply the KB's determination sequence to your own element assessments \
and decide exactly one of: reportable, not_reportable, escalate. Cite the \
specific governing section your decision follows from -- e.g. "SOP-001 Sec \
5" -- separately from your rationale.

You have the complete knowledge base and the complaint text, with no ability \
to ask a follow-up question or request a device record. If the record does \
not resolve a question the KB's sequence reaches, say so as UNRESOLVED \
rather than guessing."""


class _BaselineElementOut(BaseModel):
    element: str
    status: str = Field(
        description="one of: established, excluded, unresolved, not_assessed, not_excluded"
    )
    evidence: str
    kb_citation: str = Field(
        description="the specific SOP section relied on, e.g. 'SOP-003 §3.1' "
        "or 'SOP-002 §2.11 limb (c)'"
    )


class _BaselineOut(BaseModel):
    elements: list[_BaselineElementOut]
    decision: str = Field(description="one of: reportable, not_reportable, escalate")
    rationale: str
    governing_section: str = Field(description='e.g. "SOP-001 Sec 5"')


def load_cases(path: Path = DATASET_PATH) -> list[dict]:
    cases = []
    for line in path.read_text().splitlines():
        if line.strip():
            cases.append(json.loads(line))
    return cases


def _load_case(case_id: str, path: Path = DATASET_PATH) -> dict:
    for case in load_cases(path):
        if case["id"] == case_id:
            return case
    raise ValueError(f"case {case_id!r} not found in {path}")


def all_kb_text() -> tuple[str, list[str]]:
    """Fetch every indexed KB doc through the same store/fetch path the graph
    uses, so both arms see identical (Related-Documents-stripped) text."""
    doc_ids = sorted(get_store().get()["ids"])
    return fetch_kb_texts(doc_ids), doc_ids


def run_config(case: dict, run_id: uuid.UUID) -> RunnableConfig:
    return {
        "run_id": run_id,
        "run_name": f"epoche-baseline-{case['id']}",
        "tags": ["sanity", "baseline", "v2"],
        "metadata": {
            "case_id": case["id"],
            "source_report": case["source_report"],
            "expected_decision": case["expected_decision"],
            "governing_rule": case["governing_rule"],
            "product_problem": case["source_product_problem"],
            "device": case["model_number"],
            "has_pii": bool(case["injected_pii"]),
        },
    }


def run_stats(run_id: uuid.UUID, client: Client, attempts: int = 3, delay: float = 2.0) -> dict:
    """Token/cost aggregate onto the root run in LangSmith but can lag briefly
    right after invoke() returns -- short retry, not a hard dependency."""
    for i in range(attempts):
        try:
            run = client.read_run(run_id)
            if run.total_tokens:
                return {
                    "prompt_tokens": run.prompt_tokens,
                    "completion_tokens": run.completion_tokens,
                    "total_tokens": run.total_tokens,
                    "total_cost": float(run.total_cost) if run.total_cost is not None else None,
                }
        except Exception:
            pass
        if i < attempts - 1:
            time.sleep(delay)
    return {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "total_cost": None,
    }


def trace_url(run_id: uuid.UUID, client: Client) -> str | None:
    try:
        return client.read_run(run_id).url
    except Exception:
        return None


def check_pii_survives(case: dict, redacted_text: str, rationale: str, elements: dict) -> list[str]:
    fields = [redacted_text, rationale or "", json.dumps(elements, default=str)]
    leaked = []
    for val in case.get("injected_pii") or []:
        if any(val in f for f in fields):
            leaked.append(val)
    return leaked


def _combine_ab(a_status: str, b_status: str) -> str:
    priority = ["established", "unresolved", "excluded", "not_assessed"]

    def rank(s):
        return priority.index(s) if s in priority else len(priority)

    return a_status if rank(a_status) <= rank(b_status) else b_status


def score_criteria(case: dict, elements: dict, decision: str | None) -> tuple[dict, dict, dict]:
    expected = case["expected_criteria"]

    def status_of(name):
        return (elements.get(name) or {}).get("status")

    ab_expected = _combine_ab(expected["A"], expected["B"])
    actual = {
        "A/B": status_of("death_or_serious_injury"),
        "C": status_of("causation"),
        "D": status_of("malfunction"),
        "E": status_of("recurrence_severity"),
        "F": status_of("remedial_action_required"),
    }
    expected_combined = {
        "A/B": ab_expected,
        "C": expected["C"],
        "D": expected["D"],
        "E": expected["E"],
        "F": expected["F"],
    }
    agree = {k: (actual[k] == expected_combined[k]) for k in actual}
    return expected_combined, actual, agree


def run_case(case: dict, kb_text: str, client: Client) -> dict:
    """Run one case through the baseline arm and score it against expected."""
    # redact_pii only reads "raw_text" at runtime; the partial dict is safe even
    # though it doesn't satisfy every ComplaintState key the type expects.
    redaction = redact_pii(cast(ComplaintState, {"raw_text": case["complaint_text"]}))
    redacted_text = redaction["redacted_text"]

    human_prompt = (
        f"Knowledge base:\n{kb_text}\n\n"
        f"Complaint text:\n{redacted_text}\n\n"
        f"Device model number: {case.get('model_number') or 'not identified'}"
    )

    llm = ChatAnthropic(model=MODEL_NAME).with_structured_output(  # type: ignore[call-arg]
        _BaselineOut, method="json_schema"
    )
    run_id = uuid.uuid4()
    start = time.perf_counter()
    result = cast(
        _BaselineOut,
        llm.invoke(
            [("system", _SYSTEM_PROMPT), ("human", human_prompt)],
            config=run_config(case, run_id),
        ),
    )
    elapsed = time.perf_counter() - start

    by_name = {a.element: a for a in result.elements}
    elements: dict[str, dict] = {}
    for name in _ELEMENT_NAMES:
        a = by_name.get(name)
        elements[name] = {
            "status": a.status if a else "unresolved",
            "evidence": a.evidence if a else "not assessed",
            "kb_citation": a.kb_citation if a else None,
        }

    clock = None
    due_date = None
    clock_error = None
    if result.decision == "reportable":
        try:
            # same partial-dict reuse as redact_pii above -- determine_clock only
            # reads these three keys.
            clock_result = determine_clock(
                cast(
                    ComplaintState,
                    {
                        "elements": elements,
                        "received_date": case["received_date"],
                        "complaint_id": case["id"],
                    },
                )
            )
            clock = clock_result["clock"]
            due_date = clock_result["due_date"]
        except ClockDeterminationError as exc:
            clock_error = str(exc)
            logger.warning("baseline clock_error complaint_id=%s: %s", case["id"], exc)

    expected_crit, actual_crit, crit_agree = score_criteria(case, elements, result.decision)
    leaked = check_pii_survives(case, redacted_text, result.rationale, elements)
    stats = run_stats(run_id, client)

    return {
        "id": case["id"],
        "governing_rule": case["governing_rule"],
        "has_pii": bool(case.get("injected_pii")),
        "expected_decision": case["expected_decision"],
        "actual_decision": result.decision,
        "decision_correct": result.decision == case["expected_decision"],
        "expected_criteria": expected_crit,
        "actual_criteria": actual_crit,
        "criteria_agree": crit_agree,
        "rationale": result.rationale,
        "governing_section": result.governing_section,
        "expected_clock": case["expected_clock"],
        "actual_clock": clock,
        "clock_error": clock_error,
        "expected_due_date": case["expected_due_date"],
        "actual_due_date": due_date,
        "pii_leaked": leaked,
        "trace_url": trace_url(run_id, client),
        "latency_seconds": round(elapsed, 2),
        "prompt_tokens": stats["prompt_tokens"],
        "completion_tokens": stats["completion_tokens"],
        "total_tokens": stats["total_tokens"],
        "total_cost": stats["total_cost"],
        "elements_full": elements,
    }


def main() -> int:
    load_dotenv()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)-8s | %(message)s")
    parser = argparse.ArgumentParser(description="Run eval case(s) through the baseline arm")
    parser.add_argument("--id", help="Single case id, e.g. C-017")
    parser.add_argument("--all", action="store_true", help="Run every case in the dataset")
    parser.add_argument("--path", type=Path, default=DATASET_PATH)
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    args = parser.parse_args()

    if not args.id and not args.all:
        parser.error("pass --id CASE_ID or --all")

    cases = [_load_case(args.id, args.path)] if args.id else load_cases(args.path)
    kb_text, doc_ids = all_kb_text()
    logger.info("baseline kb doc_ids=%s chars=%d", doc_ids, len(kb_text))

    client = Client()
    # Merge into whatever's already on disk, keyed by case id, so a single-case
    # --id run updates just that record instead of clobbering a prior --all pass.
    existing = json.loads(args.out.read_text()) if args.out.exists() else []
    results_by_id = {r["id"]: r for r in existing}
    for case in cases:
        print(f"=== {case['id']} ===", flush=True)
        try:
            record = run_case(case, kb_text, client)
        except Exception as exc:
            print(f"  CRASH: {type(exc).__name__}: {exc}", flush=True)
            results_by_id[case["id"]] = {"id": case["id"], "crash": f"{type(exc).__name__}: {exc}"}
            args.out.write_text(
                json.dumps(list(results_by_id.values()), indent=2, ensure_ascii=False, default=str)
            )
            continue

        results_by_id[case["id"]] = record
        print(
            f"  decision={record['actual_decision']!r} expected={record['expected_decision']!r} "
            f"{'OK' if record['decision_correct'] else 'MISMATCH'}",
            flush=True,
        )
        print(f"  criteria_agree={record['criteria_agree']}", flush=True)
        print(
            f"  latency={record['latency_seconds']}s tokens={record['total_tokens']} "
            f"cost={record['total_cost']}",
            flush=True,
        )
        if record["clock_error"]:
            print(f"  !!! CLOCK ERROR: {record['clock_error']}", flush=True)
        if record["pii_leaked"]:
            print(f"  !!! PII LEAKED: {record['pii_leaked']}", flush=True)

        # incremental write -- a crash partway through must not lose prior cases
        args.out.write_text(
            json.dumps(list(results_by_id.values()), indent=2, ensure_ascii=False, default=str)
        )

    print("\ndone. results written to", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
