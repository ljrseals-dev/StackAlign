#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Shared StackAlign notification dispatcher. Local syslog is always retained.
set -uo pipefail

CONFIG=${SA_ALERT_CONFIG:-/etc/stackalign/alerts.conf}
TWILIO_ENV=${SA_FCIM_TWILIO_ENV:-/etc/stackalign/fcim-twilio.env}
SEVERITY=${1:-warning}
CATEGORY=${2:-system}
MESSAGE=${3:-StackAlign alert.}
HOST=$(hostname -f 2>/dev/null || hostname)
TAG=stackalign-alert
EMAIL= PHONE= CHANNELS= MIN_SEVERITY=warning CATEGORIES=all QUIET_HOURS=none
FAILED=0 SENT=0

case "$SEVERITY" in
  critical|error|warning|info) ;;
  high) SEVERITY=error ;;
  medium|med) SEVERITY=warning ;;
  low) SEVERITY=info ;;
  *) SEVERITY=warning ;;
esac
declare -A CFG=()
if [[ -r "$CONFIG" ]]; then
  while IFS='=' read -r key value; do
    [[ "$key" =~ ^[A-Z_]+$ ]] || continue
    CFG["$key"]="$value"
  done < "$CONFIG"
fi
EMAIL=${CFG[EMAIL]:-}
PHONE=${CFG[PHONE]:-}
CHANNELS=${CFG[CHANNELS]:-email,sms}
MIN_SEVERITY=${CFG[MIN_SEVERITY]:-warning}
CATEGORIES=${CFG[CATEGORIES]:-all}
QUIET_HOURS=${CFG[QUIET_HOURS]:-none}

BODY="[StackAlign][$SEVERITY][$CATEGORY] $HOST: $MESSAGE"
logger -t "$TAG" -p "daemon.$([[ "$SEVERITY" == critical || "$SEVERITY" == error ]] && echo err || [[ "$SEVERITY" == warning ]] && echo warning || echo info)" -- "$BODY"
rank() { case "$1" in critical) echo 4;; error) echo 3;; warning) echo 2;; info) echo 1;; *) echo 0;; esac; }
if (( $(rank "$SEVERITY") < $(rank "$MIN_SEVERITY") )); then
  logger -t "$TAG" -p daemon.info -- "suppressed below configured severity threshold: $SEVERITY/$CATEGORY"
  exit 0
fi
if [[ "$CATEGORIES" != all ]]; then
  case ",$CATEGORIES," in *,"$CATEGORY",*) ;; *) logger -t "$TAG" -p daemon.info -- "suppressed by category preference: $CATEGORY"; exit 0;; esac
fi

DEDUP_FILE=""
DEDUP_SECONDS=${SA_ALERT_DEDUPE_SECONDS:-900}
if [[ ( -n "$EMAIL" || -n "$PHONE" ) && "$DEDUP_SECONDS" =~ ^[0-9]+$ ]] && command -v cksum >/dev/null 2>&1; then
  DEDUP_DIR=${SA_ALERT_STATE_DIR:-/run/stackalign-alerts}
  if mkdir -p "$DEDUP_DIR" 2>/dev/null; then
    chmod 0700 "$DEDUP_DIR" 2>/dev/null || true
    key=$(printf '%s' "$SEVERITY|$CATEGORY|$MESSAGE" | cksum | cut -d' ' -f1)
    DEDUP_FILE="$DEDUP_DIR/$key"
    now=$(date +%s)
    if [[ -r "$DEDUP_FILE" ]]; then
      last=$(cat "$DEDUP_FILE" 2>/dev/null || echo 0)
      if [[ "$last" =~ ^[0-9]+$ ]] && (( now - last < DEDUP_SECONDS )); then
        logger -t "$TAG" -p daemon.info -- "duplicate event suppressed by alert cooldown: $CATEGORY"
        exit 0
      fi
    fi
  fi
fi

