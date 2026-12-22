r"""
Stdlib unittest for latex_audit.py. No external dependencies.

Run from repo root:
    python -m unittest tests.test_latex_audit

Verifies that the audit catches every check the fixture is designed to
exercise:

- JASA type size other than 12pt
- JASA body not double-spaced
- Plain \cite as a style note
- Abstract over 200 words
- Undefined \ref
- Missing citation key
- Unused bib entry
- Incomplete bib entry
- Existing image passes
- Missing image fails
- Cross-file ref main -> supplement
- Cross-file ref supplement -> main
- Compile log: undefined ref, undefined citation, overfull hbox, file not found
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "stat-shared-references" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import latex_audit  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "latex_audit"


def _touch(path: Path, after: Path, seconds: float) -> Path:
    """Date `path` that many seconds after (or before, when negative) `after`."""
    os.utime(path, (after.stat().st_mtime + seconds,) * 2)
    return path


def _fixture_arguments(folder: Path) -> list:
    """A copy of the fixture whose log is newer than its sources, as after a compilation, and the arguments."""
    paper = Path(shutil.copytree(FIXTURE, folder / "paper"))
    newest = max(paper.rglob("*"), key=lambda p: p.stat().st_mtime)
    _touch(paper / "main.log", newest, 5)
    return ["--main", str(paper / "main.tex"), "--supplement", str(paper / "supplement.tex"),
            "--supplement-mode", "separate-self-contained", "--venue", "jasa", "--compile", "auto"]


class LatexAuditFixtureTest(unittest.TestCase):
    """Run audit on the fixture and check expected finding ids appear."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            argv = _fixture_arguments(Path(folder))
            cls.findings, cls.context = latex_audit.run_audit(latex_audit.build_parser().parse_args(argv))
        cls.ids = [f.id for f in cls.findings]

    def _assert_id(self, target_substring: str):
        matches = [fid for fid in self.ids if target_substring in fid]
        self.assertTrue(
            matches,
            f"expected a finding id containing {target_substring!r}; "
            f"got: {self.ids}",
        )

    def _assert_no_id(self, target_substring: str):
        matches = [fid for fid in self.ids if target_substring in fid]
        self.assertFalse(matches, f"did not expect {target_substring!r}; got {matches}")

    # Venue format
    def _one(self, fid: str):
        found = [f for f in self.findings if f.id == fid]
        self.assertEqual(len(found), 1, self.ids)
        return found[0]

    def test_jasa_type_size_and_spacing_fail(self):
        for fid in ("venue_font_size", "venue_line_spacing"):
            self.assertEqual(self._one(fid).status, "FAIL")

    def test_plain_cite_is_one_style_note(self):
        note = self._one("venue_plain_cite_used")
        self.assertEqual((note.status, note.evidence["uses"]), ("INFO", 1))

    def test_findings_name_the_file_that_holds_the_line(self):
        missing = next(f for f in self.findings if f.id == "missing_image_file")
        self.assertEqual(Path(missing.evidence["file"]).name, "body.tex")
        line = (FIXTURE / "body.tex").read_text(encoding="utf-8").splitlines()[missing.evidence["line"] - 1]
        self.assertIn("figures/missing", line)

    # Abstract
    def test_abstract_too_long(self):
        self._assert_id("abstract_too_long")

    # ref / label
    def test_undefined_ref(self):
        self._assert_id("undefined_ref")

    def test_cross_file_main_to_supplement(self):
        self._assert_id("cross_file_ref_main_to_supplement")

    def test_cross_file_supplement_to_main(self):
        self._assert_id("cross_file_ref_supplement_to_main")

    # cite / bib
    def test_missing_citation_key(self):
        self._assert_id("missing_citation_key")

    def test_unused_bib_entries_make_one_finding(self):
        unused = self._one("unused_bib_entry")
        self.assertEqual((unused.status, unused.severity), ("WARN", "LOW"))
        self.assertIn("never_cited2018", unused.evidence["citation_keys"])

    def test_incomplete_bib_entry(self):
        self._assert_id("incomplete_bib_entry")

    # citation worklist (item ③)
    def test_bib_duplicate_key(self):
        self._assert_id("bib_duplicate_key")
        dupes = [f.evidence.get("citation_key") for f in self.findings if f.id == "bib_duplicate_key"]
        self.assertIn("jones2021", dupes)

    def test_preprint_flagged(self):
        self._assert_id("bib_preprint_check_published")
        keys = [f.evidence.get("citation_key") for f in self.findings
                if f.id == "bib_preprint_check_published"]
        self.assertIn("arxiv_preprint2023", keys)

    def test_year_implausible_flagged(self):
        self._assert_id("bib_year_implausible")
        keys = [f.evidence.get("citation_key") for f in self.findings
                if f.id == "bib_year_implausible"]
        self.assertIn("badyear2022", keys)

    def test_worklist_findings_are_advisory(self):
        # Preprint + year flags are heuristic CANDIDATE; they never affect exit code.
        for f in self.findings:
            if f.id in ("bib_preprint_check_published", "bib_year_implausible"):
                self.assertEqual(f.kind, "heuristic")
                self.assertEqual(f.status, "CANDIDATE")
                self.assertFalse(latex_audit.is_mechanical_fail(f))

    def test_published_entry_not_preprint_flagged(self):
        keys = [f.evidence.get("citation_key") for f in self.findings
                if f.id == "bib_preprint_check_published"]
        self.assertNotIn("jones2021", keys)

    # images
    def test_missing_image(self):
        self._assert_id("missing_image_file")

    def test_present_image_silent_pass(self):
        # Present images should not generate a missing_image_file finding.
        # We do not test for a positive PASS finding because we do not emit one.
        present_findings = [
            f for f in self.findings
            if f.id == "missing_image_file" and "present" in str(f.evidence.get("image_path", ""))
        ]
        self.assertEqual(present_findings, [], "figures/present should not be flagged missing")

    # compile log
    def test_log_undefined_ref(self):
        self._assert_id("log_undefined_reference_specific")

    def test_log_undefined_citation(self):
        self._assert_id("log_undefined_citation_specific")

    def test_log_overfull_hbox(self):
        self._assert_id("log_overfull_hbox")

    def test_log_file_not_found(self):
        self._assert_id("log_file_not_found")

    # Provenance fields populated
    def test_provenance_populated(self):
        for key in ["script_version", "rules_version", "rules_digest", "venue", "supplement_mode"]:
            self.assertIn(key, self.context)
            self.assertTrue(self.context[key])


