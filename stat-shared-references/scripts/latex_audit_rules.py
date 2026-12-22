"""
latex_audit_rules.py — venue profiles and warning patterns for latex_audit.py.

Data only. No logic except small helpers tightly coupled to the data shape.
Edit this file to add a venue or to refine a regex catalog. Do not move the
rules into the audit script body; that is what `rules_digest` watches.

Rules versioning:
    Bump `RULES_VERSION` (semver) when behavior changes. The script also emits
    a `rules_digest` automatically; the two together pin provenance.
"""

import re

# 1.4.0: venue profiles state the page rules themselves (type size, line pitch, lines per page, margins, pages)
#        instead of the commands that produce them; substitutes for BibTeX fields; names of TeX's own inputs
# 1.5.0: required fields for BibTeX and for biblatex, without substitutes; the paper types of JASA; the abstract
#        has a maximum only; paper names; @string names of the styles; commands that print nothing or take no key
RULES_VERSION = "1.5.0"


# ---------------------------------------------------------------------------
# Citation worklist (item ③): preprint / venue-upgrade and year sanity
# ---------------------------------------------------------------------------
#
# Mechanical bib-hygiene signals. The actual title/author/year/venue
# verification is JUDGMENT owned by stat-positioning-and-claims (web lookup of
# every LOAD-BEARING citation, not a sample). These patterns only surface
# entries worth a human look; preprint flags are heuristic CANDIDATE and never
# affect the exit code.

# An entry whose journal/note/howpublished/series mentions one of these, or
# that carries an eprint field, is likely a preprint that may now have a
# published version (the "venue upgrade").
ARXIV_MARKERS = [
    r"arxiv",
    r"\bpreprint\b",
    r"in preparation",
    r"manuscript in prep",
    r"under review",
    r"submitted\b",
]

# A plausible 4-digit publication year. A present-but-malformed year is flagged
# (heuristic CANDIDATE, because "forthcoming"/"in press" are legitimate).
PLAUSIBLE_YEAR_RE = re.compile(r"^(18|19|20)\d{2}$")


# ---------------------------------------------------------------------------
# Log warning catalog
# ---------------------------------------------------------------------------
#
# Each entry: (regex_pattern, severity, finding_id, fix_hint).
# Severity is one of CRITICAL, HIGH, MEDIUM, LOW.
#
# These match lines in main.log produced by latex/latexmk. Matches are
# emitted as mechanical findings with status WARN (severity MEDIUM/LOW) or
# FAIL (severity HIGH/CRITICAL).

LOG_FILE_NOT_FOUND = r"! LaTeX Error: File `([^']+)' not found"

LOG_WARNING_PATTERNS = [
    (
        r"There were undefined references\.",
        "HIGH",
        "log_undefined_references",
        "Run pdflatex twice or fix the unresolved \\ref / \\eqref.",
    ),
    (
        r"Reference `([^']+)' on page (\d+) undefined",
        "HIGH",
        "log_undefined_reference_specific",
        "Add the missing \\label or correct the \\ref key.",
    ),
    (
        r"Citation `([^']+)' on page (\d+) undefined",
        "HIGH",
        "log_undefined_citation_specific",
        "Add the BibTeX entry or correct the \\cite key.",
    ),
    (
        r"There were multiply-defined labels\.",
        "HIGH",
        "log_multiply_defined_labels",
        "Rename or remove the duplicate \\label.",
    ),
    (
        r"Label `([^']+)' multiply defined",
        "HIGH",
        "log_multiply_defined_label_specific",
        "Rename one of the conflicting \\label uses.",
    ),
    (
        LOG_FILE_NOT_FOUND,
        "CRITICAL",
        "log_file_not_found",
        "Generate or correctly path the missing file.",
    ),
    (
        r"Overfull \\hbox \(([0-9.]+)pt too wide\)",
        "MEDIUM",
        "log_overfull_hbox",
        "Break the long URL, formula, or word; or accept if <10pt and rare.",
    ),
    (
        r"Missing character: There is no",
        "MEDIUM",
        "log_missing_character",
        "Switch to a Unicode-aware font or escape the offending character.",
    ),
    (
        r"Package natbib Warning: Citation `([^']+)' undefined",
        "HIGH",
        "log_natbib_citation_undefined",
        "Add the BibTeX entry or correct the \\citep / \\citet key.",
    ),
]


