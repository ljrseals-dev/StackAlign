#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Read-only auditd runtime and persistent-rule evidence audit.
set -euo pipefail

insufficient() { printf 'INSUFFICIENT_EVIDENCE: %s\n' "$*" >&2; exit 2; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }

command -v systemctl >/dev/null 2>&1 || insufficient "systemctl is unavailable"
command -v auditctl >/dev/null 2>&1 || insufficient "auditctl is unavailable"
systemctl is-enabled --quiet auditd || fail "auditd is not enabled"
systemctl is-active --quiet auditd || fail "auditd is not active"

status=$(auditctl -s 2>/dev/null) || insufficient "cannot read kernel audit status"
enabled=$(awk '$1 == "enabled" {print $2}' <<<"$status")
[[ -n "$enabled" ]] || insufficient "kernel audit enabled state is missing"
[[ "$enabled" == "1" || "$enabled" == "2" ]] || fail "kernel audit is disabled (enabled=$enabled)"

loaded=$(auditctl -l 2>/dev/null) || insufficient "cannot list loaded audit rules"
[[ -n "$loaded" && "$loaded" != "No rules" ]] || fail "no loaded audit rules were reported"

rules_dir=${AUDIT_RULES_DIR:-/etc/audit/rules.d}
rules_file=${AUDIT_RULES_FILE:-/etc/audit/audit.rules}
persistent_count=0
for file in "$rules_dir"/*.rules "$rules_file"; do
    [[ -f "$file" && -r "$file" ]] || continue
    count=$(awk '!/^[[:space:]]*(#|$)/ {count++} END {print count+0}' "$file")
    persistent_count=$((persistent_count + count))
done
[[ "$persistent_count" -gt 0 ]] || insufficient "no readable persistent audit rules found"

printf 'PASS: auditd enabled and active; kernel audit enabled=%s; persistent_rule_lines=%s. Rule completeness is NOT assessed.\n' "$enabled" "$persistent_count"
