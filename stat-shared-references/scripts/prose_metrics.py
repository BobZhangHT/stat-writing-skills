"""
prose_metrics.py — measured prose profile of a statistics manuscript, and where a draft
sits against the published Big Four exemplars.

The same measurement builds the exemplar bands and checks a draft, so a number quoted in
the writing guidance can be re-derived from the papers.

Usage
-----
    # profile one manuscript
    python prose_metrics.py --main paper.tex [--json-out profile.json]

    # compare a draft with the exemplar bands shipped next to this script
    python prose_metrics.py --main draft.tex --bands exemplar_prose_bands.json

    # rebuild the bands from exemplar profiles (one JSON per paper, from the first form; ten papers or more)
    python prose_metrics.py --build-bands A.json B.json ... --out exemplar_prose_bands.json

    # keep the bands of a file and replace its second group, the recently accepted papers
    python prose_metrics.py --build-bands C.json D.json ... --recent-of exemplar_prose_bands.json \
        --title "journal papers accepted in 2026" --out exemplar_prose_bands.json

What is measured (main text only; appendix, supplement, bibliography and
acknowledgements excluded; theorem-like statements, proofs, captions, algorithms and
displays are not prose; of the text before the first section, the paragraphs after the
abstract count with the introduction, except short notes such as keywords, addresses and
links, which the profile lists as front_notes and the report names; without an abstract all
of it counts if it has more than FRONT_MATTER words):
  abstract and introduction length, sentences per paragraph, words per sentence,
  commentary sentences after a main result, punctuation and emphasis per 1000 words,
  "we", "our" and "us" per 1000 words, hedges per 1000 words, sentence-initial logical connectives
  (inside paragraphs, at paragraph openings, additive ones per 1000 words), lists,
  footnotes, section and result counts, a closing roadmap sentence.
"Per 1000 words" refers to main_prose_words, the words of the paragraphs and lists of at least SHORT_BLOCK words, and
for additive_per_1000 to those of the paragraphs alone. A rate is null when there are no such words. Shorter pieces
count in main_text_words only, but their displays, emphasis, em-dashes, footnotes and colons before a word are counted
with the others, and so are the displays inside statements.

Findings
--------
  INFO       the metric and the exemplar band.
  CANDIDATE  the draft lies above the 90th percentile of the exemplars and, when the file has a
             second group, of that group too, or below both 10th percentiles (habits such as
             hedges only above); a signal to look at, never a rule. With --venue, the six
             measures of VENUE_METRICS (the words of the abstract, the introduction and the main
             text, sections, main results, sentences per paragraph) are judged by the range
             observed at that venue instead; all the others keep the pooled bands. A measure, or
             such a range, that a group lacks leaves the measure INFO, and the line says what is
             missing.
Exit code: 0, or 2 for a wrong call, a file that cannot be used, such as a paper without prose, or an output
that fails. Then no file is written, and one that was there keeps its content.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import re
import shutil
import statistics
import sys
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tex_theorems as tt  # noqa: E402  (the reader shared with proof_index.py and proofaudit)
from latex_audit import read_tex_source  # noqa: E402  (strips comments, inlines \input)

SCRIPT_VERSION = "1.7.0"
# Versions whose bands this script can use: 1.6.0 reads more ways of declaring a theorem; 1.7.0 reads more ways of
# setting a display, leaves out a title or keywords before the first section, and compares with a second group. What a
# measure refers to is the same as in 1.5.0.
BANDS_VERSIONS = ("1.5.0", "1.6.0", "1.7.0")

# Words of a printed title, and the usual environment names, that say what kind of statement it is.
KIND_ALIASES = {w: kind for kind, ws in {
    "theorem": "theorem thm theo", "lemma": "lemma lem", "proposition": "proposition prop",
    "corollary": "corollary cor coro", "definition": "definition defn def", "assumption": "assumption assump assum",
    "condition": "condition cond", "remark": "remark rem rmk", "example": "example ex exa", "conjecture": "conjecture conj",
    "claim": "claim", "fact": "fact", "property": "property", "hypothesis": "hypothesis hyp"}.items()
    for w in ws.split()}
MAIN_RESULT_KINDS = {"theorem", "proposition", "corollary"}
ABSTRACT = "\n\n\x00ABSTRACT\x00\n\n"        # where the abstract stood
DISPLAY_ENVS = (r"(?:equation|align|x{0,2}alignat|gather|multline|eqnarray|flalign|displaymath|d(?:math|group|array|series)|"
                r"empheq|IEEEeqnarray)\*?")
DISPLAY_RE = re.compile(r"\\begin\{(" + DISPLAY_ENVS + r")\}(.*?)\\end\{\1\}", re.S)
# What an author defines to open or close a display: \newcommand{\be}{\begin{equation}}.
SHORTCUT_RE = re.compile(r"\\(?:(?:(?:re)?new|provide)command\*?\s*\{?|def\s*)\\([A-Za-z]+)\s*\}?\s*"
                         r"\{\s*((?:\\(?:begin|end)\{[A-Za-z]+\*?\}\s*)+)\}")
FLOAT_ENVS = r"(?:figure|table|algorithm|algorithm2e|algorithmic|wrapfigure|sidewaystable|tikzpicture)\*?"
END_OF_MAIN = [r"\\appendix\b", r"\\begin\{appendix\}", r"\\begin\{appendices\}", r"\\bibliography\{",
               r"\\begin\{thebibliography\}", r"\\printbibliography", r"\\section\*?\{\s*Appendi",
               r"\\section\*?\{\s*Supplement", r"\\section\*?\{\s*Acknowledg", r"\\begin\{acks?\}"]
# A main-text section of proofs is excluded from the prose measures, but the text after it still counts.
PROOF_SECTION_RE = re.compile(r"(?:Technical\s+)?Proofs?(?:\s+of\s+(?:the\s+)?(?:main\s+)?(?:results?|theorems?|"
                              r"lemmas?|propositions?|corollar\w*)\b.*|\s+of\s+(?:Theorem|Lemma|Proposition|"
                              r"Corollary)\b.*)?\s*$", re.I)
LIST_ENVS = r"(?:itemize|enumerate|description)"
LIST_BEGIN = r"\\begin\s*\{" + LIST_ENVS + r"\}"
# Promotional adjectives and intensifiers; "significant" is left out (it is a statistical term).
HYPE_RE = re.compile(r"\b(?:novel|state[- ]of[- ]the[- ]art|groundbreaking|remarkabl[ey]|crucial(?:ly)?|"
                     r"powerful|superior|outperforms?|outperforming|unprecedented|cutting[- ]edge|"
                     r"seamless(?:ly)?|game[- ]chang\w*|revolutionar\w*|elegant(?:ly)?)\b", re.I)
INTENSIFIER_RE = re.compile(r"\b(?:very|extremely|highly|greatly|dramatically|tremendously|vastly|"
                            r"truly|clearly|obviously|essentially)\b", re.I)
# Filler openers that the style guide lists as AI tells.
FILLER_RE = re.compile(r"\b(?:It is worth (?:noting|mentioning|pointing out)|It should be noted|Importantly|Notably|"
                       r"Interestingly|Crucially|Remarkably|Of particular note|We emphasi[sz]e that)\b")
THIS_SECTION_RE = re.compile(r"^In this (?:section|subsection)\b")
HEDGE_RE = re.compile(r"\b(?:may|might|could|possibly|perhaps|somewhat|relatively|arguably|likely|"
                      r"seems?|appears? to|tends? to|potentially)\b", re.I)
# Sentence-initial connectives, by the relation they name. Fillers ("Importantly") and "Note that"
# are counted separately; condition openers ("Under", "When") and back-references ("This") are links
# carried by content, not connectives.
CONNECTIVES = {
    "contrast": r"However|In contrast|By contrast|On the other hand|Nevertheless|Nonetheless|Instead|"
                r"Conversely|Yet|But|Still,|Rather,",
    "consequence": r"Thus|Hence|Therefore|Consequently|So,|So (?:we|the|it|this|these|X)|As a result|As a consequence|Accordingly",
    "addition": r"Moreover|Furthermore|In addition|Additionally|Also|Besides|Further,",
    "comparison": r"Similarly|Likewise|Analogously",
    "specification": r"For example|For instance|In particular|Specifically|Namely|That is,|In other words|"
                     r"Equivalently|More precisely|More specifically|More generally|Indeed|In fact",
    "sequence": r"(?:First|Second|Third|Fourth)(?:ly)?(?:,| we| suppose| consider| assume| note| let| recall)|"
                r"Finally|Lastly|Next|Then|Now|"
                r"We (?:now|next|first|then|finally)|To this end|To that end|To do so",
    "summary": r"In summary|Overall,|In short|To summari[sz]e|Taken together|In conclusion|In sum",
}


def _connective_rx(kinds) -> re.Pattern:
    return re.compile(r"^(?:" + "|".join(CONNECTIVES[k] for k in kinds) + r")(?![\w-])")


CONNECTIVE_RE = _connective_rx(CONNECTIVES)
# A paragraph rarely opens on a contrast, a consequence or an addition: the link sits inside the paragraph.
PAR_OPEN_CONNECTIVE_RE = _connective_rx(("contrast", "consequence", "addition"))
ADDITIVE_RE = _connective_rx(("addition",))


def _isolate_lists(text: str) -> str:
    """Put each outermost list environment in a block of its own, with no blank line inside it, so the
    prose around a list is read the same way whether or not blank lines separate it from the list."""
    out, depth, start, last = [], 0, 0, 0
    for m in re.finditer(r"\\(begin|end)\s*\{" + LIST_ENVS + r"\}", text):
        if m.group(1) == "begin":
            start = m.start() if depth == 0 else start
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                out += [text[last:start], "\n\n" + re.sub(r"\n\s*\n", "\n", text[start:m.end()]) + "\n\n"]
                last = m.end()
    return "".join(out) + text[last:]


def _lead(sentence: str) -> str:
    """The sentence start, with whitespace (line breaks too) normalized and opening brackets dropped."""
    return re.sub(r"\s+", " ", sentence).strip().lstrip("([{\"'`").lstrip()


ROADMAP_RE = re.compile(r"(?:rest|remainder) of (?:the|this) (?:paper|article)|organi[sz]ed as follows|"
                        r"(?:paper|article) is (?:organi[sz]ed|structured)|we conclude (?:in|with) Section|"
                        r"\b(?:In|Then,? in|Finally,? in) Section\s+1,? we\b|"
                        r"\bSection\s+1 (?:presents|introduces|describes|contains|concludes|develops|studies|gives|"
                        r"discusses|provides|reports|is devoted|collects|illustrates|extends)", re.I)
SHORT_BLOCK = 6       # a block of fewer words is a fragment (a label, a stray command), not a paragraph
SHORT_SENTENCE = 3    # and so is a sentence of fewer words
FRONT_MATTER = 40     # up to so many words before the first section may be title, keywords, addresses or a note
# A note is known by a mail address or a link anywhere, by how it begins, or by its form: capitalized words only (names,
# an institution) or a list of short items with semicolons. Words such as "classification" or "available" inside a sentence
# say nothing. What the rules get wrong is seen in the report, which names each paragraph that they leave out.
_PAPER = r"(?:paper|article|work|manuscript|research|study|project)"
_AVAILABLE = (          # "Data are available from the corresponding author", not "Data are now available from many countries"
    r"(?:(?:the|our|all|an?|R|Python|and|source|computer|raw|replication|supplement\w*|supporting|additional)\s+)*"
    r"(?:data(?:sets?)?|code|software|packages?|programs?|scripts?|files?|materials?|supplements?|appendix|appendices|"
    r"implementations?)\b[^.,;]{0,100}?"
    r"(?<!that\s)(?<!which\s)\b(?:is|are|will\s+be|can\s+be|has\s+been|have\s+been)\s+(?:(?:made|now|also|freely|publicly|openly)\s+)*"
    r"(?:available|obtained|found|downloaded|provided|shared|deposited)\s+(?:(?:up)?on\s+(?:(?:reasonable\s+)?request|application|demand)|"
    r"from\s+(?:us\b|(?:(?:the|any|either|first|second|last|corresponding|lead)\s+)*authors?\b)|"
    r"online\s*(?:[.;:(]|\Z|(?:at|as|in|on|under|with)\b)|(?:on|at|in|through|via|from|as)\s+(?:(?:the|our|an?|this|public|online|"
    r"project|first|author\S*|journal\S*|publisher\S*)\s+)*(?:X\b|C\b|(?-i:[A-Z])\w*\b|git\w*|(?:web)?\s?(?:site|page)|repositor\w+|"
    r"supplement\w*|appendix|package|archive|url|address|link|journal\S*|publisher\S*))")
NOTE_RE = re.compile(r"@\s*[\w-]+\.\w|https?:|\bwww\.|\b[\w-]+\.(?:com|org|net|edu|gov|io)\b|\A\W*(?:" + "|".join((
    r"(?:some\s+)?key\s?-?(?:words?|phrases?)\b", r"(?:running|short)\s+(?:title|head)\b", r"(?:word\s+count|dates?)\s*:",
    r"(?:(?:(?:19|20)\d\d|mathematics)\s+)*(?:(?:MSC|AMS|JEL)\W*(?:\d|subject|class|codes?\b|primary|:|\()|subject\s+class)",
    r"(?:classifications?(?:\s+(?:codes?|numbers?))?|e-?mails?|address(?:es)?|affiliations?|correspondence)\s*:",
    r"(?:the\s+)?correspond(?:ence\s+(?:to|should|may|address\w*)|ing\s+authors?)\b",
    r"(?:departments?|schools?|institutes?|faculty|college)\s+(?:of|for)\s+(?-i:[A-Z])",
    r"(?:(?:the|these|all|both|first|last|two|three|four|co-?)\s*)*authors?\s+(?:names?|order|contributed|thanks?|gratefully|"
    r"acknowledges?|declares?|reports?\s+(?:no|there)\b|have\s+no\b|(?:is|are)\s+(?:listed|ordered|grateful|partially|partly|"
    r"supported|funded)|(?:would|wish)\b)|equal\s+contribut",
    r"(?:we|I)\s+(?:thank|gratefully|(?:am|are)\s+(?:very\s+)?grateful|acknowledge\s+(?:support|funding|financial))\b",
    r"(?:(?:this|the|our)\s+" + _PAPER + r"\s+(?:is|was|has\s+been)\s+)?(?:partially\s+|partly\s+)?(?:supported|funded)\s+by\b",
    r"(?:(?:this|the|an?|first|current|earlier|previous|preliminary)\s+)+(?:version|draft)(?:\s*[:,(]|\s+of\s+(?:this|the|our)\s+"
    + _PAPER + r"|\s+(?:is|was)\s+(?:completed|prepared|written|dated|compiled|presented|updated))\b",
    r"preprint\b", r"copyright\b", r"(?:accepted|submitted|forthcoming|to\s+appear|published)\s+(?:for|in|by|at|to)\b",
    _AVAILABLE, r"(?:data|code|software)(?:\s+and\s+(?:data|code|software|materials?))?\s+(?:availability|sharing)\b",
    r"no\s+(?:new\s+)?data\s+were\b", r"dedicated\s+to\s+the\s+memory\b",
    r"(?:conflicts?\s+of|competing|declarations?\s+of(?:\s+competing)?)\s+interests?\b", r"disclosure\s+statement\b",
    r"(?:funding|acknowledge?ments?)\s*[:.]",
    r"(?!.*\b(?:we|is|are|was|were|has|have|can|may|must)\b)(?:[^\s;.]+(?:\s+[^\s;.]+){0,3}\s*;\s*){2,}[^\s;.]+(?:\s+[^\s;.]+){0,3}\.?\s*\Z",
    r"(?-i:(?:(?:[A-Z0-9][\w.&'-]*|of|for|and|the|at|in|de|la|et|und)[\s,;:()/]+)*[A-Z0-9][\w.&'-]*)\W*\Z")) + ")", re.I)
ABBREV_RE = re.compile(r"(?:\b(?:e\.g|i\.e|et al|cf|vs|resp|Fig|Figs|Eq|Eqs|Sec|Secs|Thm|Lem|Prop|Cor|"
                       r"Def|Assump|Ch|No|approx|ca|etc|Dr|Prof)\.)$")


def _balanced(text: str, i: int) -> int:
    """Index just past the brace group that opens at text[i] == '{' (or i if none)."""
    if i >= len(text) or text[i] != "{":
        return i
    depth = 0
    for j in range(i, len(text)):
        c = text[j]
        if c == "\\":
            continue
        if c == "{" and (j == 0 or text[j - 1] != "\\"):
            depth += 1
        elif c == "}" and (j == 0 or text[j - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return j + 1
    return len(text)


def _strip_cmd_arg(text: str, name: str, repl=None) -> tuple:
    """Remove \\name[...]{...} groups; return (text, list of removed argument contents)."""
    out, got, pos = [], [], 0
    rx = re.compile(r"\\" + name + r"\*?\s*(?:\[[^\]]*\])?\s*(?=\{)")
    for m in rx.finditer(text):
        if m.start() < pos:
            continue
        end = _balanced(text, m.end())
        out.append(text[pos:m.start()])
        arg = text[m.end() + 1:end - 1]
        got.append(arg)
        out.append(repl(arg) if repl else " ")
        pos = end
    out.append(text[pos:])
    return "".join(out), got


def theorem_envs(src: str) -> dict:
    """Environment name (without a trailing *) -> kind: from the declarations, whatever their form, plus the usual
    names. A declared statement of unknown kind keeps its printed title: it is not prose either."""
    kinds, unknown = tt.theorem_kinds(tt.declarations(src), KIND_ALIASES, ("theorem", "thm", "lemma", "lem", "prop", "cor"),
                                      r"[A-Z0-9]?[a-z]{0,3}$")
    envs = {name.rstrip("*"): kind for name, kind in kinds.items()}
    for d in unknown:
        envs.setdefault(d.name.rstrip("*"), " ".join(tt.title_words(d.title)) or d.name.lower())
    for name, kind in KIND_ALIASES.items():
        envs.setdefault(name, kind)
    return envs


def split_main(src: str) -> tuple:
    """(abstract text, main-text body with ABSTRACT in its place) from a full LaTeX source."""
    m = re.search(r"\\begin\{document\}", src)
    body = src[m.end():] if m else src
    e = re.search(r"\\end\{document\}", body)
    body = body[:e.start()] if e else body
    abstract = ""
    a = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", src, re.S)
    if a:
        abstract = a.group(1)
    else:
        a = re.search(r"\\abstract\s*(?=\{)", src)
        if a:
            abstract = src[a.end() + 1:_balanced(src, a.end()) - 1]
    body = re.sub(r"\\begin\{abstract\}.*?\\end\{abstract\}", lambda _: ABSTRACT, body, flags=re.S)
    if not a or not re.search(r"\\begin\{abstract\}", src):
        body, _ = _strip_cmd_arg(body, "abstract", lambda _: ABSTRACT)
    if a and ABSTRACT not in body:                              # given in the preamble: \maketitle prints it
        at = re.search(r"\\maketitle(?![A-Za-z])", body)
        body = body[:at.start()] + ABSTRACT + body[at.end():] if at else ABSTRACT + body
    for name in ("title", "author", "thanks", "date", "keywords", "address", "affiliation", "email", "runtitle",
                 "runauthor", "maketitle"):
        body, _ = _strip_cmd_arg(body, name)
    body = re.sub(r"\\begin\{(keywords?)\}.*?\\end\{\1\}", " ", body, flags=re.S)
    body = re.sub(r"\\(?:begin|end)\{(?:frontmatter|titlepage)\}|\\maketitle|\\tableofcontents", " ", body)
    cut = [mm.start() for rx in END_OF_MAIN for mm in [re.search(rx, body)] if mm]
    if cut:
        body = body[:min(cut)]
    return abstract, body


def display_token(content: str) -> str:
    """' XD ' for a display, ' XD. ' when the display ends its sentence (the period sits inside it)."""
    tail = re.sub(r"\\(?:label|tag)\*?\s*\{[^}]*\}|\\(?:nonumber|notag)\b|\\[,;!: ]|\\quad|\\qquad|\\\\|\s", "",
                  content)
    return " XD. " if re.search(r"[.?!]\}*$", tail) else " XD "


def plain_environments(src: str) -> str:
    """The source with "\\begin {x}" written as "\\begin{x}", and in the document the author's shortcuts for displays
    written out, so that every search for an environment finds it. A line break loses its length, since "\\\\[2pt]" is
    not the start of a display."""
    src = re.sub(r"(?<!\\)((?:\\\\)+)\*?\[[^\[\]]*\]", r"\1", re.sub(r"\\(begin|end)\s+(?=\{)", r"\\\1", src))
    short = {name: body for name, body in SHORTCUT_RE.findall(src) if re.search(r"\{" + DISPLAY_ENVS + r"\}", body)}
    start = src.find("\\begin{document}")
    if not short or start < 0:
        return src
    return src[:start] + re.sub(r"\\(" + "|".join(short) + r")(?![A-Za-z@])", lambda m: short[m.group(1)], src[start:])


def replace_displays(text: str) -> str:
    """Every display environment -> its token. clean_prose() does the same for \\[ \\] and $$ $$."""
    return DISPLAY_RE.sub(lambda m: display_token(m.group(2)), text)


def clean_prose(text: str, counts: Optional[dict] = None) -> str:
    """LaTeX prose -> plain words. Inline math becomes 'X', citations 'C', references '1'."""
    c = counts if counts is not None else {}
    text, fn = _strip_cmd_arg(text, "footnote")
    c["footnotes"] = c.get("footnotes", 0) + len(fn)
    c["emphasis"] = c.get("emphasis", 0) + len(re.findall(r"\\(?:emph|textbf|textit|bf|it|em)\b", text))
    c["emdash"] = c.get("emdash", 0) + len(re.findall(r"---|\u2014", text))
    text = re.sub(r"\\(?:[Cc]ite[a-z]*|[Cc]itep|[Cc]itet|citealp|citealt|citeauthor|citeyear|citeyearpar)\*?"
                  r"(?:\s*\[[^\]]*\]){0,2}\s*\{[^}]*\}", " C ", text)
    text = re.sub(r"\\(?:[cC]?ref|eqref|autoref|nameref|pageref|vref|labelcref)\*?\s*\{[^}]*\}", " 1 ", text)
    text = re.sub(r"\\label\s*\{[^}]*\}", " ", text)
    text = re.sub(r"\$\$(.*?)\$\$|\\\[(.*?)\\\]", lambda m: display_token(m.group(1) or m.group(2) or ""), text,
                  flags=re.S)
    text = re.sub(r"\\begin\{math\}.*?\\end\{math\}", " X ", text, flags=re.S)
    text = re.sub(r"\\begin\s*\{" + LIST_ENVS + r"\}", " XD ", text)
    text = re.sub(r"\\(?:begin|end)\s*\{[^}]*\}", " ", text)
    text = re.sub(r"\$(?:\\\$|[^$])+\$|\\\(.*?\\\)", " X ", text, flags=re.S)
    text = re.sub(r"\\(?:emph|textbf|textit|textsc|textrm|textsf|texttt|text|mbox|hbox|underline|uline)\s*\{([^{}]*)\}",
                  r"\1", text)
    text = re.sub(r"\\(?:item)\s*(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?(?:\s*\[[^\]]*\])?", " ", text)
    text = text.replace("~", " ").replace("``", '"').replace("''", '"')
    text = text.translate({0x201C: '"', 0x201D: '"', 0x2018: "'", 0x2019: "'"})
    text = re.sub(r"\\[,;:!\\ ]", " ", text)
    text = re.sub(r"[{}]", "", text)
    return text


# Commands that may stand in the text and whose argument names a file, a class or a size, not words of the paper.
SETUP_RE = re.compile(r"\\(?:documentclass|usepackage|RequirePackage|input|include|includeonly|includegraphics|graphicspath|"
                      r"bibliographystyle|(?:this)?pagestyle|setcounter|addtocounter|setlength|addtolength|[vh]space)\*?\s*"
                      r"(?:\[[^\]]*\]\s*)?(?:\{[^{}]*\}\s*){1,2}|\\[vh]skip" + tt.GLUE)
# Parts of formulas, which stand alone only where a shortcut that is not read here opened the display.
MATH_ENV_RE = re.compile(r"\\begin\{((?:split|array|cases|aligned|gathered|[a-zA-Z]?matrix)\*?)\}.*?\\end\{\1\}"
                         r"|\\ensuremath\s*\{[^{}]*\}", re.S)


def has_words(tex: str) -> bool:
    """Are there two words or more, formulas, citations and the arguments of SETUP_RE aside? They need not stand next to
    each other: "Let $X$ be a predictor" is prose."""
    text = clean_prose(MATH_ENV_RE.sub(" X ", replace_displays(SETUP_RE.sub(" ", tex))))
    return len(re.findall(r"(?<!\w)[A-Za-z][A-Za-z'\-]*[A-Za-z]", re.sub(r"\b(?:XD?|C)\b", " ", text))) >= 2


def sentences(par: str) -> list:
    out = []
    for piece in re.split(r"(?:(?<=[.?!])|(?<=[.?!][\"')\]])|(?<=[.?!][\"')\]]{2})|(?<=[.?!][\"')\]]{3}))"
                          r"\s+(?=[A-Z(\[\"'`0-9])", par.strip()):
        if out and ABBREV_RE.search(out[-1].rstrip("\"')]")):
            out[-1] += " " + piece
        elif piece.strip():
            out.append(piece.strip())
    return out


def words(s: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", s))


def opening(front: str) -> tuple:
    """(what counts of the text before the first section, the paragraphs that do not). After the abstract, each paragraph of
    more than FRONT_MATTER words counts, and a shorter one when it is made of sentences and is no note. Where no abstract is
    marked, a few words can be what a class leaves of the title page: then all of it counts, or nothing. What is left out is
    returned, unless it is a fragment (a label, a stray command)."""
    _, mark, after = front.rpartition(ABSTRACT)
    out, left = [], []
    for par in re.split(r"\n\s*\n", after) if mark else [front]:
        txt = clean_prose(replace_displays(par)).strip()
        if words(txt) > FRONT_MATTER or mark and words(txt) >= SHORT_BLOCK and re.match(r"[\"'(\[]*[A-Z]", txt) and re.search(
                r"(?:[.?!][\"')\]]*|\bXD)\Z", txt) and not NOTE_RE.search(txt):
            out.append(par)
        elif words(txt) >= SHORT_SENTENCE or NOTE_RE.search(txt) and re.search(r"[A-Za-z]{3}", txt):
            left.append(re.sub(r"\s+", " ", txt))
    return "\n\n".join(out + [""]), left


def _q(xs: list, p: float) -> Optional[float]:
    if not xs:
        return None
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 2)


def profile(main: Path) -> dict:
    """The measures of one manuscript; ValueError when neither its abstract nor its main text holds prose."""
    src = tt.expand_restatable(plain_environments(read_tex_source(main)))
    envs = theorem_envs(src)
    proofs = "|".join(sorted(map(re.escape, tt.proof_environments(tt.declarations(src))), key=len, reverse=True))
    proof_rx = re.compile(r"\\begin\{(" + proofs + r")(\*?)\}(.*?)\\end\{\1\2\}", re.S)
    abstract, body = split_main(tt.document_text(src, lambda name: name.rstrip("*") in envs))
    abstract = replace_displays(abstract)
    counts: dict = {}

    # Sections (text before the first \section counts with the introduction).
    heads = [(m.start(), "") for m in re.finditer(r"\\section\*?\s*(?:\[[^\]]*\])?\s*\{", body)]
    titles = []
    for start, _ in heads:
        b0 = body.index("{", start)
        titles.append(clean_prose(body[b0 + 1:_balanced(body, b0) - 1]).strip())
    bounds = [h[0] for h in heads] + [len(body)]
    parts = [body[bounds[i]:bounds[i + 1]] for i in range(len(heads))] or [body.replace(ABSTRACT, "\n\n")]
    skip = [i > 0 and bool(PROOF_SECTION_RE.match(t)) for i, t in enumerate(titles)] or [False]
    front, notes = opening(body[:heads[0][0]]) if heads else ("", [])
    parts[0] = front + parts[0].replace(ABSTRACT, "\n\n")
    subsections = len(re.findall(r"\\subsection\*?\s*(?:\[[^\]]*\])?\s*\{", body))

    names = "|".join(sorted(map(re.escape, envs), key=len, reverse=True))
    env_rx = re.compile(r"\\begin\s*\{(" + names + r")\*?\}(.*?)\\end\s*\{\1\*?\}", re.S)
    units, commentary = [], []
    para_sents, para_words, sent_words, prose, one_sentence = [], [], [], [], []
    prose_colons = text_words = 0
    inner_conn, open_conn, additive, link_words = [], [], 0, 0
    lists = intro_lists = 0
    caption_words, proof_words, n_proofs, n_figs, n_tabs, displays = [], 0, 0, 0, 0, 0
    found = has_words(abstract)
    for si, part in enumerate(parts):
        if skip[si]:
            n_proofs += 1
            proof_words += words(clean_prose(replace_displays(part)))
            continue
        # A footnote's lists, paragraph breaks and words are not main-text prose; the emptied command
        # keeps the footnote count.
        part = _strip_cmd_arg(part, "footnote", lambda _: "\\footnote{}")[0]
        n_figs += len(re.findall(r"\\begin\{figure\*?\}", part))
        n_tabs += len(re.findall(r"\\begin\{table\*?\}", part))
        for cap in _strip_cmd_arg(part, "caption")[1]:
            caption_words.append(words(clean_prose(cap)))
        part = re.sub(r"\\begin\{(" + FLOAT_ENVS + r")\}.*?\\end\{\1\}", "\n\n", part, flags=re.S)
        for pm in proof_rx.finditer(part):
            n_proofs += 1
            proof_words += words(clean_prose(replace_displays(pm.group(3))))
        part = proof_rx.sub("\n\n\x00PROOF\x00\n\n", part)
        displays += len(DISPLAY_RE.findall(part)) + len(re.findall(r"\\\[", part)) + len(re.findall(r"\$\$", part)) // 2
        part = replace_displays(part)
        # Theorem-like units: recorded, replaced by a marker so the following prose can be read.
        bodies = []

        def unit(m):
            units.append(envs[m.group(1)])
            bodies.append(m.group(2))
            return f"\n\n\x00UNIT:{envs[m.group(1)]}:{len(bodies) - 1}\x00\n\n"
        part = env_rx.sub(unit, part)
        nlist = len(re.findall(LIST_BEGIN, part))
        lists += nlist
        if si == 0:
            intro_lists = nlist
        part = re.sub(r"\\(?:sub)*section\*?\s*(?:\[[^\]]*\])?\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "\n\n\x00HEAD\x00\n\n", part)
        part = re.sub(r"\\paragraph\*?\s*\{([^{}]*)\}", r"\1. ", part)
        part = re.sub(r"\\par\b", "\n\n", part)
        part = _isolate_lists(part)
        blocks = [b for b in re.split(r"\n\s*\n", part) if b.strip()]
        pending = None
        sec_words = 0
        marker_rx = re.compile(r"\s*\x00(UNIT:([\w ]+):(\d+)|PROOF|HEAD)\x00\s*")
        for bi, blk in enumerate(blocks):
            marker = marker_rx.fullmatch(blk)
            if marker:
                kind = marker.group(2)
                if pending is not None and (marker.group(1) == "PROOF" or kind in MAIN_RESULT_KINDS):
                    continue        # a proof, or the next result of a group, before the reading
                if pending is not None:
                    # A remark that directly follows a result is its commentary.
                    if kind in ("remark", "discussion", "comment"):
                        commentary.append(len([s for s in sentences(clean_prose(bodies[int(marker.group(3))]))
                                               if words(s) >= SHORT_SENTENCE]))
                        pending = None
                        continue
                    commentary.append(0)
                pending = kind if kind in MAIN_RESULT_KINDS else None
                continue
            found = found or has_words(blk)             # before the short sentences and blocks are dropped
            txt = clean_prose(blk, counts)
            text_words += words(txt)
            prose_colons += len(re.findall(r":\s+(?!XD?\b)[A-Za-z]", txt))
            ss = [s for s in sentences(txt) if words(s) >= SHORT_SENTENCE]
            if not ss:
                continue
            if pending is not None:
                commentary.append(len(ss))
                pending = None
            if words(txt) < SHORT_BLOCK:
                continue
            if re.search(LIST_BEGIN, blk):
                prose.append(txt)
                sec_words += words(txt)
                continue
            para_sents.append(len(ss))
            # Position is fixed before short fragments are dropped, so "Bias dominates. However, ..."
            # keeps However inside the paragraph.
            raw = sentences(txt)
            open_conn.append(bool(PAR_OPEN_CONNECTIVE_RE.match(_lead(raw[0]))))
            inner_conn += [bool(CONNECTIVE_RE.match(_lead(x))) for x in raw[1:] if words(x) >= SHORT_SENTENCE]
            additive += sum(bool(ADDITIVE_RE.match(_lead(x))) for x in ss)
            link_words += words(txt)
            if len(ss) == 1:
                nxt = blocks[bi + 1] if bi + 1 < len(blocks) else ""
                # A lead-in introduces a display, a result or a proof that follows it.
                lead_in = (bool(re.search(r"\bXD\W*$", txt)) or bool(re.match(r"\s*\x00(?:UNIT|PROOF)", nxt))
                           or bool(re.match(r"\s*" + LIST_BEGIN, nxt))
                           or bool(re.fullmatch(r"\W*XD\W*", clean_prose(nxt).strip())))
                one_sentence.append(not lead_in)
            para_words.append(words(txt))
            sent_words += [words(s) for s in ss]
            prose.append(txt)
            sec_words += words(txt)
        if pending is not None:
            commentary.append(0)
        if si == 0:
            intro_words = sec_words
            intro_text = " ".join(prose)
            intro_pars = len(para_sents)
    if not found:
        raise ValueError(f"no prose found in {main}")
    all_text = " ".join(prose)
    w = words(all_text)
    all_sents = [s for p in prose for s in sentences(p) if words(s) >= SHORT_SENTENCE]
    per_k = lambda n: round(1000 * n / w, 2) if w else None  # noqa: E731
    prose_only = re.sub(r"\bXD?\b", " ", all_text)
    intro_sents = sentences(intro_text) if heads else []
    kinds = {}
    for k in units:
        kinds[k] = kinds.get(k, 0) + 1
    return {
        "script_version": SCRIPT_VERSION,
        "file": main.name,
        "abstract_words": words(clean_prose(abstract)),
        "intro_words": intro_words if heads else words(all_text),
        "intro_paragraphs": intro_pars if heads else len(para_sents),
        "intro_has_list": bool(intro_lists),
        "intro_has_roadmap": bool(any(ROADMAP_RE.search(s) for s in intro_sents)),
        "main_prose_words": w,
        "main_text_words": text_words,              # with the pieces that are too short for the measures
        "sections": len(heads) - sum(skip[:len(heads)]),
        "subsections": subsections,
        "section_titles": titles,
        "front_notes": notes,                       # what stands before the first section and is not counted
        "para_sentences_median": _q(para_sents, .5),
        "para_sentences_p90": _q(para_sents, .9),
        "para_words_median": _q(para_words, .5),
        "sent_words_median": _q(sent_words, .5),
        "sent_words_p90": _q(sent_words, .9),
        "sent_over_35_share": round(sum(x > 35 for x in sent_words) / len(sent_words), 3) if sent_words else None,
        "main_results": sum(kinds.get(k, 0) for k in MAIN_RESULT_KINDS),
        "units_by_kind": kinds,
        "commentary_sentences_median": _q(commentary, .5),
        "commentary_zero_share": round(sum(x == 0 for x in commentary) / len(commentary), 3) if commentary else None,
        "main_text_proofs": n_proofs,
        "main_text_proof_words": proof_words,
        "figures": n_figs,
        "tables": n_tabs,
        "caption_words_median": _q(caption_words, .5),
        "displays_per_1000": per_k(displays),
        "we_per_1000": per_k(len(re.findall(r"\b(?:we|We|our|Our|us)\b", prose_only))),
        "hedges_per_1000": per_k(len(HEDGE_RE.findall(prose_only))),
        "hype_per_1000": per_k(len(HYPE_RE.findall(prose_only))),
        "filler_per_1000": per_k(len(FILLER_RE.findall(prose_only))),
        "note_that_per_1000": per_k(len(re.findall(r"\b[Nn]ote that\b", prose_only))),
        # A prose colon is followed by words, not by a display, a list or the end of the paragraph.
        "prose_colons_per_1000": per_k(prose_colons),
        # A parenthetical aside holds four or more words of prose (labels, references, math and
        # short qualifiers are excluded).
        "paren_asides_per_1000": per_k(sum(1 for g in re.findall(r"\(([^()]*)\)", prose_only)
                                           if len(re.findall(r"[A-Za-z]{2,}", g)) >= 4)),
        # One-sentence paragraphs that are not lead-ins to a display, a result or a proof, as a share of all paragraphs,
        # the lead-ins included.
        "para_one_sentence_share": round(sum(one_sentence) / len(para_sents), 3) if para_sents else None,
        "intensifiers_per_1000": per_k(len(INTENSIFIER_RE.findall(prose_only))),
        "in_this_section_openers": sum(bool(THIS_SECTION_RE.match(s)) for s in all_sents),
        "emdash_per_1000": per_k(counts.get("emdash", 0)),
        "semicolons_per_1000": per_k(prose_only.count(";")),
        "colons_per_1000": per_k(prose_only.count(":")),
        "parens_per_1000": per_k(prose_only.count("(")),
        "emphasis_per_1000": per_k(counts.get("emphasis", 0)),
        "footnotes": counts.get("footnotes", 0),
        "lists": lists,
        # Share of sentences after the first in a paragraph that open with a logical connective.
        "connective_share_inner": round(sum(inner_conn) / len(inner_conn), 3) if inner_conn else None,
        # Share of paragraphs whose first sentence opens with a contrast, consequence or addition.
        "connective_share_par_open": round(sum(open_conn) / len(open_conn), 3) if open_conn else None,
        # Additive connectives per 1000 words of paragraph prose (the population of the two shares).
        "additive_per_1000": round(1000 * additive / link_words, 2) if link_words else None,
    }


# Metrics with a band; the others are reported as INFO only.
BANDED = ["abstract_words", "intro_words", "intro_paragraphs", "main_prose_words", "sections",
          "para_sentences_median", "para_sentences_p90", "para_words_median", "sent_words_median",
          "sent_words_p90", "sent_over_35_share", "main_results", "commentary_sentences_median",
          "displays_per_1000", "we_per_1000", "hedges_per_1000", "hype_per_1000", "intensifiers_per_1000",
          "in_this_section_openers", "emdash_per_1000", "semicolons_per_1000", "filler_per_1000",
          "note_that_per_1000", "prose_colons_per_1000", "paren_asides_per_1000", "para_one_sentence_share",
          "colons_per_1000", "parens_per_1000", "emphasis_per_1000", "footnotes", "lists",
          "connective_share_inner", "connective_share_par_open", "additive_per_1000", "caption_words_median"]


# Counts of habits where a low value is never a concern: only the upper end of the band is checked.
UPPER_ONLY = {"sent_words_p90", "sent_over_35_share", "hedges_per_1000", "hype_per_1000", "intensifiers_per_1000",
              "in_this_section_openers", "emdash_per_1000", "semicolons_per_1000", "filler_per_1000",
              "note_that_per_1000", "prose_colons_per_1000", "paren_asides_per_1000", "para_one_sentence_share",
              "colons_per_1000", "parens_per_1000", "emphasis_per_1000", "footnotes", "lists",
              "connective_share_par_open", "additive_per_1000"}
# Measures of something that a paper may not have (a paragraph, a caption, a result): profile() then writes null.
MAY_BE_NULL = {"para_sentences_median", "para_sentences_p90", "para_words_median", "sent_words_median",
               "sent_words_p90", "commentary_sentences_median", "caption_words_median", "connective_share_inner",
               "connective_share_par_open", "additive_per_1000", "sent_over_35_share", "para_one_sentence_share"}
# What a measure can be in one paper. It is at least LEAST, since shorter sentences and blocks are dropped (the two in
# OR_NONE can also be 0), and at most MOST: a share is at most 1, what takes up k words occurs at most 1000/k times in
# 1000 words, and no paper has TOO_MANY of anything. It moves in steps of STEP: a count is whole, the median of counts may
# lie halfway between two of them, and their 90th percentile at a tenth; rates and shares are rounded.
LEAST = {"sent_words_median": SHORT_SENTENCE, "sent_words_p90": SHORT_SENTENCE, "para_words_median": SHORT_BLOCK,
         "para_sentences_median": 1, "para_sentences_p90": 1, "main_prose_words": SHORT_BLOCK, "intro_words": SHORT_BLOCK}
OR_NONE = {"main_prose_words", "intro_words"}
MOST = {**dict.fromkeys(("sent_over_35_share", "para_one_sentence_share", "connective_share_inner",
                         "connective_share_par_open"), 1),
        **dict.fromkeys(("we_per_1000", "hedges_per_1000", "hype_per_1000", "intensifiers_per_1000", "filler_per_1000",
                         "paren_asides_per_1000"), 1000),
        "note_that_per_1000": 1000 / 2, "additive_per_1000": round(1000 / SHORT_SENTENCE, 2)}
TOO_MANY = 10 ** 7
STEP = {**dict.fromkeys(BANDED, .01),
        **dict.fromkeys(("sent_over_35_share", "para_one_sentence_share", "connective_share_inner",
                         "connective_share_par_open"), .001),
        **dict.fromkeys(("abstract_words", "intro_words", "intro_paragraphs", "main_prose_words", "sections", "main_results",
                         "in_this_section_openers", "footnotes", "lists"), 1),
        **dict.fromkeys(("para_sentences_median", "para_words_median", "sent_words_median", "commentary_sentences_median",
                         "caption_words_median"), .5),
        **dict.fromkeys(("para_sentences_p90", "sent_words_p90"), .1)}
# With fewer papers the 10% and the 90% point are hardly more than the lowest and the highest value.
MIN_PAPERS = 10
# These six differ by venue (Biometrika is much shorter), so they also get a per-venue range. The other lengths and counts,
# such as the paragraphs of the introduction, the caption words and the footnotes, are compared with the pooled bands only.
VENUE_METRICS = ["abstract_words", "intro_words", "main_prose_words", "sections", "main_results",
                 "para_sentences_median"]
VENUES = {"aos": "AoS", "annals": "AoS", "jrssb": "JRSS-B", "jrss-b": "JRSS-B", "jasa": "JASA",
          "biometrika": "Biometrika"}


def venue_family(venue: Optional[str]) -> str:
    """Normalize a venue name: 'JASA T&M', 'jasa' and 'JASA ACS' -> 'JASA'; '' if unknown."""
    head = (venue or "").strip().split()
    return VENUES.get(head[0].lower(), "") if head else ""


def _number(x) -> bool:
    """A finite number that a float can hold; True and False are not numbers here."""
    try:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    except OverflowError:
        return False


def _fits(m: str, x) -> bool:
    """Can the measure m of one paper be x?"""
    return (_number(x) and (LEAST.get(m, 0) <= x <= MOST.get(m, TOO_MANY) or m in OR_NONE and x == 0)
            and abs(x / STEP[m] - round(x / STEP[m])) < 1e-6)


def _neighbours(m: str, q: float, tenths: int) -> list:
    """[(low, high)] in steps of m: the values of two papers between which the quantile q lies, `tenths` tenths of the way
    from the one to the other. Only the closest pair, and for a measure that can be 0 the pair with 0: when these do not
    leave room for the other quantiles, no pair does."""
    at, f = q / STEP[m], tenths / 10
    near = next(((round(at - f * gap), round(at - f * gap) + gap) for gap in range(10)
                 if abs(at - f * gap - round(at - f * gap)) < 1e-6 and all(
                     _fits(m, (round(at - f * gap) + x) * STEP[m]) for x in (0, gap))), None)
    none = (0, round(at / f) if f else 0)
    return [near] * bool(near) + [none] * (m in OR_NONE and abs(f * none[1] - at) < 1e-6 and _fits(m, none[1]))


def _band_fits(m: str, b: dict) -> bool:
    """Can n papers have these quantiles of m, rounded to two decimals? From ten papers on, each quantile lies between two
    papers of its own."""
    if not all(_number(b[k]) and abs(b[k]) <= TOO_MANY and round(b[k], 2) == b[k] for k in ("p10", "median", "p90")):
        return False
    low, mid, high = (_neighbours(m, b[k], (b["n"] - 1) * t % 10) for k, t in (("p10", 1), ("median", 5), ("p90", 9)))
    return any(x[1] <= y[0] and y[1] <= z[0] for x in low for y in mid for z in high)


def _papers(n, least=1, most=math.inf) -> bool:
    """A number of papers: whole, at least `least` and at most `most`."""
    return isinstance(n, int) and not isinstance(n, bool) and least <= n <= most


def profile_problem(p) -> Optional[str]:
    """None if p holds every measurement of the bands as profile() writes it, else a description. Dropping a
    malformed value would hide the error, since the bands would then describe fewer papers than they name."""
    if not isinstance(p, dict):
        return "not a table"
    for m in BANDED:
        if m not in p:
            return f"no {m!r}"
        of_nothing = m.endswith("_per_1000") and p["main_prose_words"] == 0       # then the rate is null
        if not (p[m] is None if of_nothing else _fits(m, p[m]) or p[m] is None and m in MAY_BE_NULL):
            return f"{m!r} is {repr(p[m])[:40]}"
    if not isinstance(p.get("intro_has_list"), bool):
        return f"'intro_has_list' is {repr(p.get('intro_has_list'))[:40]}"
    return None if p.get("venue") is None or isinstance(p["venue"], str) else "its venue is not a name"


def build_bands(profiles: list) -> dict:
    bands = {"script_version": SCRIPT_VERSION, "n_papers": len(profiles),
             "papers": [{k: p.get(k) for k in ("key", "arxiv", "venue", "year", "type", "file")} for p in profiles],
             "metrics": {}}
    for m in BANDED:
        xs = [p[m] for p in profiles if _number(p.get(m))]
        if len(xs) >= MIN_PAPERS:
            bands["metrics"][m] = {"p10": _q(xs, .1), "median": _q(xs, .5), "p90": _q(xs, .9), "n": len(xs)}
    # intro_has_roadmap stays in the profile but gets no band: outlines take too many forms
    # (a subsection, an enumerated list, pointers inside the contributions) for a regex.
    for b in ("intro_has_list",):
        xs = [p[b] for p in profiles if b in p]
        bands["metrics"][b] = {"share_true": round(sum(xs) / len(xs), 3) if xs else None, "n": len(xs)}
    by_venue = {}
    for p in profiles:
        by_venue.setdefault(venue_family(p.get("venue")), []).append(p)
    bands["by_venue"] = {}
    for v, ps in sorted(by_venue.items()):
        if not v:
            continue
        bands["by_venue"][v] = {}
        for m in VENUE_METRICS:
            xs = [q[m] for q in ps if _number(q.get(m))]
            if xs and m in bands["metrics"]:
                bands["by_venue"][v][m] = {"min": min(xs), "max": max(xs), "n": len(xs)}
    return bands


def bands_problem(bands) -> Optional[str]:
    """None if the bands table and its second group have every field compare() and the report use, with quantiles that so
    many papers can have, else a description. Each measure is judged by itself; whether the measures go together is not."""
    problem = _group_problem(bands)
    if problem or "recent" not in bands:
        return problem
    problem = _group_problem(bands["recent"]) or (
        None if isinstance(bands["recent"].get("title"), str) else "no 'title'")
    return f"second group: {problem}" if problem else None


def _group_problem(bands) -> Optional[str]:
    if not isinstance(bands, dict) or not isinstance(bands.get("metrics"), dict) or not bands["metrics"]:
        return "no 'metrics' table"
    if not _papers(bands.get("n_papers"), MIN_PAPERS):
        return f"no 'n_papers', or fewer than {MIN_PAPERS}"
    papers = bands["n_papers"]
    for m, b in bands["metrics"].items():
        if m not in BANDED and m != "intro_has_list":
            return f"unknown metric {m!r}"
        if not isinstance(b, dict) or not _papers(b.get("n"), MIN_PAPERS, papers):
            return f"metric {m!r} does not say from how many of the papers it comes ({MIN_PAPERS} or more)"
        if m == "intro_has_list":
            share, n = b.get("share_true"), b["n"]
            if set(b) != {"share_true", "n"} or not (_number(share) and 0 <= share <= 1 and round(round(share * n) / n, 3) == share):
                return f"metric {m!r} is not a share of the papers and their number"
            continue
        if set(b) != {"p10", "median", "p90", "n"}:
            return f"metric {m!r} does not have just the fields p10, median, p90 and n"
        if not _band_fits(m, b):
            return f"metric {m!r} lacks p10/median/p90 that {b['n']} papers can have for that measure"
    by_venue = bands.get("by_venue", {})
    if not isinstance(by_venue, dict):
        return "'by_venue' is not a table"
    for v, ranges in by_venue.items():
        if v not in VENUES.values() or not isinstance(ranges, dict):
            return f"venue {v!r} is unknown or not a table"
        for m, r in ranges.items():
            if m not in VENUE_METRICS or m not in bands["metrics"]:
                return f"venue {v!r} has a range for {m!r}, which is not compared by venue or has no band"
            if (not isinstance(r, dict) or set(r) != {"min", "max", "n"} or not all(_fits(m, r[k]) for k in ("min", "max"))
                    or not _papers(r["n"], 1, papers) or r["min"] > r["max"] or r["n"] == 1 and r["min"] != r["max"]):
                return f"venue {v!r} metric {m!r} lacks min/max/n that its papers can have"
    for m in VENUE_METRICS:
        ranges, b = [r[m] for r in by_venue.values() if m in r], bands["metrics"].get(m)
        if sum(r["n"] for r in ranges) > (b or {"n": 0})["n"]:
            return f"the venues have more papers with {m!r} than the group"
        for k, t in (("p10", 1), ("median", 5), ("p90", 9)) if b else ():
            before, at = divmod((b["n"] - 1) * t, 10)            # so many papers lie before the quantile, and one more
            if (sum(r["n"] if r["max"] < b[k] else r["min"] < b[k] for r in ranges) > before + bool(at)   # unless it is a paper
                    or sum(r["n"] if r["min"] > b[k] else r["max"] > b[k] for r in ranges) > b["n"] - 1 - before):
                return f"the venues have more papers on one side of the {k} of {m!r} than the group"
    return None


def _against(m: str, v, group: dict, vname: str) -> tuple:
    """(side, text, whether the range of the venue decided) of one value against one group of papers. The side is
    1 above the range that decides, -1 below it (0 for a habit, where a low value is no concern), 0 inside."""
    band = group["metrics"][m]
    if m == "intro_has_list":
        return 0, f"{band['share_true']:.0%} of {band['n']} papers", False
    lo, hi = band["p10"], band["p90"]
    side = 1 if v > hi else -1 if v < lo and m not in UPPER_ONLY else 0
    text = f"median {band['median']}, 10-90% range [{lo}, {hi}]"
    r = group.get("by_venue", {}).get(vname, {}).get(m)
    if r:
        pooled = "inside" if lo <= v <= hi else ("below" if v < lo else "above")
        text += f" ({pooled}), {vname} range [{r['min']}, {r['max']}] (n={r['n']})"
        side = 1 if v > r["max"] else -1 if v < r["min"] else 0
    return side, text, bool(r)


def compare(prof: dict, bands: dict, venue: str | None = None) -> list:
    """Rows (status, metric, message). A value is a CANDIDATE when it lies above the 10-90% band of the exemplars and
    of the second group, if the file has one, or below both (never for UPPER_ONLY habits); between two bands it is
    not unusual. With a venue, the VENUE_METRICS are judged against that venue's observed range instead, and the
    pooled position is reported alongside; every other measure keeps its pooled band. A measure, or such a range, that
    a group lacks gives INFO with a note: the pooled band never takes the place of a venue that was asked for."""
    vname, recent = venue_family(venue), bands.get("recent")
    groups = [("exemplars", bands)] + ([(recent["title"], recent)] if recent else [])
    out = []
    for m in dict.fromkeys(m for _, g in groups for m in g["metrics"]):
        v = prof.get(m)
        having = [(title, g) for title, g in groups if m in g["metrics"]]
        if v is None and m != "intro_has_list":
            continue
        asked = vname if m in VENUE_METRICS else ""
        seen = [(title, *_against(m, v, g, asked)) for title, g in having]
        lacking = [f"{title}: not measured" for title, g in groups if m not in g["metrics"]]
        if asked:
            lacking += [f"no {vname} range for the {title}" for title, _, _, by_venue in seen if not by_venue]
        flagged = not lacking and {side for _, side, _, _ in seen} in ({1}, {-1})
        parts = [f"{title}: {text}" for title, _, text, _ in seen] + lacking
        out.append(("CANDIDATE" if flagged else "INFO", m,
                    f"{m} = {v}; " + "; ".join(parts + ["not judged"] * bool(lacking))))
    return out


def say(text: str) -> None:
    """Print and flush, so that an error of the output stream is met here and not when Python ends."""
    try:
        print(text, flush=True)
    except OSError:
        with contextlib.suppress(OSError, ValueError):       # what is left in the buffer goes nowhere
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        raise


def write_file(path: Path, text: str, first=lambda: None) -> None:
    """Write the file in one step. All of it is ready beside the old one before `first` is called, and takes its place
    after that: an error on the way, also in `first`, leaves the old file as it was. A device or a pipe is written to
    directly, after `first`."""
    data = text.encode("utf-8")
    if path.exists() and (not path.is_file() or path.absolute().parts[1:2] in (("dev",), ("proc",))):
        first()
        path.write_bytes(data)
        return
    target, made = path.resolve(), False                 # the file itself where the path is a link
    part = target.with_name(f"{target.name}.{os.getpid()}.part")
    try:
        with part.open("xb") as f:
            made = True
            f.write(data)
        if target.exists():
            shutil.copymode(target, part)
        first()
        os.replace(part, target)
    except BaseException:
        if made:
            part.unlink(missing_ok=True)
        raise


def report(rows: list, bands: dict, notes: list) -> str:
    n_c = sum(r[0] == "CANDIDATE" for r in rows)
    second = f" and {bands['recent']['n_papers']} {bands['recent']['title']}" if "recent" in bands else ""
    return "\n".join([
        f"# Prose metrics vs {bands['n_papers']} Big Four exemplars{second} (script {SCRIPT_VERSION})\n",
        f"CANDIDATE {n_c}  INFO {len(rows) - n_c}\n",
        *(f"- [{status}] {msg}" for status, _, msg in sorted(rows, key=lambda r: r[0] != "CANDIDATE")),
        *(f"- not counted, read as a note before the first section ({words(x)} words): \"{x[:80]}{'...' * (len(x) > 80)}\""
          for x in notes),
        "\nA CANDIDATE is a signal to look at, not a rule. Submission caps (for example the 200-word JASA abstract) are "
        "checked by latex_audit.py, not here."])


def built_bands(files: list, recent_of: Path | None, title: str) -> dict:
    """The bands of these profiles, as the second group of recent_of if it is given. ValueError or OSError when a
    file cannot be used, so that nothing incomplete is written."""
    if len(files) < MIN_PAPERS:
        raise ValueError(f"{len(files)} profiles, but the bands need {MIN_PAPERS} papers or more")
    profs = []
    for f in files:
        p = json.loads(f.read_text(encoding="utf-8"))
        problem = profile_problem(p)
        if problem:
            raise ValueError(f"{f}: not a profile written by --json-out ({problem})")
        profs.append(p)
    bands = build_bands(profs)
    if recent_of:
        base = json.loads(recent_of.read_text(encoding="utf-8"))
        problem = _group_problem(base)
        if problem:
            raise ValueError(f"{recent_of}: {problem}")
        bands = {**base, "recent": {"title": title, **bands}}
    problem = bands_problem(bands)
    if problem:
        raise ValueError(problem)
    return bands


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--main", type=Path)
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--bands", type=Path)
    ap.add_argument("--build-bands", nargs="+", type=Path)
    ap.add_argument("--recent-of", type=Path, help="with --build-bands: put the new bands into this file as its "
                                                   "second group")
    ap.add_argument("--title", default="recently accepted papers", help="with --recent-of: what the group is")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--venue", help="AoS, JRSS-B, JASA or Biometrika: judge the measures of VENUE_METRICS by the range of "
                                    "that venue")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if a.build_bands:
        try:
            text = json.dumps(built_bands(a.build_bands, a.recent_of, a.title), indent=1, ensure_ascii=False,
                              allow_nan=False)
            write_file(a.out, text) if a.out else say(text)
        except (OSError, ValueError, RecursionError) as exc:
            print(f"error: no bands written: {exc}", file=sys.stderr)
            return 2
        return 0
    if not a.main or not a.main.is_file():
        print("error: --main FILE is required and must be a file", file=sys.stderr)
        return 2
    if a.bands:                                          # every input is read before anything is written
        try:
            bands = json.loads(a.bands.read_text(encoding="utf-8"))
            problem = bands_problem(bands)
            if problem:
                raise ValueError(problem)
        except (OSError, ValueError, RecursionError) as exc:
            print(f"error: unusable --bands file: {exc}", file=sys.stderr)
            return 2
        if a.venue and not venue_family(a.venue):
            print(f"error: unknown --venue {a.venue!r}; use AoS, JRSS-B, JASA or Biometrika, or omit --venue "
                  "for the pooled comparison", file=sys.stderr)
            return 2
    try:
        prof = profile(a.main)
        text = json.dumps(prof, indent=1, ensure_ascii=False, allow_nan=False)
        if not a.json_out:
            say(report(compare(prof, bands, a.venue), bands, prof["front_notes"]) if a.bands else text)
        else:                                            # the file takes its place only when the report is out
            said = report(compare(prof, bands, a.venue), bands, prof["front_notes"]) if a.bands else ""
            write_file(a.json_out, text, (lambda: say(said)) if said else (lambda: None))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
