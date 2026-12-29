#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# tests/test_selfupdate.sh -- isolated release-signature, archive, and install tests.
#
# Uses real GnuPG with throwaway keys and a temporary install root. No network,
# DNF package mutation, system paths, or production trust material is used.
set -uo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf -- "$T"' EXIT
mkdir -p "$T/bin" "$T/gpg"
chmod 700 "$T/gpg"
export GNUPGHOME="$T/gpg"
export PATH="$T/bin:$PATH"
source "$ROOT/lib/selfupdate.sh"

failures=0
checks=0
check_rc() {
    local name=$1 expected=$2 actual=$3
    checks=$((checks + 1))
    if [ "$actual" -eq "$expected" ]; then
        printf 'PASS %s\n' "$name"
    else
        printf 'FAIL %s (got rc=%s expected=%s)\n' "$name" "$actual" "$expected"
        failures=$((failures + 1))
    fi
}
check_eq() {
    local name=$1 expected=$2 actual=$3
    checks=$((checks + 1))
    if [ "$actual" = "$expected" ]; then
        printf 'PASS %s\n' "$name"
    else
        printf 'FAIL %s (got <%s> expected <%s>)\n' "$name" "$actual" "$expected"
        failures=$((failures + 1))
    fi
}
run_rc() {
    local rc=0
    "$@" >/dev/null 2>"$T/stderr" || rc=$?
    printf '%s' "$rc"
}

if ! command -v gpg >/dev/null 2>&1 || ! command -v gpgv >/dev/null 2>&1; then
    echo "FAIL: GnuPG is required; CI must install gnupg2 (suite cannot silently skip)"
    exit 1
fi
for tool in tar gzip sha256sum awk grep sed sort date find diff cp mv rm mktemp; do
    command -v "$tool" >/dev/null 2>&1 || { echo "FAIL: required tool missing: $tool"; exit 1; }
done

# Create independent release and attacker keys; use a real detached signature.
gpg --batch --quiet --pinentry-mode loopback --passphrase '' \
    --quick-generate-key "StackAlign Release Test <release@test.invalid>" ed25519 sign never
gpg --batch --quiet --pinentry-mode loopback --passphrase '' \
    --quick-generate-key "Untrusted Test <attacker@test.invalid>" ed25519 sign never
FPR=$(gpg --batch --with-colons --fingerprint release@test.invalid | awk -F: '$1=="fpr"{print $10; exit}')
EVIL_FPR=$(gpg --batch --with-colons --fingerprint attacker@test.invalid | awk -F: '$1=="fpr"{print $10; exit}')
gpg --batch --export "$FPR" > "$T/trusted.gpg"
gpg --batch --export "$EVIL_FPR" > "$T/attacker.gpg"
printf '%s\n' "$FPR" > "$T/pinned.fpr"

