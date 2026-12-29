#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
export MOCK_SYSTEM=1 SA_ROOT="$ROOT"
TRAP_DIR="$TMP/etc/stackalign/traps"; TRAP_FILE="$TMP/etc/stackalign/traps/root_ssh_backup.key"
export TRIGGER_SCRIPT="$TMP/usr/local/sbin/stackalign-honeytrap-trigger.sh"
export AUDIT_RULE_DEST="$TMP/etc/audit/rules.d/stackalign-honeytrap.rules"
export AUDIT_PLUGIN_DEST="$TMP/etc/audit/plugins.d/stackalign-honeytrap.conf"
export FAIL2BAN_FILTER_DEST="$TMP/etc/fail2ban/filter.d/stackalign-honeytrap.conf"
export FAIL2BAN_JAIL_DEST="$TMP/etc/fail2ban/jail.d/stackalign-honeytrap.conf"
source "$ROOT/lib/honeytrap.sh"
_honeytrap_root_chain_safe "/"
if _honeytrap_root_chain_safe "/tmp" >/dev/null 2>&1; then echo "FAIL: group/world-writable ancestor accepted" >&2; exit 1; fi

install_honeytrap
[[ -f "$TRAP_FILE" && -f "$TRIGGER_SCRIPT" && -f "$AUDIT_RULE_DEST" && -f "$AUDIT_PLUGIN_DEST" ]]
[[ -f "$FAIL2BAN_FILTER_DEST" && -f "$FAIL2BAN_JAIL_DEST" ]]
grep -q 'NOT A PRIVATE KEY' "$TRAP_FILE"
grep -q '^enabled = false$' "$FAIL2BAN_JAIL_DEST"
[[ $(stat -c %a "$TRAP_FILE") == 400 ]]
[[ $(stat -c %a "$TRIGGER_SCRIPT") == 700 ]]
status_honeytrap
! grep -Eq 'systemctl|augenrules|fail2ban-client' "$ROOT/lib/honeytrap.sh"

# Existing non-identical decoys are never overwritten.
mkdir -p "$TMP/other/traps"
printf 'operator-owned file\n' > "$TMP/other/traps/decoy"
TRAP_DIR="$TMP/other/traps"; TRAP_FILE="$TMP/other/traps/decoy"
if install_honeytrap >/dev/null 2>&1; then echo "FAIL: existing decoy overwritten" >&2; exit 1; fi
grep -q 'operator-owned file' "$TRAP_FILE"

# Symlinked parent paths fail before staging outside the intended tree.
mkdir -p "$TMP/outside"
ln -s "$TMP/outside" "$TMP/linked"
TRAP_DIR="$TMP/linked/traps"; TRAP_FILE="$TMP/linked/traps/root_ssh_backup.key"
if install_honeytrap >/dev/null 2>&1; then echo "FAIL: symlinked trap parent accepted" >&2; exit 1; fi
[[ -z "$(find "$TMP/outside" -mindepth 1 -print -quit)" ]]

# Automated removal is deliberately unavailable and has no side effects.
export TRAP_DIR="$TMP/etc/stackalign/traps" TRAP_FILE="$TMP/etc/stackalign/traps/root_ssh_backup.key"
if uninstall_honeytrap >/dev/null 2>&1; then echo "FAIL: automated removal unexpectedly succeeded" >&2; exit 1; fi
[[ -f "$TRAP_FILE" ]]
echo "Honey Trap staged install safety tests: PASS"
