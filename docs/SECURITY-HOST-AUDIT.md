# Read-only host security audits

Copyright (c) 2026 Lewis James Seals Jr.  
SPDX-License-Identifier: MIT

This increment adds three opt-in, read-only evidence collectors for EL-family hosts:

- `security/audit-firewall.sh` checks that firewalld is active, reports active zones, and captures each zone's reported configuration.
- `security/validate-ssh.sh` runs `sshd -t` and checks effective settings for the root login context with `sshd -T -C`.
- `security/audit-auditd.sh` checks auditd service state, kernel audit state, loaded rules, and the presence of persistent rule lines.

## Run modes

Repository checks remain non-host checks:

```bash
make security
make lint
make test
```

The current-host audit is separate and explicitly invoked:

```bash
sudo make security-host-audit
```

No audit script starts, stops, enables, disables, reloads, or reconfigures a service. There is no `--apply` mode in this increment.

## Result contract

- `0 PASS`: the limited checks described by that script passed.
- `1 FAIL`: an observed condition violated the narrow policy checked by the script.
- `2 INSUFFICIENT_EVIDENCE`: a required command, query, or evidence source was unavailable or could not be interpreted.

## Evidence boundaries

These scripts are evidence collectors, not a complete CIS benchmark or firewall/SSH/auditd compliance engine.

- The firewall audit does not prove that packet filtering is effective, that every interface is assigned as intended, or that runtime and permanent configurations match. It deliberately does not infer that an empty firewalld service list means an open firewall. Hosts using nftables or another firewall manager require a separate profile.
- The SSH audit evaluates one explicit connection context: user root, localhost, loopback address. It does not exhaustively evaluate every `Match` block, account, address, forwarding option, cryptographic algorithm, or remote reachability condition.
- The auditd audit proves only service/kernel state and non-empty loaded/persistent rule evidence. It does not establish rule completeness, immutability, event delivery, log retention, or tamper resistance.

The scripts are intended for controlled EL9/EL10 test environments. Passing them does not establish production readiness. Never run experimental StackAlign workflows on production hosts.

## Native Instruments note

The Native Access CVE remediation is independent of StackAlign. Prefer the vendor-fixed Native Access release (3.24 or later, subject to current vendor guidance). Do not re-sign the vendor application. Disabling a privileged helper is an operationally disruptive workaround and must not be described as vendor-validated unless the current vendor/security advisory explicitly documents it.
