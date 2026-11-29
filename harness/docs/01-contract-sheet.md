# StackAlign Contract Sheet — Layers 1–7

**Scope:** edge firewall, nginx TLS/routing, Fail2Ban, vsftpd, filesystem separation, and observability.  
**Status:** Contract definition and illustrative baseline only. No live host state is asserted.

## Status vocabulary

Use only: **Verified** (evidence inspected and matches), **Suspect** (evidence suggests mismatch), **Unverified** (artifact not inspected), **Open question** (owner decision or fact required). Missing evidence is never a pass.

## Layer 1 — edge-firewall (UFW / packet filter)

| Field | Contract |
|---|---|
| Promise | Only approved services are reachable. Intended public surface: 22/80/443. If FTP is required, its passive range is restricted to the approved administrator CIDR. Fail2Ban bans become effective packet-filter rules. |
| Enforcement | Default-deny inbound; explicit source-scoped allow rules; IPv4/IPv6 policy; effective Fail2Ban chain and rule ordering. |
| Evidence | ufw status verbose; UFW rules; iptables/nftables rules with ordering; listener inventory; controlled test-ban result. |
| Failure modes | Unintended public port; broad passive FTP exposure; ban chain shadowed; IPv4/IPv6 divergence. |
| Example status | Suspect — ban ordering and passive-range scope require runtime proof. |

Acceptance: default inbound deny for enabled address families; each allow rule has an approved service and source; no undeclared public listener; FTP passive range matches vsftpd and is source-scoped; controlled ban demonstrably blocks traffic.

## Layer 2 — nginx TLS termination

| Field | Contract |
|---|---|
| Promise | HTTP redirects to HTTPS; TLS accepts approved protocol versions; routing receives the intended HTTPS request context. |
| Enforcement | Dedicated port-80 redirect server; TLS 1.2/1.3 policy; valid certificate; HSTS only after hostname scope is known. |
| Evidence | Loaded nginx -T; site configuration; service/version; certificate inspection; authorized handshake and response headers. |
| Failure modes | Plaintext route; downgrade; invalid/wrong certificate; included config override; unsafe HSTS scope. |
| Example status | Suspect — HSTS absence is an illustrative concern; hostname inventory and loaded config remain to be checked. |

Acceptance: port 80 redirects; loaded config enforces TLS 1.2+ without conflicting overrides; certificate covers every hostname; HSTS scope is safe and supported by a complete hostname inventory.

## Layer 3 — nginx routing and application boundary

| Field | Contract |
|---|---|
| Promise | FTP content is unreachable through the web namespace; PDF content requires authentication; warning/error content is not directly browsable; rate-limit events are parseable by Fail2Ban. |
| Enforcement | Explicit /ftp/ denial; auth_basic and protected password-file path for /pdf/; internal-only warning location; limit_req/limit_conn and suitable logging. |
| Evidence | Loaded nginx -T; password-file metadata only; web-root symlink inventory; alias/root targets; authorized response tests; error-log samples. |
| Failure modes | Location precedence bypass; alias/root to FTP; symlink bridge; exposed warning page; weak password-file permissions; jail threshold unreachable. |
| Example status | Suspect — denial depends on Layer 6; rate-limit-to-jail contract is separately unresolved. |

Acceptance: /ftp/ denied for relevant URI forms; no alternate alias/root reaches FTP; /pdf/ authentication and password-file permissions verified; warning page internal-only; rate-limit events logged at the level/format expected by the active jail.

## Layer 4 — Fail2Ban detection and ban action

| Field | Contract |
|---|---|
| Promise | Filters detect real failures from Layers 3 and 5, and a triggered ban is enforced by Layer 1. |
| Enforcement | Per-jail filter, backend, logpath, maxretry, findtime, bantime, banaction, and effective packet-filter behavior. |
| Evidence | fail2ban-client status; per-jail status/logpath; fail2ban-regex against representative samples; controlled ban and firewall listing. |
| Failure modes | Filter/log mismatch; wrong logpath; unreachable threshold; inactive jail; ineffective/shadowed ban action. |
| Example status | Suspect — illustrative F-01, F-02, F-04. |

Acceptance: required jails active; representative real-format event matches; threshold reachable in authorized bounded test; controlled ban increments jail count and creates an effective firewall block.

## Layer 5 — vsftpd service and FTP data channel

