# SOP-006: Worked Examples — Non-Reportable Complaints

| | |
|---|---|
| **Document** | SOP-006 |
| **Owner** | Post-Market Surveillance |
| **Revision** | 2 |
| **Effective** | 2026-01-15 |
| **Review cycle** | Annual |
| **Approved by** | Complaint Review Board |
| **Supersedes** | Rev 1 (2022-03-11) |

### Revision history

| Rev | Date | Change | Approved |
|---|---|---|---|
| 2 | 2026-01-15 | §4 contrast pairs added following analysis of Q3–Q4 2025 escalation patterns. Examples 5 and 6 revised for consistency with SOP-001 Rev 4 §4.5.1. | CRB |
| 1 | 2022-03-11 | Initial issue. | CRB |

### Related documents

| Document | Relevance |
|---|---|
| SOP-001 | Reportability determination. These examples illustrate its application; they do not replace it. |
| SOP-002 | Definitions. Terms used here carry their SOP-002 meaning. |
| SOP-004 | Escalation. §4 below distinguishes NOT REPORTABLE from ESCALATE. |
| DEV-001/002/003 | Device failure-mode profiles (criterion E) |

---

## 1. Purpose and scope

This document provides worked examples of complaints correctly determined NOT
REPORTABLE, and — at §4 — pairs of superficially similar complaints that are not.

**These examples do not constitute a checklist.** Every complaint is determined by
applying the SOP-001 §4 sequence to its own record. A complaint that resembles an
example here is not thereby non-reportable.

Reasoning by nearest match is a recognised source of error and is addressed at §5.

---

## 2. Examples: criterion B not satisfied

*No death or serious injury. Assessment proceeds to criterion D.*

### Example 1 — Precautionary encounter, no intervention

> KM-100 alarmed repeatedly overnight. Patient contacted the on-call line and
> attended the emergency department as a precaution. Assessed, no treatment
> administered, discharged after two hours. Patient resumed use of a replacement
> pump the following morning.

**Criterion B: EXCLUDED.** A clinical encounter occurred, but the record
establishes that no intervention was administered and none was indicated. Limb (c)
of SOP-002 §2.11 asks whether intervention was necessary; here the assessment
itself established that it was not.

Proceed to criterion D — an alarm condition may still indicate a malfunction.

### Example 2 — Discomfort without impairment

> Patient reported skin irritation at the KM-100 infusion site. Site rotated,
> irritation resolved within three days without treatment.

**Criterion B: EXCLUDED.** Irritation that resolves is not permanent impairment
per SOP-002 §2.8, and no intervention was required.

---

## 3. Examples: criterion D or E excludes

### Example 3 — Cosmetic damage, no functional effect

> Patient dropped the KM-200 onto a tiled floor while changing the adhesive. Case
> cracked at the corner. Device continued to deliver within specification and
> completed the basal programme. Returned for replacement.

**Criterion D: EXCLUDED.** The device met its performance specifications
throughout. Physical damage from an external impact, absent any failure to perform
as intended, is not a malfunction per SOP-002 §2.6.

### Example 4 — Device performed as designed and as expected

> Caregiver reported that the KM-50 stopped delivering after a bolus. Review of
> the device log confirmed the programmed bolus had been delivered in full and the
> device had returned to basal rate as labelled. Caregiver had expected the
> extended bolus setting to remain active.

**Criterion D: EXCLUDED.** The device performed to specification and consistently
with its labelling. A reporter's expectation that diverges from correct labelled
behaviour does not establish a malfunction.

Note the limit of this reasoning: had the labelling been ambiguous as to the
behaviour of the extended bolus setting, the analysis under SOP-002 §2.6 would
differ.

### Example 5 — Malfunction below the recurrence band

> KM-100 failed to charge on the supplied dock. Patient used the backup dock, no
> interruption to therapy. Device returned; charging circuit fault confirmed.

