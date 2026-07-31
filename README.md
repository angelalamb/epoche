# Epoché

Not "epoch." From the Greek ἐποχή, the suspension of judgment: this agent's
core behaviour is not deciding whether a complaint is reportable, it is
declining to decide until the record supports a decision, then investigating
to close the gap.

MDR reportability triage agent for medical device complaints under 21 CFR 803.

*This README is a work in progress. Quickstart, the Mermaid graph diagram, and
design notes are not written yet -- what follows is only the sections required
so far. Nothing below claims a capability the code doesn't have.*

---

## Complaint register — field mapping

SOP-007 Sec 2 specifies the register in controlled field labels, not code
identifiers, and explicitly permits an implementing system to use its own
internal identifiers provided the mapping is documented here.

| SOP-007 field label | Register column |
|---|---|
| Complaint Identifier | `complaint_id` |
| Date of Awareness | `awareness_date` |
| Date of Register Entry | `register_entry_date` |
| Device Model | `device_model` |
| Determination | `determination` |
| Governing Section | `governing_section` |
| Rationale | `rationale` |
| Filing Schedule | `clock` |
| Basis for Filing Schedule | `clock_basis` |
| Filing Deadline | `due_date` |
| Protective Filing | `protective_filing` |
| Unresolved Criterion | `unresolved_criterion` |

Supplementary columns not specified by SOP-007: `pii_findings` (redaction
audit trail), `iterations` (investigation attempts made), `recorded_at`
(row timestamp).

**Value vocabulary.** Stored values use the internal representation, not
SOP-007's controlled vocabulary verbatim:

| Field | Stored values | SOP-007 controlled vocabulary |
|---|---|---|
| `determination` | `reportable`, `not_reportable`, `escalate` | Reportable, Not Reportable, Escalated |
| `clock` | `5_day`, `30_day` | 5 working day, 30 calendar day |

**Known gap.** `protective_filing` always records `False`. SOP-004 Sec 8's
protective-filing trigger depends on tracking days remaining to the filing
deadline against an adjudicator's response time; the current `escalate` node
pauses on `interrupt()` indefinitely rather than tracking that clock, so the
condition that would set this field to `True` cannot yet occur. The column
exists so the register schema is complete against SOP-007 Sec 2.3; the value
is a known limitation, not a silent gap.

SOP-007 Sec 2.1's Reporter Type field, Sec 2.2's per-criterion Source Document
field, and Sec 2.4's Escalation Trigger / Adjudicator / Adjudication Outcome /
Remand Count fields are also not yet implemented -- there is no state field
capturing reporter type, and the graph's `escalate` node does not yet
structure adjudication outcomes beyond the free-text `human_override` note.
