#!/usr/bin/env python3
"""Deterministic statistical-consistency core for ccf-integrity-auditor.

Ported (conceptually) from ARIS integrity-forensics' deterministic
GRIM/GRIMMER/statcheck core. Pure-Python, zero dependencies, so it runs as a
mechanical pre-pass before the semantic claim-evidence audit.

What it does, and only what it does:

  GRIM      Given a reported mean, sample size, and decimal precision for an
            integer-item scale, decide whether that mean is arithmetically
            achievable at all. (Brown & Heathers, 2017.)

  GRIMMER   Decide whether integer item scores with this n exist that give the reported mean and SD,
            whatever the bounds of the scale. (Anaya, 2016; here by solving for the sum and the sum of
            squares, so the answer is exact for unbounded integer scores.)

  statcheck Recompute the p-value from a reported test statistic + df, over the
            rounding interval of the statistic, and compare against the
            reported p. Flags inconsistencies and, more severely, "decision
            errors" where the recomputed p lands on the other side of alpha
            from what was reported. (Nuijten et al., 2016.)

This tool NEVER repairs anything. It reports arithmetic facts: GRIM, GRIMMER, statcheck
and the rounding-aware arithmetic checks are contradictions given the stated inputs; the
mcse_blocks check is a model-conditional incompatibility (see below). It feeds the
"Numeric consistency findings" section of the skill's output contract.

Usage:
  stat_consistency.py --selftest
  stat_consistency.py --json INPUT.json        # structured batch (see SCHEMA below)
  stat_consistency.py --grim MEAN N DECIMALS [--items K]
  stat_consistency.py --statcheck STAT VALUE df1 [df2] --p REPORTED [--tail two|one|upper|lower]
                      [--adjust bonferroni|sidak|stepwise --m TESTS]

Exit codes: 0 nothing flagged, 1 an inconsistency is flagged (or no command given), 2 usage or input error.
Exit 0 is no pass by itself: read `gate`. PASS means that every entry was checked and none is flagged; REVIEW
means that some entry could not be settled, and `not_conclusive` says which one and why. `ignored_fields` lists
the fields that no check reads (a misspelt one, for instance).

INPUT.json SCHEMA:
  {
    "means":  [{"id": "T1.mean", "mean": 1.83, "n": 10, "decimals": 2, "items": 1,
                "sd": 0.79}],        # sd optional -> also runs GRIMMER; sd_decimals if they differ
    "stats":  [{"id": "t.p1", "stat": "t", "value": 2.05, "df1": 28,
                "p": 0.04, "p_op": "=", "tail": "two"}]
  }
  stat is one of: t, F, chi2, r, z. df2 only for F. r uses df1 = n (sample size). df1 of z is not used.
  Write numbers as the paper prints them (2.50, not 2.5): their decimals set the rounding interval. The
  *_decimals fields are needed only where a number was not copied as printed.
  tail: the side of a t, z or r test. "two" accepts only the two-sided p-value. "upper" and "lower" name the
  alternative of a one-sided test; "one" says that it is one-sided and leaves its direction open, so either
  half is accepted and `alternative` says which one fits. Left out, the two-sided value is expected and a
  one-sided match is a WARN.
  adjust: the reported p is adjusted for several tests, also in est_se_p. "bonferroni" and "sidak" are
  recomputed from m, the number of tests. "holm", "hochberg", "bh" and "by" depend on all p-values of the
  family: give every one of its tests the same "family" name, with m if the paper states it, and they are
  recomputed together. Without the whole family (or with "stepwise", for one of the first three when the paper
  does not say which) only a necessary condition is checked, raw p <= reported p <= the largest value the
  method can give; a value inside that range is reported as not conclusive, never as verified. Each adjusted
  value is compared by itself; that all of them can hold together is not checked.

  Arithmetic and Monte-Carlo-table checks (all rounding-aware; WARN unless noted):
    "count_pct": [{"id": "T1.a", "count": 37, "total": 120, "pct": 30.8, "decimals": 1}]
    "ci_contains": [{"id": "T2.b", "est": 1.2, "lo": 0.8, "hi": 1.5,
                     "est_decimals": 2, "ci_decimals": 2}]
    "or_coef":   [{"id": "T2.c", "coef": 0.45, "or": 1.57, "decimals": 2,
                   "coef_decimals": 2}]
    "est_se_p":  [{"id": "T2.d", "est": 0.45, "se": 0.2, "p": 0.03, "df": 50,
                   "est_decimals": 2, "se_decimals": 2}]    # df omitted -> normal
    "mcse_blocks": [{"id": "T4", "entries": [{"label": "n=200", "p": 0.952, "se": 0.010}],
                     "p_decimals": 3, "se_decimals": 3,
                     "same_experiment": true, "se_method": "wald_binomial",
                     "R": 500}]                                 # R optional
  mcse_blocks: coverage / rejection tables printed as `p (SE)`. MODEL-CONDITIONAL: entries
  are flagged only when the block declares same_experiment=true and se_method="wald_binomial"
  (the paper, caption or code says one R and Wald SE). Without both, the tool only reports the
  compatible R window of the largest cluster and flags nothing. An entry fits R when some whole number of
  events among R gives both printed numbers. With a supplied R every entry is compared with it. Without one,
  R is what a strict majority of at least four informative entries shares (very coarse SE rounding does not
  inform R); when several values of R explain equally many entries, an entry is flagged only if it fits none
  of them, and the rest is not conclusive. A pair that fits no R at all is flagged in any case.
  Without p_decimals and se_decimals an entry has the decimals it is written with. Programs that write JSON drop
  zeros at the end, so in a table without a number like 0.30 each column is also read with the decimals of its
  longest entry: a pair that fits only the first reading is not conclusive until the decimals are given, as one
  number for the column or as a list with one for each entry.
  Do not use for means, Wilson/Jeffreys intervals, bootstrap SEs, or correlated replications.

Classes of finding: GRIM, GRIMMER, statcheck, count_pct, ci_contains, or_coef and est_se_p are
arithmetic contradictions given the stated inputs and rounding. mcse_blocks is a
model-conditional incompatibility. Neither asserts why the numbers disagree.
"""
from __future__ import annotations

import argparse
import bisect
import decimal
import fractions
import json
import math
import re
import sys


class Printed(float):
    """A number that remembers its decimals as printed: 2.50 has two."""

    def __new__(cls, text: str):
        number = super().__new__(cls, text)
        number.text = text
        return number


def _digits(x) -> int:
    """The decimals of a number as it was given."""
    return max(0, -decimal.Decimal(getattr(x, "text", str(x))).as_tuple().exponent)


def _exact(x) -> fractions.Fraction:
    """The printed number itself, without the error of its binary form."""
    return fractions.Fraction(getattr(x, "text", str(x)))


def _half(decimals: int, size: float = 0.0) -> float:
    """Half a unit of the last printed decimal, with room for the floating error of a number of this size."""
    return 0.5 * 10.0 ** (-int(decimals)) * (1 + 1e-9) + 4e-16 * abs(size)


def _shown(x: float) -> float:
    """Six significant digits: a p-value of 1e-15 is not shown as 0."""
    return float(f"{x:.6g}")


# ---------------------------------------------------------------------------
# Special functions (Numerical Recipes style, pure Python)
# ---------------------------------------------------------------------------

