#!/usr/bin/env python3
"""
Fixture-based tests for check_filesystem overlap and symlink-bridge branches.

Four overlap outcomes + the symlink bridge:

  1. no overlap                         → no finding (good case)
  2. FTP root == web root               → high contract_breach
  3. FTP root inside web root           → high contract_breach
  4. web root inside FTP root           → high contract_breach
  5. symlink from web into FTP tree     → high contract_breach
  6. symlink under web that does NOT
     reach FTP                          → ok() recorded, no breach

Real temp directories are used (no monkey-patch of os.walk / realpath)
so the production path is exercised exactly.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from stackalign_audit import Report, Evidence, check_filesystem  # noqa: E402


def _run(web_root, ftp_root, nginx_facts=None):
    R = Report()
    with tempfile.TemporaryDirectory() as td:
        E = Evidence(td)
        check_filesystem(R, E, web_root, ftp_root, nginx_facts)
    return R


def _by_key(R, key_substr):
    return [f for f in R.findings if key_substr in f.key]


class TestFilesystemOverlap(unittest.TestCase):

    def test_no_overlap_no_finding(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "www")
            ftp = os.path.join(base, "ftp")
            os.makedirs(web)
            os.makedirs(ftp)
            R = _run(web, ftp)
            hits = _by_key(R, "FTP root vs web root")
            self.assertEqual(hits, [], f"over-fire: {[f.key for f in hits]}")

    def test_equal_roots_is_high(self):
        with tempfile.TemporaryDirectory() as base:
            shared = os.path.join(base, "shared")
            os.makedirs(shared)
            R = _run(shared, shared)
            hits = _by_key(R, "FTP root vs web root")
            self.assertTrue(hits)
            self.assertEqual(hits[0].severity, "high")
            self.assertEqual(hits[0].type, "contract_breach")

    def test_ftp_inside_web_is_high(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "www")
            ftp = os.path.join(web, "ftp-data")
            os.makedirs(ftp)
            R = _run(web, ftp)
            hits = _by_key(R, "FTP root vs web root")
            self.assertTrue(hits)
            self.assertEqual(hits[0].severity, "high")

    def test_web_inside_ftp_is_high(self):
        with tempfile.TemporaryDirectory() as base:
            ftp = os.path.join(base, "ftp")
            web = os.path.join(ftp, "www")
            os.makedirs(web)
            R = _run(web, ftp)
            hits = _by_key(R, "FTP root vs web root")
            self.assertTrue(hits)
            self.assertEqual(hits[0].severity, "high")


class TestFilesystemSymlinks(unittest.TestCase):

    def test_symlink_into_ftp_is_high(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "www")
            ftp = os.path.join(base, "ftp")
            os.makedirs(web)
            os.makedirs(ftp)
            # place a real file in ftp and link to it from web
            target = os.path.join(ftp, "secret.txt")
            with open(target, "w") as f:
                f.write("secret")
            link = os.path.join(web, "leak")
            os.symlink(target, link)
            R = _run(web, ftp)
            hits = [f for f in R.findings
                    if f.type == "contract_breach" and "symlink" in f.key]
            self.assertTrue(hits, f"expected symlink bridge finding, got {[f.key for f in R.findings]}")
            self.assertEqual(hits[0].severity, "high")

    def test_harmless_symlink_not_flagged(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "www")
            ftp = os.path.join(base, "ftp")
            other = os.path.join(base, "other")
            os.makedirs(web)
            os.makedirs(ftp)
            os.makedirs(other)
            target = os.path.join(other, "ok.txt")
            with open(target, "w") as f:
                f.write("ok")
            link = os.path.join(web, "harmless")
            os.symlink(target, link)
            R = _run(web, ftp)
            hits = [f for f in R.findings
                    if f.type == "contract_breach" and "symlink" in f.key]
            self.assertEqual(hits, [])
            self.assertTrue(
                any("symlink" in p for p in R.passed),
                f"expected ok() for non-bridging symlinks, got passed={R.passed}"
            )

    def test_no_symlinks_records_ok(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "www")
            ftp = os.path.join(base, "ftp")
            os.makedirs(web)
            os.makedirs(ftp)
            R = _run(web, ftp)
            self.assertTrue(
                any("no symlinks" in p for p in R.passed),
                f"expected ok() for empty walk, got passed={R.passed}"
            )


class TestFilesystemMissingRoots(unittest.TestCase):

    def test_missing_web_root_is_insufficient(self):
        with tempfile.TemporaryDirectory() as base:
            web = os.path.join(base, "does-not-exist")
            ftp = os.path.join(base, "ftp")
            os.makedirs(ftp)
            R = _run(web, ftp)
            self.assertTrue(
                any(i["layer"] == "filesystem" for i in R.insufficient),
                f"expected INSUFFICIENT_EVIDENCE, got {R.insufficient}"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
