"""
citation_lock.py — the one reader of a project's cited_results.lock.md.

Every script that looks into the manifest uses it, so that all of them agree on which rows count: cache_queue_lint.py
(the verification floors), proof_architecture_check.py (the Lock sites of the register) and theory_polish_check.py (a
derivation replaced by a citation). The table is that of citation-purpose-protocol.md, the discipline that of
cited-results-lock-protocol.md: rows are only ever appended, the last one for a site, reference and purpose is in force,
and the directive `replaces: <purpose>` in the bridge column retires a row.

What cannot be read, and a removal that removes nothing, is a problem and not a row: the old row would stay in force, and
a gate that went on would accept what the author has withdrawn.

The file is the same, byte for byte, in stat-theory-skills and stat-writing-skills; tests/test_citation_lock.py holds
its hash.
"""
import posixpath
import re
from pathlib import Path

COLUMNS = 10                             # of the manifest's table
_READ = {1: "reference", 2: "purpose", 7: "verif", 8: "bridge"}     # the columns that are read, by a word of their name
PURPOSES = ("load_bearing", "benchmark_claim", "comparative", "technique_inheritance", "standard_tool",
            "lineage_positioning", "background_motivation", "attribution")
RETIRED = "none"                         # the purpose of the row that records a removal
LEVELS = ("unverified_extract", "source_checked", "independently_checked", "human_signed")      # ascending trust
# The lowest level at which a theorem or a proof of the manuscript may rest on a row (citation-purpose-protocol.md,
# "Verification Gate by Site x Purpose"). The author sign-off asks for more.
PROOF_FLOORS = {"load_bearing": "independently_checked", "standard_tool": "source_checked", "attribution": "source_checked"}
MARK = "TBD"                             # on what is still open in a row; it counts wherever it stands, also inside a path
EMPTY = ("na", "none", "nil", "tbd", "tba", "tbc", "todo", "pending", "unknown", "open", "tk", "xx", "xxx")     # say nothing
_INITIALS_RE = re.compile(r"\b([a-z])\s*[./]\s*(?=[a-z]\b)", re.I)       # "n/a" and "t.b.d." are one word each
_LATER_RE = re.compile(r"\W*(?:(?:tb[acd]|todo|fixme|xxx)\b|"
                       r"pending\W*(?:\Z|(?<=[,;:.(])|(?:check|confirm|lookup|reply|review|verif))|"
                       r"to\s+do\W*\Z|to\s+be\s+(?:add|check|complet|confirm|decid|determin|fill|specifie|suppl|verif))")
# Without the mark people leave a blank, a remark or a reminder in plain words. The usual ones are found too, one rule for
# each kind. This is a help and no gate: words that a finished entry may hold as well are left out, so a reminder can pass.
# Do not add a rule for a single phrase.
_INFO = (r"(?:constants?|versions?|variants?|sources?|statements?|numbers?(?!\s+of\b)|numbering|references?|citations?|"
         r"pages?|details?|proofs?|arguments?|notation|bridges?|dependence(?:\s+on\s+\w+)?|exponents?)\b")
_CONDITION = r"(?:assumptions?|conditions?|hypothes[ie]s)\b"
_NOTED = r"(?:" + _INFO + r"|" + _CONDITION + r"|(?:theorems?|lemmas?|results?)\b)"
_WHICH = r"(?:(?:exact|right|correct|explicit|precise|sharp|actual|missing|two-sided|one-sided|page|theorem)\s+)*"
_THE = r"(?:the|an?|its|all|any|their|our|this|which)\s+" + _WHICH + r"(?:[\w-]+\s+)?"                      # "the exact ..."
_SOME = r"(?:" + _THE + r"|" + _WHICH + r")"
_CLAUSE = r"(?:\A|[,;:.()\[\]\u2013\u2014]|(?<!\w)-)\W{0,4}"                # where a clause of the entry begins
_END = r"\s*(?:\Z|[,;:.)\]])"                                               # and where one ends
_THEN = (r"(?=" + _END + r"|\s+(?:here|later|once|at\s+the\s+end|(?:against|from|in|to|with)\s+(?:the\s+)?(?:\w+\s+)?"
         r"(?:book|copy|edition|original|paper|pdf|preprint|published|source))\b)")
_PLACE = (r"(?![^,;.()]*\s(?:in|by|via|with|using|see)\s+(?:our\s+|the\s+)?(?:proof\s+of\s+)?(?:Lemma|Theorem|Proposition|"
          r"Corollary|Section|Appendix|Supplement|Step|S\.?\d))")           # "to be verified in Lemma 3" is no task
