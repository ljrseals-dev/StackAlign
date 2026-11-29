# StackAlign Finding Register — Cycle 2

**Cycle:** 2 · **Opened:** ______ · **Register owner:** ______ · **Arbiter:** ______  
**Prior register:** Cycle 1 illustrative F-01 … F-07  
**Purpose:** controlled intake, identity, lifecycle, and roll-up for findings and cross-layer risks.

> Cycle 1 IDs are examples until confirmed by a live audit. Do not treat them as confirmed host defects without Tier 1–3 evidence.

## Part 1 — Candidate intake

A candidate becomes a finding only when all four tests pass.

| Test | Required condition | If it fails |
|---|---|---|
| I1 — Evidence-backed | Direct Tier 1–3 artifact supports the claim | Observation / evidence gap |
| I2 — Control or contract | Names a claimed control not enforced or broken contract | Informational note |
| I3 — Distinct | Not duplicate of existing finding | Append evidence to existing ID |
| I4 — Actionable | Has remediation direction and validation procedure | Open question if ambiguous |

Do not create a finding solely because a check was not run. Missing evidence is Unverified, not proof of a defect.

### Rejected-candidate log

| Ref | Candidate | Reason rejected / destination | Reconsideration trigger |
|---|---|---|---|
| R-01 |  |  |  |
| R-02 |  |  |  |
| R-03 |  |  |  |

## Part 2 — Identifier policy

- Findings use sequential F-IDs. Next available after Cycle 1 is F-08.
- IDs are permanent and never reused, even if closed in the same cycle.
- Recurrence after closure receives a new ID with relationship RECURS F-xx; do not reopen the old ID.
- A split creates new IDs, each marked SPLIT-FROM F-xx.
- A merge retains the lower ID; absorbed ID is marked MERGED → F-xx.
- Cross-layer risks use X-IDs; open questions Q-IDs; compensating controls C-IDs; rejected candidates R-IDs.
- Each sequence has its own high-water mark. Never recycle identifiers.

## Part 3 — Deduplication against Cycle 1

| Prior ID | Prior control / contract | Same control? | Same contract? | Decision: duplicate / variant / new |
|---|---|---|---|---|
| F-01 | vsftpd log format ↔ Fail2Ban filter |  |  |  |
| F-02 | nginx limit events ↔ Fail2Ban threshold |  |  |  |
| F-03 | passive range ↔ firewall scope |  |  |  |
| F-04 | ban action ↔ firewall enforcement |  |  |  |
| F-05 | nginx HSTS policy |  |  |  |
| F-06 | filesystem path bridge ↔ nginx denial |  |  |  |
| F-07 | alerts ↔ human response |  |  |  |

A variant is a distinct control failure; allocate a new ID and cite VARIANT-OF F-xx. A duplicate retains the existing ID and gains evidence.

## Part 4 — Finding record schema

Copy for each F- or X-type finding. Use n/a with reason where a field genuinely does not apply.

**Fields**
- ID and cycle opened
- Layer(s) and contract reference
- Type: misalignment | unvalidated_assumption | contract_breach | safety_risk | observability_gap
- Severity: critical | high | medium | low
- Evidence tier: 1 | 2 | 3
- Artifact references
- Observed state and claimed/expected state
- Finding statement and impact/failure mode
- Remediation and validation procedure
- Dependencies
- Compensating control: C-ID or none
- Relationship: VARIANT-OF / RECURS / SPLIT-FROM / MERGED / none
- Flags: BLOCKED / CONTESTED / none
- Owner, opened date, last reviewed
- Status and closure artifact references
- Arbiter decision

Status meanings:
- **Open:** evidence-backed and actionable; remediation incomplete.
- **Blocked:** required evidence/decision prevents progress; cite Q-ID.
- **Contested:** evidence conflict remains; cite both sides and resolving test.
- **Closed:** all closure criteria are evidenced.
- **Accepted risk:** owner formally accepts risk until expiry; it remains open for verdict purposes and is not Closed.

## Part 5 — New finding slots F-08 … F-15

For each slot fill the complete schema above.

### F-08
ID: F-08 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-09
ID: F-09 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-10
ID: F-10 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-11
ID: F-11 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-12
ID: F-12 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-13
ID: F-13 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-14
ID: F-14 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

