r"""Unit tests of stat-shared-references/scripts/tex_theorems.py.

The module and this file are byte-identical in stat-theory-skills and stat-writing-skills, because both install into
one folder. After an edit of the module: put the new hash into SHA256 and copy both files to the other repository.

Run: python -m unittest discover -s tests -p "test_*.py"
"""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "stat-shared-references" / "scripts" / "tex_theorems.py"
sys.path.insert(0, str(MODULE.parent))

import tex_theorems as tt  # noqa: E402

SHA256 = "86084035a4f00584e99886d4a22ab21292dadc95d6146791f8e7020381be91a1"

ALIASES = {"theorem": "theorem", "thm": "theorem", "lemma": "lemma", "lem": "lemma", "corollary": "corollary",
           "proposition": "proposition", "assumption": "assumption", "remark": "remark"}
PROVABLE = ("theorem", "lemma", "proposition", "corollary")


def kinds(text, **more):
    found, unknown = tt.theorem_kinds(tt.declarations(text), ALIASES, prefixes=("thm", "lem"),
                                      remainder=r"[A-Z0-9]?[a-z]{0,3}$", **more)
    return found, [d.name for d in unknown]


class NotPrintedTests(unittest.TestCase):
    def shown(self, text, known=None):
        return " ".join(tt.active_source(text, known).split())

    def test_what_latex_does_not_print(self):
        for text, left in (("a % b\nc", "a c"), ("a\\iffalse b\\fi c", "a c"), ("a\\iftrue b\\else x\\fi c", "a b c"),
                           ("a\\begin{comment}\nb\n\\end{comment}\nc", "a c"), ("\\begin{document}a\\end{document} b", "\\begin{document}a\\end{document}"),
                           ("a\\iffalse b\\iftrue x\\fi y\\fi c", "a c"), ("100\\% b", "100\\% b")):
            with self.subTest(text=text):
                self.assertEqual(self.shown(text), left)

    def test_the_length_stays(self):
        text = "a % b\n\\iffalse x\n\\fi\n\\begin{comment}\ny\n\\end{comment}\nz"
        self.assertEqual(len(tt.active_source(text)), len(text))
        self.assertEqual(tt.active_source(text).count("\n"), text.count("\n"))

    def test_a_switch_of_the_paper(self):
        text = "\\newif\\iflong\\longfalse \\iflong b\\else c\\fi"
        self.assertIn("c", self.shown(text, tt.switches([text])))
        self.assertNotIn(" b", self.shown(text, tt.switches([text])))
        both = text + " \\longtrue"                      # set to both: nobody knows which part is printed
        self.assertIn(" b", self.shown(both, tt.switches([both])))
        last = "\\newif\\iflong\\longtrue\\longfalse\\begin{document}\\iflong b\\else c\\fi\\end{document}"
        self.assertNotIn("b\\else", self.shown(last, tt.switches([last])))         # in the preamble the last one counts

    def test_a_switch_that_stays_open(self):
        text = "\\newif\\iflong\\longtrue\\begin{document}\\iflong A\\else B\\fi\\longfalse\\iflong C\\fi\\newif\\ifx\\ifx D\\fi"
        known = tt.switches([text])
        self.assertEqual([name for _at, name in tt.open_conditionals(text, known)], ["\\iflong"])
        self.assertEqual(tt.open_conditionals(text, dict(known, iflong=True)), [])

    def test_an_end_that_is_not_reached(self):
        text = "\\begin{document}a\\iffalse\\end{document}\\fi b\\end{document} c"
        self.assertEqual(self.shown(text), "\\begin{document}a b\\end{document}")


