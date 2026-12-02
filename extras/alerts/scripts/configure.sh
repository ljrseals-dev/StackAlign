#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Configure system-wide StackAlign alert preferences.
set -euo pipefail
CONFIG=${SA_ALERT_CONFIG:-/etc/stackalign/alerts.conf}
EMAIL='' PHONE='' CHANNELS='' MIN_SEVERITY='' CATEGORIES='' QUIET_HOURS=''
CLEAR_EMAIL=0 CLEAR_PHONE=0 SHOW=0 TEST=0
usage() {
 cat <<'EOF'
Usage: stackalign-alert-config [options]
  --email ADDRESS          Set email recipient
  --phone +E164            Set SMS recipient
  --clear-email            Remove configured email recipient
  --clear-phone            Remove configured SMS recipient
  --channels email,sms|email|sms|none
  --min-severity info|warning|error|critical
  --categories all|system,watchtower,fcim,tls,backup,security,hosting,db
  --quiet-hours HH:MM-HH:MM|none
  --show                   Display current preferences (recipient values masked)
  --test                   Send a test event after saving
Each supplied setting is updated; omitted settings are preserved.
EOF
}
while (($#)); do
 case "$1" in
  --email) (($# >= 2)) || exit 2; EMAIL=$2; shift 2;;
  --phone) (($# >= 2)) || exit 2; PHONE=$2; shift 2;;
  --clear-email) CLEAR_EMAIL=1; shift;;
  --clear-phone) CLEAR_PHONE=1; shift;;
  --channels) (($# >= 2)) || exit 2; CHANNELS=$2; shift 2;;
  --min-severity) (($# >= 2)) || exit 2; MIN_SEVERITY=$2; shift 2;;
  --categories) (($# >= 2)) || exit 2; CATEGORIES=$2; shift 2;;
  --quiet-hours) (($# >= 2)) || exit 2; QUIET_HOURS=$2; shift 2;;
  --show) SHOW=1; shift;;
  --test) TEST=1; shift;;
  -h|--help) usage; exit 0;;
  *) echo "Unknown option: $1" >&2; usage >&2; exit 2;;
 esac
done
(( CLEAR_EMAIL == 0 )) || [[ -z "$EMAIL" ]] || { echo "Use either --email or --clear-email, not both." >&2; exit 2; }
(( CLEAR_PHONE == 0 )) || [[ -z "$PHONE" ]] || { echo "Use either --phone or --clear-phone, not both." >&2; exit 2; }
[[ "$EMAIL" == "" || ( ${#EMAIL} -le 254 && "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ) ]] || { echo "Invalid email." >&2; exit 2; }
[[ "$PHONE" == "" || "$PHONE" =~ ^\+[1-9][0-9]{7,14}$ ]] || { echo "Phone must use E.164 format." >&2; exit 2; }
[[ "$CHANNELS" == "" || "$CHANNELS" =~ ^(email|sms|email,sms|sms,email|none)$ ]] || { echo "Invalid channels." >&2; exit 2; }
[[ "$MIN_SEVERITY" == "" || "$MIN_SEVERITY" =~ ^(info|warning|error|critical)$ ]] || { echo "Invalid minimum severity." >&2; exit 2; }
[[ "$CATEGORIES" == "" || "$CATEGORIES" == all || ( ${#CATEGORIES} -le 512 && "$CATEGORIES" =~ ^[a-z][a-z0-9_-]*(,[a-z][a-z0-9_-]*)*$ ) ]] || { echo "Invalid categories." >&2; exit 2; }
[[ "$QUIET_HOURS" == "" || "$QUIET_HOURS" == none || "$QUIET_HOURS" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]-([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || { echo "Quiet hours must be HH:MM-HH:MM or none." >&2; exit 2; }
[[ "$EUID" -eq 0 ]] || { echo "Run as root." >&2; exit 1; }
declare -A CFG=()
if [[ -e "$CONFIG" ]]; then
 config_mode=$(stat -c '%a' "$CONFIG" 2>/dev/null || echo invalid)
 config_size=$(stat -c '%s' "$CONFIG" 2>/dev/null || echo 999999)
 if [[ ! -f "$CONFIG" || -L "$CONFIG" || ! -r "$CONFIG" ]] ||
    [[ "$(stat -c '%u' "$CONFIG" 2>/dev/null || echo invalid)" != 0 ]] ||
    [[ ! "$config_mode" =~ ^[0-7]{3}$ ]] ||
    (( (8#$config_mode & 077) != 0 || (8#$config_mode & 0400) == 0 || config_size > 8192 )); then
  echo "Existing alert preferences must be a root-owned private regular file no larger than 8192 bytes." >&2
  exit 1
 fi
 while IFS='=' read -r key value; do
  [[ "$key" =~ ^[A-Z_]+$ ]] && CFG["$key"]="$value"
 done < "$CONFIG"
fi
[[ -z "$EMAIL" ]] || CFG[EMAIL]=$EMAIL
[[ -z "$PHONE" ]] || CFG[PHONE]=$PHONE
(( CLEAR_EMAIL == 0 )) || CFG[EMAIL]=
(( CLEAR_PHONE == 0 )) || CFG[PHONE]=
[[ -z "$CHANNELS" ]] || CFG[CHANNELS]=$CHANNELS
[[ -z "$MIN_SEVERITY" ]] || CFG[MIN_SEVERITY]=$MIN_SEVERITY
[[ -z "$CATEGORIES" ]] || CFG[CATEGORIES]=$CATEGORIES
[[ -z "$QUIET_HOURS" ]] || CFG[QUIET_HOURS]=$QUIET_HOURS

# Validate the complete merged configuration, including untouched persisted values.
cfg_email=${CFG[EMAIL]:-}; cfg_phone=${CFG[PHONE]:-}
cfg_channels=${CFG[CHANNELS]:-email,sms}; cfg_severity=${CFG[MIN_SEVERITY]:-warning}
cfg_categories=${CFG[CATEGORIES]:-all}; cfg_quiet=${CFG[QUIET_HOURS]:-none}
[[ -z "$cfg_email" || ( ${#cfg_email} -le 254 && "$cfg_email" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ) ]] || { echo "Stored email recipient is invalid; set or clear it before saving." >&2; exit 2; }
[[ -z "$cfg_phone" || "$cfg_phone" =~ ^\+[1-9][0-9]{7,14}$ ]] || { echo "Stored SMS recipient is invalid; set or clear it before saving." >&2; exit 2; }
[[ "$cfg_channels" =~ ^(email|sms|email,sms|sms,email|none)$ ]] || { echo "Stored channel preference is invalid." >&2; exit 2; }
[[ "$cfg_severity" =~ ^(info|warning|error|critical)$ ]] || { echo "Stored severity preference is invalid." >&2; exit 2; }
[[ "$cfg_categories" == all || ( ${#cfg_categories} -le 512 && "$cfg_categories" =~ ^[a-z][a-z0-9_-]*(,[a-z][a-z0-9_-]*)*$ ) ]] || { echo "Stored category preference is invalid." >&2; exit 2; }
[[ "$cfg_quiet" == none || "$cfg_quiet" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]-([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || { echo "Stored quiet-hours preference is invalid." >&2; exit 2; }

if (( TEST )); then
  test_email=${CFG[EMAIL]:-}
  test_phone=${CFG[PHONE]:-}
  test_channels=${CFG[CHANNELS]:-email,sms}
  test_ok=0
  [[ "$test_channels" == *email* && -n "$test_email" ]] && test_ok=1
  [[ "$test_channels" == *sms* && -n "$test_phone" ]] && test_ok=1
  (( test_ok == 1 )) || { echo "A test requires at least one configured recipient on an enabled channel." >&2; exit 2; }
fi
if (( SHOW && ! TEST && CLEAR_EMAIL == 0 && CLEAR_PHONE == 0 )) &&
   [[ -z "$EMAIL$PHONE$CHANNELS$MIN_SEVERITY$CATEGORIES$QUIET_HOURS" ]]; then
 for key in EMAIL PHONE CHANNELS MIN_SEVERITY CATEGORIES QUIET_HOURS; do
  val=${CFG[$key]:-}
  case "$key" in EMAIL|PHONE) [[ -z "$val" ]] || val="configured (masked)";; esac
  printf '%s=%s\n' "$key" "${val:-<default>}"
 done
 exit 0
fi
install -d -m 0750 "$(dirname "$CONFIG")"
tmp=$(mktemp "$(dirname "$CONFIG")/.alerts.XXXXXX")
trap 'rm -f "$tmp"' EXIT
umask 077
for key in EMAIL PHONE CHANNELS MIN_SEVERITY CATEGORIES QUIET_HOURS; do
 printf '%s=%s\n' "$key" "${CFG[$key]:-}" >> "$tmp"
done
chmod 600 "$tmp"; chown root:root "$tmp"; mv -f "$tmp" "$CONFIG"; trap - EXIT
if (( SHOW )); then
 for key in EMAIL PHONE CHANNELS MIN_SEVERITY CATEGORIES QUIET_HOURS; do
  val=${CFG[$key]:-}
  case "$key" in EMAIL|PHONE) [[ -z "$val" ]] || val="configured (masked)";; esac
  printf '%s=%s\n' "$key" "${val:-<default>}"
 done
fi
if (( TEST )); then
 NOTIFY=${SA_ALERT_NOTIFY_BIN:-/usr/local/libexec/stackalign-notify.sh}
 "$NOTIFY" warning system "Test notification requested from the StackAlign CLI."
fi
echo "StackAlign alert preferences saved: $CONFIG (root:root, mode 0600)"
