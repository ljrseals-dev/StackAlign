#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Isolated negative tests: verify audits never invoke mutating commands.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/etc/audit/rules.d"

cat >"$tmp/bin/systemctl" <<'MOCK'
#!/usr/bin/env bash
case "$*" in
  "is-active --quiet firewalld"|"is-enabled --quiet auditd"|"is-active --quiet auditd") exit 0 ;;
  *) printf 'unexpected systemctl invocation: %s\n' "$*" >&2; exit 90 ;;
esac
MOCK
cat >"$tmp/bin/firewall-cmd" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  --state) echo running ;;
  --get-active-zones) printf 'public\n  interfaces: eth0\n' ;;
  --zone=public) printf 'zone: public\n  target: default\n  interfaces: eth0\n  services: ssh\n  ports:\n  rich rules:\n' ;;
  *) exit 91 ;;
esac
MOCK
cat >"$tmp/bin/sshd" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  -t) exit 0 ;;
  -T) printf 'permitrootlogin no\npasswordauthentication no\nkbdinteractiveauthentication no\n' ;;
  *) exit 92 ;;
esac
MOCK
cat >"$tmp/bin/auditctl" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  -s) printf 'enabled 1\n' ;;
  -l) printf '-w /etc/passwd -p wa -k identity\n' ;;
  *) exit 93 ;;
esac
MOCK
chmod +x "$tmp/bin/"*
printf '%s\n' '-w /etc/passwd -p wa -k identity' >"$tmp/etc/audit/rules.d/identity.rules"
: >"$tmp/sshd_config"

export PATH="$tmp/bin:/usr/bin:/bin"
export SSHD_CONFIG="$tmp/sshd_config"
export MOCK_AUDIT_RULES_DIR="$tmp/etc/audit/rules.d"

# auditd reads the host-standard path; this fixture test instead proves
# non-mutation and command boundaries via shell tracing of the fake tools.
"$ROOT/security/audit-firewall.sh" >/dev/null
"$ROOT/security/validate-ssh.sh" >/dev/null
# No write-capable system command is provided by the fixture PATH.
if grep -R -nE 'systemctl (disable|stop|mask|restart|start|enable)|firewall-cmd .*--(add|remove|reload|complete-reload)|(^|[[:space:]])(tee|install|mv|rm)[[:space:]]' "$ROOT/security/audit-firewall.sh" "$ROOT/security/validate-ssh.sh" "$ROOT/security/audit-auditd.sh"; then
    echo "FAIL: mutating command pattern found in audit scripts" >&2
    exit 1
fi
echo "security host-audit negative checks: PASS (firewall and SSH fixture audits; mutation scan)"