class FileTests(unittest.TestCase):
    def test_the_parts_that_a_paper_leaves_out(self):
        for text, out in (("", []), ("\\includeonly{a, c.tex}", ["b"]), ("\\includeonly{a}\\includeonly{b}", ["a", "c"])):
            with self.subTest(text=text):
                self.assertEqual([n for n in "abc" if tt.left_out(text)(n)], out)

    def test_other_ways_to_load_a_file(self):
        for text in ("\\input parts/a", "\\subfile{a}", "\\import{parts/}{a}", "\\subimport*{parts/}{a}"):
            with self.subTest(text=text):
                self.assertEqual([said for _at, said in tt.other_inputs("Words. " + text + " More words.")], [text])
        for text in ("\\input{a}", "\\include{a}", "\\inputencoding{utf8}", "\\important{a}", "\\def\\input@path{{a/}}"):
            with self.subTest(text=text):
                self.assertEqual(tt.other_inputs(text), [])


    def test_a_command_that_holds_the_input(self):
        text = "\\newcommand{\\old}{\\input{old}}\n\\newenvironment{more}{\\input{a}}{}\\newcommand{\\x}{1}\n\\oldest \\old\n\\begin{more}\\end{more}"
        defs = tt.loading_commands(text)
        self.assertEqual([d[2] for d in defs], ["\\old", "env:more"])
        body = tt.blank_spans(text, [d[:2] for d in defs])
        self.assertEqual(tt.uses_of([d[2] for d in defs], body),
                         [(body.index("\\old\n"), "\\old"), (body.index("\\begin{more}"), "env:more")])


class NoArgumentTests(unittest.TestCase):
    NOTHING = ["", "\\qed", "TODO", "Proof omitted.", "The proof is given in Appendix B.", "See \\citet{a}.", "\\cite{a}",
               "We prove both claims in turn.", "\\input{gone}", "\\todo{write it}", "The proof follows.",
               "Proof omitted for reasons of space.", "For lack of space, we omit the proof.",
               "Due to page limits, the proof is given in the supplement.", "To conserve space, we omit the proof.",
               "To keep the paper within the page limit, the proof is omitted.", "The proof is omitted to avoid repetition."]
    SOMETHING = ["Immediate.", "By symmetry.", "$x=x$", "By \\cite{a}.", "Similar to Theorem 1 and omitted.",
                 "\\input{gone} Then $x=1$.", "The proof of the theorem is immediate since $x=1$.",
                 "For brevity, write $a=b$.", "Given the lemma, the claim holds.", "To shorten the proof, apply Jensen's inequality.",
                 "The proof is omitted to save space but follows by Jensen's inequality."]

    def test_both(self):
        self.assertEqual([t for t in self.NOTHING if not tt.no_argument(t)], [])
        self.assertEqual([t for t in self.SOMETHING if tt.no_argument(t)], [])


