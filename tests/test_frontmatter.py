"""Every skills/<group>/SKILL.md must have valid frontmatter and stay thin."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")


def skill_dirs():
    return sorted(d for d in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, d)))


def parse_frontmatter(text):
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = {}
    for line in parts[1].splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line.strip())
        if m:
            data[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return data


class TestEntryPoints(unittest.TestCase):
    def test_five_groups(self):
        self.assertEqual(skill_dirs(), ["netlist", "optimizer", "search", "spectre", "virtuoso"])

    def test_frontmatter(self):
        for name in skill_dirs():
            with self.subTest(skill=name):
                text = open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8").read()
                fm = parse_frontmatter(text)
                self.assertEqual(fm.get("name"), name)
                desc = fm.get("description", "")
                self.assertGreaterEqual(len(desc), 40, "description too short to route on")
                self.assertLessEqual(len(desc), 1024, "description too long")

    def test_entry_stays_thin(self):
        for name in skill_dirs():
            with self.subTest(skill=name):
                lines = open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8").read().splitlines()
                self.assertLessEqual(len(lines), 120, f"{name}: {len(lines)} lines, split into references")


if __name__ == "__main__":
    unittest.main()
