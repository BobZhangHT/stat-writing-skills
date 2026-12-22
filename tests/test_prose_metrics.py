"""
Stdlib unittest for prose_metrics.py.

Run from repo root:
    python -m unittest tests.test_prose_metrics
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "stat-shared-references" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import prose_metrics as pm  # noqa: E402

PAPER = r"""\documentclass{article}
\newtheorem{theorem}{Theorem}
\newtheorem{remark}{Remark}
\begin{document}
\title{A test}
\begin{abstract}
We study the mean of a sample. The estimator is consistent.
\end{abstract}
\maketitle
\section{Introduction}
Estimating a mean is a classical problem with a long history in statistics and many uses in practice. We revisit it under heavy tails, where the sample mean can fail badly; the median of means does not. Our analysis gives a deviation bound that holds for every sample size.

The rest of the paper is organized as follows. Section~\ref{sec:res} states the result and Section~\ref{sec:disc} discusses it.

\section{Main result}\label{sec:res}
Let $X_1,\dots,X_n$ be independent with mean $\mu$ and variance $\sigma^2$, and let $\hat\mu$ be the median of means estimator built from $k$ blocks of equal size.
\begin{theorem}\label{thm:a}
For every $\delta$, with probability at least $1-\delta$, $|\hat\mu-\mu| \le C\sigma\sqrt{\log(1/\delta)/n}$.
\end{theorem}
The bound matches the sub-Gaussian rate. It needs only a finite variance, which is the point of the construction \citep{lm2019}.

This is a novel and very powerful result (see the discussion in the next section for details). Importantly, it is sharp: no estimator does better.
\begin{theorem}\label{thm:b}
The constant $C$ cannot be improved beyond an absolute factor in the worst case over all distributions.
\end{theorem}
\begin{remark}
The lower bound uses two Gaussian distributions with nearby means. It shows the rate cannot be improved. The constant is not optimized.
\end{remark}

