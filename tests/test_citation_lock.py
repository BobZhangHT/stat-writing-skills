r"""Unit tests of stat-shared-references/scripts/citation_lock.py.

The module and this file are byte-identical in stat-theory-skills and stat-writing-skills, because both install into
one folder. After an edit of the module: put the new hash into SHA256 and copy both files to the other repository.

Run: python -m unittest discover -s tests -p "test_*.py"
"""
import hashlib
import sys
import tempfile
import time
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "stat-shared-references" / "scripts" / "citation_lock.py"
sys.path.insert(0, str(MODULE.parent))

import citation_lock as cl  # noqa: E402

SHA256 = "b4f82c4d418e73604c243f9059d8a019c649237415dc6ce8c3078357815fc813"

NAMES = ("Citation site", "Reference", "Citation purpose", "Role in literature", "Role relative to current paper",
         "Source version at decision", "Entry hash at decision", "Verification level at decision",
         "Axis or lineage bridge recorded", "Decision date")


def line(*cells):
    return "| " + " | ".join(cells) + " |\n"


HEAD = line(*NAMES) + "|---" * 10 + "|\n"


def row(site="s", purpose="attribution", bridge="n/a", level="source_checked", reference="paper:x_2009#r"):
    return line(f"`{site}`", f"`{reference}`", purpose, "anchor", "result_owner", "published:2009", "sha256:a", level, bridge,
                "2026-12-01")


def force(*rows):
    """(site, purpose, level) of the rows in force."""
    found, problems = cl.parse(HEAD + "".join(rows))
    assert not problems, problems
    return [(r["site"], r["purpose"], r["level"]) for r in cl.in_force(found)]


class SharedCopyTest(unittest.TestCase):
    def test_the_module_is_the_agreed_version(self):
        data = MODULE.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(data).hexdigest(), SHA256,
                         "citation_lock.py was edited: update SHA256 here and copy both files to the other repository")


