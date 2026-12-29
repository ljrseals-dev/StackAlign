#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Read-only effective-configuration audit for the local sshd policy.
set -euo pipefail

insufficient() { printf 'INSUFFICIENT_EVIDENCE: %s\n' "$*" >&2; exit 2; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }

command -v sshd >/dev/null 2>&1 || insufficient "sshd is unavailable"
config=${SSHD_CONFIG:-/etc/ssh/sshd_config}
[[ -r "$config" ]] || insufficient "cannot read sshd configuration: $config"

syntax_err=$(mktemp)
trap 'rm -f "$syntax_err"' EXIT
if ! sshd -t -f "$config" 2>"$syntax_err"; then
    cat "$syntax_err" >&2
    fail "sshd configuration syntax validation failed"
fi

effective=$(sshd -T -f "$config" -C user=root,host=localhost,addr=127.0.0.1 2>"$syntax_err") || {
    cat "$syntax_err" >&2
    insufficient "cannot obtain effective sshd configuration"
}
value() { awk -v key="$1" '$1 == key {print $2; found=1} END {if (!found) exit 1}' <<<"$effective"; }

root_login=$(value permitrootlogin) || insufficient "permitrootlogin is absent from effective configuration"
password_auth=$(value passwordauthentication) || insufficient "passwordauthentication is absent from effective configuration"
kbd_auth=$(value kbdinteractiveauthentication) || insufficient "kbdinteractiveauthentication is absent from effective configuration"

[[ "$root_login" == "no" ]] || fail "effective PermitRootLogin is '$root_login', expected 'no'"
[[ "$password_auth" == "no" ]] || fail "effective PasswordAuthentication is '$password_auth', expected 'no'"
[[ "$kbd_auth" == "no" ]] || fail "effective KbdInteractiveAuthentication is '$kbd_auth'"

printf 'PASS: sshd syntax is valid and effective root/password/keyboard-interactive login controls meet policy.\n'
