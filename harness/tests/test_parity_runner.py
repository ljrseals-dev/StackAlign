#!/usr/bin/env python3
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "parity"))
from run_parity import discover_fixtures, fixture_exists, fixture_system_path, normalize


class TestFixtureFilesystemAdapter(unittest.TestCase):
    def test_maps_etc_and_var_only_when_enabled(self):
        with tempfile.TemporaryDirectory() as td:
            previous = os.environ.get("STACKALIGN_FIXTURE_ROOTFS")
            os.environ["STACKALIGN_FIXTURE_ROOTFS"] = td
            try:
                expected = os.path.join(td, "etc", "default", "ufw")
                self.assertEqual(fixture_system_path("/etc/default/ufw"), expected)
                self.assertEqual(fixture_system_path("/var/log/example.log"),
                                 os.path.join(td, "var", "log", "example.log"))
                self.assertEqual(fixture_system_path("/tmp/outside"), "/tmp/outside")
                os.makedirs(os.path.dirname(expected))
                with open(expected, "w", encoding="utf-8") as stream:
                    stream.write("IPV6=no\\n")
                self.assertTrue(fixture_exists("/etc/default/ufw"))
                self.assertFalse(fixture_exists("/etc/passwd"))
            finally:
                if previous is None:
                    os.environ.pop("STACKALIGN_FIXTURE_ROOTFS", None)
                else:
                    os.environ["STACKALIGN_FIXTURE_ROOTFS"] = previous

    def test_preserves_host_paths_when_adapter_is_disabled(self):
        previous = os.environ.pop("STACKALIGN_FIXTURE_ROOTFS", None)
        try:
            self.assertEqual(fixture_system_path("/etc/default/ufw"), "/etc/default/ufw")
        finally:
            if previous is not None:
                os.environ["STACKALIGN_FIXTURE_ROOTFS"] = previous


class TestParityNormalization(unittest.TestCase):
    def test_normalizes_order_and_ignores_display_ids(self):
        first = {
            "verdict": "Conditionally Aligned",
            "findings": [
                {"id": "F-02", "layer": "vsftpd", "key": "ssl_enable",
                 "severity": "high", "type": "misalignment"},
                {"id": "F-01", "layer": "nginx", "key": "tls",
                 "severity": "medium", "type": "misalignment"},
            ],
            "insufficient_evidence": [{"layer": "firewall", "missing": "rules", "inspect": "ufw"}],
        }
        second = {
            "verdict": "Conditionally Aligned",
            "findings": [
                {"id": "X-9", "layer": "nginx", "key": "tls",
                 "severity": "MEDIUM", "type": "misalignment"},
                {"id": "X-8", "layer": "vsftpd", "key": "ssl_enable",
                 "severity": "HIGH", "type": "misalignment"},
            ],
            "insufficient_evidence": [{"layer": "firewall", "missing": "rules", "inspect": "other"}],
        }
        self.assertEqual(normalize(first), normalize(second))

    def test_duplicate_finding_identity_is_rejected(self):
        report = {
            "verdict": "Conditionally Aligned",
            "findings": [
                {"layer": "nginx", "key": "tls", "severity": "high", "type": "x"},
                {"layer": "nginx", "key": "tls", "severity": "medium", "type": "y"},
            ],
            "insufficient_evidence": [],
        }
        with self.assertRaisesRegex(ValueError, "duplicate finding identity"):
            normalize(report)

    def test_missing_evidence_is_not_dropped(self):
        report = {
            "verdict": "Conditionally Aligned",
            "findings": [],
            "insufficient_evidence": [{"layer": "filesystem", "missing": "symlink inventory"}],
        }
        self.assertEqual(
            normalize(report)["insufficient_evidence"],
            [{"layer": "filesystem", "missing": "symlink inventory"}],
        )

    def test_edge_case_corpus_is_not_a_runnable_host_fixture(self):
        names = [p.name for p in discover_fixtures([])]
        self.assertIn("minimal-host", names)
        self.assertNotIn("nginx-edge-cases", names)

    def test_all_nginx_parser_edge_inputs_are_present(self):
        corpus = Path(__file__).resolve().parent / "parity" / "fixtures" / "nginx-edge-cases"
        cases = sorted(p.name for p in corpus.glob("*.conf"))
        self.assertEqual(len(cases), 8)
        self.assertIn("07_malformed.conf", cases)
        self.assertIn("05_location_precedence.conf", cases)



class TestPythonGoldenCompare(unittest.TestCase):
    """Python-only golden mode: guards the oracle against drift. Not C++ parity."""

    RUNNER = str(Path(__file__).resolve().parent / "parity" / "run_parity.py")

    def _run(self, *args):
        import subprocess
        return subprocess.run([sys.executable, self.RUNNER, *args],
                              capture_output=True, text=True, timeout=120)

    def test_checked_in_goldens_match_python_output(self):
        goldens = Path(self.RUNNER).parent / "expected"
        if not any(goldens.glob("*.json")):
            self.skipTest("no goldens captured yet")
        result = self._run("--compare-python-goldens")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("not Python/C++ parity", result.stdout)

    def test_modes_are_mutually_exclusive(self):
        result = self._run("--capture-python-goldens", "--compare-python-goldens")
        self.assertEqual(result.returncode, 2)

    def test_missing_golden_fails_closed(self):
        import shutil
        goldens = Path(self.RUNNER).parent / "expected"
        golden = goldens / "minimal-host.json"
        if not golden.is_file():
            self.skipTest("no golden to hide")
        backup = golden.with_suffix(".bak")
        shutil.move(golden, backup)
        try:
            result = self._run("--compare-python-goldens", "minimal-host")
            self.assertEqual(result.returncode, 1)
            self.assertIn("golden missing", result.stdout)
        finally:
            shutil.move(backup, golden)

if __name__ == "__main__":
    unittest.main(verbosity=2)