# ---------------------------------------------------------------------------
# Venue profiles
# ---------------------------------------------------------------------------
#
# A profile states what the journal asks of the page, not which LaTeX command
# produces it, so that the journal's own template passes. Each venue is a dict:
#   {
#     "name": str, "paper_type": the kind of paper whose limits it holds,
#     "source": where the rules were read, "checked": the date,
#     "documentclass": class name,
#     "required_packages": packages the instructions name,
#     "layout": {
#       "paper_in": (width, height) in inches,
#       "font_pt": size of the body text,
#       "min_stretch": smallest line stretch that counts as double spacing in the source,
#       "min_pitch_ratio": the same on the page: line pitch over type size,
#       "lines_per_page": the journal's own description of double spacing,
#       "departure_share": share of the lines of text that may miss size or spacing before it is a FAIL,
#       "spacing_note": what the journal says about it,
#       "margin_floor_in": narrowest margin that passes, "margin_note": what the journal says about it,
#       "max_pages", "pages_include", "pages_hint": the length rule, "other_limits": those of the other paper types,
#     },
#     "abstract_max_words": int,
#   }
# Every value of the journal is marked as a rule in the Submission Facts of stat-venue-checklists.md; a test
# compares the two. min_stretch, min_pitch_ratio, departure_share and margin_floor_in are thresholds of this
# script, not of the journal.

_JASA_LAYOUT = {
    "paper_in": (8.5, 11.0),
    "font_pt": 12,
    # \doublespacing is 1.667, 1.618 and 1.655 at 10, 11 and 12pt; \onehalfspacing is at most 1.25.
    # At 12pt a stretch of 1.6 puts lines 23.2pt apart, a ratio of 1.93.
    "min_stretch": 1.6,
    "min_pitch_ratio": 1.91,
    # The instructions define double spacing as 26 lines of text per page. \doublespacing with 1-inch
    # margins gives 27, so a small excess is a note, not a failure.
    "lines_per_page": 26,
    # Long captions and algorithms are single-spaced in many papers, so a few pages make a warning.
    "departure_share": 0.2,
    "spacing_note": "JASA asks for 12pt type and double spacing, and its template keeps both through the references.",
    # No number is stated; the template says 1 inch and its own top margin measures 0.8.
    "margin_floor_in": 0.75,
    "margin_note": "JASA asks for sufficient margins, and its template aims at 1 inch all around.",
    "max_pages": 35,
    "pages_include": "the title page, abstract, figures, tables and references",
    "pages_hint": "Move proofs and other supporting material to a separate, anonymous supplement file.",
    "other_limits": " An ACS short communication (--venue jasa-acs-short) may have 25, a review (jasa-review) 50.",
}
_JASA = {
    "name": "JASA",
    "paper_type": "regular paper",  # of Theory and Methods, or of Applications and Case Studies
    "source": "tandfonline.com instructions for authors (uasa20) and the LaTeX template linked there",
    "checked": "2026-12-21",
    "documentclass": "article",
    "required_packages": ["natbib"],
    "layout": _JASA_LAYOUT,
    "abstract_max_words": 200,
}


def _paper_type(profile: dict, paper_type: str, max_pages: int) -> dict:
    return {**profile, "paper_type": paper_type,
            "layout": {**profile["layout"], "max_pages": max_pages, "other_limits": "",
                       "pages_include": "figures, tables and references"}}


VENUE_PROFILES = {
    "jasa": _JASA,
    "jasa-acs-short": _paper_type(_JASA, "short communication in Applications and Case Studies", 25),
    "jasa-review": _paper_type(_JASA, "review article for the Reviews section", 50),
}

# Paper by the names that LaTeX's classes and the geometry package use: (width, height) in inches.
PAPER_SIZES = {
    "letterpaper": (8.5, 11.0), "letter": (8.5, 11.0), "legalpaper": (8.5, 14.0), "legal": (8.5, 14.0),
    "executivepaper": (7.25, 10.5), "executive": (7.25, 10.5), "a4paper": (8.27, 11.69), "a4": (8.27, 11.69),
    "a5paper": (5.83, 8.27), "a5": (5.83, 8.27), "b5paper": (6.93, 9.84), "b5": (6.93, 9.84),
}

# Files that \input finds in the TeX distribution, not next to the paper.
TEX_TREE_INPUTS = ("glyphtounicode", "glyphtounicode.tex", "xy", "xypic", "epsf", "epsf.tex", "psfig", "pstricks",
                   "tikz", "pgf", "amssym", "amssym.def", "amssym.tex", "random", "random.tex")

