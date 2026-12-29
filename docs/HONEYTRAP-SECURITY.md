# Honey Trap staging and safety boundary

Copyright (c) 2026 Lewis James Seals Jr.  
SPDX-License-Identifier: MIT

Honey Trap is currently a **staging-only** feature. StackAlign can create a synthetic decoy marker and stage auditd/Fail2Ban configuration, but it does not load rules, enable services, restart daemons, or remove installed files.

## Commands

```bash
stackalign honeytrap install             # plan only
sudo stackalign honeytrap install --apply # stage files only
stackalign honeytrap status
stackalign honeytrap credentials
```

`honeytrap activate` and `honeytrap remove` are blocked. A separate work order must add verified backups, rollback, auditd rule validation, Fail2Ban configuration validation, console recovery, and EL9/EL10 disposable-host acceptance before activation or removal is exposed.

## Default enforcement

- Fail2Ban jail is `enabled = false`.
- Both trigger scripts default `HONEYTRAP_AUTO_BAN=0`.
- Event-to-socket association is best-effort and logged as a peer candidate, not proof of the original client.
- The desktop trigger may observe an outbound connection belonging to a proxy or internal service. It is not proof of the originating HTTP client.
- No ban event is emitted by default. Both the trigger override and jail configuration require explicit operator changes to enable enforcement.
- The decoy is a synthetic marker, never a real private key or password.

## File safety

- Privileged destination paths are pinned to StackAlign's standard system locations; environment overrides are accepted only in isolated `MOCK_SYSTEM=1` tests.
- Every existing destination ancestor must be canonical, non-symlinked, root-owned, and not group/world writable.
- Writes use same-directory temporary files and atomic rename.
- Existing non-identical files are never overwritten.
- Automated removal is unavailable; do not delete staged files without separately reviewing their contents and backups.

## Evidence boundary

Staged files do not prove that auditd has loaded rules, that the plugin is running, that Fail2Ban is active, or that bans work correctly. `status` reports staged file presence only. No service state or live enforcement is claimed.
