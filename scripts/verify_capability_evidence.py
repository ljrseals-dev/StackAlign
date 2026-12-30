#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Validate a StackAlign capability manifest against explicit evidence.

The manifest is data only. This tool never executes commands or follows source
references. A status stronger than IMPLEMENTED requires matching evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any

STATUSES = {
    "IMPLEMENTED", "TESTED", "CI_VERIFIED", "HOST_VERIFIED",
    "BLOCKED", "NOT_IMPLEMENTED", "INSUFFICIENT_EVIDENCE",
}
HEX40 = re.compile(r"^[0-9a-f]{40}$")
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
TOP_KEYS = {"schema_version", "evaluated_commit", "capabilities"}
CAP_KEYS = {"id", "name", "status", "sources", "verifications", "blocker"}
SOURCE_KEYS = {"path", "commit_sha"}
VERIFY_KEYS = {"kind", "result", "command", "commit_sha", "run_id", "host", "notes"}


class ManifestError(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ManifestError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _keys(value: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = set(value) - allowed
    if unknown:
        raise ManifestError(f"{where}: unknown key(s): {', '.join(sorted(unknown))}")


def _nonempty(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f"{where}: must be a non-empty string")
    if value != value.strip():
        raise ManifestError(f"{where}: surrounding whitespace is not allowed")
    return value


def load_manifest(path: str) -> dict[str, Any]:
    candidate = Path(path)
    if not candidate.is_absolute():
        raise ManifestError("manifest path must be absolute")
    try:
        fd = os.open(candidate, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise ManifestError(f"cannot safely open manifest: {exc.strerror}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ManifestError("manifest must be a regular file")
        with os.fdopen(fd, "r", encoding="utf-8") as stream:
            fd = -1
            try:
                data = json.load(stream, object_pairs_hook=_unique_object)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ManifestError(f"invalid JSON: {exc}") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be an object")
    return data


def validate(data: dict[str, Any]) -> list[str]:
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be an object")
    _keys(data, TOP_KEYS, "manifest")
    if type(data.get("schema_version")) is not int or data.get("schema_version") != 1:
        raise ManifestError("schema_version must be integer 1")
    evaluated = _nonempty(data.get("evaluated_commit"), "evaluated_commit")
    if not HEX40.fullmatch(evaluated):
        raise ManifestError("evaluated_commit must be a 40-character lowercase commit SHA")
    capabilities = data.get("capabilities")
    if not isinstance(capabilities, list):
        raise ManifestError("capabilities must be an array")
    seen: set[str] = set()
    lines: list[str] = []
    for index, cap in enumerate(capabilities):
        where = f"capabilities[{index}]"
        if not isinstance(cap, dict):
            raise ManifestError(f"{where}: must be an object")
        _keys(cap, CAP_KEYS, where)
        ident = _nonempty(cap.get("id"), f"{where}.id")
        if not ID.fullmatch(ident) or ident in seen:
            raise ManifestError(f"{where}: invalid or duplicate capability id: {ident}")
        seen.add(ident)
        _nonempty(cap.get("name"), f"{where}.name")
        status = cap.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            raise ManifestError(f"{where}: unsupported status: {status!r}")
        sources = cap.get("sources", [])
        if not isinstance(sources, list):
            raise ManifestError(f"{where}.sources: must be an array")
        for source_index, source in enumerate(sources):
            sw = f"{where}.sources[{source_index}]"
            if not isinstance(source, dict):
                raise ManifestError(f"{sw}: must be an object")
            _keys(source, SOURCE_KEYS, sw)
            source_path = _nonempty(source.get("path"), f"{sw}.path")
            # Treat source references as canonical POSIX repository paths on every host.
            # Reject Windows separators/drives, empty components, dot components, and
            # control characters; never resolve or open the referenced path.
            parts = source_path.split("/")
            if (
                source_path.startswith("/")
                or "\\\\" in source_path
                or ":" in source_path
                or any(part in {"", ".", ".."} for part in parts)
                or any(ord(char) < 32 or ord(char) == 127 for char in source_path)
            ):
                raise ManifestError(f"{sw}.path: must be a canonical repository-relative POSIX path")
            sha = _nonempty(source.get("commit_sha"), f"{sw}.commit_sha")
            if not HEX40.fullmatch(sha):
                raise ManifestError(f"{sw}.commit_sha: invalid commit SHA")
        checks = cap.get("verifications", [])
        if not isinstance(checks, list):
            raise ManifestError(f"{where}.verifications: must be an array")
        passed: set[str] = set()
        for check_index, check in enumerate(checks):
            vw = f"{where}.verifications[{check_index}]"
            if not isinstance(check, dict):
                raise ManifestError(f"{vw}: must be an object")
            _keys(check, VERIFY_KEYS, vw)
            kind = check.get("kind")
            if not isinstance(kind, str) or kind not in {"test", "ci", "host"}:
                raise ManifestError(f"{vw}.kind: must be test, ci, or host")
            if not isinstance(check.get("result"), str) or check.get("result") not in {"PASS", "FAIL", "NOT_RUN", "BLOCKED"}:
                raise ManifestError(f"{vw}.result: invalid result")
            sha = _nonempty(check.get("commit_sha"), f"{vw}.commit_sha")
            if not HEX40.fullmatch(sha):
                raise ManifestError(f"{vw}.commit_sha: invalid commit SHA")
            _nonempty(check.get("command"), f"{vw}.command")
            if kind == "ci":
                run_id = check.get("run_id")
                if not isinstance(run_id, (str, int)) or not str(run_id).isdigit():
                    raise ManifestError(f"{vw}.run_id: CI evidence requires a numeric run ID")
            if kind == "host":
                _nonempty(check.get("host"), f"{vw}.host")
            if check["result"] == "PASS" and sha == evaluated:
                passed.add(kind)
        if status in {"IMPLEMENTED", "TESTED", "CI_VERIFIED", "HOST_VERIFIED"} and not sources:
            raise ManifestError(f"{where}: {status} requires at least one source reference")
        required = {
            "TESTED": "test",
            "CI_VERIFIED": "ci",
            "HOST_VERIFIED": "host",
        }.get(status)
        if required and required not in passed:
            raise ManifestError(
                f"{where}: {status} requires PASS {required} evidence for evaluated_commit"
            )
        if status == "BLOCKED":
            _nonempty(cap.get("blocker"), f"{where}.blocker")
        lines.append(f"{ident}: {status}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="absolute path to a JSON capability manifest")
    args = parser.parse_args(argv)
    try:
        data = load_manifest(args.manifest)
        lines = validate(data)
    except (ManifestError, OSError) as exc:
        print(f"evidence: INVALID: {exc}", file=sys.stderr)
        return 2
    print(f"evidence: VALID ({len(lines)} capabilities)")
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
