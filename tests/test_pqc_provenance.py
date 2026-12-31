#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Adversarial tests for PQC inventory and source provenance validation."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.verify_pqc_provenance import ProvenanceError, validate_inventory, validate_sources

ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PqcProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.sources = load_json(ROOT / "evidence/pqc/source-register.json")
        self.inventory = load_json(ROOT / "evidence/pqc/crypto-inventory.json")
        self.source_ids = validate_sources(self.sources, ROOT)

    def test_checked_in_inventory_and_sources_validate(self):
        result = validate_inventory(self.inventory, self.source_ids)
        self.assertEqual(len(result), 10)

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
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact = root / "source.txt"
            artifact.write_text("captured source bytes", encoding="utf-8")
            data = {
                "schema_version": 1,
                "sources": [{
                    "id": "captured-source",
                    "authority": "Test authority",
                    "title": "Captured source",
                    "published_on": "2026-12-30",
                    "url": "https://example.invalid/source",
                    "retrieved_on": "2026-12-30",
                    "retrieval_status": "CONTENT_HASHED",
                    "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    "artifact_path": "source.txt",
                    "artifact_commit": "a" * 40
                }]
            }
            self.assertEqual(validate_sources(data, root), {"captured-source"})
            artifact.write_text("tampered bytes", encoding="utf-8")
            with self.assertRaisesRegex(ProvenanceError, "SHA-256 mismatch"):
                validate_sources(data, root)

    def test_content_hashed_symlink_rejected(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "real.txt"
            target.write_text("captured", encoding="utf-8")
            (root / "alias.txt").symlink_to(target)
            data = {
                "schema_version": 1,
                "sources": [{
                    "id": "captured-source",
                    "authority": "Test authority",
                    "title": "Captured source",
                    "published_on": "2026-12-30",
                    "url": "https://example.invalid/source",
                    "retrieved_on": "2026-12-30",
                    "retrieval_status": "CONTENT_HASHED",
                    "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                    "artifact_path": "alias.txt",
                    "artifact_commit": "a" * 40
                }]
            }
            with self.assertRaisesRegex(ProvenanceError, "symlinked"):
                validate_sources(data, root)


if __name__ == "__main__":
    unittest.main()
