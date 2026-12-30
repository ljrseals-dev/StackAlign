#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$ROOT/lib/config.sh"
T=$(mktemp -d); trap 'rm -rf -- "$T"' EXIT
pass=0; fail=0
ok()  { pass=$((pass+1)); echo "ok   - $1"; }
bad() { fail=$((fail+1)); echo "FAIL - $1"; }

cat > "$T/good.conf" <<'EOF'
# comment
[meta]
config_version = 1
allow_override = 0

[security]
password_mode = "machine"
EOF
sa_config_load "$T/good.conf" 2>/dev/null; rc=$?
[ "$rc" -eq 0 ] && ok "valid allowlisted config loads" || bad "valid config loads"
[ "$(sa_config_get security.password_mode)" = machine ] && ok "security password mode parsed" || bad "password mode parsed"
[ "$(sa_config_get security.missing fallback)" = fallback ] && ok "default on missing" || bad "default on missing"
sa_config_get security.missing >/dev/null 2>&1; [ $? -ne 0 ] && ok "missing without default fails" || bad "missing without default fails"

printf '[meta]\nconfig_version = 2\n' > "$T/v2.conf"
sa_config_load "$T/v2.conf" 2>/dev/null; [ $? -ne 0 ] && ok "unknown version refused" || bad "unknown version refused"
printf '[security]\npassword_mode = machine\n' > "$T/nometa.conf"
sa_config_load "$T/nometa.conf" 2>/dev/null; [ $? -ne 0 ] && ok "missing [meta] refused" || bad "missing [meta] refused"

printf '[meta]\nconfig_version = 1\n[security]\npassword_mode = machine\npassword_mode = human-legacy\n' > "$T/dup.conf"
sa_config_load "$T/dup.conf" 2>/dev/null; [ $? -ne 0 ] && ok "same-section duplicate is hard error" || bad "duplicate is hard error"
printf '[meta]\nconfig_version = 1\nallow_override = 1\n[security]\npassword_mode = machine\npassword_mode = human-legacy\n' > "$T/ovr.conf"
sa_config_load "$T/ovr.conf" 2>"$T/ovr.err"; rc=$?
w=$(cat "$T/ovr.err")
{ [ "$rc" -eq 0 ] && [ "$(sa_config_get security.password_mode)" = human-legacy ] && [[ $w == *WARNING* ]]; } && ok "allow_override: last wins + warning" || bad "allow_override behavior"
printf '[security]\npassword_mode = machine\npassword_mode = human-legacy\n[meta]\nconfig_version = 1\nallow_override = 1\n' > "$T/late.conf"
sa_config_load "$T/late.conf" 2>/dev/null; [ $? -eq 0 ] && ok "allow_override order-independent" || bad "allow_override order-independent"

printf '[meta]\nconfig_version = 1\n[update]\ncheck = weekly\n' > "$T/unknown.conf"
sa_config_load "$T/unknown.conf" 2>/dev/null; [ $? -ne 0 ] && ok "unknown section/key rejected" || bad "unknown key rejected"
printf '[meta]\nconfig_version = 1\n[security]\npassword_mode = unsafe\n' > "$T/type.conf"
sa_config_load "$T/type.conf" 2>/dev/null; [ $? -ne 0 ] && ok "invalid enum rejected" || bad "invalid enum rejected"
printf '[meta]\nconfig_version = 1\nallow_override = yes\n' > "$T/bool.conf"
sa_config_load "$T/bool.conf" 2>/dev/null; [ $? -ne 0 ] && ok "invalid boolean rejected" || bad "invalid boolean rejected"

printf '[meta]\nconfig_version = 1\n[security]\npassword_mode = $(touch %s/PWNED)\n' "$T" > "$T/inj.conf"
sa_config_load "$T/inj.conf" 2>/dev/null
{ [ $? -ne 0 ] && [ ! -e "$T/PWNED" ]; } && ok "shell syntax in config rejected as data" || bad "config value not executed"

