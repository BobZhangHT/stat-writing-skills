r"""
Stdlib unittest: no file of this repository names one person's computer.

Run from repo root:
    python -m unittest tests.test_no_personal_paths

The repository is public and its documents are run on other machines. A path such as
C:\Users\<somebody>\.claude\skills shows a user name and works nowhere else; write
"$HOME/.claude/skills/...", which bash, zsh and PowerShell all expand.

Both repositories keep the same copy of this file.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_OF_SOMEBODY = re.compile(r"(?<![\w.])(?:[A-Za-z]:)?[\\/]{1,2}(?:Users|home)[\\/]{1,2}([A-Za-z0-9][\w.-]*)")
PLACEHOLDERS = {"me", "you", "name", "user", "username"}
NOT_TEXT = {".pdf", ".png", ".jpg", ".zip", ".gz", ".pyc"}


def personal_paths(text: str) -> list[str]:
    return [m.group(0) for m in HOME_OF_SOMEBODY.finditer(text) if m.group(1) not in PLACEHOLDERS]


class NoPersonalPathsTest(unittest.TestCase):
    def test_the_pattern(self):
        somebody = "somebody"
        for path in (f"C:\\Users\\{somebody}\\x", f"C:\\\\Users\\\\{somebody}\\\\x", f"C:/Users/{somebody}/x",
                     f"/Users/{somebody}/x", f"/home/{somebody}/x"):
            self.assertEqual(len(personal_paths(f'run "{path}" now')), 1, path)
        for text in ("C:/Users/me/.claude/skills", "$HOME/.claude/skills", "https://example.org/home/page.html"):
            self.assertEqual(personal_paths(text), [], text)

    def test_no_file_holds_one(self):
        found = []
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            if not path.is_file() or {".git", "__pycache__"} & set(rel.parts) or path.suffix in NOT_TEXT:
                continue
            for p in personal_paths(path.read_text(encoding="utf-8", errors="replace")):
                found.append(f"{rel}: {p}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
