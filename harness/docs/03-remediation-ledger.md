# StackAlign Remediation Ledger — Cycle 1

**Ledger state:** Open · **System owner:** TBD · **Arbiter:** TBD · **Opened:** TBD · **Re-audit due:** TBD

> F-01–F-07 are illustrative baseline entries, not asserted defects on a live host. Confirm each with dated Tier 1–3 evidence before treating it as a real finding.

## Operating rules

- Severity follows docs/02-arbiter-rules.md §2.
- Closure requires remediation applied, validation executed, and clean re-audit of the affected layer and adjacent contracts.
- Risk acceptance is not closure.
- A compensating control is inactive until Arbiter approval precedes implementation.
- Record artifact references, not summaries alone.

## F-01 — Fail2Ban → vsftpd · contract_breach · High (illustrative)

**Claim:** vsftpd log format may not match the active [vsftpd] jail filter, preventing failed-login bans.

**Remediation:** Configure native vsftpd logging at the jail's active log path, or adapt the jail filter to the actual supported format. Inspect active daemon and jail settings before choosing.

**Validation:** From an authorized client, generate a controlled failed login; capture the log line; run fail2ban-regex with the active filter; require a match; demonstrate a controlled ban, jail count increment, and effective firewall block. Save all outputs.

**Dependencies:** Effective ban path also depends on F-04. **Compensating:** If FTP remains enabled before proof, restrict it to approved admin CIDR; Arbiter approval and expiry required. **Status:** Open / illustrative.

## F-02 — nginx routing → Fail2Ban · observability_gap · Medium (illustrative)

**Claim:** nginx limit_req rate/burst behavior may not produce enough matching events to reach the jail maxretry within findtime.

**Remediation:** Calculate expected excess-event rate from effective nginx zone/rate/burst settings and compare with active jail threshold/window. Adjust both as a coherent policy. Any loosening requires a paired control under §7.

**Validation:** Preserve arithmetic and effective settings; from one authorized test client, generate a bounded request pattern; capture nginx events, filter matches, jail counter/ban, and firewall block.

**Dependencies:** Prove F-04 ban path before calling the test end-to-end. **Compensating:** Required only if the change weakens a control. **Status:** Open / illustrative.

## F-03 — vsftpd → edge-firewall · contract_breach · High (illustrative)

**Claim:** vsftpd passive range may not match a firewall allow rule scoped to the approved administrator source.

**Remediation:** If FTP is required, define one explicit passive range and allow exactly that range from approved admin CIDR only. If FTP is not required, disable service and remove exposure; record owner decision.

**Validation:** Perform authorized passive transfer; record negotiated port; prove it is within configured range and firewall rule is no broader than approved source. If disabled, verify service and exposure are absent.

**Dependencies:** Q-01 FTP requirement; Q-02 approved admin source. **Compensating:** Disable FTP during transition rather than leave ambiguous half-configuration; record approval if capability removal needs acceptance. **Status:** Open / illustrative.

## F-04 — edge-firewall → Fail2Ban · misalignment · Medium (illustrative)

**Claim:** Fail2Ban UFW action may not create an effective block if rule ordering/backend integration is wrong.

**Remediation:** Use a supported, understood ban action or prove current action is effective at runtime. A jail-reported ban alone is insufficient.

**Validation:** Ban a controlled test address; capture Fail2Ban status and ordered packet-filter rules; prove traffic is blocked; remove test ban and verify cleanup.

**Dependencies:** Must be resolved before F-02 end-to-end validation. **Compensating:** Independent auth-failure alert if prevention remains unproven; this is detection, not equivalent prevention, and requires Arbiter approval. **Status:** Open / illustrative; may be contested by Tier 1 evidence.

## F-05 — nginx TLS · defense-in-depth gap · Medium (illustrative)

**Claim:** HTTPS redirect may exist while HSTS is absent.

**Remediation:** Inventory all hostnames. Add HSTS only when every covered hostname is confirmed HTTPS-capable. Do not add includeSubDomains before the full subdomain scope is reviewed.

