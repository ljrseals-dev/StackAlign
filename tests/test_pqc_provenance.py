#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Adversarial tests for PQC metadata and signed provenance verification."""
import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.verify_pqc_provenance import (
    InsufficientEvidence, ProvenanceError, VerificationFailure,
    _canonical_payload, _load, _read_regular_file, validate_inventory, validate_sources, verify_attestation,
)
from scripts.sign_pqc_attestation import main as sign_attestation

ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PqcProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.sources = load_json(ROOT / "evidence/pqc/source-register.json")
        self.inventory = load_json(ROOT / "evidence/pqc/crypto-inventory.json")
        self.source_ids = validate_sources(self.sources, ROOT)

    def test_checked_in_inventory_and_sources_validate(self):
        self.assertEqual(len(validate_inventory(self.inventory, self.source_ids)), 13)

    def test_unknown_source_reference_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["records"][0]["source_ids"] = ["not-registered"]
        with self.assertRaisesRegex(ProvenanceError, "unknown source reference"):
            validate_inventory(data, self.source_ids)

    def test_duplicate_inventory_id_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["records"].append(copy.deepcopy(data["records"][0]))
        with self.assertRaisesRegex(ProvenanceError, "duplicate record id"):
            validate_inventory(data, self.source_ids)

    def test_unknown_keys_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["unreviewed_claim"] = True
        with self.assertRaisesRegex(ProvenanceError, "unknown key"):
            validate_inventory(data, self.source_ids)

    def test_unknown_guidance_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["records"][0]["guidance"] = "CRACKED"
        with self.assertRaisesRegex(ProvenanceError, "guidance"):
            validate_inventory(data, self.source_ids)

    def test_malformed_guidance_type_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["records"][0]["guidance"] = []
        with self.assertRaisesRegex(ProvenanceError, "guidance"):
            validate_inventory(data, self.source_ids)

    def test_malformed_status_type_rejected(self):
        data = copy.deepcopy(self.inventory)
        data["records"][0]["status"] = []
        with self.assertRaisesRegex(ProvenanceError, "status"):
            validate_inventory(data, self.source_ids)

    def test_malformed_retrieval_state_type_rejected(self):
        data = copy.deepcopy(self.sources)
        data["sources"][0]["retrieval_status"] = []
        with self.assertRaisesRegex(ProvenanceError, "retrieval_status"):
            validate_sources(data, ROOT)

    def test_http_source_url_rejected(self):
        data = copy.deepcopy(self.sources)
        data["sources"][0]["url"] = "http://example.invalid/source"
        with self.assertRaisesRegex(ProvenanceError, "HTTPS"):
            validate_sources(data, ROOT)

    def test_reference_only_cannot_claim_digest(self):
        data = copy.deepcopy(self.sources)
        data["sources"][0]["sha256"] = "a" * 64
        with self.assertRaisesRegex(ProvenanceError, "REFERENCE_ONLY"):
            validate_sources(data, ROOT)

    def test_duplicate_source_ids_rejected(self):
        data = copy.deepcopy(self.sources)
        data["sources"].append(copy.deepcopy(data["sources"][0]))
        with self.assertRaisesRegex(ProvenanceError, "duplicate source id"):
            validate_sources(data, ROOT)

    def test_content_hashed_artifact_must_match_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact = root / "source.txt"
            artifact.write_text("captured source bytes", encoding="utf-8")
            data = {"schema_version": 1, "sources": [{
                "id": "captured-source", "authority": "Test authority", "title": "Captured source",
                "published_on": "2026-12-30", "url": "https://example.invalid/source",
                "retrieved_on": "2026-12-30", "retrieval_status": "CONTENT_HASHED",
                "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                "artifact_path": "source.txt", "artifact_commit": "a" * 40}]}
            self.assertEqual(validate_sources(data, root), {"captured-source"})
            artifact.write_text("tampered bytes", encoding="utf-8")
            with self.assertRaisesRegex(ProvenanceError, "SHA-256 mismatch"):
                validate_sources(data, root)

    def test_content_hashed_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "real.txt"
            target.write_text("captured", encoding="utf-8")
            (root / "alias.txt").symlink_to(target)
            data = {"schema_version": 1, "sources": [{
                "id": "captured-source", "authority": "Test authority", "title": "Captured source",
                "published_on": "2026-12-30", "url": "https://example.invalid/source",
                "retrieved_on": "2026-12-30", "retrieval_status": "CONTENT_HASHED",
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "artifact_path": "alias.txt", "artifact_commit": "a" * 40}]}
            with self.assertRaisesRegex(ProvenanceError, "symlinked"):
                validate_sources(data, root)


class SignedAttestationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.key_temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "evidence/pqc/attestations").mkdir(parents=True)
        (self.root / "evidence/pqc").mkdir(exist_ok=True)
        (self.root / "artifact.bin").write_bytes(b"immutable release artifact")
        self.private = Path(self.key_temp.name) / "private.pem"
        self.public = self.root / "evidence/pqc/attestations/test-public.pem"
        subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(self.private)],
                       check=True, capture_output=True)
        self.private.chmod(0o600)
        subprocess.run(["openssl", "pkey", "-in", str(self.private), "-pubout", "-out", str(self.public)],
                       check=True, capture_output=True)
        der = subprocess.run(["openssl", "pkey", "-pubin", "-in", str(self.public),
                              "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
        self.key_id = hashlib.sha256(der).hexdigest()
        self.anchors = self.root / "evidence/pqc/trust-anchors.json"
        self.revocations = self.root / "evidence/pqc/revocations.json"
        self.att_path = self.root / "evidence/pqc/attestations/test.json"
        self.now = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
        self._write_anchor()
        self._write_revocations([])
        self._write_attestation()

    def tearDown(self):
        self.key_temp.cleanup()
        self.temp.cleanup()

    def _write_anchor(self, signer="release-engineering"):
        self.anchors.write_text(json.dumps({
            "schema_version": 1,
            "governance": "Test-only trust root generated ephemerally by the test; not a StackAlign or government root.",
            "anchors": [{
                "key_id": self.key_id, "signer_id": signer,
                "public_key_path": "evidence/pqc/attestations/test-public.pem",
                "roles": ["release-provenance"],
                "valid_from": "2026-01-01T00:00:00Z", "valid_until": "2027-12-31T23:59:59Z"
            }]
        }), encoding="utf-8")

    def _write_revocations(self, revoked):
        self.revocations.write_text(json.dumps({"schema_version": 1, "revoked_keys": revoked}), encoding="utf-8")

    def _write_attestation(self, **changes):
        att = {
            "schema_version": 1, "attestation_id": "release-2026-12-30",
            "signer_id": "release-engineering", "key_id": self.key_id,
            "algorithm": "Ed25519", "role": "release-provenance",
            "issued_at": "2026-12-30T19:00:00Z", "expires_at": "2026-12-31T19:00:00Z",
            "source": {"repository": "ljrseals-dev/StackAlign", "commit": "a" * 40},
            "build": {"repository": "ljrseals-dev/StackAlign", "commit": "b" * 40,
                      "workflow": ".github/workflows/ci.yml", "run_id": 123456},
            "artifact": {"path": "artifact.bin", "sha256": hashlib.sha256((self.root / "artifact.bin").read_bytes()).hexdigest()},
        }
        att.update(changes)
        payload = self.root / "payload.json"
        signature = self.root / "signature.bin"
        payload.write_bytes(_canonical_payload({**att, "signature": "placeholder"}))
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(self.private),
                        "-rawin", "-in", str(payload), "-out", str(signature)],
                       check=True, capture_output=True)
        att["signature"] = base64.b64encode(signature.read_bytes()).decode("ascii")
        self.att_path.write_text(json.dumps(att), encoding="utf-8")

    def _verify(self):
        return verify_attestation(Path("evidence/pqc/attestations/test.json"), self.root,
                                  Path("evidence/pqc/trust-anchors.json"),
                                  Path("evidence/pqc/revocations.json"), self.now)

    def test_valid_ed25519_attestation_verifies_offline(self):
        result = self._verify()
        self.assertEqual(result["result"], "VERIFIED")
        self.assertEqual(result["checks"]["signature"], "PASS")
        self.assertEqual(result["checks"]["artifact_integrity"], "PASS")

    def test_forged_signature_rejected(self):
        att = load_json(self.att_path)
        att["signature"] = base64.b64encode(b"x" * 64).decode("ascii")
        self.att_path.write_text(json.dumps(att), encoding="utf-8")
        with self.assertRaisesRegex(VerificationFailure, "signature"):
            self._verify()

    def test_forged_signer_identity_rejected(self):
        self._write_attestation(signer_id="attacker")
        with self.assertRaisesRegex(VerificationFailure, "signer identity"):
            self._verify()

    def test_revoked_key_rejected(self):
        self._write_revocations([{"key_id": self.key_id, "revoked_at": "2026-12-30T19:30:00Z",
                                  "reason": "test revocation"}])
        with self.assertRaisesRegex(VerificationFailure, "revoked"):
            self._verify()

    def test_expired_attestation_rejected(self):
        self._write_attestation(expires_at="2026-12-30T19:30:00Z")
        with self.assertRaisesRegex(VerificationFailure, "not valid"):
            self._verify()

    def test_artifact_modification_rejected(self):
        (self.root / "artifact.bin").write_bytes(b"modified after signing")
        with self.assertRaisesRegex(VerificationFailure, "SHA-256 mismatch"):
            self._verify()

    def test_missing_trust_anchor_is_insufficient_evidence(self):
        self.anchors.write_text(json.dumps({"schema_version": 1, "governance": "empty", "anchors": []}))
        with self.assertRaisesRegex(InsufficientEvidence, "no unique"):
            self._verify()

    def test_anchor_substitution_rejected(self):
        other = self.root / "other.pem"
        subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(self.root / "other-private.pem")],
                       check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", str(self.root / "other-private.pem"),
                        "-pubout", "-out", str(other)], check=True, capture_output=True)
        (self.root / "evidence/pqc/attestations/test-public.pem").write_bytes(other.read_bytes())
        with self.assertRaisesRegex(VerificationFailure, "fingerprint"):
            self._verify()

    def test_path_traversal_rejected(self):
        self._write_attestation(artifact={"path": "../outside", "sha256": "0" * 64})
        with self.assertRaisesRegex(ProvenanceError, "canonical"):
            self._verify()

    def test_symlink_artifact_rejected(self):
        (self.root / "artifact-link.bin").symlink_to(self.root / "artifact.bin")
        att = load_json(self.att_path)
        att["artifact"]["path"] = "artifact-link.bin"
        self.att_path.write_text(json.dumps(att), encoding="utf-8")
        with self.assertRaisesRegex(ProvenanceError, "symlinked"):
            self._verify()


    def test_nonstandard_json_constants_rejected(self):
        path = ROOT / "tests" / ".pqc-invalid-constant-fixture.json"
        try:
            path.write_text('{"schema_version": NaN}', encoding="utf-8")
            with self.assertRaisesRegex(ProvenanceError, "non-standard JSON"):
                _load(path, {"schema_version"})
        finally:
            path.unlink(missing_ok=True)

    def test_public_key_reader_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target.pem"
            target.write_text("not a key", encoding="utf-8")
            link = root / "link.pem"
            link.symlink_to(target)
            with self.assertRaisesRegex(ProvenanceError, "cannot safely open"):
                _read_regular_file(link, "test key")

    def test_public_key_reader_enforces_size_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "oversized.pem"
            path.write_bytes(b"x" * 128)
            with self.assertRaisesRegex(ProvenanceError, "size limit"):
                _read_regular_file(path, "test key", max_bytes=64)

    def test_duplicate_json_keys_rejected(self):
        self.att_path.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
        with self.assertRaisesRegex(ProvenanceError, "duplicate JSON key"):
            _load(self.att_path, {"schema_version"})

    def test_windows_absolute_path_rejected(self):
        self._write_attestation(artifact={"path": "C:/secret.bin", "sha256": "0" * 64})
        with self.assertRaisesRegex(ProvenanceError, "canonical"):
            self._verify()


    def test_unauthorized_role_rejected(self):
        self._write_attestation(role="release-signing")
        with self.assertRaisesRegex(VerificationFailure, "does not authorize"):
            self._verify()

    def test_trust_anchor_rotation_accepts_new_key(self):
        old_key_id = self.key_id
        new_private = self.root / "rotated-private.pem"
        subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(new_private)],
                       check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", str(new_private), "-pubout", "-out", str(self.public)],
                       check=True, capture_output=True)
        der = subprocess.run(["openssl", "pkey", "-pubin", "-in", str(self.public),
                              "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
        self.key_id = hashlib.sha256(der).hexdigest()
        self.private = new_private
        self._write_anchor()
        self._write_attestation()
        self.assertNotEqual(old_key_id, self.key_id)
        self.assertEqual(self._verify()["result"], "VERIFIED")

    def test_malformed_json_rejected(self):
        self.att_path.write_text('{"schema_version":', encoding="utf-8")
        with self.assertRaisesRegex(ProvenanceError, "invalid JSON"):
            self._verify()

    def test_fixed_time_report_is_reproducible(self):
        first = self._verify()
        second = self._verify()
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))


    def test_unknown_artifact_fields_rejected(self):
        self._write_attestation(artifact={
            "path": "artifact.bin",
            "sha256": hashlib.sha256((self.root / "artifact.bin").read_bytes()).hexdigest(),
            "publisher_claim": "unreviewed"
        })
        with self.assertRaisesRegex(ProvenanceError, "unknown key"):
            self._verify()

    def test_noncanonical_build_workflow_path_rejected(self):
        self._write_attestation(build={
            "repository": "ljrseals-dev/StackAlign", "commit": "b" * 40,
            "workflow": ".github/workflows/../../attacker.yml", "run_id": 123456
        })
        with self.assertRaisesRegex(VerificationFailure, "canonical"):
            self._verify()


    def test_signer_generates_verifiable_attestation(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        output = "evidence/pqc/attestations/signed-release.json"
        result = sign_attestation([
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(self.private), "--output", output
        ])
        self.assertEqual(result, 0)
        verified = verify_attestation(Path(output), self.root, self.anchors, self.revocations, self.now)
        self.assertEqual(verified["result"], "VERIFIED")


    def test_signer_refuses_group_or_world_readable_private_key(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        self.private.chmod(0o640)
        result = sign_attestation([
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(self.private), "--output", "evidence/pqc/attestations/weak-mode.json"
        ])
        self.assertEqual(result, 2)

    def test_signer_refuses_symlinked_private_key(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        link = Path(self.key_temp.name) / "private-link.pem"
        link.symlink_to(self.private)
        result = sign_attestation([
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(link), "--output", "evidence/pqc/attestations/symlink-key.json"
        ])
        self.assertEqual(result, 2)

    def test_signer_refuses_private_key_inside_repository(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        inside = self.root / "inside-private.pem"
        inside.write_bytes(self.private.read_bytes())
        inside.chmod(0o600)
        result = sign_attestation([
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(inside), "--output", "evidence/pqc/attestations/inside.json"
        ])
        self.assertEqual(result, 2)

    def test_signer_refuses_key_fingerprint_mismatch(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        unsigned["key_id"] = "0" * 64
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        result = sign_attestation([
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(self.private), "--output", "evidence/pqc/attestations/wrong-key.json"
        ])
        self.assertEqual(result, 2)

    def test_signer_never_overwrites_existing_attestation(self):
        unsigned = load_json(self.att_path)
        unsigned.pop("signature")
        input_path = self.root / "unsigned.json"
        input_path.write_text(json.dumps(unsigned), encoding="utf-8")
        args = [
            "--root", str(self.root), "--input", str(input_path),
            "--private-key", str(self.private), "--output", "evidence/pqc/attestations/no-overwrite.json"
        ]
        self.assertEqual(sign_attestation(args), 0)
        before = (self.root / args[-1]).read_bytes()
        self.assertEqual(sign_attestation(args), 2)
        self.assertEqual((self.root / args[-1]).read_bytes(), before)

    def test_missing_attestation_is_insufficient_evidence(self):
        with self.assertRaises(InsufficientEvidence):
            verify_attestation(Path("missing.json"), self.root, Path("evidence/pqc/trust-anchors.json"),
                               Path("evidence/pqc/revocations.json"), self.now)


if __name__ == "__main__":
    unittest.main()
