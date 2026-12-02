#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr. (@ljrseals-dev)
# Repository: https://github.com/ljrseals-dev/StackAlign
# Shared logging and trusted command execution boundary.
. "$(dirname "${BASH_SOURCE[0]}")/exec.sh"

# Emit an alert through the shared preference/transport policy. A missing
# notifier never suppresses the local diagnostic.
sa_alert_emit() {
    local severity="${1:-warning}" category="${2:-system}" message="${3:-StackAlign alert.}"
    local notifier="${SA_ALERT_NOTIFY_BIN:-/usr/local/libexec/stackalign-notify.sh}"
    if [[ -x "$notifier" ]]; then
        "$notifier" "$severity" "$category" "$message"
    else
        printf '[%s] ALERT [%s/%s] %s (external notifier unavailable)\n' \
            "$(/usr/bin/date +%T)" "$severity" "$category" "$message" >&2
    fi
}

if ! declare -F log >/dev/null 2>&1; then
    log() {
        local message="$*"
        printf '[%s] %s\n' "$(/usr/bin/date +%T)" "$message" >&2
        case "$message" in
            ALERT:*|CRITICAL:*) sa_alert_emit critical system "$message" || printf '[%s] external alert delivery failed\n' "$(/usr/bin/date +%T)" >&2 ;;
            ERROR:*) sa_alert_emit error system "$message" || printf '[%s] external alert delivery failed\n' "$(/usr/bin/date +%T)" >&2 ;;
            WARNING:*) sa_alert_emit warning system "$message" || printf '[%s] external alert delivery failed\n' "$(/usr/bin/date +%T)" >&2 ;;
        esac
    }
fi
