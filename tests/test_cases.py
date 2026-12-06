"""Design cases keep the schema that makes them comparable; the recorder still runs."""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _layout import CASES_REL  # noqa: E402
CASES = os.path.join(ROOT, CASES_REL)
FILES = sorted(f for f in os.listdir(CASES) if f.endswith(".json")) if os.path.isdir(CASES) else []
REQUIRED = ("case_id", "pdk", "topology_family", "targets", "corners", "iterations", "outcome")
STATUS = {"PASS", "FAIL", "IN-PROGRESS"}


class TestCases(unittest.TestCase):
    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_schema(self):
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                self.assertEqual([k for k in REQUIRED if k not in case], [])
                self.assertEqual(case["case_id"], name[:-5])
                self.assertTrue(case["targets"])
                self.assertGreaterEqual(len(case["corners"]), 5)
                self.assertIn(case["outcome"]["status"], STATUS)

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_iterations_numeric_and_ordered(self):
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                steps = [it.get("step") for it in case["iterations"]]
                self.assertEqual(steps, list(range(1, len(steps) + 1)))
                for it in case["iterations"]:
                    self.assertIn(it.get("status"), STATUS)
                    self.assertIn("worst", it)

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_recorder_runs(self):
        res = subprocess.run([sys.executable, os.path.join(CASES, "case_record.py"), "list"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(res.returncode, 0, res.stderr)
        for name in FILES:
            self.assertIn(name[:-5], res.stdout)


if __name__ == "__main__":
    unittest.main()