### F-15
ID: F-15 · Layer(s): ______ · Contract: ______ · Type: ______ · Severity: ______  
Evidence tier: ______ · Artifact refs: ______ · Observed/expected state: ______  
Finding/impact: ______ · Remediation: ______ · Validation: ______  
Dependencies: ______ · Compensating control: ______ · Relationship/flags: ______  
Owner: ______ · Status: Open

If more findings arise, continue at F-16. Never compress separate control failures into one slot.

## Part 6 — Cross-layer risks X-01 … X-03

Use X-IDs only when the failure emerges from interaction among layers and cannot be accurately owned by one layer. A normal two-layer contract breach may remain an F-ID with a contract reference.

Schema: ID; layers/contracts involved; type; severity; evidence tier; artifact refs; emergent behavior; why no single layer owns it; remediation; validation; dependencies; flags; owner; status.

| Slot | Filled? | Related findings |
|---|---|---|
| X-01 |  |  |
| X-02 |  |  |
| X-03 |  |  |

## Part 7 — Open questions Q-05 … Q-08

Open questions are not findings and receive no severity. Each requires an owner and concrete artifact/decision.

| ID | Question | Why it blocks | Owner | Artifact / decision needed | Due | State |
|---|---|---|---|---|---|---|
| Q-05 |  |  |  |  |  | Open |
| Q-06 |  |  |  |  |  | Open |
| Q-07 |  |  |  |  |  | Open |
| Q-08 |  |  |  |  |  | Open |

## Part 8 — Compensating controls C-05 … C-07

Approval must precede implementation. Blank approval means Proposed, not Active.

| ID | Related F-/X-ID | Change | Control weakened/removed | Substitute | Arbiter approval/date | Expiry | State |
|---|---|---|---|---|---|---|---|
| C-05 |  |  |  |  |  |  | Proposed |
| C-06 |  |  |  |  |  |  | Proposed |
| C-07 |  |  |  |  |  |  | Proposed |

## Part 9 — Register roll-up

| Category | IDs | Count |
|---|---|---:|
| Open findings (F-) |  |  |
| Open cross-layer risks (X-) |  |  |
| Blocked |  |  |
| Contested |  |  |
| Closed this cycle |  |  |
| Accepted risks (still open) |  |  |
| Open questions (Q-) |  |  |
| Active compensating controls (C-) |  |  |
| Recurrences |  |  |

### Severity tally

| Severity | Open at cycle start | New this cycle | Closed this cycle | Open at cycle end |
|---|---:|---:|---:|---:|
| Critical |  |  |  |  |
| High |  |  |  |  |
| Medium |  |  |  |  |
| Low |  |  |  |  |

### Verdict feed

Copy to docs/04-re-audit-sheet.md Section F:
- Critical findings open: ______
- High findings open: ______
- Active compensating controls: ______
- Open questions blocking High findings: ______

Accepted risks remain open and count at their severity. Any open Critical prevents a verdict better than Misaligned; open Highs, active compensating controls, or blocking questions prevent Aligned.

## Part 10 — Register integrity checks

| Check | Pass condition | Result / evidence |
|---|---|---|
| Unique IDs | No duplicate F/X/Q/C/R identifiers |  |
| High-water marks | No identifier below high-water mark reused |  |
| Evidence quality | Every finding cites Tier 1–3 artifact(s) |  |
| Actionability | Every finding has remediation and validation |  |
| Question ownership | Every open Q has owner, artifact need, due date |  |
| Blocked linkage | Every Blocked finding cites a Q-ID |  |
| Contested record | Both evidence sides and resolving test recorded |  |
| Compensating approval | Every Active C has prior Arbiter approval and expiry |  |
| Closure proof | Every Closed finding has fix, validation, and re-audit artifacts |  |
| Risk acceptance | Owner signature and expiry; finding remains open |  |

A failed integrity check blocks cycle sign-off. Record failure and corrective action:

____________________________________________________________________

## Part 11 — Sign-off and carry-forward

| Role | Name | Approval/signature | Date |
|---|---|---|---|
| Register owner |  |  |  |
| Arbiter |  |  |  |
| System owner (required for High/Critical risk acceptance) |  |  |  |

High-water marks at close: F-___ · X-___ · Q-___ · C-___ · R-___  
Carry-forward to Cycle 3: ______ · Next review date: ______