# What somebody is asked to do. Mathematics uses the verbs of the second list as well, so there the object decides: "find
# the constant", but not "find the minimizer" or "find the constant by optimizing". Some of them are nouns and adjectives
# too: "state the constants", but not "state dependence" or "correct constant".
_CHECK = (r"(?:(?:(?:re|double|cross)?[- ]?check(?![- ]?(?:loss|function))|(?:re-?)?verify|confirm)(?![\w-])" + _PLACE + r"|"
          r"(?:fill\s+(?:in|out)|clarify|look\s+(?:up|into|for|(?:it|this)\s+up|at\s+the\s+(?:book|paper|source))|ask|"
          r"make\s+sure|see\s+(?:if|whether)|revisit|explain\s+(?:how|the|this|why)|mention|remember|figure\s+out|find\s+out|"
          r"write\s+(?:down|up)|(?:come|get)\s+back\s+to|investigate|reconcile|"
          r"specify(?![^,;:.]*\b(?:as|by|via|through)\b))(?![\w-])|"
          r"(?:e-?mail|contact|consult)(?=\s+(?:the\s+)?(?:co-?)?authors?\b))")
_WORK = (r"(?:(?:add|adapt|adjust|choose|cite|compare|compute|copy|decide|derive|determine|extract|fill|find|fix|get|give|"
         r"insert|justify|locate|pick|pin\s+down|prove|provide|remove|replace|restate|revise|rewrite|select|settle|supply|"
         r"track\s+down|work\s+out|write|write\s+out)\s+" + _SOME + _INFO + _THEN + r"|"
         r"(?:complete|correct|list|match|quote|record|state|update)\s+" + _THE + r"(?:" + _INFO + r"|" + _CONDITION + r")" +
         _THEN + r"|(?:add|cite|decide|determine|fill|find|fix|insert|rewrite|write)(?:\s+(?:it|this))?" + _THEN + r"|"
         r"(?:cite|find|get|locate)\s+" + _SOME + _NOTED + _THEN + r"|"
         r"(?:add|insert)\s+" + _SOME + r"(?:" + _CONDITION + r"|(?:labels?|names?|values?)\b)" + _THEN + r"|"
         r"find\s+an?\s+(?:[\w-]+\s+)?(?:proof|reference|source|version)\b|"
         r"(?:add|choose|decide|extend|fill|insert|show|write)\b[^,;:.()]*\s(?:here|later)(?=" + _END + r")|"
         r"(?:complete|fix|rewrite|write)\s+this\s+(?:cell|entry|line|part|properly|row)\b|"
         r"(?:decide|determine|find|settle|work\s+out)\s+(?:how|if|whether|which)\b|"
         r"(?:choose|decide|pick|select)\s+(?:one(?=" + _END + r")|between\b(?![^,;:.]*\sby\s)))")
_DO = r"(?:" + _CHECK + r"|" + _WORK + r")"
# The same for what is still "to be done"; outside of the first list the word has to end the phrase, unlike "to be chosen in
# advance". What "must be closed" or "has to be specified" may be a condition of the source.
_DONE = (r"(?:(?:(?:re|double|cross)?-?checked|clarified|confirmed|discussed|explained|finali[sz]ed|inserted|investigated|"
         r"looked\s+up|made\s+(?:explicit|precise)|reconciled|resolved|reviewed|revised|revisited|settled|(?:re-?)?verified|"
         r"worked\s+out|(?:re)?written)\b" + _PLACE + r"|(?:added|adapted|argued|compared|completed|converted|copied|corrected|"
         r"decided|derived|done|extracted|filled(?:\s+in)?|found|justified|located|prove[dn]|provided|shown|stated|supplied|"
         r"transcribed|updated)" + _THEN + r")")
_TO_BE_DONE = r"(?:" + _DONE + r"|(?:chosen|computed|determined|matched|specified)" + _THEN + r")"
_DID = (r"(?:added|argued|checked|chosen|compared|completed|computed|constructed|converted|copied|corrected|decided|derived|"
        r"determined|done|extracted|filled(?:\s+in)?|found|handled|identified|justified|known|listed|located|matched|prove[dn]|"
        r"recorded|retrieved|shown|specified|stated|transcribed|updated|verified|written)\b")
