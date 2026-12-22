r"""
Stdlib unittest: the paths and the commands in the documents work where the skills are installed.

Run from repo root:
    python3 -m unittest tests.test_documents

Both repositories install into one folder, ~/.claude/skills, and a command is run in the folder of a paper. So
- a relative path starts at the document that names it, and must exist after both repositories are installed;
- a Python command calls python3 (or `uv run python`) with the installed script in quotes, is one line, keeps its
  <placeholders> inside quotes, and is accepted by the argument parser of the script, which is stopped there;
- a shell block is valid bash, with its <placeholders> inside quotes.
The rules for a Python command leave only syntax that bash, zsh and PowerShell share; PowerShell itself is not run.

The files of the other repository are looked up in its checkout beside this one. Without it (as in CI) the list
tests/other_repository.txt stands in, which holds every file of the other repository that a document here names.

Both repositories keep the same copy of this file, each with its own list.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
OTHER = ROOT.parent / ("stat-writing-skills" if (ROOT / "skills").is_dir() else "stat-theory-skills")
LIST = ROOT / "tests" / "other_repository.txt"
SKILLS = "$HOME/.claude/skills/"

FENCE = re.compile(r"\s*(`{3,}|~{3,})\s*([\w+-]*)")
SPAN = re.compile(r"(`+)(.+?)\1")
PYTHON = re.compile(r"(?:uv run )?python(?:3|\.exe)?(?=\s|$)")
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")
PLACEHOLDER = re.compile(r"<[A-Za-z][^<>\n]*>")
DRIVE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:\\\w")

PARSE_ONLY = r"""
import argparse, contextlib, io, json, os, runpy, sys

class Accepted(BaseException):
    pass

def parse_only(self, args=None, namespace=None, parse=argparse.ArgumentParser.parse_args):
    parse(self, args, namespace)
    raise Accepted

argparse.ArgumentParser.parse_args = parse_only
answers = []
for script, arguments in json.load(sys.stdin):
    sys.argv = [script, *arguments]
    sys.path.insert(0, os.path.dirname(script))
    said, answer = io.StringIO(), "does not parse its arguments"
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            runpy.run_path(script, run_name="__main__")
    except Accepted:
        answer = ""
    except SystemExit:
        answer = " ".join(said.getvalue().split()) or "stops before it reads its arguments"
    answers.append(answer)
print(json.dumps(answers))
"""


def once(pairs: list) -> dict:
    """A JSON object in which a key given twice is an error; json.loads would keep the last value and drop the first."""
    if len({key for key, _ in pairs}) < len(pairs):
        raise ValueError("a key is given twice")
    return dict(pairs)


def pinned(call: list) -> bool:
    """Do the fields of the Codex call that opens call[0] name the one model and effort of the protocol? Only the call's
    own fields count: no comment, and no line inside the value of a field (a prompt, instructions). A field given twice
    pins nothing, and a longer name ("...-mini") is another model."""
    def indent(line):
        return len(line) - len(line.lstrip())
    lines = [line for line in call if line.strip()]
    inside = list(itertools.takewhile(lambda line: indent(line) > indent(lines[0]), lines[1:]))
    level = min(map(indent, inside), default=0)
    fields = [m.groups() for m in (re.match(r"""\s*["']?(\w+)["']?\s*:\s*(.*?)\s*(?:\s#.*)?$""", line)
                                   for line in inside if indent(line) == level) if m]
    model, config = ([value for name, value in fields if name == wanted] for wanted in ("model", "config"))
    try:
        efforts = [json.loads(value, object_pairs_hook=once).get("model_reasoning_effort") for value in config]
    except (ValueError, AttributeError):
        efforts = []
    return model == ["gpt-6.3-astra"] and efforts == ["medium"]


