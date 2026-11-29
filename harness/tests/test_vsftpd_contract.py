#!/usr/bin/env python3
"""
Fixture-based tests for the vsftpd ↔ fail2ban log-format contract.

These exercise the three branches that a unit test on logpath_matches
alone cannot cover:

  1. syslog_enable=YES          → high contract_breach
  2. no native log written      → high contract_breach (std_format / xferlog off)
  3. native log written but
     jail logpath does not match → high contract_breach (or pass when it does)

Also pins the "happy path" (good.conf + matching jail → ok() recorded,
no contract_breach findings).

Run:
    python3 tests/test_vsftpd_contract.py
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from stackalign_audit import Report, Evidence, check_vsftpd  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "vsftpd")


def _run(cfg_name, jails):
    """Run check_vsftpd against a fixture config with a synthetic jail map."""
    cfg = os.path.join(FIXTURES, cfg_name)
    R = Report()
    # Evidence writes into a temp dir so tests leave no residue
    with tempfile.TemporaryDirectory() as td:
        E = Evidence(td)
        check_vsftpd(R, E, jails, cfg_path=cfg)
    return R


def _findings_of_type(R, type_):
    return [f for f in R.findings if f.type == type_]


def _keys(R):
    return [f.key for f in R.findings]


class TestVsftpdLogContract(unittest.TestCase):

    def test_good_config_matching_jail_passes_contract(self):
        jails = {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}
        R = _run("good.conf", jails)
        contract = _findings_of_type(R, "contract_breach")
        self.assertEqual(contract, [],
                         f"expected no contract_breach, got: {[f.key for f in contract]}")
        self.assertTrue(
            any("matches jail logpath" in p or "native log" in p for p in R.passed),
            f"expected an ok() for matching logpath, got passed={R.passed}"
        )

    def test_good_config_glob_jail_passes(self):
        jails = {"vsftpd": {"logpath": "/var/log/*.log"}}
        R = _run("good.conf", jails)
        contract = _findings_of_type(R, "contract_breach")
        self.assertEqual(contract, [])

    def test_syslog_enable_is_high_contract_breach(self):
        jails = {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}
        R = _run("syslog_on.conf", jails)
        hits = [f for f in R.findings
                if f.type == "contract_breach" and "syslog_enable" in f.key]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].severity, "high")

    def test_std_format_is_high_contract_breach(self):
        # xferlog_std_format=YES → no FAIL LOGIN in the log the jail reads
        jails = {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}
        R = _run("std_format.conf", jails)
        hits = [f for f in R.findings
                if f.type == "contract_breach" and "xferlog_std_format" in f.key]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].severity, "high")

    def test_logpath_mismatch_is_high_contract_breach(self):
        jails = {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}  # does not match custom file
        R = _run("logpath_mismatch.conf", jails)
        hits = [f for f in R.findings
                if f.type == "contract_breach" and "jail logpath" in f.key]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].severity, "high")

    def test_missing_jail_is_insufficient_evidence(self):
        R = _run("good.conf", jails={})  # no vsftpd jail at all
        self.assertTrue(
            any(i["layer"] == "fail2ban" for i in R.insufficient),
            f"expected INSUFFICIENT_EVIDENCE for missing jail, got {R.insufficient}"
        )


class TestVsftpdHardeningBasics(unittest.TestCase):
    """A few of the pure-config hardening checks that don't need a live host."""

    def test_anonymous_default_is_flagged(self):
        # Fixture deliberately omits anonymous_enable → default YES → high
        cfg = os.path.join(FIXTURES, "syslog_on.conf")  # has no anonymous_enable=NO
        # Actually syslog_on.conf also lacks it; good.conf has it =NO.
        # Create a minimal one-liner fixture on the fly.
        with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as f:
            f.write("ssl_enable=YES\nchroot_local_user=YES\n")
            path = f.name
        try:
            R = Report()
            with tempfile.TemporaryDirectory() as td:
                E = Evidence(td)
                check_vsftpd(R, E, {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}, path)
            hits = [f for f in R.findings if f.key == "anonymous_enable"]
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0].severity, "high")
        finally:
            os.unlink(path)

    def test_anonymous_disabled_not_flagged(self):
        jails = {"vsftpd": {"logpath": "/var/log/vsftpd.log"}}
        R = _run("good.conf", jails)
        hits = [f for f in R.findings if f.key == "anonymous_enable"]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
