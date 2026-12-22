"""
latex_audit.py — mechanical LaTeX audit for statistics manuscripts.

Authoritative only for mechanical checks (refs, cites, images, venue format,
abstract word count, errors and warnings in the compile log, cross-file leaks).
It never runs TeX: paper, page count, line spacing, font size and margins are
measured in the PDF next to the main file when no file of the paper was edited
after that PDF was written; without such a PDF only what the source states is
judged. The report lists under "Not checked" what it could not judge.
Heuristic checks (citation worklist flags, AI-tell and defensive-prose
review cues) emit CANDIDATE findings only and never affect the exit code.

Usage, in the folder of the main file
-------------------------------------
    python3 latex_audit.py --main main.tex --supplement supplement/supplement_main.tex
        --supplement-mode separate-self-contained --venue jasa
        --json-out audit/latex_audit.json --md-out audit/LATEX_AUDIT_REPORT.md

Exit codes
----------
    0 : no mechanical FAIL findings (see "Not checked" for what was not judged)
    1 : at least one mechanical FAIL finding
    2 : invocation or runtime error

Design
------
Findings are split into two kinds:

    mechanical  : PASS / FAIL / WARN / INFO   (affects exit code)
    heuristic   : CANDIDATE / REVIEW           (never affects exit code)

Run `--help` for the full CLI.

Versioning
----------
This script's behavior is pinned by `SCRIPT_VERSION` below.
The rule data lives in `latex_audit_rules.py`; its digest is emitted at run
time as `rules_digest`. The two together pin provenance.
"""

from __future__ import annotations

import argparse
import bisect
import collections
import functools
import hashlib
import importlib
import json
import os
import re
import statistics
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import NamedTuple, Optional

# Local import (data-only rules module).
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import latex_audit_rules as rules  # noqa: E402
import tex_theorems as tt  # noqa: E402  (balanced groups, macro definitions, .aux labels)

# 1.1.0: \bibitem / .bbl keys; 1.2.0: every \bibliography file, \nocite;
# 1.3.0: the full natbib \cite family (\citealp, \citeauthor, \Citet, ...);
# 1.4.0: AI-tell review cues (em-dashes past one, empty connectives, watchwords)
# 1.5.0: defensive-prose review cues (defensive_*)
# 1.6.0: page layout measured in the PDF; the JASA template's own constructs accepted; BibTeX entries read by
#        brace matching; bibunits, multibib, xr and \\graphicspath followed; findings name the file that holds the line
# 1.7.0: a pass only for what was measured: pages judged one by one, products older than any file of the paper refused,
#        errors in the log of either file are failures, what was not checked is listed; inputs, \\graphicspath and
#        macros followed as LaTeX does; one reference list per compilation and per multibib list; biblatex read
SCRIPT_VERSION = "1.7.0"


# ---------------------------------------------------------------------------
# Finding dataclasses
# ---------------------------------------------------------------------------

@dataclass
class Finding:
    id: str
    kind: str  # "mechanical" or "heuristic"
    status: str  # mechanical: PASS|FAIL|WARN|INFO  heuristic: CANDIDATE|REVIEW
    severity: str  # CRITICAL|HIGH|MEDIUM|LOW|REVIEW
    message: str
    evidence: dict = field(default_factory=dict)
    fix_hint: Optional[str] = None
    review_question: Optional[str] = None


def is_mechanical_fail(f: Finding) -> bool:
    return f.kind == "mechanical" and f.status == "FAIL"


# ---------------------------------------------------------------------------
# LaTeX scanning utilities
# ---------------------------------------------------------------------------

# Strip line comments (% to EOL) but preserve escaped \%; after \\ a % does start a comment.
_COMMENT_RE = re.compile(r"(?<!\\)((?:\\\\)*)%.*?$", re.MULTILINE)
# \input{a}, \input a, \include{a}, \subfile{a}, and \import{dir}{a}, \subimport{dir}{a} of the import package.
_INPUT_RE = re.compile(
    r"\\(?:sub)?(?:import|inputfrom|includefrom)\*?\s*\{(?P<dir>[^{}]*)\}\s*\{(?P<imported>[^{}]+)\}"
    r"|\\(?:input|include|subfile)\s*\{(?P<name>[^{}]+)\}"
    r"|\\input\s+(?P<bare>[^\s{}\\%#&]+)")
_INPUT_PATH_RE = re.compile(r"\\def\s*\\input@path\s*\{((?:\s*\{[^{}]*\})+)")


class Input(NamedTuple):
    """What an input command names."""
    name: str
    path: Optional[Path]   # None when there is no such file
    folder: Path           # where LaTeX starts to look for the inputs of that file
    reached: bool          # False when it stands only beside the including file, where LaTeX does not look


def _find_input(m: re.Match, file: Path, root: Path, folder: Path, search: tuple = (),
                macros: Optional[dict] = None) -> Input:
    """LaTeX looks from the main file's folder `root`, whichever file holds the command. \\import, \\subimport
    and \\subfile move the start to `folder`, and \\input@path adds the folders in `search`."""
    name = _plain((m["name"] or m["bare"] or m["imported"]).strip().strip('"'), macros or {})
    if m["dir"] is None:
        places = [folder, root, *(root / d for d in search)]
    else:
        places = [(folder if m.group(0).startswith("\\sub") else root) / _plain(m["dir"].strip(), macros or {})]
    names = [name] if name.endswith(".tex") else [name + ".tex", name]
    for reached, where in ((True, places), (False, [file.parent])):
        path = next((d / n for d in where for n in names if (d / n).is_file()), None)
        if path:
            inner = (places[0] if m["dir"] is not None else
                     path.parent if m.group(0).startswith("\\subfile") else folder)
            return Input(name, path, inner, reached)
    return Input(name, None, folder, False)


def read_tex_source(path: Path, _seen: Optional[set] = None, root: Optional[Path] = None,
                    folder: Optional[Path] = None) -> str:
    """A .tex file with line comments stripped and its inputs inlined.

    Cycles are guarded by `_seen`. A missing input is dropped here; `read_unit` reports it.
    """
    _seen = set() if _seen is None else _seen
    if not path.is_file() or path.resolve() in _seen:
        return ""
    _seen.add(path.resolve())
    root = root or path.parent
    text = _COMMENT_RE.sub(r"\1", path.read_text(encoding="utf-8", errors="replace"))

    def _resolve_input(match: re.Match) -> str:
        found = _find_input(match, path, root, folder or root)
        return "\n" + read_tex_source(found.path, _seen, root, found.folder) + "\n" if found.path else ""

    return _INPUT_RE.sub(_resolve_input, text)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


@dataclass
class Unit:
    """One compilation unit: the root file with its inputs inlined and everything LaTeX skips blanked."""
    path: Optional[Path]
    source: str = ""
    pieces: list = field(default_factory=list)   # (offset in source, file, line of that file)
    missing: list = field(default_factory=list)  # (Input, offset) of every input LaTeX does not find
    folders: dict = field(default_factory=dict)  # file -> the folder that \import or \subfile made its start

    @property
    def files(self) -> list:
        return list(dict.fromkeys(f for _, f, _ in self.pieces))

    def at(self, pos: int) -> dict:
        """{"file", "line"} of an offset: the line in the file that holds it, not in the inlined text."""
        k = bisect.bisect_right([p[0] for p in self.pieces], pos) - 1
        start, file, line = self.pieces[k]
        return {"file": str(file), "line": line + self.source.count("\n", start, pos)}

    @functools.cached_property
    def styles(self) -> dict:
        """{file: text} of the paper's own .cls and .sty files, those they load included."""
        out, texts = {}, [self.source]
        while texts:
            for _, name in tt.style_files(texts.pop()):
                path = self.path.parent / name
                if path not in out and path.is_file():
                    out[path] = tt.active_source(_read(path))
                    texts.append(out[path])
        return out

    @functools.cached_property
    def text(self) -> str:
        """The paper's own style files, which may set the spacing or name a .bib file, and then the source."""
        return "\n".join([*self.styles.values(), self.source])


@functools.lru_cache(maxsize=32)
def _macro_defs(text: str) -> list[dict]:
    """The paper's own macro and environment definitions; several scanners ask for the same text."""
    return tt.find_macro_defs(text)


def plain_macros(source: str) -> dict[str, str]:
    """{name: text} of the paper's own commands that take no argument."""
    out = {}
    for d in _macro_defs(source):
        if d["name"].startswith("\\") and "#" not in d["text"] and re.fullmatch(r"(?:(?:re)?new|provide)command|def",
                                                                                d["kind"]):
            body = d["text"][:-1].partition(d["name"])[2]
            out[d["name"]] = body[body.find("{") + 1:]
    return out


def expand(text: str, macros: dict[str, str]) -> str:
    """The text with the macros in `macros` replaced by what they stand for; a macro may use another one."""
    for _ in range(3 if macros else 0):
        text = re.sub(r"\\[A-Za-z@]+", lambda m: "{" + macros[m.group(0)] + "}" if m.group(0) in macros else m.group(0),
                      text)
    return text


def _plain(name: str, macros: dict[str, str]) -> str:
    """A key or file name as TeX expands it. A backslash that is left means that the source does not tell it."""
    return re.sub(r"[{}]", "", expand(name, macros)) if "\\" in name else name


def read_unit(path: Optional[Path]) -> Unit:
    """Read a compilation unit. Every input is followed once, from where LaTeX would look for it, and a branch
    that the paper's own switches (\\newif) turn off is not read."""
    if path is None or not path.is_file():
        return Unit(path)
    unit = _assemble(path, {})
    known = tt.switches([_read(f) for f in (*unit.files, *unit.styles)])
    return _assemble(path, known) if known else unit


def _assemble(path: Path, known: dict) -> Unit:
    unit, out, size, seen = Unit(path), [], 0, set()
    root_text = tt.active_source(_read(path), known)
    search = tuple(d for m in _INPUT_PATH_RE.finditer(root_text) for d in re.findall(r"\{([^{}]*)\}", m.group(1)))
    macros = plain_macros(root_text)

    def emit(text: str, file: Path, line: int) -> None:
        nonlocal size
        if text:
            unit.pieces.append((size, file, line))
            out.append(text)
            size += len(text)

    def walk(file: Path, text: str, folder: Path) -> None:
        seen.add(file.resolve())
        unit.folders[file] = folder
        if file == path and "\\end{document}" in text:
            text = text[:text.index("\\end{document}") + len("\\end{document}")]
        pos = 0
        for m in _INPUT_RE.finditer(text):
            if "#" in m.group(0):  # the argument of a macro: see check_built_names
                continue
            emit(text[pos:m.start()] + "\n", file, text.count("\n", 0, pos) + 1)
            pos = m.end()
            try:
                found = _find_input(m, file, path.parent, folder, search, macros)
                inner = tt.active_source(_read(found.path), known) if found.path else None
            except OSError:  # there, but not readable
                found, inner = Input(m["name"] or m["bare"] or m["imported"], None, folder, False), None
            if not found.reached and not _IF_EXISTS_RE.search(text[:m.start()]):
                unit.missing.append((found, max(size - 1, 0)))
            if inner is not None and found.path.resolve() not in seen:
                walk(found.path, inner, found.folder)
        emit(text[pos:] + "\n", file, text.count("\n", 0, pos) + 1)

    walk(path, root_text, path.parent)
    source = "".join(out)
    defs = _macro_defs(source)
    used = _used_definitions(source, defs)
    unit.missing = [(found, pos) for found, pos in unit.missing
                    if all(d["name"] in used for d in defs if d["start"] <= pos < d["end"])]
    unit.source = tt.blank_spans(source, _idle_definitions(defs, used))
    return unit


_IF_EXISTS_RE = re.compile(r"\\IfFileExists\s*\{[^{}]*\}\s*\{[^{}]*\Z")
_ENV_BEGIN_RE = re.compile(r"\\begin\s*\{([^{}]+)\}")
_CARRIES_RE = re.compile(r"\\(?:label|includegraphics|bibitem|bibliography|[A-Za-z]*(?:ref|[cC]ite)[A-Za-z]*)")


def _used_definitions(source: str, defs: list[dict]) -> set[str]:
    """The macros and environments in `defs` that the paper uses, directly or through one another."""
    bodies = collections.defaultdict(list)
    for d in defs:
        bodies[d["name"]].append(d["text"])
    used, queue = set(), [tt.blank_spans(source, [(d["start"], d["end"]) for d in defs])]
    while queue:
        text = queue.pop()
        names = set(re.findall(r"\\(?:[A-Za-z@]+|.)", text)) | {"env:" + n for n in _ENV_BEGIN_RE.findall(text)}
        for name in (names & set(bodies)) - used:
            used.add(name)
            queue += bodies[name]
    return used


