# StackAlign Re-Audit Sheet — Cycle 2

**Auditor:** ______ · **Prover/service owner:** ______ · **Arbiter:** ______  
**Audit date:** ______ · **Evidence bundle:** ______ · **Scope:** Layers 1–7 and adjacent contracts

> This is a worksheet. Cycle 1 statuses are illustrative carry-forward references, not live observations. Enter current evidence. If an artifact was not collected, write **Unverified**.

## Instructions

1. Run the current read-only audit and preserve full output, command versions, timestamps, and hashes where available.
2. Inspect each layer and its adjacent contracts. One apparently correct file does not establish a Verified layer.
3. Cite an artifact for every answer: evidence filename, command/output label, log event, test record, or file/line.
4. Apply Arbiter Rules §3 to conflicts; preserve both artifacts and document the decision.
5. Missing evidence is Unverified, not Verified and not automatically a finding.
6. Use status values Verified, Suspect, Unverified, Open question.
7. New findings go in 05-finding-register.md; remediation/closure proof goes in 03-remediation-ledger.md.
8. Do not claim runtime validation unless the test was executed.

## Section A — Layer re-audit

### A1 — Layer 1: edge firewall

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| Default inbound deny (IPv4) | Suspect |  |  |  |
| Default inbound deny (IPv6) | Unverified |  |  |  |
| Every public allow has approved service/source | Assumed |  |  |  |
| Only intended public ports reachable | Assumed |  |  |  |
| FTP passive range source-scoped, if enabled | F-03 |  |  |  |
| Fail2Ban ban effective and correctly ordered | F-04 |  |  |  |
| No unintended listener or alternate backend | Unverified |  |  |  |

Layer status: ______ · Contracts: 1→2, 4→1, 5→1

### A2 — Layer 2: nginx TLS

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| Port 80 redirects using intended server block | Assumed |  |  |  |
| TLS 1.2+ enforced in loaded configuration | Assumed |  |  |  |
| No included file overrides TLS policy | Q-03 |  |  |  |
| Certificate valid for every hostname | Unverified |  |  |  |
| HSTS safely scoped or absence recorded | F-05 |  |  |  |
| HTTPS response and redirect tested | Unverified |  |  |  |

Layer status: ______ · Contracts: 1→2, 2→3

### A3 — Layer 3: nginx routing

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| /ftp/ denied in effective loaded config | Suspect |  |  |  |
| No location/URI precedence bypass | Unverified |  |  |  |
| /pdf/ requires authentication | Assumed |  |  |  |
| Password-file owner/group/mode approved | Unverified |  |  |  |
| Warning content internal-only | Suspect |  |  |  |
| Rate-limit events logged at expected level/format | F-02 |  |  |  |
| No alias/root reaches FTP storage | F-06 |  |  | gated by A6 |

Layer status: ______ · Contracts: 2→3, 3→4, 6→3

### A4 — Layer 4: Fail2Ban

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| Required jails active | Unverified |  |  |  |
| [vsftpd] filter matches real sample | F-01 |  |  |  |
| [nginx-http-auth] matches failed auth | Unverified |  |  |  |
| [nginx-limit-req] matches excess events | F-02 |  |  |  |
| Logpaths point to active producer logs | Unverified |  |  |  |
| maxretry/findtime reachable in authorized test | F-02 |  |  |  |
| Test ban increments jail count | F-04 |  |  |  |
| Test ban becomes effective at firewall | F-04 |  |  |  |

Layer status: ______ · Contracts: 3→4, 4→1, 4→5

### A5 — Layer 5: vsftpd

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| Owner confirms FTP requirement | Q-01 |  |  |  |
| If enabled, anonymous access disabled | Assumed |  |  |  |
| TLS required for login and data | Assumed |  |  |  |
| TLS floor and certificate validated | Unverified |  |  |  |
| Chroot and writable-root policy verified | Assumed |  |  |  |
| Active log format matches jail filter | F-01 |  |  |  |
| Active log path matches jail logpath | Unverified |  |  |  |
| Passive range explicit and matches firewall | F-03 |  |  |  |

Layer status: ______ · Contracts: 4→5, 5→1, 5→6

### A6 — Layer 6: filesystem

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| Web and FTP roots resolve separately | Unverified |  |  |  |
| Every web-root symlink inventoried/resolved | F-06 |  |  |  |
| No symlink target enters FTP storage | F-06 |  |  |  |
| No loaded nginx alias/root points to FTP | F-06 |  |  |  |
| Mount/bind-mount layout does not bridge roots | Unverified |  |  |  |
| Sensitive files have approved metadata | Unverified |  |  |  |

Layer status: ______ · Contracts: 5→6, 6→3

**Gate:** If root separation, symlink resolution, alias/root inspection, or mount inspection is Suspect or Unverified, Layer 3 /ftp/ denial cannot be Verified. Gate result: ______