_OPEN = (
    # "constant ___", "[ ]", "[VERIFY]", "[AUTHOR: constants]", "form: [bounded / Gaussian]"
    r"(?<![^\W_])_{2,}|_{2,}(?![^\W_])|(?<![\w)\]}])[\[(]\s*(?:\.{3}|\u2026)?\s*[\])]",
    r"(?<![\w)\]}])\[\s*(?:(?:verify|unverified|check(?![- ]?(?:loss|function))|insert|fill|add|confirm|update|ask|cite|"
    r"needs?)\b[^\]]*|authors?\s*(?::|to\b)[^\]]*|(?:ref|year|key|name|note|open|draft|missing|" + _INFO + r")\s*)\]",
    r"(?:\A|[:;,])\s*\[[a-z -]{3,}(?:/|\||\bOR\b)[^\]]{3,}\]\s*(?:\Z|[;,])",
    # "two-sided?", "constant =", "constants ...", "tbd", "TODO: constants", "Theorem X.X", "constants to follow"
    r"\?|[=:]\s*(?:\Z|[,;])|(?<!,)(?<!,\s)(?:\.{3}|\u2026)\s*\Z",
    r"\b(?:t\.?b\.?[acd]|todo|to-do|(?-i:TO\s+DO)|fixme|x{3,}|placeholder|wip|unfinished|half[- ]done)\b|\d\dXX\b|"
    r"(?-i:TODO|FIXME|\A\W*TK\b|\b[XN](?:\.[XYN])+\b)|\bto\s+(?:follow|come|do|complete|finish)" + _END,
    # "missing", "constants missing", "details later", "still unclear", "open question whether it covers arrays"
    r"\A\W*(?:incomplete|illegible|later|missing|pending|in\s+progress)\W*\Z|"
    r"\b" + _NOTED + r"\s*:?\s*(?:(?:is|are)\s+)?(?:still\s+)?(?:illegible|in\s+progress|later|missing|pending|unclear)" + _END +
    r"|\b(?:is|are|still)\s+pending" + _END + r"|\bstill\s+(?:missing|unclear|looking|waiting|checking)\b|"
    r"\A\W*(?:open\s+question|unknown\s+(?:if|whether))\b|\bopen\s+(?:item|issue|task)s?\b",
    # "source not read", "not verified against the book", "constant not yet found", "haven't checked", "unverified"
    r"\b(?:not|never)\s+(?:been\s+)?(?:(?:certain|clear|opened|read|sure)\b|(?:checked|compared|confirmed|decided|done|"
    r"filled\s+in|found|seen|verified|written)(?:\s+(?:it|this))?" + _THEN + r")",
    r"\bnot\s+yet\s+(?:been\s+)?(?:" + _DID + _THEN + r"|(?:clear|sure)\b)|"
    r"\b(?:no\s+" + _SOME + _INFO + r"\s+|not\s+(?:been\s+)?(?:there\b|" + _DID + r")[^,;:.()]*\s)yet\b|"
    r"\b(?:we|I|\A\W*)\s*have\s+not\s+(?:yet\s+)?(?:been\s+)?" + _DID,
    r"\b(?:have|has|had|did|could|was)n['\u2019]t\s+(?:yet\s+)?(?:been\s+)?(?:been\s+able|check|confirm|f[io]u?nd|locat|look|"
    r"open|read|see|verif|writ)|\bdon['\u2019]t\s+(?:forget|know|remember|understand)\b",
    r"\bun(?:checked|clear|confirmed|resolved|sure|verified(?!\s+extract))\b|"
    r"\bundecided(?=" + _END + r"|\s+(?:between|if|whether|which)\b)",
    # "to be added", "must be checked", "needs to be double-checked", "it remains to find the constant"
    r"(?<!assumed\s)(?<!known\s)(?<!required\s)(?<!supposed\s)(?<!shown\s)(?<!proved\s)\bto\s+be\s+" + _TO_BE_DONE,
    r"\b(?:must|should|will)\s+(?:still\s+)?be\s+" + _DONE + r"|"
    r"\b(?:needs?|ha(?:s|ve)|remains?|still|yet)\s+to\s+be\s+" + _TO_BE_DONE.replace("chosen|", "").replace("matched|", ""),
    r"(?:(?:" + _CLAUSE + r"|\b(?:we|I|still|also)\s+)(?:(?:still|also)\s+)?(?:needs?|ha(?:s|ve))|\b(?:still|yet|remains?))"
    r"\s+to\s+" + _DO,
    # "need to show that the class is Donsker", "needs a check", "need the two-sided constant", "citation needed"
    r"(?:" + _CLAUSE + r"(?:still\s+)?|\b(?:we|I)\s+(?:still\s+)?)need\s+to\s+(?:argue|derive|establish|go|open\s+the|prove|"
    r"(?:re)?read|show|think|understand)\b" + _PLACE,
    r"\b(?:needs?\s+(?:an?\s+)?|requires?\s+an?\s+)(?:(?!no\b)[\w-]+\s+)?(?:(?:double|cross|re)?-?check(?:ing)?|"
    r"verification|confirmation|review|work)" + _THEN + r"|"
    r"\bneeds?\s+an?(?:other)?\s+(?:(?:second|closer|fresh)\s+)?(?:look|opinion|pair\s+of\s+eyes|reading)\b|" +
    _CLAUSE + r"(?:still\s+)?(?:needs?|lacks?)\s+" + _SOME + _INFO + _END + r"|"
    r"(?<!no\s)(?<!not\s)\b(?:citation|reference|source|page|number|check|value|verification)s?\s+needed" + _END,
    # "awaiting library copy", "source not available", "which version", "note to self"
    r"\b(?:await(?:s|ing)?|wait(?:ing)?\s+for)\s+(?:the\s+|an?\s+)?(?:authors?|book|copy|confirmation|final|library|new|"
    r"paper|published|reply|version)\b|\b(?:source|paper|book|copy)\s+(?:is\s+)?not\s+available\b|"
    r"\b(?:which|what)\s+" + _NOTED + r"\W*\Z|\b(?:note\s+to\s+self|reminder|before\s+submi(?:ssion|tting))\b",
    # "probably two-sided", "from memory", "I think it is 2"
    r"\b(?:probably(?!\s+approximately)|maybe|perhaps|presumably|iirc|afaik|please)\b|\bfrom\s+memory" + _END + r"|"
    r"(?-i:\bI)\s+(?:believe|guess|recall|remember|suspect|think|(?:do|have)\s+not|(?:only|still)\s+have)\b|" + _CLAUSE +
    r"(?-i:I)\s+(?:am|could|did|do|have|hope|must|need|should|still|want|will)\b",
)
_OPEN_ENTRY_RE = re.compile("|".join(_OPEN), re.I)
_NO_JOB = "".join(r"(?<!\b%s\s)" % x for x in ("able", "allows", "difficult", "easy", "enough", "hard", "how", "possible",
                                               "routine", "simple", "straightforward", "suffices", "sufficient", "used"))