class ExitCodeTest(unittest.TestCase):
    """The fixture should produce exit code 1 (at least one mechanical FAIL)."""

    def test_exit_code_is_one(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(latex_audit.main(_fixture_arguments(Path(folder))), 1)


_JASA_PREAMBLE = (
    "\\documentclass[12pt]{article}\n"
    "\\usepackage{amsmath}\n"
    "\\usepackage{natbib}\n"
    "\\usepackage{setspace}\n"
    "\\usepackage[margin=1in]{geometry}\n"
    "\\doublespacing\n"
    "\\begin{document}\n"
    "\\begin{abstract}\n" + " ".join(["word"] * 180) + "\n\\end{abstract}\n"
)

# natbib .bbl label shapes: braced, line-wrapped, nested \natexlab, and no label.
_THEBIBLIOGRAPHY = r"""
\begin{thebibliography}{4}
\bibitem[{Fan and Li(2001)}]{fan2001}
Fan, J. and Li, R. (2001). Variable selection. \emph{JASA}.
\bibitem[Bai and
  Perron(1998)]{bai1998}
Bai, J. and Perron, P. (1998). Multiple structural changes. \emph{Econometrica}.
\bibitem[{Smith et~al.(2020{\natexlab{a}})}]{smith2020a}
Smith, A. et al. (2020a). A paper.
\bibitem{plainkey}
Doe, J. (2019). Another paper.
\end{thebibliography}
"""

_CITES = r"\citet{fan2001} and \citep[see][]{bai1998, smith2020a}; also \citep{plainkey}." "\n"


class _TempPaperTest(unittest.TestCase):
    """Base: write a small JASA-conformant paper into a temp dir and audit it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def _audit(self, supplement: bool = False, mode: str = "none", venue: str = "jasa", logs: str = "never"):
        out = self.dir / "audit.json"
        argv = ["--main", str(self.dir / "main.tex"), "--venue", venue,
                "--compile", logs, "--supplement-mode", mode, "--json-out", str(out)]
        if supplement:
            argv += ["--supplement", str(self.dir / "supplement.tex")]
        with contextlib.redirect_stdout(io.StringIO()):
            code = latex_audit.main(argv)
        payload = json.loads(out.read_text(encoding="utf-8"))
        missing = [(f["id"], f["evidence"].get("citation_key")) for f in payload["findings"]
                   if f["id"].startswith("missing_citation_key")]
        return code, missing, payload


class JasaAbstractCapTest(_TempPaperTest):
    """At most 200 words (Submission Facts): 200 passes, 201 fails, and no minimum is stated."""

    def _abstract_ids(self, abstract: str, preamble: str = "") -> list:
        pre = _JASA_PREAMBLE.replace(" ".join(["word"] * 180), abstract)
        self._write("main.tex", pre.replace("\\begin{document}", preamble + "\\begin{document}") + "\\end{document}\n")
        _, _, payload = self._audit()
        return [f["id"] for f in payload["findings"] if f["id"].startswith("abstract")]

    def test_the_limit(self):
        for n, ids in ((201, ["abstract_too_long"]), (200, ["abstract_word_count"]), (40, ["abstract_word_count"])):
            self.assertEqual(self._abstract_ids(" ".join(["word"] * n)), ids, n)

    def test_words_that_tex_spaces_join_count_apart(self):
        self.assertEqual(self._abstract_ids(" ".join(["word"] * 199) + " one~two"), ["abstract_too_long"])

    def test_what_counts_as_a_word(self):
        for text, words in (
                (r"\emph{word}.", 1), (r"{\bf two words}, here", 3), (r"one\,two\ three\\ four", 4), ("one---two", 2),
                (r"the $n^{-1/2}$ rate, $k$-fold", 4), (r"\[ a + b \] ends", 2), (r"Poincar\'e and G\"{o}del", 3),
                (r"a -- b", 2), (r"\noindent Here \textcolor{red}{is} a \LaTeX{} macro", 5), (r"50\% of A\&B", 3),
                (r"\begin{itemize}\item one \item two\end{itemize}", 2), ("a well-known root-$n$ rate", 4)):
            self.assertEqual(latex_audit.count_abstract_words(text), words, text)

    def test_a_macro_of_the_paper_counts_as_the_words_it_prints(self):
        macro = "\\newcommand{\\name}{\\textsc{Long Method Name}}"
        self.assertEqual(self._abstract_ids(" ".join(["word"] * 198) + " \\name{}", macro), ["abstract_too_long"])


class DefensiveProseCueTest(_TempPaperTest):
    """Defensive-prose cues are heuristic CANDIDATEs located by line (script 1.5.0)."""

    def _cues(self, body: str):
        self._write("main.tex", _JASA_PREAMBLE + body + "\\end{document}\n")
        code, _, payload = self._audit()
        return code, [f for f in payload["findings"] if f["id"].startswith("defensive_")]

    def test_each_pattern_fires_and_never_affects_exit_code(self):
        code, cues = self._cues(
            "We do not claim that the rate is optimal.\n"
            "The test does not merely reject.\n"
            "This bound should not be interpreted as sharp.\n"
            "We emphasize that (A1) is mild.\n"
            "An earlier version of this manuscript used a pilot.\n"
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            {f["id"] for f in cues},
            {"defensive_disclaimed_claim", "defensive_negation_first",
             "defensive_reading_guard", "defensive_emphatic_aside", "defensive_draft_history"},
        )
        self.assertTrue(all(f["kind"] == "heuristic" and f["status"] == "CANDIDATE" for f in cues))

    def test_wrapped_and_tied_phrase_located_on_its_first_line(self):
        _, cues = self._cues("Filler.\nHere WE DO NOT\n  claim~a rate.\n")
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["evidence"]["match"].lower(), "we do not claim")
        lines = (self.dir / "main.tex").read_text(encoding="utf-8").splitlines()
        self.assertIn("WE DO NOT", lines[cues[0]["evidence"]["line"] - 1])

    def test_mathematical_negation_and_comments_are_silent(self):
        _, cues = self._cues(
            "The limit does not exist and the law has no atoms.\n"
            "Only (A1) is needed, and the bound may fail without it.\n"
            "% we do not claim anything here\n"
            "An earlier version of the theorem is due to others.\n"
        )
        self.assertEqual(cues, [])


class AiTellCueTest(_TempPaperTest):
    """AI-tell cues are heuristic CANDIDATEs located by line (script 1.4.0)."""

    _BODY = (
        "In this section, we show that the bootstrap is consistent.\n"   # allowed opener
        "Here, we prove the bound under (A1).\n"                         # allowed opener
        "Importantly, the estimator is unbiased.\n"
        "We delve into the proof --- which is short --- below.\n"
        "% delve --- a commented cue\n"
        "A 50\\% rise, \\verb|---| and \\verb+Notably,+ in code.\n"
        "\\begin{tabular}{lc}\nOracle & --- \\\\\n"
        "\\begin{tabular}{c}a\\\\ b\\end{tabular} & --- \\\\\n\\end{tabular}\n"
        "\\begin{verbatim*}\nNotably, ---\n\\end{verbatim*}\n"
    )

    def _cues(self, body: str):
        self._write("main.tex", _JASA_PREAMBLE + body + "\\end{document}\n")
        code, _, payload = self._audit()
        return code, [f for f in payload["findings"] if f["id"].startswith("ai_tell")]

    def test_cues_located_and_never_affect_exit_code(self):
        code, cues = self._cues(self._BODY)
        self.assertEqual(code, 0)
        self.assertTrue(cues)
        self.assertTrue(all(f["kind"] == "heuristic" and f["status"] == "CANDIDATE" for f in cues))
        ids = {f["id"] for f in cues}
        self.assertIn("ai_tell_empty_connective_importantly", ids)
        self.assertIn("ai_tell_watchword_delve", ids)
        self.assertFalse(any("section" in i or "here_we" in i for i in ids))
        delve = next(f for f in cues if f["id"] == "ai_tell_watchword_delve")
        text = (self.dir / "main.tex").read_text(encoding="utf-8").splitlines()
        self.assertIn("delve", text[delve["evidence"]["line"] - 1])

    def test_comments_tables_verbatim_and_verb_are_skipped(self):
        # Only the prose line 'We delve ... --- ... --- ...' carries cues besides 'Importantly,'.
        _, cues = self._cues(self._BODY)
        self.assertEqual(sum(f["id"] == "ai_tell_em_dash" for f in cues), 2)
        self.assertEqual(sum(f["id"] == "ai_tell_watchword_delve" for f in cues), 1)
        self.assertFalse(any(f["id"] == "ai_tell_empty_connective_notably" for f in cues))

    def test_escaped_percent_is_not_a_comment(self):
        _, cues = self._cues("A 50\\% rise; Importantly, it holds.\n")
        self.assertTrue(any(f["id"] == "ai_tell_empty_connective_importantly" for f in cues))

    def test_one_em_dash_is_allowed_and_mixed_spellings_count(self):
        _, cues = self._cues("A single dash --- here.\n\\begin{tabular}{c}---\\end{tabular}\n")
        self.assertFalse(any(f["id"] == "ai_tell_em_dash" for f in cues))
        _, cues = self._cues("One --- and one \u2014 here.\n")
        self.assertEqual(sum(f["id"] == "ai_tell_em_dash" for f in cues), 2)

    def test_input_files_keep_their_own_file_and_line(self):
        self._write("sec.tex", "Plain text.\nWe delve here.\n")
        _, cues = self._cues("\\input{sec}\nNotably, the root line.\n")
        by_id = {f["id"]: f["evidence"] for f in cues}
        self.assertEqual(Path(by_id["ai_tell_watchword_delve"]["file"]).name, "sec.tex")
        self.assertEqual(by_id["ai_tell_watchword_delve"]["line"], 2)
        root = by_id["ai_tell_empty_connective_notably"]
        self.assertEqual(Path(root["file"]).name, "main.tex")
        lines = (self.dir / "main.tex").read_text(encoding="utf-8").splitlines()
        self.assertIn("Notably,", lines[root["line"] - 1])

    def test_table_bodies_and_verb_inputs_are_not_followed(self):
        self._write("rows.tex", "a & --- \\\\\nb & --- \\\\\nNotably, x & y \\\\\n")
        self._write("sec.tex", "We delve here.\n")
        _, cues = self._cues("\\begin{tabular}{cc}\n\\input{rows}\n\\end{tabular}\n"
                             "Code \\verb|\\input{sec}| only.\n")
        self.assertEqual(cues, [])

    def test_verbatim_with_literal_begin_does_not_hide_later_prose(self):
        _, cues = self._cues("\\begin{verbatim}\n\\begin{tabular}{c}\n\\end{verbatim}\n"
                             "\\verb|\\begin{tabular}|\nNotably, later prose.\n")
        self.assertTrue(any(f["id"] == "ai_tell_empty_connective_notably" for f in cues))

    def test_percent_inside_verb_is_literal(self):
        _, cues = self._cues("Code \\verb|50%| Notably, real prose.\n")
        self.assertTrue(any(f["id"] == "ai_tell_empty_connective_notably" for f in cues))

    def test_spaced_control_words(self):
        self._write("child.tex", "We delve here.\n")
        _, cues = self._cues("\\begin {tabular}{c}\nNotably, a cell \\\\\n\\end {tabular}\n"
                             "\\input {child}\n")
        ids = [f["id"] for f in cues]
        self.assertNotIn("ai_tell_empty_connective_notably", ids)
        self.assertIn("ai_tell_watchword_delve", ids)

    def test_input_in_an_unused_macro_does_not_change_exit_code(self):
        (self.dir / "tests").mkdir()
        code, cues = self._cues("\\newcommand{\\unusedexample}{\\input {tests}}\nNotably, text.\n")
        self.assertEqual(code, 0)
        self.assertTrue(any(f["id"] == "ai_tell_empty_connective_notably" for f in cues))

    def test_unreadable_input_is_reported_and_the_cue_scan_goes_on(self):
        original = latex_audit._find_input

        def _lookup(m, *where):
            if m["name"] == "locked":
                raise PermissionError(13, "Permission denied", m["name"])
            return original(m, *where)

        with mock.patch.object(latex_audit, "_find_input", side_effect=_lookup):
            code, cues = self._cues("\\input {locked}\nNotably, text.\n")
        self.assertEqual(code, 1)  # its labels and citations were not audited
        self.assertTrue(any(f["id"] == "ai_tell_empty_connective_notably" for f in cues))

    def test_fragment_included_twice_is_counted_twice(self):
        self._write("sec.tex", "One --- here.\n")
        _, cues = self._cues("\\input{sec}\n\\input{sec}\n")
        self.assertEqual(sum(f["id"] == "ai_tell_em_dash" for f in cues), 2)

    def test_em_dash_allowance_spans_the_unit(self):
        self._write("sec.tex", "One --- here.\n")
        _, cues = self._cues("\\input{sec}\nAnother --- there.\n")
        self.assertEqual(sum(f["id"] == "ai_tell_em_dash" for f in cues), 2)


class ThebibliographyTest(_TempPaperTest):
    """Keys defined by \\bibitem or a compiled .bbl count as defined (script 1.1.0)."""

    def test_find_bibitems_label_shapes(self):
        keys = [k for k, _ in latex_audit.find_bibitems(_THEBIBLIOGRAPHY)]
        self.assertEqual(keys, ["fan2001", "bai1998", "smith2020a", "plainkey"])

    def test_all_keys_present_passes(self):
        self._write("main.tex", _JASA_PREAMBLE + _CITES + _THEBIBLIOGRAPHY + "\\end{document}\n")
        code, missing, payload = self._audit()
        self.assertEqual(missing, [])
        self.assertEqual(code, 0, [f for f in payload["findings"] if f["status"] == "FAIL"])

    def test_missing_key_still_fails(self):
        self._write("main.tex", _JASA_PREAMBLE + _CITES + r"\citet{absent2019}" + "\n"
                    + _THEBIBLIOGRAPHY + "\\end{document}\n")
        code, missing, _ = self._audit()
        self.assertEqual(missing, [("missing_citation_key", "absent2019")])
        self.assertEqual(code, 1)

    def test_bbl_next_to_main_counts_when_no_bib(self):
        self._write("main.tex", _JASA_PREAMBLE + _CITES
                    + "\\bibliographystyle{plainnat}\n\\bibliography{refs}\n\\end{document}\n")
        self._write("main.bbl", _THEBIBLIOGRAPHY)
        code, missing, payload = self._audit()
        self.assertEqual(missing, [])
        self.assertEqual(code, 0)
        self.assertEqual(payload["provenance"]["bbl"], [str(self.dir.resolve() / "main.bbl")])

    def test_stale_bbl_does_not_mask_missing_bib_entry(self):
        self._write("main.tex", _JASA_PREAMBLE + r"\citet{fan2001}" + "\n"
                    + "\\bibliography{refs}\n\\end{document}\n")
        self._write("refs.bib", "@misc{other2000,\n  title = {Other},\n  year = {2000}\n}\n")
        self._write("main.bbl", _THEBIBLIOGRAPHY)
        code, missing, _ = self._audit()
        self.assertEqual(missing, [("missing_citation_key", "fan2001")])
        self.assertEqual(code, 1)

    def test_self_contained_supplement_needs_own_entries(self):
        self._write("main.tex", _JASA_PREAMBLE + _CITES + _THEBIBLIOGRAPHY + "\\end{document}\n")
        self._write("supplement.tex", "\\begin{document}\n\\citet{fan2001}\n\\end{document}\n")
        _, missing, _ = self._audit(supplement=True, mode="separate-self-contained")
        self.assertEqual(missing, [("missing_citation_key_supplement", "fan2001")])
        _, missing, _ = self._audit(supplement=True, mode="linked-appendix")
        self.assertEqual(missing, [])
        self._write("supplement.tex", "\\begin{document}\n\\citet{fan2001}\n"
                    + _THEBIBLIOGRAPHY + "\\end{document}\n")
        _, missing, _ = self._audit(supplement=True, mode="separate-self-contained")
        self.assertEqual(missing, [])


def _bib(*keys: str) -> str:
    return "".join(f"@article{{{k},\n  author = {{A}},\n  title = {{T}},\n"
                   f"  journal = {{J}},\n  year = {{2001}}\n}}\n" for k in keys)


def _ids(payload: dict, fid: str) -> list:
    found = [f["evidence"] for f in payload["findings"] if f["id"] == fid]
    return sorted(key for e in found for key in e.get("citation_keys", [e.get("citation_key")]))


class BibliographyFilesTest(_TempPaperTest):
    """Every file in \\bibliography{a,b} is read, and \\nocite counts as use (script 1.2.0)."""

    def _main(self, body: str, bibs: str = "a,more.refs") -> None:
        self._write("main.tex", _JASA_PREAMBLE + body + "\n\\bibliographystyle{plainnat}\n"
                    f"\\bibliography{{{bibs}}}\n\\end{{document}}\n")

    def test_every_listed_bib_is_read(self):
        self._main(r"\citet{inA} and \citet{inB}.")
        self._write("a.bib", _bib("inA"))
        self._write("more.refs.bib", _bib("inB"))  # BibTeX appends .bib to the name
        code, missing, payload = self._audit()
        self.assertEqual(missing, [])
        self.assertEqual(code, 0, [f for f in payload["findings"] if f["status"] == "FAIL"])
        self.assertEqual(len(payload["provenance"]["bib"]), 2)

    def test_missing_listed_bib_fails_unless_bbl_stands_in(self):
        self._main(r"\citet{inA} and \citet{inB}.")
        self._write("a.bib", _bib("inA"))
        code, missing, _ = self._audit()
        self.assertEqual(missing, [("missing_citation_key", "inB")])
        self.assertEqual(code, 1)
        self._write("main.bbl", "\\begin{thebibliography}{2}\n\\bibitem[A(2001)]{inA}\n"
                    "\\bibitem[B(2001)]{inB}\n\\end{thebibliography}\n")
        code, missing, _ = self._audit()
        self.assertEqual((code, missing), (0, []))

    def test_duplicate_key_across_files(self):
        self._main(r"\citet{inA}.")
        self._write("a.bib", _bib("inA"))
        self._write("more.refs.bib", _bib("inA"))
        _, _, payload = self._audit()
        dupes = [f for f in payload["findings"] if f["id"] == "bib_duplicate_key"]
        self.assertEqual([f["evidence"]["citation_key"] for f in dupes], ["inA"])
        self.assertEqual(len(dupes[0]["evidence"]["files"]), 2)

    def test_supplement_bibliography_is_read(self):
        self._main(r"\citet{inA}.", bibs="a")
        self._write("a.bib", _bib("inA"))
        self._write("supplement.tex", "\\begin{document}\n\\citet{inS}\n"
                    "\\bibliography{supp}\n\\end{document}\n")
        self._write("supp.bib", _bib("inS"))
        _, missing, _ = self._audit(supplement=True, mode="separate-self-contained")
        self.assertEqual(missing, [])

    def test_nocite_counts_as_use(self):
        self._main(r"\citet{inA}\nocite{inB}", bibs="a")
        self._write("a.bib", _bib("inA", "inB", "inC"))
        _, _, payload = self._audit()
        self.assertEqual(_ids(payload, "unused_bib_entry"), ["inC"])

    def test_nocite_star_uses_every_entry(self):
        self._main(r"\citet{inA}\nocite{*}", bibs="a")
        self._write("a.bib", _bib("inA", "inB", "inC"))
        _, _, payload = self._audit()
        self.assertEqual(_ids(payload, "unused_bib_entry"), [])

    def test_undefined_nocite_key_warns(self):
        self._main(r"\citet{inA}\nocite{ghost}", bibs="a")
        self._write("a.bib", _bib("inA"))
        code, _, payload = self._audit()
        self.assertEqual(_ids(payload, "missing_nocite_key"), ["ghost"])
        self.assertEqual(code, 0)  # WARN, never a FAIL


class NatbibCiteFamilyTest(_TempPaperTest):
    """Every natbib command that takes keys is a citation (script 1.3.0)."""

    def test_find_cites_natbib_forms(self):
        src = (r"\cite{k1} \citet*{k2} \citep[e.g.][p.~3]{k3, k4} \citealt{k5} "
               r"\citealp[see][]{k6} \citeauthor{k7} \citefullauthor{k8} \citeyear{k9} "
               r"\citeyearpar{k10} \citenum{k11} \citetalias{k12} \citepalias{k13} "
               r"\Citet{k14} \Citep{k15} \Citealt{k16} \Citealp{k17} \Citeauthor*{k18} "
               r"\citetext{not a key} \nocite{k19} \citep [x]{k20}")
        keys = [k for k, _ in latex_audit.find_cites(src)]
        self.assertEqual(keys, [f"k{i}" for i in range(1, 19)] + ["k20"])

    def test_citealp_key_checked_and_citeauthor_counts_as_use(self):
        self._write("main.tex", _JASA_PREAMBLE + r"\citealp{ghost} \citeauthor{inB}"
                    + "\n\\bibliography{a}\n\\end{document}\n")
        self._write("a.bib", _bib("inB"))
        code, missing, payload = self._audit()
        self.assertEqual(missing, [("missing_citation_key", "ghost")])
        self.assertEqual(code, 1)
        self.assertEqual(_ids(payload, "unused_bib_entry"), [])


def _found(payload: dict) -> dict:
    """{finding id: status} of the mechanical findings, abstract counts left out."""
    return {f["id"]: f["status"] for f in payload["findings"]
            if f["kind"] == "mechanical" and not f["id"].startswith("abstract")}


class SourceLayoutTest(_TempPaperTest):
    """Without a PDF, only what the source states is judged (script 1.6.0)."""

    TEMPLATE = (  # the constructs of the journal's own LaTeX template
        "\\documentclass[12pt]{article}\n\\usepackage{amsmath,natbib}\n"
        "\\addtolength{\\oddsidemargin}{-.5in}%\n\\addtolength{\\textwidth}{1in}%\n"
        "\\begin{document}\n"
        "\\def\\spacingset#1{\\renewcommand{\\baselinestretch}%\n{#1}\\small\\normalsize} \\spacingset{1}\n"
        "\\begin{abstract}" + " ".join(["word"] * 180) + "\\end{abstract}\n")

    def _layout(self, preamble: str, body: str = "") -> dict:
        self._write("main.tex", preamble + body + "\\end{document}\n")
        code, _, payload = self._audit()
        found = _found(payload)
        self.assertEqual(code, int("FAIL" in found.values()), found)
        return found

    def test_official_template_passes(self):
        body = ("\\spacingset{1.9}\n" + "text " * 400 + "\\begin{table}\\spacingset{1}\ncell\\end{table}\n"
                + "text " * 400)
        self.assertEqual(self._layout(self.TEMPLATE, body), {"venue_layout_not_measured": "INFO"})

    def test_spacing_that_covers_most_of_the_text_decides(self):
        words = "text " * 400
        for command, status in (("\\doublespacing", None), ("\\linespread{1.7}", None), ("\\setstretch{2}", None),
                                ("\\renewcommand{\\baselinestretch}{1.61}", None), ("\\onehalfspacing", "FAIL"),
                                ("\\setstretch{1.5}", "FAIL"), ("", "FAIL"),
                                ("{\\doublespacing " + "short " * 20 + "}", "FAIL")):
            found = self._layout(self.TEMPLATE, command + "\n" + words)
            self.assertEqual(found.get("venue_line_spacing"), status, command)
        found = self._layout(self.TEMPLATE, "\\begin{spacing}{1.9}" + words + "\\end{spacing}")
        self.assertNotIn("venue_line_spacing", found)

    def test_spacing_from_a_package_option_or_a_local_style_file(self):
        head = "\\documentclass[12pt]{article}\\usepackage{natbib}\\usepackage[%s]{%s}\n\\begin{document}\n"
        self.assertNotIn("venue_line_spacing", self._layout(head % ("doublespacing", "setspace"), "text " * 90))
        self._write("house.sty", "\\linespread{1.7}\n")
        self.assertNotIn("venue_line_spacing", self._layout(head % ("a", "house"), "text " * 90))

    def test_spacing_hidden_in_a_macro_is_left_to_the_pdf(self):
        macro = "\\newcommand{\\dsp}{\\def\\baselinestretch{1.9}\\large\\normalsize}"
        self.assertEqual(self._layout(self.TEMPLATE, macro + "\\dsp " + "text " * 90)["venue_line_spacing"], "WARN")

    def test_stated_margins(self):
        def margins(options: str) -> bool:
            head = self.TEMPLATE.replace("\\begin{document}", f"\\usepackage[{options}]{{geometry}}\\begin{{document}}")
            return "venue_margins" in self._layout(head, "\\doublespacing " + "text " * 90)
        self.assertTrue(margins("margin=.5in"))
        self.assertTrue(margins("left=1cm,right=1cm"))
        self.assertFalse(margins("letterpaper,margin=1in"))
        self.assertFalse(margins("margin=2.54cm"))
        self.assertFalse(margins("textwidth=6.5in"))

    def test_class_and_type_size(self):
        tail = "\\usepackage{natbib}\\begin{document}\\doublespacing " + "text " * 90
        self.assertEqual(self._layout("\\documentclass{article}" + tail).get("venue_font_size"), "FAIL")
        self.assertEqual(self._layout("\\documentclass[12pt]{amsart}" + tail).get("venue_documentclass"), "FAIL")
        self.assertNotIn("venue_font_size", self._layout("\\documentclass[letterpaper, 12pt]{article}" + tail))


class PdfLayoutTest(_TempPaperTest):
    """A PDF newer than its sources decides the page rules; an older one is not used."""

    GOOD = {"pages": 34, "paper_in": [[8.5, 11.0]] * 34, "font_pt": 12.0, "line_pitch_pt": 27.5, "lines_per_page": 24,
            "margins_in": {"left": 1.0, "right": 1.0, "top": 1.0, "bottom": 1.0},
            "running_text": [[(12.0, 27.5, 22)]] * 34, "front_pages": [1]}

    def _layout(self, age: int = 10, **changes) -> dict:
        source = self._write("main.tex", _JASA_PREAMBLE.replace("\\doublespacing\n", "") + "text\\end{document}\n")
        pdf = self._write("main.pdf", "stands in for a compiled file")
        os.utime(pdf, (source.stat().st_mtime + age,) * 2)
        with mock.patch.object(latex_audit, "measure_pdf", return_value={**self.GOOD, **changes}):
            _, _, self.payload = self._audit()
        return _found(self.payload)

    def test_measured_pages_override_the_source(self):
        self.assertEqual(self._layout(), {"venue_layout": "PASS", "venue_front_pages_not_measured": "INFO"})
        self.assertIn("type size and line spacing on page 1;", self.payload["summary"]["not_checked"][0])

    def test_each_page_rule(self):
        for change, fid, status in (
                ({"pages": 36}, "venue_page_limit", "FAIL"),
                ({"font_pt": 10.9}, "venue_font_size", "FAIL"),
                ({"line_pitch_pt": 18.0}, "venue_line_spacing", "FAIL"),
                ({"line_pitch_pt": 24.0, "lines_per_page": 27}, "venue_lines_per_page", "WARN"),
                ({"paper_in": [[8.5, 11.0]] * 33 + [[8.27, 11.69]]}, "venue_paper_size", "FAIL"),
                ({"margins_in": {"left": 0.5, "right": 0.5, "top": 1.0, "bottom": 1.0}}, "venue_margins", "WARN")):
            self.assertEqual(self._layout(**change).get(fid), status, change)

    def test_a_pdf_older_than_the_source_is_not_used(self):
        found = self._layout(age=-60)
        self.assertEqual((found.get("venue_layout_not_measured"), found.get("venue_line_spacing")), ("INFO", "FAIL"))

    @unittest.skipUnless(importlib.util.find_spec("pymupdf"), "pymupdf is not installed")
    def test_measuring_a_real_pdf(self):
        import pymupdf
        doc = pymupdf.open()
        for number in range(1, 4):
            page = doc.new_page(width=612, height=792)
            for k in range(26):
                word = "abcdefghijklmnopqrstuvwxyz"[k] * number
                page.insert_text((72, 84 + 24.4 * k), f"The {word} estimator attains the rate under the conditions.",
                                 fontsize=11.955)
            page.insert_text((300, 760), str(number), fontsize=11.955)
        doc.save(self.dir / "main.pdf")
        m = latex_audit.measure_pdf(self.dir / "main.pdf")
        self.assertEqual((m["pages"], m["paper_in"], m["font_pt"], m["lines_per_page"]),
                         (3, [[8.5, 11.0]] * 3, 12.0, 26))
        self.assertAlmostEqual(m["line_pitch_pt"], 24.5, delta=0.1)
        self.assertAlmostEqual(m["margins_in"]["left"], 1.0, delta=0.05)

    def test_an_unreadable_pdf_is_not_measured(self):
        self.assertIsNone(latex_audit.measure_pdf(self._write("bad.pdf", "not a PDF")))

    def test_the_reason_for_not_measuring_is_the_true_one(self):
        main = self._write("main.tex", _JASA_PREAMBLE + "text\\end{document}\n")
        pdf = self._write("main.pdf", "not a PDF")
        os.utime(pdf, (main.stat().st_mtime + 5,) * 2)
        unit = latex_audit.read_unit(main)
        for reader, reason in ((None, "no reader for the PDF is installed"), (object(), "cannot be read")):
            with mock.patch.object(latex_audit, "pdf_reader", return_value=reader):
                found = {f.id: f.message for f in latex_audit.check_page_layout(unit, "jasa", None, pdf)}
            self.assertIn(reason, found["venue_layout_not_measured"])


class BibTexReadingTest(_TempPaperTest):
    """Entries are read by brace matching, as BibTeX reads them (script 1.6.0)."""

    def _entries(self, text: str) -> dict:
        return latex_audit.parse_bib(self._write("t.bib", text))

    def test_entry_shapes(self):
        e = self._entries('@string{jj = "Journal of Joins"}\n'
                          "@article{oneline, author={A}, title={T {nested {deep}} x}, journal=jj, year=2001}\n"
                          '@Article(paren, author = "B {"}q{"}", title = "U", journal = {J} # " " # {K}, year = 1999)\n'
                          "@book{last, author={C}, title={V}, publisher={P, Mass.\\}, year={1988}}\n"
                          "@comment{@article{ghost, title={x}}}\n")
        self.assertEqual(sorted(e), ["last", "oneline", "paren"])
        self.assertEqual(e["oneline"]["values"]["journal"], "Journal of Joins")
        self.assertEqual(e["oneline"]["values"]["title"], "T {nested {deep}} x")
        self.assertEqual(e["paren"]["values"]["journal"], "J K")
        self.assertEqual(e["last"]["values"]["year"], "1988")  # BibTeX has no escaped braces

    def test_unclosed_entries_do_not_swallow_the_file(self):
        good = "@article{good, author={A}, title={T}, journal={J}, year={2001}}\n"
        for broken, status in (("@article{open, title={U}, year={1993}\n\n", "WARN"),
                               ("@article{open, title={U {x}, year={1993}\n\n", "FAIL")):
            self._write("main.tex", _JASA_PREAMBLE + "\\citet{good}\\bibliography{t}\\end{document}\n")
            self._write("t.bib", broken + good)
            _, missing, payload = self._audit()
            self.assertEqual((missing, _found(payload)["bib_unclosed_entry"]), ([], status))

    def test_only_cited_entries_must_be_complete(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\citet{a}\\bibliography{t}\\end{document}\n")
        self._write("t.bib", _bib("a") + "@article{b, title={No journal}}\n")
        code, _, payload = self._audit()
        self.assertEqual((code, _ids(payload, "incomplete_bib_entry")), (0, []))
        self._write("main.tex", _JASA_PREAMBLE + "\\citet{a,b}\\bibliography{t}\\end{document}\n")
        code, _, payload = self._audit()
        self.assertEqual((code, _ids(payload, "incomplete_bib_entry")), (1, ["b"]))

    def test_crossref_fills_what_the_backend_inherits(self):
        e = self._entries("@inproceedings{child, author={A}, title={T}, crossref={Conf}}\n"
                          "@article{ssrn, author={B}, title={U}, note={Available at SSRN 1}, date={2024-01}}\n"
                          "@proceedings{conf, title={Proc.}, year={2001}}\n")
        # BibTeX warns "empty booktitle in child", "empty journal in ssrn" and "empty year in ssrn".
        self.assertEqual([latex_audit.missing_bib_fields(e[k]) for k in ("child", "ssrn")],
                         [["booktitle"], ["journal", "year"]])
        self.assertEqual((e["child"]["values"]["title"], e["child"]["values"]["year"]), ("T", "2001"))
        e = latex_audit.parse_bibs([self.dir / "t.bib"], biblatex=True)[0]
        self.assertEqual([latex_audit.missing_bib_fields(e[k], biblatex=True) for k in ("child", "ssrn")],
                         [[], ["journaltitle or journal"]])

    def test_an_entry_that_a_cited_one_inherits_from_is_used(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\citet{child,k}\\bibliography{t}\\end{document}\n")
        self._write("t.bib", "@inproceedings{child, author={A}, title={T}, crossref={Conf}}\n@article{k, title={B}, xdata={one, two}}\n"
                    "@xdata{one, author={A}, xdata={three}}\n@xdata{two, journal={J}}\n@xdata{three, year={2001}}\n"
                    "@xdata{alone, year={2002}}\n@proceedings{conf, title={Proc.}, booktitle={Proc.}, year={2001}}\n")
        unused = [f["evidence"]["citation_keys"] for f in self._audit()[2]["findings"] if f["id"] == "unused_bib_entry"]
        self.assertEqual(unused, [["alone"]])

    def test_key_in_other_letter_case_is_a_note(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\citet{smithBased}\\bibliography{t}\\end{document}\n")
        self._write("t.bib", _bib("smithbased"))
        code, missing, payload = self._audit()
        self.assertEqual((code, missing, _ids(payload, "citation_key_case")), (0, [], ["smithBased"]))
        self.assertEqual(_ids(payload, "unused_bib_entry"), [])

    def test_missing_key_is_one_finding_however_often_cited(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\citet{ghost} \\citep{ghost}\\end{document}\n")
        _, missing, payload = self._audit()
        self.assertEqual(missing, [("missing_citation_key", "ghost")])
        uses = [f["evidence"]["uses"] for f in payload["findings"] if f["id"] == "missing_citation_key"]
        self.assertEqual(uses, [2])


class SeveralReferenceListsTest(_TempPaperTest):
    """bibunits and multibib papers name their .bib files elsewhere (script 1.6.0)."""

    def test_bibunits(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\defaultbibliography{d}\n"
                    "\\begin{bibunit}\\citet{inA}\\putbib[a]\\end{bibunit}\n"
                    "\\begin{bibunit}\\citet{inD}\\putbib\\end{bibunit}\\end{document}\n")
        self._write("a.bib", _bib("inA"))
        self._write("d.bib", _bib("inD"))
        self.assertEqual(self._audit()[:2], (0, []))
        (self.dir / "d.bib").unlink()
        self.assertEqual(self._audit()[1], [("missing_citation_key", "inD")])
        self._write("bu2.bbl", "\\begin{thebibliography}{1}\\bibitem[D(2001)]{inD} D.\\end{thebibliography}")
        self.assertEqual(self._audit()[1], [])

    def test_multibib(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\newcites{supp}{More references}\n\\citet{inA} \\citetsupp{inS}\n"
                    "\\bibliography{a}\\bibliographysupp{s}\\end{document}\n")
        self._write("a.bib", _bib("inA"))
        self._write("s.bib", _bib("inS"))
        code, missing, payload = self._audit()
        self.assertEqual((code, missing, _ids(payload, "unused_bib_entry")), (0, [], []))


class ReadingSourcesTest(_TempPaperTest):
    """Inputs are found where LaTeX looks, and text LaTeX skips is not audited (script 1.6.0)."""

    def _found_in(self, body: str, **kw) -> dict:
        self._write("main.tex", _JASA_PREAMBLE + body + "\\end{document}\n")
        return _found(self._audit(**kw)[2])

    def test_missing_input_fails_and_a_directory_does_not_stand_in(self):
        (self.dir / "macro").mkdir()
        self.assertEqual(self._found_in("\\input{macro}").get("missing_input_file"), "FAIL")
        self._write("macro.tex", "\\label{sec:a}")
        self.assertNotIn("missing_input_file", self._found_in("\\input{macro}\\ref{sec:a}"))

    def test_nested_input_is_resolved_from_the_main_folder(self):
        (self.dir / "sections").mkdir()
        self._write("sections/all.tex", "\\input{sections/one}")
        self._write("sections/one.tex", "First line.\n\n\\ref{ghost}")
        self._write("main.tex", _JASA_PREAMBLE + "\\input{sections/all}\\end{document}\n")
        ghost = next(f for f in self._audit()[2]["findings"] if f["id"] == "undefined_ref")
        self.assertEqual((Path(ghost["evidence"]["file"]).name, ghost["evidence"]["line"]), ("one.tex", 3))

    def test_inputs_that_may_be_absent(self):
        for body in ("\\input{glyphtounicode}", "\\IfFileExists{local.tex}{\\input{local}}{}",
                     "\\newcommand{\\get}[1]{\\input{#1}}", "\\newcommand{\\get}{\\input{gone}}",
                     "\\makeatletter\\def\\@get{\\input{gone}}\\makeatother"):
            found = self._found_in(body)
            self.assertEqual((found.get("missing_input_file"), found.get("name_not_checked")), (None, None), body)

    def test_an_input_inside_a_macro_that_the_paper_uses(self):
        get = "\\newcommand{\\get}{\\input{part}}\\newcommand{\\both}{\\get}"
        for body in (get + "\\get", get + "\\both", "\\newenvironment{e}{\\input{part}}{}\\begin{e}\\end{e}"):
            self.assertEqual(self._found_in(body).get("missing_input_file"), "FAIL", body)
        self._write("part.tex", "\\ref{ghost}")
        self.assertEqual((self._found_in(get).get("undefined_ref"), self._found_in(get + "\\get").get("undefined_ref")),
                         (None, "FAIL"))
        # The file is named where the macro is used, so its text was not audited.
        self.assertEqual(self._found_in("\\newcommand{\\get}[1]{\\input{#1}}\\get{part}").get("name_not_checked"), "WARN")

    def test_skipped_text_is_not_audited(self):
        dead = "\\ref{ghost}\\includegraphics{ghost}\\citet{ghost}"
        for body in ("\\iffalse " + dead + " \\ifx a b c \\fi \\fi", "\\begin{comment}" + dead + "\\end{comment}",
                     "\\verb|\\ref{ghost}|", "x \\\\% " + dead, "\\newcommand{\\myref}[1]{\\ref{#1}\\citet{#1}}"):
            found = self._found_in(body + "\n")
            self.assertNotIn("FAIL", found.values(), body)
        self.assertIn("undefined_ref", self._found_in("\\iffalse a \\else \\ref{ghost} \\fi"))
        self.assertIn("undefined_ref", self._found_in("A \\iff B. \\ref{ghost}"))

    def test_text_after_the_document_is_not_audited(self):
        self._write("main.tex", _JASA_PREAMBLE + "\\end{document}\n\\ref{ghost}\n")
        self.assertNotIn("undefined_ref", _found(self._audit()[2]))

    def test_cleveref_lists(self):
        labels = "\\label{a:1}\\label[assumption]{a:2}\\label{a:3}"
        uses = "\\Cref{a:1,a:2} \\cref{{a:3}} \\crefrange{a:1}{a:3}"
        self.assertNotIn("undefined_ref", self._found_in(labels + uses))
        self.assertIn("undefined_ref", self._found_in(labels + "\\cref{a:1,ghost}"))

    def test_graphicspath(self):
        (self.dir / "art").mkdir()
        self._write("art/plot.png", "x")
        self.assertIn("missing_image_file", self._found_in("\\includegraphics[width=1in]{plot}"))
        self.assertNotIn("missing_image_file", self._found_in(
            "\\graphicspath{{./img/}{./art/}}\\includegraphics[width=1in]{\nplot}"))

    def test_xr_imports_labels_of_the_other_file(self):
        supp = "\\begin{document}\\label{lem:s}\\ref{thm:m}\\end{document}\n"
        self._write("supplement.tex", supp)
        body = "\\label{thm:m}\\ref{lem:s}"
        leaks = {"cross_file_ref_main_to_supplement", "cross_file_ref_supplement_to_main"}
        both = dict(supplement=True, mode="separate-self-contained")
        self.assertLessEqual(leaks, set(self._found_in(body, **both)))
        self._write("supplement.tex", "\\externaldocument{main}" + supp)
        found = self._found_in("\\externaldocument{supplement}" + body, **both)
        self.assertEqual((leaks & set(found), found["ref_resolved_via_xr"]), (set(), "INFO"))
        self.assertIn("undefined_ref", self._found_in("\\externaldocument[S-]{supplement}\\ref{lem:x}", **both))
        self.assertNotIn("undefined_ref", self._found_in("\\externaldocument[S-]{supplement}\\ref{S-lem:s}", **both))

    def test_labels_a_macro_defines_count_when_the_aux_is_current(self):
        body = "\\newcommand{\\mark}[1]{\\csname label\\endcsname{#1}}\\mark{eq:a}\\ref{eq:a}"
        self.assertIn("undefined_ref", self._found_in(body))
        aux = self._write("main.aux", "\\newlabel{eq:a}{{3}{1}}\n")
        os.utime(aux, (aux.stat().st_mtime + 60,) * 2)
        self.assertNotIn("undefined_ref", self._found_in(body))
        _touch(self._write("refs.bib", _bib("a")), aux, 1)  # any file of the paper that was edited later
        self.assertIn("undefined_ref", self._found_in(body + "\\bibliography{refs}"))

    def test_labels_of_an_included_part_count_when_its_aux_is_current(self):
        body = "\\include{part}\\ref{x}"
        part = self._write("part.tex", "Words.")
        aux = self._write("main.aux", "\\@input{part.aux}\n")
        child = self._write("part.aux", "\\newlabel{x}{{1}{1}}\n")
        for age, found in ((60, False), (-60, True)):
            with self.subTest(age=age):
                self._found_in(body)
                _touch(aux, part, 60)
                _touch(child, part, age)
                self.assertEqual("undefined_ref" in self._found_in(body), found)

    def test_abstract_command(self):
        text = _JASA_PREAMBLE.replace("\\begin{abstract}", "\\abstract{").replace("\\end{abstract}", "}")
        self._write("main.tex", text + "\\end{document}\n")
        self.assertIn(("abstract_word_count", "PASS"), [(f["id"], f["status"]) for f in self._audit()[2]["findings"]])



# ---------------------------------------------------------------------------
# 1.7.0: a pass only for what was measured, and only on current files
# ---------------------------------------------------------------------------

class CurrentProductsTest(_TempPaperTest):
    """A PDF, log or .aux counts only when nothing the paper is made of was edited after it."""

    def _paper(self) -> None:
        self._write("house.sty", "\\newcommand{\\x}{}")
        self._write("plot.pdf", "a figure")
        self._write("data.csv", "1,2")
        self._write("refs.bib", _bib("a"))
        self._write("main.tex", _JASA_PREAMBLE.replace("\\begin{document}", "\\usepackage{house}\\begin{document}")
                    + "\\citet{a}\\includegraphics{plot}\\bibliography{refs}\\end{document}\n")
        self._write("main.aux", "\\relax")
        self._write("main.fls", "INPUT main.tex\nINPUT ./data.csv\nOUTPUT main.aux\nINPUT main.aux\n")
        for path in list(self.dir.iterdir()):
            os.utime(path, (1_000_000_000,) * 2)
        self._write("main.pdf", "stands in for a compiled file")
        os.utime(self.dir / "main.pdf", (1_000_000_010,) * 2)

    def test_a_pdf_older_than_any_file_of_the_paper_is_not_used(self):
        self._paper()
        with mock.patch.object(latex_audit, "measure_pdf", return_value=PdfLayoutTest.GOOD):
            self.assertIn("venue_layout", _found(self._audit()[2]))
            for name in ("main.tex", "house.sty", "refs.bib", "plot.pdf", "data.csv"):
                os.utime(self.dir / name, (1_000_000_011,) * 2)  # one second is enough
                finding = [f for f in self._audit()[2]["findings"] if f["id"] == "venue_layout_not_measured"]
                self.assertEqual(len(finding), 1, name)
                self.assertIn(f"older than {name}", finding[0]["message"])
                os.utime(self.dir / name, (1_000_000_000,) * 2)
            os.utime(self.dir / "main.aux", (1_000_000_011,) * 2)  # written by the compilation itself
            self.assertIn("venue_layout", _found(self._audit()[2]))

    def _logged(self, text: str, **kw) -> dict:
        main = self._write("main.tex", _JASA_PREAMBLE + "text\\end{document}\n")
        _touch(self._write("main.log", text), main, 5)
        return _found(self._audit(logs="auto", **kw)[2])

    def test_a_failed_compilation_fails(self):
        stopped = ("! Undefined control sequence.\nl.3 A \\x\n"
                   "!  ==> Fatal error occurred, no output PDF file produced!\n")
        found = self._logged(stopped)
        self.assertEqual((found.get("log_error"), found.get("log_no_output")), ("FAIL", "FAIL"))
        done = "Output written on main.pdf (3 pages, 9562 bytes).\n"
        self.assertEqual(self._logged("./main.tex:3: Undefined control sequence.\n" + done).get("log_error"), "FAIL")
        self.assertNotIn("FAIL", self._logged("LaTeX Font Info: done!\n" + done).values())

    def test_the_log_of_the_supplement_is_read_too(self):
        supp = self._write("supplement.tex", "\\begin{document}text\\end{document}\n")
        both = dict(supplement=True, mode="separate-self-contained")
        done = "Output written on main.pdf (3 pages, 9562 bytes).\n"
        _touch(self._write("supplement.log", "! Emergency stop.\n"), supp, 5)
        self.assertEqual(self._logged(done, **both).get("log_error"), "FAIL")
        (self.dir / "supplement.log").unlink()
        self.assertEqual(self._logged(done, **both), {"compile_log_not_checked": "INFO",
                                                      "venue_layout_not_measured": "INFO"})

    def test_only_a_current_log_counts(self):
        bad, good = "LaTeX Warning: Citation `a' on page 1 undefined\n", "Output written on main.pdf (1 page).\n"
        (self.dir / "logs").mkdir()
        main = self._write("main.tex", _JASA_PREAMBLE + "text\\end{document}\n")
        other, own = self._write("logs/main.compile.log", bad + good), self._write("main.log", good)
        for other_age, own_age, status in ((-9, 5, None), (5, -9, "FAIL"), (3, 5, None), (5, 3, "FAIL"), (5, 5, None)):
            _touch(other, main, other_age), _touch(own, main, own_age)
            found = _found(self._audit(logs="auto")[2])
            self.assertEqual(found.get("log_undefined_citation_specific"), status, (other_age, own_age))
        _touch(own, main, -5), _touch(other, main, -5)
        self.assertEqual(_found(self._audit(logs="auto")[2]).get("compile_log_not_checked"), "INFO")

    def test_what_a_compilation_printed(self):
        """latexmk prints every run of TeX; only the last one tells what is still wrong"""
        banner, done = "This is pdfTeX, Version 3.14 (TeX Live)\n", "Output written on main.pdf (1 page).\n"
        bad, nothing = "LaTeX Warning: Citation `a' on page 1 undefined\n", "Latexmk: All targets (main.pdf) are up-to-date\n"
        (self.dir / "logs").mkdir()
        main = self._write("main.tex", _JASA_PREAMBLE + "text\\end{document}\n")
        lost = "log_undefined_citation_specific"
        for printed, own, want in ((banner + bad + done + "This is BibTeX, Version 0.99d\n" + banner + done, "", {}),
                                   (banner + done + banner + bad + done, "", {lost: "FAIL"}),
                                   (banner + "entering extended mode\n", bad + done, {lost: "FAIL"}),  # latexmk -silent
                                   (nothing, bad + done, {lost: "FAIL"}), (nothing, "", {"compile_log_not_checked": "INFO"}),
                                   (banner + "! Emergency stop.\n", done, {"log_error": "FAIL", "log_no_output": "FAIL"})):
            _touch(self._write("logs/main.compile.log", printed), main, 9)
            (self.dir / "main.log").unlink(missing_ok=True)
            if own:
                _touch(self._write("main.log", own), main, 5)
            found = {k: v for k, v in _found(self._audit(logs="auto")[2]).items() if "log_" in k}
            self.assertEqual(found, want, printed)


class _Page:
    """A page as pymupdf gives it, from (baseline, left edge, right edge, type size, text)."""

    def __init__(self, lines=(), width=612, height=792):
        self.rect = SimpleNamespace(width=width, height=height)
        self.lines = lines

    def get_text(self, _kind):
        return {"blocks": [{"lines": [{"dir": (1.0, 0.0), "spans": [
            {"origin": (left, y), "bbox": (left, y - size, right, y + 2), "size": size, "text": text}]}]}
            for y, left, right, size, text in self.lines]}


_NUMBER = itertools.count(17576)  # spelled in letters, so that no two lines of a test document are alike


def _text(count: int, gap: float, size: float = 11.955, top: float = 84, left: float = 72, right: float = 540) -> list:
    """`count` full lines of running text."""
    def line(n: int) -> str:
        return "The estimator attains the rate " + "".join(chr(97 + n // 26 ** k % 26) for k in range(4))
    return [(top + gap * k, left, right, size, line(next(_NUMBER))) for k in range(count)]


def _pages(number: int, *lines) -> list:
    return [_Page(_text(*lines)) for _ in range(number)]


class PdfPagesTest(_TempPaperTest):
    """Pages are counted and sized without text, and every page is judged."""

    def _judge(self, pages: list, venue: str = "jasa") -> dict:
        main = self._write("main.tex", _JASA_PREAMBLE + "text\\end{document}\n")
        _touch(self._write("main.pdf", "stands in for a compiled file"), main, 5)
        with mock.patch.object(latex_audit, "pdf_reader", return_value=SimpleNamespace(open=lambda _path: pages)):
            _, _, payload = self._audit(venue=venue)
        return {f["id"]: f for f in payload["findings"] if f["id"].startswith("venue")}

    def test_pages_without_text_still_count(self):
        found = self._judge([_Page()] * 36)
        self.assertEqual(found["venue_page_limit"]["status"], "FAIL")
        self.assertIn("too few lines of text", found["venue_layout_not_measured"]["message"])
        self.assertEqual(found["venue_layout_not_measured"]["evidence"]["not_checked"],
                         ["type size, line spacing and margins beyond what the source states"])

    def test_every_page_must_have_the_paper(self):
        a4, turned = _Page(_text(24, 24.4), 595.3, 841.9), _Page(_text(20, 24.4), 792, 612)
        found = self._judge([*_pages(1, 24, 24.4), a4, *_pages(1, 24, 24.4)])["venue_paper_size"]
        self.assertEqual((found["status"], found["evidence"]["pages"]), ("FAIL", [2]))
        self.assertNotIn("venue_paper_size", self._judge([*_pages(1, 24, 24.4), turned, *_pages(1, 24, 24.4)]))

    def test_pages_set_smaller_or_closer_than_the_rest(self):
        found = self._judge(_pages(3, 24, 24.4) + _pages(1, 50, 12.0, 9.96))["venue_page_text"]
        self.assertEqual((found["status"], found["evidence"]["pages"]), ("FAIL", [4]))
        found = self._judge(_pages(28, 24, 24.4) + _pages(2, 44, 14.5))["venue_page_text"]
        self.assertEqual((found["status"], found["evidence"]["pages"]), ("WARN", [29, 30]))
        caption = _Page(_text(16, 24.4) + _text(8, 14.5, top=520))
        found = self._judge(_pages(1, 30, 14.5) + _pages(4, 24, 24.4) + [caption])
        self.assertIn("venue_layout", found)            # the class sets the first page: the report asks to look at it
        self.assertIn("type size and line spacing on page 1;", found["venue_front_pages_not_measured"]["message"])

    def test_heads_and_marginal_notes_are_not_the_margin(self):
        head, foot = (45, 200, 400, 11.955, "A running title 7"), (760, 300, 320, 11.955, "page 7")
        note = (300, 20, 60, 11.955, "note")
        pages = [_Page([head] + _text(24, 24.4) + [foot] + ([note] if k == 2 else [])) for k in range(4)]
        self.assertEqual(set(self._judge(pages)), {"venue_layout", "venue_front_pages_not_measured"})
        wide = [_Page([head] + _text(24, 24.4, left=30, right=590) + [foot])] * 4
        self.assertEqual(self._judge(wide)["venue_margins"]["evidence"]["margins_in"]["left"], 0.42)

    def test_the_limit_is_that_of_the_paper_type(self):
        for venue, pages, status in (("jasa", 30, None), ("jasa", 36, "FAIL"), ("jasa-acs-short", 30, "FAIL"),
                                     ("jasa-review", 40, None), ("jasa-review", 51, "FAIL")):
            found = self._judge(_pages(pages, 24, 24.4), venue)
            self.assertEqual(found.get("venue_page_limit", {}).get("status"), status, (venue, pages))
        self.assertIn("a regular paper may have 35", self._judge(_pages(30, 24, 24.4))["venue_layout"]["message"])


class StatedLayoutTest(_TempPaperTest):
    """What the source states about the page is judged when there is no PDF."""

    def _layout(self, options: str, preamble: str = "", spacing: str = "\\doublespacing") -> dict:
        self._write("main.tex", f"\\documentclass[{options}]{{article}}\\usepackage{{natbib,setspace}}"
                    f"{preamble}{spacing}\n"
                    "\\begin{document}\\begin{abstract}a\\end{abstract}" + "text " * 90 + "\\end{document}\n")
        return {f["id"]: f for f in self._audit()[2]["findings"] if f["id"].startswith("venue")}

    def test_paper(self):
        for options, preamble, status in (
                ("12pt,a4paper", "", "FAIL"), ("12pt,letterpaper", "", None), ("12pt", "", None),
                ("12pt", "\\usepackage[a4paper,margin=1in]{geometry}", "FAIL"),
                ("12pt", "\\geometry{papersize={210mm,297mm}}", "FAIL"),
                ("12pt", "\\usepackage[paperwidth=8.5in,paperheight=11in]{geometry}", None),
                ("12pt,a4paper", "\\usepackage[paper=letterpaper]{geometry}", None)):
            found = self._layout(options, preamble)
            self.assertEqual(found.get("venue_paper_size", {}).get("status"), status, (options, preamble))
        self.assertIn("paper size", self._layout("12pt")["venue_layout_not_measured"]["message"])
        self.assertNotIn("paper size", self._layout("12pt,letterpaper")["venue_layout_not_measured"]["message"])

    def test_spacing_set_when_the_document_begins(self):
        self.assertNotIn("venue_line_spacing", self._layout("12pt", "\\AtBeginDocument{\\doublespacing}", ""))
        self.assertIn("venue_line_spacing", self._layout("12pt", "\\AtBeginDocument{\\singlespacing}"))


class NotCheckedTest(_TempPaperTest):
    """The report says what was not checked, so that an exit code of 0 is not read as more than it is."""

    def test_the_report_lists_it(self):
        main = self._write("main.tex", "\\begin{document}\\footcitesomehow{k}\\includegraphics{\\jobname-a}"
                           "\\end{document}\n")
        report, printed = self.dir / "report.md", io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = latex_audit.main(["--main", str(main), "--md-out", str(report)])
        self.assertEqual(code, 0)
        text = report.read_text(encoding="utf-8")
        section = text[text.index("## Not checked"):text.index("## Mechanical WARN")]
        for part in ("no venue profile was named", "there is no main.log", "\\footcitesomehow", "a macro builds them",
                     "its length was not checked"):
            self.assertIn(part, section)
            self.assertIn(part, printed.getvalue())


class InputsAndLabelsTest(_TempPaperTest):
    """Files, labels and figures count only where LaTeX itself finds them."""

    def _found_in(self, body: str, preamble: str = "", **kw) -> dict:
        self._write("main.tex", _JASA_PREAMBLE.replace("\\begin{document}", preamble + "\\begin{document}") + body
                    + "\\end{document}\n")
        return _found(self._audit(**kw)[2])

    def test_input_without_braces(self):
        self.assertEqual(self._found_in("\\input missing\n").get("missing_input_file"), "FAIL")
        self._write("part.tex", "\\label{a}")
        self.assertNotIn("FAIL", self._found_in("\\input part \\ref{a}").values())

    def test_an_input_beside_the_including_file_is_not_found(self):
        (self.dir / "dir").mkdir()
        self._write("dir/a.tex", "\\input{b}")
        self._write("dir/b.tex", "\\label{b}")
        found = self._found_in("\\input{dir/a}\\ref{b}")
        self.assertEqual((found.get("missing_input_file"), found.get("undefined_ref")), ("FAIL", None))
        for body, preamble in (("\\subimport{dir/}{a}", ""), ("\\import{dir/}{a}", ""), ("\\subfile{dir/a}", ""),
                               ("\\input{dir/a}", "\\makeatletter\\def\\input@path{{dir/}}\\makeatother")):
            self.assertNotIn("missing_input_file", self._found_in(body + "\\ref{b}", preamble), body)

    def test_an_unused_macro_defines_and_uses_nothing(self):
        self.assertEqual(self._found_in("\\ref{x}", "\\newcommand{\\unused}{\\label{x}}").get("undefined_ref"), "FAIL")
        dead = "\\ref{bad}\\citet{bad}\\includegraphics{bad}"
        self.assertNotIn("FAIL", self._found_in("", "\\newcommand{\\unused}{" + dead + "}").values())
        self.assertNotIn("FAIL", self._found_in("", "\\newenvironment{unused}{" + dead + "}{}").values())
        used = "\\newcommand{\\mark}{\\label{x}}\\newcommand{\\both}{\\mark}"
        self.assertNotIn("undefined_ref", self._found_in("\\both\\ref{x}", used))
        self.assertEqual(self._found_in("\\both", "\\newcommand{\\both}{\\ref{bad}}").get("undefined_ref"), "FAIL")

    def test_macros_that_hand_a_key_on(self):
        macros = ("\\newcommand{\\thmref}[1]{Theorem~\\ref{thm:#1}}\\newcommand{\\eqlab}[2][x]{\\label{eq:#2}}"
                  "\\newcommand{\\seen}[1]{see \\citet{#1}}\\newenvironment{claim}[1]{\\label{#1}}{}")
        body = "\\label{thm:a}\\thmref{a}\\eqlab[y]{b}\\ref{eq:b}\\begin{claim}{c}\\end{claim}\\ref{c}"
        self.assertNotIn("FAIL", self._found_in(body, macros).values())
        self.assertEqual(self._found_in("\\thmref{a}", macros).get("undefined_ref"), "FAIL")
        self.assertEqual(self._found_in("\\seen{ghost}", macros).get("missing_citation_key"), "FAIL")

    def test_macros_that_hand_several_keys_on(self):
        for macro, use, labels in (
                ("\\newcommand{\\two}[2]{\\ref{#1} and~\\ref{#2}}", "\\two{a}{b}", "ab"),
                ("\\newcommand{\\two}[3][x]{\\ref{#2}, #1, \\ref{#3}}", "\\two[y]{a}{b}\\two{a}{b}", "ab"),
                ("\\newcommand{\\two}[2]{\\ref{#1:#2}}", "\\two{a}{b}", ["a:b"]),
                ("\\newcommand{\\two}[2]{\\cref{#1,s:#2}}", "\\two{a}{b}", ["a", "s:b"]),
                ("\\NewDocumentCommand{\\two}{m o m}{\\ref{#1}\\ref{#3}}", "\\two{a}[z]{b}\\two{a}{b}", "ab")):
            set_all = "".join(f"\\label{{{k}}}" for k in labels)
            self.assertNotIn("undefined_ref", self._found_in(set_all + use, macro), macro)
            self._write("main.tex", _JASA_PREAMBLE + macro + use + "\\end{document}\n")
            lost = [f["evidence"]["target"] for f in self._audit()[2]["findings"] if f["id"] == "undefined_ref"]
            self.assertEqual(sorted(lost), list(labels), macro)
        self._write("main.tex", _JASA_PREAMBLE + "\\newcommand{\\both}[2]{\\citet{#1} and \\citep[p.~1]{#2}}\\both{x}{y}"
                    "\\end{document}\n")
        self.assertEqual([key for _, key in self._audit()[1]], ["x", "y"])

    def test_macros_that_hand_their_arguments_to_another_macro(self):
        two = "\\newcommand{\\two}[2]{\\ref{#1} and~\\ref{t:#2}}"
        for macro, use in ((two + "\\newcommand{\\parts}[2]{\\two{#1}{#2}}", "\\parts{a}{b}"), ("\\newcommand{\\parts}[2]{\\two{#2}{#1}}" + two, "\\parts{b}{a}"),
                           (two + "\\newcommand{\\parts}[2]{\\two{#1}{#2}}\\newcommand{\\all}[1]{\\parts{a}{#1}}", "\\all{b}"),
                           (two + "\\newcommand{\\parts}[2]{\\parts{#1}{#2}\\two{#1}{#2}}", "\\parts{a}{b}")):
            with self.subTest(macro=macro):
                self.assertNotIn("undefined_ref", self._found_in("\\label{a}\\label{t:b}" + use, macro))
                self._write("main.tex", _JASA_PREAMBLE + macro + "\\label{a}" + use + "\\end{document}\n")
                lost = [f["evidence"]["target"] for f in self._audit()[2]["findings"] if f["id"] == "undefined_ref"]
                self.assertEqual(lost, ["t:b"])

    def test_names_built_by_macros(self):
        (self.dir / "sections").mkdir()
        self._write("sections/one.tex", "\\label{one}")
        macros = "\\newcommand{\\dir}{sections}\\newcommand{\\keys}{a,b}"
        found = self._found_in("\\input{\\dir/one}\\ref{one}\\citep{\\keys}", macros)
        self.assertEqual({k for k, status in found.items() if status == "FAIL"}, {"missing_citation_key"})
        self.assertNotIn("name_not_checked", found)
        found = self._found_in("\\input{\\other/one}\\ref{\\other}\\citep{\\other}")
        self.assertEqual((found.get("name_not_checked"), "FAIL" in found.values()), ("WARN", False))

    def test_a_switched_off_branch_is_not_read(self):
        body = "\\iflong\\ref{ghost}\\input{ghost}\\fi"
        self.assertNotIn("FAIL", self._found_in(body, "\\newif\\iflong\\longfalse").values())
        self.assertEqual(self._found_in(body, "\\newif\\iflong\\longtrue").get("undefined_ref"), "FAIL")

    def test_an_absent_external_document_excuses_only_its_own_prefix(self):
        found = self._found_in("\\ref{localTypo}\\ref{A-far}", "\\externaldocument[A-]{absent}")
        self.assertEqual((found.get("undefined_ref"), found.get("ref_not_checked")), ("FAIL", "WARN"))

    def test_labels_of_an_external_document_come_from_its_source_and_its_aux(self):
        q = self._write("q.tex", "\\begin{document}\\label{y}\\csname mark\\endcsname\\end{document}")
        body = "\\ref{A-x}\\ref{A-y}"
        aux = _touch(self._write("q.aux", "\\relax\n\\newlabel{x}{{}{2}}\n"), q, 5)
        self.assertNotIn("undefined_ref", self._found_in(body, "\\externaldocument[A-]{q}"))
        _touch(aux, q, -5)  # an old .aux says nothing about the current source
        self.assertEqual(self._found_in(body, "\\externaldocument[A-]{q}").get("undefined_ref"), "FAIL")

    def test_the_graphicspath_that_holds_at_the_figure(self):
        for folder in ("a", "b", "figures"):
            (self.dir / folder).mkdir()
        self._write("a/x.pdf", "a figure")
        self._write("figures/y.pdf", "a figure")
        self._write("a/fig.1.pdf", "a figure")
        for body, missing in (("\\graphicspath{{a/}}\\graphicspath{{b/}}\\includegraphics{x}", True),
                              ("\\graphicspath{{b/}}\\graphicspath{{a/}}\\includegraphics{x}", False),
                              ("\\graphicspath{{a/}}{\\graphicspath{{b/}}}\\includegraphics{x}", False),
                              ("{\\graphicspath{{a/}}}\\includegraphics{x}", True),
                              ("\\includegraphics{x}\\graphicspath{{a/}}", True),
                              ("\\includegraphics{y}", True), ("\\includegraphics{figures/y}", False),
                              ("\\newcommand{\\dir}{a}\\includegraphics{\\dir/x}", False),
                              ("\\graphicspath{{a/}}\\includegraphics{{fig.1}.pdf}", False)):
            self.assertEqual("missing_image_file" in self._found_in(body), missing, body)

    def test_the_cue_scan_follows_the_same_inputs(self):
        (self.dir / "sections").mkdir()
        self._write("sections/all.tex", "\\input{sections/one}")
        self._write("sections/one.tex", "We delve here.\n")
        self._write("main.tex", _JASA_PREAMBLE + "\\input{sections/all}\\end{document}\n")
        self.assertIn("ai_tell_watchword_delve", [f["id"] for f in self._audit()[2]["findings"]])


class ReferenceListTest(_TempPaperTest):
    """A key counts only in the list that its own compilation and command print."""

    BOTH = dict(supplement=True, mode="separate-self-contained")

    def _papers(self, main: str, supplement: str = "") -> None:
        self._write("main.tex", _JASA_PREAMBLE + main + "\\end{document}\n")
        self._write("supplement.tex", "\\begin{document}" + supplement + "\\end{document}\n")

    def _missing(self, **kw) -> list:
        return self._audit(**kw)[1]

    def test_a_separate_supplement_has_its_own_list(self):
        self._papers("\\citet{k}\\bibliography{a}", "\\citet{k}\\bibliography{b}")
        self._write("a.bib", "@misc{k,}")
        self._write("b.bib", _bib("other"))
        self.assertEqual(self._missing(**self.BOTH), [("missing_citation_key_supplement", "k")])
        self._write("b.bib", "@article{k,}")
        payload = self._audit(**self.BOTH)[2]
        incomplete = [f["evidence"]["file"] for f in payload["findings"] if f["id"] == "incomplete_bib_entry"]
        self.assertEqual([Path(f).name for f in incomplete], ["b.bib"])

    def test_no_other_file_stands_in_for_an_absent_one(self):
        self._papers("\\citet{k}\\bibliography{absent}")
        self._write("refs.bib", _bib("k"))
        _, missing, payload = self._audit()
        self.assertEqual((missing, _found(payload)["bib_file_not_found"]), ([("missing_citation_key", "k")], "WARN"))
        bbl = self._write("main.bbl", "\\begin{thebibliography}{1}\\bibitem[K(2001)]{k} K.\\end{thebibliography}")
        for age, old in ((5, False), (-5, True)):
            _touch(bbl, self.dir / "main.tex", age)
            code, missing, payload = self._audit()
            said = next(f["message"] for f in payload["findings"] if f["id"] == "bib_file_not_found")
            self.assertEqual((code, missing, "main.bbl" in said, "older than main.tex" in said), (0, [], True, old))

    def test_an_inline_list_needs_no_bib_file(self):
        self._papers("\\citet{k}\\begin{thebibliography}{1}\\bibitem{k} X\\end{thebibliography}")
        self._write("refs.bib", "@article{k,}")
        self.assertEqual(self._audit()[0], 0)

    def test_the_lists_of_multibib_are_apart(self):
        self._papers("\\newcites{S}{Supplement}\\citet{m}\\citeS{k}\\bibliography{a}\\bibliographyS{b}")
        self._write("a.bib", _bib("m", "k"))
        self._write("b.bib", _bib("other"))
        self.assertEqual(self._missing(), [("missing_citation_key", "k")])
        self._write("b.bib", _bib("k"))
        self.assertEqual(self._missing(), [])


class RequiredFieldsTest(_TempPaperTest):
    """Fields are those that the backend asks for, and a value is what the reference would print."""

    def _incomplete(self, entry: str, cite: str = "\\citet{k}", preamble: str = "") -> list:
        self._write("main.tex", _JASA_PREAMBLE.replace("\\begin{document}", preamble + "\\begin{document}") + cite
                    + ("" if "addbibresource" in preamble else "\\bibliography{a}") + "\\end{document}\n")
        self._write("a.bib", entry)
        return [(f["status"], f["evidence"]["missing_fields"]) for f in self._audit()[2]["findings"]
                if f["id"] == "incomplete_bib_entry"]

    BIBLATEX = "\\usepackage{biblatex}\\addbibresource{a.bib}"

    def test_bibtex_takes_no_substitute(self):
        self.assertEqual(self._incomplete("@article{k,editor={A},title={B},note={N},date={2020}}"),
                         [("FAIL", ["author", "journal", "year"])])
        self.assertEqual(self._incomplete("@article{k,author={A},title={B},year={2020},eprint={1}}"),
                         [("FAIL", ["journal"])])
        # The note prints where the journal would, so a working paper can still be found.
        self.assertEqual(self._incomplete("@article{k,author={A},title={B},year={2020},note={SSRN 1}}"),
                         [("WARN", ["journal"])])
        self.assertEqual(self._incomplete("@book{k,editor={A},title={B},publisher={P},year={2020}}"), [])

    def test_biblatex_has_its_own_fields(self):
        dated = "@article{k,author={A},title={B},journaltitle={J},date={2020-01}}"
        self.assertEqual(self._incomplete(dated, "\\parencite{k}", self.BIBLATEX), [])
        self.assertEqual(self._incomplete(dated), [("FAIL", ["journal", "year"])])
        self.assertEqual(self._incomplete("@online{k,title={B}}", "\\parencite{k}", self.BIBLATEX),
                         [("FAIL", ["doi or eprint or url"])])

    def test_biblatex_reads_the_entries_that_xdata_names(self):
        entry = "@article{k,author={A},title={B},xdata={first, second}}@xdata{first,journaltitle={J}}"
        self.assertEqual(self._incomplete(entry + "@xdata{second,xdata={third}}@xdata{third,date={2020}}",
                                          "\\parencite{k}", self.BIBLATEX), [])
        self.assertEqual(self._incomplete(entry, "\\parencite{k}", self.BIBLATEX), [("FAIL", ["date or year"])])
        self.assertEqual(self._incomplete(entry), [("FAIL", ["journal", "year"])])

    def test_an_undefined_string_is_no_value(self):
        self.assertEqual(self._incomplete("@article{k,author=bad,title=bad,journal=bad,year=2020}"),
                         [("FAIL", ["author", "title", "journal"])])
        self.assertEqual(self._incomplete("@article{k,author={A},title={B},journal=jacm,year=2020,month=jan}"), [])
        # The journals are strings of BibTeX's styles; biber knows only the months.
        entry = "@article{k,author={A},title={B},journal=jacm,year=2020,month=jan}"
        self.assertEqual(self._incomplete(entry, "\\parencite{k}", self.BIBLATEX), [("FAIL", ["journaltitle or journal"])])
        self._write("house.bst", 'MACRO {jj} {"Journal of Joins"}')
        entry = "@article{k,author={A},title={B},journal=jj,year=2020}"
        self.assertEqual(self._incomplete(entry), [("FAIL", ["journal"])])
        self.assertEqual(self._incomplete(entry, "\\citet{k}\\bibliographystyle{house}"), [])
        # A style that does not define the abbreviations of journals prints the entry without one.
        for style, incomplete in (("plain", False), ("IEEEtran", True), ("house", True)):
            with self.subTest(style=style):
                self.assertEqual(self._incomplete("@article{k,author={A},title={B},journal=jacm,year=2020,month=jan}",
                                                  "\\citet{k}\\bibliographystyle{%s}" % style),
                                 [("FAIL", ["journal"])] if incomplete else [])

    def test_strings_defined_in_another_file(self):
        self._write("strings.bib", '@string{jj = "Journal of Joins"}')
        self._write("a.bib", "@article{k,author={A},title={B},journal=jj,year=2020}")
        for files, incomplete in (("strings,a", []), ("a", ["k"])):
            self._write("main.tex", _JASA_PREAMBLE + f"\\citet{{k}}\\bibliography{{{files}}}\\end{{document}}\n")
            self.assertEqual(_ids(self._audit()[2], "incomplete_bib_entry"), incomplete, files)

    def test_the_entry_behind_a_key_in_other_letter_case_is_checked(self):
        self.assertEqual(self._incomplete("@article{k,}", "\\citet{K}"),
                         [("FAIL", ["author", "title", "journal", "year"])])

    def test_types_without_a_field_list_are_named(self):
        self._incomplete("@software{k,title={B}}")
        note = next(f for f in self._audit()[2]["findings"] if f["id"] == "bib_fields_not_checked")
        self.assertEqual((note["status"], note["evidence"]["types"]), ("INFO", {"software": 1}))


class BiblatexTest(_TempPaperTest):
    """The citation commands of biblatex are read, and biber heeds letter case."""

    def _missing(self, body: str, options: str = "", bib: str = "") -> list:
        load = f"\\usepackage[{options}]{{biblatex}}\\addbibresource{{a.bib}}"
        self._write("main.tex", _JASA_PREAMBLE.replace("\\begin{document}", load + "\\begin{document}") + body
                    + "\\end{document}\n")
        self._write("a.bib", bib or _bib("known"))
        return [key for _, key in self._audit()[1]]

    def test_citation_commands(self):
        self.assertEqual(self._missing("\\textcite{x}\\parencite[see][p.~3]{y}"), ["x", "y"])
        body = ("\\Textcite{a}\\footcite{b}\\autocite*{c}\\citetitle{d}\\fullcite{e}\\supercite{f}"
                "\\volcite{2}[3]{g}\\parencite[{[a] b}]{h}")
        self.assertEqual(self._missing(body), list("abcdefgh"))

    def test_multicite_commands(self):
        self.assertEqual(self._missing("\\textcites(see)()[a][b]{x} {known}[c]{y,z} and no key"), ["x", "y", "z"])

    def test_letter_case(self):
        self.assertEqual(self._missing("\\textcite{Known}"), ["Known"])
        self.assertEqual(self._missing("\\textcite{Known}", "backend=bibtex"), [])


class SubmissionFactsTest(unittest.TestCase):
    """The table of stat-venue-checklists.md: every fact has a status, every venue a row, and an audit profile holds
    nothing of the journal's that the table does not mark as a rule."""

    STATUS = re.compile(r"\((rule|advice|house)\b[^)]*\)|\bnot (stated|checked)\b")
    VENUES = {
        "AOS": "AoS", "JASA": "JASA", "JASA_ACS": "JASA", "JRSSB": "JRSS-B", "BIOMETRIKA": "Biometrika",
        "BERNOULLI": "Bernoulli", "EJS": "EJS", "STATSINICA": "Statistica Sinica", "MSL": "MSL", "AOAS": "AOAS",
        "BIOSTATISTICS": "Biostatistics", "STATMED": "Statistics in Medicine", "JCGS": "JCGS", "JABES": "JABES",
        "COLT": "COLT", "ALT": "ALT"}

    def setUp(self):
        text = (ROOT / "stat-shared-references" / "stat-venue-checklists.md").read_text(encoding="utf-8")
        facts = text.split("\n## Submission Facts\n")[1].split("\n## ")[0]
        rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
                for line in facts.splitlines() if line.startswith("|")]
        self.head, self.rows = rows[0], rows[2:]
        self.sources = set(re.findall(r"(?m)^(\d+)\. ", facts))

    def test_every_fact_has_a_status_and_a_source(self):
        for row in self.rows:
            self.assertEqual(len(row), len(self.head), row)
            for name, cell in zip(self.head[1:-1], row[1:-1]):
                self.assertRegex(cell, self.STATUS, f"{row[0]}: {name}")
            cited = set(re.findall(r"\[(\d+)\]", row[-1]))
            if set(row[1:-1]) == {"not checked"} and not cited:
                self.assertEqual(row[-1], "none", row[0])
            else:
                self.assertTrue(cited and cited <= self.sources, row)
                self.assertRegex(row[-1], r"\d{4}-\d\d-\d\d", row[0])

    def test_every_supported_venue_has_a_row(self):
        named = {re.sub(r" 20\d\d$", "", part) for row in self.rows for part in row[0].split(", ")}
        for skill in ("stat-paper-plan", "stat-paper-write"):
            text = (ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
            block = text.split("**TARGET_VENUE = ", 1)[1].split("\n- ", 1)[0]
            keys = set(re.findall(r"`([A-Z_]+)`", block)) - {"JASA_APP"}      # the old name of JASA_ACS
            self.assertEqual(keys, set(self.VENUES), skill)
        self.assertEqual({v for v in self.VENUES.values() if v not in named}, set())

    def test_the_audit_profile_agrees_with_the_table(self):
        row = next(r for r in self.rows if r[0].startswith("JASA"))
        rules = " ".join(part for cell in row[1:-1] for part in re.findall(r"([^()]*)\(rule\)", cell))
        pages = {"jasa": "%d pages", "jasa-acs-short": "ACS short communications %d",
                 "jasa-review": "articles for the Reviews section %d"}
        profiles = latex_audit.rules.VENUE_PROFILES
        self.assertEqual(set(profiles), set(pages))
        for venue, profile in profiles.items():
            layout = profile["layout"]
            for fact in (pages[venue] % layout["max_pages"], f"{profile['abstract_max_words']} words", f"`{profile['documentclass']}`",
                         *(f"`{package}`" for package in profile["required_packages"]), f"{layout['font_pt']}pt",
                         f"{layout['lines_per_page']} lines a page", "%g x %g in" % layout["paper_in"]):
                self.assertIn(fact, rules, venue)
            self.assertIn(profile["checked"], row[-1])


if __name__ == "__main__":
    unittest.main()