class ReferenceTests(unittest.TestCase):
    def labels(self, text):
        return [r[2] for r in tt.iter_refs(text)]

    def test_ranges_and_lists(self):
        for text in ("\\crefrange{a}{b}", "\\crefrange{a} {b}", "\\Crefrange*{a}\n  {b}", "\\cref{a,b}", "\\cref{a, b}",
                     "\\ref{a} and \\eqref{b}"):
            with self.subTest(text=text):
                self.assertEqual(self.labels(text), ["a", "b"])

    def test_the_ends_of_a_range(self):
        self.assertEqual([r[2:] for r in tt.ref_ranges("\\cref{x,y} \\crefrange{a}{c} \\Crefrange*{d}\n{f}")], [("a", "c"), ("d", "f")])
        for text in ("\\ref{a}--\\ref{c}", "\\ref{a} to~\\ref{c}", "(\\ref{a})--(\\ref{c})", "\\cref{a} through Theorem~\\ref{c}",
                     "\\cref{x,a}--\\cref{c}"):
            with self.subTest(text=text):
                self.assertEqual([r[2:] for r in tt.ref_ranges(text)], [("a", "c")])
        self.assertEqual(tt.ref_ranges("\\ref{a} and \\ref{c}, \\ref{d} together \\ref{e}"), [])

    def test_commands_of_the_paper_that_set_or_cite_a_label(self):
        for body, says in (("[1]{\\item\\label{#1}}", "\\label"), ("[1]{Theorem~\\cref{#1}}", "\\cref"), ("[2][]{\\ref{#2}#1}", "\\ref"),
                           ("[1]{\\label{#1}\\ref{#1}}", "\\label"), ("[1]{\\ref{thm:#1}}", None), ("[2]{\\ref{#1}, \\ref{#2}}", None)):
            with self.subTest(body=body):
                self.assertEqual(tt.key_commands(["\\newcommand{\\mycommand}%s" % body]), {"\\mycommand": says})
        self.assertEqual(tt.key_commands(["\\newcommand{\\rf}[1]{\\ref{#1}}\\newcommand{\\x}[1]{\\textbf{#1}}"]), {"\\rf": None})
        for more, says in (("\\newcommand{\\second}[1]{\\first{#1}}", "\\ref"), ("\\let\\second\\cref", "\\cref"), ("\\let\\second=\\label", "\\label")):
            with self.subTest(more=more):
                self.assertEqual(tt.key_commands([more + "\\newcommand{\\first}[1]{Theorem~\\ref{#1}}"])["\\second"], says)
        self.assertEqual(tt.key_commands(["\\newcommand{\\first}[1]{\\ref{t:#1}}\\newcommand{\\second}[1]{\\first{#1}}"])["\\second"], None)
        text = "\\mycommand{a} \\mycommand[ii]{b}, \\mycommands{c}"
        plain = tt.plain_keys(text, {"\\mycommand": "\\ref"})
        self.assertEqual((self.labels(plain), len(plain)), (["a", "b"], len(text)))

    def test_commands_of_the_paper_that_cite_a_label_themselves(self):
        text = ("\\newcommand{\\mainref}{Theorem~\\ref{a}}\\newcommand{\\x}[1]{\\ref{#1}}\\newcommand{\\both}{\\mainref{} and \\ref{b}}"
                "\\newcommand{\\partof}[1]{(#1) of \\cref{c}}\\newcommand{\\again}{\\begin{theorem}\\ref{d}\\end{theorem}}\n")
        fixed = tt.fixed_refs([text])
        self.assertEqual({k: sorted(v) for k, v in fixed.items()}, {"\\mainref": ["a"], "\\both": ["a", "b"], "\\partof": ["c"]})
        use = text + "By \\emph{\\mainref}, \\mainrefs\nand \\partof{i}."
        self.assertEqual([(use[a:b], lab) for a, b, lab in tt.fixed_uses(use, fixed)], [("\\mainref", "a"), ("\\partof", "c")])
        self.assertEqual(tt.write_fixed(use, fixed), text + "By \\emph{\\ref{a}}, \\mainrefs\nand \\ref{c}{i}.")

    def test_labels_of_another_document(self):
        main = "\\externaldocument[S-]{../supp/supplement}\\label{a}\\label{both} \\ref{S-b}"
        supp = "\\externaldocument[M-][nocite]{main}[main.pdf]\\label{b}\\label{both} \\cref{M-a, b,M-both} \\hyperref[M-a]{M-a} M-a"
        names = tt.imported_labels([("main", main), ("supplement", supp)])
        self.assertEqual(names, [{"S-b": "b"}, {"M-a": "a"}])
        plain = tt.rename_refs(supp, names[1])
        self.assertEqual((self.labels(plain), len(plain)), (["a", "b", "M-both", "a"], len(supp)))
        self.assertTrue(plain.endswith("{M-a} M-a"))
        self.assertEqual(tt.imported_labels([("main", main), ("other", supp)])[0], {})

    def typed(self, text):
        return [(kind, n) for _a, _b, kind, n, _main in tt.typed_refs(text)]

    def test_numbers_typed_by_hand(self):
        self.assertEqual(self.typed("By Theorems 1 and~2 and Lemma~S.3(ii)."), [("theorem", "1"), ("theorem", "2"), ("lemma", "S.3")])
        for text in ("Theorem 1 of \\citet{a}", "\\citet[Theorem 1]{a}", "Theorem 1 in \\textcolor{blue}{Zhang et al.} (2024)",
                     "Billingsley's Theorem 1"):
            with self.subTest(text=text):
                self.assertEqual(self.typed(text), [])


