"""Stubbed follow-up-question tool: writes to a pending-queries table.

In demo mode, returns a canned follow-up answer from a fixture keyed by
complaint_id. This is what makes the investigate loop's cycle real without a
live reporter to actually contact.
"""

import json
import logging
import sqlite3

from langchain_core.tools import tool

from epoche.config import DATA_DIR, REGISTER_DB_PATH

logger = logging.getLogger(__name__)

PENDING_QUERIES_FIXTURE = DATA_DIR / "eval" / "reporter_fixtures.json"


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_queries (
            complaint_id TEXT NOT NULL,
            question TEXT NOT NULL,
            asked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def _load_fixture_answer(complaint_id: str, question: str) -> str | None:
    if not PENDING_QUERIES_FIXTURE.exists():
        return None
    fixtures = json.loads(PENDING_QUERIES_FIXTURE.read_text())
    return fixtures.get(complaint_id, {}).get(question)


@tool
def ask_reporter(complaint_id: str, question: str) -> str:
    """Ask the original reporter a clarifying follow-up question.

    Use this to resolve causation or serious-injury gaps -- e.g. whether an
    intervention was medically necessary. Logs the question to the
    pending-queries table and, in demo mode, returns a canned fixture answer.
    """
    conn = sqlite3.connect(REGISTER_DB_PATH)
    try:
        _ensure_table(conn)
        conn.execute(
            "INSERT INTO pending_queries (complaint_id, question) VALUES (?, ?)",
            (complaint_id, question),
        )
        conn.commit()
    finally:
        conn.close()

    logger.debug("ask_reporter complaint_id=%s question=%s", complaint_id, question)
    answer = _load_fixture_answer(complaint_id, question)
    if answer is None:
        logger.warning("no fixture answer for complaint_id=%s question=%s", complaint_id, question)
        return "No response received from reporter."
    return answer
