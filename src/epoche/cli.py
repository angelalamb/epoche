"""CLI entry point (Typer + Rich). Logging is configured here, and only here."""

import logging
import uuid
from pathlib import Path

import typer
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from rich.console import Console
from rich.panel import Panel

from epoche.config import CHECKPOINT_DB_PATH, configure_logging, ensure_data_dirs
from epoche.graph import build_graph
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)
console = Console()
app = typer.Typer(help="Epoche: MDR reportability triage agent for medical device complaints.")


def _initial_state(complaint_id: str, raw_text: str) -> ComplaintState:
    return ComplaintState(
        complaint_id=complaint_id,
        raw_text=raw_text,
        received_date="",
        model_number=None,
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


@app.command()
def triage(
    complaint_file: Path = typer.Argument(..., help="Path to a text file with the complaint."),  # noqa: B008
    complaint_id: str = typer.Option(None, help="Complaint id; generated if omitted."),
) -> None:
    """Run one complaint through the triage graph, prompting for adjudication on escalate."""
    load_dotenv()
    configure_logging()
    ensure_data_dirs()

    cid = complaint_id or f"C-{uuid.uuid4().hex[:8]}"
    initial_state = _initial_state(cid, complaint_file.read_text())
    logger.info("triage start complaint_id=%s", cid)

    with SqliteSaver.from_conn_string(str(CHECKPOINT_DB_PATH)) as checkpointer:
        checkpointer.setup()  # from_conn_string does not create tables itself
        graph = build_graph(checkpointer=checkpointer)
        run_config = {
            "configurable": {"thread_id": cid},
            "run_name": f"epoche-{cid}",
            "tags": ["mdr", "v1"],
        }

        result = graph.invoke(initial_state, config=run_config) # type: ignore
        while "__interrupt__" in result:
            payload = result["__interrupt__"][0].value
            console.print(Panel(str(payload), title="Escalated for human review"))
            answer = typer.prompt("Adjudicator note")
            result = graph.invoke(Command(resume=answer), config=run_config) # type: ignore

        console.print(Panel(f"Decision: {result['decision']}\n\n{result['rationale']}", title=cid))
        logger.info("triage complete complaint_id=%s decision=%s", cid, result["decision"])


if __name__ == "__main__":
    app()