def _idle_definitions(defs: list[dict], used: set[str]) -> list[tuple[int, int]]:
    """Spans of the new macros and environments that hold a label, reference, citation or figure and that
    nothing in the paper uses: LaTeX never runs them. A class may call a redefined or an internal (@) one."""
    return [(d["start"], d["end"]) for d in defs
            if d["name"] not in used and "@" not in d["name"] and _CARRIES_RE.search(d["text"])
            and not d["kind"].lower().startswith(("renew", "declare"))]


_OPT = r"(?:\[(?:[^\]{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\]\s*)"  # [..], where braces protect a ]
_DEFAULT_RE = re.compile(r"\\(?:(?:re)?new(?:command|environment)|providecommand)\*?\s*\{?\s*\\?[A-Za-z@]+\*?\s*\}?"
                         r"\s*\[\d\]\s*\[")
_XPARSE_RE = re.compile(r"\\[A-Za-z]+Document(?:Command|Environment)\s*(?:\{[^{}]*\}|\\[A-Za-z@]+)\s*"
                        r"\{(" + tt.KEYS + r")\}")


_PARAMETER_RE = re.compile(r"#(\d)")


def _passing(source: str, command: str) -> dict[str, tuple[str, list[str]]]:
    r"""{name: (its arguments, the keys it hands on)} of the paper's macros and environments that hand an argument
    on to `command`: \newcommand{\both}[2][]{\ref{thm:#2}#1} gives {"\\both": ("om", ["thm:#2"])}, where m is
    an argument in braces and o one in brackets. Arguments after the last one in a key are left out. A macro may
    hand its arguments to another one: \newcommand{\pair}[2]{\both{#1}, \both{#2}} gives ("mm", ["thm:#1", "thm:#2"])."""
    passed = re.compile("(?:" + command + r")(?![A-Za-z@])\*?\s*" + _OPT + r"*\{([^{}]*#\d[^{}]*)\}")
    out: dict = {}
    for _ in range(5):
        known = dict(out)
        for d in _macro_defs(source):
            others = {name: how for name, how in known.items() if name != d["name"]}
            keys = passed.findall(d["text"]) + [key for key, _ in _through(d["text"], others) if "#" in key]
            if keys:
                spec = _XPARSE_RE.match(d["text"])
                kinds = (re.sub(r"\{[^{}]*\}|\s", "", spec.group(1)) if spec else
                         "o" * bool(_DEFAULT_RE.match(d["text"])) + "m" * 9)
                out[d["name"]] = (kinds[:max(int(n) for n in _PARAMETER_RE.findall("".join(keys)))],
                                  list(dict.fromkeys(keys)))
        if out == known:
            break
    return out


def _through(source: str, own: dict[str, tuple[str, list[str]]]) -> list[tuple[str, int]]:
    """(key, offset) of every key that a use of the macros `own` (see _passing) hands on."""
    out = []
    for name, (kinds, keys) in own.items():
        begin = (r"\\begin\s*\{" + re.escape(name[4:]) + r"\}" if name.startswith("env:") else
                 re.escape(name) + r"(?![A-Za-z@])\*?")
        for use in re.finditer(begin, source):
            given, i = {}, use.end()
            for n, kind in enumerate(kinds, 1):
                given[str(n)], i = tt.group(source, i, "{" if kind == "m" else "[")
            for key in keys:
                if all(given.get(n) for n in _PARAMETER_RE.findall(key)):
                    out.append((_PARAMETER_RE.sub(lambda m: given[m.group(1)].strip(), key), use.start()))
    return out


def _uses_of(source: str, command: str) -> list[tuple[str, int]]:
    """(argument, offset) of every use of the commands that the pattern `command` matches, directly or through a
    macro of the paper. A macro parameter ("#1") is not a use."""
    own, macros = _passing(source, command), plain_macros(source)
    out = [(m.group(2).strip(), m.start())
           for m in re.finditer(f"({command})(?![A-Za-z@])\\*?\\s*{_OPT}*\\{{({tt.KEYS})\\}}", source)
           if m.group(1) not in own] + _through(source, own)
    return sorted(((_plain(key, macros), pos) for key, pos in out if key and "#" not in key), key=lambda hit: hit[1])


_REFS = r"\\(?:ref|eqref|pageref|nameref|autoref|Autoref|vref|Vref|subref|fullref|thref|fref|Fref)"
# cleveref takes several labels at once, and may brace each of them.
_CREFS = r"\\(?:[cC]ref|[cC]pageref|labelcref|labelcpageref|l?namecrefs?|nameCrefs?)"
_CREFRANGE_RE = re.compile(r"\\(?:[cC](?:page)?|[vV])refrange\*?\s*\{([^{}#]+)\}\s*\{([^{}#]+)\}")
_HYPERREF_RE = re.compile(r"\\hyperref\s*\[([^\]#]+)\]")


def find_labels(source: str) -> list[tuple[str, int]]:
    """(label, offset) of every \\label{...}."""
    return _uses_of(source, r"\\label")


def find_refs(source: str) -> list[tuple[str, int]]:
    """(label, offset) of every reference, cleveref lists taken apart."""
    out = _uses_of(source, _REFS) + [(key, pos) for keys, pos in _uses_of(source, _CREFS)
                                     for key in ([keys] if "\\" in keys else tt.ref_keys(keys))]
    out += [(key.strip(), m.start()) for rx in (_CREFRANGE_RE, _HYPERREF_RE) for m in rx.finditer(source)
            for key in m.groups()]
    return sorted(out, key=lambda hit: hit[1])


# The commands of natbib and biblatex that take citation keys. \citetext takes free text and does not match.
# multibib's \newcites{supp}{...} adds \citesupp, \citetsupp, ... for the list `supp`.
_CITES = (r"\\(?:cite(?:t|p|alt|alp|author|fullauthor|year|yearpar|num|talias|palias|title|date|url)?"
          r"|Cite(?:t|p|alt|alp|author)?|[Ff]ootcitetext"
          r"|(?:[Pp]aren|[Ff]oot|[Tt]ext|[Ss]mart|[Aa]uto|super|full|footfull|[Nn]ote|[PpFf]note)cite)")
_VOLCITE = r"\\(?:[Ff]t|[PpFfSsTtAa])?[Vv]olcite"
_VOLCITE_RE = re.compile(_VOLCITE + r"\*?\s*" + _OPT + r"?\{[^{}]*\}\s*" + _OPT + r"?\{([^{}]+)\}")
# \textcites(pre)(post)[pre][post]{key}[pre][post]{key}...
_MULTICITE = r"\\(?:[Cc]ites|[Ff]ootcitetexts|(?:[Pp]aren|[Ff]oot|[Tt]ext|[Ss]mart|[Aa]uto|super)cites)"
_MULTICITE_RE = re.compile(_MULTICITE + r"(?![A-Za-z@])\s*(?:\([^()]*\)\s*){0,2}((?:" + _OPT + r"*\{[^{}]*\}\s*)+)")
_CITE_LIKE_RE = re.compile(r"(\\[A-Za-z]*[Cc]ite[A-Za-z]*)\*?\s*(?=[\[{])")
_NEWCITES_RE = re.compile(r"\\newcites\s*\{([^}]+)\}")


def extra_lists(source: str) -> list[str]:
    """The names of multibib's extra reference lists."""
    return [n.strip() for m in _NEWCITES_RE.finditer(source) for n in m.group(1).split(",") if n.strip()]


def _split_keys(hits: list[tuple[str, int]]) -> list[tuple[str, int]]:
    return [(key.strip(), pos) for keys, pos in hits for key in keys.split(",") if key.strip() and "#" not in key]


def find_cites(source: str, name: str = "") -> list[tuple[str, int]]:
    """(citation key, offset); \\cite{a, b, c} gives three. `name` is one of multibib's extra lists."""
    hits = _uses_of(source, _CITES + re.escape(name))
    if not name:
        hits += [(m.group(1), m.start()) for m in _VOLCITE_RE.finditer(source)]
        hits += [(keys, m.start()) for m in _MULTICITE_RE.finditer(source)
                 for keys in re.findall(_OPT + r"*\{([^{}]*)\}", m.group(1))]
    return sorted(_split_keys(hits), key=lambda hit: hit[1])


def find_nocites(source: str, name: str = "") -> list[tuple[str, int]]:
    """(key, offset) from \\nocite{}; the key "*" means every entry."""
    return _split_keys(_uses_of(source, r"\\nocite" + re.escape(name)))


def unread_citation_commands(source: str) -> dict[str, int]:
    """{command: uses} of the commands that look like citations and whose keys this audit does not read."""
    lists = "|".join(map(re.escape, extra_lists(source)))
    known = re.compile(f"(?:{_CITES}|\\\\nocite)(?:{lists})?|{_VOLCITE}|{_MULTICITE}")
    own = _passing(source, _CITES)
    return dict(collections.Counter(
        m.group(1) for m in _CITE_LIKE_RE.finditer(source)
        if not known.fullmatch(m.group(1)) and m.group(1) not in own
        and m.group(1)[1:] not in rules.CITE_COMMANDS_WITHOUT_KEYS))


def find_includegraphics(source: str) -> list[tuple[str, int]]:
    """(image path, offset) from \\includegraphics; braces that protect a dot in the name are dropped."""
    return [(re.sub(r"[{}]", "", name), pos) for name, pos in _uses_of(source, r"\\includegraphics")]


# ---------------------------------------------------------------------------
# BibTeX scanning
# ---------------------------------------------------------------------------

_BIB_AT_RE = re.compile(r"@\s*([A-Za-z]+)\s*([{(])")
_BIB_NEXT_RE = re.compile(r"^[ \t]*@\s*[A-Za-z]+\s*[{(]", re.MULTILINE)
_BIB_NAME_RE = re.compile(r"[^\s,={}\"#%()]+")


def _bib_end(text: str, i: int, close: str) -> Optional[int]:
    """Just past the first `close` outside braces from text[i] on. BibTeX has no escapes: \\} closes a brace."""
    depth = 0
    for m in _BIB_DELIM_RE.finditer(text, i):
        c = m.group(0)
        if c == close and depth == 0:
            return m.end()
        depth += (c == "{") - (c == "}")
    return None


_BIB_DELIM_RE = re.compile(r'[{}")]')


def _bib_value(text: str, i: int, macros: dict) -> tuple[str, int, bool, list[str]]:
    """(value, end, closed, undefined names) of the value that starts at text[i]: {...}, "...", a number or an
    @string name, joined by #. An undefined name gives an empty value, as in BibTeX."""
    parts, closed, undefined = [], True, []
    while True:
        i = tt.skip_ws(text, i)
        if text[i:i + 1] in ("{", '"'):
            end = _bib_end(text, i + 1, "}" if text[i] == "{" else '"')
            closed = closed and end is not None
            end = end or len(text) + 1
            parts.append(text[i + 1:end - 1])
        else:
            m = _BIB_NAME_RE.match(text, i)
            end = m.end() if m else i
            name = m.group(0) if m else ""
            if name and not name.isdigit() and name.lower() not in macros:
                undefined.append(name)
            parts.append(name if name.isdigit() else macros.get(name.lower(), ""))
        i = tt.skip_ws(text, end)
        if text[i:i + 1] != "#":
            return " ".join("".join(parts).split()), i, closed, undefined
        i += 1


def bib_entries(text: str, macros: Optional[dict] = None) -> list[dict]:
    """Every entry of a .bib file, in order: {"key", "type", "values", "undefined", "open"}.

    Read by brace matching, as BibTeX does: the closing brace may stand anywhere, a value may be a
    bare number or an @string name, and text outside entries is ignored. `macros` collects the @string
    definitions, which the next file may use; "undefined" maps a field to the names that none defines.
    An entry whose braces never close ends at the next line that starts one; "open" then says whether
    the "entry" or a "value" lacks its closing brace.
    """
    macros = dict.fromkeys(rules.BIB_MONTHS, "(named in the style)") if macros is None else macros
    out, pos = [], 0
    while (m := _BIB_AT_RE.search(text, pos)):
        kind = m.group(1).lower()
        end = _bib_end(text, m.end(), "}" if m.group(2) == "{" else ")")
        is_open = None if end else "entry"
        if is_open:
            nxt = _BIB_NEXT_RE.search(text, m.end())
            end = nxt.start() if nxt else len(text)
        pos = end
        body = text[m.end():end if is_open else end - 1]
        if kind in ("comment", "preamble"):
            continue
        key, values, undefined, i = "", {}, {}, 0
        if kind != "string":
            key, comma, _ = body.partition(",")
            i = len(key) + len(comma)
        while i < len(body):
            i = tt.skip_ws(body, i)
            if body[i:i + 1] == "%":  # not BibTeX syntax, but found in real files
                i = body.find("\n", i) if "\n" in body[i:] else len(body)
                continue
            name = _BIB_NAME_RE.match(body, i)
            if not name:
                i += 1
                continue
            j = tt.skip_ws(body, name.end())
            if body[j:j + 1] != "=":
                i = name.end()
                continue
            value, i, closed, names = _bib_value(body, j + 1, macros)
            if name.group(0).lower() not in values:
                values[name.group(0).lower()] = value
                if names:
                    undefined[name.group(0).lower()] = names
            is_open = is_open if closed else "value"
        if kind == "string":
            macros.update(values)
        elif key.strip():
            out.append({"key": key.strip(), "type": kind, "values": values, "undefined": undefined, "open": is_open})
    return out


