"""
Stdlib unittest for bound_terms_check.py.

Run from repo root:
    python -m unittest tests.test_bound_terms_check

The script carries its own fault-injection selftest (clean run; injected faults;
low-precision, undecided, non-additive, collinear, missing-envelope, undeclared-analytic,
exceedance and quantile regressions). This module makes that selftest part of the suite
and pins the CLI contract that theory-simulation Step 1C' depends on. The script imports
stat_consistency, which lives beside it in this repo. The classes below the CLI tests hold one
regression per defect found in review: a level that was granted without evidence, or a valid bound
that was refused.
"""

from __future__ import annotations

import importlib.util
import json
import math
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "stat-shared-references" / "scripts" / "bound_terms_check.py"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=120
    )


class BoundTermsCheckTest(unittest.TestCase):
    def test_script_present(self):
        self.assertTrue(SCRIPT.is_file(), SCRIPT)

    def test_selftest_passes(self):
        r = run("--selftest")
        self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
        self.assertIn("SELFTEST OK", r.stdout)

    def test_help_documents_cli_contract(self):
        r = run("--help")
        self.assertEqual(r.returncode, 0, msg=r.stderr)
        for flag in ("--selftest", "--spec", "--markdown", "--out"):
            self.assertIn(flag, r.stdout)

    def test_missing_spec_file_is_an_error_not_a_pass(self):
        r = run("--spec", str(ROOT / "tests" / "no_such_spec.json"))
        self.assertNotEqual(r.returncode, 0, msg=r.stdout + r.stderr)

    def test_exit_codes(self):
        """1 means a failed check, so bad input must end with 2 and never with a traceback."""
        implicit = spec()
        implicit["terms"][1]["constant"] = "implicit"
        for sp, damage, code in ((spec(), str, 0), (implicit, str, 3), (spec(lhs_identityy=True), str, 2),
                                 (spec(), lambda line: line.rsplit(",", 1)[0], 2),       # a field is missing
                                 (spec(), lambda line: line.replace(",", ",1,", 1), 2),  # "1,600" without quotes
                                 (spec({"measured_mcse": "tiny"}), str, 2), ([], str, 2)):
            with tempfile.TemporaryDirectory() as tmp:
                rows = cells(tiny=lambda r: 1e-300)
                lines = [",".join(rows[0])] + [",".join(str(v) for v in r.values()) for r in rows]
                lines[-1] = damage(lines[-1])
                (Path(tmp) / "cells.csv").write_text("\n".join(lines) + "\n")
                (Path(tmp) / "spec.json").write_text(json.dumps({**sp, "csv": "cells.csv"} if sp else sp))
                r = run("--spec", str(Path(tmp) / "spec.json"), "--markdown")
                self.assertEqual(r.returncode, code, msg=r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_every_column_has_one_name(self):
        """A reader that keeps the last of two columns with one name drops evidence without a word."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "spec.json").write_text(json.dumps({"csv": "cells.csv", "required_level": "E", "envelope": ENV}))
            for header, code, named in (("mse,mse,mse_mcse,bound", 2, "mse"), (",mse,mse_mcse,bound", 2, "(empty)"),
                                        ("n,mse,mse_mcse,bound", 0, "")):
                (Path(tmp) / "cells.csv").write_text(header + "\n2,0.5,0.01,1\n")
                r = run("--spec", str(Path(tmp) / "spec.json"))
                self.assertEqual(r.returncode, code, msg=r.stdout + r.stderr)
                self.assertIn(named, r.stderr)

    def test_files_saved_by_a_spreadsheet_are_read(self):
        """A spreadsheet puts a byte-order mark before the first column name."""
        with tempfile.TemporaryDirectory() as tmp:
            sp = json.dumps({"csv": "cells.csv", "required_level": "E", "envelope": ENV})
            (Path(tmp) / "spec.json").write_text(sp, encoding="utf-8-sig")
            (Path(tmp) / "cells.csv").write_text("mse,mse_mcse,bound\n0.5,0.01,1\n", encoding="utf-8-sig")
            r = run("--spec", str(Path(tmp) / "spec.json"))
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)


ENV = {"lhs": "mse", "lhs_mcse": "mse_mcse", "rhs": "bound"}


def total(r):
    return r["T1"] + r["T2"]


def cells(variance=1.0, bias=1.0, rel=0.01, **extra):
    """A grid for  mse <= 1.2 (T1 + T2),  T1 = 2d/n,  T2 = 4000(1 + d/10)/n^2.

    The measured components are T1 and T2 times a factor (a number or a function of n, d), without
    noise, so every expectation below is exact. `extra` adds or replaces columns, in the order given,
    as functions of the row.
    """
    rows = []
    for n in (100, 200, 400, 800, 1600, 3200):
        for d in (1, 5, 10, 20, 40):
            t1, t2 = 2.0 * d / n, 4000.0 * (1 + d / 10) / n ** 2
            v, b = (t * (f(n, d) if callable(f) else f) for t, f in ((t1, variance), (t2, bias)))
            row = {"n": n, "d": d, "T1": t1, "T2": t2, "var": v, "var_mcse": rel * v, "bias": b,
                   "bias_mcse": rel * b, "mse": v + b, "mse_mcse": rel * (v + b), "bound": 1.2 * (t1 + t2)}
            for k, f in extra.items():
                row[k] = f(row)
            rows.append(row)
    return rows


def spec(first=None, second=None, **kw):
    terms = [{"name": "variance", "analytic": "T1", "analytic_exact": True, "measured": "var",
              "measured_mcse": "var_mcse", "exponents": {"n": -1, "d": 1}, **(first or {})},
             {"name": "bias", "analytic": "T2", "analytic_exact": True, "measured": "bias",
              "measured_mcse": "bias_mcse", "exponents": {"n": -2}, "form_only": {"d": "affine in d"},
              **(second or {})}]
    return {"params": ["n", "d"], "rhs_factor": 1.2, "lhs_identity": True, "envelope": dict(ENV), "terms": terms, **kw}


class Checker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        loaded = importlib.util.spec_from_file_location("bound_terms_check", SCRIPT)
        cls.mod = importlib.util.module_from_spec(loaded)
        loaded.loader.exec_module(cls.mod)

    def check(self, sp, rows):
        """Checks by id, and the level reached."""
        by_id = {c["id"]: c for c in self.mod.run_rows(sp, rows)["checks"]}
        return by_id, by_id["match_level"]["numbers"]["reached"]

    def rejects(self, sp, rows, word):
        with self.assertRaises(SystemExit) as caught:
            self.mod.run_rows(sp, rows)
        self.assertIn(word, str(caught.exception))


class LevelsAreEarned(Checker):
    def test_clean_bound_reaches_the_term_level(self):
        by_id, level = self.check(spec(), cells())
        self.assertEqual(level, "TL-candidate", by_id["match_level"]["detail"])

    def test_the_stated_right_hand_side_is_the_one_that_is_tested(self):
        # the theorem states 0.98 S, the column holds 1.02 S, and the LHS is S
        rows = cells(mse=total, mse_mcse=lambda r: 0.001 * total(r), bound=lambda r: 1.02 * total(r),
                     e=lambda r: 0.001 * total(r), e1=lambda r: 0.03 * r["T1"], e2=lambda r: 0.03 * r["T2"])
        env = {**ENV, "rhs_mcse": "e"}
        by_id, level = self.check(spec(rhs_factor=0.98, envelope=env), rows)
        self.assertEqual((by_id["envelope"]["status"], by_id["reconcile.rhs"]["status"], level), ("FAIL", "FAIL", "none"))
        # estimated terms: only the column can be tested, and it is not shown to be the stated value
        by_id, level = self.check(spec({"analytic_exact": False, "analytic_mcse": "e1"},
                                       {"analytic_exact": False, "analytic_mcse": "e2"}, rhs_factor=0.98,
                                       envelope=env, required_level="E"), rows)
        self.assertEqual((by_id["envelope"]["status"], by_id["reconcile.rhs"]["status"], level), ("PASS", "WARN", "none"))
        # the column is twice the stated value
        by_id, level = self.check(spec(required_level="E"), cells(bound=lambda r: 2.4 * total(r)))
        self.assertEqual((by_id["reconcile.rhs"]["status"], by_id["match_level"]["status"], level), ("FAIL", "WARN", "none"))
        # against exact terms the error of the LHS counts, whatever the column holds
        for off in (1.0, 1.0000004, 1.1):
            rows = cells(bound=lambda r: 1.2 * off * total(r), e=lambda r: 1e-4 * r["mse"])
            by_id, _ = self.check(spec(envelope={"lhs": "mse", "rhs": "bound", "diff_mcse": "e"}), rows)
            self.assertEqual(by_id["envelope"]["status"], "NOT_CHECKED", off)
            self.assertIn("give lhs_mcse", by_id["envelope"]["detail"])

    def test_a_paired_difference_does_not_stand_for_the_error_against_the_stated_value(self):
        # LHS and column share their noise (1%), so their difference is known to 0.01%. Against the exact term it is not.
        for off in (1.0, 1.0000004):
            rows = cells(0.99, bound=lambda r: off * r["T1"], e=lambda r: 1e-4 * r["T1"], e2=lambda r: 0.01 * r["T1"],
                         mse=lambda r: 0.99 * r["T1"])
            one = spec({"claim": "upper"}, rhs_factor=1, rhs_diff_mcse="e2", required_level="E",
                       envelope={"lhs": "mse", "rhs": "bound", "diff_mcse": "e"})
            by_id, level = self.check({**one, "terms": one["terms"][:1]}, rows)
            self.assertEqual((by_id["envelope"]["status"], level), ("WARN", "none"), off)

    def test_equal_columns_do_not_hide_the_error_of_two_estimates(self):
        paired = {"analytic_exact": False, "log_ratio_mcse": "e1"}
        for first, env, rel in ((None, {"rhs_mcse": "e"}, 0.04), (paired, {"diff_mcse": "e2"}, 0.2)):
            rows = cells(e=lambda r: rel * r["bound"], e1=lambda r: 0.01, e2=lambda r: 0.01 * r["bound"])
            by_id, _ = self.check(spec(first, envelope={**ENV, **env}), rows)
            self.assertEqual(by_id["reconcile.rhs"]["status"], "PASS")          # one column, computed from the terms
            self.assertIn("If the two are separate estimates, give rhs_diff_mcse", by_id["reconcile.rhs"]["detail"])
            by_id, level = self.check(spec(first, envelope={**ENV, **env}, rhs_diff_mcse="e"), rows)
            self.assertEqual((by_id["reconcile.rhs"]["status"], level), ("WARN", "none" if first else "E"))
        self.rejects(spec(tolerances={"reconcile": 0.05}), cells(), "for rounding")

    def test_an_undeclared_error_leaves_the_inequality_open(self):
        for env, want in (({}, ("NOT_CHECKED", "none")), ({"rhs_mcse": "e"}, ("PASS", "E"))):
            by_id, level = self.check(spec({"analytic_exact": False}, envelope={**ENV, **env}, required_level="E"),
                                      cells(e=lambda r: 0.01 * r["bound"]))
            self.assertEqual((by_id["envelope"]["status"], level), want)

    def test_an_attained_term_is_held_to_its_stated_value(self):
        rows = cells(1.06, var_mcse=lambda r: 0.001 * r["T1"])
        by_id, level = self.check(spec(), rows)
        self.assertEqual((by_id["variance.constant"]["status"], by_id["variance.upper"]["status"], level),
                         ("PASS", "FAIL", "E"))                        # near 1, and 60 standard errors above 1

    def test_an_excess_that_no_single_cell_shows(self):
        for window in ({}, {"fit_min": {"n": 400}}):
            by_id, level = self.check(spec(**window), cells(1.015))       # 1.5 standard errors in each of 30 cells
            self.assertEqual((by_id["variance.constant"]["status"], by_id["variance.upper"]["status"], level),
                             ("PASS", "FAIL", "E"))
            self.assertIn("all 30 cells together do", by_id["variance.upper"]["detail"])
            self.assertEqual(by_id["variance.upper"]["numbers"]["run_again"], list(range(30)))
        by_id, level = self.check(spec(), cells(1.002))                   # within the error of the mean ratio
        self.assertEqual((by_id["variance.upper"]["status"], level), ("NOT_APPLICABLE", "TL-candidate"))
        # the excess stands in the ten cells that a window keeps out of the fits
        early = {"fit_min": {"n": 400}}                                   # (cells count equally, whatever their errors)
        for ratio, want in ((1.015, ("FAIL", "E")), (1.0, ("PASS", "TL-candidate")), (0.97, ("PASS", "TL-candidate"))):
            by_id, level = self.check(spec(**early), cells(lambda n, d: ratio if n < 400 else 1.0))
            self.assertEqual((by_id["variance.upper"]["status"], level), want, ratio)

    def test_the_size_of_the_sum_does_not_hide_a_small_term(self):
        tiny = {"n": 1e6, "d": 1, "T1": 2e-6, "T2": 2e4, "var": 6e-6, "var_mcse": 1e-9, "bias": 2e4, "bias_mcse": 1.0,
                "mse": 2e4, "mse_mcse": 1.0, "bound": 2.4e4}
        by_id, _ = self.check(spec({"claim": "upper"}, fit_min={"d": 5}), cells(0.8) + [tiny])
        self.assertEqual([c["cell"] for c in by_id["variance.upper"]["numbers"]["cells"]], [30])
        self.assertEqual(by_id["variance.upper"]["status"], "FAIL")
        for n in (4e5, 2e6):                                              # T1 = n^-3 beside T2 = 1/n, 8% too large
            for claim in ("upper", "attained"):
                a, b = n ** -3, 1 / n
                far = {"n": n, "d": 2, "T1": a, "T2": b, "var": 1.08 * a, "var_mcse": 0.01 * a, "bias": b,
                       "bias_mcse": 1e-3 * b, "mse": b, "mse_mcse": 1e-3 * b, "bound": 1.2 * (a + b)}
                by_id, _ = self.check(spec({"claim": claim}, fit_min={"d": 5}), cells(0.8) + [far])
                self.assertEqual(by_id["variance.upper"]["status"], "FAIL", (n, claim))

    def test_growth_on_one_arm_is_not_averaged_away(self):
        def form(ratio, rows=None):
            by_id, level = self.check(spec({"claim": "upper"}), rows or cells(ratio, rel=1e-4))
            return by_id["variance.form"]["status"], level, by_id["variance.form"]["detail"]
        status, level, detail = form(lambda n, d: 0.75 * (n / 3200) ** (0.2 if d == 1 else -0.03))
        self.assertEqual((status, level), ("WARN", "E"))
        self.assertIn("grows along n at (d=1):", detail)
        # the outer half of the arm d = 1 follows no line, so its neighbouring cells decide
        status, level, detail = form(lambda n, d: 0.5 * (0.9 if (n, d) == (1600, 1) else 1.0))
        self.assertEqual((status, level), ("WARN", "E"))
        self.assertIn("grows along n at (d=1) from 1600 to 3200", detail)
        # no two cells differ in one variable only
        sparse = [r for i, r in enumerate(cells(lambda n, d: 0.5 + 0.2 * math.sin(n), rel=1e-4)) if i in (0, 6, 12, 18, 24, 25)]
        status, _, detail = form(None, [{**r, "d": r["d"] + i / 10} for i, r in enumerate(sparse)])
        self.assertEqual(status, "WARN")
        self.assertIn("cannot be judged for n, d", detail)

    def test_a_cell_without_the_term_does_not_isolate_it(self):
        rows = [{**r, "T1": 0.0, "T2": 0.0} if r["n"] == 100 else r for r in cells()]
        found, = self.mod.check_shares(rows, spec(isolation_ratio=100000))
        self.assertEqual(found["status"], "WARN")

    def test_a_relative_tolerance_allows_for_the_error_of_its_size(self):
        # 4.3% apart, tolerance 5%: inside it for the observed LHS, not for an LHS that is known to 10%
        for rel, want in ((0.001, "PASS"), (0.1, "WARN")):
            rows = cells(mse=lambda r: 1.045 * total(r), mse_mcse=lambda r: rel * r["mse"], e=lambda r: 1e-5 * r["mse"])
            by_id, _ = self.check(spec(lhs_identity=False, lhs_diff_mcse="e"), rows)
            self.assertEqual(by_id["reconcile.lhs"]["status"], want)

    def test_fit_window_does_not_hide_a_violated_upper_term(self):
        by_id, level = self.check(spec({"claim": "upper"}, fit_min={"n": 400}),
                                  cells(lambda n, d: 1.15 if n == 100 else 0.8))
        self.assertEqual(by_id["envelope"]["status"], "PASS")          # the sum does not show it
        self.assertEqual(by_id["variance.upper"]["status"], "FAIL")
        self.assertEqual([c["cell"] for c in by_id["variance.upper"]["numbers"]["cells"]], [0, 1, 2, 3, 4])
        self.assertEqual({c["n"] for c in by_id["variance.upper"]["numbers"]["cells"]}, {100})
        self.assertEqual(level, "E")

    def test_fit_window_does_not_hide_an_excess_of_an_attained_term(self):
        window = {"fit_min": {"n": 400}}
        for factor, rel, status, reached in ((1.15, 0.01, "FAIL", "E"), (1.0, 0.01, "PASS", "TL-candidate"),
                                             (1.05, 0.03, "WARN", "E")):
            by_id, level = self.check(spec(**window), cells(lambda n, d: factor if n == 100 else 1.0, rel=rel))
            self.assertEqual((by_id["variance.upper"]["status"], level), (status, reached), (factor, rel))

    def test_implicit_constant_has_ceiling_t(self):
        by_id, level = self.check(spec({"constant": "implicit"}, {"constant": "implicit"}), cells())
        self.assertEqual((level, by_id["match_level"]["status"]), ("none", "NOT_CHECKED"))
        by_id, level = self.check(spec(None, {"constant": "implicit"}), cells(bias=0.7))
        self.assertEqual(level, "none")
        self.assertEqual(by_id["match_level"]["numbers"]["terms"],
                         {"variance": "matched", "bias": "constant only estimated"})
        self.assertAlmostEqual(by_id["bias.constant"]["numbers"]["centre_ratio"]["est"], 0.7, places=6)
        by_id, _ = self.check(spec(None, {"constant": "implicit"}), cells(1.3))
        self.assertIn("variance not matched", by_id["match_level"]["detail"])
        self.assertNotIn("as matched", by_id["match_level"]["detail"])

    def test_constant_path_variable_blocks_the_term_level(self):
        rows = cells(s=lambda r: 5)
        by_id, level = self.check(spec(params=["n", "d", "s"]), rows)
        self.assertEqual((by_id["variance.form"]["status"], level), ("NOT_CHECKED", "E"))
        free = {"independent_of": ["s"]}
        _, level = self.check(spec(free, free, params=["n", "d", "s"]), rows)
        self.assertEqual(level, "TL-candidate")

    def test_declared_independence_is_tested_when_the_variable_varies(self):
        rows = [{**r, "s": s, "var": r["var"] * s ** 0.5, "var_mcse": r["var_mcse"] * s ** 0.5,
                 "mse": r["var"] * s ** 0.5 + r["bias"]} for r in cells(variance=0.2) for s in (1, 2, 4)]
        free = {"independent_of": ["s"]}
        by_id, _ = self.check(spec(free, free, params=["n", "d", "s"]), rows)
        self.assertEqual((by_id["variance.form"]["status"], by_id["variance.exponents"]["status"]), ("FAIL", "FAIL"))
        self.assertEqual(by_id["bias.form"]["status"], "PASS")

    def test_undeclared_dependence_blocks_the_term_level(self):
        for first in ({"exponents": {}}, {"exponents": {"n": -1}}):
            by_id, level = self.check(spec(first), cells())
            self.assertEqual((by_id.get("variance.exponents", {}).get("status"), level), ("NOT_CHECKED", "E"))

    def test_tightness_needs_more_than_the_largest_noisy_ratio(self):
        def tightness(ratio, rel, **env):
            rows = cells(bound=lambda r: r["mse"] / ratio, mse_mcse=lambda r: rel * r["mse"],
                         dm=lambda r: rel * r["bound"])
            checks = self.mod.check_envelope(rows, {"envelope": {**ENV, **env}})
            return {c["id"]: c for c in checks}["envelope.tightness"]["status"]
        self.assertEqual(tightness(0.105, 0.3), "WARN")                # the estimate alone says yes
        self.assertEqual(tightness(0.105, 0.005), "PASS")
        self.assertEqual(tightness(0.05, 0.01), "WARN")
        self.assertEqual(tightness(0.5, 0.01, diff_mcse="dm"), "PASS")
        self.assertEqual(tightness(0.105, 0.01, diff_mcse="dm"), "WARN")   # the error of the RHS counts

    def test_undefined_ratio_is_no_evidence_of_tightness(self):
        by_id = {c["id"]: c for c in self.mod.check_envelope(
            [{"L": 0.0, "m": 1e-3, "R": 0.0}, {"L": 1e-4, "m": 1e-5, "R": 1.0}],
            {"envelope": {"lhs": "L", "lhs_mcse": "m", "rhs": "R"}})}
        self.assertEqual(by_id["envelope.tightness"]["status"], "WARN")
        self.assertEqual(by_id["envelope"]["numbers"]["ratio_undefined"], [0])


class ValidBoundsAreAccepted(Checker):
    def test_a_term_may_be_switched_off(self):
        off = [{**r, "T2": 0.0, "bias": 0.0, "bias_mcse": 0.0, "mse": r["var"], "mse_mcse": r["var_mcse"],
                "bound": 1.2 * r["T1"]} for r in cells() if r["d"] == 1]
        by_id, level = self.check(spec(isolation_ratio=1e6, true_zeros=["bias_mcse"]), cells() + off)
        self.assertEqual(level, "E")
        self.assertEqual(by_id["shares"]["numbers"]["shares"]["variance"]["status"], "PASS")     # alone in 6 cells
        json.dumps(by_id, allow_nan=False)
        by_id, level = self.check(spec(true_zeros=["bias_mcse"]), cells() + off)
        self.assertEqual(level, "TL-candidate", by_id["match_level"]["detail"])
        self.assertIn("30 of 36 cells (a stated value of 0 at 6 cells)", by_id["bias.fit_window"]["detail"])
        off[0] = {**off[0], "bias": 0.01, "bias_mcse": 0.001, "mse": off[0]["mse"] + 0.01}
        by_id, _ = self.check(spec(true_zeros=["bias_mcse"]), cells() + off)
        self.assertEqual([c["cell"] for c in by_id["bias.upper"]["numbers"]["cells"]], [30])
        self.assertEqual(by_id["bias.upper"]["status"], "FAIL")

    def test_upper_term_may_fall_faster_than_its_bound(self):
        by_id, level = self.check(spec({"claim": "upper"}), cells(lambda n, d: 0.8 * (100 / n) ** 0.5))
        self.assertEqual((by_id["variance.form"]["status"], level), ("PASS", "TL-candidate"))
        self.assertEqual(by_id["variance.exponents"]["status"], "NOT_APPLICABLE")
        self.assertEqual(by_id["match_level"]["numbers"]["terms"]["variance"], "upper-bound only")

    def test_growth_below_the_bound_is_no_violation_and_no_match(self):
        for ratio in (lambda n, d: 0.3 * (n / 100) ** 0.2,
                      lambda n, d: 0.3 * math.exp(0.25 * math.log(n / 565.7) ** 2)):      # falls, then rises
            by_id, level = self.check(spec({"claim": "upper"}), cells(ratio))
            self.assertEqual((by_id["variance.upper"]["status"], by_id["variance.form"]["status"], level),
                             ("PASS", "WARN", "E"))

    def test_a_ratio_that_rises_towards_one_is_a_valid_bound(self):
        for rel in (0.01, 0.001):                                      # more replications do not undo the pass
            by_id, level = self.check(spec({"claim": "upper"}), cells(lambda n, d: n / (n + 100), rel=rel))
            self.assertEqual((by_id["variance.form"]["status"], level), ("PASS", "TL-candidate"), rel)

    def test_growth_is_judged_along_the_path(self):
        rows = [{"n": n, "h": h, "T": h ** 4, "m": 0.2 * h ** 3.7, "m_mcse": 0.002 * h ** 3.7}
                for n in (100, 400, 1600) for h in (0.4, 0.2, 0.1, 0.05)]
        term = {"name": "bias", "analytic": "T", "analytic_exact": True, "measured": "m",
                "measured_mcse": "m_mcse", "claim": "upper"}
        for path, want in (({}, "PASS"), ({"decreasing": ["h"]}, "WARN")):
            by_id, _ = self.check({"params": ["n", "h"], "terms": [term], **path}, rows)
            self.assertEqual(by_id["bias.form"]["status"], want, path)

    def test_simulated_right_hand_side_is_compared_with_its_error(self):
        def status(off, keys, **kw):
            rows = cells(bound=lambda r: 1.2 * off * total(r), e=lambda r: 0.01 * r["bound"])
            return self.check(spec(envelope={**ENV, **keys}, **kw), rows)[0]["reconcile.rhs"]["status"]
        self.assertEqual(status(1.001, {"rhs_mcse": "e"}), "PASS")
        self.assertEqual(status(1.2, {"rhs_mcse": "e"}), "FAIL")
        self.assertEqual(status(1.04, {"rhs_mcse": "e"}), "FAIL")      # within 5%, and visible: one number, not two
        self.assertEqual(status(1.03, {"rhs_mcse": "e"}), "WARN")
        self.assertEqual(status(1.001, {}), "FAIL")                    # declared exact: an algebraic identity
        self.assertEqual(status(1.001, {"diff_mcse": "e"}), "NOT_CHECKED")
        self.assertEqual(status(1.001, {"diff_mcse": "e"}, rhs_diff_mcse="e"), "PASS")

    def test_components_are_compared_within_the_declared_tolerance(self):
        def found(off, rel):
            rows = cells(mse=lambda r: off * (r["var"] + r["bias"]), e=lambda r: rel * r["mse"])
            return self.check(spec(lhs_identity=False, lhs_diff_mcse="e"), rows)[0]["reconcile.lhs"]
        near = found(1.01, 0.0005)
        self.assertEqual(near["status"], "PASS")                       # 1% apart, tolerance 5%
        self.assertGreater(len(near["numbers"]["exact_equality_rejected"]), 10)      # the report lists all of them
        far = found(1.15, 0.0005)
        self.assertEqual((far["status"], far["numbers"]["run_again"]), ("FAIL", list(range(30))))
        self.assertEqual(found(1.0, 0.03)["status"], "WARN")

    def test_probability_bound_needs_no_bound_on_the_mean(self):
        # L = 100 with probability 0.02, else 0: P(L > 1) <= 0.05 holds and the mean is 2
        rows = [{"L": 2.0, "m": 0.44, "R": 1.0, "x": 20, "B": 1000}]
        block = {"required_level": "E", "exceedance": {"count": "x", "B": "B", "delta": 0.05}}
        for extra, want in (({"inequality": "probability"}, ("PASS", "E")),
                            ({"inequality": "both", "envelope": {"lhs": "L", "lhs_mcse": "m", "rhs": "R"}},
                             ("WARN", "none")), ({}, ("NOT_CHECKED", "none"))):
            by_id, level = self.check({**block, **extra}, rows)
            self.assertEqual((by_id["match_level"]["status"], level), want, extra)
        by_id, level = self.check({"required_level": "E", "inequality": "probability"}, rows)
        self.assertEqual((by_id["exceedance"]["status"], level), ("NOT_CHECKED", "none"))

    def test_a_probability_bound_with_several_terms_stops_at_the_inequality(self):
        block = {"count": "x", "B": "B", "delta": 0.05}
        rows = cells(x=lambda r: 0, B=lambda r: 2000)
        for kind, mean, quantiles in (("both", "PASS", "reconcile.probability"), ("probability", "NOT_CHECKED", "reconcile.lhs")):
            by_id, level = self.check(spec(inequality=kind, exceedance=block), rows)
            self.assertEqual((by_id["reconcile.lhs"]["status"], by_id[quantiles]["status"], level), (mean, "NOT_CHECKED", "E"))
            self.assertEqual(set(by_id["match_level"]["numbers"]["terms"].values()), {"matched"})
        by_id, level = self.check(spec(exceedance=block), rows)               # the mean is claimed, the probability is extra
        self.assertEqual(level, "TL-candidate")
        self.assertIn("level of the expectation bound", by_id["match_level"]["detail"])

    def test_a_true_bound_is_not_failed_by_the_weights_of_its_cells(self):
        """A bounded loss with a long left tail, (d/n) Bernoulli(0.98): a high estimate has a small estimated error, and
        weights from these errors lift the mean of a true identity above 1 in most runs."""
        rng, failed = random.Random(5), 0
        one = spec({"exponents": {"n": -1, "d": 1}}, rhs_factor=1)
        one["terms"] = one["terms"][:1]
        for _ in range(60):
            rows = []
            for n in range(10, 20):
                for d in range(1, 16):
                    x = sum(rng.random() < .02 for _ in range(300)) / 300                 # the share of zeros
                    v, s = (1 - x) * d / n, math.sqrt(max(x, 1 / 300) * (1 - x) / 299) * d / n
                    rows.append({"n": n, "d": d, "T1": .98 * d / n, "var": v, "var_mcse": s, "mse": v, "mse_mcse": s, "bound": d})
            failed += "all cells together" in self.check(one, rows)[0]["variance.upper"]["detail"]
        self.assertLessEqual(failed, 6)

    def test_a_value_without_monte_carlo_error(self):
        """It is compared as it is, and takes part in the fits: a noiseless run is a recommended isolating device."""
        some = cells(var_mcse=lambda r: 0.0 if r["n"] == 100 else 0.01 * r["var"])
        paired = spec({"analytic_exact": False, "log_ratio_mcse": "e", "analytic_mcse": "var_mcse"},
                      envelope={**ENV, "rhs_mcse": "mse_mcse"}, true_zeros=["e"])
        known = {"true_zeros": ["var_mcse"]}
        for sp, rows in ((spec(fit_min={"n": 200}, **known), some), (spec(**known), some),
                         (spec(**known), cells(var_mcse=lambda r: 1e-17 * r["var"])),           # 0 up to rounding
                         (paired, cells(e=lambda r: 0.0))):
            by_id, level = self.check(sp, rows)
            self.assertEqual((by_id["variance.fit"]["status"], level), ("PASS", "TL-candidate"))
            self.assertEqual("no Monte Carlo error" in by_id["variance.fit"]["detail"], "fit_min" not in sp)
        for factor, broken in ((lambda n, d: 1 - 1 / n, None),                  # below its value, and near it
                               (lambda n, d: 1 + 1e-6, "upper"), (0.8, "constant"), (lambda n, d: d ** -0.2, "form"),
                               (lambda n, d: d ** -0.2, "exponents"), (lambda n, d: 1 - (n == 400) / 5, "fit")):
            by_id, level = self.check(spec(**known), cells(factor, var_mcse=lambda r: 0.0))
            self.assertEqual(level, "E" if broken else "TL-candidate", broken)
            if broken:
                self.assertEqual(by_id[f"variance.{broken}"]["status"], "WARN" if broken == "fit" else "FAIL")
        exact = cells(bound=total, mse_mcse=lambda r: 0.0)                    # equal to the bound, up to rounding
        self.assertEqual(self.check(spec(rhs_factor=1, true_zeros=["mse_mcse"]), exact)[0]["envelope"]["status"], "PASS")

    def test_equal_replicates_do_not_show_that_there_is_no_error(self):
        """T1 (1 + 1000 J) with J ~ Bernoulli(1e-5) lies 1% above T1, and 2000 replicates hold no J = 1 in most cells: each
        of them then gives T1, with a standard deviation of 0. Such a zero is refused, whatever column it stands in."""
        two = spec({"analytic_exact": False, "log_ratio_mcse": "e", "analytic_mcse": "a"}, lhs_identity=False, lhs_diff_mcse="g",
                   rhs_diff_mcse="h", envelope={**ENV, "rhs_mcse": "b"})
        fine = {c: (lambda r: 1e-3 * r["bound"]) for c in "aebgh"}
        self.check(two, cells(**fine))
        for column in ("var_mcse", "bias_mcse", "mse_mcse", *fine):
            for value in (0.0, 1e-20):
                rows = cells(**fine)
                rows[7][column] = value
                self.rejects(two, rows, f"column '{column}' is 0 in cell 7.")
        self.rejects(spec(), cells(var_mcse=lambda r: 0.0), "cells 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 and 20 more.")
        self.rejects(spec(true_zeros=["var"]), cells(), "error columns that the spec names")
        self.assertEqual(self.check(spec(true_zeros=["var_mcse"]), cells())[1], "TL-candidate")

    def test_every_cell_counts_in_the_mean(self):
        """Exact cells below the stated value offset the excess of others."""
        rows = cells(lambda n, d: 0.96 if n == 100 else 1.005, var_mcse=lambda r: 0 if r["n"] == 100 else 0.01 * r["T1"])
        by_id, _ = self.check(spec(true_zeros=["var_mcse"]), rows)                 # the mean ratio is 0.9975
        self.assertEqual(by_id["variance.upper"]["status"], "NOT_APPLICABLE")
        rows = cells(lambda n, d: 1.0 if n == 100 else 1.005, var_mcse=lambda r: 0 if r["n"] == 100 else 0.01 * r["T1"])
        by_id, _ = self.check(spec(true_zeros=["var_mcse"]), rows)
        self.assertIn("all 30 cells together do (mean ratio 1.004, lower limit 1.001)", by_id["variance.upper"]["detail"])

    def pooled(self, draws, runs=200, cells=100, seed=3, **term):
        """In how many of the runs do all cells together show an excess? draws(rng): one cell, {column: value}."""
        term = {"name": "v", "analytic": "T", "measured": "v", "measured_mcse": "v_mcse", **term}
        rng, shown = random.Random(seed), 0
        for _ in range(runs):
            rows = [{"n": n, **draws(rng)} for n in range(1, cells + 1)]
            c = self.mod.check_term_inequality(rows, {"params": ["n"], "terms": [term]}, term, range(cells))
            shown += "cells together do" in c["detail"]
        return shown

    def test_the_bias_of_a_ratio_of_two_estimates_is_no_excess(self):
        """All ratios are 1. With an error of 10% in the stated value the ratio is 1% too large on average, about one
        standard error of the mean of 100 cells. Nominal are 5 of 200 runs, and without the correction it was one in seven."""
        def separate(u, v):
            return lambda rng: {"T": rng.gauss(1, v), "T_mcse": v, "v": rng.gauss(1, u), "v_mcse": u}
        for u, v in ((0.02, 0.1), (0.1, 0.1), (0.1, 0.02)):
            self.assertLessEqual(self.pooled(separate(u, v), analytic_mcse="T_mcse"), 12, (u, v))

        def joint(u, v, corr, mean=1.0):
            def draw(rng):
                a, b = rng.gauss(0, 1), rng.gauss(0, 1)
                return {"T": 1 + v * a, "T_mcse": v, "v": mean * (1 + u * (corr * a + (1 - corr ** 2) ** 0.5 * b)), "v_mcse": u,
                        "e": (u * u + v * v - 2 * corr * u * v) ** 0.5}
            return draw
        for u, v, corr in ((0.05, 0.1, 0.95), (0.1, 0.05, 0.95), (0.05, 0.05, 0.5)):
            for known in ({}, {"analytic_mcse": "T_mcse"}):                 # the error of the stated value by itself
                self.assertLessEqual(self.pooled(joint(u, v, corr), log_ratio_mcse="e", **known), 12, (u, v, corr, known))
        # A true excess is found, more often when that error is given.
        found = [self.pooled(joint(0.06, 0.01, 0.5, 1.02), log_ratio_mcse="e", **known) for known in ({}, {"analytic_mcse": "T_mcse"})]
        self.assertTrue(60 < found[0] < found[1], found)

    def test_a_cell_near_zero_stays_in_the_mean(self):
        """Its logarithm would rule the mean, or not exist. T1 is estimated with an error of 1%."""
        for low in (0, 0.001, 0.01, 0.1):
            for other, cell in ((1.0, lambda n, d: n == 100 and d == 1), (1.01, lambda n, d: n == 100)):
                rows = cells(lambda n, d: low if cell(n, d) else other, var_mcse=lambda r: 0.01 * r["T1"], a=lambda r: 0.01 * r["T1"])
                by_id, _ = self.check(spec({"analytic_exact": False, "analytic_mcse": "a"}, fit_min={"n": 200}), rows)
                self.assertEqual(by_id["variance.upper"]["status"], "PASS", (low, other))
        # The covariance that an error of the log ratio stands for cannot be larger than the two errors allow.
        term = {"name": "v", "analytic": "T", "measured": "v", "measured_mcse": "u", "analytic_mcse": "a", "log_ratio_mcse": "e"}
        near = [{"n": n, "T": 1, "v": 1e-6 if n == 1 else 1, "u": 0.01, "a": 0.01, "e": 0.01} for n in range(1, 31)]
        c = self.mod.check_term_inequality(near, {"params": ["n"], "terms": [term]}, term, range(1, 30))
        self.assertEqual(c["status"], "PASS", c)

    def test_a_cell_measured_as_0_in_a_joint_simulation(self):
        """It has no log ratio, and what stands for the error of one is not read. The difference decides, if the error of
        the stated value is given; it is at most the sum of the two errors."""
        both = {"analytic_exact": False, "analytic_mcse": "a", "log_ratio_mcse": "e"}
        without = {k: v for k, v in both.items() if k != "analytic_mcse"}

        def upper(term, at_zero, low=0.0, low_mcse=0.0, a=0.01, **kw):
            rows = cells(lambda n, d: low if n == 100 else 1.0, var_mcse=lambda r: low_mcse * r["T1"] if r["n"] == 100 else 0.01 * r["T1"],
                         a=lambda r: a * r["T1"], e=lambda r: at_zero if r["n"] == 100 else 0.01, d_mcse=lambda r: 0.01 * r["bound"])
            by_id, level = self.check(spec(term, envelope={**ENV, "diff_mcse": "d_mcse"}, fit_min={"n": 200}, true_zeros=["var_mcse"], **kw), rows)
            return by_id["variance.upper"]["status"], level
        for at_zero in (float("nan"), 0, 0.01, float("inf")):
            self.assertEqual(upper(both, at_zero), ("PASS", "TL-candidate"), at_zero)
            self.assertEqual(upper(without, at_zero)[0], "WARN", at_zero)
        self.assertEqual(upper(both, 0, low=-0.02, low_mcse=0.01)[0], "PASS")          # an unbiased estimate of about 0
        self.assertEqual(upper(both, 0, low=-0.02, low_mcse=0.2, a=0.2)[0], "WARN")    # each error alone would leave room
        # In a cell that has a log ratio its error is read.
        rows = cells(a=lambda r: 0.01 * r["T1"], e=lambda r: 0 if r["n"] == 100 else 0.01, d_mcse=lambda r: 0.01 * r["bound"])
        self.rejects(spec(both, envelope={**ENV, "diff_mcse": "d_mcse"}), rows, "column 'e' is 0 in cells")

    def test_a_stated_value_of_0_in_a_joint_simulation(self):
        """Where both estimates are 0, the event that gives the stated term its value may be one that no replicate has met.
        So the error of the stated value decides there too, and a term that is switched off is declared exact."""
        def upper(error):
            rows = cells(lambda n, d: 0.0 if n == 100 else 1.0, e=lambda r: float("nan") if r["n"] == 100 else 0.01,
                         a=lambda r: (error or 0.0 if r["n"] == 100 else 0.01) * r["T1"])
            for r in rows:
                r["T1"] *= r["n"] > 100
                r.update(mse_mcse=math.hypot(r["var_mcse"], r["bias_mcse"]), bound=1.2 * total(r), d_mcse=0.012 * total(r))
            term = {"analytic_exact": False, "log_ratio_mcse": "e", **({} if error is None else {"analytic_mcse": "a"})}
            by_id, level = self.check(spec(term, envelope={**ENV, "diff_mcse": "d_mcse"}, fit_min={"n": 200},
                                           true_zeros=["var_mcse"] + ["a"] * (error == 0)), rows)
            return by_id["variance.upper"]["status"], level
        self.assertEqual([upper(error) for error in (None, 0.01, 0.0)], [("WARN", "E"), ("WARN", "E"), ("PASS", "TL-candidate")])

    def test_signed_path_variables(self):
        """The variance of a sum of two correlated estimates is (1 + 1 + 2 rho)/n. Its positive summands do not depend on
        rho, and rho = 0 and rho < 0 have no logarithm."""
        def table(ratio=lambda n, rho: 1.0, rel=1e-3):
            rng = random.Random(4)
            return [{"n": n, "rho": rho, "T1": 1 / n, "R": 1.2 / n, "v": ratio(n, rho) / n * (1 + rng.gauss(0, rel)), "v_mcse": rel / n}
                    for n in (10, 20, 40, 80, 160) for rho in (-1, -0.5, 0, 0.5, 1)]

        def one(**kw):
            term = {"name": "v", "analytic": "T1", "analytic_exact": True, "measured": "v", "measured_mcse": "v_mcse",
                    "isolated_by": "component", "exponents": {"n": -1}, "independent_of": ["rho"], **kw}
            return {"params": ["n", "rho"], "signed": ["rho"], "lhs_identity": True, "terms": [term], "rhs_factor": 1.2,
                    "envelope": {"lhs": "v", "lhs_mcse": "v_mcse", "rhs": "R"}}
        level = self.check(one(), table(lambda n, rho: 0.998))[1]
        self.assertEqual(level, "TL-candidate")
        by_id, level = self.check(one(), table(lambda n, rho: 0.8 + 0.1 * rho))
        self.assertEqual((by_id["v.form"]["status"], by_id["v.exponents"]["status"], level), ("FAIL", "FAIL", "E"))
        self.assertEqual(by_id["v.form"]["numbers"]["run_again"], list(range(25)))
        slope = by_id["v.exponents"]["numbers"]["exponents"]["rho"]["est"]             # from one end of the grid to the other
        self.assertAlmostEqual(slope, math.log(0.9 / 0.7), places=2)
        # An upper term: rho has no direction, and the path of n is followed at each rho.
        by_id, level = self.check(one(claim="upper"), table(lambda n, rho: 0.6 + 0.3 * rho))
        self.assertEqual((by_id["v.form"]["status"], level), ("PASS", "TL-candidate"))
        self.assertIn("rho has no direction of growth", by_id["v.form"]["detail"])
        by_id, _ = self.check(one(claim="upper"), table(lambda n, rho: 0.4 * (n / 10) ** (0.3 if rho == -0.5 else 0)))
        self.assertIn("rho=-0.5", by_id["v.form"]["detail"])
        alone = {**one(claim="upper", exponents={}), "params": ["rho"]}                # no other path: nothing to say
        by_id, level = self.check(alone, [r for r in table(lambda n, rho: 0.6 + 0.3 * rho) if r["n"] == 40])
        self.assertEqual((by_id["v.form"]["status"], level), ("NOT_APPLICABLE", "TL-candidate"))
        self.rejects({**one(), "signed": []}, table(), "is listed in signed")
        self.rejects({**one(), "decreasing": ["rho"]}, table(), "has no direction")
        self.rejects(one(exponents={"n": -1, "rho": 0}, independent_of=[]), table(), "has no power")

    def test_jointly_simulated_term_uses_the_error_of_the_log_ratio(self):
        rows = cells(e=lambda r: 0.05, d_mcse=lambda r: 0.01 * r["bound"])
        first = {"log_ratio_mcse": "e", "analytic_exact": False}
        by_id, _ = self.check(spec(first, envelope={**ENV, "diff_mcse": "d_mcse"}), rows)
        self.assertEqual(by_id["variance.analytic"]["status"], "PASS")
        half = math.log(by_id["variance.constant"]["numbers"]["centre_ratio"]["hi"])
        self.assertAlmostEqual(half, 0.05 / math.sqrt(30) * 2.0518, places=4)      # t(0.975, 27)
        self.rejects(spec(first), rows, "right-hand side random")


class DeclarationsAreRead(Checker):
    def test_the_documented_example_is_a_valid_specification(self):
        text = self.mod.__doc__[self.mod.__doc__.index('{\n  "csv"'):]
        example = json.loads(re.sub(r"#.*", "", text[:text.rindex("}") + 1]))
        extra = {k: lambda r: 0.01 * r["bound"] for k in ("bound_mcse", "rd_mcse")}
        self.mod.validate(example, cells(**extra, exc=lambda r: 0, B=lambda r: 400))

    def test_a_term_of_a_bound_is_not_negative(self):
        self.rejects(spec(), [{**r, "T1": -r["T1"]} for r in cells()], "must be non-negative")

    def test_an_error_is_not_negative(self):
        self.rejects(spec(), cells(var_mcse=lambda r: -0.01), "must be non-negative")

    def test_malformed_declarations_are_rejected(self):
        for sp, word in ((spec({"analytic_exact": "false"}), "JSON boolean"),
                         (spec({"exponnets": {"n": -3}}), "exponnets"),
                         (spec(min_tightnes=0.5), "min_tightnes"),
                         (spec(exceedance={"count": "n", "B": "n", "delta": 0.05, "deltas": 1}), "deltas"),
                         (spec({"analytic_mcse": "var_mcse"}), "contradicts"),
                         (spec({"independent_of": ["d"]}), "declared twice"),
                         (spec({"independent_of": ["q"]}), "independent_of"),
                         (spec({"exponents": {"n": -1}, "form_only": {"d": ""}}), "form_only"),
                         (spec(decreasing="n"), "decreasing"), (spec(inequality="mean"), "inequality"),
                         (spec(lhs_diff_mcse="mse_mcse"), "not both"),
                         (spec(envelope={"lhs": "mse", "rhs": "bound"}), "lhs_mcse"),
                         (spec(envelope={"lhs": "mse", "lhs_mcse": "mse_mcse", "rhs": "bound", "rhs_mcse": None}),
                          "rhs_mcse must be the name of a column"),
                         (spec({"measured": ["var"]}), "measured must be the name of a column"),
                         (spec({"name": 1}), "term names"), (spec(exceedance={}), "exceedance lacks"),
                         (spec(tolerances=0.1), "tolerances must be a JSON object"),
                         (spec(fit_min={"n": "400"}), "must be a finite number")):
            self.rejects(sp, cells(), word)
        self.check(spec(_note="a comment is no declaration"), cells())

    def test_exponent_message_claims_the_band_and_nothing_else(self):
        by_id, _ = self.check(spec({"exponents": {"n": -0.91, "d": 1}}), cells())
        got = by_id["variance.exponents"]
        self.assertEqual(got["status"], "PASS")
        self.assertGreater(got["numbers"]["exponents"]["n"]["claimed"], got["numbers"]["exponents"]["n"]["hi"])
        self.assertIn("inside its tolerance band", got["detail"])


if __name__ == "__main__":
    unittest.main()