**Criterion D: ESTABLISHED. Criterion E: NOT LIKELY.** Charging Problem is
classified below the SOP-001 §4.5.1 lower band in DEV-001. No death or serious
injury occurred and recurrence is not likely to cause one.

NOT REPORTABLE.

### Example 6 — Adhesive failure, therapy uninterrupted

> KM-200 adhesive patch detached during exercise and the pump came away from the
> site. Patient reapplied using the supplied backup adhesive. No delivery
> interruption reported.

**Criterion E: NOT LIKELY.** Loss of or Failure to Bond is classified below the
lower band in DEV-002.

---

## 4. Contrast pairs

Each pair contains a NOT REPORTABLE complaint and a superficially similar one that
is **not** non-reportable. The distinguishing fact is stated.

### Pair A — Emergency department attendance

| | |
|---|---|
| **NOT REPORTABLE** | Patient attended ED as a precaution after alarms. Assessed, **no treatment administered**, discharged. (Example 1) |
| **ESCALATE** | Patient attended ED after alarms. Record states the patient was "seen and released." Whether intervention was administered, or was indicated, is not stated. |

**Distinguishing fact:** whether the record establishes that intervention was
unnecessary, or merely that it did not occur. The first excludes criterion B; the
second leaves it UNRESOLVED. Silence is not exclusion (SOP-001 §4).

### Pair B — Charging fault

| | |
|---|---|
| **NOT REPORTABLE** | Charging fault, patient used backup dock, therapy uninterrupted. (Example 5) |
| **ESCALATE** | Charging fault. Patient had no backup available and therapy was interrupted for an unstated period before a replacement arrived. |

**Distinguishing fact:** the band classification in DEV-001 describes the failure
mode's historical outcomes, not this event. Where the reported circumstances
differ materially from the historical profile, criterion E is UNRESOLVED
regardless of the band (SOP-001 §4.5.1).

### Pair C — Cosmetic damage

| | |
|---|---|
| **NOT REPORTABLE** | Enclosure cracked from a drop, device delivered within specification. (Example 3) |
| **ESCALATE** | Enclosure cracked with no reported impact or handling event. Device operated within specification on return testing. |

**Distinguishing fact:** an identified external cause. Absent one, whether the
enclosure met its specification is an open question, and criterion D is
UNRESOLVED.

### Pair D — Patient death

| | |
|---|---|
| **NOT REPORTABLE** | *No example.* |
| **ESCALATE** | Any complaint involving a patient death, including where an unrelated cause is documented. |

**Distinguishing fact:** none. A death complaint is never determined NOT
REPORTABLE by the reviewing analyst (SOP-001 §4.1, SOP-004 §3). This pair is
included because its absence is the point.

---

## 5. Recognised errors

The following reasoning patterns have been identified in internal audit and are
not permitted.

**Nearest-match reasoning.** Determining a complaint by its resemblance to an
example in this document rather than by applying SOP-001 §4. The examples
illustrate the sequence; they do not shortcut it.

**Treating silence as exclusion.** Concluding that a criterion is EXCLUDED because
the record does not address it. An unaddressed criterion is UNRESOLVED
(SOP-001 §4).

**Reading the band as the answer.** Treating a DEV-00x severity classification as
determinative of criterion E without considering whether the reported
circumstances are consistent with the historical profile.

**Excluding causation on plausible alternatives.** Concluding that criterion C is
EXCLUDED because another explanation is available. Exclusion requires affirmative
evidence that the device was not a factor (SOP-002 §2.4).

**Resolving ambiguity toward closure.** Where the record leaves a criterion
genuinely balanced, the complaint is escalated. Analysts do not adopt the
interpretation that avoids a filing obligation (SOP-002 §2.9).

---

## 6. Review

Determinations made under this procedure are sampled quarterly by the Complaint
Review Board. Where a NOT REPORTABLE determination is found to have relied on an
error at §5, the complaint is reopened and the pattern reported.