IMAGE_EXTENSIONS = ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps", ".PDF", ".PNG", ".JPG", ".JPEG", ".EPS", ".mps")


# ---------------------------------------------------------------------------
# Required fields of bibliography entries
# ---------------------------------------------------------------------------
#
# Used by the completeness check of cited entries. "a|b": either field will do. BibTeX: the list in its manual
# (btxdoc). biblatex: the mandatory fields of its manual, with the old field names that it accepts. The types that
# neither manual gives fields for are not audited, and the report names them.

BIBTEX_REQUIRED_FIELDS = {
    "article": ["author", "title", "journal", "year"],
    "book": ["author|editor", "title", "publisher", "year"],
    "booklet": ["title"],
    "inbook": ["author|editor", "title", "chapter|pages", "publisher", "year"],
    "incollection": ["author", "title", "booktitle", "publisher", "year"],
    "inproceedings": ["author", "title", "booktitle", "year"],
    "conference": ["author", "title", "booktitle", "year"],
    "manual": ["title"],
    "mastersthesis": ["author", "title", "school", "year"],
    "phdthesis": ["author", "title", "school", "year"],
    "misc": [],
    "proceedings": ["title", "year"],
    "techreport": ["author", "title", "institution", "year"],
    "unpublished": ["author", "title", "note"],
}
BIBLATEX_REQUIRED_FIELDS = {
    "article": ["author", "title", "journaltitle|journal", "date|year"],
    "book": ["author|editor", "title", "date|year"],
    "mvbook": ["author|editor", "title", "date|year"],
    "inbook": ["author", "title", "booktitle", "date|year"],
    "booklet": ["author|editor", "title", "date|year"],
    "collection": ["editor", "title", "date|year"],
    "mvcollection": ["editor", "title", "date|year"],
    "incollection": ["author", "title", "booktitle", "date|year"],
    "manual": ["title", "date|year"],
    "misc": ["title"],
    "online": ["title", "doi|eprint|url"],
    "electronic": ["title", "doi|eprint|url"],
    "www": ["title", "doi|eprint|url"],
    "patent": ["author", "title", "number", "date|year"],
    "proceedings": ["title", "date|year"],
    "mvproceedings": ["title", "date|year"],
    "inproceedings": ["author", "title", "booktitle", "date|year"],
    "conference": ["author", "title", "booktitle", "date|year"],
    "report": ["author", "title", "type", "institution", "date|year"],
    "techreport": ["author", "title", "institution|school", "date|year"],
    "thesis": ["author", "title", "type", "institution|school", "date|year"],
    "phdthesis": ["author", "title", "institution|school", "date|year"],
    "mastersthesis": ["author", "title", "institution|school", "date|year"],
    "unpublished": ["author", "title", "date|year"],
}
# The styles print an article's note after its title, so a working paper without a journal can still be found.
BIB_JOURNAL_SUBSTITUTE = "note"

# @string names that BibTeX's usual styles and biber define, and those that only the styles do, some styles aside. A
# .bst beside the paper is read instead.
BIB_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
BIBTEX_JOURNALS = ("acmcs", "acta", "cacm", "ibmjrd", "ibmsj", "ieeese", "ieeetc", "ieeetcad", "ipl", "jacm", "jcss",
                   "scp", "sicomp", "tocs", "tods", "tog", "toms", "toois", "toplas", "tcs")
STYLES_WITHOUT_JOURNALS = frozenset((
    "ACM-Reference-Format", "IEEEtran", "IEEEtranM", "IEEEtranMN", "IEEEtranN", "IEEEtranS", "IEEEtranSA", "IEEEtranSN",
    "achemso", "amsalpha", "amsplain", "apacite", "econ", "mnras", "rusnat", "vancouver"))

# Commands with "cite" in their name that set the citations up, or that take text and no key.
CITE_COMMANDS_WITHOUT_KEYS = frozenset((
    "citestyle", "setcitestyle", "bibcite", "citetext", "newcites", "defcitealias", "externalcitedocument",
    "citenamefont", "citereset", "citesetup", "DeclareCiteCommand", "DeclareCiteAlias", "DeclareMultiCiteCommand",
    "DeclareCitePunctuationPosition", "RenewCiteCommand", "AtEveryCite", "AtEveryCitekey", "AtNextCite",
    "AtNextCitekey", "mkbibcite"))