| Field | Contract |
|---|---|
| Promise | If FTP is approved, login and data are protected; anonymous access disabled; local users jailed; failures logged in the format/path consumed by Fail2Ban; passive ports match Layer 1. |
| Enforcement | anonymous_enable=NO; TLS; force_local_logins_ssl=YES; force_local_data_ssl=YES; chroot policy; native log settings; explicit passive range. |
| Evidence | vsftpd.conf; service status; sample log line; regex test; authorized failed-login test; authorized passive transfer and negotiated port. |
| Failure modes | Cleartext; anonymous access; jail escape; unparseable logs; passive failure or broad firewall exposure. |
| Example status | Suspect — illustrative F-01/F-03; production need for FTP is an owner question. |

Acceptance: owner confirms FTP requirement; otherwise disable service/exposure. If enabled, verify anonymous/TLS/chroot policy, certificate, actual log format/path and jail match, passive range and firewall scope.

## Layer 6 — filesystem separation and path resolution

| Field | Contract |
|---|---|
| Promise | FTP storage cannot be served through the web root by symlink, alias, alternate root, bind mount, or other path bridge. Sensitive auth files are not web-readable. |
| Enforcement | Separate roots; ownership/mode policy; no cross-root symlink; review loaded nginx alias/root; controlled mount layout. |
| Evidence | realpath of roots/targets; symlink inventory; mount table; loaded nginx -T; directory and password-file metadata. |
| Failure modes | FTP files served over HTTPS; deny bypass; credentials exposed; unexpected mount bridge. |
| Example status | Unverified — load-bearing dependency for Layer 3 denial. |

Acceptance: roots resolve separately; every web-root symlink is resolved; no target enters FTP storage; loaded aliases/roots and mounts do not bridge roots; sensitive files have approved metadata. **Gate:** Layer 3 /ftp/ denial cannot be Verified while these checks are Suspect or Unverified.

## Layer 7 — observability, retention, and human response

| Field | Contract |
|---|---|
| Promise | Relevant failures in Layers 1–6 remain detectable through log rotation and reach a named human within the agreed response window. |
| Enforcement | Log generation/rotation/retention; Fail2Ban health; alert rules/destinations; ownership and response expectations. |
| Evidence | logrotate config; journald retention; log samples; alert rules/routes; synthetic delivery record; on-call ownership. |
| Failure modes | Rotation breaks readers; alert never fires; no recipient; no owner; 401/403 or ban spikes invisible. |
| Example status | Suspect — illustrative F-07; no live alert delivery is asserted. |

Acceptance: relevant logs retained; rotation does not break readers; ban-spike and 401/403 alerts defined; synthetic event reaches named recipient; response and escalation documented.

## Adjacent-layer contract matrix

| Contract | Producer promise → consumer expectation | Required evidence | Example state |
|---|---|---|---|
| 1→2 | Firewall reachability → intended nginx listener | Firewall rules + listener/handshake | Unverified pending runtime check |
| 2→3 | TLS termination → correct routing context | Loaded config + response test | Suspect |
| 3→4 | nginx failure logs → parseable jail events | Log sample + regex + jail status | Suspect (F-02) |
| 4→1 | Fail2Ban ban → effective firewall block | Controlled ban + ordered rules | Suspect (F-04) |
| 4→5 | Jail filter ← vsftpd log format/path | Config + sample + regex result | Suspect (F-01) |
| 5→1 | Passive range → source-scoped firewall allow | Config + negotiated port + rules | Suspect (F-03) |
| 5→6 | FTP storage → separated filesystem | realpath, mounts, symlink inventory | Unverified (F-06) |
| 6→3 | Path isolation → nginx denial cannot be bypassed | aliases/roots + path resolution | Unverified (F-06) |
| 7→all | Event generation → human response | Synthetic event + delivery record | Suspect (F-07) |

## Illustrative finding index

F-01 log format/filter mismatch (4→5, High); F-02 nginx limit events may not reach jail threshold (3→4, Medium); F-03 passive range/firewall mismatch (5→1, High); F-04 ban enforcement/order unproven (4→1, Medium); F-05 HSTS absent (Layer 2, Medium); F-06 possible filesystem path bridge (6→3, conditional); F-07 alert delivery unproven (Layer 7, Medium).

These are examples, not live-host findings. A real cycle requires dated audit artifacts.

## Layer sign-off

| Layer | Status | Evidence bundle / refs | Auditor | Date |
|---|---|---|---|---|
| 1 — edge firewall |  |  |  |  |
| 2 — nginx TLS |  |  |  |  |
| 3 — nginx routing |  |  |  |  |
| 4 — Fail2Ban |  |  |  |  |
| 5 — vsftpd |  |  |  |  |
| 6 — filesystem |  |  |  |  |
| 7 — observability |  |  |  |  |

A passing configuration inspection does not prove runtime behavior. Dynamic proof is separate.
