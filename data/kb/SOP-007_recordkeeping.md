# SOP-007: Complaint Register — Content and Retention

| | |
|---|---|
| **Document** | SOP-007 |
| **Owner** | Post-Market Surveillance |
| **Revision** | 3 |
| **Effective** | 2026-01-15 |
| **Review cycle** | Annual |
| **Approved by** | Complaint Review Board |
| **Supersedes** | Rev 2 (2024-11-02) |

### Revision history

| Rev | Date | Change | Approved |
|---|---|---|---|
| 3 | 2026-01-15 | Basis for Filing Schedule and Protective Filing fields added following SOP-001 Rev 4 and SOP-004 Rev 3. | CRB |
| 2 | 2024-11-02 | §3 criterion status fields expanded to record evidence alongside status. Issued concurrently with SOP-001 Rev 3. | CRB |
| 1 | 2022-03-11 | Initial issue. | CRB |

### Related documents

| Document | Relevance |
|---|---|
| SOP-001 | §9 specifies the content of a determination record. This document specifies the fields it is recorded in. |
| SOP-002 | Definitions. §2.2 governs the Date of Awareness; §2.3 governs day counting. |
| SOP-004 | §10 specifies adjudication record content |
| SOP-005 | Minimum data elements required at intake |
| 21 CFR Part 803 | Governing regulation |

---

## 1. Purpose and scope

This document specifies the structure of the complaint register, the retention
period for its records, and the handling of supplemental information received
after a determination.

It does **not** restate what a determination record contains. That is specified at
SOP-001 §9 for determinations and SOP-004 §10 for adjudications. This document
specifies the fields those requirements are recorded in.

---

## 2. Register content

Every complaint occupies exactly one register record, created at intake and
updated through determination.

Field names below are the controlled labels. Systems implementing this register
may use their own internal identifiers provided the mapping is documented.

### 2.1 Identification and timing

| Field | Format | Notes |
|---|---|---|
| Complaint Identifier | Text | Assigned at intake. Immutable. |
| Date of Awareness | Date | Per SOP-002 §2.2. **Not** the date of register entry. |
| Date of Register Entry | Date | Recorded separately. A gap between this and the Date of Awareness is recorded and examined per §2.5. |
| Device Model | Text | KM-100, KM-200, or KM-50 |
| Reporter Type | Single value | Patient, Caregiver, Clinician, Facility, Distributor, Internal |

### 2.2 Criterion assessment

One entry per criterion assessed, A through F.

| Field | Format | Notes |
|---|---|---|
| Criterion | Single value | A–F per SOP-001 §4 |
| Status | Single value | Established, Excluded, Unresolved |
| Evidence | Text | What in the record supports the status. Required for all three statuses, including Unresolved — record what is missing. |
| Source Document | Text | SOP or DEV document relied on, with section |

A criterion not reached by the SOP-001 §4 sequence is recorded as not assessed
rather than omitted.

### 2.3 Determination

| Field | Format | Notes |
|---|---|---|
| Determination | Single value | Reportable, Not Reportable, Escalated |
| Governing Section | Text | The SOP-001 section that governs the outcome |
| Rationale | Text | Required for every determination, including Reportable |
| Filing Schedule | Single value | 5 working day, 30 calendar day, or none |
| Basis for Filing Schedule | Text | Why that schedule applies. Required where the schedule is 5 working day. |
| Filing Deadline | Date | Computed from the Date of Awareness per SOP-002 §2.3 |
| Protective Filing | Yes/No | Yes where filed under SOP-004 §8 without reportability positively established |

The Basis for Filing Schedule is recorded because the schedule is determined
independently of severity (SOP-001 §7). A record showing a 5 working day schedule
without a stated basis is incomplete.

### 2.4 Investigation and escalation

| Field | Format | Notes |
|---|---|---|
| Investigation Attempts | Number | Maximum 3 per SOP-001 §6 |
| Investigation Log | Repeating text | Per attempt: criterion addressed, action taken, result |
| Escalation Trigger | Single value | (a)–(f) per SOP-004 §2, or none |
| Unresolved Criterion | Single value | The criterion that prompted escalation. Required where escalated. |
| Adjudicator | Text | Required where escalated |
| Adjudication Outcome | Single value | Reportable, Not Reportable, Remand, Refer, or none |
| Remand Count | Number | Maximum 1 per SOP-004 §9 |

### 2.5 Delay recording

Where the Date of Register Entry is later than the Date of Awareness, the record
states the cause. Delay between organisational awareness and Post-Market
Surveillance receipt consumes filing time and is examined quarterly by the
Complaint Review Board.

---

## 3. Personal information

The register records the minimum patient information necessary for the
determination.

Patient identifiers — name, date of birth, medical record number, contact details,
address, and geographic detail below state level — are **not** entered into the
register. Where such information is present in the source communication, it is
removed before the record is created.

Patient age and sex may be recorded where relevant to the determination. Ages
above 89 are recorded as `90+`.

Manufacturer, distributor, and facility identifiers are not patient information
and are recorded in full. Device traceability is not redacted.

---

## 4. Supplemental information

Information received after a determination is appended to the existing record. A
new record is not created.

Where supplemental information would change the determination, the record is
reopened, the original determination retained, and the revised determination
recorded with its own rationale. **The original determination is never
overwritten.**

Where a complaint was filed protectively under SOP-004 §8 and is subsequently
determined NOT REPORTABLE, both the protective filing and the final determination
appear in the record.

---

## 5. Retention

| Record type | Retention |
|---|---|
| Complaint register record | The expected life of the device, or 2 years from the date of distribution, whichever is longer |
| Supporting correspondence | Same as the register record it relates to |
| Adjudication rationale | Same as the register record |

Records are retained in a form permitting retrieval within a reasonable period and
are available for inspection.

---

## 6. Access and audit

The register is append-oriented. Determinations and rationales are not edited in
place; corrections are recorded as amendments with their own date and author.

Every determination is attributable to a named analyst or adjudicator.

The Complaint Review Board samples register records quarterly for completeness
against this document, with particular attention to:

- Evidence present for Unresolved statuses, not only for established ones
- Basis for Filing Schedule present wherever the schedule is 5 working day
- Unresolved Criterion present on every escalated record
- Gaps between the Date of Awareness and the Date of Register Entry
