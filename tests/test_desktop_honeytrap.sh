#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
export MOCK_SYSTEM=1 SA_ROOT="$ROOT"
export TRAP_DIR="$TMP/traps" TRAP_FILE="$TMP/traps/decoy"
export HONEYTRAP_X11_DIR="$TMP/x11" HONEYTRAP_MODELS_DIR="$TMP/models" HONEYTRAP_UPLOADS_DIR="$TMP/uploads" HONEYTRAP_SENSES_DIR="$TMP/senses"
mkdir -p "$HONEYTRAP_X11_DIR" "$HONEYTRAP_MODELS_DIR" "$HONEYTRAP_UPLOADS_DIR" "$HONEYTRAP_SENSES_DIR"
export AUDIT_DESKTOP_DEST="$TMP/audit/stackalign-desktop.rules"
export AUDIT_DESKTOP_PLUGIN_DEST="$TMP/audit/plugins/stackalign-desktop.conf"
export DESKTOP_TRIGGER_SCRIPT="$TMP/bin/stackalign-desktop-trigger.sh"
export DESKTOP_HONEYTRAP_LOGGER_BIN="$TMP/bin/logger" HONEYTRAP_SS_BIN="$TMP/bin/ss" HONEYTRAP_PYTHON_BIN=python3
export DESKTOP_HONEYTRAP_LOG="$TMP/events.log"
mkdir -p "$TMP/bin"
cat >"$DESKTOP_HONEYTRAP_LOGGER_BIN" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$DESKTOP_HONEYTRAP_LOG"
MOCK
cat >"$HONEYTRAP_SS_BIN" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' 'ESTAB 0 0 10.0.0.2:443 8.8.8.8:5555 users:(("worker",pid=6000,fd=3))'
MOCK
chmod +x "$DESKTOP_HONEYTRAP_LOGGER_BIN" "$HONEYTRAP_SS_BIN"
source "$ROOT/lib/honeytrap.sh"
install_desktop_honeytrap
grep -q "dir=$HONEYTRAP_MODELS_DIR/" "$AUDIT_DESKTOP_DEST"
grep -q 'perm=w -F key=stackalign_upload_drop' "$AUDIT_DESKTOP_DEST"
[[ -x "$DESKTOP_TRIGGER_SCRIPT" ]]

event() { printf '%s\n' "type=SYSCALL msg=audit(1:1): arch=c000003e syscall=257 success=yes pid=$1 exe=\"$2\" key=\"$3\"" | bash "$DESKTOP_TRIGGER_SCRIPT"; }
unset HONEYTRAP_AUTO_BAN
event 6000 /tmp/rogue stackalign_model_tamper
grep -q '\[PEER_CORRELATED\].*automatic ban is disabled' "$DESKTOP_HONEYTRAP_LOG"
! grep -q 'CANDIDATE.*HONEYTRAP_ACCESS' "$DESKTOP_HONEYTRAP_LOG"

: >"$DESKTOP_HONEYTRAP_LOG"
HONEYTRAP_AUTO_BAN=1 event 6000 /tmp/rogue stackalign_model_tamper
grep -q 'CANDIDATE pid=6000 peer=8.8.8.8 HONEYTRAP_ACCESS' "$DESKTOP_HONEYTRAP_LOG"
echo "Desktop Honey Trap staging and default-off tests: PASS"