# Critical events bypass quiet hours. Other severities defer external delivery.
if [[ "$QUIET_HOURS" =~ ^([0-2][0-9]):([0-5][0-9])-([0-2][0-9]):([0-5][0-9])$ ]] && [[ "$SEVERITY" != critical ]]; then
  now=$(date +%H%M); start=${BASH_REMATCH[1]}${BASH_REMATCH[2]}; end=${BASH_REMATCH[3]}${BASH_REMATCH[4]}
  now=$((10#$now)); start=$((10#$start)); end=$((10#$end))
  if (( start <= end )); then
    if (( now >= start && now < end )); then exit 0; fi
  else
    if (( now >= start || now < end )); then exit 0; fi
  fi
fi

if [[ ",$CHANNELS," == *,email,* && -n "$EMAIL" ]]; then
  mail_bin=$(command -v mailx 2>/dev/null || command -v mail 2>/dev/null || true)
  if [[ -n "$mail_bin" ]] && printf '%s\n' "$BODY" | "$mail_bin" -s "[StackAlign][$SEVERITY][$CATEGORY]" "$EMAIL"; then
    SENT=$((SENT + 1))
  else
    logger -t "$TAG" -p daemon.err -- "email delivery failed or mail transport unavailable"
    FAILED=1
  fi
fi

if [[ ",$CHANNELS," == *,sms,* && -n "$PHONE" ]]; then
  if [[ ! -r "$TWILIO_ENV" ]] || [[ "$(stat -c '%u' "$TWILIO_ENV" 2>/dev/null || echo 99999)" != 0 ]] || (( (8#$(stat -c '%a' "$TWILIO_ENV" 2>/dev/null || echo 777) & 077) != 0 )); then
    logger -t "$TAG" -p daemon.err -- "SMS credentials missing or not root-owned/mode 0600"
    FAILED=1
  elif ! command -v curl >/dev/null 2>&1; then
    logger -t "$TAG" -p daemon.err -- "SMS configured but curl is unavailable"
    FAILED=1
  else
    SID= TOKEN= FROM=
    while IFS='=' read -r key value; do
      value=${value%\"}; value=${value#\"}
      case "$key" in
        SA_FCIM_TWILIO_ACCOUNT_SID) SID=$value ;;
        SA_FCIM_TWILIO_AUTH_TOKEN) TOKEN=$value ;;
        SA_FCIM_TWILIO_FROM) FROM=$value ;;
      esac
    done < "$TWILIO_ENV"
    if [[ ! "$SID" =~ ^AC[0-9a-fA-F]{32}$ || ! "$TOKEN" =~ ^[A-Za-z0-9_-]{16,}$ || ! "$FROM" =~ ^\+[1-9][0-9]{7,14}$ ]]; then
      logger -t "$TAG" -p daemon.err -- "Twilio credential file has invalid or incomplete values"
      FAILED=1
    else
      auth_file=$(mktemp) || exit 1
      trap 'rm -f "$auth_file"' EXIT
      chmod 600 "$auth_file"
      printf 'user = "%s:%s"\n' "$SID" "$TOKEN" > "$auth_file"
      if curl --config "$auth_file" --silent --show-error --fail --max-time 20 \
        --data-urlencode "To=$PHONE" --data-urlencode "From=$FROM" --data-urlencode "Body=$BODY" \
        "https://api.twilio.com/2010-04-01/Accounts/$SID/Messages.json" >/dev/null; then
        SENT=$((SENT + 1))
      else
        logger -t "$TAG" -p daemon.err -- "SMS delivery failed through configured Twilio account"
        FAILED=1
      fi
      rm -f "$auth_file"
      trap - EXIT
    fi
  fi
fi

if [[ -z "$EMAIL" && -z "$PHONE" ]]; then
  logger -t "$TAG" -p daemon.warning -- "no external recipients configured; local syslog retained"
  exit 0
fi
if (( FAILED == 0 )); then
  if (( SENT > 0 )) && [[ -n "$DEDUP_FILE" ]]; then
    date +%s > "$DEDUP_FILE" 2>/dev/null || true
  fi
  exit 0
fi
exit 1