_TASK_RE = re.compile(
    # An instruction opens the entry, a clause of it or a bracket: "check the constants", "Bernstein (insert the constants)".
    _CLAUSE + r"(?:(?:we|I)\s+)?(?:(?:also|still|just|must|should)\s+){0,2}" + _DO + r"|\b(?:and|but|then|first)\s+" + _CHECK +
    # "Constants to check", "bandwidth: to determine", "to verify the constants"; not "easy to check", "to verify tightness".
    r"|" + _CLAUSE + r"to\s+(?:" + _WORK + r"|" + _CHECK + r"(?=" + _END + r"|\s+(?:(?:if|whether)\b|" + _SOME + _NOTED +
    r")))|" + _NO_JOB + r"\bto\s+(?:check|clarify|confirm|double-?check|verify)" + _THEN +
    r"|\bwill\s+(?:still\s+)?(?:" + _DO + r"|(?:add|find|give|provide|supply)\s+" + _SOME + _INFO + r")", re.I)
_NO_TASK_RE = re.compile(           # what the authors do in the text: "(A1), which we state and verify in S.2"
    r"\b(?:we|they|authors?)\s+(?!must|should|need|have|still|will|could|can|do|did)[^,;:.()]*|"
    # and what a clause of purpose introduces: "to verify their condition (B2), note that the loss is Lipschitz"
    r"(?:\A|(?<=[;.]))\W{0,4}to\s+[^,;.]*,(?=\s*(?!and\b|or\b|then\b|" + _DO + r")\w)", re.I)
_NOTHING_RE = re.compile(           # "nothing to check", "no need to specify the law", "there is no uniform statement to prove"
    r"\b(?:nothing|no\s+(?:need|further|more|longer)|there\s+is\s+no)\b[^,;:.()]*\bto\b[^,;:.()]*", re.I)
_KEY_MARK_RE = re.compile(          # in the key of a paper: "smith_TBD", "smith20XX", "smithYYYY", "smith????", "smith<year>"
    r"(?:\A|[\W_])(?:(?:tb[acd]|todo|fixme)\d*|pending|placeholder|year|bibkey|citekey|cite[\W_]?(?:me|this|needed)|"
    r"to[\W_]?(?:add|fill))(?![^\W_])|"
    r"\A(?:unknown|missing|key|ref|cite|author|xx)[\W_]*\d*\Z|x{3,}|y{3,}|(?-i:TODO|FIXME|YEAR|CHECK)|"
    r"(?-i:[a-z0-9](?:TB[AC]|XX|YY|Year))(?![^\W_])|\d\d(?:x{2,}|y{2,})|[?<>\[\]\u2026]|\.{3}|_{3,}|_\Z", re.I)
