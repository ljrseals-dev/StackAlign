# Local SQLite state engine

Copyright (c) 2026 Lewis James Seals Jr.  
SPDX-License-Identifier: MIT

The state engine is an optional local task ledger. It is not a remote database, job scheduler, or autonomous executor.

## Storage and safety

- Default database: `/var/lib/stackalign/state.db`.
- Root execution is pinned to that exact database path; a preserved environment variable cannot redirect a privileged CLI to another file.
- The database file must be owned by the current user and mode `0600` or `0400`.
- Every parent directory is checked for symlinks, unexpected ownership, and group/world write access. Root-owned sticky shared ancestors such as `/tmp` are permitted.
- A custom `SA_STATE_DB` path is intended for unprivileged testing or user-scoped use; do not pass a custom database path to a privileged invocation.
- The parent directory must already exist and be safely owned/configured before initialization. For the default system path, create it from a local console with `sudo install -d -o root -g root -m 0700 /var/lib/stackalign`.
- Because the default database is root-owned and mode 0600, run default-path status/task operations with `sudo`. Unprivileged use requires a separate custom `SA_STATE_DB` path in a directory owned by that user; never pass a custom path to a privileged invocation.
- SQLite transactions use `BEGIN IMMEDIATE` and a bounded busy timeout. Task creation and state transitions write their event record in the same transaction.
- Task descriptions and event details are treated as data, bounded in length, stripped of control characters, and SQL-quoted. The task type and transition graph are allowlisted.

## Commands

```bash
stackalign state init                 # plan only
sudo stackalign state init --apply    # create schema and database
sudo stackalign state status
sudo stackalign state task create health_check "Inspect web server" --apply
sudo stackalign state task list
sudo stackalign state task start <uuid> "Started by operator" --apply
sudo stackalign state task complete <uuid> "Checks passed" --apply
sudo stackalign state task fail <uuid> "Check failed" --apply
```

Allowed task types: `health_check`, `website_deploy`, `database_backup`, `website_migration`.

Allowed transitions: `pending -> running -> succeeded|failed`. Terminal tasks cannot restart. No task record causes a shell command, package action, service action, or model-generated instruction to execute.

## Dependencies and validation

Install the distribution's SQLite CLI package (`sqlite3` on Debian/Ubuntu; `sqlite` on EL-family systems). CI runs fixture tests only. No live task scheduler or production automation acceptance is claimed.
