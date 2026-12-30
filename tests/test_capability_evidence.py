#!/usr/bin/env python3
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
"""Adversarial tests for the capability evidence manifest validator."""
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.verify_capability_evidence import ManifestError, load_manifest, validate

SHA = "a" * 40


def manifest():
    return {
        "schema_version": 1,
        "evaluated_commit": SHA,
        "capabilities": [{
            "id": "config-parser",
            "name": "Fail-closed configuration parser",
            "status": "IMPLEMENTED",
            "sources": [{"path": "lib/config.sh", "commit_sha": SHA}],
            "verifications": [],
        }],
    }


class EvidenceTests(unittest.TestCase):
    def test_implemented_source_is_valid(self):
        self.assertEqual(validate(manifest()), ["config-parser: IMPLEMENTED"])

    def test_tested_requires_matching_pass(self):
        data = manifest()
        data["capabilities"][0]["status"] = "TESTED"
        data["capabilities"][0]["verifications"] = [{
            "kind": "test", "result": "PASS", "command": "make test",
            "commit_sha": SHA,
        }]
        self.assertEqual(validate(data), ["config-parser: TESTED"])

    def test_green_status_without_evidence_is_rejected(self):
        data = manifest()
        data["capabilities"][0]["status"] = "CI_VERIFIED"
        with self.assertRaisesRegex(ManifestError, "requires PASS ci evidence"):
            validate(data)

    def test_stale_commit_evidence_is_rejected(self):
        data = manifest()
        data["capabilities"][0]["status"] = "TESTED"
        data["capabilities"][0]["verifications"] = [{
            "kind": "test", "result": "PASS", "command": "make test",
            "commit_sha": "b" * 40,
        }]
        with self.assertRaisesRegex(ManifestError, "requires PASS test evidence"):
            validate(data)

    def test_ci_requires_numeric_run_id(self):
        data = manifest()
        data["capabilities"][0]["status"] = "CI_VERIFIED"
        data["capabilities"][0]["verifications"] = [{
            "kind": "ci", "result": "PASS", "command": "GitHub Actions",
            "commit_sha": SHA, "run_id": "not-a-run",
        }]
        with self.assertRaisesRegex(ManifestError, "numeric run ID"):
            validate(data)

    def test_host_verified_requires_host_name(self):
        data = manifest()
        data["capabilities"][0]["status"] = "HOST_VERIFIED"
        data["capabilities"][0]["verifications"] = [{
            "kind": "host", "result": "PASS", "command": "make test",
            "commit_sha": SHA,
        }]
        with self.assertRaisesRegex(ManifestError, "host"):
            validate(data)

    def test_unknown_keys_are_rejected(self):
        data = manifest()
        data["capabilities"][0]["trusted"] = True
        with self.assertRaisesRegex(ManifestError, "unknown key"):
            validate(data)

    def test_duplicate_ids_are_rejected(self):
        data = manifest()
        data["capabilities"].append(dict(data["capabilities"][0]))
        with self.assertRaisesRegex(ManifestError, "duplicate capability id"):
            validate(data)

    def test_unsafe_source_paths_are_rejected(self):
        unsafe_paths = (
            "../outside.sh",
            "/etc/passwd",
            "C:/outside.sh",
            "C:outside.sh",
            "lib\\config.sh",
            "lib//config.sh",
            "lib/./config.sh",
            "lib/../config.sh",
            "lib/\x00config.sh",
            "lib/\x1fconfig.sh",
            "lib/\x7fconfig.sh",
            "lib/\u0085config.sh",
        )
        for unsafe in unsafe_paths:
            data = manifest()
            data["capabilities"][0]["sources"][0]["path"] = unsafe
            with self.subTest(path=repr(unsafe)):
                with self.assertRaisesRegex(ManifestError, "canonical repository-relative POSIX path"):
                    validate(data)

    def test_non_object_manifest_is_rejected(self):
        for data in (None, [], "manifest", 1):
            with self.subTest(data=data):
                with self.assertRaisesRegex(ManifestError, "root must be an object"):
                    validate(data)

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "manifest.json"
            path.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
            with self.assertRaisesRegex(ManifestError, "duplicate JSON key"):
                load_manifest(str(path))

    def test_symlink_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            real = Path(temp) / "real.json"
            link = Path(temp) / "link.json"
            real.write_text(json.dumps(manifest()), encoding="utf-8")
            link.symlink_to(real)
            with self.assertRaises(ManifestError):
                load_manifest(str(link))

    def test_malformed_status_type_is_rejected(self):
        data = manifest()
        data["capabilities"][0]["status"] = []
        with self.assertRaisesRegex(ManifestError, "unsupported status"):
            validate(data)

    def test_boolean_schema_version_is_rejected(self):
        data = manifest()
        data["schema_version"] = True
        with self.assertRaisesRegex(ManifestError, "schema_version"):
            validate(data)

    def test_relative_manifest_path_is_rejected(self):
        with self.assertRaisesRegex(ManifestError, "must be absolute"):
            load_manifest("manifest.json")


if __name__ == "__main__":
    unittest.main()