_TYPE_RE = re.compile(              # the kind of a result, which names none ("thm" in "thm_2"), and words that point nowhere
    r"no|nr|number|label|stable|id|results?|theorems?|thms?|lemmas?|lem|propositions?|props?|corollar(?:y|ies)|cors?|equations?|"
    r"eqs?|eqn|sections?|secs?|definitions?|defs?|claims?|remarks?|rems?|examples?|assumptions?|appendix|app|pages?|pp?|x+|n+|"
    r"the|of|on|for|in|to|by|with|from|and|or|that|this|their|its|see|as|same|some|any|relevant|corresponding|appropriate|"
    r"suitable|right|correct|cited|appear|paper|source|book|above|below|following|unnumbered", re.I)
_VAGUE_RE = re.compile(             # "Lemma B.x", "some lemma in Chapter 8", "a bound on the variance"
    r"(?:\b[A-Z]|\d)\.[xXnN]\b|\A\W*(?:[Ss]ome|[Aa]n?\s+(?=[a-z]))\b")

BIBKEY_RE = re.compile(r"paper:([^\s#;,|`]+)")
_FENCE = r"^ {0,3}(`{3,}(?=[^`\n]*$)|~{3,})[^\n]*$"
_HIDDEN_RE = re.compile(r"<!--.*?-->|" + _FENCE + r".*?^ {0,3}\1[`~]*[ \t]*$", re.S | re.M)        # comments, code blocks
_OPEN_RE = re.compile(r"<!--|" + _FENCE, re.M)
_PIPE_RE = re.compile(r"(?<!\\)\|")      # a "\|" inside a cell is text
_RULE_RE = re.compile(r"\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?")
_REPLACES_RE = re.compile(r"replaces:\s*`?(\w+)`?")
_BLANK_RE = re.compile(r"<[^<>]*>")       # an entry of a template that nobody has filled in
_FORM_BLANK_RE = re.compile(             # the same beside other text, where "<" and ">" may be those of a formula or of HTML
    r"<(?!(?:alpha|beta|gamma|delta|eps(?:ilon)?|zeta|eta|theta|kappa|lambda|rho|sigma|tau|phi|chi|psi|omega|"
    r"su[bp]|code|span|strong)\b)"
    r"(?:[a-z]{3,}|to)(?:[\s,/-]+[\w-]+)*>|=\s*<\w+>")
_PAPER_RE = re.compile(r"paper:([^\s#;,]+)(?:#(.*))?")       # its key, and a result in it
_FORM_RE = re.compile(r"form:(.*)", re.I)
_NO_BRIDGE_RE = re.compile(r"[-\u2010-\u2015\s]+|[^\w?\[\]]*(?:n\s*[./]?\s*a|none|nil)[^\w?\[\]]*", re.I)       # a dash, "n/a"
_RELATION_RE = re.compile(r"(?:relation:\s*)?`?(?:exact|special[ -]case|variant)`?", re.I)
_OBLIGATION_RE = re.compile(r"[^#<>]*\w[^#<>]*#O\d+")        # with the path of its package
_ENDING = r"\.(?:markdown|[a-z][a-z0-9]{1,4}|[rm](?!\.[a-z0-9]))(?![a-z0-9])"
_FILE_RE = re.compile(               # a name with an ending has no place in a form: "Lemma 2.docx", "p.md#O1", "norm.pdf(x)"
    r"PROOF_PACKAGE|#\s*O\s*\d|"
    r"\.(?:md|markdown|tex|pdf|ps|djvu|txt|rtf|docx?|odt|html?|rmd|qmd|rnw|org|rst|py|ipynb|jl|nb|lean|sty|bib|json|ya?ml|csv|xlsx?|"
    r"(?<=[\w)\]]\.)[rm](?!\.[a-z0-9]))(?![a-z0-9])|"
    # Any other ending behind a name of two characters or more; not "i.i.d", "(w.r.t. x)", "Section 12.ii"
    r"(?:[)\]]|(?<![^\s.,;/()\[\]])(?=[^\s.,;/()\[\]]*[^\s.,;/()\[\]\d])[^\s.,;/()\[\]]{2,})" + _ENDING, re.I)
