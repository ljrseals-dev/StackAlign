#!/usr/bin/env python3
"""
Fixture-based tests for the high-value nginx routing and TLS checks.

check_nginx shells out to `nginx -T`. We feed it canned dumps via a
monkey-patch of stackalign_audit.sh so the tests run without a live nginx
and without root.

Fixtures live under tests/fixtures/nginx/*.nginx-T

Coverage:
  - missing location /ftp/          → high misalignment
  - location /ftp/ without deny     → high misalignment
  - TLS 1.0/1.1 enabled             → high misalignment
  - HSTS missing / no `always`      → medium misalignment
  - good dump                       → none of the above
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import stackalign_audit as sa  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "nginx")


def _load(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


def _run(dump_name, web_root="/var/www/ljrseals-dev", ftp_root="/srv/ljrseals-dev-ftp"):
    """Run check_nginx with a per-test scoped sh monkey-patch.

    Only calls whose first arg is "nginx" receive the canned dump.
    Any other command returns None, so a future test that accidentally
    shares this helper cannot silently get nginx output for a fail2ban
    or ufw call. We also record the exact args so a refactor that stops
    calling sh(["nginx", "-T"]) fails loudly rather than returning
    stale fixtures.
    """
    dump = _load(dump_name)
    calls = []

    def fake_sh(args, timeout=30):
        calls.append(list(args))
        if args and args[0] == "nginx":
            return dump
        return None

    R = sa.Report()
    with tempfile.TemporaryDirectory() as td:
        E = sa.Evidence(td)
        with mock.patch.object(sa, "sh", side_effect=fake_sh):
            facts = sa.check_nginx(R, E, web_root, ftp_root)

    if not any(c and c[0] == "nginx" for c in calls):
        raise AssertionError(
            "check_nginx never called sh(['nginx', ...]); "
            "fixture delivery is disconnected from the production path"
        )
    return R, facts


def _by_key(R, key_substr):
    return [f for f in R.findings if key_substr in f.key]


class TestNginxFtpDeny(unittest.TestCase):

    def test_missing_ftp_location_is_high(self):
        R, _ = _run("no_ftp_deny.nginx-T")
        hits = _by_key(R, "location /ftp/")
        self.assertTrue(hits, f"expected finding, got keys={[f.key for f in R.findings]}")
        self.assertEqual(hits[0].severity, "high")
        self.assertEqual(hits[0].type, "misalignment")

    def test_ftp_location_without_deny_is_high(self):
        R, _ = _run("ftp_no_deny_body.nginx-T")
        hits = _by_key(R, "location /ftp/ body")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "high")

    def test_good_ftp_deny_not_flagged(self):
        R, _ = _run("good.nginx-T")
        hits = [f for f in R.findings
                if "location /ftp/" in f.key and f.type == "misalignment"]
        self.assertEqual(hits, [], f"unexpected: {[f.key for f in hits]}")


class TestNginxTls(unittest.TestCase):

    def test_tls10_enabled_is_high(self):
        R, _ = _run("tls10_enabled.nginx-T")
        hits = _by_key(R, "ssl_protocols")
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "high")
        self.assertEqual(hits[0].type, "misalignment")

    def test_missing_hsts_is_medium(self):
        R, _ = _run("no_hsts.nginx-T")
        hits = [f for f in R.findings if "Strict-Transport-Security" in f.key]
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "medium")

    def test_good_tls_not_flagged_for_protocols_or_hsts(self):
        R, _ = _run("good.nginx-T")
        proto = _by_key(R, "ssl_protocols")
        hsts = [f for f in R.findings if "Strict-Transport-Security" in f.key]
        self.assertEqual(proto, [])
        self.assertEqual(hsts, [])


class TestNginxFactsExtraction(unittest.TestCase):
    """The facts dict returned by check_nginx is consumed by check_fail2ban."""

    def test_good_dump_yields_rate_and_error_log(self):
        _, facts = _run("good.nginx-T")
        self.assertIsNotNone(facts)
        self.assertEqual(facts["rate"], "10r/s")
        self.assertTrue(any("/var/log/nginx/error.log" in p
                            for p, _ in facts["error_logs"]))
        self.assertIn("/etc/nginx/.htpasswd-pdf", facts["htpasswd_paths"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
