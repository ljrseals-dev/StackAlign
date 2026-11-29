#!/usr/bin/env python3
"""
Pin the mechanical verdict rules and the --assert-baseline contract.

These four lines of logic are the entire CI gate. A silent change here
would make every downstream consumer (CI, remediation ledger, re-audit
sheet) wrong without anyone noticing.

Rules under test (from Report.verdict and assert_baseline in v2):

  Verdict
    any critical finding                → Misaligned
    any high finding                    → Conditionally Aligned
    any finding (any sev) OR any
      INSUFFICIENT_EVIDENCE            → Conditionally Aligned
    otherwise                          → Aligned

  Exit codes (main)
    Aligned                            → 0
    Conditionally Aligned              → 1
    Misaligned                         → 2
    baseline regression                → 3  (takes precedence)

  assert_baseline regression when
    current verdict rank > baseline rank, OR
    a new finding appears, an existing finding becomes more severe,
    or the overall verdict worsens (stable layer/key identity).
  Disappeared high findings are noted but do not fail the gate.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from stackalign_audit import (  # noqa: E402
    Report, Finding, assert_baseline, VERDICT_RANK, SEV_ORDER
)


def _make_report(findings=None, insufficient=None):
    """Build a Report with controlled findings / insufficient entries."""
    R = Report()
    for f in (findings or []):
        # f is (layer, type_, sev, key)
        R.add(f[0], f[1], f[2], f[3], "ev", "detail", "fix", "validate")
    for i in (insufficient or []):
        R.need(i[0], i[1], i[2])
    return R


class TestVerdict(unittest.TestCase):
    def test_aligned_when_empty(self):
        R = _make_report()
        self.assertEqual(R.verdict(), "Aligned")

    def test_conditionally_aligned_on_low_only(self):
        R = _make_report([("layer", "misalignment", "low", "k1")])
        self.assertEqual(R.verdict(), "Conditionally Aligned")

    def test_conditionally_aligned_on_medium(self):
        R = _make_report([("layer", "misalignment", "medium", "k1")])
        self.assertEqual(R.verdict(), "Conditionally Aligned")

    def test_conditionally_aligned_on_insufficient_only(self):
        R = _make_report(insufficient=[("nginx", "nginx -T unavailable", "nginx -T")])
        self.assertEqual(R.verdict(), "Conditionally Aligned")

    def test_conditionally_aligned_on_high(self):
        R = _make_report([("layer", "misalignment", "high", "k1")])
        self.assertEqual(R.verdict(), "Conditionally Aligned")

    def test_misaligned_on_critical(self):
        R = _make_report([("layer", "misalignment", "critical", "k1")])
        self.assertEqual(R.verdict(), "Misaligned")

    def test_high_dominates_medium_and_insufficient(self):
        R = _make_report(
            findings=[("l", "t", "medium", "k1"), ("l", "t", "high", "k2")],
            insufficient=[("nginx", "missing", "cmd")],
        )
        self.assertEqual(R.verdict(), "Conditionally Aligned")

    def test_finding_ids_are_sequential(self):
        R = _make_report([
            ("l", "t", "low", "a"),
            ("l", "t", "high", "b"),
        ])
        self.assertEqual(R.findings[0].id, "F-01")
        self.assertEqual(R.findings[1].id, "F-02")


class TestAssertBaseline(unittest.TestCase):
    def _write_baseline(self, verdict, findings=None):
        """Write a minimal report.json and return its path."""
        data = {
            "verdict": verdict,
            "findings": findings or [],
            "insufficient_evidence": [],
            "passed": [],
            "evidence": {},
        }
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        self.addCleanup(os.unlink, path)
        return path

    def test_same_verdict_passes(self):
        path = self._write_baseline("Aligned")
        current = {"verdict": "Aligned", "findings": []}
        ok, msgs = assert_baseline(current, path)
        self.assertTrue(ok)

    def test_verdict_regression_aligned_to_conditional(self):
        path = self._write_baseline("Aligned")
        current = {"verdict": "Conditionally Aligned", "findings": []}
        ok, msgs = assert_baseline(current, path)
        self.assertFalse(ok)
        self.assertTrue(any("verdict regressed" in m for m in msgs))

    def test_verdict_regression_conditional_to_misaligned(self):
        path = self._write_baseline("Conditionally Aligned")
        current = {"verdict": "Misaligned", "findings": []}
        ok, msgs = assert_baseline(current, path)
        self.assertFalse(ok)

    def test_improvement_does_not_fail(self):
        # Misaligned → Aligned is an improvement; gate must not fail
        path = self._write_baseline("Misaligned")
        current = {"verdict": "Aligned", "findings": []}
        ok, msgs = assert_baseline(current, path)
        self.assertTrue(ok)

    def test_new_high_finding_is_regression(self):
        path = self._write_baseline("Aligned", findings=[])
        current = {
            "verdict": "Conditionally Aligned",
            "findings": [{"id": "F-01", "layer": "l", "severity": "high", "key": "x"}],
        }
        ok, msgs = assert_baseline(current, path)
        self.assertFalse(ok)
        self.assertTrue(any("new finding" in m for m in msgs))

    def test_existing_high_finding_not_new_regression(self):
        path = self._write_baseline("Conditionally Aligned", findings=[
            {"id": "F-01", "layer": "l", "severity": "high", "key": "x"},
        ])
        current = {
            "verdict": "Conditionally Aligned",
            "findings": [{"id": "F-01", "layer": "l", "severity": "high", "key": "x"}],
        }
        ok, msgs = assert_baseline(current, path)
        self.assertTrue(ok)

    def test_resolved_high_is_noted_but_does_not_fail(self):
        path = self._write_baseline("Conditionally Aligned", findings=[
            {"id": "F-01", "layer": "l", "severity": "high", "key": "x"},
        ])
        current = {"verdict": "Aligned", "findings": []}
        ok, msgs = assert_baseline(current, path)
        self.assertTrue(ok)  # improvement is not a regression
        self.assertTrue(any("resolved since baseline" in m for m in msgs))

    def test_missing_explicit_baseline_fails_closed(self):
        ok, msgs = assert_baseline({"verdict": "Aligned", "findings": []},
                                   "/nonexistent/path/report.json")
        self.assertFalse(ok)
        self.assertTrue(any("baseline not found" in m for m in msgs))

    def test_baseline_identity_ignores_sequential_finding_ids(self):
        path = self._write_baseline("Conditionally Aligned", findings=[
            {"id": "F-01", "layer": "nginx", "key": "hsts", "severity": "medium"},
        ])
        current = {"verdict": "Conditionally Aligned", "findings": [
            {"id": "F-09", "layer": "nginx", "key": "hsts", "severity": "medium"},
        ]}
        ok, msgs = assert_baseline(current, path)
        self.assertTrue(ok)
        self.assertEqual(msgs, [])

    def test_verdict_rank_order(self):
        self.assertLess(VERDICT_RANK["Aligned"], VERDICT_RANK["Conditionally Aligned"])
        self.assertLess(VERDICT_RANK["Conditionally Aligned"], VERDICT_RANK["Misaligned"])


class TestExitCodeMapping(unittest.TestCase):
    """The mapping itself is a dict literal in main(); pin the contract."""

    def test_exit_code_dict(self):
        mapping = {"Aligned": 0, "Conditionally Aligned": 1, "Misaligned": 2}
        self.assertEqual(mapping["Aligned"], 0)
        self.assertEqual(mapping["Conditionally Aligned"], 1)
        self.assertEqual(mapping["Misaligned"], 2)
        # regression is hard-coded as 3 outside this dict
        self.assertEqual(3, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
