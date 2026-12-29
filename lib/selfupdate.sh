#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# lib/selfupdate.sh -- manual, opt-in CLI self-update and read-only fleet check.
#
# Contract (docs/RELEASE-TRUST.md):
#   * Nothing runs in the background. Every network call is an explicit command.
#   * A release is a tarball + SHA256SUMS + SHA256SUMS.sig. Authenticity comes from
#     a PINNED full primary-key fingerprint provisioned out-of-band, never from a
#     key or checksum served by the download host.
#   * Fail closed. Downgrades and expired metadata are refused.
#   * No telemetry. Only the installed version is read; nothing is reported.
#
# Exit codes: 0 ok | 1 failure | 2 blocked | 4 signature/key | 5 checksum
#             6 expired/missing metadata | 7 downgrade refused | 64 usage

: "${SA_TRUST_FPR_FILE:=/etc/stackalign/release-signing.fpr}"
: "${SA_TRUST_KEYRING:=/etc/stackalign/release-keyring.gpg}"
: "${SA_INSTALL_DIR:=/opt/stackalign}"

# Validate every path component without resolving through symlinks. When root
# is the caller, every component must be root-owned and not writable by
# group/other. A sticky, root-owned shared directory (for example /tmp) is
# permitted as an ancestor only.
_sa_su_path_chain() {
  local p="${1:-}" kind="${2:-file}" current="/" component owner mode perm stat_out
  local -a parts
  [[ "$p" == /* && "$p" != *//* && "$p" != */ ]] || return 1
  [[ ! "$p" =~ (^|/)\.\.?(/|$) ]] || return 1
  IFS=/ read -r -a parts <<< "$p"

  local last=$((${#parts[@]} - 1)) i
  for ((i=0; i<${#parts[@]}; i++)); do
    component="${parts[i]}"
    [[ -n "$component" ]] || continue
    current="${current%/}/$component"
    [ ! -L "$current" ] || return 1

    if (( i == last )); then
      if [[ "$kind" == file ]]; then
        [ -f "$current" ] || return 1
      else
        [ -d "$current" ] || return 1
      fi
    else
      [ -d "$current" ] || return 1
    fi

    if [ "$(id -u)" -eq 0 ]; then
      stat_out=$(stat -c '%u %a' -- "$current") || return 1
      read -r owner mode <<< "$stat_out"
      [ "$owner" = 0 ] || return 1
      perm=$((8#$mode))
      if (( (perm & 8#022) != 0 )); then
        # Sticky shared directories protect root-owned children from rename/unlink.
        if (( i == last )) || (( (perm & 8#1000) == 0 )); then
          return 1
        fi
      fi
    fi
  done
  return 0
}

_sa_su_trusted_path() {
  _sa_su_path_chain "${1:-}" "${2:-file}"
}

_sa_su_safe_install_dir() {
  local d="${SA_INSTALL_DIR:-}"
  [[ "$d" == /* && "$d" != "/" && "$d" != *//* && "$d" != */ ]] || return 1
  [[ ! "$d" =~ (^|/)\.\.?(/|$) ]] || return 1

  # Root must never be redirected to an arbitrary tree by an inherited env var.
  if [ "$(id -u)" -eq 0 ]; then
    case "$d" in
      /opt/*|/usr/local/*) ;;
      *) return 1 ;;
    esac
  fi
  _sa_su_path_chain "$d" dir
}

_sa_su_valid_version() { [[ "${1:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+([.+~-][A-Za-z0-9.]+)?$ ]]; }

# --- read-only: compare installed version to a version the operator names -------
# No network. Usage: sa_selfupdate_check [candidate_version]
sa_selfupdate_check() {
  local cur="${SA_VERSION:-unknown}" cand="${1:-}"
  echo "selfupdate: installed version $cur"
  if [ -z "$cand" ]; then
    echo "selfupdate: pass a candidate version to compare (no network call is made)"
    return 0
  fi
  _sa_su_valid_version "$cur" || { echo "selfupdate: installed version is unknown or invalid; refusing comparison" >&2; return 2; }
  _sa_su_valid_version "$cand" || { echo "selfupdate: invalid version" >&2; return 64; }
  if [ "$cand" = "$cur" ]; then echo "selfupdate: already at $cand"; return 0; fi
  if [ "$(printf '%s\n%s\n' "$cur" "$cand" | sort -V | head -n1)" = "$cand" ]; then
    echo "selfupdate: $cand is older than $cur; downgrade refused" >&2; return 7
  fi
  echo "selfupdate: $cand is newer; run: stackalign update self $cand --apply"
}

# Parse os-release as data. Never source a host-controlled file.
_sa_update_os_release_label() {
  local file=${1:-/etc/os-release} line value name="?" version="?"
  [ -r "$file" ] || { printf '%s %s' "$name" "$version"; return 0; }
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      NAME=*)
        value=${line#NAME=}
        value=${value#\"}; value=${value%\"}
        value=${value#\'}; value=${value%\'}
        name=$(printf '%s' "$value" | LC_ALL=C tr -cd '[:alnum:] ._()+-')
        ;;
      VERSION_ID=*)
        value=${line#VERSION_ID=}
        value=${value#\"}; value=${value%\"}
        value=${value#\'}; value=${value%\'}
        version=$(printf '%s' "$value" | LC_ALL=C tr -cd '[:alnum:] ._()+-')
        ;;
    esac
  done < "$file"
  printf '%s %s' "${name:-?}" "${version:-?}"
}

# --- read-only: list upgradeable packages across enabled repos (all EL distros) --
# Uses cached metadata only (-C) so it never refreshes repos or reaches the network.
sa_update_check_fleet() {
  command -v dnf >/dev/null 2>&1 || { echo "update check: dnf not found" >&2; return 1; }
  local rel="unknown"
  rel=$(_sa_update_os_release_label /etc/os-release)
  echo "=== UPDATE CHECK: $rel (read-only, cached metadata, no changes) ==="
  echo "-- enabled repositories --"
  dnf -C -q repolist --enabled 2>/dev/null || echo "  (no cached repo metadata; run dnf makecache yourself)"
  echo "-- upgradeable packages --"
  local out rc=0
  out=$(dnf -C -q check-update 2>/dev/null) || rc=$?
  case "$rc" in
    0)   echo "  none" ;;
    100) printf '%s\n' "$out" | sed 's/^/  /' ;;
    *)   echo "  check failed (status $rc); cached metadata may be absent" >&2; return 1 ;;
  esac
  echo "-- security advisories (cached) --"
  dnf -C -q updateinfo list security 2>/dev/null | sed 's/^/  /' || true
  echo "=== END CHECK (no StackAlign or package changes made) ==="
}

# --- mutating: verified self-update, only with explicit --apply -----------------
# Usage: sa_selfupdate_apply <version> <artifact_dir>
# <artifact_dir> must already hold stackalign-<ver>.tar.gz, SHA256SUMS, SHA256SUMS.sig.
# Download is NOT performed here: fetch the three files yourself, so the trust
# decision and the network step stay separate and auditable.
sa_selfupdate_apply() {
  local ver="${1:-}" dir="${2:-}"
  _sa_su_valid_version "$ver" || { echo "selfupdate: invalid version" >&2; return 64; }
  [[ "$dir" == /* && -d "$dir" && ! -L "$dir" ]] || { echo "selfupdate: artifact dir must be an absolute real directory" >&2; return 64; }

  local tarball="$dir/stackalign-$ver.tar.gz" sums="$dir/SHA256SUMS" sig="$dir/SHA256SUMS.sig"
  local f; for f in "$tarball" "$sums" "$sig" "$SA_TRUST_FPR_FILE" "$SA_TRUST_KEYRING"; do
    [ -f "$f" ] && [ ! -L "$f" ] || { echo "selfupdate: missing or non-regular file: $f" >&2; return 4; }
  done

  _sa_su_trusted_path "$dir" dir \
    || { echo "selfupdate: artifact directory path is unsafe" >&2; return 4; }
  _sa_su_trusted_path "$SA_TRUST_FPR_FILE" file && _sa_su_trusted_path "$SA_TRUST_KEYRING" file \
    || { echo "selfupdate: trust anchors must be non-symlink and safely owned/mode-controlled" >&2; return 4; }
  [ -d "$SA_INSTALL_DIR" ] || { echo "selfupdate: installation directory is missing: ${SA_INSTALL_DIR:-}" >&2; return 1; }
  _sa_su_safe_install_dir \
    || { echo "selfupdate: unsafe SA_INSTALL_DIR: ${SA_INSTALL_DIR:-}" >&2; return 64; }

  # Never downgrade.
  sa_selfupdate_check "$ver" >/dev/null || { local r=$?; [ "$r" -eq 0 ] || return "$r"; }
  if [ "$ver" = "${SA_VERSION:-}" ]; then echo "selfupdate: already at $ver"; return 0; fi

  # Pinned fingerprint: full 40-hex primary key, provisioned out-of-band.
  local pin; pin=$(tr -d ' \n' <"$SA_TRUST_FPR_FILE"); pin=${pin^^}
  [[ "$pin" =~ ^[0-9A-F]{40}$ ]] || { echo "selfupdate: pinned fingerprint is not a full 40-hex value" >&2; return 4; }

  # Signature over SHA256SUMS must be valid and made by exactly the pinned key.
  local status vrc=0
  status=$(gpgv --status-fd 1 --keyring "$SA_TRUST_KEYRING" "$sig" "$sums" 2>/dev/null) || vrc=$?
  [ "$vrc" -eq 0 ] || { echo "selfupdate: signature verification failed" >&2; return 4; }
  [ "$(printf '%s\n' "$status" | grep -c '^\[GNUPG:\] VALIDSIG ')" -eq 1 ] || { echo "selfupdate: expected exactly one valid signature" >&2; return 4; }
  printf '%s\n' "$status" | grep -q '^\[GNUPG:\] \(EXPKEYSIG\|REVKEYSIG\|BADSIG\|ERRSIG\)' && { echo "selfupdate: expired/revoked/bad key" >&2; return 4; }
  local prim; prim=$(printf '%s\n' "$status" | awk '/^\[GNUPG:\] VALIDSIG /{print toupper($NF)}')
  [ "$prim" = "$pin" ] || { echo "selfupdate: signing key does not match pinned fingerprint" >&2; return 4; }

  # Signed metadata freshness: exactly one '# expires: YYYY-MM-DDTHH:MM:SSZ'.
  [ "$(grep -c '^# expires: ' "$sums")" -eq 1 ] || { echo "selfupdate: missing or duplicate expiry metadata" >&2; return 6; }
  local exp now; exp=$(sed -n 's/^# expires: //p' "$sums")
  [[ "$exp" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || { echo "selfupdate: malformed expiry" >&2; return 6; }
  local parsed_exp
  parsed_exp=$(date -u -d "$exp" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null) || { echo "selfupdate: invalid calendar expiry" >&2; return 6; }
  [[ "$parsed_exp" == "$exp" ]] || { echo "selfupdate: invalid calendar expiry" >&2; return 6; }
  now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  [[ "$now" < "$exp" ]] || { echo "selfupdate: signed metadata expired" >&2; return 6; }

  # Exactly one checksum entry must name the tarball, and it must match.
  local base; base=$(basename -- "$tarball")
  [ "$(awk -v n="$base" '$2==n || $2=="*"n' "$sums" | wc -l)" -eq 1 ] || { echo "selfupdate: need exactly one checksum entry for $base" >&2; return 5; }
  local want got
  want=$(awk -v n="$base" '$2==n || $2=="*"n {print $1}' "$sums")
  got=$(sha256sum -- "$tarball" | awk '{print $1}')
  [ "$want" = "$got" ] || { echo "selfupdate: checksum mismatch" >&2; return 5; }

  # Stage, show what would change, require explicit confirmation.
  local stage; stage=$(mktemp -d) || return 1
  trap '[[ -n ${stage:-} ]] && rm -rf -- "$stage"' RETURN
  tar -xzf "$tarball" -C "$stage" --no-same-owner --no-same-permissions || { echo "selfupdate: extract failed" >&2; return 1; }
  local top; top=$(find "$stage" -mindepth 1 -maxdepth 1 -type d | head -n1)
  [ -n "$top" ] && [ -x "$top/bin/stackalign" ] || { echo "selfupdate: unexpected tarball layout" >&2; return 1; }
  # Refuse path traversal or symlinks escaping the stage directory.
  if find "$top" -type l | grep -q .; then echo "selfupdate: tarball contains symlinks; refusing" >&2; return 1; fi

  echo "selfupdate: verified $ver (signature, pin, expiry, checksum OK)"
  echo "selfupdate: files that would change in $SA_INSTALL_DIR:"
  diff -rq -- "$SA_INSTALL_DIR" "$top" 2>/dev/null | sed 's/^/  /' | head -n 50

  if [ "${YES:-0}" != "1" ]; then
    local ans; read -r -p "Install $ver over ${SA_VERSION:-current}? type 'yes' to continue: " ans
    [ "$ans" = "yes" ] || { echo "selfupdate: cancelled; no changes made"; return 1; }
  fi

  # Keep the previous version for rollback, then swap atomically.
  local prev="$SA_INSTALL_DIR.prev"
  rm -rf -- "$prev" && cp -a -- "$SA_INSTALL_DIR" "$prev" || { echo "selfupdate: could not save previous version" >&2; return 1; }
  local next="$SA_INSTALL_DIR.new"
  rm -rf -- "$next" && cp -a -- "$top" "$next" || return 1
  mv -T -- "$SA_INSTALL_DIR" "$SA_INSTALL_DIR.old" && mv -T -- "$next" "$SA_INSTALL_DIR" || {
    echo "selfupdate: swap failed; restoring" >&2
    [ -d "$SA_INSTALL_DIR.old" ] && mv -T -- "$SA_INSTALL_DIR.old" "$SA_INSTALL_DIR"; return 1; }
  rm -rf -- "$SA_INSTALL_DIR.old"
  if ! "$SA_INSTALL_DIR/bin/stackalign" version >/dev/null 2>&1; then
    echo "selfupdate: new version failed self-test; rolling back" >&2
    rm -rf -- "$SA_INSTALL_DIR" && mv -T -- "$prev" "$SA_INSTALL_DIR"; return 1
  fi
  echo "selfupdate: now at $ver; previous kept at $prev"
}