**Validation:** Preserve hostname inventory and certificate/HTTPS evidence; capture HSTS on successful HTTPS response; test HTTP redirect path.

**Dependencies:** Q-03 / complete hostname inventory. **Compensating:** None; unsafe HSTS scope is not acceptable. **Status:** Open / illustrative.

## F-06 — filesystem → nginx routing · conditional contract_breach

**Claim:** /ftp/ denial is sound only if no symlink, alias, alternate root, or mount exposes FTP storage through the web namespace.

**Remediation:** If a bridge exists, remove it: relocate storage if needed, remove symlinks, and correct loaded nginx alias/root directives. If complete inspection proves no bridge, record a no-finding outcome with inventory artifacts.

**Validation:** Resolve both roots; inventory and resolve every web-root symlink; inspect mounts/bind mounts; inspect loaded nginx -T alias/root paths; prove no target reaches FTP storage.

**Dependencies:** Q-03 if config scope is uncertain. This gates Layer 3 /ftp/ Verified status. **Compensating:** None. **Status:** Blocked / Unverified until evidence exists; do not treat the hypothetical as a confirmed High.

## F-07 — observability · observability_gap · Medium (illustrative)

**Claim:** No evidence demonstrates that ban spikes or nginx 401/403 spikes reach a named human within the agreed response window.

**Remediation:** Define separate Fail2Ban ban-activity and nginx auth/403 alerts with named recipients, thresholds, response expectations, and escalation.

**Validation:** Trigger a safe synthetic event or replay approved test data; capture timestamp, rule evaluation, delivery, recipient, and acknowledgement. Check rotation/retention behavior.

**Dependencies:** F-01/F-04 for genuine ban events; 401/403 path can be tested independently; Q-04 alert owner/window. **Compensating:** None. **Status:** Open / illustrative.

## Open questions

| ID | Question | Owner | Required artifact / decision | Blocks | Due |
|---|---|---|---|---|---|
| Q-01 | Is FTP required in production? | System owner | Written scope decision | F-01, F-03 | TBD |
| Q-02 | Is admin source static IP, CIDR, or VPN range? | System/network owner | Approved network scope | F-03, F-04 | TBD |
| Q-03 | Are there additional nginx config sources/includes/hostnames? | nginx administrator | Loaded config + hostname inventory | F-05, F-06 | TBD |
| Q-04 | Who owns alerts and what response window applies? | Operations owner | On-call/alert ownership record | F-07 | TBD |

## Compensating-control register

| ID | Related finding | Change/control weakened | Substitute | Arbiter approval | Expiry | State |
|---|---|---|---|---|---|---|
| C-01 | F-01 | Delay log/filter correction while FTP remains enabled | Restrict FTP to approved admin CIDR | TBD | TBD | Proposed |
| C-02 | F-02 | Loosen request limit | Paired tighter ban threshold or equivalent | TBD | TBD | Proposed |
| C-03 | F-04 | Retain unproven ban action | Independent auth-failure alert | TBD | TBD | Proposed |
| C-04 | F-03 | Disable FTP during transition | No substitute; capability unavailable | TBD | TBD | Proposed |

Proposed controls are not active. Approval must precede implementation.

## Closure record — copy for each finding

- Finding ID:
- Remediation commit/config diff:
- Deployment/runtime evidence:
- Validation procedure and date:
- Validation result and artifact references:
- Affected-layer re-audit:
- Adjacent-contract re-audit:
- Recurrence observed:
- Arbiter decision/name/date:
- Final state: Open / Blocked / Contested / Closed

## Cycle 1 roll-up

| Measure | Record |
|---|---|
| Illustrative findings | F-01 … F-07 |
| Confirmed live findings | None asserted by this template |
| Open questions | Q-01 … Q-04 |
| Proposed compensating controls | C-01 … C-04 |
| Closed findings | None recorded |

No finding closes on verbal confirmation, a proposed change, or a test that was not run.
