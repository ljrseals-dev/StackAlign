#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Transaction/rollback logic against FAKE rpm/dnf. This proves control flow
# only; it is NOT evidence of real-host DNF behavior (needs EL9 acceptance).

set -uo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf -- "$T"' EXIT
mkdir -m 700 "$T/bin" "$T/cache" "$T/etc"

export CALLS="$T/calls" STATE="$T/state" CACHE="$T/cache"
export PATH="$T/bin:$PATH"
OLD=nginx-1.0-1.el9.x86_64
NEW=nginx-1.1-1.el9.x86_64

cat > "$T/bin/rpm" <<'X'
#!/usr/bin/env bash
echo "rpm $*" >> "$CALLS"
case "$1" in
  -q)  [ -s "$STATE" ] && cat "$STATE" || exit 1 ;;
  -qp) b=$(basename "$4"); echo "${b%.rpm}" ;;
esac
X
cat > "$T/bin/dnf" <<'X'
#!/usr/bin/env bash
echo "dnf $*" >> "$CALLS"
verb="$2"; f="$3"; b=$(basename "$f"); v="${b%.rpm}"
case "$verb" in
  install)   [ -n "${FAIL_INSTALL:-}" ] && exit 1; echo "$v" > "$STATE" ;;
  downgrade) [ -n "${FAIL_DOWNGRADE:-}" ] && exit 1
             [ -n "${DOWNGRADE_NOOP:-}" ] || echo "$v" > "$STATE" ;;
esac
X
chmod 700 "$T/bin/rpm" "$T/bin/dnf"

log() { :; }
sa_history_snapshot() { echo "snap-1"; }
sa_cache_get() {
  case " ${FAIL_CACHE:-} " in *" $1 "*) return 1 ;; esac
  : > "$CACHE/$1.rpm"; echo "$CACHE/$1.rpm"
}
sa_service_reload_safe() {
  # fail only on the first reload (after install) when asked
  if [ -n "${FAIL_RELOAD_ONCE:-}" ] && [ ! -e "$T/reloaded" ]; then
    : > "$T/reloaded"; return 1
  fi
  [ -n "${FAIL_RELOAD_ALWAYS:-}" ] && return 1
  return 0
}

source "$ROOT/lib/update_transaction.sh"
export SA_UPDATE_APPLY_ACCEPTED=el9-acceptance-passed

fails=0
run() { # name expected_rc expected_final_state [args...]
  local name="$1" want="$2" final="$3"; shift 3
  echo "$OLD" > "$STATE"; : > "$CALLS"; rm -f "$T/reloaded"
  sa_update_transaction_apply "$@" >/dev/null 2>&1; local rc=$?
  local got; got=$(cat "$STATE")
  local exp_state="$OLD"; [ "$final" = NEW ] && exp_state="$NEW"
  if [ "$rc" -eq "$want" ] && [ "$got" = "$exp_state" ]; then
    echo "PASS $name"
  else
    echo "FAIL $name (rc=$rc want=$want state=$got)"; fails=$((fails+1))
  fi
}

run success                 0  NEW  nginx "$NEW" nginx "$T/etc"
run already-at-target       0  OLD  nginx "$OLD" nginx "$T/etc"
FAIL_INSTALL=1 run install-fails-rolled-back 1 OLD nginx "$NEW" nginx "$T/etc"
FAIL_RELOAD_ONCE=1 run reload-fails-rolled-back 1 OLD nginx "$NEW" nginx "$T/etc"
FAIL_INSTALL=1 FAIL_DOWNGRADE=1 run rollback-fails 99 OLD nginx "$NEW" nginx "$T/etc"
FAIL_RELOAD_ONCE=1 DOWNGRADE_NOOP=1 run rollback-unverified 99 NEW nginx "$NEW" nginx "$T/etc"
FAIL_RELOAD_ALWAYS=1 run rollback-reload-fails 99 OLD nginx "$NEW" nginx "$T/etc"

# Rollback package unavailable: refuse BEFORE any dnf call.
FAIL_CACHE="$OLD" run old-rpm-uncached 1 OLD nginx "$NEW" nginx "$T/etc"
if grep -q '^dnf' "$CALLS"; then echo "FAIL old-rpm-uncached made dnf calls"; fails=$((fails+1))
else echo "PASS no-dnf-before-rollback-ready"; fi

# Hostile arguments: rejected, no dnf/rpm calls, nothing executed.
for bad in 'nginx;touch /tmp/stackalign-pwn' '$(id)' '-y' '../x' ''; do
  : > "$CALLS"
  sa_update_transaction_apply "$bad" "$NEW" nginx "$T/etc" >/dev/null 2>&1; rc=$?
  if [ "$rc" -eq 1 ] && [ ! -s "$CALLS" ] && [ ! -e /tmp/stackalign-pwn ]; then
    echo "PASS reject-bad-package '$bad'"
  else echo "FAIL reject-bad-package '$bad' (rc=$rc)"; fails=$((fails+1)); fi
done

[ "$fails" -eq 0 ] && echo "update transaction tests (FAKES): PASS" || { echo "FAILURES: $fails"; exit 1; }
