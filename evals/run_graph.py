"""
run_graph.py

Runs a single eval case through the full triage graph, with LangSmith tracing
on, and reports the trace URL plus the final decision.

Full node-by-node detail (retrieval hits, element statuses, investigation
steps, rationale) belongs in the LangSmith trace, not console output --
inspect it there rather than re-deriving it here.

Usage:
    python -m evals.run_graph --id C-017
"""

import argparse
import json
import logging
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langsmith import Client

from epoche.config import CHECKPOINT_DB_PATH
from epoche.graph import build_graph
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

DATASET_PATH = Path("data/eval/complaints.jsonl")


def _load_case(case_id: str, path: Path) -> dict:
    """Find one case by id in the JSONL dataset."""
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        if case.get("id") == case_id:
            return case
    raise ValueError(f"case {case_id!r} not found in {path}")


def _initial_state(case: dict) -> ComplaintState:
    """Build the graph's initial state from an eval case."""
    return ComplaintState(
        complaint_id=case["id"],
        raw_text=case["complaint_text"],
        received_date=case["received_date"],
        model_number=case["model_number"],
        redacted_text="",
        pii_findings=[],
        device_profile=None,
        definition_docs=[],
        elements={},
        retrieved_docs=[],
        investigation_log=[],
        iteration=0,
        decision=None,
        rationale=None,
        governing_section=None,
        clock=None,
        due_date=None,
        narrative=None,
        human_override=None,
    )


def _run_config(case: dict, run_id: str, tags: list[str]) -> dict:
    """Build the LangGraph run config: thread id, run name, tags, metadata."""
    return {
        "configurable": {"thread_id": case["id"]},
        "run_id": run_id,
        "run_name": f"epoche-{case['id']}",
        "tags": tags,
        "metadata": {"expected": case["expected_decision"]},
    }


def _trace_url(run_id: str) -> str | None:
    """Look up the LangSmith trace URL for a run, if tracing is configured."""
    try:
        return Client().read_run(run_id).url
    except Exception:
        logger.warning("could not retrieve LangSmith trace URL for run_id=%s", run_id)
        return None


def run_case(case_id: str, path: Path, tags: list[str]) -> dict:
    """Run one eval case through the graph and report the outcome. Returns final state."""
    case = _load_case(case_id, path)
    run_id = str(uuid.uuid4())

    with SqliteSaver.from_conn_string(str(CHECKPOINT_DB_PATH)) as checkpointer:
        checkpointer.setup()
        # investigation_log accumulates (operator.add) across invocations on the
        # same thread_id -- without this, re-running the same case id stacks its
        # investigation history onto whatever a prior run left behind instead of
        # starting fresh. Scoped to this case only; other cases' checkpoints
        # (from a batch run) are untouched.
        checkpointer.delete_thread(case_id)
        graph = build_graph(checkpointer=checkpointer)
        result = graph.invoke(_initial_state(case), config=_run_config(case, run_id, tags))

    interrupted = "__interrupt__" in result
    logger.info("case=%s decision=%s interrupted=%s", case_id, result.get("decision"), interrupted)

    url = _trace_url(run_id)
    logger.info("trace: %s", url or f"(not found yet -- filter LangSmith by run_id={run_id})")
    return result


def main() -> int:
    """Parse arguments and run one case through the graph."""
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s | %(message)s")
    parser = argparse.ArgumentParser(description="Run one eval case through the triage graph")
    parser.add_argument("--id", required=True, help="Case id, e.g. C-017")
    parser.add_argument("--path", type=Path, default=DATASET_PATH)
    parser.add_argument("--tags", nargs="*", default=["smoke"])
    args = parser.parse_args()
    run_case(args.id, args.path, args.tags)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
