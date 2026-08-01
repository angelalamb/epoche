# Epoché

Not "epoch." From the Greek ἐποχή, the suspension of judgment: this agent's
core behaviour is not deciding whether a complaint is reportable, it is
declining to decide until the record supports a decision, then investigating
to close the gap.

MDR reportability triage agent for medical device complaints under 21 CFR 803.

*This README is a work in progress. Quickstart and the Mermaid graph diagram
are not written yet -- what follows is only the sections required so far.
Nothing below claims a capability the code doesn't have.*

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

---

## Design notes

**Loop starvation in the investigation step.** A bounded ReAct loop with a
fixed element ordering starves later gaps when an earlier one is
unanswerable: if causation stays unresolved across every attempt, every
iteration goes to chasing it and criterion F never gets a turn before the
cap hits. The fix was tracking which gaps had already been attempted this
run and rotating to the next untried one, not raising the cap -- the cap is
a deliberate constraint tied to the filing clock, not a knob to tune around
a starvation bug.

**Tool failures raise, they don't return empty data.** An openFDA 404 used
to come back as an empty result, which the model read as an all-zero
precedent count and cited as evidence the failure mode had no history.
"No precedent found" and "precedent lookup failed" are different facts, and
only one of them is safe to reason from -- tool errors now propagate as
errors.

**The KB is the policy layer, and it's meant to be edited.** SOP-003 §3.1 is
the clearest example: a one-paragraph carve-out for complaints with no
identified failure mode fixed two cases outright, and in C-004 it went
further than expected -- criterion F now resolves straight from the
retrieved text in `extract_elements`, so the case no longer needs an
investigation tool call at all. Changing the agent's behaviour didn't
require changing the agent's code.

---

## What I'd improve with more time

**SOP-001 §7.1 leaves the clock unset when criterion F is unresolved.** An
unresolved F escalates rather than getting assigned a schedule, but SOP-004
§8's own posture is to file on the shorter, more protective schedule when a
question is open rather than wait on it. Defaulting F-unresolved to 5
working days instead of leaving the filing deadline blank would make the
escalation path consistent with the asymmetry the rest of the procedure
already assumes.

**`ask_reporter`'s fixture matching is stricter than the questions the model
actually asks.** The tool only answers questions worded close to a small
canned set, so a reasonable, well-formed follow-up regularly comes back "no
fixture answer" and burns an investigation attempt for nothing. This showed
up in seven of the twenty sanity-pass cases, and it's the direct cause of
two that still don't resolve correctly (C-007, C-009) -- both exhaust the
investigation cap chasing a question a live reporter would have just
answered.

**C-001 and C-007 were built to discriminate the 30-day/5-day clock choice,
and that test has never actually run.** Both cases hit the investigation cap
and escalate before reaching a clock-bearing decision, for reasons unrelated
to the clock question itself. The pair's designed purpose -- telling the two
schedules apart -- is still untested; a version of either case that resolves
before the cap would close the gap.

**The quoted-phrase 404 on `mdr_text.text` is narrower than the code
documents it as.** It was confirmed against `"free flow"` specifically, but
two later queries against different phrases, run while sourcing eval cases
against real MAUDE records, worked cleanly. `search_precedent` avoids
quoted-phrase search everywhere on the strength of one confirmed case --
worth re-testing against a wider set of phrases before assuming the
workaround is needed universally.

**Redaction's category list is validated against Faker fixtures, not
against the shape of real complaint intake text.** The six categories (MRN,
SSN, phone, email, DOB, person name) catch everything the synthetic dataset
injects, by construction. Real intake text is likelier to also carry postal
addresses, insurance or policy numbers, or a device serial number tied to
one patient -- none of which this pass has ever been asked to catch, because
the eval set never included one.
