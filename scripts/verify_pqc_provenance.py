#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Fail-closed validation of PQC inventory and documentary provenance metadata.

This validates structure, source references, and optional local SHA-256 snapshots.
It does not fetch URLs, execute inventory content, authenticate publishers, verify
digital signatures, or establish that an observation is true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SHA256 = re.compile(r"^[0-9a-f]{64}$")
SHA1 = re.compile(r"^[0-9a-f]{40}$")
IDENT = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
TOP_INVENTORY = {"schema_version", "evaluated_commit", "scope", "records"}
TOP_SOURCES = {"schema_version", "sources"}
RECORD_KEYS = {"id", "primitive", "role", "guidance", "status", "algorithms", "source_ids", "notes"}
SOURCE_KEYS = {"id", "authority", "title", "published_on", "url", "retrieved_on",
               "retrieval_status", "sha256", "artifact_path", "artifact_commit"}
GUIDANCE = {"IMMEDIATE_MITIGATION", "ACCELERATED_MIGRATION", "QUANTUM_VULNERABLE_TRANSITION",
            "CATEGORY_AND_CONTEXT_REVIEW", "REQUIRES_SCOPE_MAPPING", "NOT_CLASSIFIED"}
STATUS = {"OWNER_REVIEW_REQUIRED", "MIGRATION_PLANNED", "MIGRATED", "EXCEPTION_APPROVED", "NOT_APPLICABLE"}
RETRIEVAL = {"REFERENCE_ONLY", "CONTENT_HASHED"}