printf '[meta]\nconfig_version = 1\n[broken]\nnot-an-assignment\n' > "$T/partial.conf"
sa_config_load "$T/good.conf" 2>/dev/null
sa_config_load "$T/partial.conf" 2>/dev/null
{ [ $? -ne 0 ] && [ "${#SA_CONF[@]}" -eq 0 ]; } && ok "parse failure clears partial configuration" || bad "parse failure clears partial configuration"
sa_config_load "$T/good.conf" 2>/dev/null
sa_config_load "$T/dup.conf" 2>/dev/null
{ [ $? -ne 0 ] && [ "${#SA_CONF[@]}" -eq 0 ]; } && ok "duplicate failure clears configuration" || bad "duplicate failure clears configuration"
sa_config_load "$T/good.conf" 2>/dev/null
sa_config_load "$T/missing.conf" 2>/dev/null
{ [ $? -ne 0 ] && [ "${#SA_CONF[@]}" -eq 0 ]; } && ok "missing-file failure clears prior configuration" || bad "missing-file failure clears prior configuration"
sa_config_load 2>/dev/null
{ [ $? -ne 0 ] && [ "${#SA_CONF[@]}" -eq 0 ]; } && ok "missing argument rejected" || bad "missing argument rejected"


# Input-path trust boundary: no relative, symlinked, non-canonical, or writable config.
ln -s "$T/good.conf" "$T/good-link.conf"
sa_config_load "$T/good-link.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "loader refuses final-component symlink" || bad "loader refuses final-component symlink"
ln -s "$T" "$T/linkdir"
sa_config_load "$T/linkdir/good.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "loader refuses symlinked parent" || bad "loader refuses symlinked parent"
mkdir "$T/unsafe-config-dir"
chmod 0777 "$T/unsafe-config-dir"
cp "$T/good.conf" "$T/unsafe-config-dir/config.conf"
sa_config_load "$T/unsafe-config-dir/config.conf" >/dev/null 2>&1
rc=$?
chmod 0700 "$T/unsafe-config-dir"
[ "$rc" -ne 0 ] && ok "loader refuses group/world-writable parent directory" || bad "loader refuses group/world-writable parent directory"
sa_config_load "$T/../$(basename "$T")/good.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "loader refuses non-canonical path traversal" || bad "loader refuses non-canonical path traversal"
chmod 0666 "$T/good.conf"
sa_config_load "$T/good.conf" >/dev/null 2>&1
rc=$?
chmod 0600 "$T/good.conf"
[ "$rc" -ne 0 ] && ok "loader refuses group/world-writable configuration" || bad "loader refuses group/world-writable configuration"
sa_config_load "$T/good.conf" >/dev/null 2>&1
[ "$?" -eq 0 ] && ok "loader accepts owner-controlled private configuration" || bad "loader accepts owner-controlled private configuration"

if [ "${EUID:-1}" -eq 0 ] && command -v chown >/dev/null 2>&1; then
  cp "$T/good.conf" "$T/untrusted-owner.conf"
  chown 65534:65534 "$T/untrusted-owner.conf"
  sa_config_load "$T/untrusted-owner.conf" >/dev/null 2>&1
  [ "$?" -ne 0 ] && ok "root refuses non-root-owned configuration" || bad "root refuses non-root-owned configuration"
fi

# Atomic persistence primitive: schema validation remains the caller's job.
# New files are private, existing metadata is preserved, and unsafe targets fail closed.
newcfg="$T/new.conf"
printf '[meta]\nconfig_version = 1\n' | sa_config_write_atomic "$newcfg"
rc=$?
{ [ "$rc" -eq 0 ] && [ -f "$newcfg" ] && [ ! -L "$newcfg" ] && [ "$(stat -c '%a' "$newcfg")" = 600 ]; } && ok "atomic writer creates owner-only file" || bad "atomic writer creates owner-only file"
printf 'replacement\n' | sa_config_write_atomic "$newcfg"
{ [ "$?" -eq 0 ] && [ "$(cat "$newcfg")" = replacement ]; } && ok "atomic writer replaces file contents" || bad "atomic writer replaces file contents"

chmod 0640 "$newcfg"
printf 'preserved\n' | sa_config_write_atomic "$newcfg"
{ [ "$?" -eq 0 ] && [ "$(stat -c '%a' "$newcfg")" = 640 ] && [ "$(stat -c '%u:%g' "$newcfg")" = "$(id -u):$(id -g)" ]; } && ok "atomic writer preserves mode and ownership" || bad "atomic writer preserves mode and ownership"

