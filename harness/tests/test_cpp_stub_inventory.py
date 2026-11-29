import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INVENTORY = ROOT / "parity" / "cpp_stub_inventory.json"


class TestCppStubInventory(unittest.TestCase):
    def test_promotion_remains_blocked_and_partial_ports_are_explicit(self):
        data = json.loads(INVENTORY.read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "PARTIAL_NOT_PARITY")
        self.assertTrue(data["promotion_blocker"])
        self.assertEqual(len(data["modules"]), 6)
        for module in data["modules"]:
            with self.subTest(module=module["file"]):
                source_path = ROOT.parent / module["file"]
                self.assertTrue(source_path.is_file())
                source = source_path.read_text(encoding="utf-8")
                if module["function"] == "check_vsftpd":
                    self.assertEqual(module["status"], "partial")
                    self.assertIn("report.add(", source)
                    self.assertIn("report.need(", source)
                    self.assertNotIn("C++ vsftpd checks are not ported yet", source)
                elif module["function"] == "check_fail2ban":
                    self.assertEqual(module["status"], "partial")
                    self.assertIn("fail2ban-client status", source)
                    self.assertIn("nginx-limit-req filter/logpath", source)
                    self.assertIn("allowlisted jail names", source)
                else:
                    self.assertEqual(module["status"], "stub")
                    self.assertIn("r.need(", source)

if __name__ == "__main__":
    unittest.main(verbosity=2)
