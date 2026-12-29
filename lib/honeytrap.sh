#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Honey Trap: stage read-only audit/Fail2Ban configuration; never activate services.

SA_ROOT=${SA_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)}
TRAP_DIR=${TRAP_DIR:-/etc/stackalign/traps}
TRAP_FILE=${TRAP_FILE:-$TRAP_DIR/root_ssh_backup.key}
TRIGGER_SCRIPT=${TRIGGER_SCRIPT:-/usr/local/sbin/stackalign-honeytrap-trigger.sh}
AUDIT_RULE_DEST=${AUDIT_RULE_DEST:-/etc/audit/rules.d/stackalign-honeytrap.rules}
AUDIT_PLUGIN_DEST=${AUDIT_PLUGIN_DEST:-/etc/audit/plugins.d/stackalign-honeytrap.conf}
FAIL2BAN_FILTER_DEST=${FAIL2BAN_FILTER_DEST:-/etc/fail2ban/filter.d/stackalign-honeytrap.conf}
FAIL2BAN_JAIL_DEST=${FAIL2BAN_JAIL_DEST:-/etc/fail2ban/jail.d/stackalign-honeytrap.conf}
DESKTOP_TRIGGER_SCRIPT=${DESKTOP_TRIGGER_SCRIPT:-/usr/local/sbin/stackalign-desktop-trigger.sh}
AUDIT_DESKTOP_DEST=${AUDIT_DESKTOP_DEST:-/etc/audit/rules.d/stackalign-desktop-honeytrap.rules}
AUDIT_DESKTOP_PLUGIN_DEST=${AUDIT_DESKTOP_PLUGIN_DEST:-/etc/audit/plugins.d/stackalign-desktop-honeytrap.conf}
HONEYTRAP_X11_DIR=${HONEYTRAP_X11_DIR:-/tmp/.X11-unix}
HONEYTRAP_MODELS_DIR=${HONEYTRAP_MODELS_DIR:-/var/lib/llm-models}
HONEYTRAP_UPLOADS_DIR=${HONEYTRAP_UPLOADS_DIR:-/var/www/html/uploads}
HONEYTRAP_SENSES_DIR=${HONEYTRAP_SENSES_DIR:-/run/5-senses}

