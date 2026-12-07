"""Design cases keep the schema that makes them comparable; the recorder is usable.

Covers: schema fields, iterations ordering, the recorder running, the query/index/cite
interface that makes the library actually consumable, and the drift guard between the
working copy's recorder and the package copy.
"""
import hashlib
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
FILES = sorted(f for f in os.listdir(CASES)
               if f.endswith(".json") and f != "schema.json") if os.path.isdir(CASES) else []
REQUIRED = ("case_id", "pdk", "topology_family", "targets", "corners", "iterations", "outcome")
STATUS = {"PASS", "FAIL", "IN-PROGRESS", "SEARCH-CONVERGED"}
RECORDER = os.path.join(CASES, "case_record.py")


def run(args):
    return subprocess.run([sys.executable, RECORDER, *args],
                          capture_output=True, text=True, encoding="utf-8",
                          timeout=120)


class TestCases(unittest.TestCase):
    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_schema(self):
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                self.assertEqual([k for k in REQUIRED if k not in case], [])
                self.assertEqual(case["case_id"], name[:-5])
                self.assertTrue(case["targets"])
                self.assertGreaterEqual(len(case["corners"]), 2)
                self.assertIn(case["outcome"]["status"], STATUS)

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_targets_are_explicit(self):
        """新式用例（schema_version>=2）必须写 {min}/{max}；历史用例不追溯改判据。"""
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                if case.get("schema_version", 1) < 2:
                    continue
                bare = [k for k, v in case["targets"].items() if not isinstance(v, dict)]
                self.assertEqual(bare, [], f"bare-number targets need {{min}}/{{max}}: {bare}")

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
    def test_outcome_pass_requires_full_signoff(self):
        """声明了 signoff_corners 的用例：PASS 必须有 7 角且每角有数据。

        历史的 12 个 case 没有这个字段（当时用 corners 兼作角集），不追溯改判据——
        它们由 `case_record.py lint` 报告，而不是在这里判失败。
        """
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                signoff = case.get("signoff_corners")
                if signoff is None:
                    continue
                if case["outcome"]["status"] != "PASS":
                    continue
                data = case.get("corners_latest") or {}
                self.assertGreaterEqual(len(signoff), 7, "PASS 需要 7 角签核集")
                missing = [c for c in signoff if c not in data]
                self.assertEqual(missing, [], f"缺角数据: {missing}")

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_single_authoritative_corner_block(self):
        """corners_latest 只有一个；旧角数据必须以 corners_v1_* 之类的名字保留。"""
        for name in FILES:
            with self.subTest(case=name):
                case = json.load(open(os.path.join(CASES, name), encoding="utf-8"))
                self.assertNotIn("corner_latest", case, "统一用 corners_latest")

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_recorder_runs(self):
        res = run(["list"])
        self.assertEqual(res.returncode, 0, res.stderr)
        for name in FILES:
            self.assertIn(name[:-5], res.stdout)

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_query_topology_and_mechanism(self):
        q1 = run(["query", "--topology", "两级"])
        self.assertEqual(q1.returncode, 0, q1.stderr)
        self.assertIn("fixture-pass-two-stage", q1.stdout)

        q2 = run(["query", "--mechanism", "headroom"])
        self.assertEqual(q2.returncode, 0, q2.stderr)
        self.assertIn("fixture", q2.stdout)

        q3 = run(["query", "--topology", "不存在的拓扑xyz"])
        self.assertEqual(q3.returncode, 0, q3.stderr)
        self.assertIn("no match", q3.stdout)

    @unittest.skipUnless(FILES, "no design_cases in this checkout")
    def test_index_and_cite(self):
        idx = run(["index"])
        self.assertEqual(idx.returncode, 0, idx.stderr)
        text = open(os.path.join(CASES, "INDEX.md"), encoding="utf-8").read()
        self.assertIn("失败机制 → 案例", text)
        self.assertIn("fixture-pass-two-stage", text)
        self.assertIn("corner-collapse", text)

        cite = run(["cite", "--case", "fixture-pass-two-stage", "--lesson", "0"])
        self.assertEqual(cite.returncode, 0, cite.stderr)
        self.assertIn("case fixture-pass-two-stage", cite.stdout)
        self.assertIn("lessons[0]", cite.stdout)


class TestRecorderDrift(unittest.TestCase):
    """包内副本与工作区根目录的记录器必须逐字节一致。"""

    def test_same_as_workspace_copy(self):
        top = os.path.join(os.path.dirname(ROOT), "design_cases", "case_record.py")
        pkg = os.path.join(CASES, "case_record.py")
        if not (os.path.exists(top) and os.path.exists(pkg)):
            self.skipTest("single checkout: no workspace copy to compare")
        h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
        self.assertEqual(h(top), h(pkg), "同步两份 case_record.py（工作区根与包内）")


if __name__ == "__main__":
    unittest.main()