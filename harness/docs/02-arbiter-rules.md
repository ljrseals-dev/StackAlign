# StackAlign Arbiter Rules — Evidence, Disputes, and Decisions

**Purpose:** apply consistent evidence and severity rules to Layers 1–7. The Arbiter adjudicates; the Arbiter does not manufacture evidence or silently change the audit record.

## §1 Evidence hierarchy

Record artifact, capture time, source, scope, and integrity/hash where available.

| Tier | Evidence | Permitted use |
|---|---|---|
| 1 | Live runtime state: loaded nginx config, active firewall rules, live Fail2Ban status, observed service behavior | Strongest basis for enforcement/runtime claims |
| 2 | Configuration files actually present on disk, including effective includes and policy sources | Configured-intent claims; cannot override contradictory runtime evidence |
| 3 | Service status/version/package metadata and captured log samples | Corroboration and implementation context |
| 4 | Operator statement or ticket | Context and leads; insufficient alone for a finding |
| 5 | Design document, intended configuration, prior report | Intended state, not proof of current state |
| 6 | Assumption, inference, untested hypothesis | Open question only |

A finding requires a direct Tier 1–3 artifact. Tier 4–6 may provide context but cannot be promoted into proof. References must be specific: evidence filename, command/output label, file/line, log event ID, test record, or hash. “Checked the server” is not a reference.

## §2 Severity rubric

| Severity | Mechanical condition |
|---|---|
| Critical | A control fails open, the exposure is internet-reachable, and the failure is unobservable. All three conditions are required. |
| High | A claimed security control is not enforced; a contract breach crosses an authentication/data boundary; or a material security failure is silent. |
| Medium | A control is enforced but unobservable; a contract is brittle/ambiguous; or a defense-in-depth control is missing. |
| Low | Documentation, usability, or cosmetic drift without demonstrated security/availability impact. |

Apply the highest row whose conditions are evidenced. Importance alone does not make a finding Critical. Do not lower severity to avoid escalation.

## §3 Precedence for conflicting evidence

Apply in order:

1. **Runtime over file:** what the service loaded or packet filter enforces outranks an inactive source file.
2. **Specific over general:** an effective location-specific nginx rule outranks a general rule; a per-jail setting outranks a default.
3. **Effective behavior over textual appearance:** resolve actual path/port and rule ordering. If one layer denies and another permits the same traffic, treat exposure as present until effective behavior is demonstrated.
4. **Unknown failure mode stays unknown:** do not infer fail-closed from silence. Record an open question where behavior cannot be established.
5. **Timestamp recency within the same tier:** newer evidence supersedes older evidence only for the same system, scope, and state. Recency never overrides rules 1–4.

Preserve both sides of a conflict and explain which rule resolved it.

## §4 Ambiguity and open questions

An unresolved fact is an **Open question**, not a finding. Every question has a unique Q-ID, precise wording, owner, required artifact/decision, due date, and linked findings/contracts.

Do not assign severity to an open question. If it blocks a finding, retain the evidence-supported severity and mark the finding **[BLOCKED]**. A blocked flag does not reduce risk. If later evidence establishes a failure, intake it as a finding and preserve the question history.

## §5 Disagreement procedure

1. Critic states claim, layer/contract, severity rationale, and artifact references.
2. Prover supplies contradictory Tier 1–3 evidence or concedes. Unsupported assertion is not rebuttal.
3. Arbiter checks source identity, timestamps, scope, and §3 precedence.
4. If equally ranked evidence remains contradictory, mark **[CONTESTED]**, preserve both artifacts, and define a resolving test. Retain severity until a reasoned decision is recorded; dispute alone is not grounds to downgrade.
5. A contested finding cannot close or be waived without the resolving validation.
6. Record decision, evidence, reviewer, and date.

A wording disagreement is not an evidence dispute.

## §6 Closure criteria

A finding closes only when all three conditions hold:

1. **Remediation applied:** config diff, deployed artifact, or runtime state proves the change.
2. **Validation executed:** specified test was run and result/artifact recorded.
3. **Re-audit clean:** affected layer and every adjacent contract named by the finding were re-audited without recurrence.

All references are required. A planned test, config edit, or verbal assurance is not closure. If the issue recurs after closure, allocate a new ID and link it as a recurrence.

## §7 No-weakening and compensating controls

A remediation must not weaken another layer without an explicit compensating control. Record the control weakened/removed, reason/scope, substitute, owner, Arbiter approval before implementation, expiry/review date, validation, and retirement criteria.

No compensating control is Active until signed by the Arbiter. An active compensating control prevents an **Aligned** verdict. Retire or renew it explicitly; never let it expire silently.

Example: loosening nginx rate limiting to make a Fail2Ban threshold reachable requires a paired, documented adjustment to the ban threshold or another effective control, with evidence for the combined behavior.

## §8 Escalation and risk acceptance

- **Critical:** blocks release/change window; remediation and owner decision are mandatory.
- **High:** requires remediation or documented risk acceptance signed by the system owner, with scope, rationale, controls, and expiry.
- **Medium/Low:** backlog and re-audit next cycle.
- **Risk acceptance is not closure:** it records a business decision; it does not prove the control works or erase the finding.

## §9 Prioritization tie-break

For equal severity, prioritize: internet reachability → authentication boundary → data confidentiality/integrity → availability → observability → documentation/usability. Dependencies may require a prerequisite first; record that dependency.

## §10 Arbiter neutrality

The Arbiter does not author findings or run the audit. The Arbiter applies the rubric/evidence hierarchy, resolves disputes, approves compensating controls, records closure decisions, and enforces §7.

The Arbiter should be independent of the system owner. If one person must hold both roles, a second reviewer approves Critical/High risk acceptance and compensating-control decisions.

## §11 Verdict consistency

- Any open Critical → **Misaligned**.
- No Critical, but any open High, active compensating control, or unresolved question blocking a High → **Conditionally Aligned**.
- **Aligned** only when required contracts match, findings are closed, no blocking questions remain, and no compensating control is active.

The verdict narrative must agree with register arithmetic. Risk acceptance does not count as closure.