class ProvenanceError(ValueError):
    """Invalid or incomplete provenance metadata."""


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProvenanceError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _object(value: Any, where: str, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProvenanceError(f"{where}: must be an object")
    unknown = set(value) - allowed
    if unknown:
        raise ProvenanceError(f"{where}: unknown key(s): {', '.join(sorted(unknown))}")
    return value


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ProvenanceError(f"{where}: must be a non-empty trimmed string")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ProvenanceError(f"{where}: control characters are not allowed")
    return value


def _iso_date(value: Any, where: str) -> str:
    text = _string(value, where)
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ProvenanceError(f"{where}: must be an ISO date") from exc
    if len(text) != 10:
        raise ProvenanceError(f"{where}: must use YYYY-MM-DD")
    return text


def _load(path: Path, allowed: set[str]) -> dict[str, Any]:
    if not path.is_absolute():
        raise ProvenanceError(f"manifest path must be absolute: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ProvenanceError(f"cannot safely open {path}: {exc.strerror}") from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ProvenanceError(f"not a regular file: {path}")
        with os.fdopen(fd, "r", encoding="utf-8") as stream:
            fd = -1
            try:
                value = json.load(stream, object_pairs_hook=_unique_pairs)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ProvenanceError(f"invalid JSON in {path}: {exc}") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    return _object(value, str(path), allowed)


def _safe_artifact(root: Path, relative: str) -> Path:
    name = _string(relative, "artifact_path")
    parts = name.split("/")
    if (name.startswith("/") or "\\" in name or any(p in {"", ".", ".."} for p in parts)
            or re.match(r"^[A-Za-z]:", name)):
        raise ProvenanceError("artifact_path must be a canonical repository-relative POSIX path")
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ProvenanceError(f"symlinked provenance artifact is forbidden: {name}")
    try:
        resolved = current.resolve(strict=True)
    except OSError as exc:
        raise ProvenanceError(f"provenance artifact is missing: {name}") from exc
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ProvenanceError(f"artifact is not a regular file beneath repository root: {name}")
    return resolved


def _sha256_file(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ProvenanceError(f"cannot safely open provenance artifact: {exc.strerror}") from exc
    digest = hashlib.sha256()
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ProvenanceError("provenance artifact must be a regular file")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    finally:
        if fd >= 0:
            os.close(fd)
    return digest.hexdigest()


def validate_sources(data: dict[str, Any], root: Path) -> set[str]:
    _object(data, "source register", TOP_SOURCES)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ProvenanceError("source register schema_version must be integer 1")
    sources = data.get("sources")
    if not isinstance(sources, list):
        raise ProvenanceError("sources must be an array")
    seen: set[str] = set()
    for index, raw in enumerate(sources):
        where = f"sources[{index}]"
        item = _object(raw, where, SOURCE_KEYS)
        ident = _string(item.get("id"), f"{where}.id")
        if not IDENT.fullmatch(ident) or ident in seen:
            raise ProvenanceError(f"{where}: invalid or duplicate source id: {ident}")
        seen.add(ident)
        for field in ("authority", "title"):
            _string(item.get(field), f"{where}.{field}")
        if item.get("published_on") is not None:
            _iso_date(item["published_on"], f"{where}.published_on")
        _iso_date(item.get("retrieved_on"), f"{where}.retrieved_on")
        url = _string(item.get("url"), f"{where}.url")
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ProvenanceError(f"{where}.url: only absolute HTTPS URLs are accepted")
        state = item.get("retrieval_status")
        if not isinstance(state, str) or state not in RETRIEVAL:
            raise ProvenanceError(f"{where}.retrieval_status: unsupported state")
        if state == "REFERENCE_ONLY":
            if any(field in item for field in ("sha256", "artifact_path", "artifact_commit")):
                raise ProvenanceError(f"{where}: REFERENCE_ONLY cannot claim a local artifact digest")
        else:
            digest = _string(item.get("sha256"), f"{where}.sha256")
            if not SHA256.fullmatch(digest):
                raise ProvenanceError(f"{where}.sha256: expected lowercase SHA-256")
            artifact = _safe_artifact(root, item.get("artifact_path"))
            commit = _string(item.get("artifact_commit"), f"{where}.artifact_commit")
            if not SHA1.fullmatch(commit):
                raise ProvenanceError(f"{where}.artifact_commit: expected 40-character commit SHA")
            if _sha256_file(artifact) != digest:
                raise ProvenanceError(f"{where}: artifact SHA-256 mismatch")
    return seen


def validate_inventory(data: dict[str, Any], source_ids: set[str]) -> list[str]:
    _object(data, "crypto inventory", TOP_INVENTORY)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ProvenanceError("inventory schema_version must be integer 1")
    commit = _string(data.get("evaluated_commit"), "evaluated_commit")
    if not SHA1.fullmatch(commit):
        raise ProvenanceError("evaluated_commit must be a 40-character lowercase commit SHA")
    _string(data.get("scope"), "scope")
    records = data.get("records")
    if not isinstance(records, list):
        raise ProvenanceError("records must be an array")
    seen: set[str] = set()
    output: list[str] = []
    for index, raw in enumerate(records):
        where = f"records[{index}]"
        item = _object(raw, where, RECORD_KEYS)
        ident = _string(item.get("id"), f"{where}.id")
        if not IDENT.fullmatch(ident) or ident in seen:
            raise ProvenanceError(f"{where}: invalid or duplicate record id: {ident}")
        seen.add(ident)
        for field in ("primitive", "role", "notes"):
            _string(item.get(field), f"{where}.{field}")
        if not isinstance(item.get("guidance"), str) or item["guidance"] not in GUIDANCE:
            raise ProvenanceError(f"{where}.guidance: unsupported guidance classification")
        if not isinstance(item.get("status"), str) or item["status"] not in STATUS:
            raise ProvenanceError(f"{where}.status: unsupported lifecycle status")
        algorithms = item.get("algorithms")
        if not isinstance(algorithms, list) or not algorithms:
            raise ProvenanceError(f"{where}.algorithms: must be a non-empty array")
        for algorithm in algorithms:
            _string(algorithm, f"{where}.algorithms[]")
        refs = item.get("source_ids")
        if not isinstance(refs, list) or not refs:
            raise ProvenanceError(f"{where}.source_ids: at least one source is required")
        if any(not isinstance(ref, str) for ref in refs) or len(set(refs)) != len(refs):
            raise ProvenanceError(f"{where}.source_ids: invalid or duplicate source reference")
        for source_id in refs:
            if source_id not in source_ids:
                raise ProvenanceError(f"{where}: unknown source reference: {source_id!r}")
        output.append(f"{ident}: {item['guidance']} / {item['status']}")
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--inventory", default="evidence/pqc/crypto-inventory.json")
    parser.add_argument("--sources", default="evidence/pqc/source-register.json")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        inventory_path = root / args.inventory
        sources_path = root / args.sources
        if not inventory_path.is_absolute() or not sources_path.is_absolute():
            raise ProvenanceError("inventory and source paths must resolve beneath repository root")
        if not inventory_path.resolve(strict=True).is_relative_to(root):
            raise ProvenanceError("inventory path escapes repository root")
        if not sources_path.resolve(strict=True).is_relative_to(root):
            raise ProvenanceError("source register path escapes repository root")
        source_ids = validate_sources(_load(sources_path, TOP_SOURCES), root)
        records = validate_inventory(_load(inventory_path, TOP_INVENTORY), source_ids)
    except (OSError, ProvenanceError) as exc:
        print(f"pqc provenance: INVALID: {exc}", file=sys.stderr)
        return 2
    print(f"pqc provenance: VALID ({len(records)} inventory records; {len(source_ids)} source references)")
    for record in records:
        print(record)
    print("AUTHENTICITY: NOT ESTABLISHED (hashes establish byte identity, not publisher identity or truth)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
