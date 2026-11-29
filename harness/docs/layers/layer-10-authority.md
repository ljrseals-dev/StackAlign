# Layer 10 — Authority (ljrseals-dev)

What this layer answers: who is permitted to declare the stack secure, who is permitted to say no, and what happens when those two people disagree and neither will move.

What it is not: a security control. Authority is the thing that decides whether the other nine layers' output is accepted, rejected, or ignored. It cannot be provided by a document — only by an organization that names people and holds them to it. This document describes the shape that authority must take; whether it exists is a separate question addressed at the end.

---

## Part 1 — Roles and separation of duty

Six roles. One person may hold more than one only where marked compatible; incompatibilities are hard, not advisory.

| Role | Decides | May not also be |
|------|---------|-----------------|
| System owner | accepts risk, signs go/no-go, owns the budget | Arbiter, attester |
| Auditor | produces findings, assigns type | owner, Arbiter |
| Arbiter | applies severity rubric, resolves precedence, records closure | owner, auditor, attester |
| Attester | independently verifies provenance proofs | custodian, change author |
| Custodian | holds artifacts, produces provenance records | attester |
| Abort authority | stops a test window, no justification needed | — (may be owner) |

Compatible pairs: owner + abort authority; auditor + custodian (with disclosure); Arbiter + attester (only if neither holds owner).

Incompatible pairs: owner + Arbiter; owner + auditor; attester + custodian; change author + attester.

**The one-person problem.** If the team is one person, four roles collapse and three incompatibilities cannot be satisfied. That is not a failure of the person — it is a structural fact. The document must record it: [SINGLE-PARTY] on every artifact that would normally require separation, and a standing note that the audit's independence is nominal. A one-person audit is still useful; it is not independent, and pretending otherwise is the actual risk.

---

## Part 2 — Decision rights matrix

| Decision | Who decides | Who must concur | Who can veto |
|----------|-------------|-----------------|--------------|
| Open a test window (Layer 8) | owner | tester | abort authority |
| Close a finding | Arbiter | auditor (evidence) | attester (if provenance involved) |
| Assign severity | Arbiter | — | owner (only to raise, never lower) |
| Accept a residual risk | owner | Arbiter | auditor (if risk is misrepresented) |
| Activate a compensating control (§7) | Arbiter | owner | — |
| Retire a compensating control | Arbiter | owner | — |
| Declare a cycle verdict | Arbiter (arithmetic) | owner (acknowledges) | — |
| Declare the stack secure | owner | Arbiter + auditor | any role may refuse to sign |
| Decommission / sunset | owner | — | — |

**Veto asymmetry, stated plainly:** anyone may raise severity or refuse to sign; only the owner may accept risk, and only the Arbiter may lower severity, and only by citing a rubric row. No one may lower severity to make a deadline. No one may accept risk without a signature and an expiry date.

---

## Part 3 — The "no" path

The most important decision authority grants is the right to say no without consequence to the person saying it. Three forms:

**N1 — Refuse to sign.** Any role may decline to sign any artifact. The artifact does not close. The reason is recorded, not negotiated away. This is not insubordination; it is the mechanism.

**N2 — Risk acceptance.** When a control cannot be met and the work must proceed anyway, the owner signs a risk acceptance: the finding ID, the residual risk in plain language, the compensating control (if any), the expiry date, and a second reviewer if the owner is also the Arbiter (which they may not be — see Part 1). Risk acceptance expires. An expired acceptance converts the finding back to Open automatically, with no further action required. Silence is not renewal.

**N3 — Escalation out.** If the disagreement cannot be resolved inside the roles, it leaves the document. Named escalation path: the person above the owner, or — if the owner is the top — an external party the owner has previously committed to (a client, a regulator, a board). If no such party exists, that is recorded as [NO-ESCALATION-PATH] and becomes itself a governance finding: the stack has no mechanism for a "no" that the owner overrides.

---

## Part 4 — Deadlock

Owner says ship. Auditor says High finding open. Arbiter applies the rubric and the finding is High, so the verdict is Conditionally Aligned. Owner wants Aligned. Deadlock.

Resolution order, in sequence — stop at the first that applies:

1. **Rubric check.** If the Arbiter applied the rubric correctly, the verdict stands. Owner disagreement with arithmetic is not a dispute.
2. **Evidence check.** If the auditor's evidence is at tier 0–2 and the owner disputes it, the owner produces contrary tier 0–2 evidence or concedes. Tier 3+ does not overturn tier 0–2.
3. **Risk acceptance.** Owner accepts the High finding with signature and expiry. Verdict becomes Conditionally Aligned with an active acceptance. The finding is not closed; it is accepted. This is the common resolution and it is honest.
4. **Escalation out (N3).** If the owner will not accept and will not wait, the decision leaves the document.

No fifth step. There is no mechanism by which a High finding becomes Closed because the owner is senior.

---

## Part 5 — Who reviews the reviewers

The Arbiter, auditor, and attester are themselves subject to review — otherwise the audit authority is unaccountable.

| Review | Frequency | By whom | Artifact |
|--------|-----------|---------|----------|
| Arbiter's severity calls | each cycle | auditor spot-checks 3 findings against §2 | review note |
| Auditor's evidence quality | each cycle | attester samples 3 evidence items | sample record |
| Attester's independence | annually | owner confirms no role conflict | declaration |
| Owner's risk acceptances | quarterly | the escalation-out party (N3) | acceptance register |
| The whole document set | annually | an external reviewer, if one exists | review memo, or [NO-EXTERNAL-REVIEW] |

If no external reviewer exists, that is recorded, not hidden. A self-reviewed governance document is better than none and worse than it looks.

---

## Part 6 — Sunset

Authority ends. The document must say where.

- **Host decommission:** all units (Layer 9) → Superseded; all open findings → Closed-by-decommission with reason; register archived.
- **Role vacancy:** if owner, Arbiter, or auditor leaves and is not replaced, the stack reverts to [UNOWNED], and every finding reverts to Open at its last severity. An unowned stack is not a secure stack; it is an unexamined one.
- **Document expiry:** this document set expires 12 months from sign-off. Past expiry, the cycle verdict reverts to Unverified until re-signed. Governance that is not renewed is governance that has lapsed, and a lapsed verdict is worse than no verdict because it is mistaken for a current one.

---

## Part 7 — Sign-off

| Role | Name | Signature | Date | Conflict declared |
|------|------|-----------|------|-------------------|
| System owner |  |  |  |  |
| Arbiter |  |  |  |  |
| Auditor |  |  |  |  |
| Attester |  |  |  |  |

Separations satisfied: ___ / 4 · [SINGLE-PARTY] declared: yes / no
Escalation path named: ______ · External reviewer: ______ or [NO-EXTERNAL-REVIEW]
Document expires: ______

---

## The honest boundary of this layer

Authority cannot be documented into existence. This layer describes the shape governance must take for the other nine to mean anything — but if the people named above are not actually empowered to say no, the document is decoration. The one test that matters: can the auditor refuse to sign and keep their job? If the answer is no, Layers 1–9 are a compliance artifact, not an audit. That is worth knowing before you rely on any verdict they produce.
