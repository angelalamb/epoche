# Epoché

From the Greek ἐποχή, the suspension of judgment: this agent's core
behaviour is not deciding whether a complaint is reportable — it is declining to
decide until the record supports a decision, then investigating to close the gap.

MDR reportability triage for medical device complaints under 21 CFR 803.
A complaint comes in; the agent redacts PII, assesses the six criteria a real
complaint analyst would (death, serious injury, causation, malfunction,
recurrence severity, remedial action), investigates gaps with bounded tool use,
and either files, closes with rationale, or escalates to a human with the
specific unresolved question named.

Kettleborough Medical and all device profiles are fictional. Device failure-mode
data is real — derived from openFDA aggregates for product code QFG; only the
manufacturer and model names are invented.

---

## Quickstart

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m epoche.kb.ingest      # build the KB index (once, and after any data/kb edit)

echo "Patient reports the KM-100 pump alarmed and stopped delivering \
insulin overnight; found unresponsive, taken to hospital." > /tmp/complaint.txt
uv run epoche triage /tmp/complaint.txt
```

Create a `.env` at the repo root:

```bash
ANTHROPIC_API_KEY=...        # required
LANGSMITH_API_KEY=...        # recommended — node-by-node detail (retrieval hits,
LANGSMITH_TRACING=true       # element statuses, citations) goes to the trace, not stdout
OPENFDA_API_KEY=...          # optional
```

If the graph escalates, the terminal prompts for an adjudicator note — that's
the `escalate` node's `interrupt()`, not a hang.

---

## Graph

Rendered directly from `graph.py`, whose own rule is that the whole flow should
be readable from that one file — so the diagram can't drift from the code.
Everything is deterministic (`redact_pii`, `determine_clock`, `record`) or a
single structured LLM call — except `investigate`.

```mermaid
flowchart TD
    START([START]) --> intake
    intake --> redact_pii
    redact_pii --> retrieve_definitions
    retrieve_definitions --> extract_elements
    extract_elements -- unresolved element, under cap --> investigate
    extract_elements -- all resolved, or cap hit --> retrieve_procedure
    investigate -- new evidence --> extract_elements
    retrieve_procedure --> decide
    decide -- reportable --> determine_clock
    decide -- escalate --> escalate
    decide -- not_reportable --> record
    determine_clock --> draft_narrative
    draft_narrative --> record
    escalate --> record
    record --> DONE([END])

    lookup_device["lookup_device"]
    search_precedent["search_precedent"]
    ask_reporter["ask_reporter"]

    investigate -. "device profile (stub DB)" .-> lookup_device
    investigate -. "live openFDA counts" .-> search_precedent
    investigate -. "follow-up question (stub)" .-> ask_reporter
