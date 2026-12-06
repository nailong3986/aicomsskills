"""Files must be UTF-8 without BOM and use LF.

Both failures happened for real here: a PowerShell `-Encoding UTF8` write produced a BOM that broke
`ast.parse`, and a Windows rewrite introduced CRLF that made bash report `$'\\r': command not found`.
"""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTS = {".md", ".py", ".json", ".yml", ".yaml"}


def files():
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "node_modules"}]
        for n in names:
            if os.path.splitext(n)[1] in EXTS:
                yield os.path.join(base, n)


class TestEncoding(unittest.TestCase):
    def test_no_bom_and_utf8(self):
        for path in files():
            raw = open(path, "rb").read()
            with self.subTest(file=os.path.relpath(path, ROOT)):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "BOM found")
                try:
                    raw.decode("utf-8")
                except UnicodeDecodeError:
                    self.fail("not valid UTF-8")

    def test_lf_line_endings(self):
        for path in files():
            with self.subTest(file=os.path.relpath(path, ROOT)):
                self.assertNotIn(b"\r\n", open(path, "rb").read(), "CRLF found (use LF)")

    def test_no_credentials(self):
        """Skills must never carry secrets; example paths like /home/<user> are allowed and documented."""
        bad_tokens = ("root1234", "ghp_", "github_pat_", "BEGIN OPENSSH PRIVATE KEY", "BEGIN RSA PRIVATE KEY")
        offenders = []
        for base, dirs, names in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "tests"}]
            for n in names:
                if os.path.splitext(n)[1] not in EXTS:
                    continue
                text = open(os.path.join(base, n), encoding="utf-8", errors="ignore").read()
                for token in bad_tokens:
                    if token in text:
                        offenders.append((os.path.relpath(os.path.join(base, n), ROOT), token))
        self.assertEqual(offenders, [], "credential-like strings found")


if __name__ == "__main__":
    unittest.main()
