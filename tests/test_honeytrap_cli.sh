#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
CLI="$ROOT/bin/stackalign"
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
help=$(bash "$CLI" help honeytrap)
grep -q 'install' <<<"$help"
grep -q 'disabled' <<<"$help"
guidance=$(bash "$CLI" honeytrap credentials)
grep -q 'Automatic IP banning is DISABLED by default' <<<"$guidance"

export MOCK_SYSTEM=1 SA_ROOT="$ROOT"
export TRAP_DIR="$TMP/etc/stackalign/traps" TRAP_FILE="$TMP/etc/stackalign/traps/root_ssh_backup.key"
export TRIGGER_SCRIPT="$TMP/usr/local/sbin/stackalign-honeytrap-trigger.sh"
export AUDIT_RULE_DEST="$TMP/etc/audit/rules.d/stackalign-honeytrap.rules"
export AUDIT_PLUGIN_DEST="$TMP/etc/audit/plugins.d/stackalign-honeytrap.conf"
export FAIL2BAN_FILTER_DEST="$TMP/etc/fail2ban/filter.d/stackalign-honeytrap.conf"
export FAIL2BAN_JAIL_DEST="$TMP/etc/fail2ban/jail.d/stackalign-honeytrap.conf"
export HONEYTRAP_X11_DIR="$TMP/missing-x11" HONEYTRAP_MODELS_DIR="$TMP/missing-models" HONEYTRAP_UPLOADS_DIR="$TMP/missing-uploads" HONEYTRAP_SENSES_DIR="$TMP/missing-senses"
plan=$(bash "$CLI" honeytrap install)
grep -q 'plan only' <<<"$plan"
[[ ! -e "$TRAP_FILE" ]]
bash "$CLI" honeytrap install --apply >/dev/null
[[ -f "$TRAP_FILE" ]]
if bash "$CLI" honeytrap remove >/dev/null 2>&1; then echo "FAIL: CLI removal not blocked" >&2; exit 1; fi
[[ -f "$TRAP_FILE" ]]
echo "Honey Trap CLI staging tests: PASS"
