#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Read-only repository diagnostics. Network, GPG, journal and backup checks
# remain SKIP until their shared implementations are available.

_sa_repo_doc_escape() {
  local s=$1
  s=${s//\\/\\\\}; s=${s//\"/\\\"}
  s=${s//$'\n'/\\n}; s=${s//$'\r'/\\r}; s=${s//$'\t'/\\t}
  printf '%s' "$s"
}

_sa_repo_doc_unquote() {
  local value=$1
  if [[ ${value:0:1} == '"' ]]; then
    [[ ${value: -1} == '"' ]] || return 1
    value=${value:1:${#value}-2}
  fi
  printf '%s' "$value"
}
_sa_repo_doc_check() {
  local id=$1 title=$2 status=$3 detail=$4 hint=${5:-}
  REPO_DOC_IDS+=("$id"); REPO_DOC_TITLES+=("$title")
  REPO_DOC_STATUS+=("$status"); REPO_DOC_DETAILS+=("$detail")
  REPO_DOC_HINTS+=("$hint")
}


# Parse captured DNF/YUM repolist -v text without executing package-manager
# commands. Output is a normalized JSON object; unknown enabled state is null.
# Usage: sa_repo_parse_status_fixture <dnf|yum> <fixture-file>
sa_repo_parse_status_fixture() {
  [ "$#" -eq 2 ] || { echo "usage: sa_repo_parse_status_fixture <dnf|yum> <fixture-file>" >&2; return 64; }
  local backend=$1 file=$2
  case "$backend" in dnf|yum) ;; *) echo "repo fixture: backend must be dnf or yum" >&2; return 64 ;; esac
  [ -f "$file" ] && [ ! -L "$file" ] && [ -r "$file" ] || {
    echo "repo fixture: expected a readable regular non-symlink file" >&2; return 66;
  }
  awk -v backend="$backend" '
    function trim(s) { sub(/^[[:space:]]+/, "", s); sub(/[[:space:]]+$/, "", s); return s }
    function quote(s,    t) {
      t=s; gsub(/\\\\/, "\\\\\\\\", t); gsub(/"/, "\\\\\"", t)
      gsub(/\t/, "\\\\t", t); gsub(/\r/, "\\\\r", t); gsub(/\n/, "\\\\n", t)
      return "\"" t "\""
    }
    function emit(    en,src,health) {
      if (id == "") return
      if (count++) printf ","
      if (enabled == "") en="null"
      else {
        en=tolower(enabled)
        if (en ~ /^(1|yes|true|enabled)$/) en="true"
        else if (en ~ /^(0|no|false|disabled)$/) en="false"
        else en="null"
      }
      if (baseurl != "") src="baseurl"
      else if (metalink != "") src="metalink"
      else if (mirrors != "") src=(backend=="yum" ? "mirrorlist" : "mirrorlist")
      else src="unknown"
      health=(status=="" ? "unknown" : status)
      printf "{\"id\":%s,\"name\":%s,\"enabled\":%s,\"file\":%s,\"source\":%s,\"health\":%s}", quote(id), quote(name), en, (filename=="" ? "null" : quote(filename)), quote(src), quote(health)
    }
    BEGIN { print "{\"backend\":" quote(backend) ",\"repos\":["; }
    {
      line=$0
      p=index(line, ":")
      if (!p) next
      key=trim(substr(line,1,p-1)); value=trim(substr(line,p+1))
      if (key=="Repo-id") { emit(); id=value; name=enabled=filename=baseurl=metalink=mirrors=status=""; next }
      if (id=="") next
      if (key=="Repo-name") name=value
      else if (key=="Repo-enabled") enabled=value
      else if (key=="Repo-filename") filename=value
      else if (key=="Repo-baseurl") { if (value!="(none)") baseurl=value }
      else if (key=="Repo-metalink") { if (value!="(none)") metalink=value }
      else if (key=="Repo-mirrors") { if (value!="(none)") mirrors=value }
      else if (key=="Repo-status") status=value
    }
    END { emit(); print "]}" }
  ' "$file"
}


sa_repo_doctor() {
  local json=0 strict=0 section=repo arg
  while [ $# -gt 0 ]; do
    arg=$1; shift
    case $arg in
      --json) json=1 ;;
      --strict) strict=1 ;;
      --section) [ $# -gt 0 ] || { echo "doctor: --section needs a value" >&2; return 64; }; section=$1; shift ;;
      *) echo "doctor: unexpected argument: $arg" >&2; return 64 ;;
    esac
  done
  [ "$section" = repo ] || { echo "doctor: only --section repo is supported by this entry point" >&2; return 64; }

  local os_id=unknown os_version=unknown os_name=unknown arch backend=none backend_version=unknown os_release_file=${SA_OS_RELEASE_FILE:-/etc/os-release}
  local eol=false vault=false dir=${SA_YUM_REPOS_DIR:-/etc/yum.repos.d}
  local -a files=()
  local pass=0 warn=0 fail=0 skip=0 status
  local family version
  arch=$(uname -m 2>/dev/null || printf unknown)
  if [ ! -r "$os_release_file" ]; then
    printf 'repo doctor: OS release file is missing or unreadable: %s\n' "$os_release_file" >&2
    return 6
  fi
  # Parse only the required os-release fields as data. Never source an
  # overridable file: a crafted file must not execute code in this process.
  local os_release_line os_release_value
  while IFS= read -r os_release_line || [[ -n $os_release_line ]]; do
    os_release_line=${os_release_line%$'\r'}
    case "$os_release_line" in
      ID=*)
        os_release_value=${os_release_line#ID=}
        os_id=$(_sa_repo_doc_unquote "$os_release_value") || return 6
        ;;
      VERSION_ID=*)
        os_release_value=${os_release_line#VERSION_ID=}
        os_version=$(_sa_repo_doc_unquote "$os_release_value") || return 6
        ;;
      NAME=*)
        os_release_value=${os_release_line#NAME=}
        os_name=$(_sa_repo_doc_unquote "$os_release_value") || return 6
        ;;
    esac
  done < "$os_release_file"
  family=$os_id; version=$os_version
  case "$os_id" in
    centos) case "$os_version" in 7|7.*) family=centos-7; eol=true ;; 8|8.*) family=centos-8; eol=true ;; *) case "$os_name" in *"CentOS Stream"*) family=centos-stream ;; *) family=unknown ;; esac ;; esac ;;
    rhel|rocky|almalinux|ol) [ "$os_id" != ol ] || family=oraclelinux ;;
    *) family=unknown ;;
  esac
  if command -v dnf >/dev/null 2>&1; then
    backend=dnf
    if backend_version=$(dnf --version 2>/dev/null) && [ -n "$backend_version" ]; then
      backend_version=$(printf "%s\n" "$backend_version" | sed -n "1{s/[^0-9.].*$//;p;}")
    else
      backend=none; backend_version=unknown
    fi
  elif command -v yum >/dev/null 2>&1; then
    backend=yum
    if backend_version=$(yum --version 2>/dev/null) && [ -n "$backend_version" ]; then
      backend_version=$(printf "%s\n" "$backend_version" | sed -n "1{s/[^0-9.].*$//;p;}")
    else
      backend=none; backend_version=unknown
    fi
  fi
  [ -n "$backend_version" ] || backend_version=unknown

  REPO_DOC_IDS=(); REPO_DOC_TITLES=(); REPO_DOC_STATUS=()
  REPO_DOC_DETAILS=(); REPO_DOC_HINTS=()

  case "$family" in
    centos-7|centos-8)
      _sa_repo_doc_check REPO-001 "distribution support" WARN "$family is end-of-life; it is not a supported deployment target" "Use a currently supported EL-family release." ;;
    rhel|rocky|almalinux|centos-stream|oraclelinux)
      local major=${version%%.*}
      if [[ "$major" == 9 || "$major" == 10 ]] && [[ "$arch" == x86_64 ]]; then
        _sa_repo_doc_check REPO-001 "distribution support" PASS "$family $version, arch $arch"
      else
        _sa_repo_doc_check REPO-001 "distribution support" FAIL "unsupported release or architecture: $family $version, arch $arch" "StackAlign host support is EL9/EL10 x86_64; ARM64 is not yet an accepted deployment target."
      fi ;;
    *) _sa_repo_doc_check REPO-001 "distribution support" FAIL "unsupported distribution: $family $version" "Use a supported EL-family host." ;;
  esac
  if [ "$backend" = dnf ] || [ "$backend" = yum ]; then
    _sa_repo_doc_check REPO-002 "package backend" PASS "$backend $backend_version"
  else
    _sa_repo_doc_check REPO-002 "package backend" FAIL "neither dnf nor yum is executable" "Install the distribution package backend." 
  fi

  local syntax_bad=0 f count=0 enabled_total=0 had_nullglob=0
  if [ -L "$dir" ] || { [ -e "$dir" ] && { [ ! -d "$dir" ] || [ ! -r "$dir" ] || [ ! -x "$dir" ]; }; }; then
    syntax_bad=1
  elif [ -d "$dir" ]; then
    shopt -q nullglob && had_nullglob=1
    shopt -s nullglob
    files=("$dir"/*.repo)
    [ "$had_nullglob" -eq 1 ] || shopt -u nullglob
  fi
  for f in "${files[@]}"; do
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ]; then
      syntax_bad=1
      continue
    fi
    awk '
      BEGIN { sections=0 }
      /^[[:space:]]*([#;]|$)/ { next }
      /^[[:space:]]*\[[^][]+\][[:space:]]*$/ { sections++; next }
      /^[[:space:]]*enabled[[:space:]]*=/ {
        v=$0; sub(/^[^=]*=[[:space:]]*/, "", v); v=tolower(v)
        if (v !~ /^(0|no|false|1|yes|true)$/) bad=1
        if (!sections) bad=1
        next
      }
      /^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=/ { if (!sections) bad=1; next }
      { bad=1 }
      END { if (!sections) bad=1; exit bad }
    ' "$f" || syntax_bad=1
    count=$(awk '
      /^[[:space:]]*\[[^][]+\][[:space:]]*$/ { if (active && enabled !~ /^(0|no|false)$/) n++; active=1; enabled="1"; next }
      active && /^[[:space:]]*enabled[[:space:]]*=/ { v=$0; sub(/^[^=]*=[[:space:]]*/,"",v); v=tolower(v); if (v ~ /^(0|no|false)$/) enabled="0"; else if (v ~ /^(1|yes|true)$/) enabled="1"; else enabled="invalid" }
      END { if (active && enabled == "1") n++; print n+0 }
    ' "$f")
    enabled_total=$((enabled_total + count))
  done
  if [ "$syntax_bad" -ne 0 ]; then
    _sa_repo_doc_check REPO-003 "repo config syntax" FAIL "repository directory or one or more .repo files are unreadable, symlinked, or malformed" "Review repository directory permissions and stanza syntax before package operations."
  elif [ "${#files[@]}" -eq 0 ]; then
    _sa_repo_doc_check REPO-003 "repo config syntax" SKIP "no .repo files found"
  else
    _sa_repo_doc_check REPO-003 "repo config syntax" PASS "${#files[@]} files inspected"
  fi
  if [ "${enabled_total:-0}" -ge 1 ]; then
    _sa_repo_doc_check REPO-004 "enabled repos" PASS "$enabled_total enabled repo stanza(s)"
  else
    _sa_repo_doc_check REPO-004 "enabled repos" WARN "zero enabled repository stanzas detected" "Enable a trusted repository only after reviewing its signing-key policy."
  fi
  _sa_repo_doc_check REPO-005 "metadata reachability" SKIP "network checks are disabled; no metadata was refreshed" "Run an explicit repository validation command when implemented."
  _sa_repo_doc_check REPO-006 "GPG key verification" SKIP "shared repo-key verification interface is not wired" "Use the existing repository key verification workflow; no key was imported."
  case "$family" in
    centos-7)
      _sa_repo_doc_check REPO-007 "EOL handling" WARN "CentOS Linux 7 is EOL; Vault configuration is not verified" "Treat Vault as UNVERIFIED and use only a disposable test host." ;;
    centos-8)
      _sa_repo_doc_check REPO-007 "EOL handling" WARN "CentOS Linux 8 is EOL; repository migration is not verified" "Use a supported release; no Vault migration is implied." ;;
    *)
      _sa_repo_doc_check REPO-007 "EOL handling" PASS "host is not identified as CentOS Linux 7 or 8 EOL" ;;
  esac
  _sa_repo_doc_check REPO-008 "journal hygiene" SKIP "repository audit journal is not implemented"
  _sa_repo_doc_check REPO-009 "backup integrity" SKIP "repository backup manifests are not implemented"

  for status in "${REPO_DOC_STATUS[@]}"; do
    case $status in PASS) pass=$((pass+1));; WARN) warn=$((warn+1));; FAIL) fail=$((fail+1));; SKIP) skip=$((skip+1));; esac
  done
  local overall=PASS rc=0
  [ "$warn" -eq 0 ] || overall=WARN
  [ "$fail" -eq 0 ] || overall=FAIL
  if [ "$fail" -gt 0 ] || { [ "$strict" -eq 1 ] && [ "$warn" -gt 0 ]; }; then rc=2; fi

  if [ "$json" -eq 1 ]; then
    printf '{"schema":"stackalign.repo.doctor/v1","generated_at":"%s","host":{"family":"%s","version":"%s","arch":"%s","backend":"%s","eol":%s,"vault_eligible":%s},"summary":{"pass":%d,"warn":%d,"fail":%d,"skip":%d,"overall":"%s"},"checks":[' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$(_sa_repo_doc_escape "$family")" "$(_sa_repo_doc_escape "$version")" "$(_sa_repo_doc_escape "$arch")" "$backend" "$eol" "$vault" "$pass" "$warn" "$fail" "$skip" "$overall"
    local i
    for i in "${!REPO_DOC_IDS[@]}"; do
      [ "$i" -eq 0 ] || printf ','
      printf '{"id":"%s","title":"%s","status":"%s","details":{"detail":"%s"}' "${REPO_DOC_IDS[$i]}" "$(_sa_repo_doc_escape "${REPO_DOC_TITLES[$i]}")" "${REPO_DOC_STATUS[$i]}" "$(_sa_repo_doc_escape "${REPO_DOC_DETAILS[$i]}")"
      [ -z "${REPO_DOC_HINTS[$i]}" ] || printf ',"remediation_hint":"%s"' "$(_sa_repo_doc_escape "${REPO_DOC_HINTS[$i]}")"
      printf '}'
    done
    printf ']}\n'
  else
    echo "repo"
    local i
    for i in "${!REPO_DOC_IDS[@]}"; do
      printf '  [%s] %s %s (%s)\n' "${REPO_DOC_STATUS[$i]}" "${REPO_DOC_IDS[$i]}" "${REPO_DOC_TITLES[$i]}" "${REPO_DOC_DETAILS[$i]}"
    done
    printf '  summary: %d PASS, %d WARN, %d FAIL, %d SKIP\n' "$pass" "$warn" "$fail" "$skip"
  fi
  return "$rc"
}