def parse_bibs(paths: list[Path], biblatex: bool = False,
               strings: tuple = rules.BIBTEX_JOURNALS) -> tuple[dict, dict, list[dict]]:
    """({key: entry}, {key: file of every definition}, the entries whose braces never close).

    Like BibTeX, the first definition of a key wins, and an entry inherits the fields of its crossref; only
    biblatex turns the title of a volume into the booktitle of its papers and reads the entries that xdata
    names. `strings`: names that the style defines besides the months.
    """
    entries: dict[str, dict] = {}
    files: dict[str, list[str]] = {}
    unclosed = []
    macros = dict.fromkeys((*rules.BIB_MONTHS, *(() if biblatex else strings)), "(named in the style)")
    for path in paths:
        if not path.is_file():
            continue
        for e in bib_entries(_read(path), macros):
            e["file"] = str(path)
            files.setdefault(e["key"], []).append(e["file"])
            entries.setdefault(e["key"], e)
            if e["open"]:
                unclosed.append(e)
    lower = {k.lower(): e for k, e in entries.items()}
    for e in [*entries.values()] * 3 if biblatex else ():  # an xdata entry may name another one
        for name in e["values"].get("xdata", "").split(","):
            e["values"] = {**entries.get(name.strip(), {"values": {}})["values"], **e["values"]}
    for e in entries.values():
        parent = lower.get(e["values"].get("crossref", "").lower())
        if parent and parent is not e:
            inherited = dict(parent["values"])
            if biblatex:
                inherited.setdefault("booktitle", inherited.pop("title", ""))
            e["values"] = {**inherited, **e["values"]}
    return entries, files, unclosed


def parse_bib(path: Path) -> dict[str, dict]:
    """{key: {"type", "values", ...}} of one .bib file."""
    return parse_bibs([path])[0]


_BIBITEM_RE = re.compile(r"\\bibitem(?![A-Za-z@])")


def find_bibitems(source: str) -> list[tuple[str, int]]:
    """Return (key, offset) for each \\bibitem[label]{key} or \\bibitem{key}.

    Covers inline thebibliography blocks and compiled .bbl files. The optional
    label may nest braces and wrap lines (natbib's
    \\bibitem[{Fan and Li(2001{\\natexlab{a}})}]{fan2001a}), so it is scanned
    with a brace counter rather than a regex.
    """
    out = []
    n = len(source)
    for m in _BIBITEM_RE.finditer(source):
        i = m.end()
        while i < n and source[i].isspace():
            i += 1
        if i < n and source[i] == "[":
            depth, i = 0, i + 1
            while i < n and not (source[i] == "]" and depth == 0):
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == "{":
                    depth += 1
                elif source[i] == "}":
                    depth = max(depth - 1, 0)
                i += 1
            i += 1
            while i < n and source[i].isspace():
                i += 1
        if i < n and source[i] == "{":
            end = source.find("}", i + 1)
            key = source[i + 1:end].strip() if end != -1 else ""
            if key:
                out.append((key, m.start()))
    return out


# ---------------------------------------------------------------------------
# Abstract extraction
# ---------------------------------------------------------------------------

_ABSTRACT_RE = re.compile(
    r"\\begin\s*\{abstract\}(.*?)\\end\s*\{abstract\}", re.DOTALL
)
_ABSTRACT_CS_RE = re.compile(r"\\abstract\s*(?=\{)")


def extract_abstract(source: str) -> Optional[str]:
    """The abstract, written as an environment or as \\abstract{...}."""
    m = _ABSTRACT_RE.search(source)
    if m:
        return m.group(1)
    m = _ABSTRACT_CS_RE.search(source)
    return tt.group(source, m.end())[0] if m else None


_MATH_RE = re.compile(r"\$\$.*?\$\$|\$(?:\\.|[^$\\])*\$|\\\(.*?\\\)|\\\[.*?\\\]"
                      r"|\\begin\s*\{(equation|align|gather|multline)(\*?)\}.*?\\end\s*\{\1\2\}", re.DOTALL)
_TEXT_STEPS = [(re.compile(pattern), new) for pattern, new in (
    (r"\\(?:begin|end)\s*\{[^{}]*\}(?:\[[^\]]*\])?", " "),
    (r"\\(?:label|[vh]space\*?|vskip)\s*\{[^{}]*\}", " "),
    (r"\\(?:color|textcolor|href)\s*(?:\[[^\]]*\])?\{[^{}]*\}", ""),       # the color or address, not the text
    (r"\\(?:quad|qquad|par|newline|linebreak|space|enspace|thinspace|item)(?![A-Za-z@])\s*", " "),
    (r"\\\\(?:\[[^\]]*\])?|\\[ ,;:>\n]|~|---|\u2014", " "),                 # TeX's spaces, line breaks, em-dashes
    (r"\\[-/!@]", ""),
    (r"\\[%&$#_]", "&"),
    (r"\\['`^\"~=.]\s*|\\[HvcdbkrutT](?=\s*\{)", ""),                        # accents
    (r"\\(?:ss|ae|AE|oe|OE|o|O|l|L|aa|AA|i|j)(?![A-Za-z@])\s*(?:\{\})?", "x"),
    (r"\\(?:" + "|".join(rules.SILENT_COMMANDS) + r")(?![A-Za-z@])\*?\s*(?:\{\})?", ""),
    (r"\\[A-Za-z@]+\*?\s*(?=\{[^{}])", ""),                                  # \emph{word}: the word prints
    (r"\\[A-Za-z@]+\*?", "x"),                                               # \LaTeX: the command prints
    (r"[{}]", ""),
)]


def count_abstract_words(abstract: str, macros: Optional[dict] = None) -> int:
    r"""Words as a reader counts them. A formula is one word, and so is what a hyphen joins; ~ and TeX's other
    spaces separate words, font commands do not, and a token without a letter or digit is no word.
    `macros`: {name: text} of the paper's commands without arguments, counted as the words they print."""
    text = _MATH_RE.sub("MATH", expand(abstract, macros or {}))
    for pattern, new in _TEXT_STEPS:
        text = pattern.sub(new, text)
    return sum(bool(re.search(r"[^\W_]", token)) for token in text.split())


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def _uses(hits: list[tuple[str, int]]) -> dict[str, list[int]]:
    """{key: offsets of its uses}, in order of first use, so that one defect is one finding."""
    out: dict[str, list[int]] = {}
    for key, pos in hits:
        out.setdefault(key, []).append(pos)
    return out


def check_missing_inputs(units: list[Unit]) -> list[Finding]:
    """An \\input that names no file, or one that LaTeX does not find: it stops there."""
    findings = []
    for unit in units:
        for found, pos in unit.missing:
            if found.name.lower() in rules.TEX_TREE_INPUTS or re.search(r"[\\|]", found.name):
                continue
            findings.append(Finding(
                id="missing_input_file", kind="mechanical", status="FAIL", severity="CRITICAL",
                message=(f"\\input{{{found.name}}}: LaTeX does not find it. It looks from the main file's folder, and "
                         f"the file stands only beside the file that inputs it, {found.path}." if found.path else
                         f"\\input{{{found.name}}}: no readable file of that name, so its text, labels and "
                         f"citations were not audited."),
                evidence={**unit.at(pos), "input": found.name},
                fix_hint="Write the path from the main file's folder, or use \\subimport of the import package."
                if found.path else "Restore the file, or write its path from the main file's folder.",
            ))
    return findings


def check_built_names(units: list[Unit]) -> list[Finding]:
    """Keys and file names that a macro builds are not in the source, so they cannot be looked up."""
    findings = []
    for unit in units:
        names = [found.name for found, _ in unit.missing if re.search(r"[\\|]", found.name)]
        names += [name for find in (find_refs, find_cites, find_nocites, find_includegraphics)
                  for name, _ in find(unit.source) if "\\" in name]
        names += [name for name, _ in _uses_of(unit.source, r"\\(?:input|include|subfile)")]  # \get{a} for \input{#1}
        if names:
            names = list(dict.fromkeys(names))
            findings.append(Finding(
                id="name_not_checked", kind="mechanical", status="WARN", severity="MEDIUM",
                message=(f"{len(names)} key(s) or file name(s) were not checked, because a macro builds them: "
                         f"{', '.join(names[:5])}{', ...' if len(names) > 5 else ''}."),
                evidence={"file": str(unit.path), "names": names[:20]},
                fix_hint="Compile and read the log for undefined keys and files that were not found."))
    return findings


# ---------------------------------------------------------------------------
# The files one compilation reads, and whether a compiled product is current
# ---------------------------------------------------------------------------

def _recorded_inputs(unit: Unit) -> list[Path]:
    """The files of the paper's folder that the last compilation read, from <main>.fls (latexmk and
    pdflatex -recorder write it). What the compilation wrote itself, such as the .aux file, is left out."""
    fls, folder = unit.path.with_suffix(".fls"), unit.path.parent
    if not fls.is_file():
        return []
    lines = _read(fls).splitlines()
    names = {kind: {os.path.normpath(line[len(kind) + 1:]) for line in lines if line.startswith(kind + " ")}
             for kind in ("INPUT", "OUTPUT")}
    paths = [folder / n for n in sorted(names["INPUT"] - names["OUTPUT"])]
    return [p for p in paths if p.is_file() and folder.resolve() in p.resolve().parents]


def dependencies(unit: Unit) -> list[Path]:
    """Every file of the paper that its compiled PDF depends on, as far as the sources or the .fls name it."""
    styles = [unit.path.parent / f"{n.strip()}.bst" for n in _BST_RE.findall(unit.text)]
    bibs = [p for name in ["", *extra_lists(unit.text)] for p in bib_paths(unit, name)]
    figures = [path for _, _, path in image_uses(unit) if path]
    paths = [*unit.files, *unit.styles, *styles, *bibs, *figures, *_recorded_inputs(unit)]
    return [p for p in dict.fromkeys(paths) if p.is_file()]


def outdated_by(product: Path, files: list[Path]) -> Optional[Path]:
    """The last edited of `files` when that was after `product` was written, else None."""
    newest = max(files, key=lambda p: p.stat().st_mtime)
    return newest if newest.stat().st_mtime > product.stat().st_mtime else None


def _aux_names(aux: Path, command: str, files: tuple | list = ()) -> set[str]:
    """The first arguments of `command` (newlabel, bibcite) in an .aux file and those of its \\include'd parts. An
    .aux written before the last edit of one of `files` counts for nothing."""
    if not aux.is_file() or files and outdated_by(aux, files):
        return set()
    text = _read(aux)
    out = {n.strip() for n in re.findall(r"\\" + command + r"\s*\{([^{}]+)\}", text)}
    return out.union(*(_aux_names(aux.parent / part, command, files)
                       for part in re.findall(r"\\@input\s*\{([^{}]+)\}", text)))


def _own_labels(unit: Unit) -> set[str]:
    """Labels written in the source, and those a macro of the paper defines when a current .aux lists them."""
    compiled = _aux_names(unit.path.with_suffix(".aux"), "newlabel", dependencies(unit))
    return {key for key, _ in find_labels(unit.source)} | compiled


_EXTERNAL_RE = re.compile(r"\\external(cite)?document\s*(?:\[([^\]]*)\]\s*)?(?:\[[^\]]*\]\s*)?\{([^}]+)\}")


def external_keys(unit: Unit, cites: bool = False) -> tuple[set[str], list[tuple[str, str]]]:
    """(labels the xr package imports, (prefix, name) of each document that is not here), from each
    document's source and current .aux. \\externaldocument[A-]{file} imports every label with the prefix A-.
    With `cites`, the citation keys that \\externalcitedocument (xcite) imports."""
    keys, absent = set(), []
    for cite, prefix, name in _EXTERNAL_RE.findall(unit.source):
        if bool(cite) != cites:
            continue
        stem = unit.path.parent / name.strip()
        tex, aux = Path(f"{stem}.tex"), Path(f"{stem}.aux")
        if tex.is_file():
            other = read_unit(tex)
            found = read_references([other]).keys() if cites else _own_labels(other)
        elif aux.is_file():
            found = _aux_names(aux, "bibcite" if cites else "newlabel")
        else:
            absent.append((prefix.strip(), name.strip()))
            continue
        keys |= {prefix.strip() + key for key in found}
    return keys, absent