ln -s "$newcfg" "$T/link.conf"
printf 'unsafe\n' | sa_config_write_atomic "$T/link.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "atomic writer refuses symlink target" || bad "atomic writer refuses symlink target"
mkdir "$T/dir-target"
printf 'unsafe\n' | sa_config_write_atomic "$T/dir-target" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "atomic writer refuses directory target" || bad "atomic writer refuses directory target"
printf 'unsafe\n' | sa_config_write_atomic "relative.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "atomic writer requires absolute target" || bad "atomic writer requires absolute target"

lock="$T/.new.conf.stackalign.lock"
mkdir "$lock"
printf 'busy\n' | sa_config_write_atomic "$newcfg" >/dev/null 2>&1
rc=$?
rmdir "$lock"
{ [ "$rc" -eq 75 ] && [ "$(cat "$newcfg")" = preserved ]; } && ok "atomic writer refuses concurrent/stale lock without changing target" || bad "atomic writer refuses concurrent/stale lock without changing target"

# File-size limit forces the fixed system cat to fail during staging; the old target must survive.
( ulimit -f 0; printf 'staged content\n' | sa_config_write_atomic "$newcfg" ) >/dev/null 2>&1
rc=$?
{ [ "$rc" -ne 0 ] && [ "$(cat "$newcfg")" = preserved ]; } && ok "atomic writer keeps old file after staged write failure" || bad "atomic writer keeps old file after staged write failure"
[ -z "$(find "$T" -maxdepth 1 -name '.new.conf.stackalign.*' -print -quit)" ] && ok "atomic writer cleans staged files" || bad "atomic writer cleans staged files"


# Writer refuses symlinked or unsafe parent directories.
mkdir "$T/unsafe-parent"
chmod 0777 "$T/unsafe-parent"
printf 'unsafe\n' | sa_config_write_atomic "$T/unsafe-parent/new.conf" >/dev/null 2>&1
rc=$?
chmod 0700 "$T/unsafe-parent"
[ "$rc" -ne 0 ] && ok "atomic writer refuses group/world-writable parent" || bad "atomic writer refuses group/world-writable parent"
printf 'unsafe\n' | sa_config_write_atomic "$T/linkdir/new.conf" >/dev/null 2>&1
[ "$?" -ne 0 ] && ok "atomic writer refuses symlinked parent path" || bad "atomic writer refuses symlinked parent path"

# Deterministic non-cooperating replacement during staging must not overwrite the replacement.
# Use a FIFO to pause the writer in its read phase after same-directory staging exists.
race_replacement="$T/race-replacement"
race_fifo="$T/race-input"
printf 'concurrent replacement\n' > "$race_replacement"
/usr/bin/mkfifo "$race_fifo"
old_inode=$(/usr/bin/stat -c '%d:%i' "$newcfg")
replacement_inode=$(/usr/bin/stat -c '%d:%i' "$race_replacement")
[ "$old_inode" != "$replacement_inode" ] || { bad "race fixture uses a distinct replacement inode"; }
(
  for ((i=0; i<200; i++)); do
    staged=$(/usr/bin/find "$T" -maxdepth 1 -type f -name '.new.conf.stackalign.*' -print -quit)
    if [ -n "$staged" ]; then
      /usr/bin/mv -fT -- "$race_replacement" "$newcfg"
      : > "$T/race-ready"
      exit 0
    fi
    /usr/bin/sleep 0.01
  done
  exit 1
) &
racer=$!
(
  for ((i=0; i<200; i++)); do
    [ -e "$T/race-ready" ] && break
    /usr/bin/sleep 0.01
  done
  printf 'writer content\n' > "$race_fifo"
) &
fifo_writer=$!
sa_config_write_atomic "$newcfg" < "$race_fifo" >/dev/null 2>&1
rc=$?
wait "$fifo_writer" || :
wait "$racer"
race_rc=$?
{ [ "$race_rc" -eq 0 ] && [ "$rc" -ne 0 ] && [ "$(/usr/bin/cat "$newcfg")" = "concurrent replacement" ]; } && ok "atomic writer detects target replacement during staging" || bad "atomic writer detects target replacement during staging"

echo "passed=$pass failed=$fail"; [ "$fail" -eq 0 ]
