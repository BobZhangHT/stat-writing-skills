#!/usr/bin/env python3
"""Term-level bound checker for theory-simulation (mechanical half of Step 1C').

A slope says a bound has the right shape. This tool asks the sharper questions for a
bound  LHS <= factor * AGG(T_1, ..., T_K)  (AGG = sum or max) on a grid of cells:

  envelope        LHS upper limit stays below RHS at every cell (simultaneous level). With exact
                  terms the RHS is factor * AGG(terms) itself, otherwise the RHS column with its
                  Monte Carlo error. A bound that is far too large everywhere is reported as such
                  and stops at level E.
  exceedance      a probability bound: P(LHS > RHS_delta) <= delta with Clopper-Pearson limits.
  reconcile       the RHS column equals factor * AGG(analytic terms); LHS equals AGG(measured
                  components), so the terms really decompose the bound. An algebraic identity
                  must hold numerically; two estimates must agree within a declared tolerance,
                  judged with the Monte Carlo error of their difference. For the RHS both sides
                  estimate one number, so a visible difference fails at any size.
  upper           the explicit inequality of a term, attained or not, at EVERY cell and without a
                  tolerance. `fit_min` limits the fits only. An attained term is also judged by the
                  mean of measured_k / analytic_k over all its cells, equally weighted: an excess too
                  small for one cell can show there. A ratio of two estimates has a bias, which is
                  taken off first.
  term ratio      measured_k / analytic_k. An 'attained' term: level (ratio near 1) and form (no
                  drift of the ratio in any path variable). An 'upper' term: no growth of the ratio
                  along the path; it may fall, and it is never reported as matched. Growth below the
                  stated value is no violation, so it is a WARN that stops at level E.
  exponents       weighted regression of log(measured_k) on log of every path variable,
                  compared with the claimed exponents.
  shares          exercised (share >= min_share somewhere) and isolated (dominance ratio
                  >= isolation_ratio somewhere, or isolation declared by design).
  match_level     the mechanical level reached against the required level. A bound with an
                  implicit constant has ceiling T.

Decision rule (applies to every comparison). PASS means the whole confidence interval lies
inside a PRE-DECLARED tolerance band (equivalence logic). FAIL means the interval lies
entirely outside the band, or a violation is shown (lower limit above the bound). Anything
in between is WARN: the data cannot decide at this precision (reason code `precision`).
Failing to certify is never reported as a violation, and low precision never passes.

It assigns CHECK results (PASS / FAIL / WARN / NOT_CHECKED / NOT_APPLICABLE), never a
ledger state. A ledger state is a judgment over all adequacy dimensions. A mechanical PASS
is a statement about the grid and is not a proof. Intervals treat each cell's MCSE as
known and inflate by the Birge ratio; for a final claim, confirm with replicate-level
bootstrap. A FAIL from estimated errors is confirmed by new runs of the cells listed in its
`run_again`: with many cells the limits reach into the tails, where the normal law fails for a
skewed loss. An error of 0 is accepted only in the columns of `true_zeros`: replicates that all
gave the same value do not show how large the error is. Such an exact value is compared as it is,
and enters the fits as if its relative error were 1% (a tenth of the ratio tolerance, if that is
smaller).

Pure Python, no dependencies. Reuses the special functions in stat_consistency.py.

Usage
-----
    bound_terms_check.py --selftest
    bound_terms_check.py --spec SPEC.json [--markdown] [--out report.json]

Exit codes: 0 no FAIL and match level reached; 1 at least one FAIL; 3 no FAIL but the
required match level was not reached; 2 invocation/spec error.

SPEC.json (paths relative to the spec file; unknown keys are rejected, a key that starts with _ is a comment)
-------------------------------------------
{
  "csv": "cells.csv",            # one row per cell; every row must satisfy the theorem's conditions
  "params": ["n", "d"],
  "alpha": 0.05,                 # per diagnostic: cells (envelope, reconcile, upper, exceedance) and
                                 # coordinates (drift, exponents) are Bonferroni-split WITHIN a
                                 # diagnostic; there is no adjustment across diagnostics
  "required_level": "TL",        # E (single explicit inequality) | TL (explicit multi-term bound)
  "inequality": "expectation",   # expectation (envelope) | probability (exceedance; lhs in the envelope
                                 # block is then the (1 - delta) quantile, used for tightness) | both
  "aggregator": "sum",           # sum | max
  "rhs_factor": 1.2,             # RHS = rhs_factor * AGG(analytic terms); default 1
  "tolerances": {"ratio": 0.10,   # ratio must lie in [1/(1+r), 1+r]
                   "slope": 0.10, "exponent": 0.15, "reconcile": 1e-6,
                   "lhs": 0.05, "rhs": 0.05},   # reconciliation of two estimates: largest
                                 # difference allowed, as a share of the LHS or of the RHS
  "min_share": 0.05, "isolation_ratio": 10,
  "min_tightness": 0.1,          # LHS/RHS must be shown to reach this in some cell, or the bound is
                                 # too loose for TL
  "fit_min": {"n": 400},         # optional: fit term diagnostics on cells with n >= 400
  "decreasing": [],              # path variables that go to 0 along the path (a bandwidth)
  "signed": [],                  # path variables that can be 0 or negative (a correlation). They enter the
                                 # fits as they are and not as logs, with the range of the grid as the unit:
                                 # a slope is the change from one end to the other. They have no power
                                 # (independent_of or form_only) and no direction of growth
  "true_zeros": [],              # error columns in which a 0 is true: the value is computed and not
                                 # simulated, or an identity holds in every replicate
  "envelope": {"lhs": "mse", "lhs_mcse": "mse_mcse", "rhs": "bound",
               "rhs_mcse": "bound_mcse"},   # optional: RHS simulated in its own runs; or
                                 # "diff_mcse": replicate-level MCSE of LHS - RHS (same replicates)
  "rhs_diff_mcse": "rd_mcse",    # optional: MCSE of RHS - factor * AGG(terms); by default the declared
                                 # errors are added up
  "lhs_additive": true,          # LHS == AGG(measured components); false if cross terms exist
  "lhs_identity": true,          # exact additive split on shared replicates (sum only). Instead of it, never
                                 # with it: "lhs_diff_mcse": "diff_mcse", the column with the
                                 # replicate-level MCSE of LHS - AGG(components)
  "terms": [                     # names unique, [A-Za-z0-9_-]+
    {"name": "variance", "analytic": "T1", "analytic_exact": true,   # or "analytic_mcse": col, its own error;
                                 # when both are simulated on the same replicates, also "log_ratio_mcse":
                                 # col, the replicate-level MCSE of log(measured/analytic). It is not read
                                 # where one of the two is 0: such a cell is compared as a difference,
                                 # which needs the analytic_mcse
     "measured": "var", "measured_mcse": "var_mcse",
     "claim": "attained",        # attained | upper
     "constant": "explicit",     # explicit | implicit  (implicit constants are only estimated)
     "isolated_by": "regime",    # regime | component | switch-off | none
     "exponents": {"n": -1, "d": 1},   # each path variable of an attained term is declared once: its
     "independent_of": [],       # power, no dependence (tested as power 0 when it varies),
     "form_only": {}}            # or another form, {"d": "affine in d"}, tested by the drift check
  ],
  "exceedance": {"count": "exc", "B": "B", "delta": 0.05}
}
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stat_consistency as sc  # noqa: E402

SCRIPT_VERSION = "2.2.0"

PASS, FAIL, WARN, NOT_CHECKED, NA = "PASS", "FAIL", "WARN", "NOT_CHECKED", "NOT_APPLICABLE"
_RANK = {PASS: 0, NA: 0, WARN: 1, NOT_CHECKED: 1, FAIL: 2}


# ---------------------------------------------------------------------------
# Numerical helpers
# ---------------------------------------------------------------------------

def t_quantile_two_sided(alpha: float, df: float) -> float:
    """t with P(|T| > t) = alpha, by bisection on stat_consistency.p_from_t."""
    lo, hi = 0.0, 1.0
    while sc.p_from_t(hi, df) > alpha and hi < 1e8:
        hi *= 2
    for _ in range(100):
        mid = (lo + hi) / 2
        if sc.p_from_t(mid, df) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def z_one_sided(alpha: float) -> float:
    """z with P(Z > z) = alpha."""
    lo, hi = 0.0, 12.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if sc.p_from_z(mid) / 2 > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cp_upper(x: int, b: int, alpha: float) -> float:
    """Clopper-Pearson one-sided upper limit: P(Bin(b,u) <= x) = alpha."""
    if x >= b:
        return 1.0
    lo, hi = x / b, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if sc.betai(b - x, x + 1, 1 - mid) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cp_lower(x: int, b: int, alpha: float) -> float:
    """Clopper-Pearson one-sided lower limit: P(Bin(b,l) >= x) = alpha."""
    if x <= 0:
        return 0.0
    lo, hi = 0.0, x / b
    for _ in range(100):
        mid = (lo + hi) / 2
        if sc.betai(x, b - x + 1, mid) > alpha:       # P(Bin >= x | mid)
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def _solve(a, b):
    """Gauss-Jordan solve and inverse; raises ValueError on a (near-)singular design."""
    n = len(a)
    scale = max(abs(a[i][i]) for i in range(n)) or 1.0
    m = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[piv][c]) < 1e-10 * scale:
            raise ValueError("singular or collinear design")
        m[c], m[piv] = m[piv], m[c]
        pv = m[c][c]
        m[c] = [v / pv for v in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0.0:
                f = m[r][c]
                m[r] = [v - f * w for v, w in zip(m[r], m[c])]
    return [m[i][-1] for i in range(n)], [row[n:2 * n] for row in m]


def wls(cols, y, se):
    """Weighted least squares with known-se weights; covariance inflated by max(1, chi2_red).

    Returns beta, covariance, df, chi2_red (reduced chi-square), rss. The Birge ratio is
    sqrt(chi2_red); the covariance scales with chi2_red and is never narrowed.
    Raises ValueError for a singular design.
    """
    k, n = len(cols), len(y)
    w = [1.0 / (s * s) for s in se]
    xtx = [[sum(w[i] * cols[a][i] * cols[b][i] for i in range(n)) for b in range(k)] for a in range(k)]
    xty = [sum(w[i] * cols[a][i] * y[i] for i in range(n)) for a in range(k)]
    beta, inv = _solve(xtx, xty)
    rss = sum(w[i] * (y[i] - sum(beta[a] * cols[a][i] for a in range(k))) ** 2 for i in range(n))
    df = n - k
    chi2_red = rss / df if df > 0 else 1.0
    scale = max(1.0, chi2_red)
    return beta, [[inv[a][b] * scale for b in range(k)] for a in range(k)], df, chi2_red, rss


def wls_two_stage(cols, y, mcse, base, a_rel):
    """WLS of y = log(measured) - base with se(log measured) = mcse / reference.

    Weights built from the OBSERVED value are correlated with its noise and bias the fit
    when relative MCSE is large; iterating them oscillates. So: stage 1 is an unweighted fit
    (no weights, no feedback); stage 2 fixes the reference at stage-1 fitted values and fits
    once. `a_rel` is the analytic term's relative error per cell (zeros if not applicable).
    """
    k, n = len(cols), len(y)
    b0, _, _, _, _ = wls(cols, y, [1.0] * n)
    ref = [math.exp(max(-200.0, min(200.0, sum(b0[a] * cols[a][i] for a in range(k)) + base[i])))
           for i in range(n)]
    se = [math.sqrt((m / r) ** 2 + ar ** 2) for m, r, ar in zip(mcse, ref, a_rel)]
    return wls(cols, y, se)


def _equiv(lo: float, hi: float, target: float, tol: float) -> str:
    """Equivalence decision for an interval against target +/- tol."""
    if target - tol <= lo and hi <= target + tol:
        return PASS
    if hi < target - tol or lo > target + tol:
        return FAIL
    return WARN


def _worst(statuses):
    return max(statuses, key=lambda s: _RANK[s]) if statuses else NA


def _r(cid, status, detail, **numbers):
    return {"id": cid, "status": status, "detail": detail, "numbers": numbers}


def _t(name, kind, status, detail, **numbers):
    d = _r(f"{name}.{kind}", status, detail, **numbers)
    d["term"], d["kind"] = name, kind
    return d


def _col(rows, name):
    try:
        return [float(r[name]) for r in rows]
    except KeyError:
        raise SystemExit(f"spec error: column '{name}' not in CSV")
    except (TypeError, ValueError) as e:
        raise SystemExit(f"spec error: non-numeric value in column '{name}': {e}")


def _agg(vals, how):
    return max(vals) if how == "max" else sum(vals)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def _exact(spec):
    """Every term is declared exact, so the stated right-hand side is a known number."""
    return bool(spec.get("terms")) and all(t.get("analytic_exact") for t in spec["terms"])


def _undeclared(spec):
    """Terms that are not exact and give no error of their own (a log_ratio_mcse is not one)."""
    return [t["name"] for t in spec.get("terms", []) if not (t.get("analytic_exact") or t.get("analytic_mcse"))]


def _listed(rows, spec):
    """factor * AGG(analytic terms) per cell."""
    ana = [_col(rows, t["analytic"]) for t in spec["terms"]]
    return [spec.get("rhs_factor", 1.0) * _agg(cell, spec.get("aggregator", "sum")) for cell in zip(*ana)]


def _same(a, b, tol):
    return all(abs(x - y) <= tol * max(abs(x), 1e-300) for x, y in zip(a, b))


def envelope_sd(rows, spec, q=1.0):
    """(standard error of LHS - q * RHS per cell, what is known about the error of the RHS).

    The first entry is None when the columns do not identify it. With `diff_mcse` and q < 1 it is a
    bound, from L - qR = q(L - R) + (1 - q)L.
    """
    env, terms = spec["envelope"], spec.get("terms", [])
    lhs = _col(rows, env["lhs_mcse"]) if env.get("lhs_mcse") else None
    diff = _col(rows, env["diff_mcse"]) if env.get("diff_mcse") else None
    if _exact(spec):                           # LHS - RHS has the error of the LHS
        if lhs:
            return lhs, "none, since every term is exact"
        if spec.get("rhs_diff_mcse"):          # LHS - terms = (LHS - column) + (column - terms)
            return [a + b for a, b in zip(diff, _col(rows, spec["rhs_diff_mcse"]))], "diff_mcse and rhs_diff_mcse, added up"
        return None, ("every term is exact, so the right-hand side has no error and the error of the LHS counts: give lhs_mcse "
                      "(diff_mcse is for a simulated right-hand side)")
    if diff:
        if q == 1:
            return diff, "replicate-level MCSE of LHS - RHS"
        return ([q * d + (1 - q) * a for d, a in zip(diff, lhs)] if lhs else None), "needs lhs_mcse besides diff_mcse"
    if env.get("rhs_mcse"):
        return [math.hypot(a, q * b) for a, b in zip(lhs, _col(rows, env["rhs_mcse"]))], "rhs_mcse"
    if _undeclared(spec):
        return None, (f"the error of the right-hand side is unknown: {', '.join(_undeclared(spec))} not declared exact "
                      "and without an error (give analytic_exact, analytic_mcse, rhs_mcse or diff_mcse)")
    own = _terms_sd(rows, terms)
    if own:
        fac = q * spec.get("rhs_factor", 1.0)
        joint = any(t.get("log_ratio_mcse") for t in terms)     # same replicates: covariance unknown
        return [a + fac * b if joint else math.hypot(a, fac * b) for a, b in zip(lhs, own)], \
            "the terms' analytic_mcse, added up"
    return lhs, "none declared"


def _terms_sd(rows, terms):
    """A bound for the error of the sum or max of the analytic terms, whatever their correlation."""
    own = [_col(rows, t["analytic_mcse"]) for t in terms if t.get("analytic_mcse")]
    return [sum(c[i] for c in own) for i in range(len(rows))] if own else None


def _implicit(spec):
    return [t["name"] for t in spec.get("terms", []) if t.get("constant") == "implicit"]


def check_envelope(rows, spec):
    env, hidden = spec.get("envelope"), _implicit(spec)
    claimed = spec.get("inequality", "expectation") != "probability"
    if hidden:
        return [_r("envelope", NOT_CHECKED, f"the constant of {', '.join(hidden)} is implicit, so the "
                   "right-hand side is not a stated number and there is no explicit inequality to check: "
                   "the ceiling of this bound is level T")]
    if not env:
        return [_r("envelope", NOT_CHECKED, "no envelope block: the inequality itself was not "
                   "checked, so no match level above T can be reached (for a theorem that bounds a "
                   "probability, set inequality)") if claimed else
                _r("envelope", NA, "the theorem bounds a probability: see exceedance")]
    # The theorem states factor * AGG(terms). With exact terms that is a known number; the RHS column is then
    # only compared with it (reconcile.rhs). Otherwise the column stands for it.
    lhs, rhs = _col(rows, env["lhs"]), _listed(rows, spec) if _exact(spec) else _col(rows, env["rhs"])
    n = len(rows)
    z = z_one_sided(spec.get("alpha", 0.05) / n)          # simultaneous over cells
    use = [i for i in range(n) if rhs[i] > 0]             # LHS/RHS is undefined at the other cells
    ratios = sorted(lhs[i] / rhs[i] for i in use) or [None]
    nums = {"cells": n, "tightness_min": ratios[0], "tightness_median": ratios[len(ratios) // 2],
            "tightness_max": ratios[-1], "ratio_undefined": [i for i in range(n) if i not in use]}
    out = []
    mc, nums["rhs_error"] = envelope_sd(rows, spec)
    if claimed and mc is None:
        out.append(_r("envelope", NOT_CHECKED, nums["rhs_error"], **nums))
    elif claimed:
        shown, uncertified = [], []
        for i, (l, m, r) in enumerate(zip(lhs, mc, rhs)):
            r += 1e-9 * abs(r)                            # rounding: an LHS without error may equal the bound
            if l - z * m > r:
                shown.append({"cell": i, "lhs": l, "lower": l - z * m, "rhs": r})
            elif l + z * m > r:
                uncertified.append({"cell": i, "lhs": l, "upper": l + z * m, "rhs": r})
        nums.update(violations_shown=shown, not_certified=uncertified)
        if shown:
            nums["run_again"] = [x["cell"] for x in shown]
            out.append(_r("envelope", FAIL, f"inequality violated beyond MC error at {len(shown)} of "
                          f"{n} cells (lower limit above RHS). Run the CONTRADICTED protocol and check "
                          "the strictness of the stated condition before concluding anything about "
                          "the theorem", **nums))
        elif uncertified:
            out.append(_r("envelope", WARN, f"{len(uncertified)} of {n} cells: upper limit above RHS "
                          "but no violation shown; precision too low to certify (reason code: "
                          "precision)", **nums))
        else:
            out.append(_r("envelope", PASS, f"LHS upper limit <= RHS at all {n} cells; this supports "
                          "the inequality, not the individual terms", **nums))
    else:
        out.append(_r("envelope", NA, "the theorem bounds a probability: see exceedance", **nums))
    # Is the bound within reach of the LHS anywhere? Judged by simultaneous limits of LHS - q * RHS:
    # the largest of many noisy ratios is no evidence.
    q = spec.get("min_tightness", 0.1)
    sd, why = envelope_sd(rows, spec, q)
    if sd is None or not use:
        return out + [_r("envelope.tightness", NOT_CHECKED, why if use else "RHS is not positive at any cell")]
    gap = {i: lhs[i] - q * rhs[i] for i in use}
    top = f"largest LHS/RHS {ratios[-1]:.3g}, min_tightness {q:g}"
    if any(gap[i] - z * sd[i] >= 0 for i in use):
        verdict = (PASS, f"LHS/RHS is shown to reach min_tightness ({top})")
    elif all(gap[i] + z * sd[i] < 0 for i in use):
        verdict = (WARN, f"LHS/RHS stays below min_tightness at every cell ({top}): valid as an inequality, "
                         "but its constant is not matched, so no term-level match is claimed")
    else:
        verdict = (WARN, f"undecided whether LHS/RHS reaches min_tightness ({top}) (reason code: precision)")
    return out + [_r("envelope.tightness", *verdict, tightness_max=ratios[-1])]


def _agreement(gap, sd, size, size_sd, tol, alpha, rounding=1e-9):
    """Equivalence of a difference to 0 within the share tol of a size, at every cell, simultaneous intervals.

    The size is an estimate as well: a pass lies inside the tolerance at its lower limit, a failure outside
    the tolerance at its upper limit. Returns (worst status, its cells, cells where exact equality is rejected).
    """
    z = z_one_sided(alpha / (2 * len(gap)))
    st = []
    for g, s, b, e in zip(gap, sd, size, size_sd):
        inner, outer = ((tol + 1e-9) * max(0.0, abs(b) + side * z * e) for side in (-1, 1))
        st.append(PASS if abs(g) + z * s <= inner else FAIL if abs(g) - z * s > outer else WARN)
    worst = _worst(st)
    return (worst, [] if worst == PASS else [i for i, s in enumerate(st) if s == worst],
            [i for i, (g, s, b) in enumerate(zip(gap, sd, size)) if abs(g) > z * s + rounding * abs(b)])


def _reconciled(cid, what, basis, tol, found):
    """Result line for a difference of two estimates."""
    worst, cells, unequal = found
    return _r(cid, worst,
              {PASS: f"{what} within {tol:g} at every cell ({basis})",
               WARN: f"undecided at {len(cells)} cells whether {what} within {tol:g} ({basis}; reason code: "
                     "precision)",
               FAIL: f"not true that {what} within {tol:g}: excluded at {len(cells)} cells ({basis})"}[worst],
              cells=cells, exact_equality_rejected=unequal, **({"run_again": cells} if worst == FAIL else {}))


def _reconcile_rhs(rows, spec):
    """The RHS column against factor * AGG(terms): an algebraic identity, or two estimates of ONE number."""
    env, tols, fac = spec["envelope"], spec.get("tolerances", {}), spec.get("rhs_factor", 1.0)
    tol, rtol, given = tols.get("reconcile", 1e-6), tols.get("rhs", 0.05), spec.get("rhs_diff_mcse")
    rhs, listed, own = _col(rows, env["rhs"]), _listed(rows, spec), _terms_sd(rows, spec["terms"])
    bad = [i for i, (a, b) in enumerate(zip(rhs, listed)) if not _same([a], [b], tol)]
    what = f"RHS equals {fac} * {spec.get('aggregator', 'sum')}(analytic terms)"
    simulated = not _exact(spec) or env.get("rhs_mcse") or env.get("diff_mcse")
    if not given and not bad:
        return _r("reconcile.rhs", PASS, f"{what} at every cell" + (
            f" to {tol:g}, so the column is taken as computed from the terms. If the two are separate estimates, give "
            "rhs_diff_mcse" if simulated else ""), cells=[])
    if not given and not simulated:
        return _r("reconcile.rhs", FAIL, f"not true that {what} ({len(bad)} cells): the listed terms are not the stated "
                  "bound", cells=bad)
    if not given and (env.get("diff_mcse") or _undeclared(spec)):
        return _r("reconcile.rhs", NOT_CHECKED, f"not numerically true that {what} ({len(bad)} cells), and the error of "
                  "the difference is not identified: give rhs_diff_mcse, the MCSE of RHS - factor * AGG(terms)",
                  cells=bad)
    zero = [0.0] * len(rows)
    own = [fac * v for v in own] if own else zero
    err = _col(rows, env["rhs_mcse"]) if env.get("rhs_mcse") else zero
    sd = _col(rows, given) if given else [a + b for a, b in zip(own, err)]     # at most, whatever the correlation
    # The tolerance is a share of the RHS, which has an error of its own.
    size, size_sd = rhs, None
    if not _undeclared(spec):
        size, size_sd = listed, own
    elif env.get("rhs_mcse"):
        size_sd = err
    elif env.get("lhs_mcse") and env.get("diff_mcse"):                         # R = L - (L - R)
        size_sd = [a + b for a, b in zip(_col(rows, env["lhs_mcse"]), _col(rows, env["diff_mcse"]))]
    found = _agreement([a - b for a, b in zip(rhs, listed)], sd, size, size_sd or zero, rtol,
                       spec.get("alpha", 0.05), tol)
    if found[2]:
        return _r("reconcile.rhs", FAIL, f"not true that {what}: excluded at {len(found[2])} cells by the Monte Carlo error "
                  "of the difference. Both estimate one number, so a formula, a factor or a declared error is wrong",
                  cells=found[2], run_again=found[2])
    if not size_sd:
        return _r("reconcile.rhs", NOT_CHECKED, "the tolerance is a share of the RHS, whose own error is not identified: "
                  "give rhs_mcse, or lhs_mcse besides diff_mcse")
    return _reconciled("reconcile.rhs", what, "Monte Carlo error of the difference", rtol, found)


def check_reconcile(rows, spec):
    terms, env, kind = spec.get("terms", []), spec.get("envelope"), spec.get("inequality", "expectation")
    how, tols, alpha = spec.get("aggregator", "sum"), spec.get("tolerances", {}), spec.get("alpha", 0.05)
    tol, cells = tols.get("reconcile", 1e-6), range(len(rows))
    out = [_reconcile_rhs(rows, spec) if env and terms else
           _r("reconcile.rhs", NOT_CHECKED, "needs an envelope block and at least one term")]
    if len(terms) > 1 and kind != "expectation":
        out.append(_r("reconcile.lhs" if kind == "probability" else "reconcile.probability", NOT_CHECKED,
                      "the components of a probability bound are quantiles, which do not add up: reconcile the "
                      "LHS replicate by replicate outside this tool and attach the result"))
        if kind == "probability":
            return out
    if not (env and terms and spec.get("lhs_additive", True)):
        return out + [_r("reconcile.lhs", NA if not spec.get("lhs_additive", True) else NOT_CHECKED,
                         "LHS reconciliation not requested or no envelope; a term-level claim "
                         "(TL) cannot be reached without it")]
    lhs = _col(rows, env["lhs"])
    meas = [_col(rows, t["measured"]) for t in terms]
    gap = [lhs[i] - _agg([m[i] for m in meas], how) for i in cells]
    hint = ": components overlap, omit a piece, or cross terms exist (measure the cross term as its own component)"
    if spec.get("lhs_diff_mcse"):
        # MCSE of LHS - AGG(components) from replicate-level data: both sides come from the same
        # replicates, so a sum of squared MCSEs would be wrong. For 'max' this needs a bootstrap anyway.
        ltol = tols.get("lhs", 0.05)
        size_sd = envelope_sd(rows, spec)[0] if _exact(spec) else None        # exact terms: the error of the LHS
        if env.get("lhs_mcse"):
            size_sd = _col(rows, env["lhs_mcse"])
        if not size_sd:
            return out + [_r("reconcile.lhs", NOT_CHECKED, "the tolerance is a share of the LHS, whose own error is not "
                             "identified: give lhs_mcse")]
        res = _reconciled("reconcile.lhs", f"LHS equals {how}(measured components)",
                          "replicate-level MCSE of the difference", ltol,
                          _agreement(gap, _col(rows, spec["lhs_diff_mcse"]), lhs, size_sd, ltol, alpha))
        res["detail"] += hint if res["status"] == FAIL else ""
        return out + [res]
    if spec.get("lhs_identity"):
        # LHS is computed on the same replicates by an exact algebraic split (sum only)
        if how != "sum":
            return out + [_r("reconcile.lhs", NOT_CHECKED,
                             "lhs_identity is valid for an exact additive split only; for 'max' "
                             "supply lhs_diff_mcse")]
        bad = [i for i in cells if abs(gap[i]) > tol * max(abs(lhs[i]), 1e-300)]
        return out + [_r("reconcile.lhs", FAIL if bad else PASS,
                         f"LHS != sum(measured components) at {len(bad)} cells (declared an exact identity on "
                         f"shared replicates){hint}" if bad else
                         "measured components reconstruct the LHS at every cell (exact identity on shared "
                         "replicates)", cells=bad)]
    return out + [_r("reconcile.lhs", NOT_CHECKED,
                     "LHS reconciliation needs lhs_identity (exact additive split on the "
                     "same replicates) or lhs_diff_mcse (replicate-level MCSE of the "
                     "difference); independent-sum MCSE is not valid for correlated "
                     "components, so it is not used")]


def check_term_inequality(rows, spec, term, window):
    """The explicit inequality of one term, at every cell: `fit_min` is a window for the fits only.

    An excess over the stated value that is beyond Monte Carlo error fails either kind of term. An upper
    term must also be certified at or below its stated value. An attained term scatters around it, so only
    a cell outside the fits needs a certificate, at 1 + the ratio tolerance. Its cells are also judged
    together, whether or not they enter the fits: the mean ratio has the other half of the level. When no
    cell lies above its value, the mean does not either, so a large mean shows an excess that no single cell
    shows. The cells are taken as independent, as in the fits, and count equally, the exact ones too: a weight
    from the estimated error is tied to the estimate, and for a loss with a long left tail it lifts the mean
    above a true bound.
    """
    name, n = term["name"], len(rows)
    upper = term.get("claim", "attained") == "upper"
    cap = 1.0 if upper else 1.0 + spec.get("tolerances", {}).get("ratio", 0.10)
    z = z_one_sided(spec.get("alpha", 0.05) / (n if upper else 2 * n))
    meas, mse, ana = _col(rows, term["measured"]), _col(rows, term["measured_mcse"]), _col(rows, term["analytic"])
    a_mse = _col(rows, term["analytic_mcse"]) if term.get("analytic_mcse") else [0.0] * n
    paired = _col(rows, term["log_ratio_mcse"]) if term.get("log_ratio_mcse") else None
    # of the term itself; and for an exact component, which may have been computed as a difference, a few units in the
    # last place of the sum of the terms
    rounding = [1e-9 * a + (0.0 if s else 1e-15 * abs(v)) for a, s, v in zip(ana, mse, _listed(rows, spec))]

    def excess(i, c):
        """(measured - c * stated, its standard error), as a log ratio for a joint simulation. A value of 0 has no
        logarithm. The difference then has at most the sum of the two errors, and is undecided when that of the stated
        value is not given: a simulated 0 may be the value of a rare event that no replicate has met."""
        if paired and ana[i] and meas[i] > 0:
            return math.log(meas[i] / (c * ana[i])) - 1e-9, paired[i]
        if paired and not term.get("analytic_mcse"):
            return 0.0, 1.0
        u, v = mse[i], c * a_mse[i]
        return meas[i] - c * ana[i] - rounding[i], u + v if paired else math.hypot(u, v)

    shown, undecided = [], []
    for i in range(n):
        x, s = excess(i, 1.0)
        if x - z * s > 0:
            shown.append(i)
        elif upper or i not in window:
            x, s = excess(i, cap)
            if x + z * s > 0:
                undecided.append(i)
    ratios = sorted(m / a for m, a in zip(meas, ana) if a > 0) or [float("nan")]
    limit = "its stated value" if upper else f"{cap:g} times its stated value"

    def ratio(i):
        """(measured/stated of cell i, its standard error). Where the stated value is an estimate too, the bias of the ratio
        r is taken off, to second order r v^2 - c. Here u and v are the errors of the two and c is their covariance,
        relative to the stated value: 0 for separate runs, and in a joint simulation known from the error s of log r.
        Without v the largest possible bias is taken, as the relative errors of the two differ by at most s."""
        r, u, v = meas[i] / ana[i], mse[i] / ana[i], a_mse[i] / ana[i]
        if not paired or r <= 0:
            return r * (1 - v * v), math.hypot(u, r * v)
        s = paired[i]
        c = max(-u * v, min(u * v, (u * u / r + r * (v * v - s * s)) / 2))
        return r - (r * v * v - c if term.get("analytic_mcse") else u * s + r * s * s), r * s

    together, again = None, shown
    if not upper and not shown:
        use = [i for i in range(n) if ana[i] > 0]
        if use:
            all_of = [ratio(i) for i in use]
            mean = sum(r - rounding[i] / ana[i] for (r, _), i in zip(all_of, use)) / len(use)
            low = mean - z_one_sided(spec.get("alpha", 0.05) / 2) * math.hypot(*(s for _, s in all_of)) / len(use)
            if low > 1:
                together, again, undecided = (f"no single cell shows it, all {len(use)} cells together do (mean ratio {mean:.4g}, "
                                              f"lower limit {low:.4g})"), use, []
    status = FAIL if again else WARN if undecided else PASS if upper or len(window) < n else NA
    return _t(name, "upper", status,
              {FAIL: "measured term above its stated value" + (
                         f": {together}" if together else f" beyond MC error at {len(shown)} of {n} cells")
                     + ("" if upper else ". A value that holds only up to a factor 1 + o(1) is no explicit constant: "
                                         "give the remainder its own term, or declare the constant implicit"),
               WARN: f"{len(undecided)} cells cannot be certified below {limit} (reason code: precision)",
               PASS: ("measured term at or below its stated value at every cell" if upper else
                      f"no measured term above its stated value beyond MC error, and at most {limit} at every cell "
                      "outside the fits") + f"; median ratio {ratios[len(ratios) // 2]:.3g} (empirical tightness)",
               NA: "no single cell shows a measured term above its stated value; every cell enters the fits, which "
                   "decide"}[status],
              cells=[{"cell": i, **{p: float(rows[i][p]) for p in spec["params"]}, "measured": meas[i],
                      "stated": ana[i]} for i in shown or undecided], **({"run_again": again} if again else {}))


def check_term(rows, spec, term):
    name, params = term["name"], list(spec["params"])
    alpha = spec.get("alpha", 0.05)
    tols = spec.get("tolerances", {})
    rtol, stol, etol = tols.get("ratio", 0.10), tols.get("slope", 0.10), tols.get("exponent", 0.15)
    upper, implicit = term.get("claim", "attained") == "upper", term.get("constant", "explicit") == "implicit"
    fit_min = spec.get("fit_min", {})
    off = [i for i, v in enumerate(_col(rows, term["analytic"])) if v == 0]     # switched off: no logarithm
    keep = [i for i, r in enumerate(rows) if i not in off and all(float(r[p]) >= v for p, v in fit_min.items())]
    sub = [rows[i] for i in keep]
    n = len(sub)
    out = [] if implicit else [check_term_inequality(rows, spec, term, set(keep))]

    def fitted(some):
        """The results of the fits. All of their cells show a difference together, so all of them are run again."""
        for c in some:
            if c["status"] == FAIL:
                c["numbers"].setdefault("run_again", keep)              # `upper` names its own cells
        return some
    if fit_min or off:
        why = ([f"fit_min={fit_min}"] if fit_min else []) + ([f"a stated value of 0 at {len(off)} cells"] if off else [])
        out.append(_t(name, "fit_window", PASS if n else NOT_CHECKED,
                      f"the fits use {n} of {len(rows)} cells ({', '.join(why)}); the stated inequalities "
                      "are checked at every cell", excluded=[i for i in range(len(rows)) if i not in keep]))
    meas, mse, ana = _col(sub, term["measured"]), _col(sub, term["measured_mcse"]), _col(sub, term["analytic"])
    if any(m <= 0 for m in meas):
        return out + [_t(name, "positivity", NOT_CHECKED if upper else FAIL,
                         "the fits need positive measured values wherever the analytic term is positive")]
    # A weighted fit needs an error. A value without one counts as known to 1%: a departure from the formula that does
    # not matter for the band is then no lack of fit.
    exact, nominal = [i for i, s in enumerate(mse) if s == 0], min(0.01, rtol / 10)
    mse = [s or nominal * m for s, m in zip(mse, meas)]

    # analytic uncertainty
    a_mse = paired = None
    if term.get("log_ratio_mcse"):
        paired = _col(sub, term["log_ratio_mcse"])
        exact = [i for i in range(n) if i in exact or paired[i] == 0]
        paired = [s or nominal for s in paired]
        out.append(_t(name, "analytic", PASS, "error of the log ratio given at replicate level "
                      "(log_ratio_mcse), covariance of the two terms included"))
    elif term.get("analytic_mcse"):
        a_mse = _col(sub, term["analytic_mcse"])
        out.append(_t(name, "analytic", PASS, "analytic term's own error included via analytic_mcse "
                      "(assumed independent of the measured error)"))
    elif term.get("analytic_exact"):
        out.append(_t(name, "analytic", PASS, "analytic term declared exact"))
    else:
        out.append(_t(name, "analytic", WARN, "analytic term's own error is not declared "
                      "(analytic_exact, analytic_mcse or log_ratio_mcse): ratio intervals ignore it, so "
                      "TL cannot pass"))

    # path variables: one that is constant on the grid cannot be fitted, and its effect stays untested
    logs = _axes(spec, sub)
    fit_params = [p for p in params if n and max(logs[p]) - min(logs[p]) > 1e-9]
    constant = [p for p in params if p not in fit_params]
    untested = [p for p in constant if p not in term.get("independent_of", [])]
    k = 1 + len(fit_params)
    if n - k < 1 or not fit_params:
        return out + [_t(name, "grid", NOT_CHECKED,
                         f"{n} cells cannot fit {k} coefficients with a residual degree of freedom "
                         "(reason code: grid)")]
    means = {p: sum(logs[p]) / n for p in fit_params}
    ratio_y = [math.log(m / a) for m, a in zip(meas, ana)]

    def ratio_fit(ix, ps):
        cols = [[1.0] * len(ix)] + [[logs[p][i] - means[p] for i in ix] for p in ps]
        y = [ratio_y[i] for i in ix]
        if paired:
            return wls(cols, y, [paired[i] for i in ix])
        return wls_two_stage(cols, y, [mse[i] for i in ix], [math.log(ana[i]) for i in ix],
                             [a_mse[i] / ana[i] if a_mse else 0.0 for i in ix])

    try:
        beta, cov, df, chi2r, rss = ratio_fit(range(n), fit_params)
    except ValueError as e:
        return out + [_t(name, "grid", NOT_CHECKED,
                         f"design is degenerate ({e}); path variables are collinear on this grid "
                         "(reason code: grid)")]

    # lack of fit is reported on its own and is never absorbed silently
    p_fit = sc.p_from_chi2(rss, df) if df > 0 else 1.0
    crooked = p_fit < 0.01
    ratio = sorted(meas[i] / ana[i] for i in exact)
    known = (f"; {len(exact)} of the {n} cells have no Monte Carlo error, measured/analytic lies between {ratio[0]:.6g} and "
             f"{ratio[-1]:.6g} there, and they enter the fits with a relative error of {nominal:g}") if exact else ""
    out.append(_t(name, "fit", WARN if crooked else PASS,
                  ("residual scatter of the log ratio exceeds the stated MCSE (lack of fit, "
                   f"reduced chi-square {chi2r:.2f}); " +
                   ("the growth check below judges the outer half of every arm" if upper else
                    "the intervals below are inflated, so a PASS is less credible and the term's form "
                    "should be re-examined") if crooked else
                   "residual scatter consistent with stated MCSE") + known, reduced_chi2=chi2r, p_lack_of_fit=p_fit))

    # form. Attained: no drift of the ratio in any path variable (equivalence to 0 within the slope
    # tolerance). Upper: no growth of the ratio along the path; a falling ratio agrees with a bound.
    drift, st = {}, []
    if upper:
        shown_as = {p: dict(zip(logs[p], _col(sub, p))) for p in params}
        out.append(_growth(name, spec, logs, fit_params, untested, ratio_fit, (beta, cov, df), crooked, stol, shown_as))
    else:
        tq_c = t_quantile_two_sided(alpha / len(fit_params), df)          # simultaneous slopes
        for j, p in enumerate(fit_params, start=1):
            half = tq_c * math.sqrt(cov[j][j])
            drift[p] = {"est": beta[j], "lo": beta[j] - half, "hi": beta[j] + half}
            st.append(_equiv(beta[j] - half, beta[j] + half, 0.0, stol))
        bad = [p for p, s in zip(fit_params, st) if s != PASS]
        status = NOT_CHECKED if untested and _worst(st) != FAIL else _worst(st)
        out.append(_t(name, "form", status,
                      {PASS: f"ratio measured/analytic shows no drift beyond +/-{stol} in "
                             + ", ".join(fit_params),
                       WARN: "drift not excluded at this precision for " + ", ".join(bad) +
                             " (reason code: precision)",
                       FAIL: "ratio drifts beyond tolerance with " + ", ".join(bad) +
                             ": dependence on that variable is not the stated one",
                       NOT_CHECKED: _UNTESTED.format(", ".join(untested))}[status],
                      drift_slopes=drift, constant_on_grid=constant))

    # level: grid-centre ratio against 1 within the ratio tolerance (equivalence)
    half0 = t_quantile_two_sided(alpha, df) * math.sqrt(cov[0][0])
    lo_c, hi_c = beta[0] - half0, beta[0] + half0
    centre = {"est": math.exp(beta[0]), "lo": math.exp(lo_c), "hi": math.exp(hi_c)}
    if implicit:
        out.append(_t(name, "constant", WARN,
                      f"implicit constant ESTIMATED at {centre['est']:.4g} "
                      f"[{centre['lo']:.4g}, {centre['hi']:.4g}] at the grid centre. An estimate, "
                      "never a verification; check stability across path variables (form) and "
                      "DGP families", centre_ratio=centre))
    elif not upper:
        s = _equiv(lo_c, hi_c, 0.0, math.log(1 + rtol))
        out.append(_t(name, "constant", s,
                      {PASS: f"grid-centre ratio interval within a factor 1+{rtol:g} of 1",
                       WARN: f"ratio {centre['est']:.4g} [{centre['lo']:.4g}, {centre['hi']:.4g}] not "
                             f"decidable against a factor 1+{rtol:g} of 1 (reason code: precision)",
                       FAIL: f"ratio {centre['est']:.4g} [{centre['lo']:.4g}, {centre['hi']:.4g}] "
                             f"entirely outside a factor 1+{rtol:g} of 1: constant or form is off"}[s],
                      centre_ratio=centre))
    return fitted(out + [_exponents(name, spec, term, logs, fit_params, meas, mse, etol)])


def _axes(spec, rows):
    """{path variable: its coordinate in the fits, for every cell}: the log, or for a signed variable its place on the
    grid, 0 at the lower end and 1 at the upper one."""
    out = {}
    for p in spec["params"]:
        x = _col(rows, p)
        lo, size = min(x, default=0.0), max(x, default=0.0) - min(x, default=0.0) or 1.0
        out[p] = [(v - lo) / size for v in x] if p in spec.get("signed", []) else [math.log(v) for v in x]
    return out


_UNTESTED = ("the form in {} is untested: it does not vary on this grid (reason code: grid). Vary it, or list "
             "it in independent_of when the bound anatomy says that the term does not depend on it")


def _growth(name, spec, logs, fit_params, untested, ratio_fit, whole, crooked, stol, shown_as):
    """One-sided form check of an upper term: does measured/analytic grow along a path?

    A path variable increases unless it is listed in `decreasing`. A signed one has no direction and is left to
    the inequality; the other paths are followed at each of its values. When one straight line does not fit
    the log ratio, every arm is judged by itself: the cells that differ in one path variable only, in the
    outer half of their path. An arm that follows no line either is judged by the slopes between its
    neighbouring cells. Growth on one arm is then not averaged away, a ratio that falls and then rises is
    seen, and one that rises and then levels off below the stated value passes. Growth never fails a term.
    The inequality is judged cell by cell (`upper`), and a valid bound can have a ratio that rises towards 1.
    """
    alpha, falling, signed = spec.get("alpha", 0.05), spec.get("decreasing", []), spec.get("signed", [])
    if not crooked:
        beta, cov, df = whole
        lines, no_arm = [(p, p, beta[j], cov[j][j]) for j, p in enumerate(fit_params, start=1) if p not in signed], []
        crit = t_quantile_two_sided(min(1.0, 2 * alpha / max(1, len(lines))), df)        # one-sided limits
    else:
        lines, no_arm = _arm_slopes(logs, [p for p in fit_params if p not in signed], falling, ratio_fit, shown_as)
        crit = z_one_sided(alpha / max(1, len(lines)))                 # the declared errors, simultaneous over all slopes
    slopes, grows, unsure = {}, [], []
    for label, p, slope, var in lines:
        slope, half = -slope if p in falling else slope, crit * math.sqrt(var)
        slopes[label] = {"est": slope, "lo": slope - half, "hi": slope + half}
        if slope + half > stol:
            (grows if slope - half > stol else unsure).append(label)

    def some(labels):
        return ", ".join(labels[:5]) + (f" and {len(labels) - 5} more" if len(labels) > 5 else "")

    said = ([f"measured/analytic grows along {some(grows)}: no violation as long as every cell stays below, but the grid "
             "does not show where the growth ends. Extend the path (reason code: grid)"] if grows else []) \
        + ([f"growth of measured/analytic not excluded for {some(unsure)} (reason code: precision)"] if unsure else []) \
        + ([f"growth of measured/analytic cannot be judged for {some(no_arm)}: one line does not fit all cells, and no two "
            "cells differ in that variable only (reason code: grid)"] if no_arm else []) \
        + ([_UNTESTED.format(", ".join(untested))] if untested else [])
    aside = [p for p in fit_params if p in signed]
    held = f"ratio measured/analytic does not grow by more than slope {stol} along any " + (
        "arm (outer half)" if crooked else "path") + "; an upper term is not a matched one"
    return _t(name, "form", WARN if grows or unsure or no_arm else NOT_CHECKED if untested else PASS if lines else NA,
              "; ".join((said or [held] * bool(lines)) + ([f"{', '.join(aside)} has no direction of growth, so only the "
                                                          "inequality judges its cells"] if aside else [])), growth_slopes=slopes)


def _arm_slopes(logs, fit_params, falling, ratio_fit, shown_as):
    """([(label, variable, slope of the log ratio, its variance)], variables without an arm).

    One slope for the outer half of every arm, or one per pair of neighbouring values where the arm follows no
    line. The variances come from the declared errors: `wls` widens for a lack of fit, which is undone here.
    """
    out, no_arm = [], []
    for p in fit_params:
        others, arms = [q for q in logs if q != p], {}
        for i, v in enumerate(logs[p]):
            arms.setdefault(tuple(logs[q][i] for q in others), {}).setdefault(v, []).append(i)
        arms, before = {at: cells for at, cells in arms.items() if len(cells) > 1}, len(out)
        for at, cells in arms.items():
            path = sorted(cells, reverse=p in falling)
            outer = path[min(len(path) // 2, len(path) - 2):]
            label = p + (" at (" + ", ".join(f"{q}={shown_as[q][v]:g}" for q, v in zip(others, at)) + ")" if at else "")

            def slope(values):
                beta, cov, df, chi2r, rss = ratio_fit([i for v in values for i in cells[v]], [p])
                return beta[1], cov[1][1] / max(1.0, chi2r), sc.p_from_chi2(rss, df) if df > 0 else 1.0
            try:
                b, var, p_fit = slope(outer)
                if p_fit >= 0.01:
                    out.append((label, p, b, var))
                else:
                    out += [(f"{label} from {shown_as[p][u]:g} to {shown_as[p][v]:g}", p, *slope((u, v))[:2])
                            for u, v in zip(outer, outer[1:])]
            except ValueError:                                         # two values that cannot be told apart
                continue
        if len(out) == before:
            no_arm.append(p)
    return out, no_arm


def _exponents(name, spec, term, logs, fit_params, meas, mse, etol):
    """Exponent vector: equivalence of each fitted exponent to the claimed one.

    Every path variable is declared once: a power (`exponents`), no dependence (`independent_of`, power
    0) or another form (`form_only`, which enters the regression by levels, not as a power).
    """
    n, upper = len(meas), term.get("claim", "attained") == "upper"
    other = term.get("form_only", {})
    claimed = {**term.get("exponents", {}), **{p: 0 for p in term.get("independent_of", [])}}
    undeclared = [p for p in spec["params"] if p not in claimed and p not in other]
    miss = [p for p in term.get("exponents", {}) if p not in fit_params]
    powers = [p for p in fit_params if p not in other]
    target = [p for p in powers if p in claimed]
    if upper and not target or not undeclared and not miss and not target:
        return _t(name, "exponents", NA, "upper-bound term: no exponent is matched" if upper else
                  "no path variable enters as a power: " + "; ".join(f"{p}: {r}" for p, r in other.items()))
    levels = [tuple(logs[p][i] for p in fit_params if p in other) for i in range(n)]
    cols = [[1.0] * n] + [logs[p] for p in powers] + \
           [[1.0 if v == level else 0.0 for v in levels] for level in sorted(set(levels))[1:]]
    res, st, chi2r = {}, {}, None
    if n - len(cols) >= 1:
        try:
            b, c, df, chi2r, _ = wls_two_stage(cols, [math.log(m) for m in meas], mse, [0.0] * n, [0.0] * n)
        except ValueError:
            miss = miss or target
        else:
            tq = t_quantile_two_sided(spec.get("alpha", 0.05) / max(1, len(target)), df)
            for p in target:
                j = 1 + powers.index(p)
                half = tq * math.sqrt(c[j][j])
                res[p] = {"est": b[j], "lo": b[j] - half, "hi": b[j] + half, "claimed": claimed[p]}
                st[p] = _equiv(b[j] - half, b[j] + half, claimed[p], etol)
    else:
        miss = miss or target
    if upper:
        return _t(name, "exponents", NA, "upper-bound term: the fitted exponents are reported, not matched",
                  exponents=res, reduced_chi2=chi2r)
    worst = _worst(list(st.values()))
    if worst != FAIL and (undeclared or miss):
        return _t(name, "exponents", NOT_CHECKED,
                  "; ".join((["nothing is claimed for " + ", ".join(undeclared) + " (give its power in exponents, "
                              "list it in independent_of, or name its form in form_only)"] if undeclared else [])
                            + (["claimed exponent cannot be fitted on this grid for " + ", ".join(miss)
                                + " (reason code: grid)"] if miss else [])), exponents=res)
    badp = ", ".join(p for p, s in st.items() if s != PASS)
    return _t(name, "exponents", worst,
              {PASS: f"every fitted exponent interval lies inside its tolerance band, claimed +/-{etol}"
                     + (" (form only: " + "; ".join(f"{p}: {r}" for p, r in other.items()) + ")" if other else ""),
               WARN: f"claimed exponent not decidable within the tolerance for {badp} (reason code: "
                     "grid/precision)",
               FAIL: f"interval entirely outside the tolerance band of the claimed exponent for {badp}"}[worst],
              exponents=res, reduced_chi2=chi2r)


def check_shares(rows, spec):
    terms = spec.get("terms", [])
    if len(terms) < 2:
        return [_r("shares", NA, "fewer than two terms")]
    how = spec.get("aggregator", "sum")
    ana = {t["name"]: _col(rows, t["analytic"]) for t in terms}
    ms, iso = spec.get("min_share", 0.05), spec.get("isolation_ratio", 10)
    nrow = len(rows)
    table, sts = {}, []
    for t in terms:
        k = t["name"]
        share, dom = [], []
        for i in range(nrow):
            others = [ana[o][i] for o in ana if o != k]
            tot = _agg([ana[o][i] for o in ana], how)
            share.append(ana[k][i] / tot if tot else 0.0)
            ref = _agg(others, how)
            if ana[k][i] > 0:                          # a cell without the term cannot isolate it
                dom.append(ana[k][i] / ref if ref > 0 else float("inf"))
        top = max(dom, default=0.0)
        exercised, isolated = max(share) >= ms, top >= iso
        declared = t.get("isolated_by", "none") in ("component", "switch-off")
        table[k] = {"max_share": max(share), "max_dominance_ratio": top if math.isfinite(top) else "infinite",
                    "isolated_by": t.get("isolated_by", "none")}
        if not exercised:
            sts.append((k, FAIL, "never exercised (share below min_share in every cell)"))
        elif isolated or declared:
            sts.append((k, PASS, ""))
        else:
            sts.append((k, WARN, f"exercised but never dominant by {iso}x and no isolating device "
                                 "declared; its constant and form are confounded with other terms"))
        table[k]["status"] = sts[-1][1]
    worst = _worst([s for _, s, _ in sts])
    msgs = [f"{k}: {m}" for k, s, m in sts if s != PASS]
    return [_r("shares", worst, "; ".join(msgs) if msgs else
               f"every term exercised and isolated (dominance >= {iso}x in some cell, or by design)",
               shares=table)]


def check_exceedance(rows, spec):
    ex = spec.get("exceedance")
    if not ex:
        if spec.get("inequality", "expectation") == "expectation":
            return [_r("exceedance", NA, "no exceedance block in spec")]
        return [_r("exceedance", NOT_CHECKED, "the theorem bounds a probability, and the spec has no "
                   "exceedance block")]
    cnt, bb = _col(rows, ex["count"]), _col(rows, ex["B"])
    delta, alpha = ex["delta"], spec.get("alpha", 0.05) / max(1, len(rows))
    fails, others = [], []
    for i, (x, b) in enumerate(zip(cnt, bb)):
        x, b = int(x), int(b)
        if not (0 <= x <= b) or b <= 0:
            return [_r("exceedance", FAIL, f"invalid counts at cell {i}: X={x}, B={b}")]
        lo, up = cp_lower(x, b, alpha), cp_upper(x, b, alpha)
        cell = {"cell": i, "x": x, "B": b, "lower": lo, "upper": up}
        if lo > delta:
            fails.append(cell)
        elif up > delta:
            others.append(cell)
    if fails:
        return [_r("exceedance", FAIL, f"{len(fails)} cells: exceedance probability shown to be above "
                   f"delta={delta} (lower limit above delta)", cells=fails)]
    if others:
        return [_r("exceedance", WARN, f"{len(others)} cells cannot certify exceedance <= delta={delta}"
                   " at this B (reason code: precision); not a violation", cells=others)]
    return [_r("exceedance", PASS, f"Clopper-Pearson upper limit <= delta={delta} at all cells")]


def check_match_level(checks, spec):
    """Mechanical level from structured results (never from parsing ids).

    E  : the stated inequality PASS. That is the envelope for an expectation bound (with the exceedance
    block too when there is one), the exceedance check for a probability bound, both when the theorem
    states both. The right-hand side must be the stated one: a FAIL of reconcile.rhs blocks E, and so does
    anything but a PASS when a term is not exact and the envelope therefore used the RHS column. A
    probability bound with several terms stops here, alone or with `both`: quantiles do not add up.
    TL-candidate: E, a bound that is not too loose (envelope.tightness), RHS and LHS
    reconciliation PASS, shares PASS, and for every term every required check PASS. Attained: analytic,
    fit, form, constant, exponents, and the term's inequality at the cells outside the fit window.
    Upper: analytic, form (no growth) and the inequality at every cell; such a term is reported as an
    upper-bound only, not as matched. A missing check counts as not PASS.
    An implicit constant is only estimated. The right-hand side is then not a stated number, so neither
    E nor TL can be reached and the ceiling of the claim is T, whatever its explicit terms reach.
    """
    req, kind = spec.get("required_level", "TL"), spec.get("inequality", "expectation")
    st = {"reconcile.probability": [NA]}
    for c in checks:
        st.setdefault(c["id"], []).append(c["status"])

    def ok(cid, allow=(PASS,)):
        v = st.get(cid)
        return bool(v) and all(x in allow for x in v)

    shares = next((c["numbers"].get("shares", {}) for c in checks if c["id"] == "shares"), {})
    state, missing = {}, []
    for t in spec.get("terms", []):
        n, implicit = t["name"], t.get("constant", "explicit") == "implicit"
        upper = t.get("claim", "attained") == "upper"
        need = [("analytic", (PASS,)), ("form", (PASS, NA) if upper else (PASS,))]         # NA: no path has a direction
        if upper:
            need.append(("upper", (PASS,)))
        else:
            need += [("fit", (PASS,)), ("exponents", (PASS, NA))]
            if not implicit:
                need += [("constant", (PASS,)), ("upper", (PASS, NA))]
        lacking = [f"{n}.{c}" for c, allow in need if not ok(f"{n}.{c}", allow)]
        missing += lacking
        state[n] = ("not matched" if lacking else
                    "not isolated" if shares.get(n, {}).get("status", PASS) != PASS else
                    "constant only estimated" if implicit else
                    "upper-bound only" if upper else "matched")
    hidden = _implicit(spec)
    column = kind != "probability" and spec.get("terms") and not _exact(spec)
    need_e = [c for c, wanted in (("envelope", kind != "probability"),
                                  ("exceedance", kind != "expectation" or spec.get("exceedance")),
                                  ("reconcile.rhs", column or FAIL in st.get("reconcile.rhs", []))) if wanted]
    e_ok = not hidden and all(ok(c) for c in need_e)
    whole = [c for c, allow in (
        ("envelope.tightness", (PASS,)), ("reconcile.rhs", (PASS,)), ("reconcile.lhs", (PASS,)),
        ("reconcile.probability", (PASS, NA)), ("shares", (PASS, NA))) if not ok(c, allow)]
    reached = "TL-candidate" if e_ok and not whole and not missing else ("E" if e_ok else "none")
    terms = "" if not state else " Terms: " + "; ".join(f"{n} {s}" for n, s in state.items()) + "."
    if hidden:
        terms += (f" The constant of {', '.join(hidden)} is implicit, so the ceiling of this bound is T: "
                  "report every explicit term with its own result above and the implicit constants as estimates.")
    if reached == "TL-candidate" and kind == "expectation" and spec.get("exceedance") and len(state) > 1:
        terms += (" This is the level of the expectation bound. The probability in the exceedance block is checked as an "
                  "inequality only (level E).")
    if req == "T":
        return _r("match_level", NOT_CHECKED,
                  "required level T (trend) is assessed by Step 1C (weighted slope, local slopes, "
                  "normalized loss), not by this tool; nothing here can establish it." + terms,
                  reached=reached, required=req, terms=state)
    reached_ok = reached == "TL-candidate" or (req == "E" and reached == "E")
    unchecked = hidden or any(c not in st or NOT_CHECKED in st[c] for c in need_e)
    not_pass = [c for c in need_e if not ok(c)]
    not_pass += [c for c in whole + missing if c not in not_pass] if req == "TL" else []
    return _r("match_level", PASS if reached_ok else NOT_CHECKED if unchecked else WARN,
              f"mechanical level reached: {reached}; required: {req}. Trend level T (slope, local "
              "slopes, normalized loss) is assessed by Step 1C, not by this tool. A TL-candidate "
              "still needs the ledger judgment on every adequacy dimension." + terms
              + (f" Not PASS: {', '.join(not_pass)}." if not_pass else ""),
              reached=reached, required=req, terms=state)


_SPEC_KEYS = {"csv", "params", "alpha", "required_level", "inequality", "aggregator", "rhs_factor",
              "tolerances", "min_share", "isolation_ratio", "min_tightness", "fit_min", "decreasing", "signed", "true_zeros",
              "envelope", "rhs_diff_mcse", "lhs_additive", "lhs_identity", "lhs_diff_mcse", "terms",
              "exceedance"}
_TERM_KEYS = {"name", "analytic", "analytic_exact", "analytic_mcse", "measured", "measured_mcse",
              "log_ratio_mcse", "claim", "constant", "isolated_by", "exponents", "independent_of",
              "form_only"}


def validate(spec, rows):
    """Reject malformed input loudly; never truncate, coerce, or let NaN/inf through."""
    import re as _re

    def bad(msg):
        raise SystemExit(f"spec error: {msg}")

    def finite(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    def keys(where, obj, allowed, required=()):
        """A misspelt key would switch a check off without a word. A key that starts with _ is a comment."""
        if not isinstance(obj, dict):
            bad(f"{where} must be a JSON object")
        unknown = sorted(k for k in obj if k not in allowed and not k.startswith("_"))
        if unknown:
            bad(f"unknown key(s) in {where}: {', '.join(unknown)} (allowed: {', '.join(sorted(allowed))})")
        absent = [k for k in required if k not in obj]
        if absent:
            bad(f"{where} lacks {', '.join(absent)}")

    def columns(where, obj, names):
        """An empty or null name would drop an error column without a word."""
        for k in names:
            if k in obj and not (isinstance(obj[k], str) and obj[k]):
                bad(f"{where}: {k} must be the name of a column")

    def subset(where, value, of, what="path variables from params"):
        if not isinstance(value, list) or any(v not in of for v in value) or len(set(value)) != len(value):
            bad(f"{where} must be a list of different {what}")

    keys("the spec", spec, _SPEC_KEYS)
    if not isinstance(spec.get("params", []), list) or not all(isinstance(p, str) for p in spec.get("params", [])):
        bad("params must be a list of column names")
    if spec.get("aggregator", "sum") not in ("sum", "max"):
        bad("aggregator must be sum|max")
    if spec.get("required_level", "TL") not in ("T", "E", "TL"):
        bad("required_level must be T|E|TL")
    if spec.get("inequality", "expectation") not in ("expectation", "probability", "both"):
        bad("inequality must be expectation|probability|both")
    subset("decreasing", spec.get("decreasing", []), spec.get("params", []))
    signed = spec.get("signed", [])
    subset("signed", signed, spec.get("params", []))
    if set(signed) & set(spec.get("decreasing", [])):
        bad("a signed path variable has no direction, so it cannot be listed in decreasing as well")
    columns("the spec", spec, ("lhs_diff_mcse", "rhs_diff_mcse"))
    for key in ("tolerances", "fit_min"):
        if not isinstance(spec.get(key, {}), dict):
            bad(f"{key} must be a JSON object")
    if spec.get("lhs_identity") and spec.get("lhs_diff_mcse"):
        bad("give lhs_identity (exact split) or lhs_diff_mcse (two estimates), not both")
    terms = spec.get("terms", [])
    if not isinstance(terms, list):
        bad("terms must be a list")
    if (terms or spec.get("required_level", "TL") in ("T", "TL")) and not spec.get("params"):
        bad("params is required when terms are given or the required level is T/TL")
    for t in terms:
        keys(f"term {t.get('name', '?')}" if isinstance(t, dict) else "a term", t, _TERM_KEYS,
             ("name", "analytic", "measured", "measured_mcse"))
        columns(f"term {t['name']}", t, ("analytic", "measured", "measured_mcse", "analytic_mcse", "log_ratio_mcse"))
    names = [t["name"] for t in terms]
    if any(not isinstance(n, str) or not _re.fullmatch(r"[A-Za-z0-9_-]+", n) for n in names) \
            or len(set(names)) != len(names):
        bad("term names must be unique and match [A-Za-z0-9_-]+")
    for key in ("lhs_additive", "lhs_identity"):
        if key in spec and not isinstance(spec[key], bool):
            bad(f"{key} must be a JSON boolean")
    for key, lo, hi in (("alpha", 0.0, 1.0), ("min_share", 0.0, 1.0)):
        if key in spec and not (finite(spec[key]) and lo < spec[key] <= hi if key == "min_share"
                                else finite(spec[key]) and lo < spec[key] < hi):
            bad(f"{key} out of range")
    for key in ("isolation_ratio", "rhs_factor", "min_tightness"):
        if key in spec and not (finite(spec[key]) and spec[key] > 0):
            bad(f"{key} must be a positive finite number")
    if spec.get("min_tightness", 0.1) > 1:
        bad("min_tightness is a lower limit for max LHS/RHS and cannot exceed 1")
    known_tol = {"ratio", "slope", "exponent", "reconcile", "lhs", "rhs"}
    for k, v in spec.get("tolerances", {}).items():
        if k not in known_tol:
            bad(f"unknown tolerance '{k}' (allowed: {sorted(known_tol)})")
        if not (finite(v) and v > 0):
            bad(f"tolerance '{k}' must be a positive finite number")
        if k == "reconcile" and v > 1e-3:
            bad("tolerance 'reconcile' is for rounding (at most 1e-3); the difference of two estimates has lhs and rhs")
    for k, v in spec.get("fit_min", {}).items():
        if k not in spec.get("params", []):
            bad(f"fit_min key '{k}' is not in params")
        if not finite(v):
            bad(f"fit_min value for '{k}' must be a finite number")
    cols = list(spec.get("params", []))
    env = spec.get("envelope")
    if env is not None:
        keys("envelope", env, {"lhs", "lhs_mcse", "rhs", "rhs_mcse", "diff_mcse"}, ("lhs", "rhs"))
        columns("envelope", env, ("lhs", "lhs_mcse", "rhs", "rhs_mcse", "diff_mcse"))
        if not (env.get("lhs_mcse") or env.get("diff_mcse")):
            bad("envelope needs lhs_mcse, or diff_mcse")
        if any(t.get("log_ratio_mcse") and not t.get("analytic_mcse") for t in terms) \
                and not (env.get("rhs_mcse") or env.get("diff_mcse")):
            bad("a term simulated together with its proxy (log_ratio_mcse) makes the right-hand side random: "
                "give diff_mcse or rhs_mcse in envelope, or the term's analytic_mcse")
        if env.get("rhs_mcse") and env.get("diff_mcse"):
            bad("give rhs_mcse (separate runs) or diff_mcse (same replicates), not both")
        cols += [env["lhs"], env["rhs"], *(env[k] for k in ("lhs_mcse", "rhs_mcse", "diff_mcse") if env.get(k))]
    cols += [spec[k] for k in ("lhs_diff_mcse", "rhs_diff_mcse") if spec.get(k)]
    for t in terms:
        if not isinstance(t.get("analytic_exact", False), bool):
            bad(f"term {t['name']}: analytic_exact must be a JSON boolean")
        if t.get("analytic_exact") and (t.get("analytic_mcse") or t.get("log_ratio_mcse")):
            bad(f"term {t['name']}: analytic_exact contradicts a Monte Carlo error of the analytic term")
        exps, other = t.get("exponents", {}), t.get("form_only", {})
        if not isinstance(exps, dict) or not isinstance(other, dict):
            bad(f"term {t['name']}: exponents and form_only must be JSON objects keyed by path variable")
        subset(f"term {t['name']}: independent_of", t.get("independent_of", []), spec["params"])
        for p, why in other.items():
            if p not in spec["params"] or not (isinstance(why, str) and why.strip()):
                bad(f"term {t['name']}: form_only maps a path variable to its form, for example "
                    '{"d": "affine in d"}')
        twice = sorted((set(exps) & set(other)) | ((set(exps) | set(other)) & set(t.get("independent_of", []))))
        if twice:
            bad(f"term {t['name']}: {', '.join(twice)} declared twice (exponents, independent_of, form_only)")
        if t.get("claim", "attained") not in ("attained", "upper"):
            bad(f"term {t['name']}: claim must be attained|upper")
        if t.get("constant", "explicit") not in ("explicit", "implicit"):
            bad(f"term {t['name']}: constant must be explicit|implicit")
        if t.get("claim") == "upper" and t.get("constant") == "implicit":
            bad(f"term {t['name']}: an upper-bound term needs an explicit stated value; "
                "'upper' with an implicit constant has nothing to test")
        if t.get("isolated_by", "none") not in ("regime", "component", "switch-off", "none"):
            bad(f"term {t['name']}: bad isolated_by")
        for p, v in exps.items():
            if p not in spec["params"]:
                bad(f"term {t['name']}: exponent key '{p}' is not in params")
            if not finite(v):
                bad(f"term {t['name']}: exponent for '{p}' must be finite")
            if p in signed:
                bad(f"term {t['name']}: the signed path variable '{p}' has no power: list it in independent_of, or give its "
                    "form in form_only")
        cols += [t["analytic"], t["measured"], t["measured_mcse"]]
        cols += [t[k] for k in ("analytic_mcse", "log_ratio_mcse") if t.get(k)]
    ex = spec.get("exceedance")
    if ex is not None:
        keys("exceedance", ex, {"count", "B", "delta"}, ("count", "B", "delta"))
        columns("exceedance", ex, ("count", "B"))
        if not (finite(ex["delta"]) and 0 < ex["delta"] < 1):
            bad("exceedance.delta must lie in (0,1)")
        cols += [ex["count"], ex["B"]]
    for t in terms:
        _col(rows, t["measured"]), _col(rows, t["analytic"])
    rows = _in_use(rows, spec)
    for c in cols:
        vals = _col(rows, c)
        if any(not math.isfinite(v) for v in vals):
            bad(f"column '{c}' contains NaN or infinite values")
    for t in terms:
        if any(v < 0 for v in _col(rows, t["analytic"])):
            bad(f"column '{t['analytic']}' must be non-negative: it holds a term of a bound")
    subset("true_zeros", spec.get("true_zeros", []), [c for c, _ in _errors(spec)], "error columns that the spec names")
    for c, of in _errors(spec):
        if any(v < 0 for v in _col(rows, c)):
            bad(f"column '{c}' must be non-negative")
        zero = [i for i, r in enumerate(rows) if _no_error(r, c, of)]
        if zero and c not in spec.get("true_zeros", []):
            bad(f"column '{c}' is 0 in {_listing(zero)}. Replicates that all gave the same value do not show how large the error "
                "is: a rare large loss may be missing. List the column in true_zeros if the value there is computed, or an "
                "identity holds in every replicate. Otherwise take more replicates; a share of 0 or 1 is judged by its "
                "counts (exceedance)")
    if ex:
        for c in (ex["count"], ex["B"]):
            if any(not float(x).is_integer() for x in _col(rows, c)):
                bad(f"column '{c}' must hold integers (no truncation is applied)")


def _errors(spec):
    """[(error column, the column with the value whose error it is, None on the log scale)] of all that the spec names."""
    env = spec.get("envelope") or {}
    out = [(env.get("lhs_mcse"), env.get("lhs")), (env.get("rhs_mcse"), env.get("rhs")), (env.get("diff_mcse"), env.get("lhs")),
           (spec.get("lhs_diff_mcse"), env.get("lhs")), (spec.get("rhs_diff_mcse"), env.get("rhs"))]
    for t in spec.get("terms", []):
        out += [(t["measured_mcse"], t["measured"]), (t.get("analytic_mcse"), t["analytic"]), (t.get("log_ratio_mcse"), None)]
    return [(c, of) for c, of in out if c]


def _in_use(rows, spec):
    """The rows, with 1 for the error of a log ratio that does not exist because the measured or the stated value is 0.
    What stands there, 0 or nan, is not read."""
    use = {}
    for t in spec.get("terms", []):
        if t.get("log_ratio_mcse"):
            use.setdefault(t["log_ratio_mcse"], []).append((t["measured"], t["analytic"]))
    return [{**r, **{c: 1.0 for c, of in use.items() if all(float(r[m]) <= 0 or float(r[a]) <= 0 for m, a in of)}} for r in rows]


def _no_error(row, c, of):
    """Is the error 0? Equal replicates have a standard deviation of 0 up to rounding."""
    return float(row[c]) <= 1e-12 * (abs(float(row[of])) if of else 1.0)


def _listing(cells):
    """Some of the cells, for a message; the JSON report has all of them."""
    return f"cell{'s' * (len(cells) > 1)} {', '.join(map(str, cells[:10]))}" + f" and {len(cells) - 10} more" * (len(cells) > 10)


def run_rows(spec: dict, rows: list[dict]) -> dict:
    if not rows:
        raise SystemExit("spec error: no rows")
    validate(spec, rows)
    for p in spec.get("params", []):
        if p not in spec.get("signed", []) and any(float(r[p]) <= 0 for r in rows):
            raise SystemExit(f"spec error: path variable '{p}' must be positive; one that can be 0 or negative, such as a "
                             "correlation, is listed in signed")
    rows = [{**r, **{c: 0.0 for c, of in _errors(spec) if _no_error(r, c, of)}} for r in _in_use(rows, spec)]
    checks = []
    checks += check_envelope(rows, spec)
    checks += check_reconcile(rows, spec)
    for term in spec.get("terms", []):
        checks += check_term(rows, spec, term)
    checks += check_shares(rows, spec)
    checks += check_exceedance(rows, spec)
    checks.append(check_match_level(checks, spec))
    counts = {s: sum(c["status"] == s for c in checks) for s in (PASS, FAIL, WARN, NOT_CHECKED, NA)}
    return {"script_version": SCRIPT_VERSION, "cells": len(rows), "counts": counts, "checks": checks,
            "note": "Check results only; ledger states are assigned by the skill, never by this tool. Limits from estimated "
                    "errors are approximate: the cells listed in run_again are run once more, with new seeds, before a FAIL "
                    "counts as a contradiction."}


def run(spec: dict, base: Path) -> dict:
    if not isinstance(spec, dict) or not isinstance(spec.get("csv"), str):
        raise SystemExit("spec error: the spec must be a JSON object, with the file name of the table in csv")
    with open(base / spec["csv"], newline="", encoding="utf-8-sig") as fh:
        table = csv.DictReader(fh)
        rows, names = list(table), [h.strip() for h in table.fieldnames or []]
    unclear = sorted({h or "(empty)" for h in names if not h or names.count(h) > 1})
    if unclear:
        raise SystemExit(f"spec error: every column needs a name of its own; empty or repeated: {', '.join(unclear)}")
    ragged = [i for i, r in enumerate(rows, 1) if None in r or None in r.values()]
    if ragged:
        raise SystemExit(f"spec error: data row(s) {ragged} have more or fewer fields than the header")
    return run_rows(spec, rows)


def to_markdown(rep: dict) -> str:
    lines = ["| check | status | detail |", "|---|---|---|"]
    for c in rep["checks"]:
        again = c["numbers"].get("run_again")
        lines.append(f"| {c['id']} | {c['status']} | {c['detail']}{'. Run again: ' + _listing(again) if again else ''} |")
    lines += ["", "Counts: " + ", ".join(f"{k}={v}" for k, v in rep["counts"].items()), rep["note"]]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-test (in memory, read-only): injected faults and the regressions Codex asked for
# ---------------------------------------------------------------------------

def _synthetic(fault: str, seed: int = 7):
    """Bound  mse <= 1.2 * (T1 + T2)  with variance T1 = 2d/n and bias T2 = 4000(1+d/10)/n^2."""
    rng = random.Random(seed)
    rows = []
    for n in (100, 200, 400, 800, 1600, 3200):
        for d in (1, 5, 10, 20, 40):
            t1, t2 = 2.0 * d / n, 4000.0 * (1 + d / 10) / n ** 2
            if fault == "unexercised":
                t2 *= 1e-4
            mv, mb = t1, t2
            rel = 0.01
            if fault == "wrong_exponent":
                mv = t1 * d / 40.0
            if fault == "wrong_constant":
                mv = 1.35 * t1
            if fault == "lowprec":
                mv, rel = 1.2 * t1, 0.5
            v = mv * math.exp(rng.gauss(0, rel)) if fault == "lowprec" else mv * (1 + rng.gauss(0, rel))
            b = mb * (1 + rng.gauss(0, 0.01))
            lhs = v + b
            rhs = 1.2 * (t1 + t2)
            if fault == "envelope" and n == 100 and d == 40:
                lhs = rhs * 1.5
            if fault == "undecided":
                lhs = rhs * 0.97
            if fault == "nonadditive":
                lhs = (v + b) * 1.3
            col_d = 2 * n if fault == "collinear" else d
            rows.append({"n": n, "d": col_d, "T1": t1, "T2": t2, "var": v, "var_mcse": rel * mv,
                         "bias": b, "bias_mcse": 0.01 * mb, "mse": lhs,
                         "mse_mcse": (0.12 if fault == "undecided" else 0.01) * lhs, "bound": rhs,
                         "exc": 0, "B": 400})
    return rows


def _spec(**kw) -> dict:
    s = {"params": ["n", "d"], "alpha": 0.05, "required_level": "TL", "aggregator": "sum",
         "rhs_factor": 1.2, "min_share": 0.05, "isolation_ratio": 10, "lhs_identity": True,
         "envelope": {"lhs": "mse", "lhs_mcse": "mse_mcse", "rhs": "bound"},
         "terms": [
             {"name": "variance", "analytic": "T1", "analytic_exact": True, "measured": "var",
              "measured_mcse": "var_mcse", "claim": "attained", "constant": "explicit",
              "exponents": {"n": -1, "d": 1}},
             {"name": "bias", "analytic": "T2", "analytic_exact": True, "measured": "bias",
              "measured_mcse": "bias_mcse", "claim": "attained", "constant": "explicit",
              "exponents": {"n": -2}, "form_only": {"d": "affine, 1 + d/10"}}],
         "exceedance": {"count": "exc", "B": "B", "delta": 0.05}}
    s.update(kw)
    return s


def selftest() -> int:
    failures = []

    def status_of(fault, spec=None):
        rep = run_rows(spec or _spec(), _synthetic(fault))
        return {c["id"]: c["status"] for c in rep["checks"]}

    def expect(fault, cid, want, spec=None):
        got = status_of(fault, spec).get(cid)
        if got not in (want if isinstance(want, tuple) else (want,)):
            failures.append(f"fault={fault!r}: {cid} expected {want}, got {got}")

    for cid in ("envelope", "reconcile.rhs", "reconcile.lhs", "variance.form", "variance.constant",
                "variance.exponents", "bias.form", "bias.constant", "bias.exponents", "shares",
                "exceedance", "match_level"):
        expect("clean", cid, PASS)
    # injected faults caught by the designed check
    expect("wrong_exponent", "variance.exponents", FAIL)
    expect("wrong_exponent", "variance.form", FAIL)
    expect("wrong_constant", "variance.constant", FAIL)
    expect("wrong_constant", "variance.form", PASS)
    expect("envelope", "envelope", FAIL)
    expect("unexercised", "shares", FAIL)
    # low precision never passes and is never reported as a violation
    expect("lowprec", "variance.constant", WARN)
    expect("lowprec", "match_level", (WARN, NOT_CHECKED))
    # an undecided inequality is not CONTRADICTED
    expect("undecided", "envelope", WARN)
    # non-additive measured components are reported
    expect("nonadditive", "reconcile.lhs", FAIL)
    # collinear path variables degrade to NOT_CHECKED instead of crashing
    expect("collinear", "variance.grid", NOT_CHECKED)
    # missing envelope: no level above T is reachable
    sp = _spec()
    sp.pop("envelope")
    expect("clean", "envelope", NOT_CHECKED, sp)
    expect("clean", "match_level", (NOT_CHECKED, WARN), sp)
    # undeclared analytic uncertainty blocks a clean TL
    sp = _spec()
    for t in sp["terms"]:
        t.pop("analytic_exact")
    expect("clean", "variance.analytic", WARN, sp)
    # a confounded term (regime isolation absent, none declared) is flagged
    sp = _spec(isolation_ratio=1e6)
    expect("clean", "shares", WARN, sp)
    # fit window excludes small-n cells and says so
    expect("clean", "variance.fit_window", PASS, _spec(fit_min={"n": 400}))

    # match_level cannot be reached through silent paths (Codex round 2)
    expect("clean", "match_level", PASS)
    expect("clean", "reconcile.lhs", NOT_CHECKED, _spec(lhs_identity=False))
    expect("clean", "match_level", (WARN, NOT_CHECKED), _spec(lhs_identity=False))
    expect("clean", "reconcile.lhs", NA, _spec(lhs_additive=False))
    expect("clean", "match_level", (WARN, NOT_CHECKED), _spec(lhs_additive=False))
    sp = _spec()
    sp["terms"][0]["constant"] = "explicit"
    expect("lowprec", "match_level", (WARN, NOT_CHECKED), sp)           # explicit constant WARN
    rows_bad_exc = _synthetic("clean")
    for r in rows_bad_exc:
        r["exc"] = 40
    rep = run_rows(_spec(), rows_bad_exc)
    st = {c["id"]: c["status"] for c in rep["checks"]}
    if st["exceedance"] != FAIL or st["match_level"] == PASS:
        failures.append("exceedance FAIL must also block match_level")
    for bad_spec, label in ((_spec(terms=[dict(_spec()["terms"][0], name="a.b")]), "dotted term name"),
                            (_spec(terms=[dict(_spec()["terms"][0], exponents={"zz": 1})]), "unknown exponent key"),
                            (_spec(required_level="TLX"), "bad required_level")):
        try:
            run_rows(bad_spec, _synthetic("clean"))
            failures.append(f"validation should reject: {label}")
        except SystemExit:
            pass
    rows_frac = _synthetic("clean")
    rows_frac[0]["exc"] = 6.9
    try:
        run_rows(_spec(), rows_frac)
        failures.append("non-integer exceedance count must be rejected, not truncated")
    except SystemExit:
        pass
    # analytic uncertainty must not leak into the exponent fit
    a = run_rows(_spec(), _synthetic("clean"))
    sp = _spec()
    rows_a = _synthetic("clean")
    for r in rows_a:
        r["T1_mcse"] = 0.3 * r["T1"]
    sp["terms"][0].pop("analytic_exact")
    sp["terms"][0]["analytic_mcse"] = "T1_mcse"
    b = run_rows(sp, rows_a)
    ea = [c for c in a["checks"] if c["id"] == "variance.exponents"][0]["numbers"]["exponents"]["n"]
    eb = [c for c in b["checks"] if c["id"] == "variance.exponents"][0]["numbers"]["exponents"]["n"]
    if abs(ea["hi"] - eb["hi"]) > 1e-9:
        failures.append("analytic MCSE leaked into the exponent regression")
    # high relative MCSE: finite, deterministic, no crash
    r1 = run_rows(_spec(), _synthetic("lowprec"))
    r2 = run_rows(_spec(), _synthetic("lowprec"))
    if json.dumps(r1, sort_keys=True) != json.dumps(r2, sort_keys=True):
        failures.append("high-MCSE fit is not deterministic")

    # round-3 regressions
    r_t = run_rows({"params": ["n"], "required_level": "T"}, [{"n": 1.0}])
    if [c for c in r_t["checks"] if c["id"] == "match_level"][0]["status"] == PASS:
        failures.append("required_level T must never PASS mechanically")
    rows_nan = _synthetic("clean")
    rows_nan[3]["mse"] = float("nan")
    try:
        run_rows(_spec(), rows_nan)
        failures.append("NaN in LHS must be rejected")
    except SystemExit:
        pass
    rows_zero = _synthetic("clean")
    rows_zero[2]["var_mcse"] = 0.0
    st = {c["id"]: c for c in run_rows(_spec(true_zeros=["var_mcse"]), rows_zero)["checks"]}
    if st["variance.fit"]["status"] != PASS or st["match_level"]["numbers"]["reached"] != "TL-candidate":
        failures.append("a measured value without Monte Carlo error must take part in the fits")
    try:
        run_rows(_spec(), rows_zero)
        failures.append("an error of 0 that nobody declares must be refused")
    except SystemExit:
        pass
    sp = _spec()
    for t in sp["terms"]:
        t.pop("analytic_exact")
        t["analytic_mcse"] = t["analytic"] + "_mcse"
    rows_am = _synthetic("clean")
    for r in rows_am:
        r["T1_mcse"], r["T2_mcse"] = 1e-4 * r["T1"], 1e-4 * r["T2"]
    expect_rows = {c["id"]: c["status"] for c in run_rows(sp, rows_am)["checks"]}
    if expect_rows.get("variance.analytic") != PASS or expect_rows.get("match_level") != PASS:
        failures.append("analytic_mcse spec must yield .analytic PASS and a reachable TL")
    try:
        run_rows(_spec(terms=[dict(_spec()["terms"][0], claim="upper", constant="implicit")]),
                 _synthetic("clean"))
        failures.append("upper + implicit must be rejected")
    except SystemExit:
        pass
    rep_e = run_rows({"required_level": "E", "envelope": _spec()["envelope"]}, _synthetic("clean"))
    if [c for c in rep_e["checks"] if c["id"] == "match_level"][0]["status"] != PASS:
        failures.append("a pure-E spec (no params, no terms) must be accepted and reach E")
    for bad_kw, label in (({"lhs_identity": "false"}, "string boolean"), ({"tolerances": {"raito": 0.1}}, "misspelt tolerance"),
                          ({"min_share": 2}, "min_share out of range")):
        try:
            run_rows(_spec(**bad_kw), _synthetic("clean"))
            failures.append(f"validation should reject: {label}")
        except SystemExit:
            pass
    # 2.1.0: too little precision is undecided, a loose bound stops at E, a simulated RHS has an error
    def level(rows, **kw):
        cs = {c["id"]: c for c in run_rows(_spec(**kw), rows)["checks"]}
        return cs, cs["match_level"]["numbers"]["reached"]

    def table(lhs=1.0, rhs=1.0, **cols):
        out = _synthetic("clean")
        for r in out:
            r["mse"], r["bound"] = lhs * r["mse"], rhs * r["bound"]
            r.update({k: v * r["mse"] for k, v in cols.items()})
        return out
    diff = dict(lhs_identity=False, lhs_diff_mcse="dm")
    for label, rows, want, hint in (
            ("components fit and the error is small", table(dm=0.005), PASS, "LHS equals"),
            ("the LHS is twice the components but the error is as large as the LHS", table(2.0, 2.0, dm=1.0), WARN, "undecided"),
            ("a mismatch that is visible", table(1.3, 1.3, dm=0.005), FAIL, "not true")):
        cs, got = level(rows, rhs_factor=1.2 * (2.0 if "twice" in label else 1.3 if "visible" in label else 1.0), **diff)
        if cs["reconcile.lhs"]["status"] != want or hint not in cs["reconcile.lhs"]["detail"] \
                or (got == "TL-candidate") != (want == PASS):
            failures.append(f"reconcile.lhs, {label}: {cs['reconcile.lhs']['status']}, level {got}")
    cs, got = level(table(rhs=200.0), rhs_factor=240.0)
    if (cs["envelope"]["status"], cs["envelope.tightness"]["status"], got) != (PASS, WARN, "E"):
        failures.append(f"a bound 200 times too large must stop at E, got {got}")
    cs, got = level(table(rhs=200.0), rhs_factor=240.0, min_tightness=0.001)
    if got != "TL-candidate":
        failures.append("min_tightness must be the user's to declare")
    env = dict(_spec()["envelope"])
    near = table(1.17, 1.0, rm=0.05)              # LHS at 97.5% of the bound
    for r in near:
        r["mse_mcse"] = 0.002 * r["mse"]
    for keys, want in (({}, PASS), ({"rhs_mcse": "rm"}, WARN), ({"diff_mcse": "rm"}, WARN)):
        got = check_envelope(near, _spec(envelope={**env, **keys}, terms=[]))[0]["status"]
        if got != want:
            failures.append(f"envelope with {keys or 'an exact RHS'}: expected {want}, got {got}")
        if check_envelope(near, _spec(envelope={**env, **keys}))[0]["status"] != PASS:
            failures.append(f"exact terms state the RHS, whatever {keys} says about the column")
    sp = _spec()
    sp["terms"][1].pop("analytic_exact")
    sp["terms"][1]["analytic_mcse"] = "rm"
    if check_envelope(near, sp)[0]["status"] != WARN:
        failures.append("the terms' analytic_mcse must reach the envelope")
    for kw in ({"min_tightness": 1.5}, {"envelope": {**env, "rhs_se": "rm"}},
               {"envelope": {**env, "rhs_mcse": "rm", "diff_mcse": "rm"}}):
        try:
            run_rows(_spec(**kw), near)
            failures.append(f"validation should reject: {kw}")
        except SystemExit:
            pass
    # extreme pilot cannot overflow
    wls_two_stage([[1.0] * 5, [-8.551274, -6.983017, -3.523345, .71764, 3.018689]],
                  [700, 700, 700, -700, -700], [1e-3] * 5, [0.0] * 5, [0.0] * 5)

    # exceedance: undecided is WARN, shown violation is FAIL, X=0 with small B cannot certify
    def ex(x, b, delta):
        return check_exceedance([{"exc": x, "B": b}], {"exceedance": {"count": "exc", "B": "B",
                                "delta": delta}, "alpha": 0.05})[0]["status"]
    if ex(6, 100, 0.05) != WARN:
        failures.append("exceedance X=6,B=100,delta=.05 should be WARN (undecided)")
    if ex(15, 100, 0.05) != FAIL:
        failures.append("exceedance X=15,B=100,delta=.05 should be FAIL")
    if ex(0, 100, 0.01) != WARN:
        failures.append("exceedance X=0,B=100,delta=.01 should be WARN (cannot certify)")
    if ex(0, 1000, 0.01) != PASS:
        failures.append("exceedance X=0,B=1000,delta=.01 should be PASS")
    # numerical sanity
    if abs(cp_upper(0, 100, 0.05) - (1 - 0.05 ** (1 / 100))) > 1e-6:
        failures.append("cp_upper(0,100)")
    if abs(cp_lower(100, 100, 0.05) - 0.05 ** (1 / 100)) > 1e-6:
        failures.append("cp_lower(100,100)")
    if abs(t_quantile_two_sided(0.05, 10) - 2.228) > 2e-3:
        failures.append("t quantile")

    if failures:
        print("SELFTEST FAILED")
        for f in failures:
            print("  -", f)
        return 1
    print("SELFTEST OK (clean run; injected faults; low-precision, undecided, non-additive, "
          "collinear, missing-envelope, undeclared-analytic, exceedance and quantile regressions; "
          "undecided reconciliation, loose bound, simulated right-hand side)")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--spec", metavar="FILE")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--out", metavar="FILE")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.spec:
        ap.print_usage()
        return 2
    sp = Path(args.spec)
    try:
        rep = run(json.loads(sp.read_text(encoding="utf-8-sig")), sp.parent)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, csv.Error) as e:
        print(f"spec error: {e}", file=sys.stderr)
        return 2
    except ArithmeticError as e:
        print(f"spec error: values too large or too small to compute with ({e})", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(to_markdown(rep) if args.markdown else json.dumps(rep, indent=2))
    if rep["counts"][FAIL]:
        return 1
    ml = [c for c in rep["checks"] if c["id"] == "match_level"][0]
    return 0 if ml["status"] == PASS else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