\section{Discussion}\label{sec:disc}
In this section we discuss extensions of the result to the multivariate case and to dependent data, which remain open in general.
\appendix
\section{Proofs}
This appendix text must not be counted as main-text prose because it lies after the appendix command.
\end{document}
"""


def prof(text: str) -> dict:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "paper.tex"
        p.write_text(text, encoding="utf-8")
        return pm.profile(p)


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.p = prof(PAPER)

    def test_structure(self):
        self.assertEqual(self.p["sections"], 3)
        self.assertEqual(self.p["abstract_words"], 11)
        self.assertEqual(self.p["main_results"], 2)
        self.assertEqual(self.p["units_by_kind"], {"theorem": 2, "remark": 1})
        self.assertTrue(self.p["intro_has_roadmap"])
        self.assertFalse(self.p["intro_has_list"])
        self.assertEqual(self.p["intro_paragraphs"], 2)

    def test_appendix_excluded(self):
        self.assertEqual(self.p["main_prose_words"], prof(PAPER.replace(
            "This appendix text must not be counted", "Different appendix words are not counted either"))[
            "main_prose_words"])

    def test_commentary_counts_following_prose_and_remark(self):
        # Theorem 1 is followed by a two-sentence paragraph; Theorem 2 by a three-sentence remark.
        self.assertEqual(self.p["commentary_sentences_median"], 2.5)

    def test_style_counts(self):
        self.assertGreater(self.p["hype_per_1000"], 0)          # novel, powerful
        self.assertGreater(self.p["intensifiers_per_1000"], 0)  # very
        self.assertGreater(self.p["filler_per_1000"], 0)        # Importantly
        self.assertGreater(self.p["semicolons_per_1000"], 0)
        self.assertGreater(self.p["paren_asides_per_1000"], 0)  # (see the discussion ... for details)
        self.assertGreater(self.p["prose_colons_per_1000"], 0)  # "sharp: no estimator"
        self.assertEqual(self.p["in_this_section_openers"], 1)

    def test_clean_prose_tokens(self):
        t = pm.clean_prose(r"As \citet{a} show in Section~\ref{s}, $x_n \to 0$ \emph{fast}.")
        self.assertEqual(pm.words(t), 8)                       # As C show in Section 1 X fast
        self.assertNotIn("\\", t)


class ParserTest(unittest.TestCase):
    def test_proof_section_is_skipped_not_truncating(self):
        with_proofs = PAPER.replace(r"\section{Discussion}\label{sec:disc}",
                                    "\\section{Proofs}\nThe proof of the main theorem uses a blocking argument "
                                    "and a union bound over blocks.\n\n\\section{Discussion}\\label{sec:disc}")
        p, q = prof(PAPER), prof(with_proofs)
        self.assertEqual(q["main_prose_words"], p["main_prose_words"])   # discussion still counted
        self.assertEqual(q["sections"], p["sections"])
        self.assertEqual(q["main_text_proofs"], p["main_text_proofs"] + 1)

    def test_lead_in_is_not_a_one_sentence_paragraph(self):
        # Six paragraphs; the one-sentence paragraph before Theorem 1 is a lead-in and is not counted,
        # the one-sentence discussion paragraph is (1/6, not 2/6).
        self.assertEqual(prof(PAPER)["para_one_sentence_share"], round(1 / 6, 3))

    def test_short_paragraph_counts_as_commentary(self):
        short = PAPER.replace("The bound matches the sub-Gaussian rate. It needs only a finite variance, which is "
                              "the point of the construction \\citep{lm2019}.", "The rate is sharp.")
        self.assertEqual(prof(short)["commentary_sentences_median"], 2.0)   # 1 and 3


class DeclarationTest(unittest.TestCase):
    """The profile does not depend on how the paper declares its theorems."""
    DECL = "\\newtheorem{theorem}{Theorem}"

    def same(self, declaration, begin="\\begin{theorem}", end="\\end{theorem}"):
        self.assertIn(self.DECL, PAPER)
        text = PAPER.replace(self.DECL, declaration).replace("\\begin{theorem}", begin).replace("\\end{theorem}", end)
        a, b = prof(PAPER), prof(text)
        self.assertEqual({k: (a[k], b[k]) for k in a if a[k] != b[k]}, {})

    def test_ways_to_declare(self):
        self.same("\\newtheorem{theorem}{\\textbf{Theorem}}[section]")
        self.same("\\newtheorem{theorem}{\\protect\\theoremname}")
        self.same("\\newtheorem*{result*}{Main Theorem}", "\\begin{result*}", "\\end{result*}")
        self.same("\\declaretheorem[style=plain, name=Theorem]{zz}", "\\begin{zz}", "\\end{zz}")
        self.same("\\newtheorem{inner}{Theorem}\\newenvironment{boxed}{\\begin{mdframed}\\begin{inner}}"
                  "{\\end{inner}\\end{mdframed}}", "\\begin{boxed}", "\\end{boxed}")

    def test_restatable(self):
        self.same(self.DECL, "\\begin{restatable}{theorem}{again}", "\\end{restatable}")

    def test_a_statement_of_unknown_kind_is_not_prose(self):
        text = PAPER.replace(self.DECL, self.DECL + "\\newtheorem{obs}{Observation}")
        obs = text.replace("\\section{Discussion}", "\\begin{obs}\nMany words that belong to a statement.\n\\end{obs}\n"
                                                    "\\section{Discussion}")
        self.assertEqual(prof(obs)["units_by_kind"]["observation"], 1)
        self.assertEqual(prof(obs)["main_prose_words"], prof(PAPER)["main_prose_words"])

    def test_own_proof_environment(self):
        body = "\\begin{myproof}\nA few words that prove it.\n\\end{myproof}\n\\section{Discussion}"
        text = PAPER.replace(self.DECL, self.DECL + "\\newenvironment{myproof}{\\begin{proof}}{\\end{proof}}")
        p = prof(text.replace("\\section{Discussion}", body))
        self.assertEqual((p["main_text_proofs"], p["main_text_proof_words"]), (1, 6))
        self.assertEqual(p["main_prose_words"], prof(PAPER)["main_prose_words"])


class ConnectiveTest(unittest.TestCase):
    DOC = (r"\begin{document}" "\n" r"\section{Setting}" "\n"
           "Moreover, the first paragraph opens on an additive connective and is long enough to count. "
           "However, it then contrasts with what came before. The third sentence opens plainly on its subject.\n\n"
           "We study a second paragraph that opens on its subject with enough words here. Thus the estimator is "
           "consistent in this design. First-order conditions hold at the optimum of the criterion. Further work "
           "would extend the analysis to the dependent case.\n\n"
           "Under the null hypothesis the statistic is pivotal for every sample size we consider. In particular, "
           "its law does not depend on the variance.\n"
           r"\end{document}" "\n")

    def test_connective_shares(self):
        p = prof(self.DOC)
        # Inner sentences: However, Thus and In particular count; First-order and "Further work" do not.
        self.assertEqual(p["connective_share_inner"], 0.5)
        # Paragraph openings: only "Moreover," is a contrast, consequence or addition ("Under" is a condition).
        self.assertEqual(p["connective_share_par_open"], round(1 / 3, 3))
        self.assertEqual(p["additive_per_1000"], round(1000 / p["main_prose_words"], 2))

    def test_connective_classes(self):
        m = lambda rx, s: bool(rx.match(pm._lead(s)))  # noqa: E731
        self.assertTrue(m(pm.CONNECTIVE_RE, "(However, the bound is loose.)"))
        self.assertTrue(m(pm.CONNECTIVE_RE, "We now turn to the proof."))
        self.assertFalse(m(pm.CONNECTIVE_RE, "Thereafter the chain mixes."))
        self.assertFalse(m(pm.CONNECTIVE_RE, "This bound is sharp."))
        self.assertFalse(m(pm.PAR_OPEN_CONNECTIVE_RE, "Finally, we discuss extensions."))
        self.assertTrue(m(pm.PAR_OPEN_CONNECTIVE_RE, "However, the rate is slow."))
        self.assertTrue(m(pm.CONNECTIVE_RE, "In\nparticular, the bound is sharp."))     # line break in source
        self.assertTrue(m(pm.CONNECTIVE_RE, "First we consider the null."))
        self.assertFalse(m(pm.CONNECTIVE_RE, "So large a bias is rare."))
        self.assertFalse(m(pm.CONNECTIVE_RE, "Overall risk is bounded."))
        self.assertFalse(m(pm.CONNECTIVE_RE, "That is the case here."))
        self.assertIn("additive_per_1000", pm.UPPER_ONLY)
        self.assertIn("connective_share_par_open", pm.UPPER_ONLY)
        self.assertNotIn("connective_share_inner", pm.UPPER_ONLY)   # too few links is also worth a look

    def test_position_and_paragraph_breaks(self):
        body = lambda t: prof(r"\begin{document}" "\n" r"\section{Setting}" "\n" + t + "\n" r"\end{document}" "\n")  # noqa
        # A two-word first sentence is dropped from the counts but keeps However inside the paragraph.
        p = body("Bias dominates. However, the variance term shrinks at the faster rate in this design.")
        self.assertEqual((p["connective_share_inner"], p["connective_share_par_open"]), (1.0, 0.0))
        # An explicit \par starts a new paragraph, so However opens it.
        p = body("The bias term dominates the error in this design. \\par However, the variance term shrinks "
                 "at the faster rate here.")
        self.assertEqual(p["connective_share_par_open"], 0.5)
        # Blank lines between list items do not turn the items into paragraphs.
        lst = ("We study the estimator defined by the following two steps in this design.\n"
               "\\begin{itemize}\n\\item Moreover, fit the model to the first half of the data.\n\n"
               "\\item Then evaluate the fitted model on the second half of the data.\n\\end{itemize}")
        p = body(lst)
        self.assertEqual((p["connective_share_par_open"], p["additive_per_1000"]), (0.0, 0.0))  # lead-in only

    def test_list_layout_does_not_change_metrics(self):
        body = lambda t: prof(r"\begin{document}" "\n" r"\section{Setting}" "\n" + t + "\n" r"\end{document}" "\n")  # noqa
        before = "We consider an estimator built in two steps. Moreover, both steps use the same sample here."
        items = ("\\begin{itemize}\n\\item fit the model on the first half of the data\n\n"
                 "\\begin{itemize}\n\\item with a ridge penalty\n\\end{itemize}\n\n"
                 "\\item However, evaluate the fit on the second half of the data\n\\end{itemize}")
        after = "The two halves are independent. Thus the evaluation is unbiased for the risk of the fit."
        tight, loose = body(before + "\n" + items + "\n" + after), body(before + "\n\n" + items + "\n\n" + after)
        keys = ("connective_share_inner", "connective_share_par_open", "additive_per_1000", "para_sentences_median")
        self.assertEqual([tight[k] for k in keys], [loose[k] for k in keys])
        self.assertEqual(tight["connective_share_inner"], 1.0)      # Moreover and Thus; list items not counted
        self.assertEqual(tight["lists"], 2)

    def test_closing_quote_ends_sentence(self):
        self.assertEqual(len(pm.sentences('The rate is called "fast." However, it is not optimal.')), 2)
        self.assertEqual(len(pm.sentences("The bound holds (see Section 2.) Thus the rate follows.")), 2)
        self.assertEqual(len(pm.sentences('It holds (called "fast.") However, it is not optimal.')), 2)
        t = pm.clean_prose("We call it \u201cfast.\u201d However, it is not optimal.")
        self.assertEqual(len(pm.sentences(t)), 2)
        self.assertEqual(len(pm.sentences("We compare (following Smith et al.) Gaussian and Student laws.")), 1)
        t = pm.clean_prose("The rate is slow. \u2018Fast\u2019 rates need more structure.")
        self.assertEqual(len(pm.sentences(t)), 2)

    def test_footnote_par_and_spaced_list(self):
        body = lambda t: prof(r"\begin{document}" "\n" r"\section{Setting}" "\n" + t + "\n" r"\end{document}" "\n")  # noqa
        plain = body("The bias term dominates the error in this design. However, the variance term shrinks fast.")
        noted = body("The bias term dominates the error in this design.\\footnote{A first note.\\par\n\nA second "
                     "note with several more words.} However, the variance term shrinks fast.")
        keys = ("main_prose_words", "para_sentences_median", "connective_share_inner", "connective_share_par_open")
        self.assertEqual([plain[k] for k in keys], [noted[k] for k in keys])
        self.assertEqual(noted["footnotes"], 1)
        listed = body("The bias term dominates the error in this design.\\footnote{Two cases:\n\\begin{enumerate}"
                      "\n\\item a first case\n\n\\item a second case\n\\end{enumerate}} However, the variance term "
                      "shrinks fast.")
        self.assertEqual([plain[k] for k in keys], [listed[k] for k in keys])
        self.assertEqual((listed["lists"], listed["footnotes"]), (0, 1))
        lst = ("We study the estimator defined by the following two steps in this design.\n"
               "\\begin {itemize}\n\\item Moreover, fit the model to the first half of the data.\n\n"
               "\\item However, evaluate the fit on the second half.\n\\end {itemize}")
        p = body(lst)
        self.assertEqual((p["connective_share_par_open"], p["additive_per_1000"], p["lists"]), (0.0, 0.0, 1))

    def test_clause_and_imperative_openers(self):
        m = lambda s: bool(pm.CONNECTIVE_RE.match(pm._lead(s)))  # noqa: E731
        self.assertTrue(m("So the relationship holds for every n."))
        self.assertTrue(m("First suppose that the noise is Gaussian."))
        self.assertFalse(m("So far the noise was Gaussian."))
        self.assertFalse(m("First-order conditions hold."))


class BandsTest(unittest.TestCase):
    def test_build_and_compare(self):
        a = prof(PAPER)
        b = prof(PAPER.replace("very powerful", "useful"))
        bands = pm.build_bands([dict(a, key="a"), dict(b, key="b")] * 5)
        self.assertEqual(bands["n_papers"], 10)
        self.assertIn("sent_words_median", bands["metrics"])
        rows = pm.compare(dict(a, abstract_words=1000), bands)
        self.assertIn(("CANDIDATE", "abstract_words"), [(r[0], r[1]) for r in rows])

    def test_upper_only_and_venue(self):
        a = prof(PAPER)
        bands = pm.build_bands([dict(a, key="a", venue="Biometrika")] +
                               [dict(a, key="b", venue="JASA T&M", abstract_words=200, hype_per_1000=9.0),
                                dict(a, key="c", venue="JASA ACS", abstract_words=220, hype_per_1000=9.0)] * 5)
        self.assertEqual(sorted(bands["by_venue"]), ["Biometrika", "JASA"])
        self.assertEqual(bands["by_venue"]["JASA"]["abstract_words"], {"min": 200, "max": 220, "n": 10})
        status = {r[1]: r[0] for r in pm.compare(dict(a, hype_per_1000=0.0, abstract_words=11), bands)}
        self.assertEqual(status["hype_per_1000"], "INFO")         # below the band is fine for a habit count
        self.assertEqual(status["abstract_words"], "CANDIDATE")   # 11 words is below the pooled band
        status = {r[1]: r[0] for r in pm.compare(dict(a, abstract_words=11), bands, "biometrika")}
        self.assertEqual(status["abstract_words"], "INFO")        # inside the Biometrika range

    def test_venue_range_decides_length(self):
        a = prof(PAPER)
        bands = pm.build_bands([dict(a, key=k, venue=v, intro_words=w) for k, v, w in
                                [("a", "Biometrika", 400), ("b", "Biometrika", 600), ("c", "JASA T&M", 1500),
                                 ("d", "JASA ACS", 1900), ("e", "AoS", 2500)] * 2])
        st = lambda v, w: {r[1]: r[0] for r in pm.compare(dict(a, intro_words=w), bands, v)}["intro_words"]  # noqa
        self.assertEqual(st("Biometrika", 1500), "CANDIDATE")   # inside the pooled band, outside the venue
        self.assertEqual(st("biometrika", 500), "INFO")
        self.assertEqual(st("JASA T&M", 1600), "INFO")          # normalized to JASA
        self.assertEqual(pm.venue_family("JASA ACS"), "JASA")
        self.assertEqual(pm.venue_family("Bernoulli"), "")

    def test_second_group(self):
        a = prof(PAPER)
        bands = pm.build_bands([dict(a, key=k, abstract_words=w, venue="JASA") for k, w in (("a", 170), ("b", 180))] * 5)
        second = pm.build_bands([dict(a, key=k, abstract_words=w, venue="JASA") for k, w in (("c", 200), ("d", 240))] * 5)
        both = dict(bands, recent=dict(second, title="papers of the second group"))
        self.assertIsNone(pm.bands_problem(both))
        st = lambda w, b, v=None: {r[1]: r[0] for r in pm.compare(dict(a, abstract_words=w), b, v)}["abstract_words"]  # noqa
        self.assertEqual([st(230, bands), st(230, both), st(175, both), st(400, both)],
                         ["CANDIDATE", "INFO", "INFO", "CANDIDATE"])     # outside both groups, or not a candidate
        self.assertEqual([st(w, both, "JASA") for w in (230, 260, 160)], ["INFO", "CANDIDATE", "CANDIDATE"])
        self.assertEqual([st(190, both), st(190, both, "JASA")], ["INFO", "INFO"])    # between the two groups
        text = next(r[2] for r in pm.compare(dict(a, abstract_words=230), both) if r[1] == "abstract_words")
        self.assertIn("papers of the second group: median", text)
        share = next(r[2] for r in pm.compare(a, both) if r[1] == "intro_has_list")
        self.assertEqual(share.count("of 10 papers"), 2)
        for broken in ({"title": "x"}, dict(second), dict(second, title="x", metrics={}), None):
            self.assertIn("second group", pm.bands_problem(dict(bands, recent=broken)))

    def test_a_flag_needs_both_groups(self):
        a = prof(PAPER)
        both = pm.build_bands([dict(a, key=k, abstract_words=w, venue="JASA") for k, w in (("a", 170), ("b", 180))] * 5)
        both["recent"] = dict(pm.build_bands([dict(a, key="c", abstract_words=200, venue="JASA")] * 10), title="new papers")
        def row(v=None, **without):                                              # noqa: E306
            b = copy.deepcopy(both)
            for name, table in without.items():
                group = b if name == "first" else b["recent"]
                del group["by_venue"]["JASA"]["abstract_words"]                  # a range needs a band beside it
                if table == "metrics":
                    del group["metrics"]["abstract_words"]
            self.assertIsNone(pm.bands_problem(b))
            return next(r for r in pm.compare(dict(a, abstract_words=400), b, v) if r[1] == "abstract_words")
        self.assertEqual([row()[0], row("JASA")[0]], ["CANDIDATE", "CANDIDATE"])
        for group, name in (("first", "exemplars"), ("second", "new papers")):   # the measure is missing in one group
            status, _, text = row(**{group: "metrics"})
            self.assertEqual(status, "INFO")
            self.assertIn(f"{name}: not measured", text)
            self.assertIn("not judged", text)
        for group, name in (("first", "exemplars"), ("second", "new papers")):   # the venue range is missing in one
            status, _, text = row("JASA", **{group: "by_venue"})
            self.assertEqual(status, "INFO")
            self.assertIn(f"no JASA range for the {name}", text)
            self.assertEqual(row(**{group: "by_venue"})[0], "CANDIDATE")         # without --venue nothing is missing
        status, _, text = row("JASA", first="by_venue", second="by_venue")           # the venue is unknown to both
        self.assertEqual([status, text.count("no JASA range for the"), "not judged" in text], ["INFO", 2, True])
        self.assertEqual(row(first="by_venue", second="by_venue")[0], "CANDIDATE")

    def test_a_venue_is_never_replaced_by_the_pooled_band(self):
        a = prof(PAPER)                                                          # a file with one group, no venues
        bands = pm.build_bands([dict(a, key=k, abstract_words=w) for k, w in (("a", 170), ("b", 180))] * 5)
        rows = lambda v: {r[1]: r for r in pm.compare(dict(a, abstract_words=1, hype_per_1000=99.0), bands, v)}  # noqa
        self.assertEqual(rows(None)["abstract_words"][0], "CANDIDATE")
        self.assertEqual(rows("JASA")["abstract_words"][0], "INFO")
        self.assertIn("no JASA range for the exemplars; not judged", rows("JASA")["abstract_words"][2])
        self.assertEqual(rows("JASA")["hype_per_1000"][0], "CANDIDATE")          # habits are always judged pooled

    def test_no_bands_from_unusable_files(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, base, out = (Path(d) / n for n in ("good.json", "bad.json", "base.json", "out.json"))
            good.write_text(json.dumps(dict(prof(PAPER), key="a")), encoding="utf-8")
            nine = [str(good)] * 9
            self.assertEqual(pm.main(["--build-bands", str(good), *nine, "--out", str(base)]), 0)
            def refused(*args):                                                  # noqa: E306
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    self.assertEqual(pm.main(["--build-bands", *args, "--out", str(out)]), 2)
                self.assertFalse(out.exists())
                return err.getvalue()
            self.assertIn("missing.json", refused(str(Path(d) / "missing.json"), *nine))
            self.assertIn("9 profiles, but the bands need 10", refused(*nine))
            self.assertIn("9 profiles, but the bands need 10", refused(*nine, "--recent-of", str(base)))
            changed = lambda **new: json.dumps(dict(prof(PAPER), **new))         # noqa: E731
            for text, says in (("not json", "error"), ("[1]", "not a profile"), ("{}", "not a profile"),
                               ("[" * 100000, "error"), (changed(venue=3), "venue"),
                               (changed(intro_has_list="no"), "intro_has_list"),
                               (changed(intro_has_list=None), "intro_has_list"),
                               (changed(intro_has_list=1), "intro_has_list"),
                               (changed(abstract_words="bad"), "abstract_words"),
                               (changed(abstract_words=True), "abstract_words"),
                               (changed(abstract_words=None), "abstract_words"),
                               (changed(abstract_words=-1), "abstract_words"),
                               (changed(abstract_words=float("nan")), "abstract_words"),
                               (changed(sent_words_median=float("inf")), "sent_words_median"),
                               (changed(abstract_words=10 ** 500), "abstract_words"),
                               (changed(year=float("nan")), "error")):
                bad.write_text(text, encoding="utf-8")
                self.assertIn(says, refused(*nine, str(bad)))
            bad.write_text(changed(sent_over_35_share=None), encoding="utf-8")       # nine papers with a share: no band for it
            ten = Path(d) / "ten.json"
            self.assertEqual(pm.main(["--build-bands", *nine, str(bad), "--out", str(ten)]), 0)
            self.assertNotIn("sent_over_35_share", json.loads(ten.read_text(encoding="utf-8"))["metrics"])
            for text in ("[]", '{"metrics": {}}', '{"n_papers": 1, "metrics": {"abstract_words": {"n": 1}}}'):
                bad.write_text(text, encoding="utf-8")
                self.assertIn("bad.json", refused(str(good), *nine, "--recent-of", str(bad)))
            self.assertEqual(pm.main(["--build-bands", str(good), *nine, "--recent-of", str(base),
                                      "--out", str(Path(d) / "no such folder" / "out.json")]), 2)

    def test_second_group_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            one, two, base, out = (str(Path(d) / n) for n in ("a.json", "b.json", "base.json", "out.json"))
            for f, w in ((one, 170), (two, 240)):
                Path(f).write_text(json.dumps(dict(prof(PAPER), key=f, abstract_words=w)), encoding="utf-8")
            self.assertEqual(pm.main(["--build-bands", *[one] * 10, "--out", base]), 0)
            self.assertEqual(pm.main(["--build-bands", *[two] * 10, "--recent-of", base, "--title", "new papers", "--out", out]), 0)
            old, new = (json.loads(Path(f).read_text(encoding="utf-8")) for f in (base, out))
            self.assertEqual(new.pop("recent")["title"], "new papers")
            self.assertEqual(new, old)                                   # the first group is kept as it was

    def test_cli_rejects_bad_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "paper.tex"
            p.write_text(PAPER, encoding="utf-8")
            self.assertEqual(pm.main(["--main", str(p), "--bands", str(Path(d) / "missing.json")]), 2)
            shipped = str(ROOT / "stat-shared-references" / "exemplar_prose_bands.json")
            self.assertEqual(pm.main(["--main", str(p), "--bands", shipped, "--venue", "Bernoulli"]), 2)
            self.assertEqual(pm.main(["--main", str(p), "--bands", shipped, "--venue", "JASA T&M"]), 0)
            bad = Path(d) / "null.json"
            bad.write_text('{"metrics": null}', encoding="utf-8")
            self.assertEqual(pm.main(["--main", str(p), "--bands", str(bad)]), 2)
            ok = '"n_papers": 12, "metrics": {"abstract_words": {"p10": 1, "median": 2, "p90": 3, "n": 12}}'
            bad.write_text("{" + ok + ', "by_venue": {"JASA": {"abstract_words": {"min": 1, "max": 3, "n": 3}}}}', encoding="utf-8")
            self.assertEqual(pm.main(["--main", str(p), "--bands", str(bad)]), 0)
            for broken in ('{"metrics": {}}', '{"n_papers": 12, "metrics": {"abstract_words": {}}}',
                           "{" + ok + ', "by_venue": null}',
                           "{" + ok + ', "by_venue": {"JASA": {"abstract_words": {"min": 1, "max": 2}}}}',
                           "{" + ok + ', "by_venue": {"JASA": {"abstract_words": {"min": 2, "max": 1, "n": 3}}}}',
                           "{" + ok.replace('"p90": 3', '"p90": NaN') + "}",
                           "{" + ok.replace('"p90": 3', '"p90": 1') + "}",
                           "{" + ok.replace('"p90": 3', '"p90": 1' + "0" * 500) + "}",
                           "{" + ok.replace('"n_papers": 12', '"n_papers": true') + "}"):
                bad.write_text(broken, encoding="utf-8")
                self.assertEqual(pm.main(["--main", str(p), "--bands", str(bad)]), 2)

    def test_nothing_is_written_when_the_call_fails(self):
        with tempfile.TemporaryDirectory() as d:
            p, empty, out, bad = (Path(d) / n for n in ("paper.tex", "empty.tex", "out.json", "bad.json"))
            p.write_text(PAPER, encoding="utf-8")
            empty.write_text("\\documentclass{article}\n\\begin{document}\n\\end{document}\n", encoding="utf-8")
            bad.write_text("[]", encoding="utf-8")
            out.write_text("kept", encoding="utf-8")
            for args in (["--main", d], ["--main", str(Path(d) / "missing.tex")], ["--main", str(empty)],
                         ["--main", str(p), "--bands", str(bad)], ["--main", str(p), "--bands", d]):
                with contextlib.redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(pm.main([*args, "--json-out", str(out)]), 2, args)
                self.assertIn("error:", err.getvalue())
                self.assertEqual(out.read_text(encoding="utf-8"), "kept")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pm.main(["--main", str(p), "--json-out", str(Path(d) / "no folder" / "x.json")]), 2)
            self.assertEqual(pm.main(["--main", str(p), "--json-out", str(out)]), 0)
            self.assertIsNone(pm.profile_problem(json.loads(out.read_text(encoding="utf-8"))))

    def test_a_value_that_a_measure_cannot_have_is_refused(self):
        shipped = json.loads((ROOT / "stat-shared-references" / "exemplar_prose_bands.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            p, one, base, out = (Path(d) / n for n in ("paper.tex", "one.json", "base.json", "out.json"))
            p.write_text(PAPER, encoding="utf-8")
            good = prof(PAPER)

            def refused(says, *args):
                out.write_text("kept", encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(pm.main([str(a) for a in args]), 2, says)
                self.assertIn(says, err.getvalue())
                self.assertEqual(out.read_text(encoding="utf-8"), "kept")
            for key, value in (("venue", False), ("venue", []), ("intro_words", 2.5), ("sections", 0.5), ("lists", 1.5),
                               ("sent_over_35_share", 4), ("connective_share_inner", 1.01), ("we_per_1000", 2000), ("we_per_1000", None),
                               ("main_prose_words", 4), ("intro_words", 5), ("note_that_per_1000", 800), ("additive_per_1000", 334),
                               ("sent_words_median", 0), ("sent_words_p90", 20.05), ("para_words_median", 5), ("hedges_per_1000", 1.234),
                               ("sent_over_35_share", .1234), ("abstract_words", 1e300),
                               ("para_sentences_median", .25), ("para_sentences_median", 2.25)):
                one.write_text(json.dumps(dict(good, **{key: value})), encoding="utf-8")
                refused("venue" if key == "venue" else key, "--build-bands", *[one] * 10, "--out", out)
            quantiles = {"p10": 1, "median": 2, "p90": 3, "n": 16}
            for name, band in (("abstract_words", {"share_true": .2, "n": 16}), ("file", quantiles), ("intro_has_list", quantiles),
                               ("intro_has_list", {"share_true": 1.5, "n": 16}), ("abstract_words", dict(quantiles, n=0)),
                               ("abstract_words", dict(quantiles, n=-1)), ("abstract_words", dict(quantiles, n=2.5)),
                               ("abstract_words", dict(quantiles, n=17)), ("abstract_words", dict(quantiles, p10=-1)),
                               ("sent_over_35_share", quantiles), ("abstract_words", dict(quantiles, share_true=2)),
                               ("abstract_words", dict(quantiles, share_true=.5)), ("intro_has_list", dict(quantiles, share_true=.5)),
                               ("abstract_words", {"p10": .1, "median": .5, "p90": .9, "n": 1}), ("abstract_words", dict(quantiles, n=9)),
                               ("abstract_words", dict(quantiles, p10=1.25)), ("abstract_words", dict(quantiles, median=2.25)),
                               ("abstract_words", dict(quantiles, p90=1e308)), ("sent_words_median", quantiles),
                               ("para_words_median", quantiles), ("para_sentences_median", dict(quantiles, p10=.5)),
                               ("hype_per_1000", dict(quantiles, p90=1001)), ("note_that_per_1000", dict(quantiles, p90=501)),
                               ("intro_has_list", {"share_true": .5, "n": 9}), ("intro_has_list", {"share_true": .4, "n": 16}),
                               # 10.5 lies between papers with 10 and 11 words, and the median then above the second of them
                               ("abstract_words", {"p10": 10.5, "median": 10.5, "p90": 11, "n": 16}),
                               ("abstract_words", {"p10": 9, "median": 10.5, "p90": 10.5, "n": 16}),
                               # of 13 papers p10 lies a fifth of the way from the second to the third: 0.2 words only from 0 to 1
                               ("intro_words", {"p10": .2, "median": 80, "p90": 90, "n": 13}),
                               ("intro_words", {"p10": 1.2, "median": 5, "p90": 90, "n": 13}),
                               ("main_prose_words", {"p10": 5, "median": 50, "p90": 90, "n": 11}),
                               ("we_per_1000", {"p10": 1.234, "median": 2, "p90": 3, "n": 16}),
                               ("sent_over_35_share", {"p10": 0, "median": .2, "p90": 1.01, "n": 16})):
                for second in (False, True):
                    bands = copy.deepcopy(shipped)
                    (bands["recent"] if second else bands)["metrics"][name] = dict(band, n=26) if second and band["n"] == 17 else band
                    base.write_text(json.dumps(bands), encoding="utf-8")
                    refused(name, "--main", p, "--bands", base, "--json-out", out)
            for venue, ranges in (("Bernoulli", {}), ("JASA", {"footnotes": {"min": 0, "max": 1, "n": 2}}),
                                  # p10 of the sixteen abstracts is 137.5: two papers lie below it, and two above 213
                                  ("venues", {"abstract_words": {"min": 4, "max": 4, "n": 3}}),
                                  ("venues", {"abstract_words": {"min": 214, "max": 300, "n": 3}}),
                                  ("JASA", {"main_prose_words": {"min": 4, "max": 5000, "n": 2}}),
                                  ("JASA", {"sections": {"min": 1.5, "max": 2, "n": 2}}), ("JASA", {"sections": {"min": 1, "max": 2, "n": 0}}),
                                  ("JASA", {"sections": {"min": 1, "max": 2, "n": 1}}), ("JASA", {"sections": {"min": 1, "max": 2, "n": 2, "median": 1}})):
                base.write_text(json.dumps(dict(shipped, by_venue={"JASA" if venue == "venues" else venue: ranges})), encoding="utf-8")
                refused(venue, "--main", p, "--bands", base, "--json-out", out)
            bands = copy.deepcopy(shipped)
            bands["by_venue"] = {v: {"abstract_words": {"min": 100, "max": 300, "n": 9}} for v in ("JASA", "AoS")}
            base.write_text(json.dumps(bands), encoding="utf-8")
            refused("the venues have more papers with", "--main", p, "--bands", base, "--json-out", out)
            bands = copy.deepcopy(shipped)
            del bands["metrics"]["sections"]
            base.write_text(json.dumps(bands), encoding="utf-8")
            refused("has no band", "--main", p, "--bands", base, "--json-out", out)
            bands["by_venue"] = {"JASA": {"abstract_words": {"min": 4, "max": 4, "n": 2}}}       # as many as there can be
            self.assertIsNone(pm.bands_problem(bands))
            one = {"n_papers": 13, "metrics": {"intro_words": {"p10": 1.2, "median": 80, "p90": 90, "n": 13}}}
            self.assertIsNone(pm.bands_problem(one))                                    # a second paper without an introduction

    def test_what_papers_give_is_accepted(self):
        """Every number of papers, with counts, medians and 90th percentiles as they come."""
        rows = [dict(prof(PAPER), abstract_words=140 + 13 * k, sections=k % 4, para_sentences_median=1 + k / 2, sent_words_p90=20 + k / 10,
                     venue=["JASA", "Biometrika", None][k % 3]) for k in range(26)]
        self.assertEqual([pm.profile_problem(r) for r in rows], [None] * 26)
        for n in range(10, 27):
            self.assertIsNone(pm.bands_problem(pm.build_bands(rows[:n])))
        # Any values that a measure can have, papers without a paragraph among them.
        rng = random.Random(1)

        def paper():
            row = {"intro_has_list": rng.random() < .4, "venue": rng.choice(["JASA", "AoS", None])}
            for m in pm.BANDED:
                step, least = pm.STEP.get(m, .01), pm.LEAST.get(m, 0)
                most = min(pm.MOST.get(m, 90), 90)
                row[m] = round(min(least + step * rng.randint(0, int((most - least) / step)), most), 3)
                if m in pm.OR_NONE and rng.random() < .3:
                    row[m] = 0
            return {k: None if row["main_prose_words"] == 0 and k.endswith("_per_1000") else v for k, v in row.items()}
        for k in range(400):
            some = [paper() for _ in range(10 + k % 10)]
            self.assertEqual([pm.profile_problem(r) for r in some], [None] * len(some))
            self.assertIsNone(pm.bands_problem(pm.build_bands(some)), some)

    def test_an_error_on_the_way_leaves_the_old_file(self):
        with tempfile.TemporaryDirectory() as d:
            p, one, base = (Path(d) / n for n in ("paper.tex", "one.json", "base.json"))
            p.write_text(PAPER, encoding="utf-8")
            one.write_text(json.dumps(dict(prof(PAPER), key="a")), encoding="utf-8")
            self.assertEqual(pm.main(["--build-bands", *[str(one)] * 10, "--out", str(base)]), 0)
            before = base.read_bytes()
            one.write_text(json.dumps(dict(prof(PAPER), file="\ud800")), encoding="utf-8")     # no UTF-8 for this name
            add = ["--build-bands", *[str(one)] * 10, "--recent-of", str(base), "--out", str(base)]
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pm.main(add), 2)
                self.assertEqual(base.read_bytes(), before)
                one.write_text(json.dumps(dict(prof(PAPER), key="b")), encoding="utf-8")
                with mock.patch.object(pm.os, "replace", side_effect=OSError("disk full")):
                    self.assertEqual(pm.main(add), 2)
                    self.assertEqual(pm.main(["--main", str(p), "--json-out", str(base)]), 2)
                self.assertEqual(base.read_bytes(), before)
                bands = dict(json.loads(before), recent=dict(json.loads(before), title="\ud800"))
                one.write_text(json.dumps(bands), encoding="utf-8")                              # nor for this title
                self.assertEqual(pm.main(["--main", str(p), "--bands", str(one), "--json-out", str(base)]), 2)
            self.assertEqual(base.read_bytes(), before)
            self.assertEqual(sorted(x.name for x in Path(d).iterdir()), ["base.json", "one.json", "paper.tex"])

    def test_the_file_waits_for_the_report(self):
        class Full(io.StringIO):
            def flush(self):
                raise OSError("no space left")
        shipped = str(ROOT / "stat-shared-references" / "exemplar_prose_bands.json")
        with tempfile.TemporaryDirectory() as d:
            p, out = Path(d) / "paper.tex", Path(d) / "out.json"
            p.write_text(PAPER, encoding="utf-8")
            out.write_text("kept", encoding="utf-8")
            call = ["--main", str(p), "--bands", shipped, "--json-out", str(out)]
            with contextlib.redirect_stdout(Full()), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(pm.main(call), 2)
            self.assertIn("no space left", err.getvalue())
            self.assertEqual((out.read_text(encoding="utf-8"), len(list(Path(d).iterdir()))), ("kept", 2))
            bands, titled = json.loads(Path(shipped).read_text(encoding="utf-8")), Path(d) / "titled.json"
            bands["recent"]["title"] = "\u00c9tudes"
            titled.write_text(json.dumps(bands), encoding="utf-8")
            call[3] = str(titled)
            done = subprocess.run([sys.executable, str(SCRIPTS / "prose_metrics.py"), *call], capture_output=True,
                                  env=dict(os.environ, PYTHONIOENCODING="ascii"))
            self.assertEqual((done.returncode, done.stderr), (0, b""))
            self.assertIn("\u00c9tudes".encode("utf-8"), done.stdout)
            self.assertIn("main_prose_words", json.loads(out.read_text(encoding="utf-8")))

    @unittest.skipIf(os.name == "nt", "links, modes and devices of POSIX")
    def test_what_is_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            real, link = Path(d) / "real.json", Path(d) / "link.json"
            real.write_text("old", encoding="utf-8")
            real.chmod(0o640)
            link.symlink_to(real)
            pm.write_file(link, "new")
            self.assertEqual((link.is_symlink(), real.read_text(encoding="utf-8"), real.stat().st_mode & 0o777), (True, "new", 0o640))
            pm.write_file(Path(os.devnull), "gone")
            pipe = Path(d) / "pipe"
            os.mkfifo(pipe)
            reader = os.open(pipe, os.O_RDONLY | os.O_NONBLOCK)
            pm.write_file(pipe, "through")
            self.assertEqual(os.read(reader, 100), b"through")
            os.close(reader)
            self.assertEqual(sorted(x.name for x in Path(d).iterdir()), ["link.json", "pipe", "real.json"])

    def test_what_counts_as_prose(self):
        doc = "\\documentclass{article}\n\\begin{document}\n%s\n\\end{document}\n"
        for body in ("", "\\begin{abstract}$x$\\end{abstract}", "$x$ $y$ $z$ $a$ $b$ $c$.", "\\input{missing}", "\\section{Main results here}",
                     "\\input{a}\\input{b}\\bibliographystyle{plain}", "\\begin{equation}a = b\\end{equation}\n\n\\cite{a} \\cite{b}.",
                     "\\setcounter{section}{3}\\includegraphics[width=3cm]{plot}", "\\vspace{3pt plus 1pt minus 1pt}\\vskip 3pt plus 1pt minus 1pt",
                     "\\begin{abstract}\\begin{equation}xy = ab cd\\end{equation}\\end{abstract}", "\\begin{dmath}xy = ab cd\\end{dmath}",
                     "\\begin{abstract}\\[xy = ab cd\\]\\end{abstract}", "\\section{Introduction}\\begin{align*}xy &= ab cd\\end{align*}", "Semi-parametric.",
                     "\\begin {equation}xy = ab cd\\end {equation}", "\\begin{keywords}Random forests, causal inference\\end{keywords}",
                     "\\begin{keyword}[class=MSC]\\kwd{random forests}\\end{keyword}\\section{Introduction}$x$",
                     "Causal inference in random forests\n\nKeywords: matching, trees\n\\section{Introduction}$x$"):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "no prose found"):
                prof(doc % body)
        with self.assertRaisesRegex(ValueError, "no prose found"):
            prof("\\documentclass{article}\n\\usepackage{amsmath}\n")
        for body, n in (("\\section{Introduction}\nBias dominates. Variance vanishes.", 4), ("Bias dominates.", 2),
                        ("\\begin{abstract}We show a result.\\end{abstract}", 0), ("If $A$ is $B$, so is $C$.", 7)):
            with self.subTest(body=body):                                       # short pieces are there, but not measured
                p, rate = prof(doc % body), None if n < 6 else 0
                self.assertEqual((p["main_prose_words"], p["main_text_words"]), (n if n > 5 else 0, n))
                self.assertEqual((p["we_per_1000"], p["sent_over_35_share"], pm.profile_problem(p)), (rate, rate, None))
        p = prof(doc % "\\section{Introduction}\nLet $X$ be a predictor. Let $Y$ be a response. Set $Z$ to $X+Y$.")
        self.assertEqual((p["main_prose_words"], p["para_sentences_median"]), (14, 3))
        p = prof(doc % "\\section{Introduction}\nThe bias dominates the variance here.")
        self.assertEqual((p["main_prose_words"], p["abstract_words"]), (6, 0))

    def test_the_ways_to_set_a_display(self):
        """The same paragraph around one display, however it is written: its formula adds no words and one display."""
        doc = ("\\documentclass{article}\n%s\n\\begin{document}\n\\section{Introduction}\nWe compare the risks of two estimators, where"
               "\n%s\nholds for every sample size.\n\\end{document}\n")
        formula = "ab cd ef gh ij kl"
        first = prof(doc % ("", "\\begin{equation}%s\\end{equation}" % formula))
        self.assertEqual((first["main_prose_words"], first["displays_per_1000"]), (14, 71.43))
        ways = [("", "\\begin%s{%s}%s\\end%s{%s}" % (gap, name, formula, gap, name)) for gap in ("", " ", "\n") for name in
                ("equation*", "align", "dmath", "dmath*", "IEEEeqnarray", "empheq", "xalignat", "displaymath")]
        ways += [("", "\\[%s\\]" % formula), ("", "$$%s$$" % formula),
                 ("", "\\begin{dgroup}\\begin{dmath}ab\\end{dmath}\\begin{dmath}%s\\end{dmath}\\end{dgroup}" % formula)]
        ways += [(define % ("\\be", "\\begin{align}") + "\n" + define % ("\\ee", "\\end{align}"), "\\be %s \\ee" % formula)
                 for define in ("\\newcommand{%s}{%s}", "\\newcommand%s{%s}", "\\providecommand{%s}{ %s }", "\\def%s{%s}")]
        for head, display in ways:
            with self.subTest(head=head, display=display):
                self.assertEqual(prof(doc % (head, display)), first)
        for text, n in (("ab \\\\[2pt] cd", 0), ("ab \\\\*[2pt] cd", 0), ("\\begin{align}ab \\\\[2pt] cd\\end{align}", 1),
                        ("ab \\\\\\[cd\\]", 1)):                                # a line break with its length, and one before a display
            self.assertEqual(prof("\\begin{document}\n" + "One two three four five six. " * 2 + text + "\n\\end{document}\n")
                             ["displays_per_1000"] > 0, bool(n), text)
        # A shortcut for something else is left alone, and so is a longer name.
        p = prof(doc % ("\\newcommand{\\be}{\\begin{equation}}\\newcommand{\\bs}{\\begin{split}}", "\\beta{} \\bs a \\end{split}"))
        self.assertEqual(p["displays_per_1000"], 0)

    def test_the_text_before_the_first_section(self):
        """Without an abstract, up to forty words there are what a class leaves of the title page, and more is text."""
        doc = "\\begin{document}\n%s\n\\section{Results}\nWe compare the risks of two estimators.\n\\end{document}\n"
        for n, counted in ((0, 0), (40, 0), (41, 41), (80, 80)):
            p = prof(doc % " ".join(["word"] * n))
            self.assertEqual((p["main_text_words"], p["main_prose_words"], p["intro_words"]), (7 + counted,) * 3, n)

    def test_a_short_opening_after_the_abstract(self):
        """Three sentences between the abstract and the first section are text, in whatever way their formula is set."""
        doc = ("\\documentclass{article}\n\\title{Estimating a mean}\n\\begin{document}\n\\maketitle\n%s\n%s\n\\section{Model}\n"
               "The observations have unit variance and unknown means.\n\\end{document}\n")
        abstract = "\\begin{abstract}\nWe derive an interval for a selected mean.\n\\end{abstract}"
        lead = ("We observe independent Gaussian estimates and report only the largest.\nSelection biases the reported estimate upward.\n"
                "We ask how much wider an interval must be to retain conditional coverage.\n")
        counts = lambda p: (p["main_text_words"], p["intro_words"], round(p["displays_per_1000"] * p["main_prose_words"] / 1000))  # noqa: E731
        self.assertEqual(counts(prof(doc % (abstract, lead))), (37, 37, 0))
        formula = "\\Pr_{\\mu}\\{L_j(Y)\\leq\\mu_j\\leq U_j(Y)\\mid Y_j=\\max_{k}Y_k\\}\\geq 1-\\alpha."
        for way in ("\\begin{equation*}%s\\end{equation*}", "\\[%s\\]", "$$%s$$"):
            self.assertEqual(counts(prof(doc % (abstract, lead + way % formula))), (38, 38, 1), way)
            self.assertEqual(counts(prof(doc % ("\\abstract{We derive an interval.}", lead + way % formula))), (38, 38, 1), way)
        notes = ("\\textbf{Keywords:} conformal inference, selection, confidence intervals.", "2020 MSC classifications: 62F25, 62G15, 62J15.",
                 "Conditional coverage; selection; confidence intervals; Gaussian means.", "Department of Statistics, State University, Newtown.",
                 "Accepted for publication in a journal. Code to reproduce the results is available at \\url{https://a.org/b}.",
                 "The first two authors contributed equally to this work.", "The corresponding author is A. Example (a@b.org).",
                 "This version was completed in May of 2026.", "We thank two readers for their comments on this work.",
                 "Example University, Department of Statistics, Newtown.", "An earlier version of this paper was presented at a workshop.",
                 "The authors are listed in the order of the alphabet.", "This work was partially supported by a grant of a foundation.",
                 "Some key words: conditional inference, selection, winner's curse.",
                 "Data are available from the corresponding author upon reasonable request.",
                 "The data that support the findings of this study are available on request.",
                 "Code to reproduce the results is available in the online supplement.", "Our R package is available on CRAN.",
                 "Supplementary materials for this article are available online.")
        for note in notes:
            self.assertEqual(counts(prof(doc % (abstract, note))), (8, 8, 0), note)
            self.assertEqual(counts(prof(doc % (abstract, note + "\n\n" + lead))), (37, 37, 0), note)
            self.assertEqual(counts(prof(doc % (abstract, note + "\n\n" + lead * 2))), (66, 66, 0), note)
            self.assertEqual(counts(prof(doc % (abstract, lead + note + " " + lead)))[0] > 66, True, note)      # inside a paragraph
        # A word that a note could hold too makes no note of a sentence.
        for text in ("We study classification when the labels are noisy and the classes are not balanced.",
                     "Thanks to recent advances in sequencing, single cells can now be profiled.",
                     "This conclusion is supported by simulations and by theory in two settings.",
                     "Correspondence analysis is widely used for contingency tables in ecology.",
                     "Hospital records are now available from many countries with registries.",
                     "The first version of this estimator was proposed for independent errors.",
                     "We acknowledge that the model is simple and study its robustness.",
                     "Authors often report only the significant results of such trials.",
                     "Patients enter the study at different times; some leave before treatment begins; others remain under observation "
                     "until the study ends.", "The outcome is binary; the covariates are many; the sample is small.",
                     "Data are available from many hospitals, and analysts combine them.",
                     "The data, which are available online, show a trend that a linear model misses.",
                     "The software now available to hospitals ignores dependence among visits."):
            n = pm.words(text)
            self.assertEqual(counts(prof(doc % (abstract, text))), (8 + n, 8 + n, 0), text)
        # The profile and the report name each paragraph that is left out, so that a sentence cannot vanish unseen.
        p = prof(doc % (abstract, notes[0] + "\n\n" + lead + "\n\n" + notes[5]))
        self.assertEqual([x[:20] for x in p["front_notes"]], ["Keywords: conformal ", "The first two author"])
        self.assertIn('- not counted, read as a note before the first section (9 words): "The first two authors contributed',
                      pm.report([], {"n_papers": 16}, p["front_notes"]))
        short = ["Code is available on CRAN.", "Keywords: survival analysis.", "Data available on request."]       # also one of a few words
        p = prof(doc % (abstract, "\n\n".join(short) + "\n\nStable version\n\n1.5\n\n0.1cm\n\n" + lead))
        self.assertEqual((counts(p), p["front_notes"]), ((37, 37, 0), short))
        for front in ("Estimating a mean after selection", lead):               # without an abstract it may be anything
            self.assertEqual(counts(prof(doc % ("", front))), (8, 8, 0), front)
        self.assertEqual(counts(prof(doc % (lead, abstract))), (8, 8, 0))       # and so before the abstract
        # An abstract that is given before the document begins is printed by \\maketitle.
        for given in (abstract, "\\abstract{We derive an interval for a selected mean.}"):
            early = (doc % ("", lead)).replace("\\begin{document}", given + "\n\\begin{document}")
            for text in (early, early.replace("\\maketitle\n", "")):
                p = prof(text)
                self.assertEqual((p["abstract_words"], *counts(p)), (8, 37, 37, 0), given)

    def test_what_the_rates_refer_to(self):
        """As the head of the script says: additive openers per words of paragraphs, the others per words of paragraphs and
        lists, and displays, emphasis, em-dashes and colons before a word are counted in the short pieces too."""
        text = "Also, we compare the risks of two estimators."
        doc = "\\begin{document}\n%s\n\\end{document}\n"
        both = prof(doc % (text + "\n\\begin{itemize}\n\\item We compare the risks of two estimators.\n\\end{itemize}"))
        self.assertEqual((both["main_prose_words"], both["we_per_1000"], both["additive_per_1000"]), (16, 125, 125))
        only = prof(doc % "\\begin{itemize}\n\\item We compare the risks of two estimators.\n\\end{itemize}")
        self.assertEqual((only["main_prose_words"], only["we_per_1000"], only["additive_per_1000"]), (8, 125, None))
        for piece, key in (("\\emph{Bias dominates.}", "emphasis_per_1000"), ("Bias---variance.", "emdash_per_1000"),
                           ("Note: bias.", "prose_colons_per_1000"), ("\\[a\\]", "displays_per_1000")):
            with self.subTest(piece=piece):
                p = prof(doc % (piece + "\n\n" + text))
                self.assertEqual((p["main_prose_words"], p[key]), (8, 125))

    def test_colon_before_list_or_display_is_not_prose(self):
        doc = (r"\begin{document}" "\n" r"\section{Setting}" "\n"
               "We consider two cases of the sampling design in this short test paper, as follows:\n"
               r"\begin{itemize}" "\n" r"\item the first case holds" "\n" r"\end{itemize}" "\n"
               "The estimator that we study throughout the rest of the paper is defined by:\n\n"
               r"\begin{equation} a = b \end{equation}" "\n\n"
               "Further prose follows here and closes the section with several more plain words.\n"
               r"\end{document}" "\n")
        self.assertEqual(prof(doc)["prose_colons_per_1000"], 0)
        self.assertGreater(prof(doc.replace("as follows:", "with one rule: no overlap"))["prose_colons_per_1000"], 0)

    def test_period_inside_display_ends_the_sentence(self):
        base = (r"\begin{document}" "\n" r"\section{Setting}" "\n"
                "We define the estimator of the mean in this short test paper by the display\n"
                r"\begin{equation} \hat\mu = n^{-1} \sum_i X_i PUNCT_IN \label{eq:a} \end{equation}" "PUNCT_OUT\n"
                "It is unbiased under the stated sampling design and has a finite variance.\n"
                r"\end{document}" "\n")
        inside = prof(base.replace("PUNCT_IN", ".").replace("PUNCT_OUT", ""))
        outside = prof(base.replace("PUNCT_IN", "").replace("PUNCT_OUT", "."))
        self.assertEqual(inside["para_sentences_median"], 2)
        self.assertEqual(outside["para_sentences_median"], inside["para_sentences_median"])
        self.assertEqual(pm.clean_prose(r"is \begin{math}x\end{math} here").split(), ["is", "X", "here"])

    def test_adjacent_results_share_commentary(self):
        t = PAPER.replace("\\end{theorem}\nThe bound matches",
                          "\\end{theorem}\n\\begin{corollary}A corollary holds.\\end{corollary}\nThe bound matches")
        self.assertEqual(prof(t)["commentary_sentences_median"], 2.5)   # the group (2) and Theorem 2 (3)

    def test_shipped_bands_load(self):
        bands = json.loads((ROOT / "stat-shared-references" / "exemplar_prose_bands.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(bands["n_papers"], 12)
        for p in bands["papers"]:
            self.assertTrue(p["arxiv"] and p["venue"])
        self.assertEqual(set(pm.BANDED) - set(bands["metrics"]), set())
        self.assertIn(bands["script_version"], pm.BANDS_VERSIONS)
        self.assertIn(pm.SCRIPT_VERSION, pm.BANDS_VERSIONS)
        for stale in (dict(bands, recent=dict(bands["recent"], by_venue=bands["by_venue"])),      # the ranges of the other group
                      dict(bands, by_venue=bands["recent"]["by_venue"])):
            self.assertRegex(pm.bands_problem(stale), "the venues have more papers|lacks min/max/n")
        self.assertEqual(set(bands["by_venue"]), {"AoS", "JRSS-B", "JASA", "Biometrika"})
        self.assertIsNone(pm.bands_problem(bands))
        recent = bands["recent"]
        self.assertEqual((recent["n_papers"], len({p["arxiv"] for p in recent["papers"]})), (25, 25))
        self.assertEqual(set(recent["metrics"]), set(bands["metrics"]))
        self.assertFalse({p["arxiv"] for p in recent["papers"]} & {p["arxiv"] for p in bands["papers"]})

    def test_cli_check_mode(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "paper.tex"
            p.write_text(PAPER, encoding="utf-8")
            code = pm.main(["--main", str(p), "--bands",
                            str(ROOT / "stat-shared-references" / "exemplar_prose_bands.json"),
                            "--json-out", str(Path(d) / "o.json")])
            self.assertEqual(code, 0)
            self.assertTrue((Path(d) / "o.json").exists())
        self.assertEqual(pm.main(["--main", "does-not-exist.tex"]), 2)


if __name__ == "__main__":
    unittest.main()
