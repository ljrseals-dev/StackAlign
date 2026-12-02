#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# lib/update_transaction.sh -- CANDIDATE transactional update with RPM rollback.
#
# NOT sourced by the CLI or by lib/update.sh. lib/update.sh stays blocked until
# disposable-VM acceptance is evidenced and reviewed. Source this file only from
# an EL9 acceptance run, then call sa_update_transaction_apply.
#
# Needs (provided by other libs): log, sa_history_snapshot <path> [slug],
#   sa_cache_get <nevra>, sa_service_reload_safe <service> <snapshot-id>.
#
# Exit codes:
#   0   updated (or already at target)
#   1   nothing changed, or update failed and rollback was verified
#   2   apply is BLOCKED (fail-closed gate, see below)
#   99  rollback failed or could not be verified: manual repair needed
#
# FAIL-CLOSED GATE: real-host DNF transactions and RPM rollback are NOT
# VERIFIED. sa_update_transaction_apply refuses to touch the system unless
#   SA_UPDATE_APPLY_ACCEPTED=el9-acceptance-passed
# is set. Only set it on a disposable AlmaLinux/Rocky 9 host while running the
# acceptance tests. Do not export it from profiles, CI defaults, or the CLI.

_sa_update_gate_open() {
    [ "${SA_UPDATE_APPLY_ACCEPTED:-}" = "el9-acceptance-passed" ]
}

_sa_update_valid_name() {
    local re='^[A-Za-z0-9][A-Za-z0-9._+:-]*$'
    [[ "${1:-}" =~ $re ]]
}

_sa_update_valid_path() {
    local re='^/[A-Za-z0-9._/+-]*$'
    [[ "${1:-}" =~ $re ]]
}

# Usage: sa_update_transaction_apply <package> <target_nevra> <service> [snapshot_path]
sa_update_transaction_apply() {
    if ! _sa_update_gate_open; then
        echo "update: transaction BLOCKED — set SA_UPDATE_APPLY_ACCEPTED only during EL9 acceptance; no changes made" >&2
        return 2
    fi
    _sa_update_transaction "$@"
}

_sa_update_transaction() {
    local pkg="${1:-}" target="${2:-}" svc="${3:-}" spath="${4:-}"
    local old old_rpm new_rpm expected now snap

    _sa_update_valid_name "$pkg"    || { log "update: invalid package name"; return 1; }
    _sa_update_valid_name "$target" || { log "update: invalid target nevra"; return 1; }
    _sa_update_valid_name "$svc"    || { log "update: invalid service name"; return 1; }
    [ -n "$spath" ] || spath="/etc/$pkg"
    _sa_update_valid_path "$spath"  || { log "update: invalid snapshot path"; return 1; }
    [ -e "$spath" ] || { log "update: snapshot path $spath not found; pass it as the 4th argument"; return 1; }

    old="$(rpm -q --qf '%{NEVRA}' "$pkg")" || { log "update: $pkg not installed"; return 1; }

    # Everything the rollback needs is fetched BEFORE any change is made.
    old_rpm="$(sa_cache_get "$old")" || { log "update: cannot cache rollback package $old"; return 1; }
    new_rpm="$(sa_cache_get "$target")" || { log "update: cannot fetch $target"; return 1; }
    expected="$(rpm -qp --qf '%{NEVRA}' "$new_rpm")" || { log "update: cannot read NEVRA of $new_rpm"; return 1; }

    if [ "$old" = "$expected" ]; then
        log "update: $pkg already at $expected"
        return 0
    fi

    snap="$(sa_history_snapshot "$spath" "pre-update-$pkg")" || { log "update: snapshot failed"; return 1; }
    [ -n "$snap" ] || { log "update: empty snapshot id"; return 1; }

    log "update: $pkg $old -> $expected (snapshot $snap of $spath)"

    if dnf -y install "$new_rpm" &&
       now="$(rpm -q --qf '%{NEVRA}' "$pkg")" && [ "$now" = "$expected" ] &&
       sa_service_reload_safe "$svc" "$snap"; then
        log "update: $pkg -> $expected ok"
        return 0
    fi

    log "update: failed, rolling back to $old"

    if dnf -y downgrade "$old_rpm" &&
       now="$(rpm -q --qf '%{NEVRA}' "$pkg")" && [ "$now" = "$old" ] &&
       sa_service_reload_safe "$svc" "$snap"; then
        log "update: rolled back to $old (verified)"
        return 1
    fi

    log "update: ROLLBACK FAILED or unverified, manual repair needed ($old)"
    return 99
}