# All release fixtures are created under a throwaway root.
VER=1.2.3
BASE="stackalign-$VER"
ARTIFACT="$BASE.tar.gz"
EXPIRY=2099-01-01T00:00:00Z
make_tree() {
    local root=$1 version=$2
    mkdir -p "$root/$BASE/bin" "$root/$BASE/lib"
    cat > "$root/$BASE/bin/stackalign" <<'STUB'
#!/usr/bin/env bash
[ "${1:-}" = version ] && exit 0
exit 0
STUB
    chmod 755 "$root/$BASE/bin/stackalign"
    printf 'fixture library for %s\n' "$version" > "$root/$BASE/lib/fixture.txt"
}
make_bundle() {
    local dir=$1 expiry=$2 signer=${3:-$FPR}
    rm -rf -- "$dir"
    mkdir -p "$dir/tree"
    make_tree "$dir/tree" "$VER"
    tar -czf "$dir/$ARTIFACT" -C "$dir/tree" "$BASE"
    {
        printf '# expires: %s\n' "$expiry"
        (cd "$dir" && sha256sum -- "$ARTIFACT")
    } > "$dir/SHA256SUMS"
    gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' \
        --local-user "$signer" --detach-sign --output "$dir/SHA256SUMS.sig" "$dir/SHA256SUMS"
}
prepare_install() {
    SA_INSTALL_DIR="$T/install"
    export SA_INSTALL_DIR
    rm -rf -- "$SA_INSTALL_DIR" "$SA_INSTALL_DIR.prev" "$SA_INSTALL_DIR.new" "$SA_INSTALL_DIR.old"
    mkdir -p "$SA_INSTALL_DIR/bin" "$SA_INSTALL_DIR/lib"
    cat > "$SA_INSTALL_DIR/bin/stackalign" <<'OLD'
#!/usr/bin/env bash
[ "${1:-}" = version ] && exit 0
exit 0
OLD
    chmod 755 "$SA_INSTALL_DIR/bin/stackalign"
    printf 'old installation\n' > "$SA_INSTALL_DIR/lib/old.txt"
    SA_VERSION=1.2.2
    export SA_VERSION
    SA_TRUST_FPR_FILE="$T/pinned.fpr"
    SA_TRUST_KEYRING="$T/trusted.gpg"
    rm -f -- "$SA_TRUST_FPR_FILE" "$T/pinned.fpr.real"
    printf '%s\\n' "$FPR" > "$SA_TRUST_FPR_FILE"
    gpg --batch --export "$FPR" > "$SA_TRUST_KEYRING"
    export SA_TRUST_FPR_FILE SA_TRUST_KEYRING
}
apply_rc() {
    local dir=$1 version=${2:-$VER} yes=${3:-1} rc=0
    YES=$yes sa_selfupdate_apply "$version" "$dir" >"$T/stdout" 2>"$T/stderr" || rc=$?
    if [ "$rc" -eq 4 ]; then cat "$T/stderr" >&2; fi
    printf '%s' "$rc"
}

# Version syntax and comparison boundaries.
check_rc "accepts stable semantic version" 0 "$(run_rc _sa_su_valid_version 1.2.3)"
check_rc "accepts prerelease/build suffix syntax" 0 "$(run_rc _sa_su_valid_version 1.2.3-rc.1)"
check_rc "rejects missing patch component" 1 "$(run_rc _sa_su_valid_version 1.2)"
check_rc "rejects shell metacharacters in version" 1 "$(run_rc _sa_su_valid_version '1.2.3;touch')"
check_rc "rejects leading option-like version" 1 "$(run_rc _sa_su_valid_version --help)"
SA_VERSION=1.2.3
check_rc "same version is a no-op" 0 "$(run_rc sa_selfupdate_check 1.2.3)"
check_rc "older version is refused" 7 "$(run_rc sa_selfupdate_check 1.2.2)"
check_rc "newer version is offered without mutation" 0 "$(run_rc sa_selfupdate_check 1.2.4)"
check_rc "invalid candidate returns usage" 64 "$(run_rc sa_selfupdate_check nope)"
SA_VERSION=unknown
check_rc "unknown installed version fails closed" 2 "$(run_rc sa_selfupdate_check 1.2.4)"
SA_VERSION=1.2.2

# CLI contract: self-update is dry-run by default and apply requires both arguments.
cli_out=$(bash "$ROOT/bin/stackalign" update self 1.2.4 2>"$T/cli.err")
cli_rc=$?
check_rc "CLI self-update defaults to read-only check" 0 "$cli_rc"
case "$cli_out" in *"re-run with --apply"*) check_eq "CLI advertises explicit apply step" yes yes ;; *) check_eq "CLI advertises explicit apply step" yes no ;; esac
check_rc "CLI apply without artifact directory is usage error" 64 "$(run_rc bash "$ROOT/bin/stackalign" update self 1.2.4 --apply)"
check_rc "CLI rejects missing candidate version" 64 "$(run_rc bash "$ROOT/bin/stackalign" update self)"

