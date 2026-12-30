#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
#
# lib/config.sh -- INI parser. Written from master prompt v8 Part III.
# Parsed as data: never sourced, never eval'd.
#
# ASSUMPTIONS (the spec is silent; unmeasured design choices):
#   * one pair of surrounding double quotes around a value is stripped
#   * no inline-comment stripping (a '#' mid-line is part of the value)
# NOT IMPLEMENTED: the "(...) expansion from config values" bullet in the
# prompt is garbled in the source text; its syntax is unknown, so it is skipped.

declare -gA SA_CONF=()

_sa_config_error() {  # Clear partially parsed values on every failure.
  echo "$*" >&2
  SA_CONF=()
  return 1
}

_sa_config_key_allowed() {
  case "$1.$2" in
    meta.config_version|meta.allow_override|security.password_mode|security.passphrase_wordlist) return 0 ;;
    *) return 1 ;;
  esac
}
sa_config_load() {  # <file>
  local file=${1-} line n=0 section="" key val resolved metadata mode owner parent parent_metadata parent_mode parent_owner
  local -a dups=()
  local -A seen=()
  SA_CONF=()
  [ "$#" -eq 1 ] && [ -n "$file" ] || { _sa_config_error "config: usage: sa_config_load <file>"; return 1; }
  [[ $file == /* ]] || { _sa_config_error "config: path must be absolute"; return 1; }
  [ -f "$file" ] && [ ! -L "$file" ] && [ -r "$file" ] || {
    _sa_config_error "config: expected a readable regular non-symlink file: $file"; return 1;
  }
  resolved=$(/usr/bin/realpath -e -- "$file" 2>/dev/null) || {
    _sa_config_error "config: cannot resolve input path"; return 1;
  }
  [[ $resolved == "$file" ]] || {
    _sa_config_error "config: input path is not canonical or contains a symlink"; return 1;
  }
  parent=${file%/*}
  [ -n "$parent" ] || parent=/
  parent_metadata=$(/usr/bin/stat -c '%a %u' -- "$parent" 2>/dev/null) || {
    _sa_config_error "config: cannot inspect parent directory ownership and permissions"; return 1;
  }
  read -r parent_mode parent_owner <<< "$parent_metadata"
  [[ $parent_owner == "${EUID:-1}" || ( ${EUID:-1} -ne 0 && $parent_owner == 0 ) ]] && (( (8#$parent_mode & 022) == 0 )) || {
    _sa_config_error "config: parent directory must be owned by the effective user (or root for non-root inspection) and not group/world writable"; return 1;
  }
  metadata=$(/usr/bin/stat -c '%a %u' -- "$file" 2>/dev/null) || {
    _sa_config_error "config: cannot inspect input ownership and permissions"; return 1;
  }
  read -r mode owner <<< "$metadata"
  [[ $owner == "${EUID:-1}" || ( ${EUID:-1} -ne 0 && $owner == 0 ) ]] && (( (8#$mode & 022) == 0 )) || {
    _sa_config_error "config: input must be owned by the effective user (or root for non-root inspection) and not group/world writable"; return 1;
  }
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n+1))
    line=${line#"${line%%[![:space:]]*}"}   # ltrim
    line=${line%"${line##*[![:space:]]}"}   # rtrim
    case $line in ''|'#'*) continue ;; esac
    if [[ $line =~ ^\[([A-Za-z0-9_.-]+)\]$ ]]; then
      section=${BASH_REMATCH[1]}; continue
    fi
    if [[ $line =~ ^([A-Za-z0-9_.-]+)[[:space:]]*=[[:space:]]*(.*)$ ]]; then
      key=${BASH_REMATCH[1]}; val=${BASH_REMATCH[2]}
      if [ -z "$section" ]; then
        _sa_config_error "config:$n: key outside any section: $key"; return 1
      fi
      _sa_config_key_allowed "$section" "$key" || {
        _sa_config_error "config:$n: unknown key: $section.$key"; return 1
      }
      if [[ $val =~ ^\"(.*)\"$ ]]; then val=${BASH_REMATCH[1]}; fi
      if [ -n "${seen[$section.$key]+x}" ]; then dups+=("$n:$section.$key"); fi
      seen[$section.$key]=1
      SA_CONF[$section.$key]=$val       # last wins in storage
      continue
    fi
    _sa_config_error "config:$n: unparseable line"; return 1
  done < "$file"

  if [ "${SA_CONF[meta.config_version]-}" != 1 ]; then
    echo "config: [meta] config_version = 1 required (got '${SA_CONF[meta.config_version]-}')" >&2
    _sa_config_error "config: invalid or missing config_version"; return 1
  fi
  if [ -n "${SA_CONF[meta.allow_override]-}" ] && [[ ! ${SA_CONF[meta.allow_override]} =~ ^(0|1)$ ]]; then
    _sa_config_error "config: meta.allow_override must be 0 or 1"; return 1
  fi
  if [ -n "${SA_CONF[security.password_mode]-}" ]; then
    case ${SA_CONF[security.password_mode]} in
      machine|human-passphrase|human-legacy) ;;
      *) _sa_config_error "config: invalid security.password_mode"; return 1 ;;
    esac
  fi
  if [ -n "${SA_CONF[security.passphrase_wordlist]-}" ]; then
    local wl resolved
    wl=${SA_CONF[security.passphrase_wordlist]}
    [[ $wl == /* && $wl != *..* && $wl != *$'\n'* && $wl != *$'\r'* ]] || {
      _sa_config_error "config: security.passphrase_wordlist must be an absolute canonical path"; return 1
    }
    [ -f "$wl" ] && [ ! -L "$wl" ] || {
      _sa_config_error "config: security.passphrase_wordlist must be a regular non-symlink file"; return 1
    }
    resolved=$(/usr/bin/realpath -e -- "$wl" 2>/dev/null) || {
      _sa_config_error "config: cannot resolve security.passphrase_wordlist"; return 1
    }
    [[ $resolved == "$wl" ]] || {
      _sa_config_error "config: security.passphrase_wordlist is not canonical"; return 1
    }
  fi
  if [ "${#dups[@]}" -gt 0 ]; then
    local d
    if [ "${SA_CONF[meta.allow_override]-}" = 1 ]; then
      for d in "${dups[@]}"; do echo "config: WARNING duplicate key (last wins) at ${d}" >&2; done
    else
      for d in "${dups[@]}"; do echo "config: ERROR duplicate key at ${d}" >&2; done
      _sa_config_error "config: duplicate keys are not allowed"; return 1
    fi
  fi
  return 0
}

sa_config_get() {  # <section.key> [default]
  if [ -n "${SA_CONF[$1]+x}" ]; then printf '%s\n' "${SA_CONF[$1]}"
  elif [ $# -ge 2 ]; then printf '%s\n' "$2"
  else return 1; fi
}


# sa_config_write_atomic <absolute-path>
# Read configuration bytes from stdin and atomically replace a regular file.
# This primitive is schema-agnostic: callers must validate content before
# invoking it. The parent directory must already exist and be trusted.
#
# Cooperating writers are serialized with an atomic mkdir lock. A stale lock
# after SIGKILL is deliberately not auto-broken; an operator must inspect and
# remove it. This avoids guessing whether another writer is still active.
#
# Existing file mode and ownership are preserved. New files are owner-only
# (0600). Final-component symlinks and non-regular targets are refused.
# The temp file is created beside the target so rename stays on one filesystem.
# Atomic visibility is provided; power-loss durability/fsync is not promised.
sa_config_write_atomic() (
  local requested=${1-} parent base target lock tmp metadata uid gid mode parent_owner parent_mode resolved_parent
  local original_id="" current_id=""

  if [ "$#" -ne 1 ] || [[ ! $requested = /* ]]; then
    echo "config: usage: sa_config_write_atomic <absolute-path>" >&2
    exit 64
  fi

  parent=$(/usr/bin/dirname -- "$requested")
  base=$(/usr/bin/basename -- "$requested")
  case $base in ''|.|..) echo "config: invalid target basename" >&2; exit 64 ;; esac
  resolved_parent=$(/usr/bin/realpath -e -- "$parent" 2>/dev/null) || {
    echo "config: parent directory does not exist or is inaccessible" >&2
    exit 1
  }
  [[ $resolved_parent == "$parent" ]] || {
    echo "config: refusing non-canonical or symlinked parent path" >&2
    exit 1
  }
  parent=$resolved_parent
  read -r parent_mode parent_owner < <(/usr/bin/stat -c '%a %u' -- "$parent") || exit 1
  [[ $parent_owner == "${EUID:-1}" ]] && (( (8#$parent_mode & 022) == 0 )) || {
    echo "config: parent directory must be owned by the effective user and not group/world writable" >&2
    exit 1
  }
  target="$parent/$base"

  if [ -L "$target" ]; then
    echo "config: refusing symlink target: $target" >&2
    exit 1
  fi
  if [ -e "$target" ] && [ ! -f "$target" ]; then
    echo "config: refusing non-regular target: $target" >&2
    exit 1
  fi

  lock="$parent/.$base.stackalign.lock"
  if ! (umask 077; /usr/bin/mkdir -- "$lock") 2>/dev/null; then
    echo "config: writer lock exists; refusing concurrent or stale writer: $lock" >&2
    exit 75
  fi

  tmp=""
  _sa_config_write_cleanup() {
    [ -z "$tmp" ] || /usr/bin/rm -f -- "$tmp"
    /usr/bin/rmdir -- "$lock" 2>/dev/null || :
  }
  trap _sa_config_write_cleanup EXIT
  trap 'exit 1' HUP INT TERM

  if [ -e "$target" ]; then
    metadata=$(/usr/bin/stat -c '%u %g %a %d:%i' -- "$target") || exit 1
    read -r uid gid mode original_id <<< "$metadata"
    [[ $uid == "${EUID:-1}" ]] && (( (8#$mode & 022) == 0 )) || {
      echo "config: existing target must be owned by the effective user and not group/world writable" >&2
      exit 1
    }
  fi

  tmp=$(umask 077; /usr/bin/mktemp -- "$parent/.$base.stackalign.XXXXXX") || {
    echo "config: cannot create staged file in $parent" >&2
    exit 1
  }
  if ! /usr/bin/cat > "$tmp"; then
    echo "config: failed to write staged content" >&2
    exit 1
  fi

  if [ -n "$original_id" ]; then
    if ! /usr/bin/chown "$uid:$gid" -- "$tmp"; then
      echo "config: cannot preserve target ownership" >&2
      exit 1
    fi
    if ! /usr/bin/chmod "$mode" -- "$tmp"; then
      echo "config: cannot preserve target mode" >&2
      exit 1
    fi
    if [ -L "$target" ] || [ ! -f "$target" ]; then
      echo "config: target type changed while staging; refusing replacement" >&2
      exit 1
    fi
    current_id=$(/usr/bin/stat -c '%d:%i' -- "$target") || exit 1
    if [ "$current_id" != "$original_id" ]; then
      echo "config: target changed while staging; refusing replacement" >&2
      exit 1
    fi
  else
    if [ -e "$target" ] || [ -L "$target" ]; then
      echo "config: target appeared while staging; refusing replacement" >&2
      exit 1
    fi
    /usr/bin/chmod 0600 -- "$tmp" || exit 1
  fi

  if ! /usr/bin/mv -fT -- "$tmp" "$target"; then
    echo "config: atomic replacement failed" >&2
    exit 1
  fi
  tmp=""
  exit 0
)