def check_ref_label_consistency(main: Unit, supp: Unit, supplement_mode: str) -> list[Finding]:
    """Check \\ref{} resolves to a \\label{} in the same compilation unit.

    In separate-self-contained mode a reference to a label of the other file is a leak: it prints '??'
    when the file compiles alone, unless the file imports the label with \\externaldocument (xr).
    """
    findings = []
    own = {id(u): _own_labels(u) if u.source else set() for u in (main, supp)}
    sides = [(main, supp, "Main paper", "the supplement", "undefined_ref", "cross_file_ref_main_to_supplement",
              "Replace with a textual reference (e.g., 'Section S.2 of the Supplement').")]
    if supp.source:
        sides.append((supp, main, "Supplement", "the main paper", "undefined_ref_supplement",
                      "cross_file_ref_supplement_to_main",
                      "Use a textual reference (e.g., 'Theorem 1 of the main paper'); restate the theorem "
                      "only when the venue asks for it."))
    for unit, other, name, where, undefined, leak, hint in sides:
        imported, absent = external_keys(unit)
        via_xr, unread = [], {}
        for target, uses in _uses(find_refs(unit.source)).items():
            if target in own[id(unit)] or "\\" in target:
                continue
            evidence = {**unit.at(uses[0]), "target": target, "uses": len(uses)}
            if target in imported:
                via_xr.append(target)
            elif target in own[id(other)] and supplement_mode == "linked-appendix":
                if unit is main:
                    findings.append(Finding(
                        id="ref_resolved_via_supplement", kind="mechanical", status="INFO", severity="LOW",
                        message=f"Main \\ref{{{target}}} resolves only via supplement (linked-appendix mode).",
                        evidence=evidence))
            elif target in own[id(other)] and supplement_mode == "separate-self-contained":
                findings.append(Finding(
                    id=leak, kind="mechanical", status="FAIL", severity="HIGH",
                    message=(f"{name} uses \\ref{{{target}}} but the label is defined only in {where}; "
                             f"it prints as '??' when the file compiles alone."),
                    evidence=evidence, fix_hint=hint))
            elif (documents := [doc for prefix, doc in absent if target.startswith(prefix)]):
                unread.setdefault(documents[0], []).append((target, uses[0]))
            else:
                findings.append(Finding(
                    id=undefined, kind="mechanical", status="FAIL", severity="HIGH",
                    message=f"\\ref{{{target}}} has no matching \\label.",
                    evidence=evidence, fix_hint="Add the \\label or correct the \\ref key."))
        for doc, targets in unread.items():
            findings.append(Finding(
                id="ref_not_checked", kind="mechanical", status="WARN", severity="HIGH",
                message=(f"{name}: {len(targets)} label(s) were not checked. They are not defined here, and the "
                         f"document they may come from (\\externaldocument{{{doc}}}) is not next to the file."),
                evidence={**unit.at(targets[0][1]), "targets": [t for t, _ in targets[:20]]},
                fix_hint="Put the external .tex or .aux file in place and run again."))
        if via_xr:
            findings.append(Finding(
                id="ref_resolved_via_xr", kind="mechanical", status="INFO", severity="LOW",
                message=(f"{name}: {len(via_xr)} label(s) of another document resolve through \\externaldocument. "
                         f"They need its .aux file when the journal compiles the sources."),
                evidence={"file": str(unit.path), "targets": via_xr[:20]}))
    return findings


@dataclass
class References:
    """One reference list: the files that define its keys and what they define."""
    bibs: list       # the .bib files that were read
    absent: list     # the .bib files that are named but not there
    entries: dict    # key -> entry, the first definition
    files: dict      # key -> the file of every definition
    unclosed: list   # entries whose braces never close
    items: dict      # key -> file, for each \bibitem in the sources or in a compiled .bbl
    bbl: list        # the compiled lists, read only when a .bib is absent
    biblatex: bool
    biber: bool

    def entry(self, key: str) -> Optional[str]:
        """The key of the .bib entry that a citation gets. BibTeX ignores letter case, biber does not."""
        if key in self.entries or self.biber:
            return key if key in self.entries else None
        return next((k for k in self.entries if k.lower() == key.lower()), None)

    def keys(self) -> set[str]:
        return set(self.entries) | set(self.items)


_BIBLATEX_RE = re.compile(r"\\(?:usepackage|RequirePackage)\s*(?:\[((?:[^\[\]{}]|\{[^{}]*\})*)\]\s*)?\{biblatex\}")
_BST_RE = re.compile(r"\\bibliographystyle[A-Za-z]*\s*\{([^{}]+)\}")
_BST_MACRO_RE = re.compile(r"MACRO\s*\{\s*([^\s{}]+)\s*\}", re.IGNORECASE)


def read_references(units: list[Unit], name: str = "") -> References:
    """The reference list of a compilation that consists of `units`; `name` is one of multibib's extra lists.

    LaTeX reads the list from the compiled .bbl, which BibTeX or biber makes from the .bib files. The .bib
    files are checked, because an old .bbl can hide a key they lack; a .bbl stands in when a .bib is absent.
    """
    named = list(dict.fromkeys(p for u in units for p in bib_paths(u, name)))
    found, absent = [p for p in named if p.is_file()], [p for p in named if not p.is_file()]
    items = {k: u.at(pos)["file"] for u in units for k, pos in find_bibitems(u.source)}
    bbl = [p for u in units for p in compiled_lists(u, name)] if absent else []
    for path in bbl:
        text = _COMMENT_RE.sub(r"\1", _read(path))
        keys = [k for k, _ in find_bibitems(text)] + re.findall(r"\\entry\{([^{}]+)\}", text)  # biblatex's own form
        items.update(dict.fromkeys(keys, str(path)))
    loaded = _BIBLATEX_RE.search("\n".join(u.text for u in units))
    styles = [(n.strip(), u.path.parent / f"{n.strip()}.bst") for u in units for n in _BST_RE.findall(u.text)]
    strings = [m.lower() for _, style in styles if style.is_file() for m in _BST_MACRO_RE.findall(_read(style))]
    if not styles or any(not style.is_file() and n not in rules.STYLES_WITHOUT_JOURNALS for n, style in styles):
        strings += rules.BIBTEX_JOURNALS
    entries, files, unclosed = parse_bibs(found, bool(loaded), tuple(strings))
    return References(found, absent, entries, files, unclosed, items, bbl, bool(loaded),
                      bool(loaded) and not re.search(r"backend\s*=\s*bibtex", loaded.group(1) or ""))


def _with_parents(entries: dict[str, dict], keys: set[str]) -> set[str]:
    """These keys and those of the entries whose fields they inherit (crossref, xdata)."""
    lower, todo, out = {k.lower(): k for k in entries}, list(keys), set()
    while todo:
        key = todo.pop()
        if key not in out:
            out.add(key)
            names = ",".join(entries[key]["values"].get(field, "") for field in ("crossref", "xdata"))
            todo += [lower[n.strip().lower()] for n in names.split(",") if n.strip().lower() in lower]
    return out


def check_citations(units: list[Unit], separate: bool) -> tuple[list[Finding], list[References]]:
    """Every citation has an entry in its own reference list, and every cited entry its required fields.

    `units` is the main file and, if there is one, the supplement. With `separate` each compiles alone, so its
    keys are looked up only in the files it names; otherwise both share one list. The keys of multibib's extra
    lists are looked up in their own files; the units of bibunits share one list here.
    """
    findings, lists, used, defined = [], [], set(), set()
    seen: set = set()  # (finding, file, key): a .bib that both files name is reported once

    def add(found: list[Finding]) -> None:
        for f in found:
            mark = (f.id, f.evidence.get("file"), f.evidence.get("citation_key"))
            if mark not in seen:
                seen.add(mark)
                findings.append(f)

    for group in ([[u] for u in units] if separate else [units]):
        for name in dict.fromkeys(["", *(n for u in group for n in extra_lists(u.text))]):
            refs = read_references(group, name)
            lists.append(refs)
            cited: set[str] = set()
            for unit in group:
                suffix = "" if unit is units[0] else "_supplement"
                imported, elsewhere = external_keys(unit, cites=True)
                found, keys, everything = check_cited_keys(unit, name, refs, imported, elsewhere, suffix)
                findings += found
                cited |= set(refs.entries) if everything else {k for k in keys if k in refs.entries}
                used |= {(refs.items[k], k) for k in (refs.items if everything else keys) if k in refs.items}
            used |= {(refs.entries[k]["file"], k) for k in _with_parents(refs.entries, cited)}
            defined |= {(e["file"], k) for k, e in refs.entries.items()} | {(f, k) for k, f in refs.items.items()}
            add(check_named_bibs(group, refs))
            add(check_bib_entry_completeness(refs.entries, cited, refs.biblatex, not refs.absent))
            add(check_citation_worklist(refs.entries, cited,
                                        {k: f for k, f in refs.files.items() if len(f) > 1}, refs.unclosed))

    # Entries never cited do not print; a shared .bib may hold thousands, so they make one finding.
    unused = sorted({k for _, k in defined - used} - {k for _, k in used})
    if unused:
        findings.append(Finding(
            id="unused_bib_entry", kind="mechanical", status="WARN", severity="LOW",
            message=f"{len(unused)} of {len({k for _, k in defined})} bibliography entries are never cited.",
            evidence={"count": len(unused), "citation_keys": unused[:rules.UNUSED_KEYS_LISTED]},
            fix_hint="Optional: drop them from the .bib sent with the sources.",
        ))
    return findings, lists


def check_cited_keys(unit: Unit, name: str, refs: References, imported: set, elsewhere: list,
                     suffix: str) -> tuple[list[Finding], set[str], bool]:
    """(findings, the keys the unit uses, spelled as the entries are, whether \\nocite{*} uses all of them)."""
    findings, keys, unread = [], set(), []
    read = ", ".join(p.name for p in refs.bibs + refs.bbl)
    looked = (f"looked in {read}" if read else "looked at the \\bibitem list" if refs.items else
              f"{refs.absent[0].name} is not there" if refs.absent else "the sources name no .bib file")
    for key, uses in _uses(find_cites(unit.source, name)).items():
        entry = refs.entry(key)
        evidence = {**unit.at(uses[0]), "citation_key": key, "uses": len(uses)}
        keys.add(key if key in refs.items else entry or key)
        if key in refs.items or key in imported or entry == key or "\\" in key:
            continue
        if entry:
            findings.append(Finding(
                id="citation_key_case", kind="mechanical", status="WARN", severity="LOW",
                message=(f"\\cite{{{key}}} and the entry '{entry}' differ in letter case; BibTeX matches them, "
                         f"biber does not."),
                evidence=evidence, fix_hint="Write the key the same way in both places."))
        elif any(key.startswith(prefix) for prefix, _ in elsewhere):
            unread.append(key)
        else:
            twin = next((k for k in refs.keys() if k.lower() == key.lower()), None)
            findings.append(Finding(
                id="missing_citation_key" + suffix, kind="mechanical", status="FAIL", severity="HIGH",
                message=f"\\cite{{{key}}} has no entry; {looked}."
                        + (f" The entry '{twin}' differs in letter case, which counts here." if twin else ""),
                evidence=evidence, fix_hint="Add the bibliography entry or correct the \\cite key."))
    # \nocite: a listed key counts as used; \nocite{*} uses every entry. An undefined one drops silently.
    everything = False
    for key, uses in _uses(find_nocites(unit.source, name)).items():
        everything = everything or key == "*"
        keys.add(refs.entry(key) or key)
        if key != "*" and "\\" not in key and key not in refs.items and not refs.entry(key):
            findings.append(Finding(
                id="missing_nocite_key", kind="mechanical", status="WARN", severity="MEDIUM",
                message=f"\\nocite{{{key}}} has no entry; it will be missing from the references.",
                evidence={**unit.at(uses[0]), "citation_key": key},
                fix_hint="Add the bibliography entry or correct the \\nocite key."))
    if unread:
        findings.append(Finding(
            id="citation_not_checked", kind="mechanical", status="WARN", severity="HIGH",
            message=(f"{len(unread)} citation key(s) were not checked. They have no entry here, and the document "
                     f"they may come from (\\externalcitedocument{{{elsewhere[0][1]}}}) is not next to the file."),
            evidence={"file": str(unit.path), "citation_keys": unread[:20]},
            fix_hint="Put the external .tex or .aux file in place and run again."))
    commands = unread_citation_commands(unit.source) if not name else {}
    if commands:
        findings.append(Finding(
            id="citation_command_not_checked", kind="mechanical", status="WARN", severity="MEDIUM",
            message=(f"The keys of {sum(commands.values())} citation(s) were not checked, because this audit does not "
                     f"read the command: {', '.join(commands)}."),
            evidence={"file": str(unit.path), "commands": commands}))
    return findings, keys, everything


def check_named_bibs(units: list[Unit], refs: References) -> list[Finding]:
    """A .bib that the sources name and that is not there: say what the keys were checked against instead."""
    findings = []
    for path in refs.absent:
        instead = ", ".join(p.name for p in refs.bbl)
        old = next((f"{p.name} is older than {newer.name}" for p in refs.bbl
                    if (newer := outdated_by(p, [f for u in units for f in u.files]))), None)
        findings.append(Finding(
            id="bib_file_not_found", kind="mechanical", status="WARN", severity="HIGH",
            message=(f"The sources name {path.name}, which is not there, so the fields of its entries were not checked"
                     + (f"; keys were looked up in the compiled {instead}" if instead else "")
                     + (f" ({old})" if old else "") + "."),
            evidence={"file": str(path), "instead": [str(p) for p in refs.bbl]},
            fix_hint="Put the .bib file next to the sources, or correct its name."))
    return findings


