# Epoché

From the Greek ἐποχή, the suspension of judgment: this agent's core behaviour is
not deciding whether a complaint is reportable — it is declining to decide until
the record supports a decision, then investigating to close the gap.

MDR reportability triage under 21 CFR 803. A complaint comes in; the agent
redacts PII, assesses the six criteria a complaint analyst would, investigates
gaps with bounded tool use, and either files, closes with rationale, or
escalates with the specific unresolved question named.

Kettleborough Medical is fictional. The failure-mode data is real — openFDA
aggregates for product code QFG; only the manufacturer and model names are
invented.

---

## Quickstart

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m epoche.kb.ingest      # build the KB index (once, and after any data/kb edit)

echo "Patient reports the KM-100 pump alarmed and stopped delivering \
insulin overnight; found unresponsive, taken to hospital." > /tmp/complaint.txt
uv run epoche /tmp/complaint.txt
```

`.env` at the repo root:

```bash
ANTHROPIC_API_KEY=...        # required
LANGSMITH_API_KEY=...        # recommended — node-level detail goes to the trace, not stdout
LANGSMITH_TRACING=true
OPENFDA_API_KEY=...          # optional
```

If the graph escalates, the terminal prompts for an adjudicator note — that's
the `escalate` node's `interrupt()`, not a hang.

---

## Graph

Rendered from `graph.py`, whose rule is that the whole flow reads from that one
file — so the diagram can't drift from the code.

```mermaid
flowchart TD
    START([START]) --> intake
    intake --> redact_pii
    redact_pii --> retrieve_definitions
    retrieve_definitions --> extract_elements
    extract_elements -- unresolved, under cap --> investigate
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
iterations, where the model chooses which tool closes the specific gap: device
profile or live openFDA counts for recurrence-severity questions, the reporter
for causation and intervention-necessity. Different complaints produce different
tool sequences, visible in the traces. Gap selection rotates so one unanswerable
question can't starve the others.

Everything else is deterministic or a single structured call: redaction,
decision, and recording always execute in the same order, and the loop is
bounded because the filing clock is not suspended by investigation.

---

## Results

20 hand-authored cases (`data/eval/complaints.jsonl`), each adapted from a real
MAUDE record with the report number in the dataset; every label traces to a KB
rule via `governing_rule`. Distribution
`{reportable: 8, not_reportable: 7, escalate: 5}`.

| | Baseline (full KB in context, one call) | Graph |
|---|---|---|
| Decision accuracy | 85% (17/20) | **95% (19/20)** |
| Per-criterion agreement | 87/100 | **92/100** |
| Cost | $2.05 | $3.59 |
| Wall-clock | 18.0 min | 35.7 min |

At 10 documents the KB fits in context, so the single-call baseline is a real
competing design; both share the same redaction and clock functions and differ
only in retrieval, tools, and the loop.

**The entire decision gap is three cases with one shape** — C-016, C-018,
C-019, where the correct answer is that a criterion is genuinely UNRESOLVED and
the complaint should escalate. The baseline, with no way to say "the record
doesn't settle this," picks a definite reading and commits. The measured
difference between the architectures is the ability to suspend judgment — the
design thesis, not an incidental win. The per-criterion gap concentrates the
same way: criterion C (causation, 16/20 vs 19/20), the one criterion that
resolves through the investigation loop. The trade: +10 points for 75% more
cost.

Caveats: C-007, the graph's one miss, gave different answers on consecutive
runs — temperature isn't pinned, so that case is sampling. And five of the
baseline's 13 per-criterion misses come from one case (C-003) where the model
returned the right decision with an empty criteria array; the schema permits
that, a gap both designs share.

### Traces

- [C-011 — criterion E below band via the investigation loop, not reportable; near-pair to C-018's opposite outcome on the same failure mode](https://smith.langchain.com/public/5c58f90d-03cd-4c90-bbf4-7e6a46eaa681/r)
- [C-004 — user error doesn't exclude causation (SOP-002 §2.4); reportable](https://smith.langchain.com/public/ee080fc8-1141-4888-b144-c29c3abc0c93/r)
- [C-020, PII-free variant — death with documented unrelated cause; agent declines to close per §4.1, pauses for adjudicator](https://smith.langchain.com/public/a6a48899-a1ba-4dbd-a5b9-f35bf91f6673/r)

These three carry no injected PII, unlike most of the dataset — safe to link permanently. Traces of PII-bearing cases stay unshared; see "Redaction is a lifetime problem" below.

---

## Design notes

**Deterministic where auditable, agentic where open-ended.** One node has
latitude; it is bounded, and the bound has a reason (the clock).

**Loop starvation.** Fixed element ordering starved later gaps when an early one
was unanswerable. The fix was rotating gaps, not raising the cap.

**Tool failures raise; they don't return empty data.** An openFDA 404 once came
back as all-zero counts, which the model cited as evidence the failure mode had
no history. "No precedent found" and "lookup failed" are different facts.

**The KB is the policy layer, and it's meant to be edited.** A one-paragraph
exception in SOP-003 §3.1 fixed two cases and removed a tool call from a third —
the agent's behaviour changed without its code changing.

**Redaction is a lifetime problem, not a step.** `raw_text` used to persist in
`ComplaintState` for the whole run — LangGraph hands every node the full state,
so it rode along into every node's traced input, unredacted, for the rest of
the graph. No prompt ever read it (every LLM call is built from
`redacted_text`), so the model never saw it — but the trace did, on every run,
including three cases that ended up in public LangSmith links before this was
caught. `redact_pii` now clears `raw_text` the moment `redacted_text` exists.
The original has to stop existing once the clean copy does; `intake` and
`redact_pii` are the only two places it can legitimately still appear, because
they're the only two that need to see what they're redacting.

**Severity thresholds are validated, not derived.** The 2%/10% bands are a
company risk-acceptability statement, mirroring ISO 14971's structure where the
manufacturer defines acceptability criteria. openFDA data shows both boundaries
fall in natural gaps in the real injury-share distribution, so the
classification is insensitive to their exact placement — but which threshold
matches the regulatory standard remains a judgment, held in a markdown file the
Complaint Review Board could edit without a deploy.

---

## What I'd improve with more time

**A held-out test set.** All twenty cases informed both fix rounds; nothing was
scored blind. A second set, labeled before any further changes, is what would
turn the v2 numbers into evidence the fixes generalise.

**F-unresolved should default to the 5-day clock, not escalate.** Criterion F
governs only the schedule, and the procedure's own posture elsewhere (SOP-004
§8) is that an open question resolves toward the shorter, protective deadline.

**`ask_reporter`'s fixtures are stricter than the model's questions.** The
loop's failure path (ask, get nothing, cap, escalate) is thoroughly exercised;
its success path — an answer arriving and flipping a criterion — has barely run.
Per-case fixtures would test the recovery arc. Direct cost of the gap: C-007's
miss, and the run's most expensive case ($0.38, 262s).

**The 30/5-day clock discrimination has never actually run.** C-001 and C-007
were built as that pair; both escalate before reaching a clock-bearing decision.

**Redaction is validated against Faker fixtures, not real intake.** Real text
carries addresses, policy numbers, and device serials the eval never injects.

**Multi-mode complaints.** Real MAUDE records often carry several coded failure
modes; SOP-001 §4.5 assumes one and needs a precedence rule.