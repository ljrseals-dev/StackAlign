#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Configure FCIM alert recipients without putting provider secrets on argv.
set -euo pipefail

CONFIG=${SA_FCIM_ALERT_CONFIG:-/etc/stackalign/fcim-alerts.conf}
EMAIL=""
PHONE=""
TEST=0

usage() {
    cat <<'USAGE'
Usage: stackalign-fcim-alert-config [--email ADDRESS] [--phone +E164] [--test]
At least one recipient must be supplied. Existing unspecified recipient is preserved.
SMS delivery requires a root-only Twilio environment file; see CONDITIONAL-WATCH.md.
USAGE
}

while (($#)); do
    case "$1" in
        --email) (($# >= 2)) || { usage >&2; exit 2; }; EMAIL="$2"; shift 2 ;;
        --phone) (($# >= 2)) || { usage >&2; exit 2; }; PHONE="$2"; shift 2 ;;
        --test) TEST=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done

[[ -n "$EMAIL" || -n "$PHONE" ]] || { usage >&2; exit 2; }
if [[ -n "$EMAIL" && ! "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]]; then
    echo "Invalid email address." >&2; exit 2
fi
if [[ -n "$PHONE" && ! "$PHONE" =~ ^\+[1-9][0-9]{7,14}$ ]]; then
    echo "Phone must be E.164 format, e.g. +15551234567." >&2; exit 2
fi
if [[ "$EUID" -ne 0 ]]; then
    echo "Run as root to write $CONFIG." >&2; exit 1
fi

OLD_EMAIL=""
OLD_PHONE=""
if [[ -r "$CONFIG" ]]; then
    while IFS='=' read -r key value; do
        case "$key" in
            EMAIL) OLD_EMAIL="$value" ;;
            PHONE) OLD_PHONE="$value" ;;
        esac
    done < "$CONFIG"
fi
[[ -n "$EMAIL" ]] || EMAIL="$OLD_EMAIL"
[[ -n "$PHONE" ]] || PHONE="$OLD_PHONE"
[[ -n "$EMAIL" || -n "$PHONE" ]] || { echo "No recipients configured." >&2; exit 2; }

install -d -m 0750 "$(dirname "$CONFIG")"
TMP="$(mktemp "$(dirname "$CONFIG")/.fcim-alerts.XXXXXX")"
trap 'rm -f "$TMP"' EXIT
umask 077
printf 'EMAIL=%s\nPHONE=%s\n' "$EMAIL" "$PHONE" > "$TMP"
chmod 600 "$TMP"
mv -f "$TMP" "$CONFIG"
trap - EXIT
echo "FCIM alert recipients saved to $CONFIG (mode 0600)."
if (( TEST )); then
    NOTIFY=${SA_FCIM_NOTIFY_BIN:-/usr/local/libexec/stackalign-fcim-notify.sh}
    "$NOTIFY" test "Test notification requested from CLI."
fi
