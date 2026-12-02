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
HOST=$( (hostname -f 2>/dev/null || hostname) | LC_ALL=C tr -cd "A-Za-z0-9._:-" | cut -c1-253)
TAG=stackalign-alert
EMAIL='' PHONE='' CHANNELS=email,sms MIN_SEVERITY=warning CATEGORIES=all QUIET_HOURS=none
FAILED=0 SENT=0

case "$SEVERITY" in
  critical|error|warning|info) ;;
  high) SEVERITY=error ;;
  medium|med) SEVERITY=warning ;;
  low) SEVERITY=info ;;
  *) SEVERITY=warning ;;
esac
if [[ ! "$CATEGORY" =~ ^[a-z][a-z0-9_-]{0,63}$ ]]; then
  CATEGORY=system
  MESSAGE="Invalid alert category supplied. Original event: $MESSAGE"
fi
# Bound and flatten untrusted event text before logging or handing it to providers.
MESSAGE=$(printf '%s' "$MESSAGE" | LC_ALL=C tr '\001-\010\013\014\016-\037\177\r\n' ' ' | LC_ALL=C cut -b 1-1200)

declare -A CFG=()
if [[ -e "$CONFIG" ]]; then
  config_mode=$(stat -c '%a' "$CONFIG" 2>/dev/null || echo invalid)
  config_size=$(stat -c '%s' "$CONFIG" 2>/dev/null || echo 999999)
  if [[ ! -f "$CONFIG" || -L "$CONFIG" || ! -r "$CONFIG" ]] ||
     [[ "$(stat -c '%u' "$CONFIG" 2>/dev/null || echo invalid)" != 0 ]] ||
     [[ ! "$config_mode" =~ ^[0-7]{3}$ ]] ||
     (( (8#$config_mode & 077) != 0 || (8#$config_mode & 0400) == 0 || config_size > 8192 )); then
    logger -t "$TAG" -p daemon.err -- "alert preferences file is not a root-owned private regular file; using safe defaults"
    FAILED=1
  else
    while IFS='=' read -r key value; do
      [[ "$key" =~ ^[A-Z_]+$ ]] || continue
      CFG["$key"]="$value"
    done < "$CONFIG"
  fi
fi
EMAIL=${CFG[EMAIL]:-}
PHONE=${CFG[PHONE]:-}
CHANNELS=${CFG[CHANNELS]:-email,sms}
MIN_SEVERITY=${CFG[MIN_SEVERITY]:-warning}
CATEGORIES=${CFG[CATEGORIES]:-all}
QUIET_HOURS=${CFG[QUIET_HOURS]:-none}

# Validate persisted values too; configuration files may have been edited by hand.
[[ "$EMAIL" == "" || ( ${#EMAIL} -le 254 && "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ) ]] || { logger -t "$TAG" -p daemon.err -- "invalid email recipient in alert preferences"; FAILED=1; EMAIL=; }
[[ "$PHONE" == "" || "$PHONE" =~ ^\+[1-9][0-9]{7,14}$ ]] || { logger -t "$TAG" -p daemon.err -- "invalid SMS recipient in alert preferences"; FAILED=1; PHONE=; }
[[ "$CHANNELS" =~ ^(email|sms|email,sms|sms,email|none)$ ]] || { logger -t "$TAG" -p daemon.err -- "invalid alert channel preference"; FAILED=1; CHANNELS=none; }
case "$MIN_SEVERITY" in info|warning|error|critical) ;; *) logger -t "$TAG" -p daemon.err -- "invalid minimum severity preference; using warning"; MIN_SEVERITY=warning;; esac
[[ "$CATEGORIES" == all || ( ${#CATEGORIES} -le 512 && "$CATEGORIES" =~ ^[a-z][a-z0-9_-]*(,[a-z][a-z0-9_-]*)*$ ) ]] || { logger -t "$TAG" -p daemon.err -- "invalid alert category preference; allowing all categories"; CATEGORIES=all; }

BODY="[StackAlign][$SEVERITY][$CATEGORY] $HOST: $MESSAGE"
case "$SEVERITY" in critical|error) PRIORITY=err;; warning) PRIORITY=warning;; *) PRIORITY=info;; esac
logger -t "$TAG" -p "daemon.$PRIORITY" -- "$BODY" || printf '%s\n' "$BODY" >&2

rank() { case "$1" in critical) echo 4;; error) echo 3;; warning) echo 2;; info) echo 1;; *) echo 0;; esac; }
if (( $(rank "$SEVERITY") < $(rank "$MIN_SEVERITY") )); then
  logger -t "$TAG" -p daemon.info -- "external alert suppressed below configured severity threshold: $SEVERITY/$CATEGORY"
  (( FAILED == 0 )) && exit 0
  exit 1
fi
if [[ "$CATEGORIES" != all ]]; then
  case ",$CATEGORIES," in
    *,"$CATEGORY",*) ;;
    *) logger -t "$TAG" -p daemon.info -- "external alert suppressed by category preference: $CATEGORY"; (( FAILED == 0 )) && exit 0; exit 1;;
  esac
fi

