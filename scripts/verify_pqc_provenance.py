#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Fail-closed PQC inventory validation and Ed25519 provenance verification.

OpenSSL is invoked as a local executable; no network access or key generation occurs.
The trust-anchor directory is independently governed and must be provisioned out of band.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SHA256 = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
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
ATTESTATION_KEYS = {"schema_version", "attestation_id", "signer_id", "key_id", "algorithm",
                    "role", "issued_at", "expires_at", "source", "build", "artifact", "signature"}
ANCHOR_TOP_KEYS = {"schema_version", "governance", "anchors"}
ANCHOR_KEYS = {"key_id", "signer_id", "public_key_path", "roles", "valid_from", "valid_until"}
REVOCATION_TOP_KEYS = {"schema_version", "revoked_keys"}
REVOCATION_KEYS = {"key_id", "revoked_at", "reason"}


class ProvenanceError(ValueError):
    """Invalid or incomplete provenance metadata."""


class InsufficientEvidence(ProvenanceError):
    """Evidence required for a positive verification result is absent."""


class VerificationFailure(ProvenanceError):
    """Supplied evidence is present but fails verification."""


def _reject_constant(value: str) -> None:
    raise ProvenanceError(f"non-standard JSON numeric constant is forbidden: {value}")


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


def _timestamp(value: Any, where: str) -> datetime:
    text = _string(value, where)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProvenanceError(f"{where}: must be an RFC 3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ProvenanceError(f"{where}: timezone is required")
    return parsed.astimezone(timezone.utc)


def _load(path: Path, allowed: set[str]) -> dict[str, Any]:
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
                value = json.load(stream, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ProvenanceError(f"invalid JSON in {path}: {exc}") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    return _object(value, str(path), allowed)


def _safe_path(root: Path, relative: str, label: str = "artifact_path") -> Path:
    name = _string(relative, label)
    parts = name.split("/")
    if (name.startswith("/") or "\\" in name or any(p in {"", ".", ".."} for p in parts)
            or re.match(r"^[A-Za-z]:", name)):
        raise ProvenanceError(f"{label} must be a canonical repository-relative POSIX path")
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ProvenanceError(f"symlinked {label} is forbidden: {name}")
    try:
        resolved = current.resolve(strict=True)
    except OSError as exc:
        raise ProvenanceError(f"{label} is missing: {name}") from exc
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ProvenanceError(f"{label} is not a regular file beneath repository root: {name}")
    return resolved


def _sha256_file(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ProvenanceError(f"cannot safely open artifact: {exc.strerror}") from exc
    digest = hashlib.sha256()
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ProvenanceError("artifact must be a regular file")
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
        parsed = urlparse(_string(item.get("url"), f"{where}.url"))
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
            _safe_path(root, item.get("artifact_path"))
            commit = _string(item.get("artifact_commit"), f"{where}.artifact_commit")
            if not COMMIT.fullmatch(commit):
                raise ProvenanceError(f"{where}.artifact_commit: expected a full commit SHA")
            if _sha256_file(_safe_path(root, item["artifact_path"])) != digest:
                raise ProvenanceError(f"{where}: artifact SHA-256 mismatch")
    return seen


def validate_inventory(data: dict[str, Any], source_ids: set[str]) -> list[str]:
    _object(data, "crypto inventory", TOP_INVENTORY)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ProvenanceError("inventory schema_version must be integer 1")
    commit = _string(data.get("evaluated_commit"), "evaluated_commit")
    if not COMMIT.fullmatch(commit):
        raise ProvenanceError("evaluated_commit must be a full lowercase commit SHA")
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
        if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) for ref in refs):
            raise ProvenanceError(f"{where}.source_ids: at least one source is required")
        if len(set(refs)) != len(refs):
            raise ProvenanceError(f"{where}.source_ids: duplicate source reference")
        for source_id in refs:
            if source_id not in source_ids:
                raise ProvenanceError(f"{where}: unknown source reference: {source_id!r}")
        output.append(f"{ident}: {item['guidance']} / {item['status']}")
    return output


def _canonical_payload(attestation: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in attestation.items() if key != "signature"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _openssl(*args: str, timeout: int = 10) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["openssl", *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=False, timeout=timeout, env={"PATH": os.environ.get("PATH", "")})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InsufficientEvidence(f"OpenSSL Ed25519 verification provider unavailable: {exc}") from exc


def _read_regular_file(path: Path, label: str, max_bytes: int = 65536) -> bytes:
    """Read one regular file through a no-follow descriptor, with a strict size bound."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ProvenanceError(f"cannot safely open {label}: {exc.strerror}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ProvenanceError(f"{label} must be a regular file")
        if info.st_size > max_bytes:
            raise ProvenanceError(f"{label} exceeds the {max_bytes}-byte size limit")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(65536, max_bytes + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ProvenanceError(f"{label} exceeds the {max_bytes}-byte size limit")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _public_key_fingerprint(key_data: bytes) -> str:
    with tempfile.TemporaryDirectory(prefix="stackalign-pqc-key-") as temp:
        key_path = Path(temp) / "trust-anchor.pem"
        key_path.write_bytes(key_data)
        key_path.chmod(0o600)
        result = _openssl("pkey", "-pubin", "-in", str(key_path), "-pubout", "-outform", "DER")
    if result.returncode != 0:
        raise VerificationFailure("trust-anchor public key is invalid or unsupported by OpenSSL")
    return hashlib.sha256(result.stdout).hexdigest()


def _verify_ed25519(key_data: bytes, payload: bytes, signature: bytes) -> None:
    with tempfile.TemporaryDirectory(prefix="stackalign-pqc-") as temp:
        key_path = Path(temp) / "trust-anchor.pem"
        data_path = Path(temp) / "payload.bin"
        sig_path = Path(temp) / "signature.bin"
        key_path.write_bytes(key_data)
        key_path.chmod(0o600)
        data_path.write_bytes(payload)
        sig_path.write_bytes(signature)
        result = _openssl("pkeyutl", "-verify", "-pubin", "-inkey", str(key_path),
                          "-rawin", "-in", str(data_path), "-sigfile", str(sig_path))
    if result.returncode != 0:
        raise VerificationFailure("Ed25519 signature verification failed")


def verify_attestation(attestation_path: Path, root: Path, anchors_path: Path,
                       revocations_path: Path, now: datetime | None = None) -> dict[str, Any]:
    root = root.resolve(strict=True)
    if not anchors_path.is_absolute():
        anchors_path = root / anchors_path
    if not revocations_path.is_absolute():
        revocations_path = root / revocations_path
    raw_attestation = root / attestation_path
    if not raw_attestation.exists():
        raise InsufficientEvidence("signed attestation is missing")
    att_path = _safe_path(root, attestation_path.as_posix(), "attestation_path")
    att = _load(att_path, ATTESTATION_KEYS)
    if type(att.get("schema_version")) is not int or att["schema_version"] != 1:
        raise VerificationFailure("unsupported attestation schema_version")
    ident = _string(att.get("attestation_id"), "attestation_id")
    if not IDENT.fullmatch(ident):
        raise VerificationFailure("attestation_id has invalid syntax")
    signer = _string(att.get("signer_id"), "signer_id")
    key_id = _string(att.get("key_id"), "key_id")
    if not SHA256.fullmatch(key_id):
        raise VerificationFailure("key_id must be a lowercase SHA-256 SPKI fingerprint")
    if att.get("algorithm") != "Ed25519":
        raise VerificationFailure("unsupported signature algorithm; only Ed25519 is enabled")
    role = _string(att.get("role"), "role")
    issued = _timestamp(att.get("issued_at"), "issued_at")
    expires = _timestamp(att.get("expires_at"), "expires_at")
    if expires <= issued:
        raise VerificationFailure("attestation expires_at must be later than issued_at")
    evaluated = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if evaluated < issued or evaluated >= expires:
        raise VerificationFailure("attestation is not valid at the verification time")
    for name in ("source", "build"):
        item = att.get(name)
        allowed = {"repository", "commit"} if name == "source" else {"repository", "commit", "workflow", "run_id"}
        if not isinstance(item, dict):
            raise VerificationFailure(f"{name} reference is required")
        _object(item, f"attestation.{name}", allowed)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", _string(item.get("repository"), f"{name}.repository")):
            raise VerificationFailure(f"{name}.repository must be owner/name")
        if not COMMIT.fullmatch(_string(item.get("commit"), f"{name}.commit")):
            raise VerificationFailure(f"{name}.commit must be a full pinned commit SHA")
    workflow_path = _string(att["build"].get("workflow"), "build.workflow")
    if (not workflow_path.startswith(".github/workflows/") or "\\" in workflow_path
            or any(part in {"", ".", ".."} for part in workflow_path.split("/"))):
        raise VerificationFailure("build.workflow must be a canonical repository workflow path")
    if type(att["build"].get("run_id")) is not int or att["build"]["run_id"] <= 0:
        raise VerificationFailure("build.run_id must be a positive integer")
    artifact = att.get("artifact")
    if not isinstance(artifact, dict):
        raise VerificationFailure("artifact reference is required")
    _object(artifact, "attestation.artifact", {"path", "sha256"})
    artifact_path = _safe_path(root, _string(artifact.get("path"), "artifact.path"))
    digest = _string(artifact.get("sha256"), "artifact.sha256")
    if not SHA256.fullmatch(digest):
        raise VerificationFailure("artifact.sha256 must be a lowercase SHA-256 digest")
    if _sha256_file(artifact_path) != digest:
        raise VerificationFailure("artifact SHA-256 mismatch")
    try:
        signature = base64.b64decode(_string(att.get("signature"), "signature"), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise VerificationFailure("signature must be valid base64") from exc
    if not signature:
        raise VerificationFailure("signature must not be empty")

    if not anchors_path.exists():
        raise InsufficientEvidence("independently governed trust-anchor file is missing")
    if not revocations_path.exists():
        raise InsufficientEvidence("trust-anchor revocation evidence is missing")
    anchors_path = _safe_path(root, anchors_path.relative_to(root).as_posix(), "trust_anchors_path")
    revocations_path = _safe_path(root, revocations_path.relative_to(root).as_posix(), "revocations_path")
    anchor_data = _load(anchors_path, ANCHOR_TOP_KEYS)
    if type(anchor_data.get("schema_version")) is not int or anchor_data["schema_version"] != 1:
        raise VerificationFailure("unsupported trust-anchor schema_version")
    governance = _string(anchor_data.get("governance"), "trust_anchors.governance")
    anchors = anchor_data.get("anchors")
    if not isinstance(anchors, list):
        raise VerificationFailure("trust_anchors.anchors must be an array")
    matches = []
    for index, raw in enumerate(anchors):
        anchor = _object(raw, f"anchors[{index}]", ANCHOR_KEYS)
        if anchor.get("key_id") == key_id:
            matches.append(anchor)
    if len(matches) != 1:
        raise InsufficientEvidence("no unique independently governed trust anchor matches key_id")
    anchor = matches[0]
    if anchor.get("signer_id") != signer:
        raise VerificationFailure("signer identity does not match the trust anchor")
    roles = anchor.get("roles")
    if not isinstance(roles, list) or role not in roles:
        raise VerificationFailure("trust anchor does not authorize the attestation role")
    if evaluated < _timestamp(anchor.get("valid_from"), "anchor.valid_from") or evaluated >= _timestamp(anchor.get("valid_until"), "anchor.valid_until"):
        raise VerificationFailure("trust anchor is outside its validity interval")
    key_path = _safe_path(root, _string(anchor.get("public_key_path"), "anchor.public_key_path"), "public_key_path")
    key_data = _read_regular_file(key_path, "trust-anchor public key")
    if _public_key_fingerprint(key_data) != key_id:
        raise VerificationFailure("trust-anchor key fingerprint does not match key_id")

    revocations = _load(revocations_path, REVOCATION_TOP_KEYS)
    if type(revocations.get("schema_version")) is not int or revocations["schema_version"] != 1:
        raise VerificationFailure("unsupported revocation-list schema_version")
    revoked = revocations.get("revoked_keys")
    if not isinstance(revoked, list):
        raise VerificationFailure("revoked_keys must be an array")
    for index, raw in enumerate(revoked):
        item = _object(raw, f"revoked_keys[{index}]", REVOCATION_KEYS)
        if item.get("key_id") == key_id:
            revoked_at = _timestamp(item.get("revoked_at"), "revoked_at")
            _string(item.get("reason"), "revocation.reason")
            if revoked_at <= evaluated:
                raise VerificationFailure("signing trust anchor is revoked")
    _verify_ed25519(key_data, _canonical_payload(att), signature)
    return {
        "schema_version": 1,
        "result": "VERIFIED",
        "attestation_id": ident,
        "signer_id": signer,
        "key_id": key_id,
        "algorithm": "Ed25519",
        "role": role,
        "evaluated_at": evaluated.isoformat().replace("+00:00", "Z"),
        "source_commit": att["source"]["commit"],
        "build_commit": att["build"]["commit"],
        "build_workflow": att["build"]["workflow"],
        "build_run_id": att["build"]["run_id"],
        "artifact_path": artifact["path"],
        "artifact_sha256": digest,
        "trust_governance": governance,
        "checks": {
            "signature": "PASS",
            "signer_identity": "PASS",
            "role_authorization": "PASS",
            "trust_anchor_validity": "PASS",
            "revocation": "PASS",
            "timestamp_and_expiration": "PASS",
            "artifact_integrity": "PASS",
            "source_and_build_pinning": "PASS"
        }
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--inventory", default="evidence/pqc/crypto-inventory.json")
    parser.add_argument("--sources", default="evidence/pqc/source-register.json")
    parser.add_argument("--attestation", help="repository-relative signed attestation JSON")
    parser.add_argument("--trust-anchors", default="evidence/pqc/trust-anchors.json")
    parser.add_argument("--revocations", default="evidence/pqc/revocations.json")
    parser.add_argument("--now", help="fixed RFC 3339 verification time for reproducible reports")
    parser.add_argument("--report", help="write machine-readable verification report to this path")
    parser.add_argument("--verify", action="store_true", help="require a signed attestation (default behavior)")
    parser.add_argument("--inventory-only", action="store_true", help="validate inventory metadata without claiming authenticity")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        source_ids = validate_sources(_load(_safe_path(root, args.sources), TOP_SOURCES), root)
        records = validate_inventory(_load(_safe_path(root, args.inventory), TOP_INVENTORY), source_ids)
        print(f"pqc inventory: VALID ({len(records)} records; {len(source_ids)} sources)")
        if args.inventory_only:
            print("AUTHENTICITY: INSUFFICIENT_EVIDENCE (inventory-only validation does not authenticate publishers)")
            return 0
        if args.verify or args.attestation or not args.inventory_only:
            if not args.attestation:
                raise InsufficientEvidence("signed attestation was not supplied")
            fixed_now = _timestamp(args.now, "--now") if args.now else None
            report = verify_attestation(Path(args.attestation), root,
                                        root / args.trust_anchors,
                                        root / args.revocations, fixed_now)
            output = json.dumps(report, sort_keys=True, indent=2) + "\n"
            if args.report:
                target = _safe_path(root, args.report) if (root / args.report).exists() else root / args.report
                if not target.resolve().is_relative_to(root):
                    raise ProvenanceError("report path escapes repository root")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(output, encoding="utf-8")
            print(output, end="")
            return 0
        print("AUTHENTICITY: INSUFFICIENT_EVIDENCE (no signed attestation was requested or verified)")
        return 0
    except InsufficientEvidence as exc:
        report = {"schema_version": 1, "result": "INSUFFICIENT_EVIDENCE", "reason": str(exc)}
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
        return 3
    except (OSError, ProvenanceError) as exc:
        report = {"schema_version": 1, "result": "FAILED", "reason": str(exc)}
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
