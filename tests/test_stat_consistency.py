"""
Stdlib unittest for stat_consistency.py. No external dependencies.

Run from repo root:
    python -m unittest tests.test_stat_consistency

Verifies the deterministic GRIM/GRIMMER/statcheck core: p-values recomputed
from test statistics match known critical values, GRIM flags impossible means
for integer-item scales, and statcheck flags reported-p mismatches (escalating
to a decision error when the recomputed p crosses alpha).
"""

from __future__ import annotations

import contextlib
import io
import itertools
import json
import math
import random
import statistics
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "stat-shared-references" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import stat_consistency as sc  # noqa: E402


class TestPValues(unittest.TestCase):
    def test_z_critical(self):
        self.assertAlmostEqual(sc.p_from_z(1.96), 0.05, delta=2e-3)

    def test_t_critical(self):
        self.assertAlmostEqual(sc.p_from_t(2.228, 10), 0.05, delta=2e-3)

    def test_chi2_critical(self):
        self.assertAlmostEqual(sc.p_from_chi2(3.841, 1), 0.05, delta=2e-3)

    def test_F_critical(self):
        self.assertAlmostEqual(sc.p_from_F(4.965, 1, 10), 0.05, delta=2e-3)

    def test_r_critical(self):
        self.assertAlmostEqual(sc.p_from_r(0.5, 20), 0.02458, delta=2e-3)

    def test_t_df28(self):
        self.assertAlmostEqual(sc.p_from_t(2.05, 28), 0.04976, delta=2e-3)

    def test_the_far_tail_keeps_its_relative_accuracy(self):
        # With 2 degrees of freedom the chi-square tail is exp(-x/2); with 2 and 2 the F tail is 1 / (1 + f).
        for x in (0.5, 3.0, 40.0, 100.0, 1300.0):
            self.assertAlmostEqual(sc.p_from_chi2(x, 2) / math.exp(-x / 2), 1, delta=1e-9)
        for f in (0.5, 9.0, 1e9):
            self.assertAlmostEqual(sc.p_from_F(f, 2, 2) * (1 + f), 1, delta=1e-9)

    def test_many_degrees_of_freedom(self):
        # The reference values come from 40-digit arithmetic.
        self.assertAlmostEqual(sc.p_from_t(1.7, 1e6) / 0.0891312364903488, 1, delta=1e-6)
        self.assertAlmostEqual(sc.p_from_chi2(1.003e6, 1e6) / 0.0170167729332663, 1, delta=1e-6)
        self.assertAlmostEqual(sc.p_from_t(1.96, 1e8) / sc.p_from_z(1.96), 1, delta=1e-6)

    def test_correlations_at_the_end_of_their_range(self):
        self.assertEqual(sc.p_from_r(1.0, 100), 0.0)
        self.assertTrue(math.isnan(sc.p_from_r(1.01, 100)))


class TestGRIM(unittest.TestCase):
    def test_possible_mean(self):
        self.assertTrue(sc.grim(1.80, 10, 2)["consistent"])

    def test_impossible_mean(self):
        self.assertFalse(sc.grim(1.83, 10, 2)["consistent"])

    def test_impossible_mean_n28(self):
        self.assertFalse(sc.grim(5.19, 28, 2)["consistent"])

    def test_possible_mean_n28(self):
        self.assertTrue(sc.grim(5.18, 28, 2)["consistent"])


    def test_a_mean_exactly_between_two_printed_ones(self):
        # 800001 / 8 = 100000.125 is printed as 100000.12 or 100000.13.
        for mean in ("100000.12", "100000.13"):
            self.assertTrue(sc.grim(sc.Printed(mean), 8, 2)["consistent"], mean)