### A7 — Layer 7: observability

| Check | Cycle 1 reference | Cycle 2 result | Artifact reference | Notes / finding |
|---|---|---|---|---|
| nginx logs generated and retained | Assumed |  |  |  |
| vsftpd logs generated/retained if enabled | Assumed |  |  |  |
| Fail2Ban logs/status retained | Assumed |  |  |  |
| Rotation does not break log readers | Unverified |  |  |  |
| Ban-spike alert exists and fires | F-07 |  |  |  |
| 401/403-spike alert exists and fires | F-07 |  |  |  |
| Named human owns alert and response window | Q-04 |  |  |  |
| Synthetic alert delivery evidenced | Unverified |  |  |  |

Layer status: ______ · Contract: 7→all

## Section B — Adjacent-contract re-test

Compare actual producer output with actual consumer input/behavior. Use Match, Mismatch, or Ambiguous and cite both sides.

| Contract | Cycle 1 reference | Cycle 2 result | Producer evidence | Consumer evidence | Finding/question |
|---|---|---|---|---|---|
| 1→2 firewall reachability → nginx listener | Assumed |  |  |  |  |
| 2→3 TLS termination → routing | Assumed |  |  |  |  |
| 3→4 nginx failure logs → Fail2Ban filters | Suspect |  |  |  |  |
| 4→1 Fail2Ban ban → firewall enforcement | Suspect |  |  |  |  |
| 4→5 jail filter ← vsftpd log | F-01 |  |  |  |  |
| 5→1 passive range → firewall | F-03 |  |  |  |  |
| 5→6 FTP storage → filesystem separation | F-06 |  |  |  |  |
| 6→3 filesystem isolation → nginx denial | F-06 |  |  |  |  |
| 7→all event → human response | F-07 |  |  |  |  |

Matches: ___ / 9 · Mismatches: ___ · Ambiguous: ___

## Section C — Finding closure verification

A finding closes only if remediation, validation, and adjacent-contract re-audit are all evidenced.

| ID | Fix applied + artifact | Validation run + artifact | Adjacent contracts clean + artifact | State |
|---|---|---|---|---|
| F-01 |  |  |  |  |
| F-02 |  |  |  |  |
| F-03 |  |  |  |  |
| F-04 |  |  |  |  |
| F-05 |  |  |  |  |
| F-06 |  |  |  |  |
| F-07 |  |  |  |  |

Closed: ___ · Recurrence/new ID: ___ · Open: ___ · Blocked: ___ · Contested: ___

## Section D — Open questions

| ID | Question | Answered? | Decision/evidence reference | Effect |
|---|---|---|---|---|
| Q-01 | Is FTP required? |  |  | F-01, F-03 |
| Q-02 | Approved administrator source scope? |  |  | F-03, F-04 |
| Q-03 | Complete nginx config and hostname scope? |  |  | F-05, F-06 |
| Q-04 | Alert owner and response window? |  |  | F-07 |

Carry unanswered questions to Cycle 3 with owner and new due date.

## Section E — Compensating-control review

| ID | Related finding | Still required? | Active/retired date | Arbiter approval ref | Expiry |
|---|---|---|---|---|---|
| C-01 | F-01 |  |  |  |  |
| C-02 | F-02 |  |  |  |  |
| C-03 | F-04 |  |  |  |  |
| C-04 | F-03 |  |  |  |  |

Active controls at cycle end: ___  
Any active compensating control prevents an Aligned verdict.

## Section F — Mechanical cycle verdict

| Condition | Result |
|---|---|
| Any open Critical? If yes → Misaligned |  |
| No Critical but any open High? If yes → Conditionally Aligned |  |
| Any active compensating control? At best Conditionally Aligned |  |
| Any open question blocking a High? At best Conditionally Aligned |  |
| All contracts match, findings closed, no blocking questions/active controls? Aligned |  |

**Cycle 2 verdict:** Misaligned / Conditionally Aligned / Aligned  
Critical open: ___ · High open: ___ · Medium open: ___ · Low open: ___  
Active compensating controls: ___ · Blocking questions: ___

**Evidence-backed rationale:**

____________________________________________________________________

## Section G — Sign-off

| Role | Name | Signature / approval reference | Date |
|---|---|---|---|
| Auditor |  |  |  |
| Prover/service owner |  |  |  |
| Arbiter |  |  |  |
| System owner (required for High risk acceptance) |  |  |  |

Next re-audit due: ______ · Evidence bundle location/hash: ______

## Section H — Carry-forward

| Category | Count | IDs |
|---|---:|---|
| Open findings |  |  |
| Blocked findings |  |  |
| Contested findings |  |  |
| Open questions |  |  |
| Active compensating controls |  |  |
| New findings this cycle |  |  |
| Recurrences (new IDs) |  |  |

If Section F arithmetic conflicts with prose, correct the prose. Do not change counts to fit a preferred verdict.
