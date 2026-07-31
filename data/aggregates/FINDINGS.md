# openFDA data-pull findings (2026-07-31)

Run against live openFDA, product code QFG, no API key configured (anonymous tier).
All raw responses cached under `data/openfda_cache/`; this file is the human-readable
summary for writing SOP-001 Sec 2.5 and the DEV-xxx profiles.

## New API gotchas beyond BUILD_PLAN.md Sec 2

- **Quoted phrase search on `mdr_text.text` returns `NOT_FOUND` even when real
  matches exist.** `mdr_text.text:"free flow"` -> 404 NOT_FOUND. Dropping the
  quotes (`mdr_text.text:free+flow`) returns real results (implicit AND of the
  two terms, not a literal phrase match). Use unquoted multi-word terms.
- **The anonymous tier intermittently 404s on valid queries.** Observed once on
  a plain `event_type.exact` aggregation that succeeded on retry with an
  identical query. `openfda.py` now retries transient failures up to 3x before
  raising -- see MAX_RETRIES in that file.
- **`/device/enforcement.json` cannot be filtered by product code.** Its nested
  `openfda` linkage object is empty on every sampled record (`"openfda": {}`),
  so neither `product_code:QFG` nor `openfda.product_code:QFG` matches
  anything. `/device/recall.json` DOES support `product_code` as a top-level
  field and returned 19 real QFG recalls -- use recall.json, not
  enforcement.json, for product-code-scoped recall data.
- **`product_problems.exact` is usable as a search filter, not just a count
  target**, e.g. `product_problems.exact:"Obstruction of Flow"` -- confirmed
  live. Used below for per-mode severity instead of free-text narrative
  search, since it's precise (FDA's own coding) rather than approximate.

## Classification (confirms BUILD_PLAN.md Sec 2 facts)

`life_sustain_support_flag: N`, `summary_malfunction_reporting: Ineligible`,
`product_code: QFG`. Matches exactly.

## search_precedent discriminance check (free-text mdr_text.text, per Sec 6)

| Query | Total reports | Injury share | Death share |
|---|---|---|---|
| baseline (unfiltered QFG) | 1,221,265 | 10.93% | 0.023% |
| occlusion | 149,523 | 12.51% | 0.007% |
| free flow | 855 | 8.89% | 0.000% |
| battery | 158,201 | 5.42% | 0.006% |

**Verdict: the signal discriminates.** Range is 5.4%-12.5%, not flat at ~12%
-- keep search_precedent as evidence, not just context, per the Sec 6
decision criteria. (Same caveat as before: circular, conditioned on prior
803.50 filing decisions -- name this in the README.)

## Per-failure-mode severity (product_problems.exact, top 10 by report volume)

| Failure mode | Reports | Injury share |
|---|---|---|
| Adverse Event Without Identified Device or Use Problem | 56,713 | 98.78%* |
| Obstruction of Flow | 77,705 | 16.58% |
| Pumping Stopped | 337,813 | 5.35% |
| Battery Problem | 67,443 | 4.24% |
| Incorrect Measurement | 85,965 | 2.96% |
| Communication or Transmission Problem | 57,781 | 2.73% |
| Charging Problem | 93,501 | 1.97% |
| Failure to Sense | 42,257 | 1.81% |
| Unintended Movement | 75,371 | 1.16% |
| Loss of or Failure to Bond | 68,760 | 1.05% |

\* This category is coded specifically when a patient adverse event occurred
with no identified device problem -- near-100% injury coding is definitional,
not a signal about device risk. Worth excluding or footnoting separately when
building the DEV-xxx failure-mode table; it's not a "failure mode" in the same
sense as the other nine.

**For SOP-001 Sec 2.5 band-setting:** excluding that definitional outlier, the
real spread is 1.05%-16.58% across the other nine modes, which clears a
2%/10% threshold split meaningfully:
- below 2%: Loss of or Failure to Bond, Unintended Movement, Failure to
  Sense, Charging Problem (4 modes -> "not likely")
- 2%-10%: Communication/Transmission, Incorrect Measurement, Battery
  Problem, Pumping Stopped (4 modes -> "unresolved" / escalate band)
- above 10%: Obstruction of Flow (1 mode -> "likely")

This populates all three bands from real data -- no threshold adjustment
needed to make the escalate class non-empty.

## Recalls (recall.json, product_code:QFG, 19 total, top 5 cached)

Real manufacturers (Tandem Diabetes Care, Insulet) -- cite as background /
external anchor for risk-acceptability framing only. Do not reference by name
in Kettleborough-authored KB docs; these are real companies, not
Kettleborough. Sample reasons: software defects affecting bolus calculation
and pump software (versions 7.9-7.10.1), vibration-motor feedback issue.

## Not yet done

- **TPLC lookup for QFG** (accessdata.fda.gov) -- web tool, not an API, needs
  manual transcription per BUILD_PLAN.md Sec 2. Not attempted here.
- **Infusion Pump Improvement Initiative** citation -- narrative context only,
  not a data pull.
