"""The router must index the five groups and route Chinese symptoms to the right one."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sandbox(tmp):
    for item in ("skills", "tools", "memory"):
        src = os.path.join(ROOT, item)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(tmp, item))
    src = os.path.join(ROOT, ".skill-aliases.json")
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(tmp, ".skill-aliases.json"))
    return os.path.join(tmp, "tools", "skill_router.py")


def run(script, args, cwd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, script, *args], cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=180)


class TestRouter(unittest.TestCase):
    def test_build_indexes_five_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = sandbox(tmp)
            res = run(script, ["build"], tmp)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("indexed 5 skills", res.stdout)
            index_path = os.path.join(tmp, "tools", "SKILLS_INDEX.md")
            if not os.path.exists(index_path):
                index_path = os.path.join(tmp, "SKILLS_INDEX.md")
            index = open(index_path, encoding="utf-8").read()
            for group in ("virtuoso", "spectre", "netlist", "optimizer", "search"):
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