# Read-only fleet check: dnf is stubbed and every invocation is recorded.
cat > "$T/bin/dnf" <<'DNF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$DNF_CALLS"
case "$*" in
  *"repolist"*) printf 'repoid repo-name\nbaseos BaseOS\n'; exit 0 ;;
  *"check-update"*) printf 'bash.x86_64 5.1 repo\n'; exit 100 ;;
  *"updateinfo"*) printf 'RHSA-test security\n'; exit 0 ;;
  *) exit 2 ;;
esac
DNF
chmod 755 "$T/bin/dnf"
export DNF_CALLS="$T/dnf.calls"
: > "$DNF_CALLS"
check_rc "fleet check accepts dnf check-update status 100" 0 "$(run_rc sa_update_check_fleet)"
if grep -q -- '-C' "$DNF_CALLS" && ! grep -Eq '(^| )(-y|--refresh|upgrade|install)( |$)' "$DNF_CALLS"; then
    check_eq "fleet check uses cached read-only DNF arguments" yes yes
else
    check_eq "fleet check uses cached read-only DNF arguments" yes no
fi
: > "$DNF_CALLS"
cat > "$T/bin/dnf" <<'DNF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$DNF_CALLS"
case "$*" in *"repolist"*) exit 0;; *"check-update"*) exit 42;; *) exit 0;; esac
DNF
chmod 755 "$T/bin/dnf"
check_rc "fleet check reports check-update operational failure" 1 "$(run_rc sa_update_check_fleet)"
rm -f "$T/bin/dnf"

# Host os-release is data, never shell input.
printf 'NAME="Safe Enterprise Linux"\nVERSION_ID="9.4"\nUNTRUSTED=$(touch %s)\n' "$T/os-release-pwned" > "$T/os-release"
os_label=$(_sa_update_os_release_label "$T/os-release")
check_eq "os-release label is parsed as data" "Safe Enterprise Linux 9.4" "$os_label"
check_eq "os-release command substitution is not executed" no "$([ -e "$T/os-release-pwned" ] && echo yes || echo no)"

# A valid release must verify and install; the old tree is retained for rollback.
make_bundle "$T/valid" "$EXPIRY"
prepare_install
check_rc "valid signed release installs" 0 "$(apply_rc "$T/valid")"
check_eq "new install contains release fixture" yes "$([ -f "$SA_INSTALL_DIR/lib/fixture.txt" ] && echo yes || echo no)"
check_eq "previous install is retained" yes "$([ -f "$SA_INSTALL_DIR.prev/lib/old.txt" ] && echo yes || echo no)"

# Verification failures must happen before the installation tree changes.
assert_unchanged() {
    local label=$1 expected=$2 dir=$3
    prepare_install
    local before
    before=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
    local rc
    rc=$(apply_rc "$dir")
    check_rc "$label" "$expected" "$rc"
    local after
    after=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
    check_eq "$label leaves current install untouched" "$before" "$after"
}
make_bundle "$T/expired" 2000-01-01T00:00:00Z
assert_unchanged "expired signed metadata is rejected" 6 "$T/expired"
make_bundle "$T/malformed-expiry" 2099-99-99T00:00:00Z
assert_unchanged "invalid calendar expiry is rejected" 6 "$T/malformed-expiry"
make_bundle "$T/attacker" "$EXPIRY" "$EVIL_FPR"
assert_unchanged "untrusted signer is rejected" 4 "$T/attacker"

make_bundle "$T/bad-hash" "$EXPIRY"
printf 'tampered\n' >> "$T/bad-hash/$ARTIFACT"
assert_unchanged "artifact checksum mismatch is rejected" 5 "$T/bad-hash"

make_bundle "$T/no-entry" "$EXPIRY"
awk -v n="$ARTIFACT" '$2!=n && $2!="*"n' "$T/no-entry/SHA256SUMS" > "$T/no-entry/SHA256SUMS.tmp"
mv "$T/no-entry/SHA256SUMS.tmp" "$T/no-entry/SHA256SUMS"
gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$FPR" \
    --detach-sign --output "$T/no-entry/SHA256SUMS.sig" "$T/no-entry/SHA256SUMS"