class StatementTests(unittest.TestCase):
    def apart(self, a, b):
        return tt.difference(tt.statement_key(a), tt.statement_key(b))

    def test_one_statement_printed_twice(self):
        self.assertIsNone(self.apart("\\begin{theorem}\\label{a} Let $x>0$. Then $y=1$.\\end{theorem}",
                                     "\\begin{again}[Theorem 1]  Let $x > 0$.\nThen $y=1$\\,.\\end{again}"))

    def test_two_statements(self):
        for other in ("Let $x\\ge0$. Then $y=1$.", "Let $x>0$. Then $y=2$.", "Let $x>0$. Then $y=1$ and $z=1$."):
            with self.subTest(other=other):
                self.assertTrue(self.apart("Let $x>0$. Then $y=1$.", other))
        for one, other in (("$f(1)$", "$f(2)$"), ("$x^{2+1}$", "$x^2+1$"), ("Under \\ref{a}.", "Under \\ref{b}."),
                           ("$\\mathbf{x}$", "$x$"), ("\\cref{a,c}", "\\crefrange{a}{c}")):
            with self.subTest(one=one, other=other):
                self.assertTrue(self.apart(one, other))
        for one, other in (("$x^{2}$", "$x^2$"), ("Theorem~\\ref{a}", "\\cref{a}"), ("\\textbf{Let} $x$", "Let $x$")):
            with self.subTest(one=one, other=other):
                self.assertIsNone(self.apart(one, other))

    def test_a_condition_in_the_title(self):
        say = lambda title: "\\begin{theorem}[%s]$T=0$.\\end{theorem}" % title
        self.assertTrue(self.apart(say("Under $H_0$"), say("Theorem 1 of the main text, under $H_1$")))
        for other in ("Theorem 1", "Restatement of Theorem~\\ref{a}", "Theorem 1, restated (under $H_{0}$)", "Under $H_0$, Theorem~\\ref{a}"):
            with self.subTest(other=other):
                self.assertIsNone(self.apart(say("Under $H_0$"), say(other)))
        for one, other in (("Under Assumption 1", "Under Assumption 2"), ("Under \\cref{a}", "Under \\cref{b}"), ("When $N$ grows", "When $n$ grows"),
                           ("Under Assumption 1", "Restatement of Theorem~\\ref{a} Under Assumption 2"),
                           ("Under Assumptions 1 and 2", "Under Assumptions 1 and 3"), ("Under the conditions of Theorem 1", "Under the conditions of Theorem 2")):
            with self.subTest(one=one, other=other):
                self.assertTrue(self.apart(say(one), say(other)))
        for one, other in (("Under Assumption 1", "Theorem~\\ref{a} restated, under Assumption 1"), ("Under Assumption~\\ref{b}", "under \\cref{b}"),
                           ("Under Assumption 1", "Under Assumption 1, Theorem 1 restated"), ("Under Assumption 1", "Under Assumption 1 (\\cref{a}, continued)")):
            with self.subTest(one=one, other=other):
                self.assertIsNone(self.apart(say(one), say(other)))


class SharedCopyTest(unittest.TestCase):
    def test_the_module_is_the_agreed_version(self):
        data = MODULE.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(data).hexdigest(), SHA256,
                         "tex_theorems.py was edited: update SHA256 here and copy both files to the other repository")


