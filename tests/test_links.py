"""Links in an entry SKILL.md must resolve; every reference must be linked."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
LINK = re.compile(r"\]\((?!https?://)([^)#]+)\)")


def groups():
    return sorted(d for d in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, d)))


class TestLinks(unittest.TestCase):
    def test_links_resolve(self):
        for g in groups():
            path = os.path.join(SKILLS, g, "SKILL.md")
            base = os.path.dirname(path)
            text = open(path, encoding="utf-8").read()
            for target in LINK.findall(text):
                target = target.strip().split()[0]
                with self.subTest(group=g, target=target):
                    self.assertTrue(os.path.exists(os.path.normpath(os.path.join(base, target))),
                                    f"broken link in {g}: {target}")

    def test_no_orphan_references(self):
        for g in groups():
            entry = open(os.path.join(SKILLS, g, "SKILL.md"), encoding="utf-8").read()
            refdir = os.path.join(SKILLS, g, "references")
            if not os.path.isdir(refdir):
                continue
            for f in sorted(os.listdir(refdir)):
                if f.endswith(".md") and not f.endswith(".zh-CN.md"):
                    with self.subTest(group=g, ref=f):
                        self.assertIn(f, entry, f"{g}/references/{f} is never linked")


if __name__ == "__main__":
    unittest.main()
