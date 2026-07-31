"""Stubbed complaint register: the terminal recordkeeping side effect.

Kept trivially inspectable per BUILD_PLAN.md Sec 6 -- this is what gets shown
in the walkthrough. One row per decided complaint.

Columns are snake_case; the controlled field labels SOP-007 Sec 2 specifies
stay in the KB. The label-to-column mapping is documented in README.md, as
SOP-007 Sec 2 requires of any implementing system using its own identifiers.

Two register fields are check-able by a deterministic evaluator per BUILD_PLAN
Sec 13: clock_basis must be present wherever clock is "5_day", and
unresolved_criterion must be present on every escalated record.

protective_filing always records False: the graph does not yet implement the
SOP-004 Sec 8 adjudicator-timeout trigger that would set it, since the current
escalate node pauses indefinitely rather than tracking days-to-deadline. The
column exists so the register schema is complete; the value is a known gap.
"""

import logging
import sqlite3
from dataclasses import dataclass

from epoche.config import REGISTER_DB_PATH

logger = logging.getLogger(__name__)


@dataclass
class RegisterEntry:
    """One row of the complaint register, per SOP-007 Sec 2. See README for the
    field mapping from SOP-007's controlled labels to these column names."""

    complaint_id: str
    awareness_date: str
    device_model: str | None
    determination: str
    governing_section: str | None
    rationale: str
    clock: str | None
    clock_basis: str | None
    due_date: str | None
    unresolved_criterion: str | None
    pii_findings: list[str]
    iterations: int
    protective_filing: bool = False


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS register (
            complaint_id TEXT PRIMARY KEY,
            awareness_date TEXT NOT NULL,
            register_entry_date TEXT NOT NULL,
            device_model TEXT,
            determination TEXT NOT NULL,
            governing_section TEXT,
            rationale TEXT NOT NULL,
            clock TEXT,
            clock_basis TEXT,
            due_date TEXT,
            protective_filing INTEGER NOT NULL,
            unresolved_criterion TEXT,
            pii_findings TEXT NOT NULL,
            iterations INTEGER NOT NULL,
            recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def record_decision(entry: RegisterEntry, register_entry_date: str) -> str:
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
                (complaint_id, awareness_date, register_entry_date, device_model,
                 determination, governing_section, rationale, clock, clock_basis,
                 due_date, protective_filing, unresolved_criterion, pii_findings,
                 iterations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.complaint_id,
                entry.awareness_date,
                register_entry_date,
                entry.device_model,
                entry.determination,
                entry.governing_section,
                entry.rationale,
                entry.clock,
                entry.clock_basis,
                entry.due_date,
                int(entry.protective_filing),
                entry.unresolved_criterion,
                ",".join(entry.pii_findings),
                entry.iterations,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    logger.info(
        "recorded decision complaint_id=%s determination=%s",
        entry.complaint_id,
        entry.determination,
    )
    return entry.complaint_id