class DeclarationTests(unittest.TestCase):
    def test_the_printed_title_decides(self):
        found, unknown = kinds(r"\newtheorem{theorem}{Theorem}\newtheorem{X1}[theorem]{Key Lemma}"
                               r"\newtheorem*{main*}{Main Theorem}\newtheorem{hyp}{\bfseries Assumption}")
        self.assertEqual(found, {"theorem": "theorem", "X1": "lemma", "main*": "theorem", "hyp": "assumption"})
        self.assertEqual(unknown, [])

    def test_other_ways_to_declare(self):
        found, _ = kinds(r"\declaretheorem[name=Lemma, sibling=x]{aa}" "\n"
                         r"\declaretheorem{bb}[style=plain, title={Corollary}]" "\n"
                         r"\newtcbtheorem[auto counter]{cc}{Proposition}{colback=white}{th}" "\n"
                         r"\newtheorem{dd}{\protect\theoremname}" "\n"
                         r"\declaretheorem{lemma,thmA}")
        self.assertEqual(found, {"aa": "lemma", "bb": "corollary", "cc": "proposition", "dd": "theorem",
                                 "lemma": "lemma", "thmA": "theorem"})

    def test_a_wrapper_takes_the_kind_of_what_it_begins(self):
        found, _ = kinds(r"\newtheorem{inner}{Theorem}"
                         r"\newenvironment{main}[1]{\begin{quote}\begin{inner}[#1]}{\end{inner}\end{quote}}"
                         r"\newaliastheorem{other}{inner}")
        self.assertEqual((found["main"], found["other"]), ("theorem", "theorem"))
        self.assertNotIn("quote", found)

    def test_a_kind_declared_in_another_file_is_known(self):
        found, _ = kinds(r"\newenvironment{wrapped}{\begin{zz}}{\end{zz}}", known={"zz": "lemma"})
        self.assertEqual(found["wrapped"], "lemma")

    def test_an_unknown_title_is_reported_not_dropped(self):
        found, unknown = kinds(r"\newtheorem{obs}{Observation}\newtheorem{ques}{Question}")
        self.assertEqual((found, unknown), ({}, ["obs", "ques"]))
        self.assertFalse(tt.states_no_result("Observation", "obs"))
        self.assertTrue(tt.states_no_result("Question", "ques"))

    def test_environments_that_print_no_number(self):
        text = (r"\newtheorem*{again}{Theorem 4 of the main text}\newtheorem{lemma}{Lemma}"
                r"\declaretheorem[name=Claim, numbered=no]{cl}\newtheorem*{lemma}{Lemma}"
                r"\newenvironment{boxed}{\begin{mdframed}\begin{again}}{\end{again}\end{mdframed}}"
                r"\newenvironment{plain}{\begin{lemma}}{\end{lemma}}")
        self.assertEqual(tt.unnumbered(tt.declarations(text)), {
            "again": "Theorem 4 of the main text", "cl": "Claim", "boxed": "Theorem 4 of the main text"})

    def test_the_body_of_a_macro_is_no_declaration(self):
        self.assertEqual(tt.declarations(r"\newcommand{\mk}[2]{\newtheorem{#1}{#2}}"), [])

    def test_proof_environments(self):
        envs = tt.proof_environments(tt.declarations(
            r"\newproof{poft}{Proof of Theorem~\ref{a}}\newenvironment{myprf}{\begin{proof}}{\end{proof}}"
            r"\newenvironment{proofsketch}{\begin{proof}[Sketch]}{\end{proof}}"))
        self.assertEqual(envs["poft"], r"Proof of Theorem~\ref{a}")
        self.assertIn("myprf", envs)
        self.assertNotIn("proofsketch", envs)


class DefinitionTests(unittest.TestCase):
    known = staticmethod(lambda name: name in ("theorem", "lemma"))

    def test_a_statement_inside_a_definition_is_not_the_papers(self):
        text = r"\newcommand{\bt}{\begin{theorem}}\newcommand{\et}{\end{theorem}} A \begin{lemma}B\end{lemma}"
        doc = tt.document_text(text, self.known)
        self.assertEqual(len(doc), len(text))
        self.assertNotIn("theorem", doc)
        self.assertIn(r"\begin{lemma}B\end{lemma}", doc)
        self.assertEqual(tt.theorem_macros(text, self.known)[0], {r"\bt": "theorem"})

    def test_a_stored_statement_stays(self):
        text = r"\newcommand{\main}{\begin{theorem}\label{t}True.\end{theorem}}\main"
        self.assertEqual(tt.document_text(text, self.known), text)

    def test_restatable(self):
        text = "\\begin{restatable}[Main, {a]b}]{theorem}{again}\\label{t}\nTrue.\\end{restatable}\\again*"
        self.assertEqual(tt.expand_restatable(text),
                         "\\begin{theorem}[Main, {a]b}]\\label{t}\nTrue.\\end{theorem}\\again*")
        self.assertEqual(tt.restatable_args(text, text.index("}") + 1).macro, "again")
        broken = r"\begin{restatable}{theorem} no macro \end{restatable}"
        self.assertEqual(tt.expand_restatable(broken), broken)

    def test_labels_with_braces(self):
        self.assertEqual(tt.LABEL_RE.findall(r"\label{thm:{a}} \label{b}"), ["thm:{a}", "b"])
        self.assertEqual(tt.ref_keys(r"a, {b} ,c:{d,e}, #1, \x"), ["a", "b", "c:{d,e}"])


