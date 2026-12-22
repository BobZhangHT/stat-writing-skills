"""
Stdlib unittest for cache_queue_lint.py's lock-manifest gate.

Run from repo root:
    python -m unittest tests.test_cache_queue_lint
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stat-shared-references" / "scripts"))

import cache_queue_lint as cql  # noqa: E402

HEAD = ("| Citation site | Reference | Citation purpose | Role in literature | Role relative to current paper "
        "| Source version at decision | Entry hash at decision | Verification level at decision "
        "| Axis or lineage bridge recorded | Decision date |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n")


def row(site, purpose, level, reference="paper:x_2009#r", bridge="variant; pkg.md#O1"):
    return (f"| `{site}` | `{reference}` | `{purpose}` | `anchor` | `result_owner` | `published:2009` "
            f"| `sha256:a` | `{level}` | `{bridge}` | 2026-12-01 |\n")


def run(text, *options, inbox=()):
    """(exit code, output) of the command on a manifest with this text and an inbox with these files."""
    with tempfile.TemporaryDirectory() as d:
        lock = Path(d) / "cited_results.lock.md"
        lock.write_text(text, encoding="utf-8")
        (Path(d) / "inbox").mkdir()
        for name in inbox:
            (Path(d) / "inbox" / name).write_text("x", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cql.main(["--lock", str(lock), "--cache-root", d, *options])
        return code, json.loads(out.getvalue())


def gate(rows, signed=False):
    code, out = run(HEAD + "".join(rows), *(["--require-signed"] if signed else []))
    fails = [(f["id"], f["evidence"].get("site")) for f in out["findings"] if f["status"] == "FAIL"]
    assert code == bool(fails), (code, fails)
    return fails


def ids(text, *options):
    return [f["id"] for f in run(text, *options)[1]["findings"]]


class LockGateTest(unittest.TestCase):
    def test_high_stakes_floor_unchanged(self):
        self.assertEqual(gate([row("a", "load_bearing", "source_checked")]),
                         [("below_floor_high_stakes_row", "a")])
        self.assertEqual(gate([row("a", "load_bearing", "independently_checked")]), [])

    def test_attribution_floor_drafting(self):
        self.assertEqual(gate([row("b", "attribution", "unverified_extract")]),
                         [("below_floor_purpose_row", "b")])
        self.assertEqual(gate([row("b", "attribution", "source_checked")]), [])

    def test_attribution_floor_at_signoff(self):
        self.assertEqual(gate([row("b", "attribution", "source_checked")], signed=True),
                         [("below_floor_purpose_row", "b")])
        self.assertEqual(gate([row("b", "attribution", "independently_checked")], signed=True), [])

    def test_other_purposes_have_no_floor_before_signoff_and_the_output_says_so(self):
        for purpose in ("lineage_positioning", "background_motivation", "standard_tool"):
            self.assertEqual(gate([row("c", purpose, "unverified_extract")]), [], purpose)
            self.assertIn("rows_not_gated_before_signoff", ids(HEAD + row("c", purpose, "unverified_extract")))

    def test_every_purpose_has_its_floor_at_signoff(self):
        states = cql.citation_lock.LEVELS
        for purpose, floor in (("load_bearing", 3), ("benchmark_claim", 3), ("comparative", 3), ("standard_tool", 2),
                               ("technique_inheritance", 2), ("lineage_positioning", 2), ("attribution", 2),
                               ("background_motivation", 1)):
            for k, state in enumerate(states):
                self.assertEqual(bool(gate([row("c", purpose, state)], signed=True)), k < floor, (purpose, state))

    def test_the_signoff_floors_are_those_of_the_protocol(self):
        """The rule data against the sign-off row of citation-purpose-protocol.md, where both are installed."""
        for base in (ROOT / "stat-shared-references", ROOT.parent / "stat-theory-skills" / "stat-shared-references"):
            path = base / "citation-purpose-protocol.md"
            if path.is_file():
                break
        else:
            self.skipTest("the theory repository is not beside this one")
        lines = path.read_text(encoding="utf-8").splitlines()
        cells = [[c.strip() for c in x.strip("|").split("|")] for x in lines if x.startswith("|")]
        head = next(c for c in cells if c[0] == "Decision site")
        sign = next(c for c in cells if c[0].startswith("Author sign-off"))
        self.assertEqual({k: re.match(r"`(\w+)`", v).group(1) for k, v in zip(head[1:], sign[1:])},
                         cql.rules.SIGNOFF_FLOORS)

    def test_an_upgrade_leaves_the_older_row_as_history(self):
        for purpose, low, high in (("load_bearing", "source_checked", "independently_checked"),
                                   ("attribution", "unverified_extract", "source_checked")):
            self.assertEqual(gate([row("a", purpose, low), row("a", purpose, high)]), [], purpose)
        three = [row("a", "load_bearing", s) for s in ("source_checked", "independently_checked", "human_signed")]
        self.assertEqual(gate(three, signed=True), [])

    def test_the_last_row_counts_also_when_it_is_lower(self):
        # The cache entry changed after the check, so the citation needs a new one.
        rows = [row("a", "load_bearing", "independently_checked"), row("a", "load_bearing", "source_checked")]
        self.assertEqual(gate(rows), [("below_floor_high_stakes_row", "a")])

    def test_other_sites_references_and_purposes_are_not_superseded(self):
        low, high = "source_checked", "independently_checked"
        for later in (row("b", "load_bearing", high), row("a", "comparative", high),
                      row("a", "load_bearing", high, reference="paper:y_2010#r"),
                      row("a", "lineage_positioning", low)):
            self.assertEqual(gate([row("a", "load_bearing", low), later]), [("below_floor_high_stakes_row", "a")])

    def test_a_downgraded_or_removed_citation_retires_its_row(self):
        old = row("a", "benchmark_claim", "source_checked")
        for purpose in ("lineage_positioning", "none"):
            later = row("a", purpose, "source_checked", bridge="replaces: benchmark_claim; claim withdrawn")
            self.assertEqual(gate([old, later]), [], purpose)

    def test_a_removal_that_removes_nothing_fails_the_gate(self):
        """The row it means stays in force, whatever its level: the paper has withdrawn it, and the manifest has not."""
        old = row("a", "load_bearing", "human_signed")
        self.assertEqual(gate([old, row("a", "none", "source_checked", bridge="claim withdrawn; replaces: `load_bearing`")]),
                         [])
        for site, bridge in (("a", "not-replaces: load_bearing"), ("a", "nothing here replaces: load_bearing"),
                             ("a", "replaces: loadbearing"), ("a", "replaces: load_bearing or not"), ("a", "n/a"),
                             ("A", "replaces: load_bearing"), ("a", "replaces: load_bearin\ufffd")):
            for signed in (False, True):
                with self.subTest(site=site, bridge=bridge, signed=signed):
                    found = gate([old, row(site, "none", "source_checked", bridge=bridge)], signed=signed)
                    self.assertEqual(set(found), {("unreadable_lock_manifest", None)})
        elsewhere = row("b", "lineage_positioning", "independently_checked", bridge="replaces: load_bearing")
        self.assertEqual(gate([old, elsewhere], signed=True), [("unreadable_lock_manifest", None)])


class ReadingTest(unittest.TestCase):
    """A row that is not read would pass the gate."""

    LOW = row("a", "load_bearing", "source_checked")

    def test_a_pipe_inside_a_cell(self):
        self.assertEqual(gate([row(r"a\|b", "load_bearing", "source_checked")]),
                         [("below_floor_high_stakes_row", "a|b")])
        self.assertEqual(gate([row(r"a\|b", "load_bearing", "independently_checked")]), [])
        self.assertEqual(gate([row("a|b", "load_bearing", "independently_checked")]),
                         [("unreadable_lock_manifest", None)])

    def test_rows_without_outer_pipes_and_after_other_lines(self):
        bare = self.LOW.strip()
        for text in (bare[:-1], bare[1:], bare[1:-1], "\n" + bare, "\nAdded on revision.\n\n" + bare,
                     "<!-- note\n| x | -->\n" + bare):
            self.assertEqual(gate([row("b", "load_bearing", "human_signed"), text + "\n"]),
                             [("below_floor_high_stakes_row", "a")], text)

    def test_a_row_with_missing_cells(self):
        cells = self.LOW.strip().split("|")
        self.assertEqual(gate(["|".join(cells[:8]) + "|\n"]), [("unreadable_lock_manifest", None)])

    def test_a_row_without_its_key(self):
        for later in (row("a", "attribution", "source_checked", reference=""), row("", "attribution", "source_checked"),
                      row("a", "attribution", "source_checked", reference="paper:x_2009#")):
            for line in (later, later.strip("|\n ") + "\n"):              # the pipes at the ends are optional
                with self.subTest(line=line):
                    self.assertEqual(gate([row("b", "load_bearing", "human_signed"), line]),
                                     [("unreadable_lock_manifest", None)])
        gone = row("a", "none", "source_checked", reference="", bridge="replaces: attribution").strip("|\n ")
        for signed in (False, True):
            self.assertEqual(gate([row("a", "attribution", "human_signed"), gone + "\n"], signed=signed),
                             [("unreadable_lock_manifest", None)])

    def test_an_unknown_purpose(self):
        self.assertEqual(gate([row("a", "load_bearing, comparative", "human_signed")]),
                         [("unreadable_lock_manifest", None)])
        self.assertEqual(gate([row("a", "Load-bearing", "source_checked")]), [("below_floor_high_stakes_row", "a")])

    def test_a_manifest_that_is_not_the_protocol_s(self):
        for text in ("", "# Citations\n\nAll checked.\n", "| Key | Checked |\n|---|---|\n| x | yes |\n",
                     HEAD.replace("Citation site", "Where") + self.LOW, HEAD + "<!-- open\n" + self.LOW):
            self.assertEqual(run(text)[0], 1, text[:40])
            self.assertIn("unreadable_lock_manifest", ids(text), text[:40])
        self.assertEqual((run(HEAD)[0], ids(HEAD)[0]), (0, "empty_lock_manifest"))

    def test_other_tables_beside_the_manifest(self):
        notes = "\n| Key | Note |\n|---|---|\n| x | read |\n\n"
        self.assertEqual(gate([row("a", "load_bearing", "human_signed"), notes]), [])
        self.assertEqual(gate([notes, HEAD, self.LOW]), [("below_floor_high_stakes_row", "a")])
        second = HEAD.replace("Citation site", "Site") + self.LOW
        self.assertEqual(gate([row("a", "load_bearing", "human_signed"), "\n", second]),
                         [("unreadable_lock_manifest", None)])
        for before in (self.LOW, self.LOW + "\n", second + "\n"):  # a row above the header is no row of the table
            code, out = run(before + HEAD + row("a", "load_bearing", "human_signed"))
            self.assertEqual((code, [f["id"] for f in out["findings"]]), (1, ["unreadable_lock_manifest"]), before)

    def test_the_queue_puts_the_blockers_first(self):
        text = HEAD + row("a", "load_bearing", "source_checked", reference="paper:a_1999#r; paper:smith.2024#r")
        queue = run(text, inbox=("a.draft.md", "b_2001.draft.md", "smith.2024.update.md"))[1]["promotion_queue"]
        self.assertEqual([(e["bibkey"], e["blocking"]) for e in queue][0], ("smith.2024", True))
        self.assertEqual({e["bibkey"] for e in queue if not e["blocking"]}, {"a", "b_2001"})
        for key, other in (("Smith:2020", "Smith"), ("Smith20+", "Smith20")):
            text = HEAD + row("a", "load_bearing", "source_checked", reference=f"paper:{key}#thm1")
            queue = run(text, inbox=("a.draft.md", other + ".draft.md", key + ".draft.md"))[1]["promotion_queue"]
            self.assertEqual([e["bibkey"] for e in queue if e["blocking"]], [key])

    def test_versions(self):
        self.assertEqual(cql.rules.RULES_VERSION, "1.3.0")
        self.assertEqual(cql.SCRIPT_VERSION, "1.4.0")

    def test_every_purpose_that_is_read_has_a_floor(self):
        self.assertEqual(set(cql.citation_lock.PURPOSES), set(cql.rules.SIGNOFF_FLOORS))


if __name__ == "__main__":
    unittest.main()
