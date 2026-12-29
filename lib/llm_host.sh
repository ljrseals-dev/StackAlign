#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# lib/llm_host.sh -- guarded local Ollama runtime discovery and model pulls.

_sa_llm_host_endpoint() {
  local host=${STACKALIGN_OLLAMA_HOST:-http://127.0.0.1:11434}
  [[ $host =~ ^http://(127\.0\.0\.1|localhost)(:[0-9]{1,5})?$ ]] || {
    echo "llm: Ollama endpoint must be 127.0.0.1 HTTP" >&2
    return 64
  }
  if [[ $host =~ :([0-9]{1,5})$ ]]; then
    local port=${BASH_REMATCH[1]}
    (( 10#$port >= 1 && 10#$port <= 65535 )) || { echo "llm: invalid Ollama port" >&2; return 64; }
  fi
  printf '%s\n' "$host"
}

_sa_llm_model_valid() {
  local model=$1
  [[ $model =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,64})?$ ]] &&
    [[ $model != *..* && $model != *//* && $model != */ ]]
}

sa_llm_host_status() {
  local host tmp rc
  host=$(_sa_llm_host_endpoint) || return $?
  if ! command -v ollama >/dev/null 2>&1; then
    echo "ollama: NOT INSTALLED"
    echo "endpoint: $host"
    echo "next: install Ollama from its official instructions and start its local service"
    return 2
  fi
  command -v curl >/dev/null 2>&1 || { echo "llm: curl is required" >&2; return 69; }
  command -v python3 >/dev/null 2>&1 || { echo "llm: python3 is required" >&2; return 69; }
  tmp=$(mktemp) || return 1
  chmod 600 "$tmp"
  if curl --silent --show-error --fail --connect-timeout 2 --max-time 5 \
      --max-filesize 1048576 --max-redirs 0 --noproxy '*' --interface 127.0.0.1 --output "$tmp" "$host/api/tags"; then
    if python3 -I - "$tmp" <<'PY'
import json, re, sys
try:
    with open(sys.argv[1], encoding="utf-8") as stream:
        data = json.load(stream)
except (OSError, UnicodeError, json.JSONDecodeError):
    raise SystemExit(1)
if not isinstance(data, dict) or not isinstance(data.get("models"), list):
    raise SystemExit(1)
for model in data["models"]:
    if not isinstance(model, dict) or not isinstance(model.get("name"), str):
        raise SystemExit(1)
    name = model["name"]
    digest = model.get("digest")
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,64})?", name)
            or ".." in name or "//" in name or name.endswith("/")
            or not isinstance(digest, str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
        raise SystemExit(1)
print("runtime: Ollama API healthy")
for model in data["models"]:
    print("model: " + model["name"] + " digest=" + model["digest"])
PY
    then rc=0
    else echo "llm: local endpoint returned an invalid Ollama model listing" >&2; rc=65
    fi
  else
    echo "runtime: Ollama endpoint unavailable at $host (service may be stopped)" >&2
    rc=2
  fi
  rm -f -- "$tmp"
  return "$rc"
}

sa_llm_host_models() {
  # Use the validated local API inventory instead of printing untrusted CLI text.
  sa_llm_host_status
}

sa_llm_host_pull() {
  local model=$1 apply=${2:-0} host
  _sa_llm_model_valid "$model" || { echo "llm: invalid model identifier" >&2; return 64; }
  command -v ollama >/dev/null 2>&1 || { echo "llm: ollama is not installed; no download attempted" >&2; return 69; }
  host=$(_sa_llm_host_endpoint) || return $?
  if [[ $apply != 1 ]]; then
    echo "plan: would download model '$model' from the configured Ollama registry"
    echo "Model tags are mutable. StackAlign does not yet pin and verify the expected SHA-256 digest."
    echo "No network request or disk change was made."
    echo "Execution: BLOCKED until digest-pinned model verification is implemented."
    return 0
  fi
  echo "llm: model pull BLOCKED — a pinned expected digest and post-download verification are not implemented" >&2
  echo "No network request or disk change was made." >&2
  return 2
}


sa_llm_host_configure() {
  local model=$1 apply=${2:-0}
  local config dir tmp
  _sa_llm_model_valid "$model" || { echo "llm: invalid model identifier" >&2; return 64; }
  local config_home=${XDG_CONFIG_HOME:-}
  if [[ -z $config_home ]]; then
    [[ -n ${HOME:-} ]] || { echo "llm: HOME or XDG_CONFIG_HOME is required" >&2; return 64; }
    config_home=$HOME/.config
  fi
  config=${STACKALIGN_LLM_CONFIG:-$config_home/stackalign/llm.env}
  [[ $config == /* && $config != *..* ]] || { echo "llm: config path must be absolute and contain no '..'" >&2; return 64; }
  dir=${config%/*}
  [[ ! -e $config && ! -L $config ]] || {
    echo "llm: config already exists; refusing to overwrite $config" >&2
    return 2
  }
  if [[ $apply != 1 ]]; then
    echo "plan: would create local planner config at $config"
    echo "model: $model"
    echo "endpoint: http://127.0.0.1:11434/v1"
    echo "No file was written; rerun with --apply to save this configuration."
    return 0
  fi

  # Never chmod an existing directory: it may contain unrelated user data.
  # Resolve before and after creation to reject symlinked path components.
  local canonical_dir owner mode
  canonical_dir=$(realpath -m -- "$dir") || return 1
  [[ $canonical_dir == "$dir" ]] || { echo "llm: config directory path must not contain symlinks or non-canonical components" >&2; return 64; }
  if [[ ! -e $dir ]]; then
    mkdir -p -- "$dir" || return 1
    chmod 700 -- "$dir" || return 1
  fi
  [[ -d $dir && ! -L $dir ]] || { echo "llm: config parent must be a real directory" >&2; return 1; }
  canonical_dir=$(realpath -e -- "$dir") || return 1
  [[ $canonical_dir == "$dir" ]] || { echo "llm: config directory changed during creation" >&2; return 1; }
  owner=$(stat -c '%u' -- "$dir") || return 1
  mode=$(stat -c '%a' -- "$dir") || return 1
  [[ $owner == "$(id -u)" ]] || { echo "llm: config directory is not owned by the current user" >&2; return 1; }
  (( (8#$mode & 077) == 0 )) || { echo "llm: existing config directory must not grant group/other access (mode 700 or stricter)" >&2; return 1; }

  tmp=$(mktemp "$dir/.llm.env.XXXXXX") || return 1
  chmod 600 "$tmp" || { rm -f -- "$tmp"; return 1; }
  if ! {
    printf 'STACKALIGN_LLM_BASE_URL=%s\n' 'http://127.0.0.1:11434/v1'
    printf 'STACKALIGN_LLM_MODEL=%s\n' "$model"
  } > "$tmp"; then
    rm -f -- "$tmp"
    return 1
  fi
  # link(2) is atomic and fails if the destination appeared concurrently;
  # unlike mv, it cannot silently replace an existing config.
  if ! ln -- "$tmp" "$config"; then
    rm -f -- "$tmp"
    echo "llm: config appeared during creation; refusing to overwrite $config" >&2
    return 2
  fi
  rm -f -- "$tmp" || return 1
  echo "llm: saved local planner configuration to $config (mode 600)"
}

sa_llm_host_help() {
  cat <<'HELP'
usage: stackalign llm <status|models|pull <model>|configure <model> [--apply]>
  status      inspect the loopback Ollama API (read-only)
  models      list models already present in Ollama
  pull        show a plan only; execution is blocked until SHA-256 digest pinning is implemented
  configure   plan/save the local planner model; --apply writes a private config

Set STACKALIGN_OLLAMA_HOST (default http://127.0.0.1:11434).
For agent plan, the saved configuration points to the local OpenAI-compatible endpoint.
HELP
}
