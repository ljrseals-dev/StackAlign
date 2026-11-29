#!/usr/bin/env python3
"""
Pin the evidence / audit-trail layer.

This is the only layer that previously had zero tests. The harness's own
rule is that every finding cites hashed evidence; if the hasher, the
label sanitizer, or the dual write (manifest.json + report.json["evidence"])
drifts, the whole chain of custody is silent.

Assertions:
  - same input → same sha256
  - different input → different sha256
  - label sanitization matches the production regex
  - file is written under outdir with the sanitized name
  - items dict carries source / file / sha256 / captured
  - captured is a non-empty ISO-ish timestamp string
"""
import hashlib
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from stackalign_audit import Evidence  # noqa: E402

# Production sanitizer, kept in lock-step with Evidence.add
_SANITIZE = re.compile(r"[^A-Za-z0-9_.-]")


class TestEvidenceHashing(unittest.TestCase):

    def test_same_input_same_sha256(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add("a", "hello world", "src")
            E.add("b", "hello world", "src")
            self.assertEqual(E.items["a"]["sha256"], E.items["b"]["sha256"])
            expected = hashlib.sha256(b"hello world").hexdigest()
            self.assertEqual(E.items["a"]["sha256"], expected)

    def test_different_input_different_sha256(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add("a", "hello", "src")
            E.add("b", "world", "src")
            self.assertNotEqual(E.items["a"]["sha256"], E.items["b"]["sha256"])

    def test_empty_text_is_valid(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add("empty", "", "src")
            self.assertEqual(
                E.items["empty"]["sha256"],
                hashlib.sha256(b"").hexdigest(),
            )


class TestEvidenceLabelSanitization(unittest.TestCase):

    def test_safe_label_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add("nginx-T", "body", "nginx -T")
            self.assertEqual(E.items["nginx-T"]["file"], "nginx-T.txt")
            self.assertTrue(os.path.exists(os.path.join(td, "nginx-T.txt")))

    def test_unsafe_chars_become_underscore(self):
        # Production: re.sub(r"[^A-Za-z0-9_.-]", "_", label) + ".txt"
        label = "jail logpath vs vsftpd_log_file=/var/log/vsftpd.log"
        expected_fn = _SANITIZE.sub("_", label) + ".txt"
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add(label, "body", "src")
            self.assertEqual(E.items[label]["file"], expected_fn)
            self.assertTrue(os.path.exists(os.path.join(td, expected_fn)))

    def test_file_contents_match_input(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            text = "line1\nline2\n"
            E.add("sample", text, "src")
            path = os.path.join(td, E.items["sample"]["file"])
            with open(path) as f:
                self.assertEqual(f.read(), text)


class TestEvidenceMetadata(unittest.TestCase):

    def test_items_shape(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            E.add("lab", "body", "the-source")
            item = E.items["lab"]
            self.assertEqual(item["source"], "the-source")
            self.assertEqual(item["file"], "lab.txt")
            self.assertIn("sha256", item)
            self.assertIn("captured", item)
            self.assertTrue(len(item["captured"]) >= 10)  # non-empty timestamp

    def test_add_returns_the_text(self):
        with tempfile.TemporaryDirectory() as td:
            E = Evidence(td)
            out = E.add("lab", "returned", "src")
            self.assertEqual(out, "returned")


if __name__ == "__main__":
    unittest.main(verbosity=2)