# Commands that print nothing themselves, for counting words. The text that follows a font command prints.
SILENT_COMMANDS = (
    "noindent", "indent", "leavevmode", "protect", "relax", "ignorespaces", "unskip", "centering", "raggedright",
    "begingroup", "endgroup", "bgroup", "egroup", "nobreak", "allowbreak", "nolinebreak", "newpage", "clearpage",
    "smallskip", "medskip", "bigskip", "hfill", "vfill", "null", "strut", "phantomsection", "sloppy", "boldmath",
    "tiny", "scriptsize", "footnotesize", "small", "normalsize", "large", "Large", "LARGE", "huge", "Huge",
    "rm", "it", "bf", "sf", "tt", "sl", "sc", "em", "normalfont", "rmfamily", "sffamily", "ttfamily", "mdseries",
    "bfseries", "upshape", "itshape", "slshape", "scshape", "singlespacing", "onehalfspacing", "doublespacing")

UNUSED_KEYS_LISTED = 50  # entries never cited make one finding; this many keys are listed in it


# ---------------------------------------------------------------------------
# AI-tell review cues (CANDIDATE only — never affects exit code)
# ---------------------------------------------------------------------------
#
# Line-located cues for stat-style-discipline.md. prose_metrics.py measures the
# rates against the published bands; these patterns say where each hit is.
# Searched outside comments and outside tabular / verbatim blocks, where a dash
# marks an empty cell. "In this section, we ..." and "Here, we ..." openers are
# not listed: an opener that states the content is allowed, and no regex can
# tell it from one that only announces (prose_metrics.py counts openers).

# Em-dash: LaTeX `---` or the Unicode character. At most one per paper, so hits
# are reported only past the allowance, counted over the whole compilation unit;
# past it, every hit is listed so the author chooses which one to keep.
AI_TELL_EM_DASH = r"(?<!-)---(?!-)|\u2014"
AI_TELL_EM_DASH_ALLOWANCE = 1

# Blocks whose content is not body prose. Verbatim-like blocks end at their first
# \end and are blanked first, so nothing inside them opens a block or an \input;
# table blocks may nest.
AI_TELL_VERBATIM_ENVS = ("verbatim", "verbatim*", "Verbatim", "Verbatim*", "lstlisting",
                         "minted", "comment")
AI_TELL_TABLE_ENVS = ("tabular", "tabular*", "tabularx", "tabulary", "longtable", "array")

AI_TELL_PATTERNS = {
    "empty_connective_importantly": r"\bImportantly,",
    "empty_connective_notably": r"\bNotably,",
    "empty_connective_worth_noting": r"\bIt is worth noting that\b",
    "watchword_delve": r"\bdelve\b",
    "watchword_pivotal": r"\bpivotal\b",
    "watchword_landscape": r"\blandscape\b",
    "watchword_underscore": r"\bunderscore\b",
    "watchword_noteworthy": r"\bnoteworthy\b",
    "watchword_leveraging": r"\bleveraging\b",
}


# ---------------------------------------------------------------------------
# Defensive-prose review cues (CANDIDATE only — never affects exit code)
# ---------------------------------------------------------------------------
#
# Line-located cues for stat-style-discipline.md, "Defensive Prose". Only fixed
# wordings are listed; whether a hit is substantive (scope, distinction,
# negative result) is the author's judgment. Plain "not", "only" and "may" are
# deliberately absent: they carry mathematics far more often than defense.
# Matched case-insensitively, across source line breaks and ties, over the same
# masked prose as the AI-tell cues.
_GAP = r"(?:\s|~)+"


def _words(*alternatives: str) -> str:
    return r"\b(?:" + "|".join(a.replace(" ", _GAP) for a in alternatives) + r")\b"


DEFENSIVE_PATTERNS = {
    "disclaimed_claim": _words(
        r"we (?:do not|don't) (?:claim|argue|suggest|assert|contend|mean)",
        r"we are not (?:claiming|arguing|suggesting|asserting)",
        r"we make no claim",
    ),
    "negation_first": _words(r"not (?:merely|simply|just)"),
    "reading_guard": _words(
        r"should not be (?:interpreted|read|construed|taken|viewed|regarded|mistaken)",
        r"(?:is|are) not (?:intended|meant) (?:to|as)",
    ),
    "emphatic_aside": _words(
        r"we (?:emphasi[sz]e|stress|caution|hasten to add) that",
        r"to be clear",
    ),
    "draft_history": _words(
        r"(?:earlier|previous|prior) (?:version|draft)s? of (?:this|the|our) "
        r"(?:paper|manuscript|article|work|appendix|supplement)",
        r"in (?:an|our) (?:earlier|previous|prior) (?:version|draft)",
    ),
}