_ABBREVIATED_RE = re.compile(r"\b(?:[a-z]\.){2,}", re.I)      # "s.e.m." does not end like "check.m"
_NAME_END_RE = re.compile(r"(?:#O\d+|" + _ENDING + r"(?:#O\d+)?)(?!\.?[a-z0-9])", re.I)
_MEANT_RE = re.compile(r"\breplace[sd]?\s*:|\breplace[sd]?\b.*\b(?:%s)\b" % "|".join(p.replace("_", "[_ -]") for p in PURPOSES),
                       re.I)             # a directive, or what is likely meant as one: "replaces the comparative claim"


def rank(level: str) -> int:
    """The place of a verification level in LEVELS; -1 for one that is not there."""
    level = level.strip().strip("`")
    return LEVELS.index(level) if level in LEVELS else -1


def is_empty(cell: str) -> bool:
    """Does the cell say nothing? So it is with a dash or a line to be filled in, "___", with "n/a" or "TBD (which one?)",
    and with a blank of the template, "<result_id>"."""
    said = _INITIALS_RE.sub(r"\1", _BLANK_RE.sub(" ", cell).lower().replace("_", " "))
    return bool(_LATER_RE.match(said)) or all(w in EMPTY for w in re.findall(r"\w+", said))


def is_unfinished(entry: str) -> bool:
    """Is something in the entry marked as open ("Bernstein, constants TBD"), or is it a blank or a usual reminder ("constants
    ___", "check the tail constant against the source")? Whether a finished entry is right, only a reader can say."""
    if MARK in entry or is_empty(entry) or _FORM_BLANK_RE.search(entry):
        return True
    entry = re.sub(r"(?<!_)__(\w(?:[^_]*\w)?)__(?!_)", r"\1", entry)         # words in bold type
    plain = _NOTHING_RE.sub("none", re.sub(r"(?<=[^\W_])_(?=[^\W_])", " ", entry))
    return bool(_OPEN_ENTRY_RE.search(plain) or _TASK_RE.search(_NO_TASK_RE.sub(" ", plain)))


def names_result(entry: str) -> bool:
    """Does the entry say which result of a paper is meant? By a number, a letter or a name: "thm_2", "Theorem A", "Bernstein
    inequality", "central limit theorem", "hoeffding1963/thm_2" as in the cache. The kind of a result names none, nor do words
    that point nowhere: "theorem", "Thm. <number>", "the relevant theorem"."""
    if is_unfinished(entry) or _BLANK_RE.search(entry) or _VAGUE_RE.search(entry) or any(map(is_empty, entry.split("/"))):
        return False
    label = _INITIALS_RE.sub(r"\1", entry.replace("_", " ")).rsplit("/", 1)[-1]     # "N/A" is one word
    label = re.sub(r"\A\W*(?:the|an?)\s+(?=\w)|['\u2019]s\b", "", label, flags=re.I)
    return any(w.lower() not in EMPTY and not _TYPE_RE.fullmatch(w) for w in re.findall(r"[^\W\d_]+|\d+", label))


def _without_names(text: str) -> str:
    """The text with "there" in the place of each file: a file is a name, whatever words it holds."""
    def there(m):
        word, ends = m.group(), [x.end() for x in _NAME_END_RE.finditer(m.group())]
        bold = word[:len(word) - len(word.lstrip("_"))]         # "__p.md__"
        return bold + "there" + word[ends[-1]:] if ends else word
    return re.sub(r"[^\s,]+", there, text)


def _parts(cell: str) -> list:
    """The parts of a cell that say something; they stand between semicolons."""
    return [p for p in (x.strip().strip("`").strip() for x in cell.split(";")) if p]


def _reference_problem(ref: str) -> str:
    """What is wrong with one reference, "paper:<bibkey>#<result_id>" or "paper:<bibkey>"; "" when nothing is."""
    m = _PAPER_RE.fullmatch(ref)
    if not m or is_empty(m.group(1)) or MARK in m.group(1) or _KEY_MARK_RE.search(m.group(1)):
        return f"the reference '{ref}' does not name a paper: 'paper:<bibkey>#<result_id>' with the key filled in"
    if "paper:" in (m.group(2) or ""):
        return f"'{ref}' holds two references; a semicolon separates them"
    if m.group(2) is not None and not names_result(m.group(2)):
        return (f"the reference '{ref}' does not say which result is meant: 'paper:<bibkey>#<result_id>' with its number, its "
                "letter or its name")
    return ""