_honeytrap_die() { printf 'honeytrap: %s\n' "$*" >&2; return 1; }
_honeytrap_require_root() {
  [[ ${MOCK_SYSTEM:-0} == 1 ]] && return 0
  [[ $(id -u) -eq 0 ]] || { _honeytrap_die "staging system audit configuration requires root"; return 1; }
}
_honeytrap_paths_validate() {
  if [[ ${MOCK_SYSTEM:-0} != 1 ]]; then
    [[ $TRAP_DIR == /etc/stackalign/traps &&
       $TRAP_FILE == /etc/stackalign/traps/root_ssh_backup.key &&
       $TRIGGER_SCRIPT == /usr/local/sbin/stackalign-honeytrap-trigger.sh &&
       $AUDIT_RULE_DEST == /etc/audit/rules.d/stackalign-honeytrap.rules &&
       $AUDIT_PLUGIN_DEST == /etc/audit/plugins.d/stackalign-honeytrap.conf &&
       $FAIL2BAN_FILTER_DEST == /etc/fail2ban/filter.d/stackalign-honeytrap.conf &&
       $FAIL2BAN_JAIL_DEST == /etc/fail2ban/jail.d/stackalign-honeytrap.conf &&
       $DESKTOP_TRIGGER_SCRIPT == /usr/local/sbin/stackalign-desktop-trigger.sh &&
       $AUDIT_DESKTOP_DEST == /etc/audit/rules.d/stackalign-desktop-honeytrap.rules &&
       $AUDIT_DESKTOP_PLUGIN_DEST == /etc/audit/plugins.d/stackalign-desktop-honeytrap.conf ]] ||
      { _honeytrap_die "privileged destination overrides are not allowed"; return 1; }
  fi
}
_honeytrap_safe_path() {
  local path=$1 canonical
  [[ $path == /* && $path != *[[:cntrl:]]* && ! $path =~ (^|/)\.\.(/|$) ]] || return 1
  canonical=$(/usr/bin/realpath -m -- "$path" 2>/dev/null) || return 1
  [[ $canonical == "$path" ]]
}
_honeytrap_root_chain_safe() {
  local path=$1 current=/ part owner mode
  local -a parts=()
  owner=$(/usr/bin/stat -c %u -- /) || return 1
  mode=$(/usr/bin/stat -c %a -- /) || return 1
  [[ $owner == 0 && $((8#$mode & 022)) -eq 0 ]] || { _honeytrap_die "root path component is not safely owned/mode-protected"; return 1; }
  IFS=/ read -r -a parts <<< "$path"
  for part in "${parts[@]}"; do
    [[ -n $part ]] || continue
    current="${current%/}/$part"
    [[ -d $current && ! -L $current ]] || { _honeytrap_die "path component is not a real directory: $current"; return 1; }
    owner=$(/usr/bin/stat -c %u -- "$current") || return 1
    mode=$(/usr/bin/stat -c %a -- "$current") || return 1
    [[ $owner == 0 && $((8#$mode & 022)) -eq 0 ]] || { _honeytrap_die "path component must be root-owned and not group/world writable: $current"; return 1; }
  done
}
_honeytrap_prepare_dir() {
  local dir=$1 canonical mode perm
  _honeytrap_safe_path "$dir" || { _honeytrap_die "non-canonical or symlinked directory path: $dir"; return 1; }
  if [[ ! -e $dir ]]; then /usr/bin/install -d -m 0700 -- "$dir" || return 1; fi
  [[ -d $dir && ! -L $dir ]] || { _honeytrap_die "directory is not a real directory: $dir"; return 1; }
  canonical=$(/usr/bin/realpath -e -- "$dir" 2>/dev/null) || return 1
  [[ $canonical == "$dir" ]] || { _honeytrap_die "directory ancestry contains a symlink: $dir"; return 1; }
  if [[ ${MOCK_SYSTEM:-0} != 1 ]]; then
    _honeytrap_root_chain_safe "$dir" || return 1
    mode=$(/usr/bin/stat -c %a -- "$dir") || return 1
    perm=$((8#$mode))
    [[ $((perm & 022)) -eq 0 ]] || { _honeytrap_die "directory must not be group/world writable: $dir"; return 1; }
  fi
}
_honeytrap_install_file() {
  local src=$1 dest=$2 mode=$3 dir tmp canonical owner actual_mode
  [[ -f $src && ! -L $src && -r $src ]] || { _honeytrap_die "source is not a readable regular file: $src"; return 1; }
  dir=${dest%/*}
  _honeytrap_safe_path "$dest" && _honeytrap_safe_path "$dir" || { _honeytrap_die "unsafe destination path: $dest"; return 1; }
  if [[ ! -e $dir ]]; then /usr/bin/mkdir -p -- "$dir" || return 1; fi
  [[ -d $dir && ! -L $dir ]] || { _honeytrap_die "destination parent is not a real directory: $dir"; return 1; }
  canonical=$(/usr/bin/realpath -e -- "$dir" 2>/dev/null) || return 1
  [[ $canonical == "$dir" ]] || { _honeytrap_die "destination parent ancestry contains a symlink: $dir"; return 1; }
  if [[ ${MOCK_SYSTEM:-0} != 1 ]]; then
    _honeytrap_root_chain_safe "$dir" || return 1
  fi
  if [[ -e $dest || -L $dest ]]; then
    [[ -f $dest && ! -L $dest ]] || { _honeytrap_die "refusing symlink or non-regular destination: $dest"; return 1; }
    /usr/bin/cmp -s -- "$src" "$dest" || { _honeytrap_die "refusing to overwrite an existing non-identical file: $dest"; return 1; }
    actual_mode=$(/usr/bin/stat -c %a -- "$dest") || return 1
    [[ $actual_mode == "$mode" ]] || { _honeytrap_die "existing file has unexpected mode ($actual_mode): $dest"; return 1; }
    if [[ ${MOCK_SYSTEM:-0} != 1 ]]; then
      owner=$(/usr/bin/stat -c %u -- "$dest") || return 1
      [[ $owner == 0 ]] || { _honeytrap_die "existing file is not root-owned: $dest"; return 1; }
    fi
    return 0
  fi
  tmp=$(/usr/bin/mktemp "$dir/.stackalign-honeytrap.XXXXXX") || return 1
  if ! /usr/bin/install -m "$mode" -- "$src" "$tmp"; then /usr/bin/rm -f -- "$tmp"; return 1; fi
  if [[ ${MOCK_SYSTEM:-0} != 1 ]]; then /usr/bin/chown root:root -- "$tmp" || { /usr/bin/rm -f -- "$tmp"; return 1; }; fi
  /usr/bin/mv -fT -- "$tmp" "$dest" || { /usr/bin/rm -f -- "$tmp"; return 1; }
}
_honeytrap_temp_file() {
  local path=$1 content=$2
  printf '%s\n' "$content" > "$path"
}

install_honeytrap() {
  _honeytrap_require_root || return 1
  _honeytrap_paths_validate || return 1
  _honeytrap_prepare_dir "$TRAP_DIR" || return 1

  local tmp rules plugin
  tmp=$(/usr/bin/mktemp "$TRAP_DIR/.decoy.XXXXXX") || return 1
  printf '%s\n' 'STACKALIGN HONEYTRAP DECOY — NOT A PRIVATE KEY' 'This synthetic marker is not a credential.' > "$tmp"
  if ! _honeytrap_install_file "$tmp" "$TRAP_FILE" 400; then /usr/bin/rm -f -- "$tmp"; return 1; fi
  /usr/bin/rm -f -- "$tmp"

  _honeytrap_install_file "$SA_ROOT/scripts/honeytrap-trigger.sh" "$TRIGGER_SCRIPT" 700 || return 1
  _honeytrap_install_file "$SA_ROOT/config/fail2ban/filter.d/stackalign-honeytrap.conf" "$FAIL2BAN_FILTER_DEST" 644 || return 1
  _honeytrap_install_file "$SA_ROOT/config/fail2ban/jail.d/stackalign-honeytrap.conf" "$FAIL2BAN_JAIL_DEST" 644 || return 1

  rules=$(/usr/bin/mktemp "$TRAP_DIR/.rules.XXXXXX") || return 1
  printf '%s\n' "-w $TRAP_FILE -p rwa -k stackalign_honeytrap" > "$rules"
  _honeytrap_install_file "$rules" "$AUDIT_RULE_DEST" 640 || { /usr/bin/rm -f -- "$rules"; return 1; }
  /usr/bin/rm -f -- "$rules"

  plugin=$(/usr/bin/mktemp "$TRAP_DIR/.plugin.XXXXXX") || return 1
  printf '%s\n' 'active = yes' 'direction = out' "path = $TRIGGER_SCRIPT" 'type = always' 'args =' 'format = string' > "$plugin"
  _honeytrap_install_file "$plugin" "$AUDIT_PLUGIN_DEST" 640 || { /usr/bin/rm -f -- "$plugin"; return 1; }
  /usr/bin/rm -f -- "$plugin"

  echo "STAGED: Honey Trap files installed; auditd and Fail2Ban were NOT loaded, enabled, restarted, or reconfigured."
  echo "Automatic banning is disabled by default. Active enforcement is NOT VERIFIED."
}
uninstall_honeytrap() {
  _honeytrap_die "automated removal is blocked; staged files require a separately reviewed removal/backup workflow"
  return 2
}
install_desktop_honeytrap() {
  _honeytrap_require_root || return 1
  _honeytrap_paths_validate || return 1
  _honeytrap_prepare_dir "$TRAP_DIR" || return 1
  local rules plugin spec dir key perm count=0 canonical
  rules=$(/usr/bin/mktemp "$TRAP_DIR/.desktop-rules.XXXXXX") || return 1
  : > "$rules"
  for spec in "$HONEYTRAP_X11_DIR:stackalign_desktop_honeytrap:wa" "$HONEYTRAP_MODELS_DIR:stackalign_model_tamper:wa" "$HONEYTRAP_UPLOADS_DIR:stackalign_upload_drop:w" "$HONEYTRAP_SENSES_DIR:stackalign_senses_tamper:wa"; do
    dir=${spec%%:*}; spec=${spec#*:}; key=${spec%%:*}; perm=${spec##*:}
    [[ -d $dir && ! -L $dir ]] || continue
    _honeytrap_safe_path "$dir" || { /usr/bin/rm -f -- "$rules"; _honeytrap_die "refusing non-canonical monitored directory: $dir"; return 1; }
    canonical=$(/usr/bin/realpath -e -- "$dir" 2>/dev/null) || { /usr/bin/rm -f -- "$rules"; return 1; }
    [[ $canonical == "$dir" && $dir =~ ^/[A-Za-z0-9_./-]+$ ]] || { /usr/bin/rm -f -- "$rules"; _honeytrap_die "unsafe monitored directory: $dir"; return 1; }
    printf '%s\n' "-a always,exit -F dir=$dir/ -F perm=$perm -F key=$key" >> "$rules"
    count=$((count + 1))
  done
  if (( count == 0 )); then
    /usr/bin/rm -f -- "$rules"
    echo "No configured desktop directories exist; no desktop audit rules staged."
    return 0
  fi
  _honeytrap_install_file "$SA_ROOT/scripts/desktop-trigger.sh" "$DESKTOP_TRIGGER_SCRIPT" 700 || { /usr/bin/rm -f -- "$rules"; return 1; }
  _honeytrap_install_file "$rules" "$AUDIT_DESKTOP_DEST" 640 || { /usr/bin/rm -f -- "$rules"; return 1; }
  /usr/bin/rm -f -- "$rules"
  plugin=$(/usr/bin/mktemp "$TRAP_DIR/.desktop-plugin.XXXXXX") || return 1
  printf '%s\n' 'active = yes' 'direction = out' "path = $DESKTOP_TRIGGER_SCRIPT" 'type = always' 'args =' 'format = string' > "$plugin"
  _honeytrap_install_file "$plugin" "$AUDIT_DESKTOP_PLUGIN_DEST" 640 || { /usr/bin/rm -f -- "$plugin"; return 1; }
  /usr/bin/rm -f -- "$plugin"
  echo "STAGED: desktop audit rules/plugin files written; auditd was NOT reloaded or restarted."
}
uninstall_desktop_honeytrap() {
  _honeytrap_die "automated desktop-audit removal is blocked pending a reviewed removal/backup workflow"
  return 2
}
status_honeytrap() {
  local missing=0 path
  for path in "$TRAP_FILE" "$TRIGGER_SCRIPT" "$AUDIT_RULE_DEST" "$AUDIT_PLUGIN_DEST" "$FAIL2BAN_FILTER_DEST" "$FAIL2BAN_JAIL_DEST"; do
    if [[ -f $path && ! -L $path ]]; then printf '[STAGED] %s\n' "$path"; else printf '[MISSING] %s\n' "$path"; missing=1; fi
  done
  if [[ -f $FAIL2BAN_JAIL_DEST ]] && grep -Eq '^[[:space:]]*enabled[[:space:]]*=[[:space:]]*true' "$FAIL2BAN_JAIL_DEST"; then
    echo '[WARNING] Fail2Ban jail is configured enabled; review before manual activation.'
  else
    echo '[DISABLED] Fail2Ban auto-ban jail is disabled by default.'
  fi
  echo 'ACTIVE STATE: NOT CHECKED; StackAlign stages files only and does not load or restart services.'
  [[ $missing -eq 0 ]]
}
honeytrap_credentials_help() {
  cat <<'HELP'
Honey Trap credential safety:
- The staged marker is synthetic and is NOT a private key, password, or usable credential.
- Never place a real SSH private key or password in the trap directory.
- Automatic IP banning is DISABLED by default at both trigger and Fail2Ban-jail layers.
- Process-to-socket association is a best-effort candidate, not proof of the original client.
- Staged auditd/Fail2Ban files are not loaded or activated by StackAlign.
- Manual activation requires a separate review of console recovery, proxy topology, allowlists, and false-positive behavior.
HELP
}
honeytrap_help() {
  cat <<'HELP'
Usage: stackalign honeytrap <install [--apply]|status|credentials|remove (blocked)|activate (blocked)>
install      plan-only by default; --apply stages files but does not activate services
status       inspect staged files; active service state is not checked
credentials  show decoy and auto-ban safety guidance
remove       blocked pending reviewed backup/removal workflow
activate     blocked pending rollback and live-host acceptance
HELP
}
