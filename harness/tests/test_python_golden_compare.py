"""Python-only golden drift guard regression."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestPythonGoldenCompare(unittest.TestCase):
    def test_minimal_host_matches_checked_in_python_golden(self):
        result = subprocess.run(
            [sys.executable, "tests/parity/run_parity.py",
             "--compare-python-goldens", "minimal-host"],
            cwd=ROOT, capture_output=True, text=True, timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS minimal-host (Python vs golden)", result.stdout)


if __name__ == "__main__":
    unittest.main()