class TestGRIMMER(unittest.TestCase):
    def test_plausible_sd_not_flagged(self):
        self.assertTrue(sc.grimmer(3.0, 1.0, 20, 1)["consistent"])

    def test_every_total_that_rounds_to_the_mean_is_tried(self):
        # 8 of 107 positive: 107 * 0.07 = 7.49, and the nearest total, 7, gives an SD of 0.25.
        self.assertTrue(sc.grimmer(0.07, 0.26, 107, 2)["consistent"])
        self.assertTrue(sc.grimmer(0.07, 0.25, 107, 2)["consistent"])
        self.assertFalse(sc.grimmer(0.07, 0.29, 107, 2)["consistent"])

    def test_no_real_sample_is_flagged(self):
        for n, items, decimals in itertools.product((2, 5, 9), (1, 2, 3), (1, 2)):
            for sums in itertools.combinations_with_replacement(range(2 * items + 1), n):
                scores = [s / items for s in sums]
                mean, sd = round(statistics.fmean(scores), decimals), round(statistics.stdev(scores), decimals)
                self.assertTrue(sc.grimmer(mean, sd, n, decimals, items)["consistent"], (mean, sd, n, items))

    def test_exactly_the_attainable_pairs_pass(self):
        """All printed pairs with mean 0 to 1 and an SD up to 2, against every sample of integers that can give them.

        A deviation from the mean is at most SD * sqrt((n-1)^2 / n), so scores from -6 to 7 are enough here."""
        for n, items in ((2, 1), (2, 2), (3, 1), (3, 2), (4, 1), (5, 1)):
            reach = math.ceil(2.05 * (n - 1) / math.sqrt(n)) + 1
            seen = set()
            for sums in itertools.combinations_with_replacement(range(-reach * items, (reach + 1) * items + 1), n):
                total, squares = sum(sums), sum(s * s for s in sums)
                mean = Fraction(total, n * items)
                if not 0 <= mean <= 1:
                    continue
                var = Fraction(n * squares - total * total, n * (n - 1) * items * items)
                sds = [k for k in range(21) if max(Fraction(2 * k - 1, 20), 0) ** 2 <= var <= Fraction(2 * k + 1, 20) ** 2]
                seen.update((m, k) for m in range(11) if abs(mean - Fraction(m, 10)) <= Fraction(1, 20) for k in sds)
            for m, k in itertools.product(range(11), range(21)):
                r = sc.grimmer(m / 10, k / 10, n, 1, items)["consistent"]
                self.assertEqual(r is True, (m, k) in seen, (m / 10, k / 10, n, items))

    def test_sum_and_sum_of_squares_must_fit_each_other(self):
        # Two persons, scores in halves with mean 1: the SD is k / sqrt(2) for a whole k, never 0.50.
        self.assertFalse(sc.grimmer(1.00, 0.50, 2, 2, items=2)["consistent"])
        self.assertTrue(sc.grimmer(1.00, 0.71, 2, 2, items=2)["consistent"])

    def test_sd_with_other_decimals_than_the_mean(self):
        # 1, 2, 3, 3, 3: mean 2.40, SD 0.894.
        self.assertFalse(sc.grimmer(2.40, sc.Printed("0.90"), 5, 2)["consistent"])
        self.assertTrue(sc.grimmer(2.40, sc.Printed("0.9"), 5, 2)["consistent"])
        self.assertTrue(sc.grimmer(2.40, 0.9, 5, 2, sd_decimals=1)["consistent"])

    def test_large_samples_stay_exact(self):
        self.assertTrue(sc.grimmer(50.0, 0.0, 10 ** 6, 1)["consistent"])
        self.assertTrue(sc.grimmer(3.27, 1.14, 10 ** 6, 2)["consistent"])


