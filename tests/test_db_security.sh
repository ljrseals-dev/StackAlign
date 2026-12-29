#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# tests/test_db_security.sh -- credential-file and mysql argument boundaries.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
mkdir -m 700 "$TMP/bin"
printf '[client]\nuser=stackalign\npassword=fixture-secret-must-not-be-an-argument\n' > "$TMP/mysql.cnf"
chmod 600 "$TMP/mysql.cnf"
export TEST_TMP="$TMP"
export PATH="$TMP/bin:$PATH"

cat > "$TMP/bin/mysql" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$@" >> "$TEST_TMP/mysql.args"
for arg in "$@"; do
  case "$arg" in
    --execute=SHOW\ DATABASES\;) printf 'app_db\n'; exit 0 ;;
  esac
done
printf 'unexpected mysql query: %s\n' "$*" >&2
exit 64
MOCK
chmod 700 "$TMP/bin/mysql"

source "$ROOT/lib/db.sh"
# Inject only the client boundary; production execution remains unchanged.
_sa_db_client_available() { [[ -x "$TMP/bin/mysql" ]]; }
sa_exec() {
  local tool=$1
  shift
  [[ "${1-}" == -- ]] && shift
  "$TMP/bin/$tool" "$@"
}

export SA_MYSQL_DEFAULTS_FILE="$TMP/mysql.cnf"
sa_db_list | grep -q '^app_db$'
[[ "$(head -n 1 "$TMP/mysql.args")" == "--defaults-extra-file=$TMP/mysql.cnf" ]]
if grep -Fq 'fixture-secret-must-not-be-an-argument' "$TMP/mysql.args"; then
  echo "FAIL: database password appeared in mysql arguments" >&2
  exit 1
fi

# All invalid credential paths must fail before the fake client is invoked.
: > "$TMP/mysql.args"
ln -s "$TMP/mysql.cnf" "$TMP/mysql-link.cnf"
if SA_MYSQL_DEFAULTS_FILE="$TMP/mysql-link.cnf" sa_db_list >/dev/null 2>&1; then
  echo "FAIL: symlink defaults file accepted" >&2; exit 1
fi
[[ ! -s "$TMP/mysql.args" ]]

mkdir -m 700 "$TMP/credentials-dir"
cp "$TMP/mysql.cnf" "$TMP/credentials-dir/mysql.cnf"
chmod 600 "$TMP/credentials-dir/mysql.cnf"
ln -s "$TMP/credentials-dir" "$TMP/credentials-link"
if SA_MYSQL_DEFAULTS_FILE="$TMP/credentials-link/mysql.cnf" sa_db_list >/dev/null 2>&1; then
  echo "FAIL: defaults file through symlinked parent accepted" >&2; exit 1
fi
[[ ! -s "$TMP/mysql.args" ]]

for mode in 640 644 660 666 700; do
  chmod "$mode" "$TMP/mysql.cnf"
  if SA_MYSQL_DEFAULTS_FILE="$TMP/mysql.cnf" sa_db_list >/dev/null 2>&1; then
    echo "FAIL: defaults file mode $mode accepted" >&2; exit 1
  fi
  [[ ! -s "$TMP/mysql.args" ]]
done

chmod 600 "$TMP/mysql.cnf"
if SA_MYSQL_DEFAULTS_FILE=relative.cnf sa_db_list >/dev/null 2>&1; then
  echo "FAIL: relative defaults path accepted" >&2; exit 1
fi
[[ ! -s "$TMP/mysql.args" ]]
if SA_MYSQL_DEFAULTS_FILE="$TMP/missing.cnf" sa_db_list >/dev/null 2>&1; then
  echo "FAIL: missing defaults file accepted" >&2; exit 1
fi
[[ ! -s "$TMP/mysql.args" ]]

echo "database credential boundary tests: PASS"