def entries(cell: str) -> list:
    """The entries of a cell that say something; they stand between commas and semicolons. The register's column Sources is
    read with this function everywhere, so that a path cannot be read in two ways."""
    return [x for x in (x.strip().strip("`").strip() for x in re.split("[;,]", cell)) if not is_empty(x)]


def obligations(text: str) -> set:
    """The entries that name a package obligation, "PROOF_PACKAGE_x.md#O1", each with its whole path. One that is written in
    another way is returned as it is, so that it matches no obligation."""
    return {posixpath.normpath(x) for x in entries(text) if re.search(r"#\s*O\s*\d", x, re.I)}


def proof_gaps(row: dict) -> list:
    """What the row lacks before a theorem or a proof of the manuscript may rest on it. That the source states the result,
    and that the form or the relation given there is right, only a reader can say."""
    purpose, floor = row["purpose"], PROOF_FLOORS.get(row["purpose"])
    if floor is None:
        return [f"no proof may rest on the purpose '{purpose}'"]
    out = [f"it is at the level '{row['level']}', and a proof needs '{floor}'"] if rank(row["level"]) < rank(floor) else []
    refs = _parts(row["reference"])
    if not refs or any("#" not in ref or _reference_problem(ref) for ref in refs):
        out.append(f"its reference '{row['reference']}' does not name a result ('paper:<bibkey>#<result_id>')")
    parts = _parts(row["bridge"])
    forms = {p: m.group(1).strip() for p, m in zip(parts, map(_FORM_RE.fullmatch, parts)) if m}
    tool = purpose == "standard_tool"
    if tool and all(map(is_empty, forms.values())):
        out.append("its bridge column does not say which form of the tool is used "
                   "('form: <constants, dimension, dependence>', as a part of its own between semicolons)")
        parts = [p for p in parts if p not in forms]
    named = [p for p in parts if tool and p in forms and _FILE_RE.search(_ABBREVIATED_RE.sub(".", forms[p]))]
    if named:                                           # no script can tell "Proof of Theorem 2/p.md" from "the bound of drafts/p.md"
        out.append("its 'form:' names a file (an obligation, or a name with an ending): '%s'. The form itself is written out in "
                   "words and formulas, and a file is named in a part of its own, after a semicolon" % "', '".join(named))
    credits, open_ = obligations(row["bridge"]), []
    for part in parts:                                  # all of them: "form: independent summands; two-sided constant TBD"
        said = forms.get(part, part)
        if part in named or _NO_BRIDGE_RE.fullmatch(said) and not (tool and part in forms):
            continue                                    # reported above, or an entry that there is no bridge: "n/a", a dash
        if MARK in part or is_unfinished(_without_names(said)):
            open_.append(part)
    if open_:
        out.append(f"its bridge column still has something that is open ({MARK}), blank or to be checked: '%s'"
                   % "', '".join(open_))
    if purpose == "attribution" and not (
            any(map(_RELATION_RE.fullmatch, parts)) and credits and all(map(_OBLIGATION_RE.fullmatch, credits))):
        out.append("its bridge column does not give the relation (exact, special-case or variant) and the package "
                   "obligation, separated by a semicolon ('variant; PROOF_PACKAGE_x.md#O1')")
    return out


def _cells(line: str) -> list:
    """The cells of a table line. The pipes at its two ends are optional, as in Markdown."""
    cells = _PIPE_RE.split(line)
    if not cells[0].strip():
        cells = cells[1:]
    if cells and not cells[-1].strip():
        cells = cells[:-1]
    return [c.replace("\\|", "|").strip().strip("`").strip() for c in cells]