class TestStatcheck(unittest.TestCase):
    def test_inconsistent_reported_p(self):
        r = sc.statcheck("t", 2.05, 28, 0.04, p_op="=", tail="two")
        self.assertFalse(r["consistent"])

    def test_consistent_reported_p(self):
        r = sc.statcheck("t", 2.05, 28, 0.05, p_op="=", tail="two")
        self.assertTrue(r["consistent"])

    def test_decision_error_is_block(self):
        r = sc.statcheck("t", 1.50, 28, 0.02, p_op="=", tail="two")
        self.assertFalse(r["consistent"])
        self.assertEqual(r["severity"], "block")

    def test_case_insensitive_stat_name(self):
        # 'F' and 'f' must both resolve.
        r = sc.statcheck("F", 4.965, 1, 0.05, df2=10, p_op="=", tail="two")
        self.assertTrue(r["consistent"])

    def test_a_one_sided_value_is_not_a_two_sided_one(self):
        two, one, silent = (sc.statcheck("z", 1.80, 0, 0.036, tail=tail) for tail in ("two", "one", None))
        self.assertEqual((two["severity"], two["decision_error"]), ("block", True))
        self.assertTrue(one["consistent"])
        self.assertEqual((silent["consistent"], silent["severity"]), (False, "warn"))
        for r in (two, silent):
            self.assertIn("one-sided", r["detail"])

    def test_a_one_sided_test_may_point_the_other_way(self):
        self.assertTrue(sc.statcheck("t", -1.80, 40, 0.96, tail="one")["consistent"])
        self.assertFalse(sc.statcheck("t", -1.80, 40, 0.96, tail="two")["consistent"])

    def test_the_shown_interval_belongs_to_the_verdict(self):
        for p, side in ((0.964, "lower"), (0.036, "upper")):
            r = sc.statcheck("z", 1.8, 0, p, tail="one")
            lo, hi = r["recomputed_p_range"]
            self.assertTrue(r["consistent"] and lo <= p <= hi and r["alternative"] == side, r)
            other = "upper" if side == "lower" else "lower"
            self.assertEqual(r["other_alternative_p_range"],
                             sc.statcheck("z", 1.8, 0, p, tail=other)["recomputed_p_range"])

    def test_a_named_direction_is_enforced(self):
        self.assertTrue(sc.statcheck("z", 1.80, 0, 0.036, tail="upper")["consistent"])
        self.assertTrue(sc.statcheck("z", -1.80, 0, 0.036, tail="lower")["consistent"])
        r = sc.statcheck("z", 1.80, 0, 0.036, tail="lower")
        self.assertEqual((r["consistent"], r["severity"]), (False, "block"))
        self.assertIn("other direction", r["detail"])
        self.assertTrue(sc.check_est_se_p(0.36, 0.20, 0.036, tail="upper", p_decimals=3)["consistent"])

    def test_no_fixed_tolerance_on_small_p_values(self):
        for p, ok in (("9e-10", False), ("1.0e-15", False), ("1e-15", True), ("1.2e-15", True)):
            r = sc.statcheck("z", sc.Printed("8.00"), 0, sc.Printed(p), tail="two")
            self.assertEqual(r["consistent"], ok, p)
            self.assertGreater(r["recomputed_p_range"][0], 0)
            self.assertAlmostEqual(r["computed_two_tailed"], 1.24419e-15, delta=1e-20)
        self.assertFalse(sc.check_est_se_p(8, 1, 9e-10, tail="two")["consistent"])

    def test_bounds_in_the_far_chi_square_tail(self):
        # exp(-50) = 1.93e-22
        for op, p, ok in (("<", "1e-25", False), (">", "1e-23", True), ("<", "1e-21", True), (">", "1e-21", False)):
            r = sc.statcheck("chi2", sc.Printed("100.00"), 2, sc.Printed(p), p_op=op)
            self.assertEqual(r["consistent"], ok, (op, p))

    def test_a_correlation_that_rounds_to_one(self):
        r = sc.statcheck("r", sc.Printed("1.00"), 100, 0.900)
        self.assertEqual((r["consistent"], r["severity"]), (False, "block"))
        self.assertTrue(sc.statcheck("r", sc.Printed("1.00"), 100, 0.001, p_op="<")["consistent"])

    def test_impossible_statistics_are_flagged_and_missing_information_is_not_a_pass(self):
        for stat, value in (("r", "1.20"), ("chi2", "-3.0"), ("F", "-1.0")):
            r = sc.statcheck(stat, sc.Printed(value), 10, 0.5, df2=10)
            self.assertEqual((r["consistent"], r["severity"]), (False, "block"), stat)
        self.assertIsNone(sc.statcheck("t", 2.0, 0, 0.5)["consistent"])
        self.assertIsNone(sc.check_est_se_p(1.0, 0.0, 0.5)["consistent"])

    def test_the_statistic_is_rounded_too(self):
        # z = 2.0 stands for 1.95 to 2.05, so the p-value is 0.040 to 0.051; z = 2.00 is sharper.
        self.assertTrue(sc.statcheck("z", sc.Printed("2.0"), 0, 0.042, tail="two")["consistent"])
        self.assertFalse(sc.statcheck("z", sc.Printed("2.00"), 0, 0.042, tail="two")["consistent"])
        self.assertTrue(sc.statcheck("F", 5.0, 1, 0.048, df2=10)["consistent"])

    def test_a_bound_on_p_has_no_rounding(self):
        # z = 1.94 has p = 0.052, which is not below .05.
        r = sc.statcheck("z", 1.94, 0, 0.05, p_op="<", tail="two")
        self.assertEqual((r["consistent"], r["severity"]), (False, "block"))
        self.assertTrue(sc.statcheck("z", 1.97, 0, 0.05, p_op="<", tail="two")["consistent"])
        self.assertFalse(sc.check_est_se_p(0.0194, 0.0100, 0.05, None, 4, 4, p_op="<")["consistent"])

    def test_p_values_adjusted_for_several_tests(self):
        raw = sc.p_from_z(2.5)
        self.assertFalse(sc.statcheck("z", 2.50, 0, round(3 * raw, 3))["consistent"])
        for method, p in (("bonferroni", 3 * raw), ("sidak", 1 - (1 - raw) ** 3)):
            self.assertTrue(sc.statcheck("z", 2.50, 0, round(p, 3), adjust=method, m=3)["consistent"], method)
        # A stepwise value is only bounded without its family: inside the range means not conclusive.
        for p, ok in ((raw, None), (2 * raw, None), (3 * raw, None), (5 * raw, False), (raw / 2, False)):
            r = sc.statcheck("z", 2.50, 0, round(p, 4), adjust="stepwise", m=3)
            self.assertEqual(r["consistent"], ok, p)
        self.assertTrue(sc.check_est_se_p(0.50, 0.20, 0.037, None, 2, 2, adjust="bonferroni", m=3)["consistent"])

    def test_holm_and_benjamini_hochberg_lie_in_the_stepwise_range(self):
        zs = [3.1, 2.7, 2.4, 2.1, 1.3]
        raw = [sc.p_from_z(z) for z in zs]
        m, holm, bh = len(raw), [], [0.0] * len(raw)
        for i, p in enumerate(raw):
            holm.append(min(1.0, max((m - i) * p, holm[-1] if holm else 0.0)))
        for i in range(m - 1, -1, -1):
            bh[i] = min(1.0, m / (i + 1) * raw[i], bh[i + 1] if i + 1 < m else 1.0)
        for z, *adjusted in zip(zs, holm, bh):
            for p in adjusted:
                self.assertIsNone(sc.statcheck("z", z, 0, round(p, 3), adjust="stepwise", m=m)["consistent"], (z, p))
        for method, expected in (("holm", holm), ("bh", bh)):
            for a, b in zip(sc.adjust_family(raw, method), expected):
                self.assertAlmostEqual(a, b, places=12)

    def test_a_wrong_option_is_refused(self):
        for options in ({"tail": "left"}, {"adjust": "holm", "m": 3}, {"adjust": "bonferroni"},
                        {"adjust": "bonferroni", "m": 2.5}, {"adjust": "none", "m": 3}):
            with self.assertRaises(ValueError):
                sc.statcheck("z", 2.5, 0, 0.01, **options)

    def test_very_small_p_values_keep_their_decimals(self):
        self.assertFalse(sc.statcheck("z", 3.0, 0, 1e-05)["consistent"])
        self.assertTrue(sc.statcheck("z", 4.42, 0, 1e-05)["consistent"])


