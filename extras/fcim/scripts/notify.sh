#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Email/SMS transport for FCIM watcher state transitions.
set -uo pipefail

CONFIG=${SA_FCIM_ALERT_CONFIG:-/etc/stackalign/fcim-alerts.conf}
TWILIO_ENV=${SA_FCIM_TWILIO_ENV:-/etc/stackalign/fcim-twilio.env}
SUBJECT_PREFIX="[StackAlign FCIM]"
EMAIL=""
PHONE=""

if [[ -r "$CONFIG" ]]; then
    while IFS='=' read -r key value; do
        case "$key" in
            EMAIL) EMAIL="$value" ;;
            PHONE) PHONE="$value" ;;
        esac
    done < "$CONFIG"
fi

STATE="${1:-alert}"
MESSAGE="${2:-FCIM watcher state changed.}"
HOST="$(hostname -f 2>/dev/null || hostname)"
BODY="$SUBJECT_PREFIX on $HOST: $STATE — $MESSAGE"
FAILED=0
SENT=0

if [[ -n "$EMAIL" ]]; then
    MAIL_BIN="$(command -v mailx 2>/dev/null || command -v mail 2>/dev/null || true)"
    if [[ -n "$MAIL_BIN" ]]; then
        if printf '%s\n' "$BODY" | "$MAIL_BIN" -s "$SUBJECT_PREFIX $STATE" "$EMAIL"; then
            SENT=$((SENT + 1))
        else
            logger -t stackalign-fcim-alert -p daemon.err -- "Email delivery failed for configured FCIM recipient."
            FAILED=1
        fi
    else
        logger -t stackalign-fcim-alert -p daemon.err -- "Email recipient configured but mailx/mail is unavailable."
        FAILED=1
    fi
fi

if [[ -n "$PHONE" ]]; then
    if [[ ! -r "$TWILIO_ENV" ]]; then
        logger -t stackalign-fcim-alert -p daemon.err -- "SMS recipient configured but Twilio credentials file is missing."
        FAILED=1
    elif ! command -v curl >/dev/null 2>&1; then
        logger -t stackalign-fcim-alert -p daemon.err -- "SMS recipient configured but curl is unavailable."
        FAILED=1
    elif [[ "$(stat -c '%u' "$TWILIO_ENV" 2>/dev/null || echo 99999)" != "0" ]] || (( (8#$(stat -c '%a' "$TWILIO_ENV" 2>/dev/null || echo 777) & 077) != 0 )); then
        logger -t stackalign-fcim-alert -p daemon.err -- "Twilio credentials file must be root-owned and inaccessible to group/other."
        FAILED=1
    else
        # This root-owned, mode-0600 file contains only provider credentials.
        # shellcheck disable=SC1090
        source "$TWILIO_ENV"
        if [[ -z "${SA_FCIM_TWILIO_ACCOUNT_SID:-}" || -z "${SA_FCIM_TWILIO_AUTH_TOKEN:-}" || -z "${SA_FCIM_TWILIO_FROM:-}" ]]; then
            logger -t stackalign-fcim-alert -p daemon.err -- "Twilio credentials are incomplete; SMS was not sent."
            FAILED=1
        else
            CURL_AUTH_CONFIG="$(mktemp)"
            chmod 600 "$CURL_AUTH_CONFIG"
            printf 'user = "%s:%s"\n' "$SA_FCIM_TWILIO_ACCOUNT_SID" "$SA_FCIM_TWILIO_AUTH_TOKEN" > "$CURL_AUTH_CONFIG"
            if curl --config "$CURL_AUTH_CONFIG" --silent --show-error --fail --max-time 20 \
                --data-urlencode "To=$PHONE" \
                --data-urlencode "From=$SA_FCIM_TWILIO_FROM" \
                --data-urlencode "Body=$BODY" \
                "https://api.twilio.com/2010-04-01/Accounts/$SA_FCIM_TWILIO_ACCOUNT_SID/Messages.json" \
                >/dev/null; then
                SENT=$((SENT + 1))
            else
                logger -t stackalign-fcim-alert -p daemon.err -- "SMS delivery failed through configured Twilio account."
                FAILED=1
            fi
            rm -f "$CURL_AUTH_CONFIG"
        fi
    fi
fi

if [[ -z "$EMAIL" && -z "$PHONE" ]]; then
    logger -t stackalign-fcim-alert -p daemon.warning -- "No FCIM email or phone recipient configured; event was not sent externally."
    exit 1
fi

(( FAILED == 0 && SENT > 0 )) && exit 0
exit 1