def installed(root: Path) -> dict:
    """{path below ~/.claude/skills: file} for one repository."""
    folders = [p for p in (*root.glob("skills/*"), *root.glob("stat-*")) if p.is_dir()]
    return {f"{folder.name}/{p.relative_to(folder).as_posix()}": p for folder in folders for p in folder.rglob("*")
            if p.is_file() and not {"__pycache__", ".DS_Store"} & set(p.parts)}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def blocks(text: str):
    """(line number, language, lines) of every fenced block; language None for a line of the text between them."""
    mark, language, block, start = None, "", [], 0
    for number, line in enumerate(text.splitlines(), 1):
        m = FENCE.match(line)
        if mark is None and m:
            mark, language, block, start = m.group(1), m.group(2), [], number
        elif mark and m and m.group(1).startswith(mark) and not m.group(2):
            yield start + 1, language, block
            mark = None
        elif mark:
            block.append(line)
        else:
            yield number, None, [line]


def commands(text: str):
    """(line number, command) of every Python command: a line of a fence, or inline code, which ends in a newline when
    it goes on in the next line. The bare name of the interpreter is no command."""
    for start, language, lines in blocks(text):
        spans = list(enumerate(lines))
        if language is None:
            rest = SPAN.sub("", lines[0])
            spans = [(0, m.group(2)) for m in SPAN.finditer(lines[0])]
            spans += [(0, rest.split("`", 1)[1] + "\n")] if "`" in rest else []
        for offset, span in spans:
            span = span.strip(" \t")
            if PYTHON.match(span) and PYTHON.sub("", span, count=1).strip(" ."):
                yield start + offset, span


def relative_paths(text: str):
    """(line number, path) of the Markdown links to files and of the ../ paths of files; a LaTeX argument is none."""
    for start, language, lines in blocks(text):
        for number, line in enumerate(lines, start):
            if language is None:
                for m in re.finditer(r"\]\(([^()\s]+)\)", SPAN.sub("", line)):
                    if not re.match(r"[a-z][a-z0-9+.-]*:|#", m.group(1)):
                        yield number, m.group(1).split("#")[0]
            for m in re.finditer(r"(?<![\w./~{-])(?:\.\./)+[\w./-]*\.\w+(?![\w<>*{}/-])", line):
                yield number, m.group(0)


def names(document: str, text: str):
    """(line number, path below ~/.claude/skills) of what an installed document names there."""
    folder = PurePosixPath(document).parent
    for number, path in relative_paths(text):
        yield number, os.path.normpath((folder / path).as_posix())
    for number, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"(?:~|\$HOME)/\.claude/skills/([\w./-]*[\w/])(?![\w<>*{}/-])", line):
            yield number, os.path.normpath(m.group(1))


def shell_mistakes(text: str):
    for number, language, lines in blocks(text):
        if language in ("bash", "sh", "shell", "zsh"):
            block = textwrap.dedent("\n".join(lines))
            run = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True, encoding="utf-8")
            if run.returncode:
                yield number, " ".join(run.stderr.split())
            for m in PLACEHOLDER.finditer(QUOTED.sub("Q", block)):
                yield number, f"placeholder outside quotes: {m.group(0)}"


def refused(calls: list) -> list:
    """What the argument parser of each script says against its arguments; "" when it accepts them."""
    run = subprocess.run([sys.executable, "-c", PARSE_ONLY], input=json.dumps(calls), capture_output=True, text=True,
                         encoding="utf-8")
    if run.returncode:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


class InstalledDocumentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.here, cls.there = installed(ROOT), installed(OTHER)
        cls.listed = [line for line in read(LIST).splitlines() if line and not line.startswith("#")]
        cls.documents = {name: read(path) for name, path in cls.here.items()
                         if name.endswith(".md") and "/tests/" not in name}

    @staticmethod
    def _exists(name: str, files) -> bool:
        return name in files or any(f.startswith(name + "/") for f in files)

    def _read(self, command: str):
        """(mistake, None) or ("", [script, arguments]); no call when the script is not at hand or not run as such."""
        if not re.match(r"python3 |uv run python ", command):
            return "call python3 or uv run python", None
        bare = re.sub(r" (?:\.\.\.|<sub>)$", "", QUOTED.sub("Q", command.split(" #")[0]))
        if re.search(r"[^\w./:=,+@ -]", bare):
            return "not one line with its paths and placeholders in quotes", None
        if "$" in "".join(QUOTED.findall(command)).replace(SKILLS, ""):
            return "a variable other than $HOME", None
        words = shlex.split(command, comments=True)[1 if command.startswith("python3") else 3:]
        words = [w for w in words if w != "-I"]
        if not words or words[0] in ("-m", "-c") or words[0].startswith("<"):
            return "", None
        if not words[0].startswith(SKILLS):
            return "the script is not given by its installed path", None
        script = words[0][len(SKILLS):]
        file = self.here.get(script) or self.there.get(script)
        if not file and script not in self.listed:
            return "no such script", None
        return "", None if not file or words[1:] in (["..."], ["<sub>"], []) else [str(file), words[1:]]

    def test_paths(self):
        broken, used = [], set()
        for document, text in self.documents.items():
            for number, name in names(document, text):
                if name in self.listed:
                    used.add(name)
                elif not self._exists(name, self.here):
                    broken.append(f"{document}:{number}: {name}" + (
                        f" is in {OTHER.name}: add it to {LIST.name}" if self._exists(name, self.there) else ""))
        self.assertEqual(broken, [])
        self.assertEqual(sorted(set(self.listed) - used), [], f"in {LIST.name}, but no document names it")
        if self.there:
            self.assertEqual([name for name in self.listed if not self._exists(name, self.there)], [])

    def test_python_commands(self):
        mistakes, places, calls = [], [], []
        for document, text in self.documents.items():
            for number, command in commands(text):
                mistake, call = self._read(command)
                if mistake:
                    mistakes.append(f"{document}:{number}: {mistake}: {command}")
                elif call:
                    places.append(f"{document}:{number}")
                    calls.append(call)
        self.assertEqual(mistakes, [])
        self.assertEqual([f"{place}: {said}" for place, said in zip(places, refused(calls)) if said], [])

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_shell_blocks(self):
        self.assertEqual([f"{document}:{number}: {mistake}" for document, text in self.documents.items()
                          for number, mistake in shell_mistakes(text)], [])

    @unittest.skipUnless((ROOT / "install.sh").is_file() and shutil.which("bash"), "this repository is copied by hand")
    def test_the_installer_copies_every_file(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run(["bash", str(ROOT / "install.sh")], env={**os.environ, "HOME": home}, check=True,
                           stdout=subprocess.DEVNULL)
            skills = Path(home) / ".claude" / "skills"
            copied = {p.relative_to(skills).as_posix() for p in skills.rglob("*")}
        self.assertEqual(sorted(set(self.here) - copied), [])

    def test_codex_calls_pin_the_reviewer(self):
        """A call without a model takes whatever the user's Codex is set to; the protocol knows one model and effort."""
        loose = []
        for document, text in self.documents.items():
            for start, language, lines in blocks(text):
                for i, line in enumerate(lines):
                    if language is not None and line.strip() == "mcp__codex__codex:" and not pinned(lines[i:]):
                        loose.append(f"{document}:{start + i}")
        self.assertEqual(loose, [])

    def test_what_pins_the_reviewer(self):
        effort = '  config: {"model_reasoning_effort": "medium"}'
        call = ["mcp__codex__codex:", "  model: gpt-6.3-astra", effort + "   # one tier", "  prompt: |", "    Review."]
        self.assertTrue(pinned(call))
        self.assertTrue(pinned(call[:3] + ["  developer_instructions: |", "    model: gpt-5"] + call[3:]))
        inner = ["  model: gpt-6.3-astra-mini", effort, "  developer_instructions: |", "    model: gpt-6.3-astra", "  prompt: x"]
        for one, other in (("high", "medium"), ("medium", "high"), ("medium", "medium")):
            twice = '  config: {"model_reasoning_effort": "%s", "model_reasoning_effort": "%s"}' % (one, other)
            self.assertFalse(pinned(["mcp__codex__codex:", call[1], twice]), twice)
        for loose in (inner, [call[1], effort, "  prompt: |", "    Review.", "  model: gpt-5"], [call[1], effort, effort],
                      ["  model: gpt-6.3-astra-mini", effort], ["  # model: gpt-6.3-astra", effort], [effort],
                      ["  model: gpt-6.3-astra"], ["  model: gpt-6.3-astra", effort.replace("medium", "high")],
                      ["  model: gpt-6.3-astra", "  # " + effort.strip()], ["  prompt: |", "    model: gpt-6.3-astra", effort],
                      ["other:", "  model: gpt-6.3-astra", effort], ["  model: gpt-6.3-astra", "  config: medium"]):
            self.assertFalse(pinned(["mcp__codex__codex:", *loose]), loose)

    def test_the_rules_notice_mistakes(self):
        script = f"{SKILLS}stat-shared-references/scripts/tex_theorems.py"
        self.assertEqual(self._read(f'uv run python "{script}" --main "<paper>/main.tex"')[0], "")
        for command in (f'python "{script}"', "python3 ../stat-shared-references/scripts/tex_theorems.py --main a.tex",
                        f'python3 "{script}" --main <paper>/main.tex', f'python3 "{script}" [--main main.tex]',
                        f'python3 "{script}" --venue <JASA|AoS>', f'python3 "{script}" \\', f'python3 "{script}"\n',
                        'python3 "$SR/tex_theorems.py"', f'python3 "{SKILLS}stat-shared-references/tex_theorems.py"'):
            self.assertNotEqual(self._read(command)[0], "", command)
        text = "See [b](b.md#c) and `../../d/e.py`.\nRun `python3 a.py\n--main x` or\n```bash\npython x.py\n```\n"
        self.assertEqual(list(names("s/references/r.md", text)), [(1, "s/references/b.md"), (1, "d/e.py")])
        self.assertEqual(list(commands(text)), [(2, "python3 a.py\n"), (5, "python x.py")])
        self.assertTrue(DRIVE.search("D:\\research\\skills\\tool.py"))
        with tempfile.TemporaryDirectory() as folder:
            tool = Path(folder) / "tool.py"
            tool.write_text("import argparse\np = argparse.ArgumentParser()\np.add_argument('--main', required=True)\n"
                            "p.parse_args()\nraise RuntimeError('it ran')\n", encoding="utf-8")
            said = refused([[str(tool), ["--main", "x"]], [str(tool), []], [str(tool), ["--main", "x", "--no"]]])
        self.assertEqual([bool(s) for s in said], [False, True, True])


class RepositoryDocumentsTest(unittest.TestCase):
    """README.md and MAINTENANCE.md, which stay in the repository; and no document names a drive of one computer."""

    def test_readme_and_maintenance(self):
        mistakes = []
        for name in ("README.md", "MAINTENANCE.md"):
            text = read(ROOT / name)
            mistakes += [(name, n, path) for n, path in relative_paths(text)
                         if not path.startswith("../") and not (ROOT / path).exists()]
            mistakes += [(name, n, command) for n, command in commands(text) if not command.startswith("python3 ")
                         or PLACEHOLDER.search(QUOTED.sub("Q", command)) or command.endswith(("\\", "\n"))]
            mistakes += [(name, *mistake) for mistake in (shell_mistakes(text) if shutil.which("bash") else ())]
        self.assertEqual(mistakes, [])

    def test_no_drive(self):
        self.assertEqual([(p.relative_to(ROOT).as_posix(), m.group(0)) for p in sorted(ROOT.rglob("*.md"))
                          if ".git" not in p.parts for m in DRIVE.finditer(read(p))], [])


if __name__ == "__main__":
    unittest.main()
