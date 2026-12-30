#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# tests/test_config_cli.sh -- read-only config validation command tests.
set -euo pipefail
ROOT=$(/usr/bin/dirname -- "$(/usr/bin/readlink -f -- "$0")")
ROOT=$(/usr/bin/dirname -- "$ROOT")
TMP=$(/usr/bin/mktemp -d)
trap '/usr/bin/rm -rf -- "$TMP"' EXIT

cat > "$TMP/good.conf" <<'EOF'
[meta]
config_version = 1
allow_override = 0

[security]
password_mode = machine
EOF
chmod 0600 "$TMP/good.conf"
before=$(/usr/bin/sha256sum "$TMP/good.conf")
output=$(bash "$ROOT/bin/stackalign" config validate "$TMP/good.conf")
printf '%s\n' "$output" | /usr/bin/grep -Fq 'configuration schema v1: PASS'
after=$(/usr/bin/sha256sum "$TMP/good.conf")
[ "$before" = "$after" ]

cat > "$TMP/invalid.conf" <<'EOF'
[meta]
config_version = 1
[unknown]
unsafe = yes
EOF
chmod 0600 "$TMP/invalid.conf"
if bash "$ROOT/bin/stackalign" config validate "$TMP/invalid.conf" >/dev/null 2>&1; then
  echo "FAIL: CLI accepted unknown configuration key" >&2
  exit 1
fi
if bash "$ROOT/bin/stackalign" config validate relative.conf >/dev/null 2>&1; then
  echo "FAIL: CLI accepted relative configuration path" >&2
  exit 1
fi

echo "config CLI tests: PASS"