class ProofTitleTests(unittest.TestCase):
    def named(self, title, **k):
        t = tt.proof_title(title, **k)
        return None if t is None else (list(t.labels), list(t.printed))

    def test_what_a_title_names(self):
        for title, labels, printed in [
                (r"Proof of Theorem~\ref{a}", ["a"], []),
                (r"Theorem~\ref{a}", ["a"], []),
                (r"of \cref{a,b}", ["a", "b"], []),
                (r"Proof of Theorem~\ref{a} and Lemma~\ref{b}(ii)", ["a", "b"], []),
                (r"\textbf{Proof of Lemma 2.3}", [], [("lemma", "2.3")]),
                ("Proof of Lemmas S.1--S.3", [], [("lemma", "S.1"), ("lemma", "S.2"), ("lemma", "S.3")]),
                (r"A.2 Proof of Corollary 4 (iii)", [], [("corollary", "4")]),
                ("Proof", [], []),
                ("Upper bound", [], [])]:
            with self.subTest(title=title):
                self.assertEqual(self.named(title), (labels, printed))

    def test_what_a_title_only_cites(self):
        t = tt.proof_title(r"Proof of Theorem~\ref{a} using Lemma~\ref{b}")
        self.assertEqual((t.labels, t.other_labels), (("a",), ("b",)))

    def test_a_title_that_only_names_a_result(self):
        for title, alone in {
                r"Theorem~\ref{a}": True, "Theorem 4 of the main text": True, "Theorem 1, restated": True,
                r"Restatement of Lemma~\ref{a}": True, "Joint law": False, r"Theorem~\ref{a} with weaker moments": False,
                r"Theorems~\ref{a} and~\ref{b}": False, r"Lemma 5, recalling Lemma~\ref{a}": False}.items():
            with self.subTest(title):
                self.assertEqual(tt.names_one_result(tt.proof_title(title)), alone)

    def test_the_main_paper_and_sketches(self):
        self.assertTrue(tt.proof_title("Proof of Theorem 1 of the main paper").main_paper)
        self.assertFalse(tt.proof_title("Proof of Theorem 1").main_paper)
        for title in ("Sketch of proof", "Proof sketch of Theorem 1", "Proof outline", "Proof idea"):
            self.assertTrue(tt.proof_title(title).sketch, title)
        self.assertFalse(tt.proof_title("Proof of Theorem 1").sketch)
        both = tt.proof_title(r"Proof of Theorem~\ref{a} (Theorem 2 of the main text)")
        self.assertEqual((both.labels, both.printed), (("a",), ()))

    def test_a_heading_has_to_announce_a_proof(self):
        self.assertIsNone(self.named("Lemmas for the proof of Theorem 1", heading=True))
        self.assertIsNone(self.named("Main results", heading=True))
        self.assertEqual(self.named(r"Proof of Theorem~\ref{a}", heading=True), (["a"], []))
        self.assertEqual(self.named("Theorem 1: proof", heading=True), ([], [("theorem", "1")]))


class HeadingTests(unittest.TestCase):
    def regions(self, text):
        return [(list(r.title.labels), text[r.heading.end:r.end].strip()) for r in tt.proof_regions(text)]

    def test_a_section_runs_to_the_next_of_its_level(self):
        text = ("\\section{Proof of Theorem~\\ref{a}}\nOne.\n\\subsection{Step 1}\nTwo.\n"
                "\\section{Simulations}\nThree.\n")
        self.assertEqual(self.regions(text), [(["a"], "One.\n\\subsection{Step 1}\nTwo.")])

    def test_a_case_at_the_same_level_continues_the_proof(self):
        text = "\\subsection{Proof of Lemma~\\ref{a}}\nOne.\n\\subsection{Case 2: large $n$}\nTwo.\n\\subsection{Data}\nX."
        self.assertEqual(self.regions(text), [(["a"], "One.\n\\subsection{Case 2: large $n$}\nTwo.")])

    def test_run_in_headings(self):
        for skip, n in (("3pt plus 1fil", 1), ("\\baselineskip ", 1), ("-.5\\bigskipamount minus 2 true pt ", 1), ("3pt Hence ", 0), ("", 0)):
            self.assertEqual(len(tt.headings("\\vskip " + skip + "\\textbf{Proof of Lemma~\\ref{a}.} One.\n")), n, skip)
        text = "\\textbf{Proof of Lemma~\\ref{a}.} One.\n\n\\noindent{\\bf Proof of Theorem}~\\ref{b}. Two.\n"
        self.assertEqual([x for x, _ in self.regions(text)], [["a"], ["b"]])

    def test_a_sentence_is_no_heading(self):
        self.assertEqual(self.regions("Text.\n\nProof of Theorem~\\ref{a} is given in the supplement.\n"), [])


