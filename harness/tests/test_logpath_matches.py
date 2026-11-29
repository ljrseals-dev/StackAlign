#!/usr/bin/env python3
"""
Unit tests for the highest-risk v2 behavior: logpath_matches.

These tests lock the *actual* semantics present in the pinned
scripts/stackalign_audit.py (v2). They deliberately include the residual
substring false-positive that still exists via the third clause of the
function, so that any future tightening of that clause is visible as a
test failure rather than a silent change.

Run from the harness root:
    python3 -m pytest tests/test_logpath_matches.py -v
or:
    python3 tests/test_logpath_matches.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from stackalign_audit import logpath_matches  # noqa: E402


class TestLogpathMatches(unittest.TestCase):
    """Pin the three matching modes as they exist in v2."""

    def test_exact_match(self):
        self.assertTrue(logpath_matches("/var/log/vsftpd.log", "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches(" /var/log/vsftpd.log ", "/var/log/vsftpd.log"))

    def test_exact_no_match_unrelated(self):
        self.assertFalse(logpath_matches("/var/log/vsftpd.log", "/var/log/other.log"))

    def test_python_list_repr(self):
        # fail2ban-client get often returns a Python list repr
        configured = "['/var/log/vsftpd.log']"
        self.assertTrue(logpath_matches(configured, "/var/log/vsftpd.log"))

    def test_space_separated_list(self):
        configured = "/var/log/nginx/error.log /var/log/vsftpd.log"
        self.assertTrue(logpath_matches(configured, "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches(configured, "/var/log/nginx/error.log"))
        self.assertFalse(logpath_matches(configured, "/var/log/other.log"))

    def test_glob_star(self):
        # The intended v2 improvement: jail configured with a glob matches the concrete file
        self.assertTrue(logpath_matches("/var/log/*.log", "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches("/var/log/vsftpd*", "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches("/var/log/vsftpd.log*", "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches("/var/log/vsftpd.log*", "/var/log/vsftpd.log.1"))

    def test_glob_does_not_overmatch_unrelated(self):
        self.assertFalse(logpath_matches("/var/log/nginx/*.log", "/var/log/vsftpd.log"))

    def test_directory_prefix_allowance(self):
        # Third clause: "also allow the jail reading a directory that contains the actual file"
        self.assertTrue(logpath_matches("/var/log/", "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches("/var/log", "/var/log/vsftpd.log"))

    def test_mixed_list_with_glob(self):
        configured = "['/var/log/nginx/error.log', '/var/log/*.log']"
        self.assertTrue(logpath_matches(configured, "/var/log/vsftpd.log"))
        self.assertTrue(logpath_matches(configured, "/var/log/nginx/error.log"))

    def test_empty_or_garbage(self):
        self.assertFalse(logpath_matches("", "/var/log/vsftpd.log"))
        self.assertFalse(logpath_matches("[]", "/var/log/vsftpd.log"))
        self.assertFalse(logpath_matches("   ", "/var/log/vsftpd.log"))


class TestResidualSubstringBehavior(unittest.TestCase):
    """
    Document the residual false-positive that still exists in v2.

    When the jail is configured with an *exact* path that has a directory
    component, the third clause (`pat in actual`) treats any longer path that
    contains that string as a match. Consequently:

        logpath_matches("/var/log/vsftpd.log", "/var/log/vsftpd.log.1")  → True

    This is the classic substring false-positive that pure glob matching was
    meant to eliminate. It is not a test failure of the *intended* contract;
    it is a characterization of the current implementation so that a future
    tightening (e.g. requiring the match to be a path-component boundary or
    dropping the third clause when the pattern contains no wildcards) will
    surface as a deliberate change rather than a silent drift.
    """

    def test_exact_path_matches_rotated_via_substring(self):
        # Current (v2) behavior — residual false positive
        self.assertTrue(
            logpath_matches("/var/log/vsftpd.log", "/var/log/vsftpd.log.1"),
            "v2 still matches rotated log via the third clause; "
            "this documents the residual, not the ideal"
        )

    def test_glob_true_that_old_substring_check_would_have_missed(self):
        # This *is* the intended improvement and must stay true
        self.assertTrue(logpath_matches("/var/log/*.log", "/var/log/vsftpd.log"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