assert_unchanged "missing artifact checksum entry is rejected" 5 "$T/no-entry"

make_bundle "$T/duplicate-entry" "$EXPIRY"
cat "$T/duplicate-entry/SHA256SUMS" >> "$T/duplicate-entry/SHA256SUMS.tmp"
# Keep one expiry declaration and duplicate only the digest row.
{ head -n 1 "$T/duplicate-entry/SHA256SUMS"; tail -n 1 "$T/duplicate-entry/SHA256SUMS"; tail -n 1 "$T/duplicate-entry/SHA256SUMS"; } > "$T/duplicate-entry/SHA256SUMS.tmp"
mv "$T/duplicate-entry/SHA256SUMS.tmp" "$T/duplicate-entry/SHA256SUMS"
gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$FPR" \
    --detach-sign --output "$T/duplicate-entry/SHA256SUMS.sig" "$T/duplicate-entry/SHA256SUMS"
assert_unchanged "duplicate artifact checksum entries are rejected" 5 "$T/duplicate-entry"

make_bundle "$T/duplicate-expiry" "$EXPIRY"
{ printf '# expires: %s\n' "$EXPIRY"; cat "$T/duplicate-expiry/SHA256SUMS"; } > "$T/duplicate-expiry/SHA256SUMS.tmp"
mv "$T/duplicate-expiry/SHA256SUMS.tmp" "$T/duplicate-expiry/SHA256SUMS"
gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$FPR" \
    --detach-sign --output "$T/duplicate-expiry/SHA256SUMS.sig" "$T/duplicate-expiry/SHA256SUMS"
assert_unchanged "duplicate expiry declarations are rejected" 6 "$T/duplicate-expiry"

make_bundle "$T/bad-pin" "$EXPIRY"
prepare_install
printf 'NOT-A-FULL-FINGERPRINT\n' > "$SA_TRUST_FPR_FILE"
check_rc "malformed pinned fingerprint is rejected" 4 "$(apply_rc "$T/bad-pin")"

make_bundle "$T/missing-sig" "$EXPIRY"
rm "$T/missing-sig/SHA256SUMS.sig"
prepare_install
check_rc "missing detached signature is rejected" 4 "$(apply_rc "$T/missing-sig")"

# Input path and version validation must not touch the installation.
prepare_install
check_rc "relative artifact directory is rejected" 64 "$(run_rc sa_selfupdate_apply "$VER" relative/path)"
check_rc "symlink artifact directory is rejected" 64 "$(run_rc sa_selfupdate_apply "$VER" "$T/link")"
ln -s "$T/valid" "$T/link"
check_rc "symlinked artifact directory is rejected" 64 "$(run_rc sa_selfupdate_apply "$VER" "$T/link")"
check_rc "invalid release version is rejected" 64 "$(run_rc sa_selfupdate_apply '../1.2.3' "$T/valid")"

# Operator cancellation must leave the live install unchanged.
prepare_install
before=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
printf 'no\n' | YES=0 sa_selfupdate_apply "$VER" "$T/valid" >"$T/stdout" 2>"$T/stderr"
cancel_rc=$?
check_rc "operator cancellation returns failure without applying" 1 "$cancel_rc"
after=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
check_eq "cancelled install leaves live tree unchanged" "$before" "$after"