class PrintedNumberTests(unittest.TestCase):
    UNITS = [("theorem", "thm:a", False), ("lemma", "lem:b", False), ("theorem", "thm:c", False)]

    def numbering(self, aux, units=None, age=10, labels=None):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        tex, out = Path(d.name) / "p.tex", Path(d.name) / "p.aux"
        tex.write_text("x")
        os.utime(tex, (1_000_000, 1_000_000))
        if aux is not None:
            out.write_text("".join(r"\newlabel{%s}{{%s}{1}}" % kv + "\n" for kv in aux))
            os.utime(out, (1_000_000 + age, 1_000_000 + age))
        units = units or self.UNITS
        return tt.printed_numbering(units, labels or [u[1] for u in units if u[1]], out, [tex])

    AUX = [("thm:a", "1"), ("lem:b", "1"), ("thm:c", "2")]

    def owner(self, kind, number, main, local=None, main_paper=False):
        return tt.printed_owner(kind, number, main_paper, main, local, PROVABLE)

    def test_a_current_aux_resolves_the_number(self):
        main = self.numbering(self.AUX)
        self.assertEqual(self.owner("theorem", "2", main), (("main", "thm:c"), None))
        self.assertEqual(self.owner("lemma", "1", main), (("main", "lem:b"), None))
        self.assertIsNone(self.owner("lemma", "7", main)[0])

    def test_an_aux_that_may_be_wrong_credits_nobody(self):
        for name, num in {
                "older than the source": self.numbering(self.AUX, age=-10),
                "missing": self.numbering(None),
                "a result without a number": self.numbering(self.AUX[:2]),
                "numbers that do not rise": self.numbering([("thm:a", "2"), ("lem:b", "1"), ("thm:c", "1")]),
                "a label that is gone": self.numbering(self.AUX + [("thm:old", "3")]),
                "an unlabeled theorem": self.numbering(self.AUX, self.UNITS + [("theorem", None, False)])}.items():
            with self.subTest(name):
                hit, why = self.owner("theorem", "2", num)
                self.assertIsNone(hit)
                self.assertTrue(why)

    def test_the_only_result_of_its_kind_needs_the_aux_too(self):
        """The title may be out of date, or name a theorem of another paper."""
        hit, why = self.owner("lemma", "4", self.numbering(None))
        self.assertIsNone(hit)
        self.assertIn(".aux", why)

    def test_two_documents(self):
        main = self.numbering(self.AUX)
        supp = self.numbering([("s:a", "1"), ("s:b", "S.1")], [("theorem", "s:a", False), ("lemma", "s:b", False)])
        self.assertIsNone(self.owner("theorem", "1", main, supp)[0])                      # either paper's
        self.assertEqual(self.owner("theorem", "1", main, supp, main_paper=True)[0], ("main", "thm:a"))
        self.assertEqual(self.owner("theorem", "2", main, supp)[0], ("main", "thm:c"))
        self.assertEqual(self.owner("lemma", "S.1", main, supp)[0], ("supplement", "s:b"))

    def test_a_supplement_that_numbers_with_a_letter_cannot_hold_theorem_1(self):
        main = self.numbering(self.AUX)
        units = [("theorem", "s:a", False), ("theorem", None, False)]
        for number, age, owner in (("S.1", 10, ("main", "thm:a")), ("4", 10, None), ("S.1", -10, None)):
            with self.subTest(number=number, age=age):
                supp = self.numbering([("s:a", number)], units, age=age)
                self.assertEqual(self.owner("theorem", "1", main, supp)[0], owner)


if __name__ == "__main__":
    unittest.main()
