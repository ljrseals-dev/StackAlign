#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Conditional, read-only FCIM deployment watcher for NGINX-backed vhosts/microVMs.
set -uo pipefail
MARKER=${SA_FCIM_WATCH_MARKER:-/etc/stackalign/fcim-watch.enabled}
STATE_DIR=${SA_FCIM_WATCH_STATE_DIR:-/run}
STATE_FILE="$STATE_DIR/stackalign-fcim-watch.state"
TAG="stackalign-fcim-watch"
[[ -f "$MARKER" && ! -L "$MARKER" ]] || exit 0
log_transition() {
    local state="$1" message="$2" previous="" severity=warning state_tmp=""
    [[ -f "$STATE_FILE" && ! -L "$STATE_FILE" && -r "$STATE_FILE" ]] && IFS= read -r -n 128 previous < "$STATE_FILE" || true
    if [[ "$state" != "$previous" ]]; then
        [[ "$state" == healthy ]] && severity=info
        logger -t "$TAG" -p "$([[ "$severity" == info ]] && echo daemon.info || echo daemon.warning)" -- "$message"
        local notifier="${SA_ALERT_NOTIFY_BIN:-/usr/local/libexec/stackalign-notify.sh}"
        if [[ -x "$notifier" ]]; then
            if "$notifier" "$severity" fcim "$state: $message"; then
                if mkdir -p "$STATE_DIR" 2>/dev/null && [[ -d "$STATE_DIR" && ! -L "$STATE_DIR" ]]; then
                    state_tmp=$(mktemp "$STATE_DIR/.stackalign-fcim-state.XXXXXX" 2>/dev/null || true)
                    if [[ -n "$state_tmp" ]]; then
                        chmod 0600 "$state_tmp"
                        if printf '%s\n' "$state" > "$state_tmp" && mv -f "$state_tmp" "$STATE_FILE"; then
                            :
                        else
                            rm -f "$state_tmp"
                            logger -t "$TAG" -p daemon.err -- "ALERT: unable to persist watcher state; transition may be reported again."
                        fi
                    else
                        logger -t "$TAG" -p daemon.err -- "ALERT: unable to create watcher state file; transition may be reported again."
                    fi
                else
                    logger -t "$TAG" -p daemon.err -- "ALERT: watcher state directory is unavailable or unsafe."
                fi
            else
                logger -t "$TAG" -p daemon.err -- "ALERT: notification delivery failed; will retry on the next cron run."
            fi
        else
            logger -t "$TAG" -p daemon.err -- "ALERT: shared notification helper is missing or not executable: $notifier"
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
CONFIG="$("$NGINX_BIN" -T 2>&1 | head -c 4194305)" || {
    log_transition "nginx-dump-failed" "ALERT: nginx -T failed or exceeded the 4 MiB inspection bound; FCIM status is unknown."
    exit 0
}
if (( ${#CONFIG} > 4194304 )); then
    log_transition "nginx-dump-too-large" "ALERT: nginx -T output exceeded the 4 MiB inspection bound; FCIM status is unknown."
    exit 0
fi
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
