#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Conditional, read-only FCIM deployment watcher for NGINX-backed vhosts/microVMs.
set -uo pipefail

MARKER=${SA_FCIM_WATCH_MARKER:-/etc/stackalign/fcim-watch.enabled}
STATE_DIR=${SA_FCIM_WATCH_STATE_DIR:-/run}
STATE_FILE="$STATE_DIR/stackalign-fcim-watch.state"
TAG="stackalign-fcim-watch"

# The vhost/microVM provisioner (or operator) creates this marker only when
# that workload is NGINX-backed and FCIM is intended to be active.
[[ -e "$MARKER" ]] || exit 0

log_transition() {
    local state="$1"
    local message="$2"
    local previous=""
    [[ -r "$STATE_FILE" ]] && previous="$(cat "$STATE_FILE" 2>/dev/null || true)"
    if [[ "$state" != "$previous" ]]; then
        local priority="daemon.warning"
        [[ "$state" == "healthy" ]] && priority="daemon.info"
        logger -t "$TAG" -p "$priority" -- "$message"
        local notifier="${SA_FCIM_NOTIFY_BIN:-/usr/local/libexec/stackalign-fcim-notify.sh}"
        if [[ -x "$notifier" ]]; then
            if "$notifier" "$state" "$message"; then
                printf '%s\n' "$state" > "$STATE_FILE"
            else
                logger -t "$TAG" -p daemon.err -- "ALERT: notification delivery failed; will retry on the next cron run."
            fi
        else
            logger -t "$TAG" -p daemon.err -- "ALERT: notification helper is missing or not executable: $notifier"
        fi
    fi
}

NGINX_BIN="$(command -v nginx 2>/dev/null || true)"
if [[ -z "$NGINX_BIN" ]]; then
    log_transition "nginx-missing" "ALERT: FCIM watch is enabled but nginx is not installed."
    exit 0
fi

if ! "$NGINX_BIN" -t >/dev/null 2>&1; then
    log_transition "nginx-config-invalid" "ALERT: NGINX configuration validation failed; FCIM status is unknown."
    exit 0
fi

CONFIG="$("$NGINX_BIN" -T 2>&1)" || {
    log_transition "nginx-dump-failed" "ALERT: nginx -T failed; FCIM status is unknown."
    exit 0
}

if ! grep -Eiq '^[[:space:]]*load_module[[:space:]].*fcim.*;' <<<"$CONFIG"; then
    log_transition "fcim-module-not-loaded" "ALERT: NGINX is valid, but no FCIM load_module directive was found."
    exit 0
fi

if ! grep -Eiq '^[[:space:]]*fcim_log[[:space:]]+on[[:space:]]*;' <<<"$CONFIG"; then
    log_transition "fcim-logging-disabled" "ALERT: FCIM module is loaded, but fcim_log is not enabled in the effective configuration."
    exit 0
fi

log_transition "healthy" "OK: NGINX configuration is valid; FCIM module is loaded and fcim_log is enabled."
exit 0
