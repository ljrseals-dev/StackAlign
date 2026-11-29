#!/usr/bin/env python3
"""Regression tests for the standalone harness wrapper."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import harness  # noqa: E402


class TestReportValidation(unittest.TestCase):
    def test_requires_known_verdict_and_findings(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "report.json"
            path.write_text(json.dumps({"findings": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                harness.read_report(path)

    def test_accepts_valid_report(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "report.json"
            expected = {"verdict": "Aligned", "findings": []}
            path.write_text(json.dumps(expected), encoding="utf-8")
            self.assertEqual(harness.read_report(path), expected)


class TestReportComparison(unittest.TestCase):
    def test_verdict_regression_is_reported(self):
        baseline = {"verdict": "Aligned", "findings": []}
        current = {"verdict": "Conditionally Aligned", "findings": []}
        result = harness.compare_reports(current, baseline)
        self.assertEqual(result[0]["kind"], "verdict_regression")

    def test_high_finding_is_conditional_not_misaligned(self):
        baseline = {"verdict": "Aligned", "findings": []}
        current = {
            "verdict": "Conditionally Aligned",
            "findings": [{
                "id": "F-01", "layer": "vsftpd", "key": "ssl_enable",
                "severity": "high", "type": "misalignment",
            }],
        }
        result = harness.compare_reports(current, baseline)
        self.assertTrue(any(item["kind"] == "new_finding" for item in result))
        self.assertTrue(any(item["kind"] == "verdict_regression" for item in result))

    def test_severity_increase_is_detected(self):
        baseline = {
            "verdict": "Conditionally Aligned",
            "findings": [{
                "id": "F-01", "layer": "nginx", "key": "tls",
                "severity": "low", "type": "misalignment",
            }],
        }
        current = {
            "verdict": "Conditionally Aligned",
            "findings": [{
                "id": "F-22", "layer": "nginx", "key": "tls",
                "severity": "high", "type": "misalignment",
            }],
        }
        result = harness.compare_reports(current, baseline)
        self.assertTrue(any(item["kind"] == "severity_increase" for item in result))
        self.assertFalse(any(item["kind"] == "verdict_regression" for item in result))

    def test_insufficient_evidence_is_not_a_finding(self):
        baseline = {"verdict": "Aligned", "findings": []}
        current = {
            "verdict": "Conditionally Aligned",
            "findings": [{
                "id": "F-01", "layer": "nginx", "key": "INSUFFICIENT_EVIDENCE",
                "severity": "high", "type": "insufficient_evidence",
            }],
        }
        result = harness.compare_reports(current, baseline)
        self.assertFalse(any(item["kind"] == "new_finding" for item in result))
        self.assertTrue(any(item["kind"] == "verdict_regression" for item in result))


if __name__ == "__main__":
    unittest.main(verbosity=2)
