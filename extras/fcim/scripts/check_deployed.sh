#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# Read-only sanity checks; does not test an exploit or prove mitigation.
set -uo pipefail
nginx -t 2>&1 | tail -2
echo "[version]"
nginx -v 2>&1
echo "[HTTP/2 directives in effective config]"
nginx -T 2>/dev/null | grep -nE '^\s*(http2\s+on|listen .*http2)' || echo "  none found"
echo "[FCIM log lines, last 5]"
grep -h 'fcim:' "${1:-/var/log/nginx/error.log}" 2>/dev/null | tail -5 || echo "  none (INFO lines require suitable error_log level)"