class InForceTests(unittest.TestCase):
    def test_the_last_row_counts(self):
        self.assertEqual(force(row(level="unverified_extract"), row(level="source_checked")),
                         [("s", "attribution", "source_checked")])
        self.assertEqual(force(row(level="source_checked"), row(level="unverified_extract")),
                         [("s", "attribution", "unverified_extract")])

    def test_another_site_reference_or_purpose_stands_beside_it(self):
        self.assertEqual(len(force(row(), row(site="t"), row(purpose="standard_tool"), row(reference="paper:y_2010#r"))), 4)

    def test_a_directive_retires_the_named_purpose(self):
        self.assertEqual(force(row(), row(purpose="none", bridge="replaces: attribution")), [])
        self.assertEqual(force(row(), row(purpose="standard_tool", bridge="proof cut; replaces: `attribution`")),
                         [("s", "standard_tool", "source_checked")])
        # A row that is recorded again after a removal is in force again, and a removal may be recorded twice.
        gone = row(purpose="none", bridge="replaces: attribution")
        self.assertEqual(len(force(row(), gone, row())), 1)
        self.assertEqual(force(row(), gone, gone), [])

    def test_a_note_about_something_else_is_no_directive(self):
        for bridge in ("replaces the derivation of S.2", "form: Bernstein, bounded summands; replaces nothing", "n/a"):
            with self.subTest(bridge=bridge):
                self.assertEqual(len(force(row(), row(purpose="standard_tool", bridge=bridge))), 2)

    def test_the_order_of_the_levels(self):
        self.assertEqual([cl.rank(x) for x in ("cited", "unverified_extract", "source_checked", "`independently_checked`",
                                               " human_signed ")], [-1, 0, 1, 2, 3])

    def test_what_a_proof_may_rest_on(self):
        def gaps(purpose, level, bridge):
            return len(cl.proof_gaps(cl.parse(HEAD + row(purpose=purpose, level=level, bridge=bridge))[0][0]))
        for bridge in ("form: bounded summands", "`Form: Bernstein, bounded summands`; read in full"):
            self.assertEqual(gaps("standard_tool", "source_checked", bridge), 0, bridge)
        self.assertEqual(gaps("standard_tool", "unverified_extract", "form: bounded summands"), 1)
        for bridge in ("n/a", "", "see above", "form:", "form: n/a", "in the form: of S.2", "form: ?", "form: TBD", "form: _", "form: ___",
                       "form: <constants, dimension, dependence>", "form: <constants>, <dimension>", "form: <exact statement>",
                       "form: <bound>", "form: XX", "form: a; form: n/a", "form: a; form: -", "form: [bounded / Gaussian]", "form: bounded summands; form: <bound>",
                       "form: TODO: check constants and assumptions", "form: pending verification", "form: Bernstein, constants TBD",
                       "form: check the constants", "form: Bernstein, <dimension>", "form: Bernstein (which constants?)",
                       "form: constants to be checked", "form: Bernstein, not yet verified", "form: bounded summands; form: TBD"):
            self.assertEqual(gaps("standard_tool", "source_checked", bridge), 1, bridge)
        for bridge in ("form: n < p, and d > 3 is fixed", "form: n < p and d > 3", "form: n<p, applied to d>3",
                       "form: check loss, bounded covariates", "form: a; read with p.md#O1", "form: a; First draft/p.md#O1",
                       "form: a; numerics in check_constants.py", "form: Theorem 2.6.2, sub-Gaussian (K = 2)",
                       "form: normal density phi(x); Hoeffding (1963).pdf",
                       "form: i.i.d summands, w.r.t the filtration, a.s. bounded", "form: Theorem 2.A and Section 12.ii, K = 2.5.",
                       "form: bounded (w.r.t. the norm), as in (12.ii); __p.md#O1__; __Proof (1).md__", "form: r.m.s. error; see to_be_checked/p.R.",
                       "form: E.M. algorithm, error as s.e.m. (a.r.e.) or (s.e.m)",
                       "form: sub-Gaussian with unknown variance", "form: bound on <X, Y>", "form: a; n/a",
                       "form: (A1)-(A3), which we verify in Lemma 3"):
            self.assertEqual(gaps("standard_tool", "source_checked", bridge), 0, bridge)
        for bridge in ("variant; PROOF_PACKAGE_thm2.md#O1", "relation: special-case; a/proof_package.md#O12; read",
                       "`Exact`; `p.md#O1`, `q.md#O2`", "variant; First draft/p.md#O1; as in paper:x_2009#r",
                       "exact; p.md#O1; form: n/a"):
            self.assertEqual(gaps("attribution", "source_checked", bridge), 0, bridge)
        for bridge in ("variant", "p.md#O1", "verified", "inexact; p.md#O1", "no variant; p.md#O1", "variant; p.md#O1a",
                       "variant of p.md#O1", "variant; #O1", "variant; <path>#O1", "variant; p.md#O1, q.md#o2",
                       "variant; p.md#O1; q.md#O2 (the bound)"):
            self.assertEqual(gaps("attribution", "source_checked", bridge), 1, bridge)
        # What is open in another part of the cell is open too, for every purpose. The message names it.
        for bridge in ("form: independent scalar [0,1] summands; two-sided constant TBD", "form: Bernstein; check the source", "form: a; ?"):
            self.assertEqual(gaps("standard_tool", "source_checked", bridge), 1, bridge)
        # The path of an obligation is a name, except where it holds the mark.
        for bridge in ("form: a; p.md#O3, check tail constant", "form: a; p.md#O3; check tail constant", "form: a; TBD#O1",
                       "form: a; TBD:p.md#O1", "form: a; PROOF_PACKAGE_TBD.md#O1"):
            self.assertEqual(gaps("standard_tool", "source_checked", bridge), 1, bridge)
        self.assertEqual(gaps("standard_tool", "source_checked", "form: a; to_be_checked/p_missing.md#O1"), 0)
        for bridge in ("variant; p.md#O1; constants ___", "variant; p.md#O1; form: check constants"):
            self.assertEqual(gaps("attribution", "source_checked", bridge), 1, bridge)
        for bridge in ("TBD", "covers m-dependence; verify the constant", "Lemma A.4 (to be added)", "n/a?", "___", "[ ]", "form: TODO",
                       "form: Hoeffding, constants TBD", "form: ___", "form: _", "form:", "variance term: TBD", "n/a, TBD", "TBD#O1"):
            self.assertEqual(gaps("load_bearing", "independently_checked", bridge), 1, bridge)
        for bridge in ("-", "", "none", "N/A", "Lemma A.4 covers dependence; read in full", "replaces: standard_tool", "\u2014",
                       "form: n/a", "Lemma A.4 covers dependence; form: -"):
            self.assertEqual(gaps("load_bearing", "independently_checked", bridge), 0, bridge)
        row_ = cl.parse(HEAD + row(purpose="standard_tool", bridge="form: a; constant TBD; read; which version?"))[0][0]
        self.assertIn("'constant TBD', 'which version?'", cl.proof_gaps(row_)[0])
        self.assertEqual(gaps("attribution", "", ""), 2)
        self.assertEqual(gaps("load_bearing", "source_checked", "n/a"), 1)
        self.assertEqual(gaps("load_bearing", "independently_checked", "n/a"), 0)   # all axes match, so there is no bridge
        self.assertEqual(gaps("background_motivation", "human_signed", "read"), 1)

    def test_a_form_names_no_file(self):
        """A file in it may be all that it says, however the path is written, so the file has a part of its own."""
        for form in ("p.md#O1", "First draft/p.md#O1", "PROOF_PACKAGE_thm.md", "`a/b.md#O1`, c.md", "drafts/p.md#O1.", "(p.md#O1)",
                     "Proof of Theorem 2/PROOF_PACKAGE_thm2.md#O1", "[p.md#O1](drafts/p.md#O1)", "Proof of Theorem 2 (final).md",
                     "Hoeffding(1963).pdf", "Hoeffding.pdf(p. 3)", "supplement.pdf(S1)",
                     "_Proof of Theorem 2 (final).md_", "a.md", "proofs/Hoeffding.Rmd", "notes/Hoeffding.htm", "check.R", "norm.pdf(0)",
                     "Proof of Theorem 2.docx", "Appendix A.html", "analysis_v1.0.ipynb", "proofs/Lemma 2.Rmd", "(Lemma 2.R).",
                     "notes.org", "Proof of Theorem 2.nb", "Appendix A.R", "proofs/a.b.md", "[proof](proof%20(1).md)", "see: package/p.tex", "#O1",
                     "the PROOF_PACKAGE", "two-sided, independent summands (prefactor 2): drafts/p.md#O1", "check p.md#O1"):
            for bridge in ("form: " + form, "form: a; form: " + form):
                gaps = cl.proof_gaps(cl.parse(HEAD + row(purpose="standard_tool", bridge=bridge))[0][0])
                self.assertEqual((len(gaps), "names a file (" in gaps[0]), (1, True), bridge)
            bridge = "form: two-sided, independent summands; " + form.replace("check ", "")
            self.assertEqual(cl.proof_gaps(cl.parse(HEAD + row(purpose="standard_tool", bridge=bridge))[0][0]), [], bridge)

    def test_a_proof_rests_on_a_result_and_not_on_a_paper(self):
        def gaps(reference):
            rows, problems = cl.parse(HEAD + row(purpose="load_bearing", level="human_signed", reference=reference))
            return [len(cl.proof_gaps(r)) for r in rows], len(problems)
        for good in ("paper:x_2009#r", "paper:DBLP:conf/colt/X09#thm 2", "paper:x_2009#r; `paper:y.2010#eq-3`;",
                     "paper:x_2009#thm2, cor3", "paper:x_2009#(3)"):
            self.assertEqual(gaps(good), ([0], 0), good)
        for whole in ("paper:x_2009", "paper:x_2009#r; paper:y_2010"):             # enough for a citation in the text
            self.assertEqual(gaps(whole), ([1], 0), whole)
        for cut in ("paper:x_2009#", "paper:x_2009# ", "paper:#r", "paper:", "x_2009#r", "paper:x_2009#r; paper:y_2010#"):
            self.assertEqual(gaps(cut)[1], 1, cut)
        # The kind of a result is not its name, in the ID of the cache (<bibkey>/<stable_label>) neither.
        for cut in ("thm_TBD", "Theorem TBD", "thmTBD", "x_2009/thm_TBD2", "Theorem TBD1", "Thm. <number>", "Theorem ?", "Lemma ??",
                    "theorem", "the theorem", "result_id",
                    "x_2009/TBD", "x_2009/<stable_label>", "x_2009/", "x_2009/theorem", "Theorem (check the number)", "thm_XX",
                    "TODO: check numbering", "thm_2, thm_TBD", "Theorem N/A", "x_2009/n.a.", "Thm. [insert number]", "Theorem __",
                    "Theorem (number to follow)", "theorem_to_follow", "insert_number", "the relevant theorem", "Theorem 20XX",
                    "Theorem ( )", "Theorem 2, check the number", "a bound on the variance", "Theorem X", "Lemma B.x",
                    "some lemma in Chapter 8", "Theorem ...", "need page number"):
            self.assertEqual(gaps("paper:x_2009#" + cut)[1], 1, cut)
        for good in ("x_2009/thm_2", "thm_2", "Theorem A", "main theorem", "bernstein", "S.2", "theorem, p. 14", "TBA2019", "todorov_bound",
                     "Theorem 2, case n<p", "thm_a", "sine_identity", "Hanson-Wright inequality", "Theorem II", "Le Cam's first lemma",
                     "Theorem 2 [part a]", "Theorem 2 [CLT]", "sec4.3_schur_horn", "(A.4)", "central limit theorem", "law of large numbers",
                     "a Bernstein-type inequality", "check-loss bound", "Theorem 2 [upper tail]", "Theorem 2 [upper/lower tail]",
                     "Theorem 2 [page 14]", "complete_class_theorem", "Complete Class Theorem", "complete convergence theorem",
                     "Theorem 4 (incomplete U-statistics)", "Lemma 3 (missing data case)", "open mapping theorem", "record value theorem"):
            self.assertEqual(gaps("paper:x_2009#" + good), ([0], 0), good)
        # The key is as unfinished as the result, also where the whole paper is cited.
        for key in ("smith_TBD", "smithTBD2", "smithTBDa", "SMITHTBD", "TBD2020", "smith<year>", "smith1963?", "smith20XX", "smith_year",
                    "smith_pending", "smith...",
                    "smithYYYY", "smith_YYYY", "smithXXXX", "smithYEARtitle", "unknown2020TODO", "unknown", "citeme", "REF_TO_ADD"):
            self.assertEqual((gaps("paper:%s#thm_2" % key)[1], gaps("paper:" + key)[1]), (1, 1), key)
        for key in ("smith2020", "DBLP:conf/colt/X09", "o'neil+2021", "Smith20+", "na_2019", "todorov2002", "xxl2020", "TB2019",
                    "unknown_variance_stein1945", "yearsley2012", "foxx2020"):
            self.assertEqual(gaps("paper:%s#thm_2" % key), ([0], 0), key)
        # A blank of the template, a word that says nothing, and a second reference that hides behind the first one.
        for blank in ("paper:<bibkey>#<result_id>", "paper:<bibkey>", "paper:x_2009#<result_id>", "paper:x_2009#TBD",
                      "paper:x_2009#?", "paper:x_2009#\u2014", "paper:tbd#r", ";", "paper:x_2009#r, paper:y_2010#",
                      "paper:x_2009#___", "paper:x_2009#T.B.D.", "paper:x_2009#TBD/TBA", "paper:x_2009#N.A.", "paper:x_2009#_n/a_",
                      "paper:x_2009#r and paper:y_2010#r", "paper:x_2009, paper:y_2010"):
            self.assertEqual(gaps(blank)[1], 1, blank)

    def test_the_mark_of_what_is_open(self):
        """It is taken literally, wherever it stands: in a word, before a colon, in a path."""
        for mark in ("TBD", "(TBD)", "[TBD]", "<TBD>", "**TBD**", "_TBD_", "__TBD__", "`TBD`", "TBD?", "TBDs", "TBD1", "C_TBD", "constantsTBD",
                     "constants=TBD", "TBD/TBC", "TBD:p.md#O3", "p_TBD.md#O1", "we use TBD", "tbd", "T.B.D."):
            for entry in (mark, "two-sided, " + mark, mark + ", two-sided"):
                self.assertTrue(cl.is_unfinished(entry), entry)
        for entry in ("space-time block codes (STBC)", "TBA2019", "Todorov's bound"):
            self.assertFalse(cl.is_unfinished(entry), entry)

    def test_what_is_still_to_be_done(self):
        """The usual reminders in plain words, and blanks. A finished entry may hold the same words in another sense: it is worse
        to stop it than to miss a reminder that lacks the mark."""
        for entry in ("constants ___", "constants __", "Bernstein [ ]", "[VERIFY]", "Bernstein [AUTHOR: constants]", "constants <to fill in>",
                      "c = <c>", "constants:", "which constants", "TODO: constants", "constants to follow", "open", "incomplete", "pending",
                      "constants missing", "constants pending", "dependence unclear", "version undecided", "Open item: measurability",
                      "source not read", "constants not filled in", "constant not yet found", "lemma not confirmed against the book",
                      "haven't read the proof", "constants unverified", "source not available", "awaiting library copy",
                      "still to be verified", "to be rewritten", "constants to be added", "constant needs to be double-checked",
                      "we must verify the constants", "we have to pick one", "need to fill in constants", "needs constants", "needs a check",
                      "requires a human check", "verification needed", "covers iid only, need to show that ours is",
                      "verify two-sided constant", "check tail constant against source", "Bernstein (insert the constants)",
                      "to verify constants and assumptions", "Bernstein, to check", "look up whether it covers dependence", "ask a coauthor",
                      "add constants", "state the constants", "get constants from the source", "find the dimension dependence",
                      "choose between fixed and random design", "decide which version", "please review", "probably two-sided",
                      "constants from memory", "not sure about the constants", "I do not know yet which one is right"):
            self.assertTrue(cl.is_unfinished(entry), entry)
        for entry in ("two-sided 2 exp(-2 n t^2)", "independent [0,1] summands", "X_1, ..., X_n independent, __two-sided__", "constant C = 2",
                      "P[max > t] at most 2 exp(-t^2)", "centered at E[MSE]", "constants: 2 and 4", "take t = log n", "[missing at random]",
                      # missing, unknown, open, incomplete, pending, later
                      "summands in [0,1], zero if missing", "whether the outcome is missing", "incomplete U-statistic", "nothing missing",
                      "the constant is unknown", "sub-Gaussian with unknown variance", "open ball of radius r", "no uniform bound known",
                      "whether the log factor is needed is open", "their proof is incomplete, ours is in S.3", "visits one year later",
                      "patients with a pending response are censored", "units not treated yet", "subjects who have not failed yet",
                      # what the source asks for, or the mathematics
                      "number of factors must be specified in advance", "the parameter set must be closed", "p needs to exceed 2",
                      "a factor 2 must be added for two-sided tests", "the user needs to specify the smoothness", "needs a second moment",
                      "the bandwidth has to be chosen before looking at the data", "the weights will be updated at each step",
                      "we need the two-sided version, so the constant doubles", "needs condition (C) of the source",
                      "design assumed to be fixed", "to be used with t = log n", "constants not specified", "constants not needed",
                      # verbs of a task in a proof, and the same words as nouns and adjectives
                      "find the minimizer of the right-hand side", "find the constant by optimizing over t", "choose the exponent p = 2",
                      "add and subtract the mean", "replace the moment condition by sub-Gaussian tails", "decide by the likelihood ratio",
                      "check loss", "state dependence, no serial correlation", "complete proof in the source", "correct constant, 4 for 2",
                      "a condition to verify tightness", "to verify tightness of the process", "a stopping rule to decide whether to stop",
                      # what the paper does itself
                      "(A1), which we state and verify in S.2", "conditions checked by hand", "nothing to check, all is bounded by 1",
                      "constants: nothing to check",
                      "To verify their condition (B2), note that the loss is Lipschitz", "there is no uniform statement to prove",
                      "Type I errors only", "I is the identity matrix", "phase I should be completed first"):
            self.assertFalse(cl.is_unfinished(entry), entry)

    def test_a_long_cell_is_read_quickly(self):
        start = time.perf_counter()
        for unit in ("(", ". ", "- ", "not ", "to be ", "no need ", "___ ", "add the exact ", "\u2014"):
            cl.is_unfinished(unit * 2000 + "a")
        self.assertLess(time.perf_counter() - start, 20)

        for text in ("_" * 4000, "_a" * 2000, "a." * 2000, "(1)" * 1300, "ab.c" * 1000, "a_" * 2000 + ".mdx", "a/" * 2000 + "p.md"):
            start = time.process_time()
            for bridge in ("form: " + text, "form: a; " + text):
                cl.proof_gaps(cl.parse(HEAD + row(purpose="standard_tool", bridge=bridge))[0][0])
            self.assertLess(time.process_time() - start, 5, text[:9])

    def test_the_key_of_a_reference(self):
        """As BibTeX allows it. The queue of the literature cache is searched for it."""
        for text, keys in (("paper:Smith:2020#thm1", ["Smith:2020"]), ("paper:x_2009; `paper:DBLP:conf/colt/X09`", ["x_2009", "DBLP:conf/colt/X09"]),
                           ("paper:o'neil+2021#a; paper:Smith20+#b", ["o'neil+2021", "Smith20+"]), ("paper:#r", [])):
            self.assertEqual(cl.BIBKEY_RE.findall(text), keys, text)

    def test_what_says_nothing(self):
        for blank in ("", " - ", "\u2014", "?", "___", "n/a", "N / A", "n.a.", "t.b.d.", "TBD, TBA", "`none`", "<path>", "(pending)",
                      "TBD (which theorem?)", "to be checked", "TODO: check the constants", "Pending, see S.2", "to do"):
            self.assertTrue(cl.is_empty(blank), blank)
        for said in ("0", "thm 2", "a/b", "n", "(3)", "S.2", "none of them", "<path> of S.2", "x_2009", "TBA2019", "To be self-contained", "To be specific: scalar case",
                     "Not verified by the source: constants differ", "Check-loss bound", "Todorov's inequality"):
            self.assertFalse(cl.is_empty(said), said)

    def test_the_obligations_that_are_named(self):
        """With the whole path: two folders may each hold a proof_package.md."""
        self.assertEqual(cl.obligations("variant; `./a/PROOF.md#O1`, b.md#O12"), {"a/PROOF.md#O1", "b.md#O12"})
        self.assertEqual(cl.obligations("First draft/p.md#O1, Second draft/p.md#O1"), {"First draft/p.md#O1", "Second draft/p.md#O1"})
        self.assertEqual(cl.obligations("p.md, O1; p.md#thm1; paper:x_2009#r"), set())
        # What is written in another way matches no obligation, but does not vanish.
        for odd in ("p.md#O1b", "(p.md#O1)", "p.md#O1 and q.md#O2", "p.md#o1", "p.md# O1", "#O3"):
            self.assertEqual(cl.obligations("variant; " + odd), {odd}, odd)


