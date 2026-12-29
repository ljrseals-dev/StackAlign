#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Isolated fixture tests: audit scripts are read-only and fail closed.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/etc/audit/rules.d"

cat >"$tmp/bin/systemctl" <<'MOCK'
#!/usr/bin/env bash
case "$*" in
  "is-active --quiet firewalld")
    [[ "${MOCK_FIREWALL_INACTIVE:-0}" == 1 ]] && exit 1
    exit 0 ;;
  "is-enabled --quiet auditd"|"is-active --quiet auditd") exit 0 ;;
  *) printf 'unexpected systemctl invocation: %s\n' "$*" >&2; exit 90 ;;
esac
MOCK
cat >"$tmp/bin/firewall-cmd" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  --state) echo running ;;
  --get-active-zones) printf 'public\n  interfaces: eth0\n' ;;
  --zone=public) printf 'public (default, active)\n  target: default\n  interfaces: eth0\n  services: ssh\n  ports:\n  rich rules:\n' ;;
  *) exit 91 ;;
esac
MOCK
cat >"$tmp/bin/sshd" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  -t) exit 0 ;;
  -T)
    if [[ "${MOCK_SSH_WEAK:-0}" == 1 ]]; then
      printf 'permitrootlogin yes\npasswordauthentication no\nkbdinteractiveauthentication no\n'
    else
      printf 'permitrootlogin no\npasswordauthentication no\nkbdinteractiveauthentication no\n'
    fi ;;
  *) exit 92 ;;
esac
MOCK
cat >"$tmp/bin/auditctl" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  -s) printf 'enabled 1\n' ;;
  -l) printf '%s\n' '-w /etc/passwd -p wa -k identity' ;;
  *) exit 93 ;;
esac
MOCK
chmod +x "$tmp/bin/"*
printf '%s\n' '-w /etc/passwd -p wa -k identity' >"$tmp/etc/audit/rules.d/identity.rules"
: >"$tmp/sshd_config"

export PATH="$tmp/bin:/usr/bin:/bin"
export SSHD_CONFIG="$tmp/sshd_config"
export AUDIT_RULES_DIR="$tmp/etc/audit/rules.d"
export AUDIT_RULES_FILE="$tmp/etc/audit/audit.rules"

bash "$ROOT/security/audit-firewall.sh" >/dev/null
bash "$ROOT/security/validate-ssh.sh" >/dev/null

if MOCK_FIREWALL_INACTIVE=1 bash "$ROOT/security/audit-firewall.sh" >/dev/null 2>&1; then
    echo "FAIL: firewall audit accepted inactive firewalld without another backend profile" >&2
    exit 1
else
    rc=$?
    [[ "$rc" -eq 2 ]] || { echo "FAIL: expected firewall insufficient-evidence exit 2, got $rc" >&2; exit 1; }
fi
bash "$ROOT/security/audit-auditd.sh" >/dev/null

# Negative tests: each auditor must reject missing evidence without mutation.
if PATH="$tmp/bin:/usr/bin:/bin" env -u AUDIT_RULES_DIR AUDIT_RULES_DIR="$tmp/missing" \
    AUDIT_RULES_FILE="$tmp/missing.rules" bash "$ROOT/security/audit-auditd.sh" >/dev/null 2>&1; then
    echo "FAIL: auditd audit accepted missing persistent-rule evidence" >&2
    exit 1
else
    rc=$?
    [[ "$rc" -eq 2 ]] || { echo "FAIL: expected auditd exit 2, got $rc" >&2; exit 1; }
fi

if grep -R -nE 'systemctl (disable|stop|mask|restart|start|enable)|firewall-cmd .*--(add|remove|reload|complete-reload)|(^|[[:space:]])(tee|install|mv|rm)[[:space:]]' \
    "$ROOT/security/audit-firewall.sh" "$ROOT/security/validate-ssh.sh" "$ROOT/security/audit-auditd.sh"; then
    echo "FAIL: mutating command pattern found in audit scripts" >&2
    exit 1
fi
echo "security host-audit fixture and negative checks: PASS"
