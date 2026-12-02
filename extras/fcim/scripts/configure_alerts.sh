#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Legacy FCIM CLI compatibility wrapper for the system-wide alert preferences.
set -euo pipefail

CONFIGURER=${SA_ALERT_CONFIGURE_BIN:-/usr/local/sbin/stackalign-alert-config}
LEGACY_CONFIG=${SA_FCIM_ALERT_CONFIG:-/etc/stackalign/fcim-alerts.conf}
GLOBAL_CONFIG=${SA_ALERT_CONFIG:-/etc/stackalign/alerts.conf}

if [[ -n "${SA_FCIM_NOTIFY_BIN:-}" && -z "${SA_ALERT_NOTIFY_BIN:-}" ]]; then
    export SA_ALERT_NOTIFY_BIN="$SA_FCIM_NOTIFY_BIN"
fi
if [[ ! -x "$CONFIGURER" ]]; then
    printf 'System-wide alert configurator not found or not executable: %s\n' "$CONFIGURER" >&2
    exit 1
fi

# Import legacy FCIM recipients once, only when the shared config does not exist
# and the old file is a private root-owned regular file.
declare -a MIGRATION_ARGS=()
if [[ ! -e "$GLOBAL_CONFIG" && -f "$LEGACY_CONFIG" && ! -L "$LEGACY_CONFIG" ]]; then
    legacy_mode=$(stat -c '%a' "$LEGACY_CONFIG" 2>/dev/null || echo invalid)
    legacy_size=$(stat -c '%s' "$LEGACY_CONFIG" 2>/dev/null || echo 999999)
    if [[ "$EUID" -eq 0 &&
          "$(stat -c '%u' "$LEGACY_CONFIG" 2>/dev/null || echo invalid)" == 0 &&
          "$legacy_mode" =~ ^[0-7]{3}$ ]] &&
       (( (8#$legacy_mode & 077) == 0 && (8#$legacy_mode & 0400) != 0 && legacy_size <= 2048 )); then
        legacy_email=''
        legacy_phone=''
        while IFS='=' read -r key value; do
            case "$key" in
                EMAIL) legacy_email=$value ;;
                PHONE) legacy_phone=$value ;;
            esac
        done < "$LEGACY_CONFIG"

        has_email_option=0
        has_phone_option=0
        for arg in "$@"; do
            case "$arg" in
                --email|--clear-email) has_email_option=1 ;;
                --phone|--clear-phone) has_phone_option=1 ;;
            esac
        done
        if (( has_email_option == 0 )) &&
           [[ "$legacy_email" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] &&
           (( ${#legacy_email} <= 254 )); then
            MIGRATION_ARGS+=(--email "$legacy_email")
        fi
        if (( has_phone_option == 0 )) &&
           [[ "$legacy_phone" =~ ^\+[1-9][0-9]{7,14}$ ]]; then
            MIGRATION_ARGS+=(--phone "$legacy_phone")
        fi
    else
        printf 'WARNING: legacy FCIM recipients were not imported because the old file is not private, root-owned, or within the 2 KiB limit.\n' >&2
    fi
fi

if (($# == 0)) && (( ${#MIGRATION_ARGS[@]} == 0 )); then
    exec "$CONFIGURER" --help
fi
exec "$CONFIGURER" "${MIGRATION_ARGS[@]}" "$@"