def parse(text: str) -> tuple:
    """(rows, problems) of the manifest's table, which starts at a header whose first cell is 'Citation site' and
    continues over blank lines and prose until another table starts. Every line of it with a | is a row or a problem,
    with or without pipes at its ends and whatever stands in its cells. A row can be both: one without a site or a
    reference, or with a directive that cannot be carried out. Problems are also a damaged character anywhere and a
    comment or a code block that never ends."""
    text = text.replace("\r\n", "\n")
    rows, found, in_table, recorded = [], False, None, set()
    problems = [f"line {i}: a damaged character (not UTF-8 text): {line.strip()[:90]}"
                for i, line in enumerate(text.split("\n"), 1) if "\ufffd" in line]
    # What is hidden keeps its line breaks, so that the line numbers stay right, and a comment in a line the mark in it.
    text = _HIDDEN_RE.sub(lambda m: "\n" * m.group().count("\n") or f" {MARK} " * (MARK in m.group()), text)
    for m in list(_OPEN_RE.finditer(text))[:1]:
        problems.append("line %d: a %s is opened and never closed" % (
            text.count("\n", 0, m.start()) + 1, "comment" if m.group() == "<!--" else "code block"))
    lines = [""] + [line.strip() for line in text.split("\n")] + [""]
    for i, line in enumerate(lines):
        if not _PIPE_RE.search(line) or _RULE_RE.fullmatch(line):
            continue
        cells = _cells(line)
        if cells and cells[0].lower() == "citation site":
            found = in_table = True
            if len(cells) != COLUMNS:
                problems.append(f"line {i}: the header has {len(cells)} columns instead of {COLUMNS}")
            elif any(word not in cells[k].lower() for k, word in _READ.items()):
                problems.append(f"line {i}: the columns are not in the order of citation-purpose-protocol.md")
        elif "|" not in lines[i - 1] and "|" in lines[i + 1] and _RULE_RE.fullmatch(lines[i + 1]):
            in_table = None                             # the header of another table
        elif in_table is None and BIBKEY_RE.search(line):
            problems.append(f"line {i}: a table row with a citation that no header with the first column 'Citation site' "
                            "precedes")
            in_table = False
        elif in_table:
            if len(cells) != COLUMNS:
                problems.append(f"line {i}: {len(cells)} cells instead of {COLUMNS} (a | that separates no cells is written "
                                f"\\|): {line[:90]}")
                continue
            purpose = re.sub(r"[ -]+", "_", cells[2].lower())
            if purpose not in PURPOSES and purpose != RETIRED:
                problems.append(f"line {i}: '{cells[2]}' is not one of the purposes {', '.join(PURPOSES)} or, after a "
                                f"removal, {RETIRED}")
            r = {"line": i, "site": cells[0], "reference": cells[1], "purpose": purpose, "level": cells[7],
                 "bridge": cells[8]}
            problems += [f"line {i}: {p}" for p in _row_problems(r, recorded)]
            rows.append(r)
            recorded.add((r["site"], r["reference"], purpose))
    if not found:
        problems.append("no table with the header of citation-purpose-protocol.md (first column 'Citation site')")
    return rows, problems


def read(path: Path) -> tuple:
    """(rows, problems) of the manifest in this file: see parse. A caller that finds a problem must not go on as if the
    row were not there."""
    return parse(path.read_text(encoding="utf-8-sig", errors="replace"))      # a byte that is no text becomes "\ufffd"


def replaced_purposes(bridge: str) -> tuple:
    """(the purposes retired by the bridge cell, whether a part of it seems to be meant so but is not a directive).

    A directive is a part of its own between semicolons, `replaces: <purpose>`; `not-replaces: ...` is none."""
    parts = _parts(bridge)
    found = [_REPLACES_RE.fullmatch(p) for p in parts]
    good = [m.group(1) for m in found if m and m.group(1) in PURPOSES]
    return good, any(_MEANT_RE.search(p) and not (m and m.group(1) in good) for p, m in zip(parts, found))


def _row_problems(r: dict, recorded: set) -> list:
    """What makes a row unusable: a key that is missing or cut off, or a removal that removes nothing. recorded: the
    (site, reference, purpose) of the rows above."""
    out = [f"the row has no {name}" for key, name in (("site", "citation site"), ("reference", "reference"))
           if is_empty(r[key])]
    out += [problem for ref in ([] if out else _parts(r["reference"])) if (problem := _reference_problem(ref))]
    if out:
        return out
    retired, unread = replaced_purposes(r["bridge"])
    if unread:
        out.append(f"'{r['bridge'][:80]}' is not read as a directive; write 'replaces: <purpose>' as a part of its own, "
                   "separated by ';', with one of the purposes")
    elif r["purpose"] == RETIRED and not retired:
        out.append(f"the purpose is {RETIRED}, but the bridge column does not say which purpose is removed "
                   "('replaces: <purpose>')")
    return out + [f"'replaces: {old}' removes nothing: no row above has the site {r['site']}, the reference "
                  f"{r['reference']} and that purpose" for old in retired if (r["site"], r["reference"], old) not in recorded]


def in_force(rows: list) -> list:
    """The rows that still bind in an append-only manifest. For one site, reference and purpose the last row counts,
    higher or lower; `replaces: <purpose>` in the bridge column retires the earlier row of that site and reference with
    the named purpose."""
    force: dict = {}
    for r in rows:
        for old in replaced_purposes(r["bridge"])[0]:
            force.pop((r["site"], r["reference"], old), None)
        force[(r["site"], r["reference"], r["purpose"])] = r
    return [r for r in force.values() if r["purpose"] != RETIRED]
