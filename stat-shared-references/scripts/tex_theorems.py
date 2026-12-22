r"""
tex_theorems.py: one reader of theorem declarations, restatable environments, references, proof titles
and proofs written under a heading, shared by every script that indexes a manuscript.

Used by  stat-theory-skills   proof_index.py, proofaudit/tex_index.py (and theory_polish_check.py)
         stat-writing-skills  prose_metrics.py
Both repositories install into the same stat-shared-references/scripts/ folder, so this file is
byte-identical in both. tests/test_tex_theorems.py pins its hash in each repository: after an edit,
copy the file and that test to the other repository.

Standard library only. active_source() blanks what LaTeX does not print (comments, \iffalse branches,
text after \end{document}); the other functions take text without comments and return offsets into it. They read what is written and never guess: a title that names a result which
cannot be found is reported as such, and the caller must not credit the proof to a neighbour.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple, Optional

VERSION = "1.0.0"


# ---------------------------------------------------------------- balanced groups
def skip_ws(s: str, i: int, hi: Optional[int] = None) -> int:
    hi = len(s) if hi is None else hi
    while i < hi and s[i] in " \t\r\n":
        i += 1
    return i


def group(s: str, i: int, opener: str = "{", hi: Optional[int] = None) -> tuple:
    """(content, end) of the {..} or [..] group that opens at s[i] (spaces skipped), else (None, i).
    Escapes are respected and braces protect a ']' inside an optional argument."""
    hi = len(s) if hi is None else hi
    j = skip_ws(s, i, hi)
    if j >= hi or s[j] != opener:
        return None, i
    depth = braces = 0
    k = j
    while k < hi:
        c = s[k]
        if c == "\\":
            k += 2
            continue
        if opener == "{":
            depth += (c == "{") - (c == "}")
            if depth == 0:
                return s[j + 1:k], k + 1
        else:
            braces += (c == "{") - (c == "}")
            if braces < 0:
                return None, i
            if braces == 0 and c in "[]":
                depth += 1 if c == "[" else -1
                if depth == 0:
                    return s[j + 1:k], k + 1
        k += 1
    return None, i


def split_top(s: str, sep: str = ",") -> list:
    """Split at separators that no brace or bracket group protects."""
    out, depth, start, k = [], 0, 0, 0
    while k < len(s):
        c = s[k]
        if c == "\\":
            k += 2
            continue
        if c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
        elif c == sep and depth == 0:
            out.append(s[start:k])
            start = k + 1
        k += 1
    return out + [s[start:]]


def option(opts: Optional[str], *keys: str) -> Optional[str]:
    """The value of the first of `keys` in a key=value list, outer braces removed."""
    found = {}
    for item in split_top(opts or ""):
        k, eq, v = item.partition("=")
        if eq:
            found[k.strip()] = v.strip()
    for k in keys:
        if k in found:
            v = found[k]
            inner, end = group(v, 0)
            return inner if inner is not None and end == len(v) else v
    return None


# ---------------------------------------------------------------- what is printed
def blank_spans(text: str, spans) -> str:
    """The text with the spans replaced by blanks; offsets and line breaks stay."""
    out, pos = [], 0
    for a, b in sorted(spans):
        a = max(a, pos)
        if a < b:
            out += [text[pos:a], re.sub(r"[^\n]", " ", text[a:b])]
            pos = b
    return "".join(out) + text[pos:]


_QUIET_RE = re.compile(
    r"\\(?:verb|lstinline)\*?(?P<quote>[^A-Za-z@*\s{])"
    r"|\\begin\s*\{\s*(?P<env>(?:[BL]?[vV]erbatim|lstlisting|minted|comment|filecontents)\*?)\s*\}"
    r"|\\(?P<doc>begin)\s*\{\s*document\s*\}|\\.|(?P<percent>%)", re.S)
_IF_RE = re.compile(r"\\(?:let\s*\\(?P<name>if[A-Za-z@]*)\s*=?\s*\\(?P<value>[A-Za-z@]+)|newif\s*\\(?P<new>if[A-Za-z@]*)|"
                    r"(?P<stop>endinput(?![A-Za-z@])|end\s*\{\s*document\s*\})|(?P<tok>if[A-Za-z@]*|else|fi)(?![A-Za-z@]))")
_TEX_IFS = {"if", "ifcat", "ifnum", "ifdim", "ifodd", "ifvmode", "ifhmode", "ifmmode", "ifinner", "ifvoid", "ifhbox",
            "ifvbox", "ifx", "ifeof", "iftrue", "iffalse", "ifcase", "ifdefined", "ifcsname", "iffontchar", "ifpdf"}


def _unread(text: str) -> tuple:
    r"""(comments, stretches TeX does not read as text, start of the body or None): verbatim material and comment
    environments."""
    comments, quiet, body, i = [], [], None, 0
    while True:
        m = _QUIET_RE.search(text, i)
        if m is None:
            break
        i = m.end()
        line = text.find("\n", i)
        line = len(text) if line < 0 else line
        if m.group("percent"):
            comments.append((m.start(), line))
            i = line
        elif m.group("quote"):
            j = text.find(m.group("quote"), i, line)
            quiet += [(i, j)] if j >= 0 else []
            i = j + 1 if j >= 0 else line
        elif m.group("env"):
            end = re.compile(r"\\end\s*\{\s*" + re.escape(m.group("env")) + r"\s*\}").search(text, i)
            a, b = (i, len(text)) if end is None else (i, end.start())
            i = len(text) if end is None else end.end()
            quiet.append((m.start(), i) if m.group("env").startswith("comment") else (a, b))
        elif m.group("doc"):
            body = m.start() if body is None else body
    return comments, quiet, body


def _open_groups(text: str, pos: int) -> int:
    """How many brace groups are open at a position (comments blanked)."""
    before = re.sub(r"\\[{}\\]", "", text[:pos])
    return before.count("{") - before.count("}")


def _conditionals(text: str, known: dict) -> list:
    r"""The conditionals of a text without comments, as [(name, start, end, start and end of \else or None, start and
    end of \fi)] with the innermost first, and each \endinput and \end{document} that is reached, as ("stop", start,
    end, None, None). An \if... that is followed by a brace and declared nowhere is a command with arguments
    (\ifthenelse)."""
    out, stack = [], []
    for m in _IF_RE.finditer(text):
        tok = m.group("tok")
        if m.group("stop"):                     # not inside a definition, nor in a branch that may be dead
            if all(known.get(x[0]) is True and x[3] is None or known.get(x[0]) is False and x[3] for x in stack) \
                    and not _open_groups(text, m.start()):
                out.append(("stop", m.start(), m.end(), None, None))
        elif tok is None or tok == "iff":
            continue
        elif tok == "else":
            if stack and stack[-1][3] is None:
                stack[-1][3] = m.span()
        elif tok == "fi":
            if stack:
                out.append((*stack.pop(), m.span()))
        elif tok in _TEX_IFS or tok in known or "@" in tok or text[skip_ws(text, m.end()):][:1] != "{":
            stack.append([tok, m.start(), m.end(), None])
    return out


def switches(texts) -> dict:
    r"""The conditionals a paper declares, {"iflong": True, False or None}: the value that the last plain assignment in
    the preamble or a style file leaves, False when there is none. None: another file, the running text, a group, a
    definition or another conditional sets it to something else; both branches then stay visible."""
    rows, out = [], {}
    for text in texts:
        body = _unread(text)[2]
        text = blank_spans(text, inactive_spans(text))
        head = body if body is not None else len(text) if re.search(
            r"\\(?:NeedsTeXFormat|Provides(?:Class|Package)|RequirePackage)(?![A-Za-z@])", text) else 0
        rows.append((text, head))
        for m in _IF_RE.finditer(text):
            if m.group("new"):
                out.setdefault(m.group("new"), False)
            elif m.group("name"):
                out[m.group("name")] = {"iftrue": True, "iffalse": False}.get(m.group("value"))
    last, others = {}, {}                               # by switch: the last plain value of each file, all other values
    for n, (text, head) in enumerate(rows if out else ()):
        inside = [(c[1], c[4][1]) for c in _conditionals(text, dict.fromkeys(out)) if c[4]]
        for m in re.finditer(r"\\([A-Za-z@]+?)(true|false)(?![A-Za-z@])", text):
            name, on = "if" + m.group(1), m.group(2) == "true"
            if name not in out:
                continue
            if m.start() < head and not _open_groups(text, m.start()) and not any(a <= m.start() < b for a, b in inside):
                last.setdefault(name, {})[n] = on
            else:
                others.setdefault(name, set()).add(on)
    for name in {*last, *others}:
        values = set(last.get(name, {}).values()) or {out[name]}
        out[name] = next(iter(values)) if len(values | others.get(name, set())) == 1 else None
    return out


def inactive_spans(text: str, known: Optional[dict] = None, comments: bool = True) -> list:
    r"""[(start, end)] of what LaTeX does not print: comments (unless the caller strips them itself), verbatim
    material and comment environments, the dead branch of \iffalse, \iftrue and of the conditionals whose value is
    `known` (see switches), and what follows \end{document} or \endinput. Not a TeX interpreter: a conditional it
    cannot settle stays visible."""
    known = dict(known or {}, iftrue=True, iffalse=False)
    notes, quiet, body = _unread(text)
    out = quiet + (notes if comments else [])
    for name, a, b, other, fi in _conditionals(blank_spans(text, notes + quiet), known):
        if name == "stop":
            at = a if text.startswith("\\endinput", a) else b if body is not None and body < a else len(text)
            out.append((at, len(text)))
        elif known.get(name) is False:
            out += [(a, other[1]), fi] if other else [(a, fi[1])]
        elif known.get(name) is True:
            out += [(a, b), (other[0], fi[1])] if other else [(a, b), fi]
    return sorted(out)


def active_source(text: str, known: Optional[dict] = None) -> str:
    """The text with everything that is not printed blanked (offsets and line breaks stay)."""
    return blank_spans(text, inactive_spans(text, known))


_ONLY_RE = re.compile(r"\\includeonly\s*\{([^{}]*)\}")


def left_out(text: str):
    r"""name -> bool: does the \includeonly of a main file (comments blanked) leave the file of \include{name} out?"""
    said = _ONLY_RE.findall(text)
    if not said:
        return lambda name: False
    bare = lambda name: re.sub(r"\s+|\.tex\s*$", "", name)
    kept = {bare(x) for x in said[-1].split(",")}
    return lambda name: bare(name) not in kept


_OTHER_INPUT_RE = re.compile(r"\\input\s+(?=[\w./~-])[^\s{}%\\]+|\\(?:subfile|subfileinclude|InputIfFileExists|"
                             r"(?:sub)?(?:import|inputfrom|includefrom))\*?\s*(?:\{[^{}]*\}\s*)+")


def other_inputs(text: str) -> list:
    r"""[(offset, words)] of the commands that load a file in another way than \input{...} and \include{...}. The
    indexes do not follow them: they report them, so that no result is left out in silence."""
    return [(m.start(), " ".join(m.group(0).split())) for m in _OTHER_INPUT_RE.finditer(text)]


_LOADS_RE = re.compile(r"\\(?:input|include)(?![A-Za-z@])")


def loading_commands(text: str) -> list:
    r"""[(start, end, name)] of the definitions whose body loads a file, in a text without comments: the file is read
    where the command is used, not where it is defined."""
    return [(d["start"], d["end"], d["name"]) for d in find_macro_defs(text)
            if _LOADS_RE.search(d["text"]) or other_inputs(d["text"])]


def uses_of(names, text: str) -> list:
    r"""[(offset, words)] of the first use of each command or environment (env:NAME) in a text."""
    hits = [(n, re.search(r"\\begin\s*\{\s*" + re.escape(n[4:]) + r"\s*\}" if n.startswith("env:") else
                          re.escape(n) + r"(?![A-Za-z@])", text)) for n in sorted(set(names))]
    return [(m.start(), n) for n, m in hits if m]


def open_conditionals(text: str, known: dict) -> list:
    r"""[(offset, name)] of the first conditional on each switch that the paper sets in more than one way (`known` is
    None, see switches): both of its branches are read as printed."""
    first: dict = {}
    for name, a, *_ in sorted(_conditionals(text, known), key=lambda c: c[1]):
        if name in known and known[name] is None:
            first.setdefault(name, a)
    return [(a, "\\" + name) for name, a in first.items()]


_STYLE_RE = re.compile(r"\\(usepackage|RequirePackage|RequirePackageWithOptions|documentclass|LoadClass|"
                       r"LoadClassWithOptions)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")


def style_files(text: str) -> list:
    r"""[(offset, file name)] of the packages and classes a text without comments loads. Only the caller knows which
    of them lie beside the paper; a theorem environment declared there belongs to it."""
    out = []
    for m in _STYLE_RE.finditer(text):
        ext = ".cls" if m.group(1) in ("documentclass", "LoadClass", "LoadClassWithOptions") else ".sty"
        for name in (n.strip() for n in m.group(2).split(",")):
            if name and not re.search(r"[\\#{]", name):
                out.append((m.start(), name if name.lower().endswith(ext) else name + ext))
    return out


# ---------------------------------------------------------------- labels and references
KEYS = r"(?:[^{}]|\{[^{}]*\})*"               # the text of a \label or \ref argument, one brace level deep
LABEL_RE = re.compile(r"\\label\s*\{((?:[^{}]|\{[^{}]*\})+)\}")


def ref_keys(s: Optional[str]) -> list:
    r"""The labels in the argument of a reference command: "a, {b}" -> a, b. Macro text ("#1", "\\x") is none."""
    out = []
    for key in split_top(s or ""):
        key = key.strip()
        inner, end = group(key, 0)
        while inner is not None and end == len(key):
            key = inner.strip()
            inner, end = group(key, 0)
        if key and "#" not in key and "\\" not in key:
            out.append(key)
    return out


_REF_CMD = (r"\\(?:[cC](?:page)?refrange|[vV]refrange|[cC](?:page)?ref|labelc(?:page)?ref|[aA]utoref|[nN]ameref|fullref|"
            r"eqref|pageref|subref|[vV]ref|[tT]href|[fF]ref|ref)\*?")
_REF_RE = re.compile(_REF_CMD + r"(?![A-Za-z@])\s*(?:\[[^\]]*\]\s*)?\{(" + KEYS + r")\}"
                     r"|\\hyperref\s*\[([^\]]*)\]")
_REF_END_RE = re.compile(r"\s*\{(" + KEYS + r")\}")


def iter_refs(text: str, lo: int = 0, hi: Optional[int] = None) -> list:
    r"""[(start, end, label)] of the references in text[lo:hi]: lists are split, both ends of \crefrange count."""
    out, hi = [], len(text) if hi is None else hi
    for m in _REF_RE.finditer(text, lo, hi):
        keys, end = ref_keys(m.group(1) or m.group(2)), m.end()
        if "refrange" in m.group(0)[:14]:
            last = _REF_END_RE.match(text, end, hi)
            keys, end = keys + (ref_keys(last.group(1)) if last else []), last.end() if last else end
        out += [(m.start(), end, k) for k in keys]
    return out


_JOINED_RE = re.compile(r"[\s~)}]*(?:--?|\u2013|\bto\b|\bthrough\b)[\s~({]*(?:[A-Z][a-z]+\.?[\s~({]+)?")


def ref_ranges(text: str, lo: int = 0, hi: Optional[int] = None) -> list:
    r"""[(start, end, first label, last label)] of the ranges in text[lo:hi]: \crefrange{a}{c}, and \ref{a}--\ref{c} or
    \ref{a} to \ref{c}, cite what stands between a and c as well."""
    ends: dict = {}
    for a, b, lab in iter_refs(text, lo, hi):
        ends.setdefault((a, b), []).append(lab)
    rows = sorted((a, b, labs) for (a, b), labs in ends.items())
    out = [(a, b, labs[0], labs[-1]) for a, b, labs in rows if "refrange" in text[a:a + 14] and len(labs) > 1]
    return sorted(out + [(a, d, x[-1], y[0]) for (a, b, x), (c, d, y) in zip(rows, rows[1:])
                         if _JOINED_RE.fullmatch(text, b, c)])


_KEY_CMD_RE = re.compile(r"(\\label|" + _REF_CMD + r")(?![A-Za-z@])\s*(?:\[[^\]]*\]\s*)?\{([^{}]*#\d[^{}]*)\}")


_LET_KEY_RE = re.compile(r"\\let\s*\\[A-Za-z@]+\s*=?\s*(\\label|" + _REF_CMD + r")\Z")


def key_commands(texts) -> dict:
    r"""The paper's own commands that set a label or cite one (texts: comments blanked): {"\\asmitem": "\\label"} for
    \newcommand{\asmitem}[1]{\item\label{#1}}, which hands on its first argument as it is, by itself or through another
    such command, and {"\\myref": "\\ref"} for \let\myref\ref. None stands for a command that plain_keys cannot write
    out: \ref{thm:#1}, two keys, or a name shorter than \label or \ref."""
    out, defs = {}, [d for t in texts for d in find_macro_defs(t) if d["name"].startswith("\\")]
    for _ in range(3):                                  # a command may hand its argument to another one
        for d in defs:
            same = _LET_KEY_RE.match(d["text"].strip())
            found = [(same.group(1), "#1")] if same else _KEY_CMD_RE.findall(plain_keys(d["text"], out))
            if not found and any(to is None and re.search(re.escape(n) + r"(?![A-Za-z@])\s*\{[^{}]*#\d", d["text"])
                                 for n, to in out.items()):
                out[d["name"]] = None
            if found:
                to = min(cmd.rstrip("*") for cmd, _key in found)            # \label before \ref
                first = "#2" if re.match(r"\\[A-Za-z]+\*?\s*\{?\s*\\[A-Za-z@]+\s*\}?\s*\[\d\]\s*\[", d["text"]) else "#1"
                out[d["name"]] = to if {key for _cmd, key in found} == {first} and len(to) <= len(d["name"]) else None
    return out


def fixed_refs(texts) -> dict:
    r"""{"\\mainref": ["thm:a"]} of the paper's commands that cite a label themselves, as in
    \newcommand{\mainref}{Theorem~\ref{thm:a}}, or through another such command (texts: comments blanked). Where they are
    used no label is in sight (see fixed_uses). A command that stores an environment or a label is not one of them."""
    out: dict = {}
    defs = [d for t in texts for d in find_macro_defs(t) if d["name"].startswith("\\")
            and not re.search(r"\\(?:begin|label)(?![A-Za-z@])", d["text"])]
    for _ in range(3):
        for d in defs:
            labs = [lab for _a, _b, lab in iter_refs(d["text"]) if "#" not in lab]
            labs += [lab for n in out if n != d["name"] and _uses(n, d["text"]) for lab in out[n]]
            if labs:
                out[d["name"]] = list(dict.fromkeys(out.get(d["name"], []) + labs))
    return out


def _uses(name: str, text: str) -> list:
    return list(re.finditer(re.escape(name) + r"(?![A-Za-z@])", text))


def fixed_uses(text: str, fixed: dict) -> list:
    r"""[(start, end, label)] of the uses of these commands (see fixed_refs), where they are not being defined."""
    hits = [(m.start(), m.end(), lab) for name, labs in fixed.items() for m in _uses(name, text) for lab in labs]
    spans = [(d["start"], d["end"]) for d in find_macro_defs(text)] if hits else []
    return sorted(h for h in hits if not any(a <= h[0] < b for a, b in spans))


def write_fixed(text: str, fixed: dict) -> str:
    """The text with each use of these commands written as the references it stands for. Offsets move, lines stay."""
    at: dict = {}
    for a, b, lab in fixed_uses(text, fixed):
        at.setdefault((a, b), []).append("\\ref{%s}" % lab)
    for (a, b), refs in reversed(sorted(at.items())):
        text = text[:a] + ", ".join(refs) + text[b:]
    return text


def plain_keys(text: str, commands: dict) -> str:
    """The text with each use of these commands written as the command they stand for; offsets stay."""
    for name, to in commands.items():
        if to:
            text = re.sub(re.escape(name) + r"(?![A-Za-z@])(?=\s*(?:\[[^\[\]]*\]\s*)?\{)", lambda m: to.ljust(len(name)), text)
    return text


_XR_RE = re.compile(r"\\externaldocument\s*((?:\[[^\[\]]*\]\s*)*)\{([^{}]+)\}")


def imported_labels(docs: list) -> list:
    r"""docs: [(file stem, text without comments)]. For each document, {name used there: label} of the labels that it
    imports from the others with the xr package: after \externaldocument[S-]{supplement}, \ref{S-a} means the label a of
    supplement.tex. A label that the document defines as well stays as it is written."""
    own, out = [{m.group(1).strip() for m in LABEL_RE.finditer(text)} for _stem, text in docs], []
    for k, (_stem, text) in enumerate(docs):
        out.append({})
        for m in _XR_RE.finditer(text):
            prefix = (re.findall(r"\[([^\[\]]*)\]", m.group(1)) or [""])[0].strip()
            for j, (stem, _text) in enumerate(docs):
                if j != k and re.split(r"[/\\]", m.group(2).strip())[-1] in (stem, stem + ".tex"):
                    out[k].update({prefix + lab: lab for lab in own[j] - own[k]})
    return out


def rename_refs(text: str, names: dict) -> str:
    r"""The text with each reference to a name in `names` written as the label it means (see imported_labels). Offsets
    stay: a label is never longer than its imported name, and blanks fill the rest."""
    def plain(m):
        key = m.group(0).strip()
        return m.group(0).replace(key, names[key].ljust(len(key))) if key in names else m.group(0)
    out, last = [], 0
    for a, b in sorted({(a, b) for a, b, lab in iter_refs(text) if lab in names}) if names else ():
        out += [text[last:a], re.sub(r"[^{},\[\]]+", plain, text[a:b])]
        last = b
    return "".join(out) + text[last:]


# ---------------------------------------------------------------- theorem declarations
_FONT_CS = (r"textbf|textit|textsl|textsc|textrm|textsf|texttt|textup|textmd|textnormal|text|emph|uline|underline|"
            r"bfseries|mdseries|itshape|slshape|scshape|upshape|rmfamily|sffamily|normalfont|bf|it|sl|sc|em|rm|sf|"
            r"boldmath|noindent|protect|large|Large|LARGE|small|normalsize|centering|MakeUppercase|uppercase")
_FONT_RE = re.compile(r"\\(?:" + _FONT_CS + r")(?![A-Za-z@])\s*")
_DECL_RE = re.compile(
    r"\\(newtheorem|renewtheorem|spnewtheorem|newmdtheoremenv|newshadetheorem|newframedtheorem|newtheoremrep|"
    r"newaliastheorem|newtcbtheorem|declaretheorem|newproof)(\*?)(?![A-Za-z@])")
_ENVDEF_RE = re.compile(
    r"\\(?:(?:re)?newenvironment|(?:New|Renew|Provide|Declare)DocumentEnvironment)\*?(?![A-Za-z@])")
_BEGIN_RE = re.compile(r"\\begin\s*\{\s*([^{}\n]+?)\s*\}")
PLURALS = {"corollaries": "corollary", "hypotheses": "hypothesis", "lemmata": "lemma", "properties": "property"}


class Declaration(NamedTuple):
    name: str                # environment name as declared (a trailing * is kept)
    title: Optional[str]     # printed title, None when the declaration gives none
    bases: tuple             # environments it is built on: an alias's original, or what a wrapper begins
    command: str
    starred: bool
    start: int
    end: int


def title_words(title: Optional[str]) -> list:
    r"""Lower-case words of a declared title, font commands dropped. "\protect\theoremname" (LyX) and
    "\theoremnumber" count as "theorem"."""
    t = _FONT_RE.sub(" ", title or "")
    t = re.sub(r"\\([A-Za-z]+?)(?:name|number|title)(?![A-Za-z@])", r" \1 ", t)
    t = re.sub(r"\\[A-Za-z@]+|\\.", " ", t)
    return re.findall(r"[a-z]+", t.lower())


def declarations(text: str) -> list:
    """Every theorem-like (or proof-like) environment the text declares, in source order."""
    out = []
    for m in _DECL_RE.finditer(text):
        cmd, star, i = m.group(1), bool(m.group(2)), m.end()
        opts, i = group(text, i, "[") if cmd in ("declaretheorem", "newmdtheoremenv", "newtcbtheorem") else (None, i)
        names, i = group(text, i)
        if names is None or "#" in names or not names.strip():
            continue                                    # the body of a macro, or not a declaration
        title, bases = None, ()
        if cmd == "declaretheorem":
            late, i = group(text, i, "[")
            title = option(opts, "name", "title", "heading") or option(late, "name", "title", "heading")
            star = star or (option(late, "numbered") or option(opts, "numbered")) in ("no", "false")
        elif cmd == "newaliastheorem":
            orig, i = group(text, i)
            bases = (orig.strip(),) if orig else ()
        else:
            _counter, i = group(text, i, "[")
            title, i = group(text, i)
            _within, i = group(text, i, "[")
        for name in (n.strip() for n in names.split(",")):
            if name:
                out.append(Declaration(name, title, bases, cmd, star, m.start(), i))
                if cmd == "newtheoremrep":
                    out.append(Declaration(name + "rep", title, bases, cmd, star, m.start(), i))
    for m in _ENVDEF_RE.finditer(text):
        name, i = group(text, m.end())
        if name is None or "#" in name or not name.strip():
            continue
        while True:                                     # [nargs][default] or {argument specification}
            _o, j = group(text, i, "[")
            if j == i:
                break
            i = j
        if "Document" in m.group(0):
            _spec, i = group(text, i)
        begin, i = group(text, i)
        _end_code, i = group(text, i)
        if begin is not None:
            bases = tuple(b.strip() for b in _BEGIN_RE.findall(begin) if "#" not in b)
            out.append(Declaration(name.strip(), None, bases, "newenvironment", False, m.start(), i))
    return sorted(out, key=lambda d: (d.start, d.name))


def unnumbered(decls: list) -> dict:
    """{environment name: declared title} of the environments that print no number: \\newtheorem*, numbered=no, and
    wrappers of these. A name that is declared twice counts as numbered unless both declarations agree."""
    by_name: dict = {}
    for d in decls:
        by_name.setdefault(d.name, []).append(d)
    out: dict = {}
    for _ in range(3):                                  # a wrapper follows the environments it begins
        for name, ds in by_name.items():
            built = [[b for b in d.bases if b in by_name] for d in ds]
            if all(d.starred or (bs and all(b in out for b in bs)) for d, bs in zip(ds, built)):
                out[name] = next((d.title for d in ds if d.title), None) or next(
                    (out[b] for bs in built for b in bs if out.get(b)), None)
    return out


def resolve_kind(title: Optional[str], name: str, aliases: dict, prefixes=(), remainder: Optional[str] = None
                 ) -> Optional[str]:
    """Canonical kind of an environment: the first title word that names a kind, else the environment
    name itself, else a known prefix followed by a short remainder ("thmA", "lemmaapp")."""
    for w in title_words(title):
        w = PLURALS.get(w, w)
        if w in aliases:
            return aliases[w]
        if w.endswith("s") and w[:-1] in aliases:
            return aliases[w[:-1]]
    base = name.rstrip("*").strip()
    if base.lower() in aliases:
        return aliases[base.lower()]
    for pre in sorted(prefixes, key=len, reverse=True):
        if remainder and base.lower().startswith(pre) and re.match(remainder, base[len(pre):]):
            return aliases.get(pre)
    return None


# A declared environment whose title names no known kind but which states no result. Any other
# unknown title ("Observation", "Satz") may hold a claim, so its uses must not disappear silently.
NOT_A_RESULT = {"proof", "sketch", "remark", "remarks", "example", "examples", "notation", "notations", "note", "notes",
                "comment", "comments", "question", "questions", "problem", "problems", "exercise", "algorithm",
                "procedure", "protocol", "scheme", "method", "methods", "framework", "game", "rule", "trick", "step",
                "steps", "case", "cases", "setting", "settings", "setup", "model", "models", "scenario", "design",
                "acknowledgement", "acknowledgements", "acknowledgment", "acknowledgments", "summary", "keywords", "abstract", "discussion", "warning", "solution", "construction",
                "convention", "experiment", "simulation", "study", "data", "dataset", "table", "figure", "box", "goal",
                "goals", "objective", "aim", "recommendation", "guideline", "rem", "ex", "exa", "rmk"}


def states_no_result(title: Optional[str], name: str) -> bool:
    words = title_words(title) or re.findall(r"[a-z]+", name.lower())
    return any(w in NOT_A_RESULT for w in words)


def theorem_kinds(decls: list, aliases: dict, prefixes=(), remainder: Optional[str] = None,
                  known: Optional[dict] = None) -> tuple:
    """({environment name: kind}, [declarations whose kind is unknown]). A wrapper takes the kind of the
    innermost theorem environment it begins, an alias that of its original; `known` holds the kinds found
    in other files. Environments that print proofs are left out."""
    kinds, unknown = dict(known or {}), []

    def look(name):
        return kinds.get(name) or kinds.get(name.rstrip("*")) or resolve_kind(None, name, aliases, prefixes, remainder)
    for d in decls:
        if d.command in ("newproof", "newenvironment", "newaliastheorem") or "proof" in title_words(d.title):
            continue
        k = resolve_kind(d.title, d.name, aliases, prefixes, remainder)
        if k:
            kinds[d.name] = k
        else:
            unknown.append(d)
    for d in decls:
        if d.bases and d.command in ("newenvironment", "newaliastheorem"):
            k = next((x for x in map(look, reversed(d.bases)) if x), None)
            if k:
                kinds[d.name] = k
            elif d.command == "newaliastheorem":
                unknown.append(d)
    return kinds, unknown


# ---------------------------------------------------------------- definitions
_ANY_CS_RE = re.compile(r"\\(?:[A-Za-z@]+|.)", re.S)
_MACRO_START = re.compile(
    r"\\(?:(?:re|provide)?newcommand\*?|DeclareMathOperator\*?|DeclareRobustCommand\*?|"
    r"(?:New|Renew|Provide|Declare)DocumentCommand|(?:g|e|x)?def|let|renewtheorem\*?|newtheorem\*?|"
    r"declaretheorem|(?:re)?newenvironment\*?|(?:New|Renew|Provide|Declare)DocumentEnvironment|"
    r"DeclarePairedDelimiterX?\*?|newif)(?![A-Za-z@])")
ENV_DEFS = ("newenvironment", "renewenvironment", "NewDocumentEnvironment", "RenewDocumentEnvironment",
             "ProvideDocumentEnvironment", "DeclareDocumentEnvironment")


def group_end(s, i, op="{", cl="}"):
    """If s[i] == op return the index just past the matching close (escapes respected), else None."""
    if i >= len(s) or s[i] != op:
        return None
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == op:
            depth += 1
        elif c == cl:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return None


def _cs_at(s, i):
    if i < len(s) and s[i] == "\\":
        m = _ANY_CS_RE.match(s, i)
        return m.group(0), m.end()
    return None, i


def _consume_groups(s, j, want):
    """Consume `want` brace groups, skipping any [..] optionals. Returns (end or None)."""
    j, got, end = skip_ws(s, j), 0, None
    while got < want:
        g = group_end(s, j, "[", "]")
        if g:
            j = skip_ws(s, g)
            continue
        g = group_end(s, j)
        if not g:
            return None
        got += 1
        end = g
        j = skip_ws(s, g)
    return end


def find_macro_defs(masked):
    """Definitions of macros/environments/operators/theorem environments in comment-masked text.

    Returns [{name, kind, start, end, text}]; name is `\\cs` or `env:NAME`. A definition that cannot be parsed is
    left out (its text then stays in the preamble residue, which is fingerprinted conservatively).
    """
    out, pos = [], 0
    while True:
        m = _MACRO_START.search(masked, pos)
        if not m:
            break
        base = m.group(0).lstrip("\\").rstrip("*")
        i = skip_ws(masked, m.end())
        name, end = None, None
        if base in ("def", "gdef", "edef", "xdef"):
            name, j = _cs_at(masked, i)
            if name:
                k = masked.find("{", j)
                end = group_end(masked, k) if k >= 0 else None
        elif base == "let":
            name, j = _cs_at(masked, i)
            if name:
                j = skip_ws(masked, j)
                if j < len(masked) and masked[j] == "=":
                    j += 1
                j = skip_ws(masked, j)
                tok, e = _cs_at(masked, j)
                end = e if tok else min(len(masked), j + 1)
        elif base == "newif":
            name, end = _cs_at(masked, i)
        elif base in ("newtheorem", "renewtheorem"):
            e = group_end(masked, i)
            if e:
                name, end = "env:" + masked[i + 1:e - 1].strip(), e
                j = skip_ws(masked, e)
                for _ in range(3):
                    for op, cl in (("[", "]"), ("{", "}")):
                        g = group_end(masked, j, op, cl)
                        if g:
                            end = g
                            j = skip_ws(masked, g)
        elif base == "declaretheorem":
            j = i
            g = group_end(masked, j, "[", "]")
            if g:
                j = skip_ws(masked, g)
            e = group_end(masked, j)
            if e:
                name, end = "env:" + masked[j + 1:e - 1].strip(), e
        elif base in ENV_DEFS:
            e = group_end(masked, i)
            if e:
                name = "env:" + masked[i + 1:e - 1].strip()
                end = _consume_groups(masked, e, 2)
        else:  # newcommand family, DeclareMathOperator, DeclarePairedDelimiter, *DocumentCommand
            e = group_end(masked, i)
            if e and masked[i + 1:i + 2] == "\\":
                name, j = masked[i + 1:e - 1].strip(), e
            else:
                name, j = _cs_at(masked, i)
            if name:
                want = 2 if (base.startswith("DeclarePairedDelimiter") or "DocumentCommand" in base) else 1
                end = _consume_groups(masked, j, want)
        if name and end:
            out.append({"name": name, "kind": base, "start": m.start(), "end": end, "text": masked[m.start():end]})
            pos = end
        else:
            pos = m.end()
    return out


_THM_DEFS = ("newtheorem", "renewtheorem", "declaretheorem", "newif", "let") + ENV_DEFS


def theorem_macros(text: str, is_theorem) -> tuple:
    r"""Commands whose body begins a theorem environment: ({name: environment} of those that hide it,
    [definitions] of those that store one complete statement). \newcommand{\bthm}{\begin{theorem}} hides
    every theorem written with it; a stored statement can be read where it is defined."""
    hidden, stored = {}, []
    for d in find_macro_defs(text):
        if d["kind"] in _THM_DEFS:
            continue
        begun = [n for n in _BEGIN_RE.findall(d["text"]) if is_theorem(n) or n in RESTATABLE]
        if not begun:
            continue
        ended = re.findall(r"\\end\s*\{\s*([^{}\n]+?)\s*\}", d["text"])
        if "#" in d["text"] or any(n not in ended for n in begun):
            hidden[d["name"]] = begun[0]
        else:
            stored.append(d)
    return hidden, stored


def document_text(text: str, is_theorem) -> str:
    """The text with the definitions of macros and environments blanked (offsets kept): an environment inside
    a definition is not one of the paper's. Stored statements stay."""
    keep = {d["start"] for d in theorem_macros(text, is_theorem)[1]}
    return blank_spans(text, [(d["start"], d["end"]) for d in find_macro_defs(text) if d["start"] not in keep])


# ---------------------------------------------------------------- restatable
RESTATABLE = ("restatable", "restatable*")


class Restatable(NamedTuple):
    env: str                 # the theorem environment it wraps
    title: Optional[str]
    macro: str               # \macro* prints the statement again
    body_start: int


def restatable_args(text: str, i: int, hi: Optional[int] = None) -> Optional[Restatable]:
    r"""The arguments after \begin{restatable}: [title]{environment}{macro}. None when they are not there."""
    title, i = group(text, i, "[", hi)
    env, i = group(text, i, "{", hi)
    macro, j = group(text, i, "{", hi)
    if env is None or macro is None or not re.fullmatch(r"\s*[A-Za-z@]+\*?\s*", env):
        return None
    return Restatable(env.strip(), title, macro.strip(), j)


def expand_restatable(text: str) -> str:
    r"""The text with each restatable wrapper written as the environment it wraps (offsets change)."""
    out, pos = [], 0
    for m in re.finditer(r"\\begin\s*\{(restatable\*?)\}", text):
        r = restatable_args(text, m.end())
        if m.start() < pos or r is None:
            continue
        end = re.compile(r"\\end\s*\{" + re.escape(m.group(1)) + r"\}").search(text, r.body_start)
        if end is None:
            continue
        head = "\\begin{%s}%s" % (r.env, "[%s]" % r.title if r.title is not None else "")
        out += [text[pos:m.start()], head, text[r.body_start:end.start()], "\\end{%s}" % r.env]
        pos = end.end()
    return "".join(out) + text[pos:]


# ---------------------------------------------------------------- proof environments and titles
PROOF_ENVS = {"proof", "Proof", "pf", "prf", "pfof", "proofof", "Proofof", "ProofOf", "myproof", "appendixproof",
              "inlineproof", "nestedproof", "proofappendix"}
# Environments whose first argument is the title: \begin{proofof}{Theorem \ref{a}}.
TITLE_ARG_ENVS = {"proofof", "Proofof", "ProofOf", "pfof"}


def proof_environments(decls: list) -> dict:
    r"""Name -> default title (or None) of the environments that hold proofs: the usual names, a
    \newproof, and a declared environment whose name or printed title says "proof" (sketches left out)."""
    out = {n: None for n in PROOF_ENVS}
    for d in decls:
        base = d.name.rstrip("*")
        words = title_words(d.title)
        if d.command == "newproof":
            out[base] = d.title if len(words) > 1 else None
        elif "sketch" in base.lower() or "sketch" in words:
            out.pop(base, None)
        elif "proof" in words or "proof" in base.lower() or any(b.rstrip("*") in PROOF_ENVS for b in d.bases):
            out[base] = None
    return out


def proof_head(text: str, name: str, i: int, hi: int, default: Optional[str] = None) -> tuple:
    r"""(title or None, start of the body) of a proof environment whose \begin{name} ends at i. The title is the
    optional argument, or a first argument that names a result: \begin{proofof}{Theorem 1}."""
    title, j = group(text, i, "[", hi)
    if title is not None:
        return title, j
    arg, j = group(text, i, "{", hi)
    if arg is not None and len(arg) < 300:
        t = proof_title(arg)
        if name.rstrip("*") in TITLE_ARG_ENVS or t.labels or t.printed:
            return arg, j
    return default, i


SKETCH_TITLE_RE = re.compile(r"(?i)\b(?:sketch(?:ed)?|outline|heuristics?)\b|\bproof\s+idea\b"
                             r"|\bidea\s+of\s+(?:the\s+)?proof\b")
KIND_WORDS = {
    "theorem": r"Theorems?|Thms?\b\.?", "lemma": r"Lemmas?|Lemmata|Lems?\b\.?",
    "proposition": r"Propositions?|Props?\b\.?", "corollary": r"Corollar(?:y|ies)|Cors?\b\.?",
    "claim": r"Claims?", "conjecture": r"Conjectures?", "fact": r"Facts?", "property": r"Propert(?:y|ies)",
    "remark": r"Remarks?", "definition": r"Definitions?", "assumption": r"Assumptions?", "condition": r"Conditions?",
    "example": r"Examples?", "hypothesis": r"Hypothes[ie]s"}
NUMBER = r"(?:[A-Z]{1,3}[.\-]?)?\d+(?:\.\d+)*"
MAIN_PAPER = r"(?:of|in|from)\s+(?:the|our)\s+(?:main\s+|original\s+)?(?:paper|text|article|manuscript|body)\b"
_LEAD_RE = re.compile(
    r"[\W\d_]*(?:(?:[A-Z]|[IVX]+)(?:[.\-]\d+)*(?:[.:)]\s*|\s+))?(?:(?:the|a|an|our|detailed|full|complete|formal|technical|omitted|missing|"
    r"deferred|remaining|rigorous|short|direct|alternative|additional|supplementary|extended|elementary|brief)\s+)*"
    r"(?:(?:sketch(?:es)?|outlines?|ideas?)\s+(?:of|for)\s+(?:(?:the|our)\s+)*)?"
    r"proofs?\b(?:\s*\(?\s*(?:sketch(?:es)?|outlines?|ideas?)\b\s*\)?)?", re.I)
_CONSUMER_RE = re.compile(r"(?i)\b(?:used|needed|required|applied|invoked)\s+(?:in|for|by|to)\b[^.;]*$")
_ITEM_RES = (
    ("ref", re.compile("\x01(\\d+)\x02")),
    ("main", re.compile(MAIN_PAPER, re.I)),
    ("kind", re.compile(r"(?:" + "|".join("(?P<%s>%s)" % kv for kv in KIND_WORDS.items()) + r")(?![A-Za-z])", re.I)),
    ("number", re.compile(r"(" + NUMBER + r")(?:\s*\((?:[ivx]+|[a-z]|\d)\))*(?![\w])")),
    ("part", re.compile(r"\((?:[ivx]+|[a-z]|\d+)\)", re.I)),
    ("skip", re.compile(r"(?:the|our|its|main|first|second|third|last|final|parts?|items?|statements?|points?|cases?|"
                        r"equations?|inequalit(?:y|ies)|bounds?|displays?|both|all|remaining|general|generalized|"
                        r"results?|of|in|and|or|to|through|as\s+well(?:\s+as)?|plus|also)(?![A-Za-z])", re.I)),
    ("sep", re.compile(r"[\s,;&)\[\]./:]+|\((?!(?:[ivx]+|[a-z]|\d+)\))|--*|[\u2013\u2014]")),
)


class ProofTitle(NamedTuple):
    labels: tuple            # labels of the results it names, in order
    printed: tuple           # (kind, printed number) of the results it names by number
    main_paper: bool         # "of the main paper"
    sketch: bool
    other_labels: tuple      # labels it cites without naming them as what is proved
    text: str                # the title as plain text
    uses: tuple = ()         # labels cited beside the target ("using Lemma 2"), the target itself among them
    uses_typed: tuple = ()   # (kind, number, of the main paper) of the results cited there by number


def plain_title(title: str) -> tuple:
    """(text, references): formatting dropped, each reference command replaced by \\x01<n>\\x02."""
    refs: list = []
    t = title
    while True:                                         # \texorpdfstring{printed}{bookmark} -> printed
        m = re.search(r"\\texorpdfstring(?![A-Za-z@])", t)
        if not m:
            break
        a, j = group(t, m.end())
        _b, k = group(t, j)
        t = t[:m.start()] + (a or "") + t[k if a is not None else m.end():]
    t = re.sub(r"\\label\s*\{[^{}]*\}", " ", t)
    cited: dict = {}
    for a, b, lab in iter_refs(t):
        cited.setdefault((a, b), []).append(lab)
    for n, (a, b) in reversed(list(enumerate(cited))):
        t = t[:a] + "\x01%d\x02" % n + t[b:]
    refs = list(cited.values())
    t = re.sub(r"\\[Pp]roofname(?![A-Za-z@])", "Proof ", t)
    t = re.sub(r"\\[Tt]heoremname(?![A-Za-z@])", "Theorem ", t)
    t = _FONT_RE.sub(" ", t)
    t = re.sub(r"\\&", "&", t)
    t = re.sub(r"~|\\[,;:! /]|\\(?:thinspace|enspace|quad|qquad|nobreakspace|xspace)(?![A-Za-z@])", " ", t)
    return re.sub(r"\s+", " ", re.sub(r"[{}$]", "", t)).strip(), refs


_AGAIN = r"(?:restate(?:d|ments?)|repeat(?:ed)?|recall(?:ed)?)"
_NAMES_ONE_RE = re.compile(
    r"\W*(?:" + _AGAIN + r"\W+(?:of\W+)?)?(?:the\s+)?(?:" + "|".join(KIND_WORDS.values()) + r")\s*(?:\\ref\{[^{}]*\}|"
    + NUMBER + r")(?:\W+" + MAIN_PAPER + r")?(?:\W+" + _AGAIN + r")?\W*", re.I)


def names_one_result(t: "ProofTitle") -> bool:
    """Is the title nothing but the name of one result ("Theorem 4 of the main text", "Theorem 1, restated")?"""
    return bool(_NAMES_ONE_RE.fullmatch(t.text)) and len(t.labels + t.printed + t.other_labels) == 1


# ---------------------------------------------------------------- a proof without an argument
_QED_RE = re.compile(
    r"\\(?:[hv]space\*?|label|begin|end)\s*\{[^{}]*\}|\\rule\s*\{[^{}]*\}\s*\{[^{}]*\}|"
    r"\\(?:qed(?:here|symbol)?|hfill|fill|eop|[hH]almos|BlackBox|openbox|Box|square|blacksquare|ensuremath|par|"
    r"noindent|indent|smallskip|medskip|bigskip|clearpage|newpage|centering|leavevmode)(?![A-Za-z@])|\bQ\.\s?E\.\s?D\.?")
_SOURCE = "\x03"                             # stands for a \cite command
_PLACE = (r"(?:(?:the|our|an?)\s+)?(?:(?:online|web|electronic|accompanying|technical|separate)\s+)*(?:supplement(?:ary|al)?"
          r"(?:\s+(?:materials?|documents?|files?|information|notes?|appendi(?:x|ces)|texts?))?|appendi(?:x|ces)|"
          r"sections?|subsections?|main\s+(?:text|paper|article)|end\s+of\s+(?:the|this)\s+\w+|\x04)")
_PLACES = _PLACE + r"(?:[\s,]*(?:(?:and|of|in|to)\s+)*(?:" + _PLACE + r"|[\x04\x05]|[A-Z]?\d*(?:\.\d+)*(?![\w])))*"
_OF = (r"(?:\s+of\s+(?:(?!\b(?:is|are|was|were|be|been|follows?|uses?|rel(?:y|ies)|rests?|proceeds?|goes|consists?|needs?|"
       r"requires?|has|have|by|because|since|as|if|when|works?|applies|holds?)\b)[^.;]){1,80}?)?")     # no verb: a name
_THE_PROOF = (r"(?:(?:the|its|this|our|all|full|detailed|complete|formal|technical|entire|rigorous|remaining)\s+)*"
              r"(?:proofs?|details?|arguments?|derivations?|calculations?)" + _OF)
_PUT_OFF = (r"(?:omitted|deferred|postponed|relegated|delayed|moved|given|found|provided|presented|contained|included|"
            r"available|collected|stated|placed|skipped|missing|left(?:\s+out)?)")
_BRIEF = (r"(?:(?:for|due\s+to|because\s+of|owing\s+to|given|in\s+view\s+of|in\s+the\s+interests?\s+of|for\s+(?:the\s+sake|"
          r"reasons?|lack|want)\s+of)\s+(?:(?:the|our|lack\s+of|limited)\s+)*(?:space|length|page|brevity|concision|conciseness|"
          r"simplicity)(?:\s+(?:reasons?|limits?|limitations?|constraints?|restrictions?|considerations?|requirements?))?|"
          r"(?:in\s+order\s+)?to\s+(?:(?:save|conserve|spare|preserve|limit|reduce|shorten|keep|control|economi[sz]e)\s+(?:(?:on|the|our|"
          r"this|some|page)\s+)*(?:space|length|pages?|paper|article|manuscript|text|exposition|presentation|appendix|supplement)"
          r"(?:\s+of\s+(?:the|this|our)\s+\w+)?(?:\s+(?:short|brief|concise|compact|readable|manageable|reasonable|focused|within\s+"
          r"(?:the\s+)?(?:page\s+|space\s+)?limits?))?|avoid\s+(?:repetitions?|redundancy|duplication|repeating\s+(?:the|this|similar|"
          r"these)\s+\w+))|(?:as|since|because)\s+space\s+is\s+(?:limited|short))")
_WHY = (r"(?:\s+(?:here|below|later|elsewhere|" + _BRIEF + r"|(?:to|for)\s+(?:the\s+)?(?:\w+\s+)?readers?|"
        r"as\s+an?\s+(?:\w+\s+)?exercise|from\s+the\s+authors?|(?:up)?on\s+(?:\w+\s+)?request|(?:in|to|into|at|until|from)\s+(?:" + _PLACES
        + r"|" + _SOURCE + r")))*")
_RESULT = (r"(?:the\s+)?(?:" + "|".join(KIND_WORDS.values()) + r"|\x05)\s*(?:[\x04\x05]|" + NUMBER + r")?(?:\s*(?:,|and|to|--?)\s*(?:"
           r"(?:the\s+)?(?:" + "|".join(KIND_WORDS.values()) + r")\s*)?(?:[\x04\x05]|" + NUMBER + r"))*")
_NO_ARGUMENT_RE = re.compile(
    r"(?:" + _BRIEF + r"\s*,?\s+)?(?:(?:(?:in\s+)?this\s+(?:sub)?(?:section|appendix),?\s+)?(?:we\s+)?(?:(?:now|first|next|then|here)\s+)?(?:prove|proves|"
    r"establish|show|contains?|collects?|gives?|presents?|provides?)\s+(?:" + _THE_PROOF + r"|" + _RESULT + r")" + _WHY + r"|"
    r"(?:(?:" + _THE_PROOF + r"\s+)?(?:(?:is|are|can\s+be|will\s+be|(?:has|have)\s+been)\s+)?(?:(?:therefore|thus|hence|"
    r"also|again)\s+)?" + _PUT_OFF + _WHY +
    r"|we\s+(?:omit|defer|postpone|relegate|give|provide|present|leave|skip)\s+" + _THE_PROOF + _WHY +
    r"|(?:please\s+)?(?:see|cf\.?|refer\s+to)\s+(?:" + _PLACES + r"|" + _SOURCE + r")(?:\s+for\s+(?:a\s+)?" + _THE_PROOF + r")?"
    r"|(?:" + _THE_PROOF + r"\s+)?(?:in|to)\s+" + _PLACES +
    r"|" + _THE_PROOF + r"\s+(?:(?:is|are)\s+)?(?:(?:as\s+)?follows?|below|next|here)|(?:(?:see|as)\s+)?(?:below|above|here|later)"
    r"|(?:we\s+)?(?:(?:now|first|next|then|here)\s+)?(?:prove|show|establish)\s+(?:it|them|this|these|both|each)(?:\s+(?:claims?|"
    r"results?|statements?|parts?))?(?:\s+(?:below|here|next|now|in\s+turn|in\s+order|separately))*"
    r"|" + _SOURCE + r"|(?:the\s+)?(?:proofs?|details?)" + _OF + r"|to\s*do|tbd|tba|to\s+be\s+(?:added|written|completed|filled\s+in|done|"
    r"included)|n/?a|none|\[[^\[\]]*\]|))", re.I)


# An \input that is still there names a file that was not found (the others are read in place); a \todo is a note.
_MISSING_RE = re.compile(r"\\(?:input|include|subfile|subfileinclude)(?![A-Za-z@])\s*(?:\{[^{}]*\}|[^\s{}\\]+)|"
                         r"\\(?:sub)?import\*?\s*\{[^{}]*\}\s*\{[^{}]*\}|\\todo\s*(?:\[[^\]]*\]\s*)?\{(?:[^{}]|\{[^{}]*\})*\}")


def no_argument(text: str) -> bool:
    r"""Does this stretch of a source (comments blanked) hold no argument at all: nothing but spacing and end-of-proof
    marks, or only words that put the proof off ("Proof omitted.", "TODO", "See Appendix B")? A sentence that gives a
    reason ("similar to Theorem 1 and omitted"), or any formula, is an argument, good or bad."""
    t = re.sub(r"\\[A-Za-z]*cite[A-Za-z]*\*?\s*(?:\[[^\]]*\]\s*)*\{[^{}]*\}", " " + _SOURCE + " ", text)
    t = _MISSING_RE.sub(" ", t)
    t = re.sub(r"\\(?:ldots|dots)(?![A-Za-z@])|\\\\", " ", _QED_RE.sub(" ", t))
    t, refs = plain_title(t)
    for n, labs in enumerate(refs):             # "See \cref{app:proofs}" points at a place, "See \cref{thm:a}" at a result
        place = all(re.match(r"(?i)(?:sub)*(?:sec|app|supp?)", x) for x in labs)
        t = t.replace("\x01%d\x02" % n, "\x04" if place else "\x05")
    parts = re.split(r"(?<=[^\d\s])[.;!?](?=\s|$)|(?<=\d)[.;!?](?=\s+[A-Z]|\s*$)", t)
    return all(_NO_ARGUMENT_RE.fullmatch(re.sub(r"\.{2,}", " ", p).strip(" \t\n,:.()\u2026\u220e\u25a0\u25a1")) for p in parts)


# ---------------------------------------------------------------- numbers typed by hand, statements printed twice
_JOIN = r"(?:[\s~]*(?:,|and|or|&|--?|\u2013|to|through)[\s~]*)+"
_PART = r"(?:\s*\((?:[ivx]+|[a-z]|\d)\))*"
_TYPED_RE = re.compile(
    r"(?<![A-Za-z\\])(?!(?<=\bin\s)fact\b)(?i:" + "|".join("(?P<%s>%s)" % kv for kv in KIND_WORDS.items()) +
    r")(?:~|\\[ ,;]|\s)+(?P<numbers>" + NUMBER + r"(?!\w)" + _PART + r"(?:" + _JOIN + NUMBER + r"(?!\w)" + _PART + r")*)")
_ELSEWHERE_RE = re.compile(
    r"[\s~,]*(?:(?:of|in|from|by)[\s~]+)?(?:\\[A-Za-z]*cite|there(?:in)?\b|ibid)|[\s~,]*(?:of|in|from|by)[\s~]+(?:\\[A-Za-z]+\s*(?:"
    r"\{[a-z]*\}\s*)?\{)?(?!(?:The|This|Our|"
    r"Section|Appendix|Supplement\w*|Chapter|Assumptions?|Conditions?|" + "|".join(KIND_WORDS.values()) + r")\b)[A-Z][a-z]")
_NAMED_SOURCE_RE = re.compile(r"\\[A-Za-z]*cite[A-Za-z]*\*?\s*(?:\[[^\]]*\]\s*)*(?:\[[^\]]*|\{[^{}]*\}[\s,:~(]*(?:['\u2019]s\s*)?)$"
                              r"|['\u2019]s?\s+$|\b(?:1[89]|20)\d\d[a-z]?\)?[,;:\s]+$")


def typed_refs(text: str, lo: int = 0, hi: Optional[int] = None) -> list:
    """[(start, end, kind, number, "of the main paper")] of the results cited by a number typed in by hand ("by
    Theorem 2", "Lemmas S.1-S.3"). A result of another source ("Theorem 2 of Billingsley") is left out."""
    out, hi = [], len(text) if hi is None else hi
    for m in _TYPED_RE.finditer(text, lo, hi):
        if _ELSEWHERE_RE.match(text, m.end(), hi) or _NAMED_SOURCE_RE.search(text[max(lo, m.start() - 200):m.start()]):
            continue
        main = bool(re.match(r"[\s~,(]*" + MAIN_PAPER, text[m.end():m.end() + 60], re.I))
        kind, nums, last = m.lastgroup if m.lastgroup != "numbers" else None, [], None
        kind = kind or next(k for k in KIND_WORDS if m.group(k))
        for part in re.finditer(r"(?P<dash>--?|\u2013|\bto\b|\bthrough\b)?[\s~]*(?<![\w(.])(?P<n>" + NUMBER + r")(?![\w])",
                                re.sub(_PART + r"(?=\W|$)", "", m.group("numbers")) if "(" in m.group("numbers")
                                else m.group("numbers")):
            nums += _range(last, part.group("n")) if part.group("dash") and last else []
            last = part.group("n")
            nums.append(last)
        out += [(m.start(), m.end(), kind, n, main) for n in nums]
    return out


_KIND_BEFORE_RE = re.compile(r"(?<![A-Za-z\\])(?:" + "|".join(KIND_WORDS.values()) + r"|Equations?|Eqs?\b\.?|Sections?|Secs?\b\.?|"
                             r"Appendi(?:x|ces)|Displays?)(?:~|\\[ ,;]|\s)*(?=\(?\s*\x05)", re.I)
_DISPLAY_ENVS = {"equation", "align", "alignat", "flalign", "gather", "multline", "eqnarray", "displaymath", "math"}
_LAYOUT_ENVS = {"split", "aligned", "gathered", "alignedat", "subequations", "enumerate", "itemize", "description", "center",
                "flushleft", "flushright", "quote"}
_KEY_RE = re.compile(
    r"(?P<ref>\x05[^\x06]*\x06)|(?P<math>\$\$?|\\[()\[\]])|\\(?P<env>begin|end)\s*\{\s*(?P<name>[^{}]*?)\s*\}|"
    r"(?P<layout>\\(?:label|tag\*?|vspace\*?|hspace\*?)\s*\{[^{}]*\}|\\(?:notag|nonumber|left|right|[bB]igg?[lrm]?|displaystyle|"
    r"textstyle|limits|quad|qquad|thinspace|allowbreak|break|newline|linebreak|smallskip|medskip|bigskip|par)(?![A-Za-z@])|"
    r"\\[,;:! /]|~)|(?P<font>\\(?:" + _FONT_CS + r")(?![A-Za-z@]))|(?P<token>\\[A-Za-z@]+|\\.|[A-Za-z]+|\d+|\S)", re.S)


# The condition in a title. What it rests on belongs to it ("under Assumption 1", "under the conditions of Theorem 2"), and
# the words that say which result is printed again end it (", Theorem 1 restated", "(\cref{a}, continued)").
_TITLE_KINDS = "(?:" + "|".join(KIND_WORDS.values()) + ")"
_TITLE_CITED = r"(?:\\[A-Za-z]*ref(?![A-Za-z@])\*?\s*\{[^{}]*\}|" + NUMBER + ")"
_PRINTED_AGAIN = r"(?:re-?stat|repeat|continu|cont\b)"
_TITLE_CONDITION_RE = re.compile(
    r"(?is)\b(?:under|assuming|when|if|given|provided|without)\b(?:[\s~]+(?:" + _TITLE_KINDS + r"[\s~(]*)?" + _TITLE_CITED + r")?"
    r"(?:\b(?:of|in|from|by|as|with|and|or|to)[\s~]+(?:the\s+)?(?:" + _TITLE_KINDS + r"[\s~(]*)?" + _TITLE_CITED +
    "|(?:" + "|".join(KIND_WORDS[k] for k in ("assumption", "condition", "hypothesis", "property", "definition")) + r")[\s~(]*" + _TITLE_CITED +
    r"|(?![\s~]*(?:[,:(\[\u2013\u2014-]+\s*(?:the\s+)?" + _TITLE_KINDS + r"|\(\s*\\[A-Za-z]*ref(?![A-Za-z@])|,?\s*" + _PRINTED_AGAIN +
    r"|[,:]?\s*(?:" + _TITLE_KINDS + r"[\s~(]*)?" + _TITLE_CITED + r"[\s~,)]*\(?\s*" + _PRINTED_AGAIN + r"))[^;])*")
# the words of a title, to write them in lower case: formulas and labels keep their letters
_TITLE_WORD_RE = re.compile(r"(?s)\$[^$]*\$|\\\(.*?\\\)|\\[A-Za-z]*ref\*?\s*\{[^{}]*\}|\\[A-Za-z@]+|([A-Za-z]+)")


def statement_key(text: str) -> tuple:
    r"""The words and symbols of a statement, without what may differ when it is printed a second time: its title,
    labels, line breaks, spacing and text fonts, and \cref{a} for Theorem~\ref{a}. A formula keeps its arguments, its
    grouping and its punctuation, and a reference its label: f(1) is not f(2), x^{2+1} not x^2+1. A condition that the
    title states ("[Under $H_0$]") stands first, as one item (see difference)."""
    text, under = active_source(expand_restatable(text)).strip(), ()
    m = _BEGIN_RE.match(text)
    if m and m.group(1).rstrip("*") not in _DISPLAY_ENVS | _LAYOUT_ENVS:        # the theorem environment itself
        end = re.compile(r"\\end\s*\{\s*" + re.escape(m.group(1)) + r"\s*\}\Z").search(text)
        title, at = group(text, m.end(), "[")
        said = _TITLE_CONDITION_RE.search(title or "")
        under = ("\x07" + " ".join(x for x in statement_key(_TITLE_WORD_RE.sub(
            lambda w: w.group(0).lower() if w.group(1) else w.group(0), said.group(0))) if x not in "()"),) if said else ()
        text = text[at:end.start() if end else len(text)]
    ranges = {(a, b) for a, b, _x, _y in ref_ranges(text)}
    cited: dict = {}
    for a, b, lab in iter_refs(text):
        cited.setdefault((a, b), []).append(lab)
    for (a, b), labs in reversed(sorted(cited.items())):
        text = text[:a] + "\x05" + ("..." if (a, b) in ranges else ",").join(labs) + "\x06" + text[b:]
    text = re.sub(r"\(\s*(\x05[^\x06]*\x06)\s*\)", r"\1", _KIND_BEFORE_RE.sub("", text))
    text = re.sub(r"\x06(?:\s|~|,|\band\b)+\x05", ",", text)
    text = re.sub(r"\x06(?:\s|~)*(?:--?|\u2013|\bto\b|\bthrough\b)(?:\s|~)*\x05", "...", text)
    out, modes, groups, grids, i = [], [], [], 0, 0

    def leave():                                        # the full stop that ends a display belongs to the sentence
        while out and out[-1] in (",", ".", ";", ":"):
            out.pop()
    while True:
        m = _KEY_RE.search(text, i)
        if m is None:
            return under + tuple(out)
        i, tok, name = m.end(), m.group("token"), (m.group("name") or "").rstrip("*")
        if m.group("math"):
            d = m.group("math")
            if d == "$$" and modes[-1:] == ["$"]:       # $a$$b$: one formula ends and another begins
                leave()
            elif d in ("$", "$$") and modes[-1:] == [d] or d in ("\\)", "\\]") and modes:
                leave()
                modes.pop()
            elif d not in ("\\)", "\\]"):
                modes.append(d)
        elif m.group("env"):
            begins = m.group("env") == "begin"
            if name in _DISPLAY_ENVS or name in _LAYOUT_ENVS:
                leave()
                if name in _DISPLAY_ENVS:
                    modes = modes + [name] if begins else modes[:-1]
                if begins:
                    i = group(text, i, "[")[1]
            else:                                       # a matrix, cases: where an entry stands has a meaning
                out.append("\\%s{%s}" % (m.group("env"), name))
                grids += 1 if begins else -1
        elif m.group("ref") or m.group("font") and modes:
            out.append(m.group("ref") or m.group("font"))
        elif tok is None:
            continue
        elif tok in ("&", "\\\\"):
            leave()
            out += [tok] if grids > 0 else []
        elif not modes:
            out += [] if tok in "{},.;:" else [tok]
        elif tok == "{":
            groups.append(len(out))
            out.append(tok)
        elif tok == "}" and groups:                     # {x} is x, {12} is not 12: x^{12}, x^12
            at = groups.pop()
            if len(out) - at <= 1 or len(out) == at + 2 and (len(out[-1]) == 1 or out[-1][0] == "\\"):
                del out[at]
            else:
                out.append(tok)
        else:
            out += [tok] if tok[0] == "\\" else list(tok)


def difference(a: tuple, b: tuple) -> Optional[str]:
    """Where two statement keys part, as words to show; None when they agree. The conditions in their titles count
    when both have one: a second printing may leave its title out."""
    if not all(k and k[0][:1] == "\x07" for k in (a, b)):
        a, b = (k[1:] if k and k[0][:1] == "\x07" else k for k in (a, b))
    if a == b:
        return None
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    say = lambda k: " ".join(k[max(0, n - 5):n + 7]).replace("\x05", "\\ref{").replace("\x06", "}").strip("\x07") or "(end)"
    return "'%s' against '%s'" % (say(a), say(b))


def _range(a: str, b: str) -> list:
    """The numbers strictly between a and b ("S.1", "S.4" -> S.2, S.3); empty when they are not one range."""
    m, n = (re.fullmatch(r"(.*?)(\d+)", x) for x in (a, b))
    if not m or not n or m.group(1) != n.group(1) or not 0 < int(n.group(2)) - int(m.group(2)) <= 50:
        return []
    return [m.group(1) + str(k) for k in range(int(m.group(2)) + 1, int(n.group(2)))]


def proof_title(title: Optional[str], heading: bool = False) -> Optional[ProofTitle]:
    r"""What a proof title names. For the optional title of a proof environment the words "Proof of" may be
    missing ("[Theorem~\ref{a}]", "[of Lemma 2]"). A heading must announce a proof: "Lemmas for the proof
    of Theorem 1" does not, and gives None."""
    if title is None:
        return None
    t, refs = plain_title(title)
    sketch = bool(SKETCH_TITLE_RE.search(t))
    m = _LEAD_RE.match(t)
    if m is None and not heading:               # "Completing the proof of Theorem 1", "End of the proof of Lemma 2"
        m = re.match(r"(?:(?!\b(?:used|needed|required|for)\b).)*?\bproofs?\b(?=\s+(?:of|for)\b)", t, re.I)
    if m is None and heading:
        m = re.match(r"(?:.{0,60}?)(?=[:.,\u2013\u2014-]\s*proofs?\b[\s.:]*$)", t, re.I)     # "Theorem 1: proof"
        if m is None:
            return None
        pos = 0
    else:
        pos = m.end() if m else 0
    named = re.compile(r"[\s:.,()\[\]\u2013\u2014-]*(?:(?:of|for)(?![A-Za-z]))?", re.I).match(t, pos)
    pos = named.end()
    labels, printed, kind, main, dash = [], [], None, False, False
    while pos < len(t):
        for what, rx in _ITEM_RES:
            hit = rx.match(t, pos)
            if hit and hit.end() > pos:
                break
        else:
            break
        if what == "ref":
            labels += [x for x in refs[int(hit.group(1))] if x not in labels]
        elif what == "main":
            main = True
        elif what == "kind":
            kind = hit.lastgroup
        elif what == "number":
            if kind is None:
                break
            printed += [(kind, n) for n in (_range(printed[-1][1], hit.group(1)) if dash and printed else ())]
            printed.append((kind, hit.group(1)))
        if hit.group(0).strip():        # blanks keep an open range ("S.1 to S.4") open
            dash = hit.group(0).strip() in ("-", "--", "---", "\u2013", "\u2014", "to", "through")
        pos = hit.end()
    if labels and printed:          # "Theorem~\ref{a} (Theorem 2 in the main text)" names one result twice
        printed = [p for p in printed if not main]
    others = tuple(x for r in refs for x in r if x not in labels)
    text = re.sub("\x01(\\d+)\x02", lambda r: "\\ref{%s}" % ",".join(refs[int(r.group(1))]), t)
    beside = [(a, b) for a, b in ((0, named.start()), (pos, len(t))) if a < b]
    premise = lambda a, at: not _CONSUMER_RE.search(t[a:at])        # "(used in Theorem 2)" says where this one goes
    uses = tuple(x for a, b in beside for r in re.compile("\x01(\\d+)\x02").finditer(t, a, b) if premise(a, r.start())
                 for x in refs[int(r.group(1))])
    typed = tuple((k, n, main_) for a, b in beside for at, _e, k, n, main_ in typed_refs(t, a, b) if premise(a, at))
    return ProofTitle(tuple(labels), tuple(printed), main, sketch, others, text, uses, typed)


# ---------------------------------------------------------------- headings
LEVELS = {"part": 0, "chapter": 1, "section": 2, "subsection": 3, "subsubsection": 4, "paragraph": 5,
          "subparagraph": 6}
RUN_IN = 7
_SECTION_RE = re.compile(r"\\(" + "|".join(LEVELS) + r")\*?(?![A-Za-z@])")
_END_RE = re.compile(r"\\appendix(?![A-Za-z@])|\\end\s*\{document\}|\\bibliography\s*\{|\\printbibliography|"
                     r"\\begin\s*\{thebibliography\}")
# The length after \vskip or \hskip: "3pt plus 1fil", "-.5\baselineskip", "\bigskipamount". What follows it is text.
_NUM = r"(?:\d+(?:[.,]\d*)?|[.,]\d+)"
_DIMEN = r"[-+]?\s*(?i:" + _NUM + r"\s*(?:(?:true\s*)?(?:pt|pc|in|bp|cm|mm|dd|cc|sp|em|ex|mu)|fil{1,3})|(?:" + _NUM + \
         r"\s*)?\\[a-z@]*(?:skip|amount|sep|indent|height|width|depth)(?![a-z@]))"
GLUE = r"\s*" + _DIMEN + r"(?:\s*(?i:plus|minus)\s*" + _DIMEN + r"){0,2}"
_LINE_LEAD = r"(?m)^[ \t]*(?:(?:\\(?:noindent|par|smallskip|medskip|bigskip|indent|qquad|quad)(?![A-Za-z@])|" \
             r"\\vspace\*?\s*\{[^{}]*\}|\\vskip" + GLUE + r")[ \t]*)*"
_FONT_GROUP_RE = re.compile(
    _LINE_LEAD + r"(?P<open>\\(?:textbf|textit|textsl|textsc|emph|underline|uline)\s*(?=\{)|(?=\{\s*\\(?:bf|bfseries|it|"
                 r"itshape|sl|slshape|sc|scshape|em|boldmath|sffamily)(?![A-Za-z@]))|\\item\s*(?=\[))")
_PLAIN_RE = re.compile(r"(?:\A|\n[ \t]*\n)[ \t]*(?:\\noindent\s*)?(?P<title>Proofs?\s+(?:of|for)\s[^\n]{0,200})")


class Heading(NamedTuple):
    level: int
    title: str
    start: int
    end: int


def headings(text: str) -> list:
    """Sectioning commands, and run-in headings that announce a proof ("\\textbf{Proof of Lemma 2.}"
    opening a source line), in source order."""
    out = []
    for m in _SECTION_RE.finditer(text):
        _toc, i = group(text, m.end(), "[")
        title, end = group(text, i)
        if title is not None and "#" not in title:
            out.append(Heading(LEVELS[m.group(1)], title, m.start(), end))
    spans = [(h.start, h.end) for h in out]
    for m in _FONT_GROUP_RE.finditer(text):
        title, end = group(text, m.end(), "[" if m.group("open").startswith("\\item") else "{")
        at = m.start("open")
        if title is None or len(title) > 300 or any(a <= at < b for a, b in spans):
            continue
        tail = re.compile(r"[\s~]*" + _REF_CMD + r"\s*\{[^{}]*\}").match(text, end)
        if tail and not _REF_RE.search(title):          # \textbf{Proof of Theorem}~\ref{a}
            title, end = title + tail.group(0), tail.end()
        p = proof_title(title, heading=True)
        if p is not None and (p.labels or p.printed):
            out.append(Heading(RUN_IN, title, at, end))
            spans.append((at, end))
    for m in _PLAIN_RE.finditer(text):
        line, at = m.group("title"), m.start("title")
        if any(a <= at < b for a, b in spans):
            continue
        stop = re.compile(r"[.:](?=\s|$)|\\\\|$").search(re.sub(r"(?<=\d)\.(?=\d)", "\x00", line))
        title = line[:stop.end()] if stop else line
        p = proof_title(title, heading=True)
        # the whole phrase must be the title: "Proof of Theorem 1 is given in ..." is a sentence
        if p is not None and (p.labels or p.printed) and re.fullmatch(
                r"Proofs?\s+(?:of|for)\s+(?:(?:the|our|main|parts?|of|in|and|paper|text|article|manuscript|\(\w+\)|" +
                "|".join(KIND_WORDS.values()) + r"|" + NUMBER + r"|\\ref\{[^{}]*\})[\s,&]*)+[.:]?",
                p.text, re.I):
            out.append(Heading(RUN_IN, title, at, at + len(title)))
    return sorted(out, key=lambda h: h.start)


class Region(NamedTuple):
    heading: Heading
    title: ProofTitle
    end: int


# A heading of the same level that continues the proof: "Case 1", "Step 2: tightness", "(ii)", "Part (b)", "The converse".
CONTINUES_RE = re.compile(r"\W*(?:(?:sub)?(?:cases?|steps?|parts?|stages?|phases?)\b|\(?(?:[ivx]+|[a-z]|\d+)\)|"
                           r"(?:upper|lower)\s+bound\b|necessity\b|sufficiency\b|existence\b|uniqueness\b|"
                           r"(?:the\s+)?(?:converse\b|(?:(?:first|second|third|last|other|remaining|reverse|opposite|complementary)\s+)+"
                           r"(?:cases?|parts?|claims?|directions?|inequalit(?:y|ies)|inclusions?|bounds?|statements?|assertions?)\b)|"
                           r"conclusion\b)", re.I)


def proof_regions(text: str, heads: Optional[list] = None) -> list:
    """The stretches of text that a heading announces as the proof, or a sketch of it, of a named result. Each runs to the
    next heading of the same or a higher level (a run-in heading: to the next heading), headings such as
    "Case 1" and "Step 2" not counted."""
    heads = headings(text) if heads is None else heads
    stops = [m.start() for m in _END_RE.finditer(text)]
    out = []
    for k, h in enumerate(heads):
        p = proof_title(h.title, heading=True)
        if p is None or not (p.labels or p.printed):
            continue
        end = next((g.start for g in heads[k + 1:] if g.level < h.level or g.level == h.level and not (
            h.level < RUN_IN and CONTINUES_RE.match(plain_title(g.title)[0]))), len(text))
        end = min([end] + [s for s in stops if s >= h.end])
        out.append(Region(h, p, end))
    return out


# ---------------------------------------------------------------- printed numbers
_NEWLABEL_RE = re.compile(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}")


def parse_aux(path: Path) -> dict:
    """label -> printed number from a LaTeX .aux file."""
    out = {}
    for m in _NEWLABEL_RE.finditer(Path(path).read_text(encoding="utf-8", errors="replace")):
        num = re.sub(r"\\[A-Za-z]+\s*|[{}]", "", m.group(2)).strip()
        if num:
            out[m.group(1).strip()] = num
    return out


def aux_conflicts(path: Path) -> set:
    """Labels an .aux defines twice with different printed numbers."""
    seen: dict = {}
    for m in _NEWLABEL_RE.finditer(Path(path).read_text(encoding="utf-8", errors="replace")):
        seen.setdefault(m.group(1).strip(), set()).add(m.group(2).strip())
    return {lab for lab, nums in seen.items() if len(nums) > 1}


def printed_numbering(units: list, labels: list, aux, sources) -> dict:
    """What the printed numbers of one document rest on. units: [(kind, label or None, starred)] in reading
    order; labels: every label it defines; aux: its .aux file or None; sources: the files it was compiled from."""
    aux = Path(aux) if aux and Path(aux).is_file() else None
    newest = max((Path(p).stat().st_mtime for p in sources if Path(p).is_file()), default=0)
    return {"units": list(units), "aux": parse_aux(aux) if aux else {}, "labels": set(labels),
            "stale": bool(aux and newest > aux.stat().st_mtime + 1),
            "dup": {x for x in labels if labels.count(x) > 1} | (aux_conflicts(aux) if aux else set())}


def numbering_problem(num: dict, kind: Optional[str], where: str, provable) -> Optional[str]:
    """Why the printed numbers of a document cannot be used, or None when nothing speaks against them.

    num holds units [(kind, label or None, starred)] in source order, aux, stale, labels, dup. These are
    consistency checks, not a proof that the .aux is current: compile before running the checker. An .aux
    older than its source, a result without a number, numbers that do not rise, a label that is gone or
    doubled, or an unlabeled result of this kind (which may have shifted the others) each withhold the
    credit."""
    units, aux, stale, labels, dup = num["units"], num["aux"], num["stale"], num["labels"], num["dup"]
    if not aux:
        return f"needs the .aux of the {where}: compile it, and name the .aux if it is not beside the source"
    if stale:
        return f"the .aux of the {where} is older than its source: compile it again"
    old = f"the .aux of the {where} does not match its source: compile it again"
    last: dict = {}
    for k, lab, starred in units:
        if (k not in provable and k != kind) or starred or not lab:
            continue
        if not aux.get(lab) or lab in dup:
            return old
        m = re.fullmatch(r"([A-Z]?[.\-]?)(\d+(?:\.\d+)*)", aux[lab])
        if m:
            v = (m.group(1), [int(x) for x in m.group(2).split(".")])
            if k in last and v[0] == last[k][0] and v[1] <= last[k][1]:
                return old
            last[k] = v
    prefixes = {lab.split(":", 1)[0] for k, lab, _s in units if lab and ":" in lab and k in provable}
    if any(lab.split(":", 1)[0] in prefixes and lab not in labels for lab in aux if ":" in lab and "@" not in lab):
        return old
    if any(k == kind and not lab and not starred for k, lab, starred in units):
        return f"the {where} has an unlabeled {kind}; label it so that the numbers can be checked"
    return None


def numbered_apart(side: dict, kind: str, number: str) -> bool:
    """Do the printed numbers show that `kind number` is not in this document: every labeled result of the kind
    carries a letter ("S.6") and the number does not? An unlabeled result is then numbered the same way."""
    nums = [side["aux"].get(lab) for k, lab, starred in side["units"] if k == kind and lab and not starred]
    return bool(nums) and not side["stale"] and number[:1].isdigit() and all(n and n[0].isalpha() for n in nums)


def printed_owner(kind: str, number: str, main_paper: bool, main: Optional[dict], local: Optional[dict],
                  provable) -> tuple:
    """((role, label), None) of the result printed as `kind number`, or (None, reason).

    main: numbering of the main text. local: numbering of the supplement that holds the title, or None
    when the title stands in the main document. A title without "of the main paper" is settled only when
    one of the two documents can hold it."""
    num = number.upper()

    def look(side, where, role):
        if side is None:
            return True, f"{kind} {number} is a printed number; cite the result by \\ref or give the .aux", []
        labs = [lab for k, lab, starred in side["units"] if k == kind and not starred]
        return bool(labs), numbering_problem(side, kind, where, provable), [
            (role, lab) for lab in labs if lab and side["aux"].get(lab, "").upper() == num]
    if local is None:
        _has, why, hits = look(main, "main paper", "main")
    else:
        has_m, why_m, hit_m = look(main, "main paper", "main")
        has_l, why_l, hit_l = look(local, "supplement", "supplement")
        if main_paper or (has_m and (not has_l or numbered_apart(local, kind, num))):
            why, hits = why_m, hit_m
        elif has_l and (not has_m or (num.startswith("S") and not hit_m)):   # S.n is the supplement's by convention
            why, hits = why_l, hit_l
        else:
            why, hits = why_m or why_l, hit_m + hit_l
            if why is None and len(hits) > 1:
                why = f"both documents have a {kind} {number}; write 'of the main paper'"
    if why is None and len(hits) != 1:
        why = f"no {kind} is printed with the number {number}"
    return (hits[0], None) if why is None else (None, why)