def missing_bib_fields(entry: dict, biblatex: bool = False) -> list[str]:
    """The required fields that neither the entry nor its crossref fills; "a or b" when either would do."""
    required = rules.BIBLATEX_REQUIRED_FIELDS if biblatex else rules.BIBTEX_REQUIRED_FIELDS
    return [names.replace("|", " or ") for names in required.get(entry["type"], [])
            if not any(entry["values"].get(n, "").strip() for n in names.split("|"))]


def check_bib_entry_completeness(bib_entries: dict, cited_keys: set, biblatex: bool = False,
                                 strings_known: bool = True) -> list[Finding]:
    """Required fields of the entries the paper cites; an entry that never prints is not a defect.

    An article without a journal still prints its note, so that is a warning. `strings_known` is False when a
    .bib that may hold the @string definitions is absent.
    """
    findings = []
    required = rules.BIBLATEX_REQUIRED_FIELDS if biblatex else rules.BIBTEX_REQUIRED_FIELDS
    other = collections.Counter(t for k in cited_keys if (t := bib_entries[k]["type"]) not in required)
    if other:
        findings.append(Finding(
            id="bib_fields_not_checked", kind="mechanical", status="INFO", severity="LOW",
            message=(f"The fields of {sum(other.values())} cited entries were not checked: "
                     f"{'biblatex' if biblatex else 'BibTeX'} states none for @{', @'.join(sorted(other))}."),
            evidence={"file": bib_entries[min(k for k in cited_keys if bib_entries[k]["type"] in other)]["file"],
                      "types": dict(other)}))
    for key in sorted(cited_keys):
        entry = bib_entries[key]
        missing = missing_bib_fields(entry, biblatex)
        if not missing:
            continue
        instead = rules.BIB_JOURNAL_SUBSTITUTE
        soft = len(missing) == 1 and missing[0].startswith("journal") and entry["values"].get(instead, "").strip()
        names = [n for f in missing for part in f.split(" or ") for n in entry["undefined"].get(part, [])]
        findings.append(Finding(
            id="incomplete_bib_entry", kind="mechanical",
            status="WARN" if soft or (names and not strings_known) else "FAIL",
            severity="MEDIUM" if soft else "HIGH",
            message=(f"The {'biblatex' if biblatex else 'BibTeX'} entry '{key}' (@{entry['type']}) is missing required "
                     f"fields: {', '.join(missing)}."
                     + (f" No @string defines {', '.join(names)}." if names else "")
                     + (f" The reference prints its {instead} instead." if soft else "")),
            evidence={"file": entry["file"], "citation_key": key, "type": entry["type"], "missing_fields": missing},
            fix_hint="Add the missing field(s) or change the entry type.",
        ))
    return findings


def check_citation_worklist(
    bib_entries: dict,
    cited_keys: set,
    duplicate_keys: dict,
    unclosed: list = (),
) -> list[Finding]:
    """Mechanical bib-hygiene signals feeding the citation worklist.

    `duplicate_keys` maps each repeated key to the file of every definition,
    within one .bib or across several. Duplicate keys are a definite defect
    (mechanical WARN). Preprint / venue-
    upgrade flags and malformed-year flags are heuristic CANDIDATE: they point a
    human at an entry but never decide. The actual title/author/year/venue
    verification of every LOAD-BEARING citation is owned by
    stat-positioning-and-claims (web lookup), not this script.
    """
    findings = []

    for e in unclosed:
        lost = e["open"] == "value"
        findings.append(Finding(
            id="bib_unclosed_entry", kind="mechanical", status="FAIL" if lost else "WARN",
            severity="HIGH" if lost else "MEDIUM",
            message=(f"BibTeX entry '{e['key']}' lacks a closing brace"
                     + (" in one of its fields; BibTeX drops every entry after it." if lost
                        else "; BibTeX reports an error and goes on with the next entry.")),
            evidence={"file": e["file"], "citation_key": e["key"]},
            fix_hint="Add the missing closing brace.",
        ))

    for k, files in sorted(duplicate_keys.items()):
        findings.append(Finding(
            id="bib_duplicate_key", kind="mechanical", status="WARN", severity="HIGH",
            message=f"BibTeX key '{k}' is defined more than once; BibTeX keeps the first.",
            evidence={"file": files[0], "files": files, "citation_key": k},
            fix_hint="Remove or rename the duplicate @entry.",
        ))

    for key, entry in bib_entries.items():
        if key not in cited_keys:
            continue  # uncited entries are handled by the unused-entry check
        values = entry["values"]
        haystack = " ".join(
            values.get(f, "") for f in
            ("archiveprefix", "journal", "journaltitle", "howpublished", "note", "series")
        ).lower()
        is_preprint = "eprint" in values or any(
            re.search(p, haystack) for p in rules.ARXIV_MARKERS
        )
        if is_preprint:
            findings.append(Finding(
                id="bib_preprint_check_published", kind="heuristic",
                status="CANDIDATE", severity="REVIEW",
                message=(f"Cited entry '{key}' looks like a preprint; if a published "
                         f"version now exists, cite that (venue upgrade)."),
                evidence={"citation_key": key},
                review_question=("Has this work since appeared in a journal or "
                                 "proceedings? If so, cite the published version."),
            ))
        year = values.get("year", "").strip()
        if year and not rules.PLAUSIBLE_YEAR_RE.match(year):
            findings.append(Finding(
                id="bib_year_implausible", kind="heuristic",
                status="CANDIDATE", severity="REVIEW",
                message=f"Cited entry '{key}' has a non-standard year value '{year}'.",
                evidence={"citation_key": key, "year": year},
                review_question="Is this a typo, or a legitimate 'forthcoming'/'in press'?",
            ))
    return findings


# The cue scanner reads raw source. Comments, \verb spans and verbatim-like
# blocks are found in one left-to-right pass, so whichever starts first wins:
# a % inside \verb|...| is literal, and a \verb inside a comment is commented.
# Control words may be followed by spaces (\begin {tabular}, \input {file}).
_LITERAL_RE = re.compile(
    r"(?P<verb>\\verb\*?(?P<d>[^A-Za-z\s*])[^\n]*?(?P=d))"
    r"|(?P<block>\\begin\s*\{(?P<env>"
    + "|".join(re.escape(e) for e in rules.AI_TELL_VERBATIM_ENVS)
    + r")\}.*?(?:\\end\s*\{(?P=env)\}|\Z))"
    r"|(?P<comment>(?<!\\)(?:\\\\)*%[^\n]*)", re.DOTALL)
_ENV_TOKEN_RE = re.compile(r"\\(begin|end)\s*\{([^}]+)\}")
_AI_TELL_RES = {pid: re.compile(p) for pid, p in rules.AI_TELL_PATTERNS.items()}
_EM_DASH_RE = re.compile(rules.AI_TELL_EM_DASH)
_DEFENSIVE_RES = {pid: re.compile(p, re.IGNORECASE)
                  for pid, p in rules.DEFENSIVE_PATTERNS.items()}


def _ai_tell_text(source: str) -> str:
    """Blank comments, \\verb spans and verbatim-like blocks (in source order),
    then table blocks (nesting-aware), keeping newlines so line numbers hold.
    An unclosed block is blanked to the end of the file."""
    chars = list(source)

    def _blank(a: int, b: int) -> None:
        for i in range(a, b):
            if chars[i] != "\n":
                chars[i] = " "

    for m in _LITERAL_RE.finditer(source):
        _blank(m.start(), m.end())
    source = "".join(chars)
    depth, start = 0, 0
    for m in _ENV_TOKEN_RE.finditer(source):
        if m.group(2) not in rules.AI_TELL_TABLE_ENVS:
            continue
        if m.group(1) == "begin":
            if depth == 0:
                start = m.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                _blank(start, m.end())
    if depth:
        _blank(start, len(source))
    return "".join(chars)