# A bounded cooldown prevents unbounded arithmetic and hash-path abuse.
DEDUP_FILE=""
DEDUP_SECONDS=${SA_ALERT_DEDUPE_SECONDS:-900}
if [[ "$DEDUP_SECONDS" =~ ^[0-9]{1,6}$ ]] && (( 10#$DEDUP_SECONDS <= 604800 )) &&
   (( EUID == 0 )) && command -v sha256sum >/dev/null 2>&1; then
  DEDUP_DIR=/run/stackalign-alerts
  if [[ ! -e "$DEDUP_DIR" ]]; then
    mkdir -m 0700 -- "$DEDUP_DIR" 2>/dev/null || true
  fi
  dedup_mode=$(stat -c '%a' "$DEDUP_DIR" 2>/dev/null || echo invalid)
  if [[ -d "$DEDUP_DIR" && ! -L "$DEDUP_DIR" ]] &&
     [[ "$(stat -c '%u' "$DEDUP_DIR" 2>/dev/null || echo invalid)" == 0 ]] &&
     [[ "$dedup_mode" =~ ^[0-7]{3}$ ]] && (( (8#$dedup_mode & 077) == 0 )); then
      key=$(printf '%s' "$SEVERITY|$CATEGORY|$CHANNELS|$EMAIL|$PHONE|$MESSAGE" | sha256sum | cut -c1-64)
      slot=$((16#${key:0:4} % 1024))
      DEDUP_FILE="$DEDUP_DIR/$slot"
      now=$(date +%s)
      if [[ -r "$DEDUP_FILE" ]]; then
        last_key='' last=''
        IFS=' ' read -r last_key last < "$DEDUP_FILE" || true
        if [[ "$last_key" == "$key" && "$last" =~ ^[0-9]{1,12}$ ]]; then
          last=$((10#$last))
        fi
        if [[ "$last_key" == "$key" && "$last" =~ ^[0-9]{1,12}$ ]] && (( now >= last && now - last < 10#$DEDUP_SECONDS )); then
          logger -t "$TAG" -p daemon.info -- "duplicate external event suppressed by alert cooldown: $CATEGORY"
          (( FAILED == 0 )) && exit 0
          exit 1
        fi
      fi
    fi
  fi

# Strictly validate HH:MM values. Critical alerts always bypass quiet hours.
if [[ "$QUIET_HOURS" != none && "$QUIET_HOURS" != "" ]]; then
  if [[ "$QUIET_HOURS" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]-([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then
    if [[ "$SEVERITY" != critical ]]; then
      start_h=${QUIET_HOURS:0:2}; start_m=${QUIET_HOURS:3:2}
      end_h=${QUIET_HOURS:6:2}; end_m=${QUIET_HOURS:9:2}
      start=$((10#$start_h * 60 + 10#$start_m))
      end=$((10#$end_h * 60 + 10#$end_m))
      now_h=$(date +%H); now_m=$(date +%M)
      now=$((10#$now_h * 60 + 10#$now_m))
      if (( start < end && now >= start && now < end )) ||
         (( start > end && (now >= start || now < end) )); then
        logger -t "$TAG" -p daemon.info -- "external alert suppressed during configured quiet hours"
        (( FAILED == 0 )) && exit 0
        exit 1
      fi
    fi
  else
    logger -t "$TAG" -p daemon.err -- "invalid quiet-hours preference; ignoring it to avoid suppressing alerts"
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
  twilio_mode=$(stat -c '%a' "$TWILIO_ENV" 2>/dev/null || echo invalid)
  twilio_size=$(stat -c '%s' "$TWILIO_ENV" 2>/dev/null || echo 999999)
  if [[ ! -f "$TWILIO_ENV" || -L "$TWILIO_ENV" || ! -r "$TWILIO_ENV" ]] ||
     [[ "$(stat -c '%u' "$TWILIO_ENV" 2>/dev/null || echo invalid)" != 0 ]] ||
     [[ ! "$twilio_mode" =~ ^[0-7]{3}$ ]] ||
     (( (8#$twilio_mode & 077) != 0 || (8#$twilio_mode & 0400) == 0 || twilio_size > 4096 )); then
    logger -t "$TAG" -p daemon.err -- "SMS credentials missing or not root-owned/private regular file"
    FAILED=1
  elif ! command -v curl >/dev/null 2>&1; then
    logger -t "$TAG" -p daemon.err -- "SMS configured but curl is unavailable"
    FAILED=1
  else
    SID='' TOKEN='' FROM=''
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
      auth_file=$(mktemp) || { logger -t "$TAG" -p daemon.err -- "cannot create private temporary curl config"; exit 1; }
      trap 'rm -f "$auth_file"' EXIT
      chmod 0600 "$auth_file"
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
  (( FAILED == 0 )) && exit 0
  exit 1
fi
if (( FAILED == 0 )); then
  if (( SENT > 0 )) && [[ -n "$DEDUP_FILE" ]]; then
    stamp_tmp=$(mktemp "$DEDUP_DIR/.stamp.XXXXXX" 2>/dev/null || true)
    if [[ -n "$stamp_tmp" ]]; then
      chmod 0600 "$stamp_tmp"
      printf '%s %s\n' "$key" "$(date +%s)" > "$stamp_tmp"
      mv -f "$stamp_tmp" "$DEDUP_FILE"
    fi
  fi
  exit 0
fi
exit 1
