# Database discovery and WordPress static inventory

Copyright (c) 2026 Lewis James Seals Jr.  
SPDX-License-Identifier: MIT

This feature is read-only and deliberately separates configured values from verified connectivity.

## Commands

```bash
stackalign db discover
stackalign db applications --root /var/www/example --wordpress /var/www/example/wp-config.php
stackalign db doctor --root /var/www/example --wordpress /var/www/example/wp-config.php
```

- `db discover` issues one read-only SQL `SELECT` using the protected MySQL defaults file. It reports engine, distribution, version, configured port/socket, and configured bind address.
- `db applications` parses only static, single-line literal WordPress `DB_NAME` and `DB_HOST` definitions beneath the approved root. It never sources or executes PHP.
- `DB_USER` is reported only as PRESENT/UNKNOWN. Passwords, usernames, tokens, and secret-bearing lines are never emitted.
- Files are opened through a pinned descriptor, limited to 256 KiB, rejected if binary, symlinked, non-canonical, or changed during inspection.
- `db doctor` compares static app settings with server metadata and reports only `POSSIBLE_MATCH`, `MISMATCH_CANDIDATE`, or `UNKNOWN`.

## Evidence boundaries

The database query does not prove which TCP listener is active. The WordPress parser does not resolve PHP variables, includes, environment references, or runtime overrides. Even a possible match is not proof that WordPress can connect. The following remain UNKNOWN by design:

- actual listener and socket reachability;
- effective runtime PHP configuration;
- live application-to-database connection;
- database existence for the configured application name.

No database writes, service restarts, network scans, DNS lookups, or PHP execution are performed.
