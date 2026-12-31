#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Sign a prepared PQC provenance attestation with an externally provisioned Ed25519 key.

This command never generates, imports, rotates, or stores private keys. The caller
must supply an existing protected key file outside the repository. Verification
and trust-anchor authorization remain a separate operation.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from scripts.verify_pqc_provenance import (
    ATTESTATION_KEYS, COMMIT, IDENT, SHA256, ProvenanceError,
    _canonical_payload, _iso_date, _load, _object, _safe_path, _sha256_file,
    _string, _timestamp,
)

def _openssl(*args: str) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["openssl", *args], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              check=False, timeout=10,
                              env={"PATH": os.environ.get("PATH", "")})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProvenanceError(f"OpenSSL signing provider unavailable: {exc}") from exc


def _private_key(root: Path, value: str) -> bytes:
    """Read the external private key once; later OpenSSL calls use this pinned copy."""
    raw = Path(_string(value, "private_key_path"))
    try:
        path = raw.resolve(strict=True)
    except OSError as exc:
        raise ProvenanceError("private key file is missing") from exc
    candidate = raw if raw.is_absolute() else Path.cwd() / raw
    current = Path(candidate.anchor)
    for part in candidate.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise ProvenanceError("private key path components must not be symlinks")
    if not path.is_file() or path.is_relative_to(root):
        raise ProvenanceError("private key must be a regular file outside the repository")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ProvenanceError(f"cannot safely open private key: {exc.strerror}") from exc
    try:
        info = os.fstat(fd)
        mode = stat.S_IMODE(info.st_mode)
        if not stat.S_ISREG(info.st_mode) or mode & 0o077:
            raise ProvenanceError("private key must be a regular file with owner-only permissions (0600 or stricter)")
        if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
            raise ProvenanceError("private key must be owned by the invoking user")
        if info.st_size > 1024 * 1024:
            raise ProvenanceError("private key file exceeds the 1 MiB size limit")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(65536, 1024 * 1024 + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > 1024 * 1024:
                raise ProvenanceError("private key file exceeds the 1 MiB size limit")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _validate_unsigned(att: dict, root: Path) -> None:
    if type(att.get("schema_version")) is not int or att["schema_version"] != 1:
        raise ProvenanceError("unsupported attestation schema_version")
    ident = _string(att.get("attestation_id"), "attestation_id")
    if not IDENT.fullmatch(ident):
        raise ProvenanceError("attestation_id has invalid syntax")
    _string(att.get("signer_id"), "signer_id")
    key_id = _string(att.get("key_id"), "key_id")
    if not SHA256.fullmatch(key_id):
        raise ProvenanceError("key_id must be a lowercase SHA-256 SPKI fingerprint")
    if att.get("algorithm") != "Ed25519":
        raise ProvenanceError("only Ed25519 signing is supported")
    _string(att.get("role"), "role")
    issued = _timestamp(att.get("issued_at"), "issued_at")
    expires = _timestamp(att.get("expires_at"), "expires_at")
    if expires <= issued:
        raise ProvenanceError("expires_at must be later than issued_at")
    for name in ("source", "build"):
        item = att.get(name)
        allowed = {"repository", "commit"} if name == "source" else {"repository", "commit", "workflow", "run_id"}
        _object(item, f"attestation.{name}", allowed)
        repository = _string(item.get("repository"), f"{name}.repository")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ProvenanceError(f"{name}.repository must be owner/name")
        if not COMMIT.fullmatch(_string(item.get("commit"), f"{name}.commit")):
            raise ProvenanceError(f"{name}.commit must be a full pinned commit SHA")
    workflow = _string(att["build"].get("workflow"), "build.workflow")
    if (not workflow.startswith(".github/workflows/") or "\\" in workflow
            or any(part in {"", ".", ".."} for part in workflow.split("/"))):
        raise ProvenanceError("build.workflow must be a canonical repository workflow path")
    if type(att["build"].get("run_id")) is not int or att["build"]["run_id"] <= 0:
        raise ProvenanceError("build.run_id must be a positive integer")
    artifact = _object(att.get("artifact"), "attestation.artifact", {"path", "sha256"})
    artifact_path = _safe_path(root, _string(artifact.get("path"), "artifact.path"))
    digest = _string(artifact.get("sha256"), "artifact.sha256")
    if not SHA256.fullmatch(digest) or _sha256_file(artifact_path) != digest:
        raise ProvenanceError("artifact SHA-256 does not match the prepared artifact")


def _output_path(root: Path, relative: str) -> Path:
    name = _string(relative, "output_path")
    parts = name.split("/")
    if name.startswith("/") or "\\" in name or any(p in {"", ".", ".."} for p in parts) or re.match(r"^[A-Za-z]:", name):
        raise ProvenanceError("output_path must be a canonical repository-relative POSIX path")
    parent = root
    for part in parts[:-1]:
        parent = parent / part
        if parent.is_symlink():
            raise ProvenanceError("output directory path components must not be symlinks")
    if not parent.is_dir() or not parent.resolve(strict=True).is_relative_to(root):
        raise ProvenanceError("output directory must already exist beneath repository root and contain no symlinks")
    target = parent / parts[-1]
    if target.exists() or target.is_symlink():
        raise ProvenanceError("refusing to overwrite an existing attestation")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--input", required=True, help="prepared unsigned attestation JSON")
    parser.add_argument("--private-key", required=True, help="existing protected Ed25519 private key outside repository")
    parser.add_argument("--output", required=True, help="new repository-relative signed attestation path")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        input_path = Path(args.input).resolve(strict=True)
        att = _load(input_path, ATTESTATION_KEYS - {"signature"})
        _validate_unsigned(att, root)
        key_data = _private_key(root, args.private_key)
        target = _output_path(root, args.output)
        payload = _canonical_payload(att)
        with tempfile.TemporaryDirectory(prefix="stackalign-pqc-sign-") as temp:
            key_path = Path(temp) / "private-key.pem"
            key_path.write_bytes(key_data)
            key_path.chmod(0o600)
            payload_path = Path(temp) / "payload.bin"
            signature_path = Path(temp) / "signature.bin"
            derived = _openssl("pkey", "-in", str(key_path), "-pubout", "-outform", "DER")
            if derived.returncode != 0:
                raise ProvenanceError("supplied private key is invalid or unsupported")
            fingerprint = hashlib.sha256(derived.stdout).hexdigest()
            if fingerprint != att["key_id"]:
                raise ProvenanceError("private key fingerprint does not match attestation key_id")
            payload_path.write_bytes(payload)
            result = _openssl("pkeyutl", "-sign", "-inkey", str(key_path),
                              "-rawin", "-in", str(payload_path), "-out", str(signature_path))
            if result.returncode != 0:
                raise ProvenanceError("Ed25519 signing operation failed")
            att["signature"] = base64.b64encode(signature_path.read_bytes()).decode("ascii")
        encoded = (json.dumps(att, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(target, flags, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ProvenanceError("attestation output is not a regular file")
            with os.fdopen(fd, "wb") as stream:
                fd = -1
                stream.write(encoded)
        finally:
            if fd >= 0:
                os.close(fd)
        print(f"signed attestation written: {args.output}")
        print(f"signer: {att['signer_id']} / key_id: {fingerprint}")
        print("AUTHENTICITY: SIGNED — trust-anchor authorization must still be verified separately")
        return 0
    except (OSError, ProvenanceError) as exc:
        print(f"pqc attestation signing: FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
