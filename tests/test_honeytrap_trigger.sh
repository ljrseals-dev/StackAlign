#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
mkdir -p "$TMP/bin"
export PATH="$TMP/bin:$PATH" MOCK_SYSTEM=1 HONEYTRAP_SS_BIN=ss HONEYTRAP_PS_BIN=ps HONEYTRAP_LOGGER_BIN=logger HONEYTRAP_PYTHON_BIN=python3
export HONEYTRAP_LOG="$TMP/events.log"
cat >"$TMP/bin/ss" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' 'ESTAB 0 0 10.0.0.2:22 8.8.8.8:53000 users:(("sshd",pid=123,fd=4))'
MOCK
cat >"$TMP/bin/ps" <<'MOCK'
#!/usr/bin/env bash
printf '1\n'
MOCK
cat >"$TMP/bin/logger" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$HONEYTRAP_LOG"
MOCK
chmod +x "$TMP/bin/"*

event='type=SYSCALL msg=audit(1.2:3): arch=c000003e syscall=2 success=yes pid=123 ppid=1 key=stackalign_honeytrap'
unset HONEYTRAP_AUTO_BAN
printf '%s\n' "$event" | bash "$ROOT/scripts/honeytrap-trigger.sh"
grep -q '\[PEER_CORRELATED\].*automatic ban is disabled' "$HONEYTRAP_LOG"
! grep -q 'CANDIDATE.*HONEYTRAP_ACCESS' "$HONEYTRAP_LOG"

: >"$HONEYTRAP_LOG"
printf '%s\n' "$event" | HONEYTRAP_AUTO_BAN=1 bash "$ROOT/scripts/honeytrap-trigger.sh"
grep -q 'CANDIDATE pid=123 peer=8.8.8.8 HONEYTRAP_ACCESS' "$HONEYTRAP_LOG"
echo "Honey Trap trigger default-off tests: PASS"
