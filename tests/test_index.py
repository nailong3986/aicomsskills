"""The router must index the five groups and route Chinese symptoms to the right one."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sandbox(tmp):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _layout import sandbox_copy
    return sandbox_copy(tmp)


def run(script, args, cwd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, script, *args], cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=180)


class TestRouter(unittest.TestCase):
    def test_build_indexes_six_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = sandbox(tmp)
            res = run(script, ["build"], tmp)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("indexed 6 skills", res.stdout)
            from _layout import index_path as idx_at
            index = open(idx_at(tmp), encoding="utf-8").read()
            for group in ("virtuoso", "spectre", "netlist", "optimizer", "layout", "search"):
                self.assertIn(group, index)

    def test_route_chinese_symptoms(self):
        cases = {
            "截图截到错窗口 模态框挡住": "virtuoso",
            "仿真增益不够 相位裕度低": "optimizer",
            "网表模型路径报错": "netlist",
        }
        with tempfile.TemporaryDirectory() as tmp:
            script = sandbox(tmp)
            for query, expect in cases.items():
                with self.subTest(query=query):
                    res = run(script, ["route", query], tmp)
                    self.assertEqual(res.returncode, 0, res.stderr)
                    self.assertIn(expect, res.stdout, f"'{query}' did not hit {expect}")


if __name__ == "__main__":
    unittest.main()
