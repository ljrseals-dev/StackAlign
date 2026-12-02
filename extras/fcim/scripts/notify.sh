#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Compatibility shim: route legacy FCIM calls through system-wide preferences.
set -euo pipefail
state=${1:-warning}
message=${2:-FCIM watcher state changed.}
severity=warning
[[ "$state" == healthy ]] && severity=info
NOTIFY=${SA_ALERT_NOTIFY_BIN:-/usr/local/libexec/stackalign-notify.sh}
exec "$NOTIFY" "$severity" fcim "$state: $message"