def _gammln(x: float) -> float:
    cof = [76.18009172947146, -86.50532032941677, 24.01409824083091,
           -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5]
    y = x
    tmp = x + 5.5
    tmp -= (x + 0.5) * math.log(tmp)
    ser = 1.000000000190015
    for c in cof:
        y += 1.0
        ser += c / y
    return -tmp + math.log(2.5066282746310005 * ser / x)


def _gser(a: float, x: float) -> float:
    if x <= 0:
        return 0.0
    gln = _gammln(a)
    ap = a
    total = 1.0 / a
    delta = total
    for _ in range(2000 + int(10 * math.sqrt(a))):
        ap += 1.0
        delta *= x / ap
        total += delta
        if abs(delta) < abs(total) * 1e-16:
            break
    return total * math.exp(-x + a * math.log(x) - gln)


def _gcf(a: float, x: float) -> float:
    gln = _gammln(a)
    fpmin = 1e-300
    b = x + 1.0 - a
    c = 1.0 / fpmin
    d = 1.0 / b
    h = d
    for i in range(1, 2000 + int(10 * math.sqrt(a))):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < fpmin:
            d = fpmin
        c = b + an / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def gammq(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x). The far tail comes from its own expansion: 1 - P(a, x) would
    be 0 there."""
    if x < 0 or a <= 0:
        raise ValueError("gammq domain")
    return 1.0 - _gser(a, x) if x < a + 1.0 else _gcf(a, x)


def _betacf(a: float, b: float, x: float) -> float:
    fpmin = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, 500 + int(10 * math.sqrt(max(a, b)))):        # the convergence slows down with their root
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return h


def betai(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(_gammln(a + b) - _gammln(a) - _gammln(b)
                  + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


# ---------------------------------------------------------------------------
# p-values from test statistics
# ---------------------------------------------------------------------------

def p_from_z(z: float) -> float:
    """Two-tailed p for a standard-normal z."""
    return math.erfc(abs(z) / math.sqrt(2.0))


def p_from_t(t: float, df: float) -> float:
    """Two-tailed p for Student t."""
    x = df / (df + t * t)
    return betai(df / 2.0, 0.5, x)


def p_from_chi2(chi2: float, df: float) -> float:
    """Upper-tail p for chi-square (inherently one-tailed)."""
    return gammq(df / 2.0, chi2 / 2.0)


def p_from_F(f: float, df1: float, df2: float) -> float:
    """Upper-tail p for F (inherently one-tailed)."""
    x = df2 / (df2 + df1 * f)
    return betai(df2 / 2.0, df1 / 2.0, x)


def p_from_r(r: float, n: float) -> float:
    """Two-tailed p for a Pearson correlation from sample size n."""
    df = n - 2.0
    if df <= 0 or abs(r) > 1.0:
        return float("nan")
    if abs(r) == 1.0:
        return 0.0
    t = r * math.sqrt(df / (1.0 - r * r))
    return p_from_t(t, df)


# ---------------------------------------------------------------------------
# GRIM / GRIMMER
# ---------------------------------------------------------------------------

def grim(mean: float, n: int, decimals: int, items: int = 1) -> dict:
    """Is `mean` reachable as (integer total) / (n*items) at `decimals`? Either way of rounding a half is accepted."""
    N, half = n * items, fractions.Fraction(1, 2 * 10 ** int(decimals))
    if math.ceil((_exact(mean) - half) * N) <= math.floor((_exact(mean) + half) * N):
        return {"consistent": True, "n_eff": N}
    return {"consistent": False, "n_eff": N,
            "detail": f"no integer total over {N} rounds to {mean} at {decimals}dp"}


def _sample_exists(n: int, total: int, squares: int) -> bool:
    """Whether n integers with this sum and this sum of squares exist.

    s^2 and s have the same parity, and the squares are least for the most even split. For five or more
    integers nothing else is needed: one of them can be chosen so that the other four have an odd sum, and
    Cauchy's lemma covers four integers with an odd sum. Four with an even sum lead to a sum of three squares
    (Legendre), three and two to a perfect square.
    """
    if (squares - total) % 2:
        return False
    each, more = divmod(total, n)
    if squares < more * (each + 1) ** 2 + (n - more) * each * each:
        return False
    if n >= 5 or n == 4 and total % 2:
        return True
    if n == 4:
        rest = squares - (total // 2) ** 2
        while rest and rest % 4 == 0:
            rest //= 4
        return rest % 8 != 7
    if n == 3:
        spread = math.isqrt(2 * (3 * squares - total * total)) // 3 + 1
        return any(_sample_exists(2, total - s, squares - s * s)
                   for s in range(total // 3 - spread, total // 3 + spread + 2)
                   if 2 * (squares - s * s) >= (total - s) ** 2)
    gap = 2 * squares - total * total
    return math.isqrt(gap) ** 2 == gap


def grimmer(mean: float, sd: float, n: int, decimals: int, items: int = 1,
            sd_decimals: int | None = None) -> dict:
    """Whether integer item scores of n participants can give this printed mean and sample SD.

    The participants have integer sums s_i over their items and scores s_i / items, so
    n * sum(s_i^2) - total^2 = n (n-1) items^2 SD^2. Every total that rounds to the mean and every sum of
    squares that puts the SD in its rounding interval is tried. The bounds of the scale are not used: a pair
    that passes may still need scores outside it.
    """
    N = n * items
    if n < 2:
        return {"consistent": None, "note": "n < 2: a sample SD is not defined"}
    if sd_decimals is None:
        sd_decimals = _digits(sd) if isinstance(sd, (Printed, int)) else decimals
    half, half_sd = (fractions.Fraction(1, 2 * 10 ** int(d)) for d in (decimals, sd_decimals))
    first, last = math.ceil((_exact(mean) - half) * N), math.floor((_exact(mean) + half) * N)
    if first > last:
        return {"consistent": None, "n_eff": N, "note": "no total rounds to this mean, which GRIM reports"}
    scale = n * (n - 1) * items * items
    lo = math.ceil(scale * max(_exact(sd) - half_sd, 0) ** 2)
    hi = math.floor(scale * (_exact(sd) + half_sd) ** 2)
    for total in range(first, min(last, first + n - 1) + 1):      # a shift of all scores by 1 changes nothing
        low, high = -(-(lo + total * total) // n), (hi + total * total) // n
        if n >= 5:                                      # the largest one with the right parity decides
            low = max(low, high - 1)
        if any(_sample_exists(n, total, squares) for squares in range(low, high + 1)):
            return {"consistent": True, "n_eff": N}
    return {"consistent": False, "n_eff": N,
            "detail": f"no integer total and sum of squares give mean={mean}, sd={sd} for n={n}"
                      + (f" with {items} items" if items > 1 else "")}


# ---------------------------------------------------------------------------
# statcheck
# ---------------------------------------------------------------------------

_ACCURACY = 1e-6        # the relative error of the recomputed p-values, with a margin
_TWO_TAILED = {"t", "r", "z"}
TAILS = ("two", "one", "upper", "lower")
ADJUSTMENTS = ("bonferroni", "sidak", "stepwise")
FAMILY_ADJUSTMENTS = ("holm", "hochberg", "bh", "by")


def _adjusted(p: float, method: str | None, m: int | None) -> tuple[float, float]:
    """The range of the adjusted value of a raw p in a family of m tests: one value for Bonferroni and Sidak, what
    the other tests of the family can make of it for the stepwise methods."""
    if method is None:
        return p, p
    if method not in ADJUSTMENTS + FAMILY_ADJUSTMENTS:
        raise ValueError(f"unknown adjust {method!r}; use one of {', '.join(ADJUSTMENTS + FAMILY_ADJUSTMENTS)}")
    if m is None or int(m) != m or m < 1:
        raise ValueError(f"adjust={method} needs m, the number of tests in the family")
    if method == "sidak":
        q = 1.0 if p >= 1.0 else -math.expm1(m * math.log1p(-p))
        return q, q
    top = min(1.0, m * p * (sum(1.0 / k for k in range(1, int(m) + 1)) if method == "by" else 1.0))
    return (top if method == "bonferroni" else p), top


def adjust_family(ps: list[float], method: str) -> list[float]:
    """The adjusted p-values of a whole family, in the given order. Each grows with every raw p-value, so the ends
    of the rounding intervals of the raw values give the ends of the adjusted ones."""
    m, order = len(ps), sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [1.0] * m, 0.0
    if method == "holm":
        for k, i in enumerate(order):
            run = max(run, (m - k) * ps[i])
            out[i] = min(1.0, run)
        return out
    c = sum(1.0 / k for k in range(1, m + 1)) if method == "by" else 1.0
    run = 1.0
    for k in range(m - 1, -1, -1):
        factor = m - k if method == "hochberg" else m * c / (k + 1)
        out[order[k]] = run = min(run, factor * ps[order[k]])
    return out


def _tails(p_two, lo: float, hi: float) -> dict:
    """The p-value intervals over [lo, hi] for a statistic with a symmetric null distribution: two-sided, and for
    each one-sided alternative. `p_two` is the two-sided p-value as a function of the size of the statistic."""
    def above(v):                                   # P(T >= v), which falls in v
        return p_two(v) / 2 if v >= 0 else 1 - p_two(v) / 2
    least = 0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
    return {"two": (p_two(max(abs(lo), abs(hi))), p_two(least)),
            "upper": (above(hi), above(lo)), "lower": (above(-lo), above(-hi))}


def _judge(tails: dict, p: float, p_op: str, half: float, alpha: float, tail: str | None,
           verified: bool = True) -> dict:
    """Compare a reported p with the recomputed intervals. `tails` has the key "two" alone for a test with a single
    tail (chi-square, F), where `tail` has no meaning. `verified` is False when the intervals are only bounds: a
    value inside them is then not conclusive."""
    if tail not in (None,) + TAILS:
        raise ValueError(f"unknown tail {tail!r}; use one of {', '.join(TAILS)}")

    def fits(interval) -> bool:
        lo, hi = interval                           # "p < .05" is a bound, not a rounded value: no tolerance
        return {"=": lo * (1 - _ACCURACY) <= p + half and p - half <= hi * (1 + _ACCURACY),
                "<": lo < p, ">": hi > p}[p_op]

    sided = "upper" in tails
    asked = ["two"] if not sided or tail in (None, "two") else [tail] if tail != "one" else ["upper", "lower"]
    ranges = [tails[k] for k in asked]
    shown = next((r for r in ranges if fits(r)), min(ranges, key=lambda r: min(abs(r[0] - p), abs(r[1] - p))))
    out = {"consistent": fits(shown), "severity": "ok", "decision_error": False,
           "recomputed_p_range": [_shown(x) for x in shown]}
    if len(ranges) == 2:                            # the direction is open: say which one the shown interval is for
        k = ranges.index(shown)
        out.update(alternative=asked[k], other_alternative_p_range=[_shown(x) for x in ranges[1 - k]])
    if out["consistent"]:
        if not verified:
            out.update(consistent=None, severity="advisory",
                       detail="only a bound was checked: the reported value is possible, which does not verify it; "
                              "give all tests of the family to recompute it")
        return out
    # The reported p as an interval: '=' is its rounding box, '<' means [0, p), '>' means (p, 1].
    rep_lo, rep_hi = {"=": (p - half, p + half), "<": (0.0, p), ">": (p, 1.0)}[p_op]
    rep_sig = rep_hi < alpha or (p_op == "<" and rep_hi <= alpha)
    out["decision_error"] = (all(b < alpha for _, b in ranges) and rep_lo >= alpha
                             or all(a >= alpha for a, _ in ranges) and rep_sig)
    out["severity"] = "block" if out["decision_error"] else "warn"
    if sided and asked == ["two"] and (fits(tails["upper"]) or fits(tails["lower"])):
        out["detail"] = "the reported p is the one-sided value"
        if tail is None:
            out["severity"] = "warn"
            out["detail"] += "; if the paper says the test is one-sided, give its tail"
    elif sided and asked != ["two"] and fits(tails["two"]):
        out["detail"] = "the reported p is the two-sided value"
    elif len(asked) == 1 and tail in ("upper", "lower") and sided and \
            fits(tails["lower" if tail == "upper" else "upper"]):
        out["detail"] = "the reported p belongs to the other direction"
    return out


def _compute_p(stat: str, value: float, df1: float, df2: float | None) -> float:
    stat = stat.lower()
    if stat == "t":
        return p_from_t(value, df1)
    if stat == "z":
        return p_from_z(value)
    if stat == "r":
        return p_from_r(value, df1)  # df1 carries n for r
    if stat == "chi2":
        return p_from_chi2(value, df1)
    if stat == "f":
        if df2 is None:
            raise ValueError("F needs df2")
        return p_from_F(value, df1, df2)
    raise ValueError(f"unknown stat {stat}")


def _stat_tails(stat: str, value: float, df1: float, df2: float | None) -> tuple[dict | None, dict | None]:
    """(p-value intervals over the rounding interval of the statistic, None), or (None, why there are none)."""
    half, value = _half(_digits(value), float(value)), float(value)
    lo, hi = value - half, value + half
    if stat != "z" and (not df1 > (2 if stat == "r" else 0) or stat == "f" and df2 is not None and not df2 > 0):
        return None, {"consistent": None, "severity": "advisory",
                      "detail": "could not recompute: " + ("n must be above 2" if stat == "r" else
                                                           "the degrees of freedom must be positive")}
    if stat == "r" and (lo > 1 or hi < -1) or stat in ("chi2", "f") and hi < 0:
        return None, {"consistent": False, "severity": "block", "decision_error": False,
                      "detail": f"{stat} = {value} is not a possible value of this statistic"}
    if stat in _TWO_TAILED:
        if stat == "r":
            lo, hi = max(lo, -1.0), min(hi, 1.0)
        return _tails(lambda v: _compute_p(stat, v, df1, df2), lo, hi), None
    return {"two": (_compute_p(stat, hi, df1, df2), _compute_p(stat, max(lo, 0.0), df1, df2))}, None


def statcheck(stat: str, value: float, df1: float, p_reported: float,
              df2: float | None = None, p_op: str = "=", tail: str | None = None,
              alpha: float = 0.05, adjust: str | None = None, m: int | None = None) -> dict:
    """Recompute p over the rounding interval of the statistic, compare to reported, classify severity."""
    stat, p = stat.lower(), float(p_reported)
    raw, problem = _stat_tails(stat, value, df1, df2)
    about = {"reported": p, "reported_op": p_op, "tail": tail, **({"adjust": adjust, "m": m} if adjust else {})}
    if problem:
        return {**problem, **about}
    if adjust in FAMILY_ADJUSTMENTS:
        raise ValueError(f"{adjust} depends on the whole family: give all its tests in one --json batch, or use "
                         "adjust=stepwise for a bound")
    tails = {k: (_adjusted(lo, adjust, m)[0], _adjusted(hi, adjust, m)[1]) for k, (lo, hi) in raw.items()}
    central = _compute_p(stat, min(max(float(value), -1.0), 1.0) if stat == "r" else float(value), df1, df2)
    return {**_judge(tails, p, p_op, _half(max(_digits(p_reported), 1), p), alpha, tail, adjust != "stepwise"),
            "computed_two_tailed": _shown(central), **about}


# ---------------------------------------------------------------------------
# Arithmetic checks (B6) and Monte-Carlo SE reconciliation (B2)
# ---------------------------------------------------------------------------

def check_count_pct(count, total, pct, decimals=1) -> dict:
    if not total > 0:
        raise ValueError("total must be positive")
    exact = 100.0 * count / total
    ok = abs(exact - pct) <= _half(decimals, exact)
    return {"consistent": ok, "severity": "ok" if ok else "warn",
            "recomputed_pct": round(exact, 4), "reported_pct": pct}


def check_ci_contains(est, lo, hi, est_decimals=2, ci_decimals=None, hi_decimals=None) -> dict:
    """Contradiction only if the estimate's rounding box lies entirely outside the interval's. `ci_decimals` is for
    both ends unless the upper one was printed with other decimals."""
    ci_decimals = est_decimals if ci_decimals is None else ci_decimals
    he, hl = _half(est_decimals, est), _half(ci_decimals, lo)
    hh = _half(ci_decimals if hi_decimals is None else hi_decimals, hi)
    outside = (est + he < lo - hl) or (est - he > hi + hh)
    return {"consistent": not outside, "severity": "warn" if outside else "ok",
            "detail": f"est={est} outside [{lo}, {hi}] beyond rounding" if outside else "contained"}


def check_or_coef(coef, or_, decimals=2, coef_decimals=2) -> dict:
    lo, hi = coef - _half(coef_decimals, coef), coef + _half(coef_decimals, coef)
    rng = (math.exp(lo), math.exp(hi))
    ok = (rng[0] - _half(decimals, or_)) <= or_ <= (rng[1] + _half(decimals, or_))
    return {"consistent": ok, "severity": "ok" if ok else "warn",
            "exp_coef_range": [round(rng[0], 4), round(rng[1], 4)], "reported_or": or_}


def _ratio_tails(est, se, df, est_decimals, se_decimals) -> tuple[dict | None, dict | None]:
    """The p-value intervals of est / se over the rounding box of both (normal, or t with df)."""
    if not se > 0 or df is not None and not df > 0:
        return None, {"consistent": None, "severity": "advisory",
                      "detail": "could not recompute: the standard error and the degrees of freedom must be positive"}
    e1, e2 = est - _half(est_decimals, est), est + _half(est_decimals, est)
    s1, s2 = max(se - _half(se_decimals, se), 1e-300), se + _half(se_decimals, se)
    big = 1e150                                         # a se that may be 0 before rounding gives any large ratio
    lo, hi = max(min(e1 / s1, e1 / s2), -big), min(max(e2 / s1, e2 / s2), big)
    return _tails(p_from_z if df is None else lambda z: p_from_t(z, df), lo, hi), None


def check_est_se_p(est, se, p, df=None, est_decimals=2, se_decimals=2,
                   p_op="=", alpha=0.05, p_decimals=None, tail=None, adjust=None, m=None) -> dict:
    """z/t = est/se and its p-value; searches the rounding box of est and se, where est/se is monotone in both."""
    raw, problem = _ratio_tails(est, se, df, est_decimals, se_decimals)
    if problem:
        return {**problem, "reported_p": float(p)}
    if adjust in FAMILY_ADJUSTMENTS:
        raise ValueError(f"{adjust} depends on the whole family: give all its tests in one --json batch, or use "
                         "adjust=stepwise for a bound")
    tails = {k: (_adjusted(lo, adjust, m)[0], _adjusted(hi, adjust, m)[1]) for k, (lo, hi) in raw.items()}
    half = _half(max(_digits(p), 1) if p_decimals is None else p_decimals, float(p))
    return {**_judge(tails, float(p), p_op, half, alpha, tail, adjust != "stepwise"), "reported_p": float(p)}


def _r_interval(p, se, p_dec, se_dec):
    """Interval of R = p(1-p)/se^2 compatible with rounding of p and se."""
    pl, ph = max(p - _half(p_dec), 1e-12), min(p + _half(p_dec), 1 - 1e-12)
    vmin = min(pl * (1 - pl), ph * (1 - ph))
    vmax = 0.25 if pl <= 0.5 <= ph else max(pl * (1 - pl), ph * (1 - ph))
    sl = se - _half(se_dec)
    if sl <= 0:
        return (vmin / (se + _half(se_dec)) ** 2, float("inf"))
    return (vmin / (se + _half(se_dec)) ** 2, vmax / sl ** 2)


def _pair_fits(p, se, p_dec, se_dec, R: int) -> bool:
    """Whether some whole number k of events among R gives this printed rate k/R and this printed Wald SE."""
    low, high = max(p - _half(p_dec), 0.0), min(p + _half(p_dec), 1.0)
    var_lo, var_hi = max(se - _half(se_dec), 0.0) ** 2 * R, (se + _half(se_dec)) ** 2 * R
    if var_lo > 0.25 + 1e-12:
        return False
    # x (1 - x) in [var_lo, var_hi] means that |x - 1/2| lies in [near, far]
    near, far = (math.sqrt(max(0.0, 0.25 - v)) for v in (var_hi, var_lo))
    return any(math.ceil(max(low, a) * R - 1e-7) <= math.floor(min(high, b) * R + 1e-7)
               for a, b in ((0.5 - far, 0.5 - near), (0.5 + near, 0.5 + far)))


_MANY = 10 ** 4      # up to this many replication counts are kept one by one


def _fits(e, R: int) -> bool:
    return _pair_fits(e["p"], e["se"], e["pd"], e["sd"], R)


def _fits_one_of(e, counts) -> bool | None:
    """Whether one of these replication counts (in increasing order) gives the pair; None when that takes too long
    to settle. A long range is first tried at 2,000 of its values, which finds a pair that fits many of them."""
    step = max(1, len(counts) // 2000)
    if any(_fits(e, R) for R in counts[::step]):
        return True
    if step == 1:
        return False
    if len(counts) <= _MANY or not isinstance(counts, range):
        return any(_fits(e, R) for R in counts)
    low, high = max(e["p"] - _half(e["pd"]), 0.0), min(e["p"] + _half(e["pd"]), 1.0)
    var_lo, var_hi = max(e["se"] - _half(e["sd"]), 0.0) ** 2, (e["se"] + _half(e["sd"])) ** 2
    first, last = max(1, math.ceil(low * counts[0] - 1e-7)), math.floor(high * counts[-1] + 1e-7)
    if last - first > 2000:
        return any(_fits(e, R) for R in counts) if len(counts) <= 20 * _MANY else None
    for k in range(first, last + 1):
        # For k events the squared SE, k (R - k) / R^3, rises up to R = 1.5 k and falls from there on, so in each of
        # the two parts the counts that give the printed SE follow one another.
        lo = max(counts[0], math.ceil(k / high - 1e-7))
        hi = min(counts[-1], math.floor(k / low + 1e-7)) if low > 0 else counts[-1]
        for part, enters in ((range(lo, min(hi, 3 * k // 2) + 1), lambda R: k * (R - k) / R ** 3 >= var_lo),
                             (range(max(lo, 3 * k // 2 + 1), hi + 1), lambda R: k * (R - k) / R ** 3 <= var_hi)):
            at = bisect.bisect_left(part, True, key=enters)
            if any(_fits(e, R) for R in part[max(0, at - 1):at + 2]):
                return True
    return False


def mcse_block(entries, p_decimals=3, se_decimals=3, R=None, same_experiment=False,
               se_method=None) -> dict:
    """Reconcile printed `p (SE)` pairs with a common replication count R.

    Model-conditional: the check is valid only when the table is ONE experiment (one R) and the SE is the Wald
    binomial SE sqrt(p(1-p)/R). Without both declarations the function reports the compatible R clusters and
    flags nothing. `conclusive` means that every entry was settled: compared with R, or impossible for any R.
    The decimals are one number for the column, or a list with one per entry.
    """
    if R is not None and (not float(R).is_integer() or R < 1):
        return {"conclusive": False, "skipped": [], "flagged": [], "no_integer_pairs": [],
                "detail": "supplied R must be a positive integer"}
    rows, unusable = [], []
    for i, e in enumerate(entries):
        label, p, se = e.get("label", str(i)), e.get("p"), e.get("se")
        if p is None or se is None or not 0.0 <= p <= 1.0 or se < 0:
            unusable.append(label)
            continue
        pd, sd = (d[i] if isinstance(d, list) else d for d in (p_decimals, se_decimals))
        iv = _r_interval(p, se, pd, sd)
        row = {"label": label, "p": p, "se": se, "pd": pd, "sd": sd, "iv": iv, "counts": None}
        if iv[1] <= 3.0 * iv[0]:                        # else too coarse to inform R
            window = range(math.ceil(iv[0] - 1e-9), math.floor(iv[1] + 1e-9) + 1)
            row["counts"] = {n for n in window if _fits(row, n)} if len(window) <= _MANY else \
                set() if _fits_one_of(row, window) is False else window
        rows.append(row)
    declared = bool(same_experiment) and se_method == "wald_binomial"

    def flag(row, near=None, **more):
        iv = row["iv"]
        rates = None
        if near:
            disc = 1 - 4 * row["se"] ** 2 * near
            rates = None if disc < -1e-9 else [round((1 - math.sqrt(max(disc, 0.0))) / 2, 3),
                                               round((1 + math.sqrt(max(disc, 0.0))) / 2, 3)]
        return {"label": row["label"], "p": row["p"], "se": row["se"],
                "R_interval": [round(iv[0], 2), _shown(iv[1])],
                "rates_with_this_se_at_R": rates, "class": "model-conditional incompatibility", **more}

    impossible = [flag(r, detail="no replication count gives this printed pair")
                  for r in rows if r["counts"] is not None and not r["counts"]]
    informative = [r for r in rows if r["counts"]]
    base = {"skipped": [r["label"] for r in rows if r["counts"] is None], "not_usable": unusable,
            "no_integer_pairs": [x["label"] for x in impossible]}
    if R is not None:
        R = int(R)
        if not declared:
            return {"conclusive": False, **base, "flagged": [],
                    "detail": "R supplied but the block does not declare same_experiment=true and "
                              "se_method='wald_binomial'; nothing flagged"}
        flagged = [flag(r, R) for r in rows if not _fits(r, R)]
        return {"conclusive": bool(rows) and not unusable, **base, "R_window": [R, R], "flagged": flagged,
                "detail": f"{len(flagged)} of {len(rows)} entries do not fit R = {R} (model-conditional)"
                          + (f"; not usable: {', '.join(unusable)}" if unusable else "")}

    # The replication counts that explain most informative entries, grouped by the entries they explain. A group
    # that rests on ranges alone is the whole range between its first and its last point.
    points = sorted({n for r in informative for n in (r["counts"] if isinstance(r["counts"], set)
                                                      else (r["counts"][0], r["counts"][-1]))})
    best, groups = 0, {}
    for n in points:
        covered = tuple(i for i, r in enumerate(informative) if n in r["counts"])
        if len(covered) > best:
            best, groups = len(covered), {}
        if len(covered) == best:
            groups.setdefault(covered, []).append(n)
    windows = [[g[0], g[-1]] for g in groups.values()]
    base.update(largest_cluster_size=best, n_informative=len(informative),
                R_window=windows[0] if len(windows) == 1 else None, **({"R_windows": windows} if len(windows) > 1 else {}))
    if not declared:
        return {"conclusive": False, **base, "flagged": [],
                "detail": "no flags: block does not declare same_experiment=true and "
                          f"se_method='wald_binomial'. Integer R window(s) of the largest cluster ({best} of "
                          f"{len(informative)} informative entries): {windows}"}
    settled = not informative and not base["skipped"] and not unusable and bool(impossible)
    if len(informative) < 4 or best * 2 <= len(informative):
        why = "fewer than 4 informative entries to infer R" if len(informative) < 4 else \
            f"no integer R is shared by a strict majority of {len(informative)} informative entries"
        return {"conclusive": settled, **base, "flagged": impossible,
                "detail": why + (f"; {len(impossible)} pair(s) fit no R at all" if impossible else "")}
    spans = [g if any(isinstance(informative[i]["counts"], set) for i in covered) else range(g[0], g[-1] + 1)
             for covered, g in groups.items()]
    near = (windows[0][0] + windows[0][1]) / 2 if len(windows) == 1 else None
    flagged, open_ = list(impossible), []
    for r in rows:
        if r["counts"] is not None and not r["counts"]:
            continue
        fits = [_fits_one_of(r, g) for g in spans]
        if all(f is False for f in fits):
            flagged.append(flag(r, near))
        elif not all(fits):
            open_.append(r["label"])
    return {"conclusive": not open_ and not unusable, **base, "flagged": flagged,
            "detail": f"{len(flagged)} of {len(rows)} entries fit none of the replication counts {windows} that explain "
                      f"{best} of {len(informative)} informative entries (model-conditional)"
                      + (f"; undecided between these counts: {', '.join(open_)}" if open_ else "")
                      + (f"; not usable: {', '.join(unusable)}" if unusable else "")}


# ---------------------------------------------------------------------------
# Batch runner
# ---------------------------------------------------------------------------

SECTIONS = {    # section: (needed fields, optional fields)
    "means": (("mean", "n"), ("decimals", "items", "sd", "sd_decimals")),
    "stats": (("stat", "value", "p"), ("df1", "df2", "p_op", "tail", "adjust", "m", "family")),
    "count_pct": (("count", "total", "pct"), ("decimals",)),
    "ci_contains": (("est", "lo", "hi"), ("est_decimals", "ci_decimals")),
    "or_coef": (("coef", "or"), ("decimals", "coef_decimals")),
    "est_se_p": (("est", "se", "p"), ("df", "est_decimals", "se_decimals", "p_decimals", "p_op", "tail", "adjust",
                                      "m", "family")),
    "mcse_blocks": (("entries",), ("p_decimals", "se_decimals", "same_experiment", "se_method", "R")),
}


def _places(row: dict, name: str, key: str) -> int:
    """The decimals of row[name]: as declared under `key`, else as printed."""
    return int(row[key]) if row.get(key) is not None else _digits(row[name])


def _column_places(block: dict, name: str) -> tuple[int | list[int], int | list[int]]:
    """The decimals of the entries of a table column in two readings: as written, and with the zeros that a program
    may have dropped at the end, where every entry has as many as the longest. They are the same when the block
    declares the decimals or when a 0.30 in it shows that zeros were kept."""
    entries, said = block["entries"], block.get(name + "_decimals")
    if isinstance(said, list) and len(said) != len(entries):
        raise ValueError(f"{name}_decimals lists {len(said)} numbers for {len(entries)} entries")
    if said is not None:
        return ([int(d) for d in said] if isinstance(said, list) else int(said),) * 2
    most = max((_digits(e[name]) for e in entries if e.get(name) is not None), default=0)
    kept = any(re.search(r"\.\d+0$", getattr(e.get(k), "text", "")) for e in entries for k in ("p", "se"))
    written = [_digits(e[name]) or most if e.get(name) is not None else most for e in entries]
    return written, written if kept else most


def _check_mcse_block(b: dict) -> dict:
    """mcse_block in the stricter of the two readings of the decimals. What only this one flags is not conclusive."""
    p, se = _column_places(b, "p"), _column_places(b, "se")
    how = (b.get("R"), bool(b.get("same_experiment")), b.get("se_method"))
    full = mcse_block(b["entries"], p[1], se[1], *how)
    if not full["flagged"] or (p[0], se[0]) == (p[1], se[1]):
        return full
    written = mcse_block(b["entries"], p[0], se[0], *how)
    sure = {(f["label"], f["p"], f["se"]) for f in written["flagged"]}
    open_ = [f["label"] for f in full["flagged"] if (f["label"], f["p"], f["se"]) not in sure]
    if open_:
        written.update(conclusive=False, detail=written["detail"] + "; if zeros at the end were dropped, these do not fit "
                       f"either: {', '.join(open_)}. Give p_decimals and se_decimals")
    return written


def _check_families(rows: list[tuple], alpha: float = 0.05) -> dict:
    """Recompute the adjusted p-values of each complete family. rows: (section, row). Returns {index: result}."""
    families, out = {}, {}
    for i, (section, x) in enumerate(rows):
        if x.get("adjust") in FAMILY_ADJUSTMENTS:
            families.setdefault((x.get("family") if x.get("family") is not None else ("alone", i), x["adjust"]),
                                []).append(i)
    for (_name, method), members in families.items():
        raw, why = {}, None
        for i in members:
            section, x = rows[i]
            if section == "stats":
                tails, problem = _stat_tails(x["stat"].lower(), x["value"], float(x.get("df1") or 0),
                                             float(x["df2"]) if x.get("df2") is not None else None)
            else:
                tails, problem = _ratio_tails(float(x["est"]), float(x["se"]),
                                              float(x["df"]) if x.get("df") is not None else None,
                                              _places(x, "est", "est_decimals"), _places(x, "se", "se_decimals"))
            if problem:
                out[i], why = problem, "another test of the family could not be recomputed"
            elif "upper" in tails and x.get("tail") == "one":
                why = "a one-sided test of the family does not name its direction (upper or lower)"
            raw[i] = tails
        m = {int(rows[i][1]["m"]) for i in members if rows[i][1].get("m") is not None}
        if len(m) > 1:
            raise ValueError(f"the tests of family {_name!r} give different values of m: {sorted(m)}")
        size = m.pop() if m else None
        if size is not None and size < len(members):
            raise ValueError(f"family {_name!r} lists {len(members)} tests but m = {size}")
        if isinstance(_name, tuple) or size is not None and size > len(members):
            why = why or f"{len(members)} of {size or 'an unknown number of'} tests of the family are given"
        side = {i: ("two" if "upper" not in raw[i] or rows[i][1].get("tail") in (None, "two") else
                    rows[i][1]["tail"]) for i in members if raw[i]}
        if why is None:
            ends = [adjust_family([raw[i][side[i]][end] for i in members], method) for end in (0, 1)]
        for k, i in enumerate(members):
            if i in out:
                continue
            x = rows[i][1]
            if why is None:
                tails = {"two": (ends[0][k], ends[1][k])}
            elif size is None:
                out[i] = {"consistent": None, "severity": "advisory", "detail": "not recomputed: " + why}
                continue
            else:
                tails = {t: (_adjusted(lo, method, size)[0], _adjusted(hi, method, size)[1])
                         for t, (lo, hi) in raw[i].items()}
            p = x["p"]
            r = _judge(tails, float(p), x.get("p_op", "="), _half(_places_p(x), float(p)), alpha,
                       None if why is None else x.get("tail"), verified=why is None)
            if r["consistent"] is None:
                r["detail"] = "only a bound was checked: " + why
            out[i] = {**r, "reported": float(p), "adjust": method}
    return out


def _places_p(x: dict) -> int:
    return int(x["p_decimals"]) if x.get("p_decimals") is not None else max(_digits(x["p"]), 1)


def run_batch(spec: dict) -> dict:
    """Check every row. The gate is PASS only when all of them were checked and none is flagged."""
    unknown = sorted(k for k, v in spec.items() if k not in SECTIONS and isinstance(v, list))
    if unknown:
        raise ValueError(f"unknown section(s) {', '.join(unknown)}; use {', '.join(SECTIONS)}")
    ignored = {k for k in spec if k not in SECTIONS}
    for section, (needed, optional) in SECTIONS.items():
        for i, x in enumerate(spec.get(section, [])):
            missing = [k for k in needed if x.get(k) is None]
            if missing:
                raise ValueError(f"{section}[{i}] ({x.get('id', 'no id')}) lacks {', '.join(missing)}")
            ignored.update(f"{section}.{k}" for k in x if k not in needed + optional + ("id",))
    findings, open_, checked = [], [], 0

    def take(name: str, check: str, compute) -> None:
        nonlocal checked
        checked += 1
        try:
            r = compute()
        except ValueError as e:
            raise ValueError(f"{check} {name}: {e}") from e
        if r["consistent"] is False:
            findings.append({"id": name, "check": check, **r})
        elif r["consistent"] is None:
            open_.append({"id": name, "check": check, "detail": r.get("detail") or r.get("note", "")})

    for m in spec.get("means", []):
        gid, n, items = m.get("id", "mean"), int(m["n"]), int(m.get("items", 1))
        places = _places(m, "mean", "decimals")
        take(gid, "GRIM", lambda: {"severity": "block", **grim(m["mean"], n, places, items)})
        if m.get("sd") is not None and grim(m["mean"], n, places, items)["consistent"]:
            take(gid, "GRIMMER", lambda: {"severity": "block", **grimmer(m["mean"], m["sd"], n, places, items,
                                                                         m.get("sd_decimals"))})
    rows = [(k, x) for k in ("stats", "est_se_p") for x in spec.get(k, [])]
    joint = _check_families(rows)
    for i, (section, x) in enumerate(rows):
        if i in joint:
            take(x.get("id", "stat" if section == "stats" else section),
                 "statcheck" if section == "stats" else section, lambda: joint[i])
        elif section == "stats":
            take(x.get("id", "stat"), "statcheck", lambda: statcheck(
                x["stat"], x["value"], float(x.get("df1") or 0), x["p"],
                df2=(float(x["df2"]) if x.get("df2") is not None else None),
                p_op=x.get("p_op", "="), tail=x.get("tail"), adjust=x.get("adjust"), m=x.get("m")))
        else:
            take(x.get("id", "est_se_p"), "est_se_p", lambda: check_est_se_p(
                float(x["est"]), float(x["se"]), x["p"], (float(x["df"]) if x.get("df") is not None else None),
                _places(x, "est", "est_decimals"), _places(x, "se", "se_decimals"), x.get("p_op", "="),
                p_decimals=_places_p(x), tail=x.get("tail"), adjust=x.get("adjust"), m=x.get("m")))
    for x in spec.get("count_pct", []):
        take(x.get("id", "count_pct"), "count_pct", lambda: check_count_pct(
            float(x["count"]), float(x["total"]), float(x["pct"]), _places(x, "pct", "decimals")))
    for x in spec.get("ci_contains", []):
        take(x.get("id", "ci_contains"), "ci_contains", lambda: check_ci_contains(
            float(x["est"]), float(x["lo"]), float(x["hi"]), _places(x, "est", "est_decimals"),
            _places(x, "lo", "ci_decimals"), _places(x, "hi", "ci_decimals")))
    for x in spec.get("or_coef", []):
        take(x.get("id", "or_coef"), "or_coef", lambda: check_or_coef(
            float(x["coef"]), float(x["or"]), _places(x, "or", "decimals"), _places(x, "coef", "coef_decimals")))
    for b in spec.get("mcse_blocks", []):
        name = b.get("id", "mcse_block")
        r = _check_mcse_block(b)
        checked += 1
        if not r["conclusive"]:
            open_.append({"id": name, "check": "mcse_block", "detail": r["detail"],
                          "no_integer_pairs": r["no_integer_pairs"]})
        for fl in r["flagged"]:
            findings.append({"id": f"{name}:{fl['label']}", "check": "mcse_block", "severity": "warn",
                             "R_window": r.get("R_window"), **fl})
    if not checked:
        open_.append({"id": None, "check": None, "detail": "the input has no entry to check"})
    n_block = sum(1 for f in findings if f.get("severity") == "block")
    n_warn = len(findings) - n_block
    return {
        "findings": findings,
        "not_conclusive": open_,
        **({"ignored_fields": sorted(ignored)} if ignored else {}),
        "summary": {"checked": checked, "total_flagged": len(findings), "block": n_block, "warn": n_warn,
                    "not_conclusive": len(open_)},
        "gate": "BLOCK" if n_block else "WARN" if n_warn else "REVIEW" if open_ else "PASS",
    }


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def selftest() -> int:
    ok = True

    def check(name, cond):
        nonlocal ok
        status = "PASS" if cond else "FAIL"
        if not cond:
            ok = False
        print(f"  [{status}] {name}")

    print("p-value cross-checks (known critical values ~ p=0.05):")
    check("z=1.96 -> ~0.05", abs(p_from_z(1.96) - 0.05) < 2e-3)
    check("t=2.228,df=10 -> ~0.05", abs(p_from_t(2.228, 10) - 0.05) < 2e-3)
    check("chi2=3.841,df=1 -> ~0.05", abs(p_from_chi2(3.841, 1) - 0.05) < 2e-3)
    check("F=4.965,df=1,10 -> ~0.05", abs(p_from_F(4.965, 1, 10) - 0.05) < 2e-3)
    check("r=0.5,n=20 -> ~0.0246", abs(p_from_r(0.5, 20) - 0.02458) < 2e-3)
    check("t=2.05,df=28 -> ~0.0498", abs(p_from_t(2.05, 28) - 0.04976) < 2e-3)

    print("GRIM:")
    check("mean=1.80,n=10 consistent", grim(1.80, 10, 2)["consistent"] is True)
    check("mean=1.83,n=10 INCONSISTENT", grim(1.83, 10, 2)["consistent"] is False)
    check("mean=5.19,n=28 INCONSISTENT", grim(5.19, 28, 2)["consistent"] is False)
    check("mean=5.18,n=28 consistent", grim(5.18, 28, 2)["consistent"] is True)

    print("GRIMMER:")
    # A plainly possible SD should never be flagged.
    check("mean=3.0,sd=1.0,n=20 consistent",
          grimmer(3.0, 1.0, 20, 1)["consistent"] is True)
    check("8 of 107 positive: mean=.07, sd=.26 consistent",
          grimmer(0.07, 0.26, 107, 2)["consistent"] is True)
    check("mean=2.00, sd=1.10, n=5 INCONSISTENT",
          grimmer(2.00, 1.10, 5, 2)["consistent"] is False)
    check("two persons, two items each: mean=1.00, sd=.50 INCONSISTENT",
          grimmer(1.00, 0.50, 2, 2, items=2)["consistent"] is False)

    print("statcheck:")
    r1 = statcheck("t", 2.05, 28, 0.04, p_op="=", tail="two")
    check("t(28)=2.05 vs p=.04 flagged inconsistent", r1["consistent"] is False)
    r2 = statcheck("t", 2.05, 28, 0.05, p_op="=", tail="two")
    check("t(28)=2.05 vs p=.05 consistent", r2["consistent"] is True)
    r3 = statcheck("t", 1.50, 28, 0.02, p_op="=", tail="two")
    check("t(28)=1.50 vs p=.02 is DECISION ERROR (block)",
          r3["consistent"] is False and r3["severity"] == "block")
    check("z=1.80 vs two-sided p=.036 is DECISION ERROR (block)",
          statcheck("z", Printed("1.80"), 0, 0.036, tail="two")["severity"] == "block")
    check("z=1.80 vs one-sided p=.036 consistent",
          statcheck("z", Printed("1.80"), 0, 0.036, tail="one")["consistent"] is True)
    check("z=2.50, Bonferroni for 3 tests: p=.037 consistent, and flagged without the adjustment",
          statcheck("z", Printed("2.50"), 0, 0.037, adjust="bonferroni", m=3)["consistent"] is True
          and statcheck("z", Printed("2.50"), 0, 0.037)["consistent"] is False)
    check("z=8.00 vs p=9e-10 flagged: no fixed tolerance on tiny p-values",
          statcheck("z", Printed("8.00"), 0, Printed("9e-10"))["consistent"] is False)
    check("chi2(2)=100.00: p < 1e-25 flagged, p > 1e-23 consistent",
          statcheck("chi2", Printed("100.00"), 2, Printed("1e-25"), p_op="<")["consistent"] is False
          and statcheck("chi2", Printed("100.00"), 2, Printed("1e-23"), p_op=">")["consistent"] is True)

    print("Arithmetic (B6):")
    check("37/120 = 30.8% consistent", check_count_pct(37, 120, 30.8, 1)["consistent"])
    check("37/120 = 31.8% flagged", not check_count_pct(37, 120, 31.8, 1)["consistent"])
    check("CI [0.8,1.5] contains 1.2", check_ci_contains(1.2, 0.8, 1.5)["consistent"])
    check("CI [0.8,1.0] excludes 1.2 flagged", not check_ci_contains(1.2, 0.8, 1.0)["consistent"])
    check("exp(0.45)=1.57 consistent", check_or_coef(0.45, 1.57, 2, 2)["consistent"])
    check("exp(0.45)=1.90 flagged", not check_or_coef(0.45, 1.90, 2, 2)["consistent"])
    check("est/se=2.25 vs p=.024 consistent",
          check_est_se_p(0.45, 0.20, 0.024, None, 2, 2)["consistent"])
    r4 = check_est_se_p(0.45, 0.30, 0.03, None, 2, 2)
    check("est/se=1.5 vs p=.03 is DECISION ERROR (block)",
          (not r4["consistent"]) and r4["severity"] == "block")

    print("MCSE reconciliation (B2):")
    ents = []
    for i in range(12):
        pp = round(0.90 + 0.008 * i, 3)
        ents.append({"label": f"c{i}", "p": pp, "se": round(math.sqrt(pp * (1 - pp) / 500), 3)})
    decl = dict(same_experiment=True, se_method="wald_binomial")
    clean = mcse_block(ents, 3, 3, **decl)
    check("clean declared block: conclusive, nothing flagged",
          clean["conclusive"] and not clean["flagged"] and clean["R_window"][0] <= 500 <= clean["R_window"][1])
    bad = [dict(e) for e in ents]
    bad[4] = {"label": "c4", "p": 0.552, "se": 0.010}      # SE belongs to ~0.95
    res = mcse_block(bad, 3, 3, **decl)
    check("0.552 (0.010) flagged in a declared block of R=500",
          res["conclusive"] and [f["label"] for f in res["flagged"]] == ["c4"])
    rates = res["flagged"][0]["rates_with_this_se_at_R"] if res["flagged"] else None
    check("suggested rates with that SE include ~0.95",
          rates is not None and any(abs(r - 0.95) < 0.01 for r in rates))
    check("same block WITHOUT declarations: nothing flagged, not conclusive",
          (lambda r: (not r["conclusive"]) and not r["flagged"])(mcse_block(bad, 3, 3)))
    mixed = [{"label": f"a{i}", "p": 0.95, "se": round(math.sqrt(.95 * .05 / R), 4)}
             for i, R in enumerate([100, 200, 500, 1000, 2000, 5000])]
    check("entries from different experiments: NOT conclusive even if declared",
          not mcse_block(mixed, 3, 4, **decl)["conclusive"])
    mix64 = [{"label": f"m{i}", "p": 0.95, "se": round(math.sqrt(.95 * .05 / (500 if i < 6 else 1000)), 4)}
             for i in range(10)]
    check("60/40 mixed R, undeclared: nothing flagged",
          not mcse_block(mix64, 3, 4)["flagged"])
    check("p=0.00 / 1.00 entries are skipped, not flagged",
          not mcse_block(ents + [{"label": "z", "p": 1.0, "se": 0.0}], 3, 3, **decl)["flagged"])

    print("est_se_p rounding box:")
    check("est=0.00, se=0.01, p=.99 consistent (estimate interval spans 0)",
          check_est_se_p(0.00, 0.01, 0.99, None, 2, 2)["consistent"])
    check("p_decimals is honoured: .030 at 3 decimals is inside the box, .035 is not",
          check_est_se_p(0.45, 0.20, 0.030, None, 2, 2, p_decimals=3)["consistent"] is True
          and check_est_se_p(0.45, 0.20, 0.035, None, 2, 2, p_decimals=3)["consistent"] is False)

    print("Round-2 regressions:")
    r5 = check_est_se_p(0.07, 0.03, 0.070, None, 2, 2)
    check("est=.07, se=.03, p=.070: recomputed range straddles alpha, so not a BLOCK",
          r5["severity"] != "block")
    four = [{"label": f"q{i}", "p": 0.5, "se": 0.07036} for i in range(4)]   # R ~ 50.5, no integer
    r6 = mcse_block(four, 3, 5, same_experiment=True, se_method="wald_binomial")
    check("four identical pairs with no integer R: flagged, not 'conclusive and clean'",
          r6["conclusive"] and len(r6["flagged"]) == 4)
    r7 = mcse_block([{"label": f"w{i}", "p": 0.051, "se": 0.035} for i in range(4)], 3, 3,
                    same_experiment=True, se_method="wald_binomial")
    check("2 of 39 prints as .051 (.035): nothing flagged",
          r7["conclusive"] and not r7["flagged"] and r7["R_window"] == [39, 39])
    check(".505 (.050) with R=100: no whole number of events, flagged",
          len(mcse_block([{"p": 0.505, "se": 0.050}], 3, 3, R=100, **decl)["flagged"]) == 1)
    check("supplied non-integer R rejected", not mcse_block(ents, 3, 3, R=500.5, **decl)["conclusive"])
    check("CI boundary within rounding is not a contradiction",
          check_ci_contains(1.51, 0.8, 1.50, 2, 2)["consistent"])
    check("CI clearly excluded is a contradiction",
          not check_ci_contains(1.60, 0.8, 1.50, 2, 2)["consistent"])
    r8 = check_est_se_p(0.1, 1.0, 0.05, None, 2, 2, p_op="<", p_decimals=2)
    check("reported 'p < .05' against recomputed p ~ .92: decision error (BLOCK)",
          (not r8["consistent"]) and r8["severity"] == "block")
    ug = mcse_block([{"label": f"q{i}", "p": 0.5, "se": 0.07036} for i in range(4)], 3, 5)
    check("undeclared block still reports pairs with no integer R, flags nothing",
          (not ug["conclusive"]) and not ug["flagged"] and len(ug.get("no_integer_pairs", [])) == 4)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Deterministic GRIM/GRIMMER/statcheck core.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", metavar="FILE", help="batch spec (see module docstring)")
    ap.add_argument("--grim", nargs=3, metavar=("MEAN", "N", "DECIMALS"))
    ap.add_argument("--items", type=int, default=1)
    ap.add_argument("--statcheck", nargs="+",
                    metavar="STAT VALUE df1 [df2]",
                    help="e.g. --statcheck t 2.05 28")
    ap.add_argument("--p", type=Printed, help="reported p for --statcheck, with the decimals of the paper")
    ap.add_argument("--p-op", default="=", choices=["=", "<", ">"])
    ap.add_argument("--tail", choices=TAILS, help="the side of a t, z or r test, as the paper states it; 'one' "
                                                 "leaves the direction open")
    ap.add_argument("--adjust", choices=ADJUSTMENTS, help="the reported p is adjusted for --m tests; stepwise "
                                                          "checks a bound only (whole families: --json)")
    ap.add_argument("--m", type=int, help="number of tests in the family")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.json:
        try:
            with open(args.json, "r", encoding="utf-8") as fh:
                result = run_batch(json.load(fh, parse_float=Printed))
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print(f"ERROR: {args.json}: {e}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
        return 1 if result["findings"] else 0

    if args.grim:
        mean, n, dec = float(args.grim[0]), int(args.grim[1]), int(args.grim[2])
        result = grim(mean, n, dec, args.items)
        print(json.dumps(result, indent=2))
        return 0 if result["consistent"] else 1

    if args.statcheck:
        sc = args.statcheck
        if args.p is None:
            ap.error("--statcheck requires --p")
        if (args.adjust is None) != (args.m is None):
            ap.error("--adjust and --m go together")
        result = statcheck(sc[0], Printed(sc[1]), float(sc[2]) if len(sc) > 2 else 0.0, args.p,
                           df2=float(sc[3]) if len(sc) > 3 else None,
                           p_op=args.p_op, tail=args.tail, adjust=args.adjust, m=args.m)
        print(json.dumps(result, indent=2))
        return 1 if result["consistent"] is False else 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
