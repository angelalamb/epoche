"""Stubbed complaint register: the terminal recordkeeping side effect.

Kept trivially inspectable per BUILD_PLAN.md Sec 6 -- this is what gets shown
in the walkthrough. One row per decided complaint. Schema mirrors SOP-007.
"""

import logging
import sqlite3

from epoche.config import REGISTER_DB_PATH

logger = logging.getLogger(__name__)


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS register (
            complaint_id TEXT PRIMARY KEY,
            received_date TEXT NOT NULL,
            decision TEXT NOT NULL,
            rationale TEXT NOT NULL,
            clock TEXT,
            due_date TEXT,
            pii_findings TEXT NOT NULL,
            iterations INTEGER NOT NULL,
            recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def record_decision(
    complaint_id: str,
    received_date: str,
    decision: str,
    rationale: str,
    clock: str | None,
    due_date: str | None,
    pii_findings: list[str],
    iterations: int,
) -> str:
    """Write a decided complaint's outcome to the register. Terminal side effect.

    Not exposed as an LLM tool -- the record node calls this directly, since
    recordkeeping must always execute the same way (BUILD_PLAN.md Sec 5).
    """
    conn = sqlite3.connect(REGISTER_DB_PATH)
    try:
        _ensure_table(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO register
                (complaint_id, received_date, decision, rationale, clock, due_date,
                 pii_findings, iterations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                complaint_id,
                received_date,
                decision,
                rationale,
                clock,
                due_date,
                ",".join(pii_findings),
                iterations,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    logger.info("recorded decision complaint_id=%s decision=%s", complaint_id, decision)
    return complaint_id
