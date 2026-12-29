#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Read-only firewalld evidence audit. Never changes firewall state.
set -euo pipefail

insufficient() { printf 'INSUFFICIENT_EVIDENCE: %s\n' "$*" >&2; exit 2; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }

command -v firewall-cmd >/dev/null 2>&1 || insufficient "firewall-cmd is unavailable"
command -v systemctl >/dev/null 2>&1 || insufficient "systemctl is unavailable"

if ! systemctl is-active --quiet firewalld; then
    insufficient "firewalld is not active; alternative nftables/iptables policy is outside this audit"
fi
state=$(firewall-cmd --state 2>/dev/null) || insufficient "firewall-cmd could not query daemon state"
[[ "$state" == "running" ]] || fail "firewalld reports state '$state'"

active_zones=$(firewall-cmd --get-active-zones 2>/dev/null) || insufficient "cannot enumerate active zones"
[[ -n "$active_zones" ]] || insufficient "firewalld has no active zone/interface/source evidence"

zone_count=0
while IFS= read -r zone; do
    [[ -n "$zone" ]] || continue
    [[ "$zone" != *[[:space:]]* ]] || continue
    zone_count=$((zone_count + 1))
    details=$(firewall-cmd --zone="$zone" --list-all 2>/dev/null) || insufficient "cannot inspect active zone '$zone'"
    printf '%s\n' "$details" | awk -v zone="$zone" 'NR == 1 {exit ($1 == zone ? 0 : 1)}' || insufficient "unexpected response for zone '$zone'"
    printf '%s\n' "$details" | sed -n '1,12p'
done < <(printf '%s\n' "$active_zones" | awk 'NF && $1 !~ /^interfaces:|^sources:|^services:|^ports:|^protocols:|^forward:/ {print $1}')

[[ "$zone_count" -gt 0 ]] || insufficient "could not identify active zone names"
printf 'PASS: firewalld is running and %s active zone(s) were queried. Rule effectiveness and network reachability are NOT established by this audit.\n' "$zone_count"
