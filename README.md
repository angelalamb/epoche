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

## Eval dataset

`data/eval/complaints.jsonl` — 20 hand-authored cases, labels traceable to the
KB per case's `governing_rule`.

| | |
|---|---|
| Cases | 20 |
| Distribution | `{reportable: 8, not_reportable: 7, escalate: 5}` |
| Always-guess baseline | 40% (8/20, the largest class) |
| Validator (`evals/validate_cases.py`) | 0 errors, 1 warning (intentional — see below) |

The one warning is deliberate: C-018 puts a failure mode below its SOP-001
Sec 4.5.1 band (Failure to Sense, 1.81%, "not likely") but the circumstances
are unrepresentative of the historical profile, so criterion E is UNRESOLVED
anyway per the band's carve-out. `validate_cases.py` flags this as a
band-coherence warning rather than an error on purpose -- exactly one case is
supposed to trigger it, to prove the carve-out is exercised rather than
theoretical. Zero warnings across the set would mean the carve-out isn't
being tested; more than one would need investigating.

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
