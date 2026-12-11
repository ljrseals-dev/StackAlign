#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# tests/test_selfupdate_paths.sh -- path-chain and root redirection regressions.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf -- "$T"' EXIT
source "$ROOT/lib/selfupdate.sh"

checks=0
failures=0
check() {
  local name=$1 expected=$2 actual=$3
  checks=$((checks + 1))
  if [ "$actual" = "$expected" ]; then
    printf 'PASS %s\n' "$name"
  else
    printf 'FAIL %s (got %s expected %s)\n' "$name" "$actual" "$expected"
    failures=$((failures + 1))
  fi
}
result() {
  if "$@"; then printf yes; else printf no; fi
}

mkdir -p "$T/real/sub"
printf 'test trust anchor\n' > "$T/real/sub/key"
chmod 600 "$T/real/sub/key"
check "regular absolute trust file accepted" yes "$(result _sa_su_trusted_path "$T/real/sub/key" file)"
check "directory rejected as trust file" no "$(result _sa_su_trusted_path "$T/real/sub" file)"
check "file rejected as install directory" no "$(result _sa_su_path_chain "$T/real/sub/key" dir)"

ln -s "$T/real" "$T/alias"
check "symlinked parent rejected" no "$(result _sa_su_trusted_path "$T/alias/sub/key" file)"
check "symlinked install parent rejected" no "$(result _sa_su_path_chain "$T/alias/sub" dir)"

SA_INSTALL_DIR="$T/real/sub"
if [ "$(id -u)" -eq 0 ]; then
  check "root install target outside approved prefixes rejected" no "$(result _sa_su_safe_install_dir)"
  check "root rejects /etc install target" no "$(SA_INSTALL_DIR=/etc/stackalign result _sa_su_safe_install_dir)"
  check "root rejects /usr install target" no "$(SA_INSTALL_DIR=/usr result _sa_su_safe_install_dir)"
  check "root rejects /tmp install target" no "$(SA_INSTALL_DIR=/tmp/stackalign result _sa_su_safe_install_dir)"
else
  check "unprivileged temporary install target accepted" yes "$(result _sa_su_safe_install_dir)"
fi

for bad in /opt/../etc/stackalign /opt//stackalign /opt/./stackalign /usr/local/../etc; do
  SA_INSTALL_DIR=$bad
  check "non-normalized or traversing target rejected: $bad" no "$(result _sa_su_safe_install_dir)"
done

SA_INSTALL_DIR=/opt/stackalign/
check "trailing slash install target rejected" no "$(result _sa_su_safe_install_dir)"
SA_INSTALL_DIR=relative/stackalign
check "relative install target rejected" no "$(result _sa_su_safe_install_dir)"
SA_INSTALL_DIR=/
check "filesystem root install target rejected" no "$(result _sa_su_safe_install_dir)"

if [ "$(id -u)" -eq 0 ]; then
  chmod 777 "$T/real"
  check "root rejects group/world-writable parent" no "$(result _sa_su_trusted_path "$T/real/sub/key" file)"
  chmod 755 "$T/real"
fi

printf '\nSelf-update path test summary: %s checks, %s failures\n' "$checks" "$failures"
[ "$failures" -eq 0 ]
