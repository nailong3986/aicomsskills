"""The design brief: template shape and the brief new/check gate.

The brief is the pre-work contract. These tests pin its five sections, its header
fields, and the rule that an unfilled brief cannot be frozen (check must fail on an
empty device table, pass once a device row and a target exist).
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _layout import SKILLS  # noqa: E402

TEMPLATE = os.path.join(SKILLS, "optimizer", "references", "design-brief-template.md")
RECORDER = os.path.join(ROOT, "design_cases", "case_record.py")
CASE = os.path.join(ROOT, "design_cases", "fixture-pass-two-stage.json")
SECTIONS = ["一、拓扑要求", "二、交付结构", "三、绘图要求", "四、验证要求", "五、交付证据"]
HEADERS = ["task_id", "case_id", "mode", "引用用例", "targets"]


def run(args):
    return subprocess.run([sys.executable, RECORDER, *args], capture_output=True,
                          text=True, encoding="utf-8", timeout=120)


@unittest.skipUnless(os.path.exists(TEMPLATE), "no brief template in this checkout")
class TestBriefTemplate(unittest.TestCase):
    def test_five_sections_present(self):
        text = open(TEMPLATE, encoding="utf-8").read()
        for h in SECTIONS:
            self.assertIn(h, text)

    def test_header_fields_documented(self):
        text = open(TEMPLATE, encoding="utf-8").read()
        for k in HEADERS:
            self.assertIn(k, text)
        self.assertIn("符合性对照", text)
        self.assertIn("changelog", text)

    def test_freeze_rules_documented(self):
        text = open(TEMPLATE, encoding="utf-8").read()
        self.assertIn("不升版", text)          # W/L 迭代不升版
        self.assertIn("本节不适用", text)      # size-only 允许不适用


@unittest.skipUnless(os.path.exists(CASE), "no fixture case in this checkout")
class TestBriefGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="brief-")
        self.task = os.path.join(self.tmp, "2026-12-08-unit")

    def test_new_then_check_fails_until_filled(self):
        res = run(["brief", "new", "--task", self.task, "--case", "fixture-pass-two-stage"])
        self.assertEqual(res.returncode, 0, res.stderr)
        brief = os.path.join(self.task, "brief.md")
        self.assertTrue(os.path.exists(brief))
        self.assertTrue(os.path.isdir(os.path.join(self.task, "netlist")))

        res = run(["brief", "check", "--task", self.task])
        self.assertNotEqual(res.returncode, 0, "空器件表的任务书不该通过冻结检查")
        self.assertIn("器件表为空", res.stdout)

        text = open(brief, encoding="utf-8").read()
        text = text.replace("|  |  |  |  |  |  |  |  |",
                            "| M1 | 输入对管 | 20u/0.5u | 4 | o1 | inp | tail | vss! |")
        open(brief, "w", encoding="utf-8", newline="\n").write(text)
        res = run(["brief", "check", "--task", self.task])
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_missing_section_fails(self):
        run(["brief", "new", "--task", self.task, "--case", "fixture-pass-two-stage"])
        brief = os.path.join(self.task, "brief.md")
        text = open(brief, encoding="utf-8").read().replace("## 四、验证要求", "## 验证")
        open(brief, "w", encoding="utf-8", newline="\n").write(text)
        res = run(["brief", "check", "--task", self.task])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("缺节", res.stdout)


if __name__ == "__main__":
    unittest.main()