def ai_tell_files(path: Path, root: Optional[Path] = None, folder: Optional[Path] = None,
                  _chain: tuple = ()) -> list[tuple[Path, str]]:
    """Each file of a compilation unit as masked prose (comments, \\verb, verbatim
    and table blocks blanked), not inlined, so line numbers are the file's own.

    An \\input is followed only where it stands in prose, so a table body kept in
    its own file is skipped. Cycles stop on the recursion chain, so a fragment
    included twice is scanned twice.
    """
    # Advisory pass: any file-system error skips that file, never an audit error.
    root = root or path.parent
    try:
        resolved = path.resolve()
        if not path.is_file() or resolved in _chain:
            return []
        text = _ai_tell_text(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []
    out = [(path, text)]
    for m in _INPUT_RE.finditer(text):
        try:
            found = _find_input(m, path, root, folder or root)
        except OSError:
            continue
        if found.path:
            out.extend(ai_tell_files(found.path, root, found.folder, _chain + (resolved,)))
    return out


def check_ai_tells(files: list[tuple[Path, str]]) -> list[Finding]:
    """Line-located AI-tell review cues; heuristic CANDIDATE, never the exit code.

    `files` is one compilation unit from `ai_tell_files`, so every hit carries its
    own file and line. The em-dash allowance is counted over the whole unit.
    """
    hits = []  # (file, line, pattern id, match)
    for path, text in files:
        for pid, rx in [("em_dash", _EM_DASH_RE)] + list(_AI_TELL_RES.items()):
            for m in rx.finditer(text):
                hits.append((path, text[:m.start()].count("\n") + 1, pid, m.group(0)))

    findings = []
    dashes = [h for h in hits if h[2] == "em_dash"]
    if len(dashes) > rules.AI_TELL_EM_DASH_ALLOWANCE:
        for path, line, _, _ in dashes:
            findings.append(Finding(
                id="ai_tell_em_dash", kind="heuristic", status="CANDIDATE", severity="REVIEW",
                message=(f"Em-dash in prose ({len(dashes)} in this document; at most "
                         f"{rules.AI_TELL_EM_DASH_ALLOWANCE} per paper)."),
                evidence={"file": str(path), "line": line},
                review_question="Can a comma, a period or a restructured sentence replace it?",
            ))
    for path, line, pid, match in hits:
        if pid == "em_dash":
            continue
        if pid.startswith("watchword"):
            question = ("Is the word doing technical work here? If it is decoration, "
                        "use the plain word (stat-style-discipline.md watchlist).")
        else:
            question = "Does the sentence need the connective? Cut it unless it carries logic."
        findings.append(Finding(
            id=f"ai_tell_{pid}", kind="heuristic", status="CANDIDATE", severity="REVIEW",
            message=f"AI-tell cue: '{match}'.",
            evidence={"file": str(path), "line": line, "match": match},
            review_question=question,
        ))
    return findings


def check_defensive_prose(files: list[tuple[Path, str]]) -> list[Finding]:
    """Line-located defensive-prose cues; heuristic CANDIDATE, never the exit code."""
    findings = []
    for path, text in files:
        for pid, rx in _DEFENSIVE_RES.items():
            for m in rx.finditer(text):
                match = " ".join(m.group(0).replace("~", " ").split())
                findings.append(Finding(
                    id=f"defensive_{pid}", kind="heuristic", status="CANDIDATE", severity="REVIEW",
                    message=f"Defensive-prose cue: '{match}'.",
                    evidence={"file": str(path), "line": text[:m.start()].count("\n") + 1,
                              "match": match},
                    review_question=(
                        "Does the sentence carry a hypothesis, scope, distinction, negative "
                        "result or needed disclosure? If so keep it; if not, delete it or state "
                        "what holds (stat-style-discipline.md, Defensive Prose)."),
                ))
    return findings


_SCOPE_RE = re.compile(r"\\(?P<path>graphicspath)\s*(?=\{)"
                       r"|\\(?P<open>begin\s*\{[^{}]*\}|begingroup|bgroup)(?![A-Za-z@])"
                       r"|\\(?P<close>end\s*\{[^{}]*\}|endgroup|egroup)(?![A-Za-z@])"
                       r"|\\.|(?P<lbrace>\{)|(?P<rbrace>\})", re.DOTALL)


def graphics_folders(source: str) -> list[tuple[int, list[str]]]:
    """(offset, folders) at each place where the search path of \\includegraphics changes. A \\graphicspath
    replaces the one before it, until the group or environment that holds it ends."""
    out, stack, pos = [(0, [])], [[]], 0
    while "\\graphicspath" in source and (m := _SCOPE_RE.search(source, pos)):
        pos = m.end()
        if m["path"]:
            content, pos = tt.group(source, m.end())
            stack[-1] = re.findall(r"\{([^{}]*)\}", content or "")
        elif m["open"] or m["lbrace"]:
            stack.append(stack[-1])
        elif (m["close"] or m["rbrace"]) and len(stack) > 1:
            stack.pop()
        if stack[-1] is not out[-1][1]:
            out.append((pos, stack[-1]))
    return out


def image_uses(unit: Unit) -> list[tuple[str, int, Optional[Path]]]:
    """(name, offset, file or None) of every \\includegraphics. LaTeX looks in the main file's folder, in the
    folder of an \\import, and in those of the \\graphicspath that holds at the figure."""
    macros, search, out = plain_macros(unit.source), graphics_folders(unit.source), []

    for name, pos in find_includegraphics(unit.source):
        folders = search[bisect.bisect_right([start for start, _ in search], pos) - 1][1]
        moved = unit.folders.get(Path(unit.at(pos)["file"]), unit.path.parent)
        places = [f"{unit.path.parent}/", f"{moved}/", *(f"{unit.path.parent}/{_plain(d, macros)}" for d in folders)]
        out.append((name, pos, next((p for place in places for ext in rules.IMAGE_EXTENSIONS
                                     if (p := Path(f"{place}{name}{ext}")).is_file()), None)))
    return out


def check_image_files(units: list[Unit]) -> list[Finding]:
    """Every \\includegraphics names a file that LaTeX finds."""
    findings = []
    for unit in units:
        for name, uses in _uses([(name, pos) for name, pos, path in image_uses(unit) if not path]).items():
            if "\\" in name:
                continue
            findings.append(Finding(
                id="missing_image_file",
                kind="mechanical",
                status="FAIL",
                severity="CRITICAL",
                message=f"\\includegraphics references '{name}' but LaTeX does not find the file.",
                evidence={**unit.at(uses[0]), "image_path": name},
                fix_hint="Generate the figure, correct the path, or declare its folder with \\graphicspath.",
            ))
    return findings


# ---------------------------------------------------------------------------
# Page layout: measured in the PDF, or read from the source without one
# ---------------------------------------------------------------------------

def pdf_reader():
    """The pymupdf module, or None when it is not installed."""
    for name in ("pymupdf", "fitz"):
        try:
            return importlib.import_module(name)
        except ImportError:
            pass
    return None


def _page_lines(page) -> list[dict]:
    """The horizontal lines of text on a page, from the top: baseline, left and right edge, the letters of
    each type size, and the text without its digits."""
    rows: dict[float, list] = {}
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"] if abs(line["dir"][0] - 1) < 1e-3 else []:
                if any(c.isalpha() for c in span["text"]):
                    rows.setdefault(round(span["origin"][1], 1), []).append(span)
    out = []
    for y, spans in sorted(rows.items()):
        sizes = collections.Counter()
        for span in spans:
            sizes[round(span["size"], 1)] += sum(c.isalpha() for c in span["text"])
        spans.sort(key=lambda span: span["bbox"][0])
        out.append({"y": y, "left": spans[0]["bbox"][0], "right": max(span["bbox"][2] for span in spans),
                    "sizes": sizes, "text": re.sub(r"\d+", "", "".join(span["text"] for span in spans)).strip()})
    return out


def _line_gaps(lines: list[dict]) -> collections.Counter:
    """{(type size, distance): pairs} of a line that runs across most of the text and the next line of its size."""
    width = max((line["right"] - line["left"] for line in lines), default=0)
    main = [(line, *line["sizes"].most_common(1)[0]) for line in lines]
    gaps = collections.Counter()
    for k, (above, size, _) in enumerate(main):
        if sum(above["sizes"].values()) < 25 or above["right"] - above["left"] <= 0.6 * width:
            continue
        gap = next((below["y"] - above["y"] for below, other, letters in main[k + 1:]
                    if abs(other - size) < 0.3 and letters > 2 and below["y"] - above["y"] > 0.9 * size), 0)
        if 0 < gap < 2.6 * size:
            gaps[size, round(gap, 1)] += 1
    return gaps


def measure_pdf(path: Path) -> Optional[dict]:
    """The pages, the paper of each page, and the type size, line pitch and margins of the body text; the last
    three are None when no page has a few lines of text. None when there is no PDF reader or no readable PDF.

    Lengths of type are TeX points (72.27 per inch) and lengths of paper are inches. The body font is the
    size that carries most letters, and the line pitch is the most frequent distance between its lines.
    Running heads and feet, which stand at the same height on several pages, and notes in the margin do not
    count as body text. "running_text" lists for each page the (type size, pitch, pairs of lines) of its text.
    """
    reader = pdf_reader()
    if reader is None:
        return None
    try:
        pages = [(page.rect.width, page.rect.height, _page_lines(page)) for page in reader.open(path)]
    except Exception:  # not a readable PDF
        return None
    if not pages:
        return None
    point = 72.27 / 72
    found = {"pages": len(pages), "paper_in": [[round(w / 72, 2), round(h / 72, 2)] for w, h, _ in pages],
             "font_pt": None, "line_pitch_pt": None, "lines_per_page": None, "margins_in": None,
             "running_text": [[(round(size * point, 1), round(gap * point, 1), n)
                               for (size, gap), n in _line_gaps(lines).items()] for _, _, lines in pages],
             "front_pages": [k for k, (_, _, lines) in enumerate(pages, 1)
                             if k == 1 or any(re.match(r"(?i)abstract\b", line["text"]) for line in lines)]}
    sizes = sum((line["sizes"] for _, _, lines in pages for line in lines), collections.Counter())
    if not sizes:
        return found
    body = sizes.most_common(1)[0][0]
    texts = [[line for line in lines if sum(n for size, n in line["sizes"].items() if abs(size - body) < 0.25) >= 3]
             for _, _, lines in pages]
    edges = collections.Counter((round(line["y"]), line["text"]) for lines in texts for line in lines[:1] + lines[-1:])
    heads = {y for (y, _), n in edges.items() if n > 1}
    pitch, sides, span = collections.Counter(), [], []
    for (width, height, _), lines in zip(pages, texts):
        lines = [line for line in lines if not any(abs(line["y"] - y) <= 1 for y in heads)]
        if len(lines) < 5:
            continue
        pitch.update(round(below["y"] - above["y"], 1) for above, below in zip(lines, lines[1:]))
        k = len(lines) // 10  # a few lines may reach further out: notes in the margin, a wide formula
        # The top margin ends about one capital's height above the first baseline.
        sides.append((sorted(line["left"] for line in lines)[k],
                      width - sorted((line["right"] for line in lines), reverse=True)[k],
                      lines[0]["y"] - 0.7 * body, height - lines[-1]["y"]))
        span.append(lines[-1]["y"] - lines[0]["y"])
    if not pitch:
        return found
    step = pitch.most_common(1)[0][0]
    left, right, top, bottom = zip(*sides)
    found.update(
        font_pt=round(body * point, 1), line_pitch_pt=round(step * point, 1),
        lines_per_page=round(max(span) / step) + 1,
        margins_in={"left": round(statistics.median(left) / 72, 2), "right": round(statistics.median(right) / 72, 2),
                    "top": round(min(top) / 72, 2), "bottom": round(min(bottom) / 72, 2)})
    return found


_NUM = r"\{\s*(\d*\.?\d+)\s*\}"
_SPACING_RE = re.compile(
    r"\\(?P<named>doublespacing|onehalfspacing|singlespacing)(?![A-Za-z@])"
    r"|\\(?:setstretch|spacingset|linespread)\s*" + _NUM.replace("(", "(?P<num>", 1)
    + r"|\\(?:renewcommand\*?\s*\{?|def\s*)\\baselinestretch\}?\s*" + _NUM.replace("(", "(?P<base>", 1)
    + r"|\\usepackage\s*\[(?P<option>[^\]]*spacing)\s*\]\s*\{setspace\}"
    r"|\\begin\s*\{(?P<begin>[^}]+)\}(?:\s*" + _NUM.replace("(", "(?P<arg>", 1) + r")?"
    r"|\\(?P<end>end)\s*\{[^}]+\}"
    r"|\\(?P<open>begingroup|bgroup)(?![A-Za-z@])|\\(?P<close>endgroup|egroup)(?![A-Za-z@])"
    r"|\\.|(?P<lbrace>\{)|(?P<rbrace>\})", re.DOTALL)
_STRETCH = {"doublespacing": 1.655, "onehalfspacing": 1.241, "singlespacing": 1.0,
            "doublespace": 1.655, "onehalfspace": 1.241, "singlespace": 1.0}


def _stretch_of(m: re.Match) -> Optional[float]:
    g = m.groupdict()
    number = g["num"] or g["base"]
    return _STRETCH[g["named"]] if g["named"] else float(number) if number else None


_HOOK_RE = re.compile(r"\\(?:AtBeginDocument|AtEndPreamble|AfterEndPreamble)\s*(?=\{)")


def _run_hooks(source: str) -> str:
    r"""The source with the content of each \AtBeginDocument{...} moved to where it runs."""
    spans, content = [], []
    for m in _HOOK_RE.finditer(source):
        text, end = tt.group(source, m.end())
        if text is not None:
            spans.append((m.start(), end))
            content.append(text)
    return re.sub(r"\\begin\s*\{document\}", lambda m: m.group(0) + "\n".join(content), tt.blank_spans(source, spans),
                  count=1)


def body_stretch(source: str) -> tuple[float, float]:
    r"""(line stretch that covers most of the body, largest stretch set inside a macro of the paper or 0).

    1.0 is single spacing and 1.655 is \doublespacing at 12pt. A change inside a group or an environment
    ends with it, so \spacingset{1} in a table does not count for the text after the table.
    """
    source = _run_hooks(source)
    macros = [d for d in _macro_defs(source) if d["name"] != "\\baselinestretch"]
    hidden = max((_stretch_of(m) or 0 for d in macros for m in _SPACING_RE.finditer(d["text"])), default=0)
    source = tt.blank_spans(source, [(d["start"], d["end"]) for d in macros])
    stack, covered, started, pos = [1.0], collections.Counter(), False, 0
    for m in _SPACING_RE.finditer(source):
        if started:
            covered[stack[-1]] += len(source[pos:m.start()].split())
        pos = m.end()
        g, value = m.groupdict(), _stretch_of(m)
        if value:
            stack[-1] = value
        elif g["option"]:
            stack[-1] = _STRETCH.get(g["option"].split(",")[-1].strip(), stack[-1])
        elif g["begin"] == "document":
            started = True
        elif g["begin"]:
            name = g["begin"].rstrip("*")
            stack.append(float(g["arg"]) if name == "spacing" and g["arg"] else _STRETCH.get(name, stack[-1]))
        elif g["open"] or g["lbrace"]:
            stack.append(stack[-1])
        elif (g["end"] or g["close"] or g["rbrace"]) and len(stack) > 1:
            stack.pop()
    return (covered.most_common(1)[0][0] if covered else stack[0]), hidden


_GEOMETRY_RE = re.compile(r"\\usepackage\s*(?=\[)|\\geometry\s*(?=\{)")
_LENGTH_RE = re.compile(r"(\d*\.?\d+)\s*(?:true)?\s*(in|cm|mm|pt|bp)")
_INCH = {"in": 1.0, "cm": 2.54, "mm": 25.4, "pt": 72.27, "bp": 72.0}


def geometry_options(source: str) -> list[tuple[str, str]]:
    """(key, value) of every option given to the geometry package, in order."""
    out = []
    for m in _GEOMETRY_RE.finditer(source):
        options, end = tt.group(source, m.end(), source[m.end()])
        if source[m.end()] == "{" or tt.group(source, end)[0] == "geometry":
            out += [(k.strip(), v.strip()) for k, _, v in (item.partition("=") for item in tt.split_top(options or ""))]
    return out


def _inches(value: str) -> list[float]:
    return [round(float(n) / _INCH[unit], 2) for n, unit in _LENGTH_RE.findall(value)]


def source_margins(source: str) -> dict[str, float]:
    """The margins in inches that the geometry package is given; empty when the source sets them otherwise."""
    sides = {"margin": "left right top bottom", "hmargin": "left right", "vmargin": "top bottom",
             "left": "left", "lmargin": "left", "inner": "left", "right": "right", "rmargin": "right",
             "outer": "right", "top": "top", "tmargin": "top", "bottom": "bottom", "bmargin": "bottom"}
    out: dict[str, float] = {}
    for key, value in geometry_options(source):
        if key in sides and _inches(value):
            out.update(dict.fromkeys(sides[key].split(), _inches(value)[0]))
    return out


def source_paper(source: str) -> Optional[list[float]]:
    """The paper in inches that the class options or geometry state; None when neither states one, and the TeX
    installation decides. An option of geometry overrides one of the class."""
    m = _CLASS_RE.search(source)
    of_class = [(o.strip(), "") for o in ((m.group(1) or "") if m else "").split(",")]
    paper: Optional[list[float]] = None
    for key, value in of_class + geometry_options(source):
        named = value if key in ("paper", "papername") else key
        if named in rules.PAPER_SIZES:
            paper = list(rules.PAPER_SIZES[named])
        elif key in ("papersize", "paperwidth", "paperheight") and _inches(value):
            size = _inches(value)
            paper = paper or [0.0, 0.0]
            if key == "papersize":
                paper = [size[0], size[-1]]
            else:
                paper[key == "paperheight"] = size[0]
    return paper


def _ranges(pages: list[int]) -> str:
    """[2, 5, 6, 7] as "2, 5-7"."""
    runs: list[list[int]] = []
    for page in pages:
        if runs and page == runs[-1][1] + 1:
            runs[-1][1] = page
        else:
            runs.append([page, page])
    return ", ".join(f"{a}-{b}" if b > a else str(a) for a, b in runs)


def layout_departures(measured: dict, want: dict) -> tuple[list[int], set, float]:
    """(pages whose running text is smaller or closer than the venue asks, their (size, pitch), the share of
    all lines they hold). A page counts from ten lines on, so captions and small tables do not; the first page
    and the page of the abstract are set by the class and stay out (venue_front_pages_not_measured)."""
    pages, looks, off_lines, all_lines = [], set(), 0, 0
    for k, runs in enumerate(measured["running_text"], 1):
        if k in measured["front_pages"]:
            continue
        off = [(size, gap, n) for size, gap, n in runs
               if size < want["font_pt"] - 0.3 or gap / size < want["min_pitch_ratio"]]
        all_lines += sum(n for _, _, n in runs)
        if sum(n for _, _, n in off) >= 9:
            pages.append(k)
            looks.add(max(off, key=lambda run: run[2])[:2])
            off_lines += sum(n for _, _, n in off)
    return pages, looks, off_lines / max(all_lines, 1)


def check_page_layout(main: Unit, venue: str, measured: Optional[dict], pdf: Optional[Path]) -> list[Finding]:
    """The venue's page rules, judged on the measured PDF, or on what the source states when there is none.
    What neither tells is named in the finding `venue_layout_not_measured`."""
    profile = rules.VENUE_PROFILES[venue]
    want, name, findings = profile["layout"], profile["name"], []

    file = pdf if measured else main.path

    def report(fid: str, status: str, severity: str, message: str, hint: Optional[str] = None, **evidence) -> None:
        findings.append(Finding(id=fid, kind="mechanical", status=status, severity=severity, message=message,
                                evidence={"file": str(file), "venue": venue, **evidence}, fix_hint=hint))

    spacing_hint = r"Use \doublespacing, or the template's \spacingset{1.9}, for all of the text."
    paper_hint = r"Add letterpaper to the \documentclass options."
    limit = f"a {profile['paper_type']} may have {want['max_pages']}"
    size_in = "{0[0]:g} x {0[1]:g} in".format

    def is_paper(size: list) -> bool:  # a page may be turned for a wide table
        return all(abs(a - b) <= 0.05 for a, b in zip(sorted(size), sorted(want["paper_in"])))

    unchecked, text = [], bool(measured and measured["font_pt"])
    if measured:
        if measured["pages"] > want["max_pages"]:
            report("venue_page_limit", "FAIL", "HIGH",
                   f"The PDF has {measured['pages']} pages; {limit}, counting {want['pages_include']}."
                   + want["other_limits"], want["pages_hint"], pages=measured["pages"], limit=want["max_pages"])
        wrong = [k for k, size in enumerate(measured["paper_in"], 1) if not is_paper(size)]
        if wrong:
            size = measured["paper_in"][wrong[0] - 1]
            report("venue_paper_size", "FAIL", "MEDIUM",
                   f"Page {_ranges(wrong)}: {size_in(size)}; {name} asks for {size_in(want['paper_in'])}.", paper_hint,
                   paper_in=size, pages=wrong)
    else:
        unchecked.append("page count")
        paper = source_paper(main.text)
        if paper is None:
            unchecked.append("paper size")
        elif not is_paper(paper):
            report("venue_paper_size", "FAIL", "MEDIUM",
                   f"The source asks for paper of {size_in(paper)}; {name} asks for {size_in(want['paper_in'])}.",
                   paper_hint, paper_in=paper)
    if text:
        font, pitch, margins = measured["font_pt"], measured["line_pitch_pt"], measured["margins_in"]
        small, tight = font < want["font_pt"] - 0.3, pitch / font < want["min_pitch_ratio"]
        if small:
            report("venue_font_size", "FAIL", "HIGH", f"Body text is {font}pt; {name} asks for {want['font_pt']}pt.",
                   r"Use \documentclass[12pt]{article}.", font_pt=font)
        if tight:
            report("venue_line_spacing", "FAIL", "HIGH",
                   f"Lines are {pitch}pt apart at {font}pt type, {measured['lines_per_page']} lines per page; {name} "
                   f"asks for double spacing.", spacing_hint, line_pitch_pt=pitch)
        elif measured["lines_per_page"] > want["lines_per_page"]:
            report("venue_lines_per_page", "WARN", "LOW",
                   f"A full page carries {measured['lines_per_page']} lines; {name} describes double spacing as "
                   f"{want['lines_per_page']} lines per page.",
                   r"With 1-inch margins, \setstretch{1.75} gives 26 lines, the template's \spacingset{1.9} 24 or 25.",
                   lines_per_page=measured["lines_per_page"])
        pages, looks, share = layout_departures(measured, want)
        if pages and not small and not tight:
            report("venue_page_text", "FAIL" if share > want["departure_share"] else "WARN", "HIGH",
                   f"Page {_ranges(pages)}: running text at " + "; ".join(f"{a}pt with lines {b}pt apart"
                                                                         for a, b in sorted(looks))
                   + f". {want['spacing_note']}", spacing_hint, pages=pages, share_of_lines=round(share, 2))
        if not findings:
            report("venue_layout", "PASS", "LOW",
                   f"{measured['pages']} pages ({limit}), {font}pt type, {measured['lines_per_page']} lines per page."
                   + want["other_limits"], **{k: v for k, v in measured.items()
                                              if k in ("font_pt", "line_pitch_pt", "lines_per_page", "margins_in")})
        report("venue_front_pages_not_measured", "INFO", "LOW",
               f"Not checked: type size and line spacing on page {_ranges(measured['front_pages'])}; the class sets the "
               "first page and the abstract in its own way.", "Look at them.", pages=measured["front_pages"])
    else:
        file = main.path
        stretch, in_macro = body_stretch(main.text)
        hidden = in_macro >= want["min_stretch"]
        if stretch < want["min_stretch"]:
            report("venue_line_spacing", "WARN" if hidden else "FAIL", "HIGH",
                   f"Most of the text is set with line stretch {stretch:g}; {name} asks for double spacing "
                   f"(\\doublespacing is 1.655 at 12pt)." + (" A macro of the paper sets a larger one, so "
                                                             "compile and let the PDF decide." if hidden else ""),
                   spacing_hint, stretch=stretch)
        margins = source_margins(main.text)
        unchecked.append("type size, line spacing and margins beyond what the source states")
        newer = outdated_by(pdf, dependencies(main)) if pdf and pdf.is_file() else None
        again = "Compile, then run the audit again."
        why, hint = (("no PDF was named", "Drop --pdf never.") if pdf is None else
                     ("there is no PDF of the main file", again) if not pdf.is_file() else
                     (f"the PDF is older than {newer.name}", again) if newer else
                     ("no reader for the PDF is installed", "Install one: python -m pip install pymupdf.")
                     if pdf_reader() is None else
                     ("the PDF has too few lines of text", "Look at the PDF; its text may be an image.")
                     if measured else ("the PDF cannot be read", "Look at the PDF."))
        report("venue_layout_not_measured", "INFO", "LOW", f"Not checked: {', '.join(unchecked)}, because {why}.", hint,
               not_checked=unchecked)
    narrow = {side: v for side, v in margins.items() if v < want["margin_floor_in"]}
    if narrow:
        report("venue_margins", "WARN", "MEDIUM",
               "Narrow margins: " + ", ".join(f"{k} {v:g} in" for k, v in narrow.items())
               + f". {want['margin_note']}", r"Use \usepackage[letterpaper,margin=1in]{geometry}.", margins_in=margins)
    return findings


_CLASS_RE = re.compile(r"\\documentclass\s*(?:\[([^\]]*)\]\s*)?\{\s*([^}\s]+)\s*\}")


def check_template_conformance(main: Unit, venue: str, measured: Optional[dict] = None,
                               pdf: Optional[Path] = None) -> list[Finding]:
    """The class, the packages and the page layout the venue asks for."""
    if venue not in rules.VENUE_PROFILES:
        return []
    profile = rules.VENUE_PROFILES[venue]
    findings = []
    m = _CLASS_RE.search(main.source)
    found = m.group(2) if m else None
    evidence = {**(main.at(m.start()) if m else {"file": str(main.path)}), "venue": venue}
    if found != profile["documentclass"]:
        findings.append(Finding(
            id="venue_documentclass", kind="mechanical", status="FAIL", severity="HIGH",
            message=f"{profile['name']} asks for the {profile['documentclass']} class; found {found or 'none'}.",
            evidence={**evidence, "found": found},
            fix_hint=r"Use \documentclass[12pt]{article}.",
        ))
    elif not (measured and measured["font_pt"]):
        options = [o.strip() for o in (m.group(1) or "").split(",")]
        size = next((o for o in options if re.fullmatch(r"\d+pt", o)), "10pt")
        if size != f"{profile['layout']['font_pt']}pt":
            findings.append(Finding(
                id="venue_font_size", kind="mechanical", status="FAIL", severity="HIGH",
                message=(f"{profile['name']} asks for {profile['layout']['font_pt']}pt type; the class is set to "
                         f"{size}."),
                evidence={**evidence, "found": size},
                fix_hint=r"Use \documentclass[12pt]{article}.",
            ))
    for pkg in profile["required_packages"]:
        if not re.search(r"\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\]\s*)?\{[^}]*\b" + re.escape(pkg)
                         + r"\b[^}]*\}", main.text):
            findings.append(Finding(
                id=f"venue_missing_package_{pkg}",
                kind="mechanical",
                status="WARN",
                severity="MEDIUM",
                message=f"{profile['name']} asks for \\usepackage{{{pkg}}}; not found.",
                evidence={"file": str(main.path), "venue": venue, "package": pkg},
                fix_hint=fr"Add \usepackage{{{pkg}}} to the preamble.",
            ))
    plain = [m.start() for m in re.finditer(r"\\cite\s*\{[^}#]+\}", main.source)]
    if plain:
        findings.append(Finding(
            id="venue_plain_cite_used", kind="mechanical", status="INFO", severity="LOW",
            message=(f"\\cite is used {len(plain)} time(s). It is valid natbib and prints like \\citet; "
                     f"\\citet and \\citep show the reader of the source which form is meant."),
            evidence={**main.at(plain[0]), "uses": len(plain)},
        ))
    return findings + check_page_layout(main, venue, measured, pdf)


def check_abstract_word_count(main: Unit, venue: str) -> list[Finding]:
    abstract, main_path = extract_abstract(main.source), main.path
    if abstract is None:
        return [Finding(
            id="abstract_not_found",
            kind="mechanical",
            status="WARN",
            severity="MEDIUM",
            message="No abstract environment or \\abstract{...} found in the source, so its length was not checked.",
            evidence={"file": str(main_path)},
            fix_hint="Add an abstract block or pass a sub-file that contains it via --main.",
        )]
    word_count = count_abstract_words(abstract, plain_macros(main.source))
    if venue == "none" or venue not in rules.VENUE_PROFILES:
        return [Finding(
            id="abstract_word_count",
            kind="mechanical",
            status="INFO",
            severity="LOW",
            message=f"Abstract word count: {word_count}.",
            evidence={"file": str(main_path), "word_count": word_count},
        )]
    profile = rules.VENUE_PROFILES[venue]
    limit = profile["abstract_max_words"]
    too_long = word_count > limit
    return [Finding(
        id="abstract_too_long" if too_long else "abstract_word_count",
        kind="mechanical",
        status="FAIL" if too_long else "PASS",
        severity="HIGH" if too_long else "LOW",
        message=f"The abstract has {word_count} words; {profile['name']} allows {limit}.",
        evidence={"file": str(main_path), "venue": venue, "word_count": word_count, "limit": limit},
        fix_hint="Cut the second motivating paragraph or merge result-and-implication sentences." if too_long else None,
    )]


# "! Undefined control sequence." or, with -file-line-error, "./main.tex:12: Undefined control sequence."
_LOG_ERROR_RE = re.compile(r"^(?:!\s.*|\S+\.(?:tex|sty|cls|bbl|aux|ltx|def|cfg|toc):\d+: .*)$", re.MULTILINE)
_LOG_OUTPUT_RE = re.compile(r"^Output written on ", re.MULTILINE)
_TEX_RUN_RE = re.compile(r"^This is (?!BibTeX)[\w-]*TeX, Version", re.MULTILINE)


def compile_log(unit: Unit) -> tuple[Optional[Path], str, str]:
    """(the log of the last compilation of this file, its last run of TeX, why there is none to read): the newer
    one of TeX's own <name>.log and of logs/<name>.compile.log, which holds what a compilation printed. That one
    counts when it shows how the run ended; latexmk may have had nothing to do, or may have been told to be quiet."""
    own, printed = unit.path.with_suffix(".log"), unit.path.parent / "logs" / f"{unit.path.stem}.compile.log"
    files, why = dependencies(unit), f"there is no {own.name}"
    for log in sorted(filter(Path.is_file, (own, printed)), key=lambda p: -p.stat().st_mtime):
        newer, run = outdated_by(log, files), _TEX_RUN_RE.split(_read(log))[-1]
        if newer:
            why = f"{log.name} is older than {newer.name}"
        elif log == printed and not _LOG_OUTPUT_RE.search(run) and not _LOG_ERROR_RE.search(run):
            why = f"{log.name} does not show how a run of TeX ended"
        else:
            return log, run, ""
    return None, "", why


def check_compile_log(unit: Unit) -> list[Finding]:
    """Errors and warnings of the last compilation, read from its log when no source is newer."""
    log, text, why = compile_log(unit)
    if log is None:
        return [Finding(id="compile_log_not_checked", kind="mechanical", status="INFO", severity="LOW",
                        message=f"Not checked: errors and warnings of compiling {unit.path.name}, because {why}.",
                        evidence={"file": str(unit.path)}, fix_hint="Compile, then run the audit again.")]
    findings = []

    def report(fid: str, severity: str, message: str, hint: str, **evidence) -> None:
        findings.append(Finding(id=fid, kind="mechanical", severity=severity, message=message, fix_hint=hint,
                                status="FAIL" if severity in ("HIGH", "CRITICAL") else "WARN",
                                evidence={"file": str(log), **evidence}))

    for pattern, severity, fid, fix_hint in rules.LOG_WARNING_PATTERNS:
        for m in re.finditer(pattern, text):
            report(fid, severity, m.group(0).strip(), fix_hint, match=m.group(0).strip(), groups=list(m.groups()))
    errors = [line for line in _LOG_ERROR_RE.findall(text) if not re.search(rules.LOG_FILE_NOT_FOUND, line)]
    if errors:
        report("log_error", "CRITICAL", f"The last compilation met an error: {errors[0].strip()}",
               "Correct the source; a PDF written in spite of an error may lack text.", errors=errors[:10])
    if not _LOG_OUTPUT_RE.search(text):
        report("log_no_output", "CRITICAL", "The last compilation wrote no PDF.", "Correct the first error in the log.")
    return findings


# ---------------------------------------------------------------------------
# Output rendering
# ---------------------------------------------------------------------------

def render_json(findings: list[Finding], context: dict) -> str:
    return json.dumps(
        {
            "provenance": context,
            "summary": {**_summarize(findings), "not_checked": context.get("not_checked", [])},
            "findings": [asdict(f) for f in findings],
        },
        indent=2,
        sort_keys=False,
    )


def render_markdown(findings: list[Finding], context: dict) -> str:
    mech_fail = [f for f in findings if f.kind == "mechanical" and f.status == "FAIL"]
    mech_warn = [f for f in findings if f.kind == "mechanical" and f.status in ("WARN", "INFO")]
    mech_pass = [f for f in findings if f.kind == "mechanical" and f.status == "PASS"]
    heuristic = [f for f in findings if f.kind == "heuristic"]

    lines = ["# LaTeX Audit Report", ""]
    lines.append(f"- Script version: `{context['script_version']}`")
    lines.append(f"- Rules version: `{context['rules_version']}`")
    lines.append(f"- Rules digest: `{context['rules_digest']}`")
    lines.append(f"- Venue: `{context['venue']}`")
    lines.append(f"- Supplement mode: `{context['supplement_mode']}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    summary = _summarize(findings)
    lines.append(f"- Mechanical FAIL: {summary['mechanical']['FAIL']}")
    lines.append(f"- Mechanical WARN: {summary['mechanical']['WARN']}")
    lines.append(f"- Mechanical INFO: {summary['mechanical']['INFO']}")
    lines.append(f"- Mechanical PASS: {summary['mechanical']['PASS']}")
    lines.append(f"- Heuristic CANDIDATE: {summary['heuristic']['CANDIDATE']}")
    lines.append("")
    lines.append("**Exit code**: 0 when mechanical FAIL = 0. It says nothing about what was not checked.")
    lines.append("")
    if context.get("not_checked"):
        lines += ["## Not checked", "", *(f"- {what}" for what in context["not_checked"]), ""]

    if mech_fail:
        lines.append("## Mechanical FAIL")
        lines.append("")
        for f in mech_fail:
            lines.extend(_render_finding(f))
            lines.append("")
    if mech_warn:
        lines.append("## Mechanical WARN / INFO")
        lines.append("")
        for f in mech_warn:
            lines.extend(_render_finding(f))
            lines.append("")
    if mech_pass:
        lines.append("## Mechanical PASS")
        lines.append("")
        for f in mech_pass:
            lines.extend(_render_finding(f))
            lines.append("")
    if heuristic:
        lines.append("## Review Cues (heuristic, never affects exit code)")
        lines.append("")
        for f in heuristic:
            lines.extend(_render_finding(f))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_finding(f: Finding) -> list[str]:
    lines = [f"### `{f.id}` [{f.status} / {f.severity}]"]
    lines.append("")
    lines.append(f.message)
    if f.evidence:
        lines.append("")
        lines.append("Evidence:")
        for k, v in f.evidence.items():
            lines.append(f"- `{k}`: `{v}`")
    if f.fix_hint:
        lines.append("")
        lines.append(f"Fix: {f.fix_hint}")
    if f.review_question:
        lines.append("")
        lines.append(f"Review question: {f.review_question}")
    return lines


def _summarize(findings: list[Finding]) -> dict:
    summary = {
        "mechanical": {"PASS": 0, "FAIL": 0, "WARN": 0, "INFO": 0},
        "heuristic": {"CANDIDATE": 0, "REVIEW": 0},
    }
    for f in findings:
        if f.kind == "mechanical":
            summary["mechanical"][f.status] = summary["mechanical"].get(f.status, 0) + 1
        else:
            summary["heuristic"][f.status] = summary["heuristic"].get(f.status, 0) + 1
    return summary


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def compute_rules_digest() -> str:
    """Hash the rules module source file. Catches data-only edits."""
    rules_path = HERE / "latex_audit_rules.py"
    if not rules_path.exists():
        return "unknown"
    return hashlib.sha256(rules_path.read_bytes()).hexdigest()[:16]


def bib_names(source: str, name: str = "") -> list[str]:
    """Every .bib that a source names for the main list, or for multibib's list `name`: \\bibliography{a,b} and
    \\bibliography<name>{a}, for the bibunits package \\putbib[a] and \\defaultbibliography{a}, and
    \\addbibresource for biblatex."""
    commands = "bibliography" + re.escape(name) + ("" if name else "|defaultbibliography|addbibresource")
    found = re.findall(r"\\(?:" + commands + r")\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}", source)
    found += [] if name else re.findall(r"\\putbib\s*\[([^\]]+)\]", source)
    return list(dict.fromkeys(n.strip() for group in found for n in group.split(",") if n.strip() and "#" not in n))


def bib_paths(unit: Unit, name: str = "") -> list[Path]:
    """The .bib files that the paper names, there or not. BibTeX appends ".bib" to each name."""
    names = [n.replace("\\jobname", unit.path.stem) for n in bib_names(unit.text, name)]
    return [unit.path.parent / (n if n.endswith(".bib") else n + ".bib") for n in names]


def compiled_lists(unit: Unit, name: str = "") -> list[Path]:
    """The compiled reference lists next to a file: main.bbl, bu1.bbl, ... of bibunits, <name>.bbl of multibib."""
    folder = unit.path.parent
    out = [folder / f"{name}.bbl"] if name else [unit.path.with_suffix(".bbl")]
    if not name and "\\putbib" in unit.source:
        out += sorted(folder.glob("bu[0-9]*.bbl"))
    return [p for p in out if p.is_file()]


def run_audit(args: argparse.Namespace) -> tuple[list[Finding], dict]:
    main_path = Path(args.main).resolve()
    if not main_path.is_file():
        raise FileNotFoundError(f"Main file not found: {main_path}")
    supplement_path = Path(args.supplement).resolve() if args.supplement else None
    if supplement_path and not supplement_path.is_file():
        raise FileNotFoundError(f"Supplement file not found: {supplement_path}")
    main_unit, supp = read_unit(main_path), read_unit(supplement_path)
    units = [u for u in (main_unit, supp) if u.source]

    findings: list[Finding] = check_missing_inputs(units) + check_built_names(units)

    # Venue format, on the compiled pages when the PDF was written after the last edit
    pdf = {"auto": main_path.with_suffix(".pdf"), "never": None}.get(args.pdf, Path(args.pdf).resolve())
    measured = None
    if args.venue in rules.VENUE_PROFILES and pdf and pdf.is_file() and not outdated_by(pdf, dependencies(main_unit)):
        measured = measure_pdf(pdf)
    findings.extend(check_template_conformance(main_unit, args.venue, measured, pdf))
    findings.extend(check_abstract_word_count(main_unit, args.venue))

    findings.extend(check_ref_label_consistency(main_unit, supp, args.supplement_mode))
    citations, lists = check_citations(units, args.supplement_mode == "separate-self-contained")
    findings.extend(citations)
    findings.extend(check_image_files(units))

    # AI-tell and defensive-prose review cues (heuristic; never affect the exit code)
    for unit in units:
        files = ai_tell_files(unit.path)
        findings.extend(check_ai_tells(files))
        findings.extend(check_defensive_prose(files))

    # Compile logs
    if args.compile != "never":
        for unit in units:
            findings.extend(check_compile_log(unit))

    not_checked = [f.message for f in findings if f.status != "FAIL"
                   and f.id.endswith(("_not_checked", "_not_measured", "_not_found"))]
    if args.venue not in rules.VENUE_PROFILES:
        not_checked.insert(0, "Not checked: class, type size, line spacing, paper, margins, page count and abstract "
                              "length, because no venue profile was named (there are: "
                              f"{', '.join(rules.VENUE_PROFILES)}).")
    if args.compile == "never":
        not_checked.append("Not checked: errors and warnings of the compilation, because of --compile never.")

    # Provenance
    context = {
        "script_version": SCRIPT_VERSION,
        "rules_version": rules.RULES_VERSION,
        "rules_digest": compute_rules_digest(),
        "venue": args.venue,
        "supplement_mode": args.supplement_mode,
        "main": str(main_path),
        "supplement": str(supplement_path) if supplement_path else None,
        "files_read": sum(len(u.files) for u in units),
        "pdf": str(pdf) if measured else None,
        "layout": {k: v for k, v in measured.items() if k not in ("running_text", "paper_in")} if measured else None,
        "bib": list(dict.fromkeys(str(p) for refs in lists for p in refs.bibs)),
        "bbl": list(dict.fromkeys(str(p) for refs in lists for p in refs.bbl)),
        "not_checked": not_checked,
    }
    return findings, context


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Mechanical LaTeX audit for statistics manuscripts. It never runs TeX.",
    )
    p.add_argument("--main", required=True, help="Path to main .tex file.")
    p.add_argument("--supplement", default=None, help="Optional path to supplement .tex.")
    p.add_argument(
        "--supplement-mode",
        choices=["separate-self-contained", "linked-appendix", "none"],
        default="none",
    )
    p.add_argument(
        "--venue",
        choices=["none", *rules.VENUE_PROFILES],
        default="none",
        help="Venue profile for the format checks. jasa: a regular paper in Theory and Methods or in Applications "
             "and Case Studies; jasa-acs-short: an ACS short communication; jasa-review: a review article.",
    )
    p.add_argument(
        "--pdf",
        default="auto",
        help="The compiled main PDF whose pages the venue checks measure. auto (default): the PDF next to "
             "the main file; never: judge the source only. A PDF older than its sources is not used.",
    )
    p.add_argument(
        "--compile",
        choices=["auto", "never"],
        default="auto",
        help="auto: read the log of the last compilation of each file, <name>.log or logs/<name>.compile.log. "
             "never: skip the logs.",
    )
    p.add_argument("--json-out", default=None, help="Path to write structured JSON.")
    p.add_argument("--md-out", default=None, help="Path to write Markdown report.")
    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        findings, context = run_audit(args)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"ERROR: unexpected: {e}", file=sys.stderr)
        return 2

    json_payload = render_json(findings, context)
    md_payload = render_markdown(findings, context)

    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json_payload, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md_out).write_text(md_payload, encoding="utf-8")
    if not args.json_out and not args.md_out:
        print(json_payload)
    else:
        counts = _summarize(findings)["mechanical"]
        print("\n".join([f"FAIL {counts['FAIL']}, WARN {counts['WARN']}", *context["not_checked"]]))

    return 1 if any(is_mechanical_fail(f) for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