```

**`investigate` is the agentic node** — a bounded ReAct loop, capped at 3
iterations. Given an unresolved criterion, the model chooses which tool closes
that specific gap: a recurrence-severity question goes to the device profile
(`lookup_device`) or historical event-type counts (`search_precedent`, the one
live tool — real openFDA data); a causation or intervention-necessity question
goes back to the reporter (`ask_reporter`). The tool selection is genuine, not
scripted — different complaints produce different tool sequences, visible in the
traces. Gap selection rotates round-robin so one unanswerable question can't
starve the others (see Design notes).

Deterministic where the process must be auditable, agentic where the problem is
genuinely open-ended: redaction, decision, and recording always execute in the
same order; the investigation loop is where the model has latitude, and it is
bounded because the filing clock is not suspended by investigation.

---

## Results

20 hand-authored cases (`data/eval/complaints.jsonl`), each adapted from a real
MAUDE record with the report number in the dataset, labels traceable to a
specific KB rule via `governing_rule`. Distribution
`{reportable: 8, not_reportable: 7, escalate: 5}`.
The validator's one warning is intentional: C-018 tests SOP-001 §4.5.1's
exception where circumstances override the severity band, and exactly one case
is supposed to trigger it.

| | Baseline (full KB in context, one call) | Graph |
|---|---|---|
| Decision accuracy | 85% (17/20) | **95% (19/20)** |
| Per-criterion agreement | 87/100 | **92/100** |
| Cost | $2.05 | $3.59 |
| Wall-clock | 18.0 min | 35.7 min |
| PII leaked | 0/20 | 0/20 |

At 10 documents the KB fits in context, so a single well-prompted call is a
real competing design. Both designs share the same redaction and clock functions
and differ only in retrieval, tools, and the investigation loop.

**The entire gap is three cases, and they share one shape.** C-016, C-018,
C-019: in each, the correct answer is that some criterion is genuinely
UNRESOLVED and the complaint should escalate. The baseline, with no way to say
"the record doesn't settle this" and no follow-up available, picks a definite
reading and commits. The measured difference between the two architectures is
the ability to suspend judgment — which is the design thesis, not an incidental
win.

The trade: +10 points of decision accuracy for 75% more cost and ~2× the
wall-clock.

Two caveats on the numbers. C-007, the graph's one miss, gave different answers
on two consecutive runs — neither design pins temperature, so on a case this
close the result comes down to sampling. And the per-criterion gap is narrower
than the row suggests: five of the baseline's 13 misses come from a single case
(C-003), where the model returned the right decision but an empty per-criterion
array. The schema doesn't require the array to contain five entries — a gap both
designs share that the graph happens never to have hit. On the other 19 cases
the two designs are close on per-criterion agreement; the decision gap is where
they genuinely differ. What per-criterion gap remains concentrates in criterion
C — causation, at 16/20 vs 19/20 — the one criterion whose resolution runs
through the investigation loop and the §4.3 interim-state rule. On criteria that
resolve from the record as written, the two designs are even.

Sanity-pass trajectory (v1 → v2): decisions 65% → 95%; criterion C 13/20 →
19/20 once `not_excluded` became a value the model could actually select;
criterion F 11/20 → 18/20, from worst to on par, after the SOP-003 exception
and the loop fix landed together.

### Traces

- [Reportable, clean path](TODO-public-trace-link)
- [Escalation with investigation loop](TODO-public-trace-link)
- [C-018 — band exception case](TODO-public-trace-link)

---

## Design notes

**Loop starvation.** A bounded ReAct loop with fixed element ordering starves
later gaps when an early one is unanswerable — every iteration chases the stuck
gap and criterion F never gets a turn before the cap. The fix was rotating to
the next untried gap, not raising the cap: the cap is a deliberate constraint
tied to the filing clock, not a knob to tune around a bug.

**Tool failures raise; they don't return empty data.** An openFDA 404 used to
come back as an all-zero precedent count, which the model cited as evidence the
failure mode had no history. "No precedent found" and "precedent lookup failed"
are different facts, and only one is safe to reason from.

**The KB is the policy layer, and it's meant to be edited.** A one-paragraph
exception in SOP-003 §3.1 (complaints with no identified failure mode) fixed two
cases outright — and in C-004, criterion F now resolves straight from retrieved
text, so the case stopped needing an investigation tool call at all. The agent's
behaviour changed without the agent's code changing.

**Severity thresholds are validated, not derived.** SOP-001 §4.5.1's 2%/10%
bands are a company risk-acceptability statement, mirroring ISO 14971's
structure where the manufacturer defines acceptability criteria. openFDA data
validates that they produce a meaningful three-way split — both boundaries fall
in natural gaps in the real injury-share distribution (nothing between 5.35% and
16.58%), so the classification is insensitive to their exact placement. What the
data cannot establish is which threshold corresponds to the regulatory standard;
that remains a judgment, held in a markdown file the Complaint Review Board
could edit without a code change.

**Register conformance.** SOP-007 §2 specifies the complaint register in
controlled field labels and permits internal identifiers provided the mapping is
documented; the label-to-column mapping lives in `register.py`'s docstring.
Reporter Type, per-criterion Source Document, and the adjudication-outcome
fields are not yet implemented, and `protective_filing` always records `False`
because the escalate node pauses indefinitely rather than tracking days
remaining — a known limitation, not a silent gap.

---

## What I'd improve with more time

**A held-out test set.** All twenty cases informed both rounds of fixes, so
nothing here was scored blind. The next step is a second set of cases, labeled
before any further changes and never used to diagnose failures — that's what
would turn the v2 numbers from "consistent with the fixes being general" into
evidence of it.

**F-unresolved should default to the 5-day clock, not escalate.** Criterion F
governs only the filing schedule, and SOP-004 §8's own posture is that an open
question resolves toward the shorter, protective deadline. Escalating burns days
against the very clock in question — the current rule is inconsistent with the
asymmetry the rest of the procedure assumes.

**`ask_reporter`'s fixtures are stricter than the model's questions.**
Well-formed follow-ups regularly get "no fixture answer," burning investigation
attempts for nothing — the direct cause of C-007's miss (three good questions,
cap hit) and of it being the most expensive case in the run ($0.38 and 262s vs.
~$0.15 typical). The deeper consequence: the loop's failure path (ask, get
nothing, cap, escalate) is thoroughly exercised, but its success path — an
answer arriving and flipping a criterion — has barely run. Per-case fixtures
keyed to each eval complaint would test the recovery arc, not just the graceful
failure.

**The 30-day/5-day clock discrimination has never actually run.** C-001 and
C-007 were built as that pair, but both hit the investigation cap and escalate
for unrelated reasons before reaching a clock-bearing decision.

**Redaction is validated against Faker fixtures, not real intake text.** The six
categories catch everything the synthetic set injects, by construction. Real
intake likely also carries addresses, policy numbers, and patient-tied device
serials — none of which the eval has ever asked it to catch.

**Multi-mode complaints.** Real MAUDE records frequently carry several coded
failure modes; SOP-001 §4.5 assumes one. A production version needs a precedence
rule — most plausibly the highest-severity applicable mode.