class ReadingTests(unittest.TestCase):
    def problems(self, text):
        return cl.parse(text)[1]

    def test_the_protocol_s_table(self):
        rows, problems = cl.parse("---\nartifact: project_citation_lock\n---\n\n# Lock\n\n" + HEAD
                                  + row(purpose="Load-bearing") + "\nAdded later.\n\n" + row(site=r"a\|b"))
        self.assertEqual(problems, [])
        self.assertEqual([(r["site"], r["reference"], r["purpose"], r["level"], r["line"]) for r in rows],
                         [("s", "paper:x_2009#r", "load_bearing", "source_checked", 9),
                          ("a|b", "paper:x_2009#r", "attribution", "source_checked", 13)])

    def test_what_is_hidden_is_not_read(self):
        for before, after in (("<!--\n", "-->\n"), ("```\n", "```\n"), ("   ~~~md\n", "   ~~~~\n"), ("````\n```\n", "````\n")):
            with self.subTest(before=before):
                rows, problems = cl.parse(HEAD + before + row() + after + row(site="t"))
                self.assertEqual(([r["site"] for r in rows], problems), (["t"], []))
        # Three backquotes inside a line are code in the text, not the start of a block.
        rows, problems = cl.parse(HEAD + "```a``` is the site.\n" + row())
        self.assertEqual((len(rows), problems), (1, []))

    def test_the_mark_in_a_comment_of_a_row_counts(self):
        for bridge in ("form: a <!-- TBD: check the constant -->", "`form: a <!-- TBD -->`", "form: a <!--TBD-->; read"):
            rows, problems = cl.parse(HEAD + row(purpose="standard_tool", bridge=bridge))
            self.assertEqual((len(cl.proof_gaps(rows[0])), problems), (1, []), bridge)
        rows, problems = cl.parse(HEAD + "<!-- " + row(reference="paper:x_2009#TBD").strip() + " -->\n<!-- TBD\n" + row() + "-->\n"
                                  + row(purpose="standard_tool", bridge="form: a <!-- read in full -->"))
        self.assertEqual(([cl.proof_gaps(r) for r in rows], problems), ([[]], []))

    def test_what_never_ends_is_a_problem(self):
        for mark in ("<!-- note\n", "```\n", "~~~ md\n"):
            with self.subTest(mark=mark):
                self.assertEqual(len(self.problems(HEAD + row() + mark + row(site="t"))), 1)

    def test_a_removal_that_removes_nothing_is_a_problem(self):
        # Else the old row stays in force, and a gate accepts what was withdrawn.
        for bridge in ("n/a", "", "removed from the text", "replaces attribution", "not-replaces: attribution",
                       "Replaces: attribution", "replaces: attributions", "replaces: standard_tool"):
            with self.subTest(bridge=bridge):
                self.assertEqual(len(self.problems(HEAD + row() + row(purpose="none", bridge=bridge))), 1)
        gone = {"purpose": "none", "bridge": "replaces: attribution"}
        for other in ({"site": "t"}, {"reference": "paper:x_2010#r"}):
            with self.subTest(other=other):
                self.assertEqual(len(self.problems(HEAD + row() + row(**gone, **other))), 1)
        self.assertEqual(len(self.problems(HEAD + row(**gone) + row())), 1)            # the row has to stand above
        # So is a downgrade that names its old purpose in another form.
        for bridge in ("replaces the comparative claim", "replaced: comparative", "replaces: comparative, attribution"):
            with self.subTest(bridge=bridge):
                self.assertEqual(len(self.problems(HEAD + row(purpose="comparative") + row(bridge=bridge))), 1)

    def test_a_row_without_a_key_is_a_problem(self):
        for blank in ("", "-", "\u2014", "n/a", "TBD"):
            with self.subTest(blank=blank):
                self.assertEqual(len(self.problems(HEAD + row(reference=blank))), 1)
                self.assertEqual(len(self.problems(HEAD + row(site=blank))), 1)
                self.assertEqual(len(self.problems(HEAD + row() + row(reference=blank, purpose="none",
                                                                      bridge="replaces: attribution"))), 1)

    def test_the_pipes_at_the_ends_are_optional(self):
        """What a line holds decides, and not whether it looks like a row: else a removal would pass unseen."""
        def bare(text):
            return "".join(x.strip("|\n ") + "\n" for x in text.splitlines())
        gone = {"purpose": "none", "bridge": "replaces: attribution"}
        for rest in (row(**gone), row(reference="", **gone), row(reference="y_2010", **gone), row(purpose="cited")):
            for between in ("", "\n", "\nRemoved on revision.\n\n"):
                with self.subTest(rest=rest, between=between):
                    full, short = cl.parse(HEAD + row() + between + rest), cl.parse(bare(HEAD + row()) + between + bare(rest))
                    self.assertEqual([r["site"] for r in full[0]], [r["site"] for r in short[0]])
                    self.assertEqual(len(full[1]), len(short[1]))
        for piece in ("s | | none", "s | none"):
            self.assertEqual(len(self.problems(HEAD + row() + "\n" + piece + "\n")), 1, piece)
        self.assertEqual(self.problems(HEAD + row() + "\nHere a \\| b is text.\n"), [])

    def test_a_damaged_byte_is_a_problem_wherever_it_stands(self):
        good = "\ufeff" + HEAD + row() + row(purpose="none", bridge="replaces: attribution") + "\n<!-- caf\u00e9 -->\n"
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "lock.md"
            path.write_bytes(good.encode("utf-8"))
            self.assertEqual(cl.read(path)[1], [])
            for old, at in ((b"paper:x_2009#r` | none", "line 4:"), (b"replaces", "line 4:"), (b"caf", "line 6:")):
                with self.subTest(old=old):
                    path.write_bytes(good.encode("utf-8").replace(old, b"\xff" + old[1:]))
                    problems = cl.read(path)[1]
                    self.assertTrue(problems and problems[0].startswith(at), problems)
                    # Saved again by a program that put a replacement character there.
                    path.write_text(path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                    self.assertEqual(cl.read(path)[1], problems)

    def test_every_line_that_is_not_a_row_of_the_table_is_a_problem(self):
        swapped = line(NAMES[0], NAMES[2], NAMES[1], *NAMES[3:]) + "|---" * 10 + "|\n"
        for text in ("", "All citations were checked.\n", row(), HEAD + line("s", "paper:x_2009#r", "attribution"),
                     HEAD + row(purpose="cited"), swapped, line(*NAMES[:9]) + "|---" * 9 + "|\n",
                     HEAD.replace("Citation site", "Where") + row()):
            with self.subTest(text=text[:60]):
                self.assertTrue(self.problems(text))
        self.assertEqual(cl.parse(HEAD), ([], []))
        self.assertEqual(self.problems(HEAD.replace("Citation purpose", "Purpose") + row()), [])


if __name__ == "__main__":
    unittest.main()
