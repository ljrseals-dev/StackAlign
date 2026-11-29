#!/usr/bin/env python3
"""
Fixture-based tests for the UFW / passive-range contract.

Three distinct findings, three severities — each needs its own good case:

  1. UFW inactive                         → critical misalignment
  2. Default incoming not deny            → high misalignment
  3. pasv range missing from vsftpd.conf  → medium contract_breach
  4. pasv range set but no UFW rule       → high contract_breach
  5. pasv range set AND rule present      → no finding (the good case)

Fixtures under tests/fixtures/ufw/*.txt are canned `ufw status verbose`
output. The vsftpd side is a synthetic dict passed as `v`.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import stackalign_audit as sa  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "ufw")


def _load(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


def _run(ufw_name, v=None, jails=None, iptables_dump=None):
    """Per-test scoped sh patch. Only ufw / iptables / nft receive canned data."""
    ufw_dump = _load(ufw_name)
    calls = []

    def fake_sh(args, timeout=30):
        calls.append(list(args))
        if not args:
            return None
        if args[0] == "ufw":
            return ufw_dump
        if args[0] == "iptables":
            return iptables_dump if iptables_dump is not None else ""
        if args[0] == "nft":
            return ""
        if args[0] == "ip6tables":
            return ""
        return None

    R = sa.Report()
    with tempfile.TemporaryDirectory() as td:
        E = sa.Evidence(td)
        with mock.patch.object(sa, "sh", side_effect=fake_sh):
            with mock.patch.object(sa, "read", return_value=""):  # no /etc/default/ufw
                sa.check_firewall(R, E, jails or {}, v)

    if not any(c and c[0] == "ufw" for c in calls):
        raise AssertionError(
            "check_firewall never called sh(['ufw', ...]); "
            "fixture delivery is disconnected from the production path"
        )
    return R


def _by_key(R, key_substr):
    return [f for f in R.findings if key_substr in f.key]


class TestUfwActive(unittest.TestCase):

    def test_inactive_is_critical(self):
        R = _run("inactive.txt")
        hits = _by_key(R, "ufw status")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "critical")
        self.assertEqual(hits[0].type, "misalignment")

    def test_active_not_flagged_for_status(self):
        R = _run("active_with_pasv.txt", v={"pasv_min_port": "40000", "pasv_max_port": "40100"})
        hits = _by_key(R, "ufw status")
        self.assertEqual(hits, [], f"unexpected status finding: {[f.key for f in hits]}")


class TestUfwDefaultPolicy(unittest.TestCase):

    def test_default_allow_is_high(self):
        R = _run("active_default_allow.txt")
        hits = _by_key(R, "ufw default incoming")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "high")

    def test_default_deny_not_flagged(self):
        R = _run("active_with_pasv.txt", v={"pasv_min_port": "40000", "pasv_max_port": "40100"})
        hits = _by_key(R, "ufw default incoming")
        self.assertEqual(hits, [])


class TestPasvRangeContract(unittest.TestCase):
    """The three-way branch the guidance called out explicitly."""

    def test_range_absent_from_vsftpd_is_medium(self):
        # v present but no pasv_min/max keys
        R = _run("active_with_pasv.txt", v={"ssl_enable": "YES"})
        hits = _by_key(R, "pasv_min_port/pasv_max_port")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "medium")
        self.assertEqual(hits[0].type, "contract_breach")

    def test_range_set_but_no_ufw_rule_is_high(self):
        R = _run("active_no_pasv.txt",
                 v={"pasv_min_port": "40000", "pasv_max_port": "40100"})
        hits = _by_key(R, "pasv range")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "high")
        self.assertEqual(hits[0].type, "contract_breach")

    def test_range_set_and_rule_present_no_finding(self):
        # The good case — load-bearing for the two bad cases above
        R = _run("active_with_pasv.txt",
                 v={"pasv_min_port": "40000", "pasv_max_port": "40100"})
        hits = _by_key(R, "pasv range")
        self.assertEqual(hits, [], f"over-fire on good fixture: {[f.key for f in hits]}")
        hits_absent = _by_key(R, "pasv_min_port/pasv_max_port")
        self.assertEqual(hits_absent, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