class TestBatch(unittest.TestCase):
    def test_gate_blocks_on_grim_failure(self):
        spec = {
            "means": [{"id": "T.mean", "mean": 1.83, "n": 10, "decimals": 2}],
            "stats": [],
        }
        out = sc.run_batch(spec)
        self.assertEqual(out["gate"], "BLOCK")
        self.assertEqual(out["summary"]["block"], 1)


    def _gate(self, **sections) -> tuple[str, list, list]:
        out = sc.run_batch(sections)
        return out["gate"], [f["id"] for f in out["findings"]], out["not_conclusive"]

    def test_an_unsettled_entry_is_not_a_pass(self):
        P = sc.Printed
        r = {"stat": "r", "value": P("1.00"), "df1": 100, "p": P("0.900")}
        self.assertEqual(self._gate(stats=[r])[0], "BLOCK")
        self.assertEqual(self._gate(stats=[dict(r, df1=2)])[0], "REVIEW")
        self.assertEqual(self._gate(means=[{"mean": P("1.00"), "sd": P("0.50"), "n": 1}])[0], "REVIEW")
        self.assertEqual(self._gate()[0], "REVIEW")

    def test_a_stepwise_family_is_recomputed_as_a_whole(self):
        P = sc.Printed
        rows = [{"id": "a", "stat": "z", "value": P("3.000"), "p": P("0.0027"), "adjust": "holm", "family": "f"},
                {"id": "b", "stat": "z", "value": P("2.000"), "p": P("0.0910"), "adjust": "holm", "family": "f"}]
        gate, flagged, _ = self._gate(stats=rows)
        self.assertEqual((gate, flagged), ("BLOCK", ["a", "b"]))           # .0910 for .0455 is a decision error
        for row, p in zip(rows, ("0.0054", "0.0455")):
            row["p"] = P(p)
        self.assertEqual(self._gate(stats=rows)[0], "PASS")
        # One of its tests alone, or two of three: a bound and no more.
        for part in ([dict(rows[0], m=2)], [dict(x, m=3) for x in rows]):
            gate, flagged, open_ = self._gate(stats=part)
            self.assertEqual((gate, flagged, len(open_)), ("REVIEW", [], len(part)))
        self.assertEqual(self._gate(stats=[dict(rows[0], m=2, p=P("0.0600"))])[0], "BLOCK")
        with self.assertRaises(ValueError):
            self._gate(stats=[dict(rows[0], m=1), dict(rows[1], m=1)])

    def test_adjusted_p_values_of_estimates_and_of_every_method(self):
        zs = (3.10, 2.70, 2.40, 2.10, 1.30)
        raw = [sc.p_from_z(z) for z in zs]
        m, c = len(raw), sum(1 / k for k in range(1, 6))
        hochberg = [min((m - j) * raw[j] for j in range(i, m)) for i in range(m)]
        by = [min(1.0, min(m * c * raw[j] / (j + 1) for j in range(i, m))) for i in range(m)]
        for method, expected in (("hochberg", hochberg), ("by", by)):
            rows = [{"id": str(z), "est": sc.Printed(f"{z:.4f}"), "se": sc.Printed("1.0000"),
                     "p": sc.Printed(f"{p:.4f}"), "adjust": method, "family": 1} for z, p in zip(zs, expected)]
            self.assertEqual(self._gate(est_se_p=rows)[0], "PASS", method)
            rows[2]["p"] = sc.Printed("0.0164")                             # the raw value
            self.assertEqual(self._gate(est_se_p=rows)[1], ["2.4"], method)

    def test_monte_carlo_pairs_need_a_whole_number_of_events(self):
        def block(R, *pairs, **more):
            return self._gate(mcse_blocks=[{"entries": [{"p": sc.Printed(p), "se": sc.Printed(s)} for p, s in pairs],
                                            "same_experiment": True, "se_method": "wald_binomial",
                                            **({"R": R} if R else {}), **more}])
        self.assertEqual(block(100, (".505", ".050"))[:2], ("WARN", ["mcse_block:0"]))
        self.assertEqual(block(100, (".500", ".001"))[:2], ("WARN", ["mcse_block:0"]))
        self.assertEqual(block(100, (".500", ".050"), (".000", ".000"))[0], "PASS")
        self.assertEqual(block(100, (".000", ".010"))[:2], ("WARN", ["mcse_block:0"]))
        self.assertEqual(block(100)[0], "REVIEW")
        half = (".500", ".050")
        # 100 and 102 replications explain three entries each: nobody is accused.
        gate, flagged, open_ = block(None, half, half, (".430", ".050"), (".461", ".049"))
        self.assertEqual((gate, flagged), ("REVIEW", []))
        self.assertIn("2, 3", open_[0]["detail"])
        # An entry that fits neither of them is.
        self.assertEqual(block(None, half, half, (".430", ".050"), (".461", ".049"), (".900", ".050"))[1],
                         ["mcse_block:4"])
        # A pair that fits no replication count is flagged without a majority.
        gate, flagged, open_ = block(None, half, half, (".500", ".020"), (".500", ".020"), (".500", ".300"))
        self.assertEqual((gate, flagged, open_[0]["no_integer_pairs"]), ("WARN", ["mcse_block:4"], ["4"]))
        self.assertEqual(block(None, half, (".500", ".300"), same_experiment=False)[:2], ("REVIEW", []))
        # R lies between 13037 and 17159, where a rate that prints .000 has a SE below .0002 ...
        many = [(".500", ".004"), (".400", ".004"), (".300", ".004"), (".200", ".003")]
        self.assertEqual(block(None, *many, (".000", ".000"))[0], "PASS")
        for pair in ((".000", ".004"), ("1.000", ".004"), (".500", ".000")):
            self.assertEqual(block(None, *many, pair)[:2], ("WARN", ["mcse_block:4"]), pair)
        # ... and no whole number among 15622 to 15628 prints one of these rates.
        fine = [(p, ".004000") for p in (".50001", ".49999", ".50002", ".49998")]
        self.assertEqual(block(None, *fine)[1], [f"mcse_block:{i}" for i in range(4)])

    def test_every_real_table_passes(self):
        for R in (50, 250, 1000, 20000):
            pairs = [(k / R, math.sqrt(k / R * (1 - k / R) / R)) for k in range(R // 2, R + 1, max(1, R // 40))]
            entries = [{"p": sc.Printed(f"{p:.3f}"), "se": sc.Printed(f"{se:.4f}")} for p, se in pairs]
            for given in ({"R": R}, {}):
                gate, flagged, _ = self._gate(mcse_blocks=[{"entries": entries, "same_experiment": True,
                                                           "se_method": "wald_binomial", **given}])
                self.assertEqual((gate, flagged), ("PASS", []), (R, given))

    def test_decimals_are_taken_from_the_printed_number(self):
        P = sc.Printed
        # 0, 0, 1: mean .33 and SD .6
        self.assertEqual(self._gate(means=[{"mean": P("0.33"), "sd": P("0.6"), "n": 3, "decimals": 2}])[0], "PASS")
        self.assertEqual(self._gate(means=[{"mean": P("0.33"), "sd": P("0.60"), "n": 3, "decimals": 2}])[0], "BLOCK")
        self.assertEqual(self._gate(count_pct=[{"count": 37, "total": 120, "pct": P("30.83")}])[0], "PASS")
        self.assertEqual(self._gate(count_pct=[{"count": 37, "total": 120, "pct": P("30.80")}])[0], "WARN")
        self.assertEqual(self._gate(or_coef=[{"coef": P("0.450"), "or": P("1.6")}])[0], "PASS")
        self.assertEqual(self._gate(est_se_p=[{"est": P("0.500"), "se": P("0.250"), "p": P("0.050")}])[0], "WARN")
        self.assertEqual(self._gate(est_se_p=[{"est": P("0.5"), "se": P("0.25"), "p": P("0.050")}])[0], "PASS")

    def test_decimals_of_a_monte_carlo_table(self):
        def flagged(*pairs, **more):
            return self._gate(mcse_blocks=[{"R": 101, "same_experiment": True, "se_method": "wald_binomial", **more, "entries": [
                {"p": sc.Printed(p), "se": sc.Printed(s)} for p, s in pairs]}])[1]
        # 30 and 51 events of 101. The zero of 0.30 or 0.050 was kept, so 0.30 is no 0.300.
        self.assertEqual(flagged(("0.30", "0.045"), ("0.505", "0.050")), [])
        self.assertEqual(flagged(("0.3", "0.045"), ("0.505", "0.050")), [])
        self.assertEqual(flagged(("0.30", "0.046"), ("0.505", "0.050"), p_decimals=3), ["mcse_block:0"])

    def test_decimals_that_a_program_may_have_dropped(self):
        def block(*pairs, **more):
            gate, flagged, open_ = self._gate(mcse_blocks=[{
                "R": 101, "same_experiment": True, "se_method": "wald_binomial", **more,
                "entries": [{"p": sc.Printed(p), "se": sc.Printed(s)} for p, s in pairs]}])
            return gate, flagged, [o["detail"].rpartition("either: ")[2] for o in open_]
        # 31 and 42 events of 101. Without a zero at the end of any number .31 may stand for .310, which is wrong.
        self.assertEqual(block((".31", ".046"), (".416", ".049")), ("REVIEW", [], ["0. Give p_decimals and se_decimals"]))
        self.assertEqual(block((".31", ".046"), (".416", ".049"), p_decimals=3), ("WARN", ["mcse_block:0"], []))
        self.assertEqual(block((".31", ".046"), (".416", ".049"), p_decimals=[2, 3])[0], "PASS")
        self.assertEqual(block((".5", ".05"), (".416", ".049")), ("REVIEW", [], ["0. Give p_decimals and se_decimals"]))
        self.assertEqual(block((".9", ".046"), (".416", ".049")), ("WARN", ["mcse_block:0"], []))
        self.assertEqual(block((".307", ".046"), (".416", ".049")), ("PASS", [], []))

    def test_a_pair_that_no_count_of_a_wide_range_gives(self):
        """four entries leave R between 20,408 and 40,000: one event gives a rate of .000025 or more"""
        def block(p, se, **more):
            rates = [(".50000", ".003"), (".40000", ".003"), (".30000", ".003"), (".35000", ".003"), (p, se)]
            return self._gate(mcse_blocks=[{"same_experiment": True, "se_method": "wald_binomial", **more,
                                            "entries": [{"p": sc.Printed(a), "se": sc.Printed(s)} for a, s in rates]}])[:2]
        for p, se, gate in ((".00001", ".000", "WARN"), (".00000", ".00001", "WARN"), (".00003", ".00003", "PASS"),
                            (".00003", ".00005", "WARN"), (".00000", ".000", "PASS"), ("1.00000", ".000", "PASS")):
            with self.subTest(p=p, se=se):
                self.assertEqual(block(p, se), (gate, ["mcse_block:4"] if gate == "WARN" else []))

    def test_the_search_agrees_with_trying_every_count(self):
        """k events in a long range of counts, compared with going through all of them"""
        rng = random.Random(7)
        for _ in range(60):
            first = rng.randrange(10 ** 4, 10 ** 5)
            counts = range(first, first + rng.randrange(10 ** 4 + 1, 2 * 10 ** 4))
            R, digits = rng.choice(counts), rng.choice((5, 6, 7))
            p = rng.choice((0, 1, 2, 5, 40)) / R
            se = math.sqrt(p * (1 - p) / R) * rng.choice((1, 1, 1.002, 1.3))
            e = {"p": round(p, digits), "se": round(se, digits + 1), "pd": digits, "sd": digits + 1}
            self.assertEqual(sc._fits_one_of(e, counts), any(sc._fits(e, r) for r in counts), (e, counts))

    def test_input_that_no_check_reads_is_named(self):
        P = sc.Printed
        with self.assertRaises(ValueError):
            sc.run_batch({"stat": [{"stat": "z", "value": P("1.80"), "p": P("0.001")}]})
        with self.assertRaises(ValueError):
            sc.run_batch({"stats": [{"stat": "z", "p": P("0.001")}]})
        with self.assertRaisesRegex(ValueError, "T1"):
            sc.run_batch({"stats": [{"id": "T1", "stat": "F", "value": P("4.0"), "df1": 2, "p": P("0.03")}]})
        out = sc.run_batch({"paper": "x", "stats": [{"stat": "z", "value": P("1.96"), "p": P("0.050"), "tial": "two"}]})
        self.assertEqual((out["gate"], out["ignored_fields"]), ("PASS", ["paper", "stats.tial"]))


class TestCommandLine(unittest.TestCase):
    def _run(self, *argv) -> tuple[int, dict]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sc.main(list(argv))
        return code, json.loads(out.getvalue())

    def test_json_keeps_the_printed_decimals(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "in.json"
            for value, flagged in (("2.0", 0), ("2.00", 1)):
                path.write_text('{"stats": [{"stat": "z", "value": %s, "p": 0.042, "tail": "two"}],'
                                ' "means": [{"mean": 0.07, "sd": 0.26, "n": 107, "decimals": 2}]}' % value,
                                encoding="utf-8")
                code, out = self._run("--json", str(path))
                self.assertEqual((code, out["summary"]["total_flagged"]), (flagged, flagged))

    def test_an_unreadable_input_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "in.json"
            for text in (None, "{", "[1]", '{"stat": []}'):
                if text is not None:
                    path.write_text(text, encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(sc.main(["--json", str(path)]), 2, text)

    def test_exit_code_says_whether_something_is_flagged(self):
        self.assertEqual(self._run("--statcheck", "z", "1.80", "--p", "0.036", "--tail", "two")[0], 1)
        self.assertEqual(self._run("--statcheck", "z", "1.80", "--p", "0.036", "--tail", "one")[0], 0)
        self.assertEqual(self._run("--statcheck", "z", "2.50", "--p", "0.037", "--adjust", "bonferroni",
                                   "--m", "3")[0], 0)
        self.assertEqual(self._run("--grim", "1.83", "10", "2")[0], 1)
        self.assertEqual(self._run("--grim", "1.80", "10", "2")[0], 0)

    def test_selftest_passes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sc.main(["--selftest"]), 0)


if __name__ == "__main__":
    unittest.main()
