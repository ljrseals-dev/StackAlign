#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
#
# Build as a dynamic module against the exact vendor NGINX source/build config.
# This is deliberately NOT called by StackAlign's DNF-based installer.
set -euo pipefail
SRC="${1:?usage: $0 <nginx-source-root>}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
command -v nginx >/dev/null 2>&1 || {
    echo "build.sh: nginx binary is required for configure-argument comparison" >&2
    exit 2
}
cd "$SRC"
echo "[i] Compare these binary configure arguments with the source tree:"
nginx -V 2>&1 | sed -n 's/^configure arguments: /    /p' || true
echo "[!] Confirm the source version and configure options match the installed binary."
./configure --with-compat --with-http_v2_module --add-dynamic-module="$HERE"
make modules
echo "[ok] $SRC/objs/ngx_http_fcim_log_module.so"
echo "[!] Install manually only after review; then run nginx -t before reload."