# Refuse links and traversal in archives before any live-tree mutation.
make_bundle "$T/symlink-archive" "$EXPIRY"
mkdir -p "$T/linktree/$BASE/bin" "$T/linktree/$BASE/lib"
cp "$T/symlink-archive/tree/$BASE/bin/stackalign" "$T/linktree/$BASE/bin/stackalign"
ln -s /etc/passwd "$T/linktree/$BASE/lib/escape"
tar -czf "$T/symlink-archive/$ARTIFACT" -C "$T/linktree" "$BASE"
{ printf '# expires: %s\n' "$EXPIRY"; sha256sum "$T/symlink-archive/$ARTIFACT"; } > "$T/symlink-archive/SHA256SUMS"
gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$FPR" \
    --detach-sign --output "$T/symlink-archive/SHA256SUMS.sig" "$T/symlink-archive/SHA256SUMS"
prepare_install
check_rc "archive containing symlink is rejected" 1 "$(apply_rc "$T/symlink-archive")"
check_eq "symlink archive cannot replace live install" yes "$([ -f "$SA_INSTALL_DIR/lib/old.txt" ] && echo yes || echo no)"

# A new CLI that fails its post-install self-test must restore the previous tree.
make_bundle "$T/bad-selftest" "$EXPIRY"
cat > "$T/bad-selftest/tree/$BASE/bin/stackalign" <<'BAD'
#!/usr/bin/env bash
exit 1
BAD
chmod 755 "$T/bad-selftest/tree/$BASE/bin/stackalign"
tar -czf "$T/bad-selftest/$ARTIFACT" -C "$T/bad-selftest/tree" "$BASE"
{ printf '# expires: %s\n' "$EXPIRY"; sha256sum "$T/bad-selftest/$ARTIFACT"; } > "$T/bad-selftest/SHA256SUMS"
gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$FPR" \
    --detach-sign --output "$T/bad-selftest/SHA256SUMS.sig" "$T/bad-selftest/SHA256SUMS"
prepare_install
check_rc "failed new CLI self-test reports failure" 1 "$(apply_rc "$T/bad-selftest")"
check_eq "failed self-test restores previous executable" yes "$([ -f "$SA_INSTALL_DIR/lib/old.txt" ] && echo yes || echo no)"
check_eq "failed self-test does not leave new tree active" no "$([ -f "$SA_INSTALL_DIR/lib/fixture.txt" ] && echo yes || echo no)"

# Missing or symlinked trust files and artifact files are rejected before mutation.
make_bundle "$T/trust-file-check" "$EXPIRY"
prepare_install
mv "$T/trust-file-check/SHA256SUMS.sig" "$T/trust-file-check/SHA256SUMS.sig.real"
ln -s "$T/trust-file-check/SHA256SUMS.sig.real" "$T/trust-file-check/SHA256SUMS.sig"
check_rc "symlinked detached signature is rejected" 4 "$(apply_rc "$T/trust-file-check")"
rm "$T/trust-file-check/SHA256SUMS.sig"
mv "$T/trust-file-check/SHA256SUMS.sig.real" "$T/trust-file-check/SHA256SUMS.sig"
prepare_install
mv "$T/pinned.fpr" "$T/pinned.fpr.real"
ln -s "$T/pinned.fpr.real" "$T/pinned.fpr"
check_rc "symlinked trust fingerprint is rejected" 4 "$(apply_rc "$T/trust-file-check")"

# An absent installation directory is not silently initialized or overwritten.
prepare_install
rm -rf "$SA_INSTALL_DIR"
check_rc "missing installation root fails safely" 1 "$(apply_rc "$T/valid")"
check_eq "missing installation root remains absent" no "$([ -e "$SA_INSTALL_DIR" ] && echo yes || echo no)"

# A second application of the same version is a no-op and does not rewrite files.
prepare_install
SA_VERSION="$VER"
export SA_VERSION
before=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
check_rc "already-installed version is a no-op" 0 "$(apply_rc "$T/valid")"
after=$(sha256sum "$SA_INSTALL_DIR/lib/old.txt" | awk '{print $1}')
check_eq "same-version apply preserves installation" "$before" "$after"

printf '\nSelf-update test summary: %s checks, %s failures\n' "$checks" "$failures"
[ "$failures" -eq 0 ] || exit 1
