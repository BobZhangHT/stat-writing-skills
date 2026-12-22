# Filled Rows for the Matrices of stat-paper-plan

The columns are fixed in `SKILL.md`; these rows show how full a cell should be. They are invented: copy the form, not
the content.

## Theorems-Evidence Matrix (Step 1)

| Result | Statement (informal) | Assumptions | Verified by | Status |
|--------|---------------------|-------------|-------------|--------|
| Thm 1 (Upper bound) | Rate n^{-2s/(2s+d)} for estimator | (A1)-(A3) | Sim 1, Fig 2 | Proved |
| Thm 2 (Lower bound) | Minimax lower bound matches | Construction inside (A1)-(A3), same loss | N/A (information-theoretic) | Proved |
| Thm 3 (CLT) | Asymptotic normality | (A1)-(A4) | Sim 2 (coverage) | Proved |
| Prop 1 (Computation) | O(n log n) algorithm | none | Sim 3 (timing) | Proved |

## Claims-Evidence Matrix (Step 1)

| Claim | Evidence | Status | Section |
|-------|----------|--------|---------|
| Minimax optimal rate | Thm 1 + Thm 2 | Supported | §3 |
| Weaker assumptions than prior work | Assumption comparison | Supported | §2, Remark 1 |
| Practical computational efficiency | Prop 1 + Sim 3 | Supported | §4, §5 |
| Works on real data | Real data analysis | Partially supported | §6 |

## Findings-Evidence Matrix (Step 1, application papers)

| Finding | Statistical evidence | Validation | Domain significance | Section |
|---------|---------------------|------------|--------------------|---------|
| [Finding 1: specific scientific claim] | [estimates with CI from §6] | [held-out or independent data, or a sensitivity analysis, as the goal requires] | [why this matters to the field] | §6.2 |
| [Finding 2: contrast with prior view] | [comparison with standard method] | [sensitivity analysis] | [implications for practice] | §6.3 |
| [Finding 3: novel pattern] | [exploratory finding, with the number of patterns examined] | [confirmed on data that did not suggest it, or corrected for the selection and the number of tests] | [opens new questions] | §6.4 |

## Data-Challenges Matrix (Step 1, application papers)

| Data feature | Statistical challenge | Methodological response |
|--------------|----------------------|------------------------|
| [e.g., spatial dependence] | Standard iid assumption fails | Hierarchical spatial model in §3.1 |
| [e.g., informative missingness] | Complete-case analysis biased for the target parameter | Target parameter and mechanism stated first, then joint modeling in §3.2; the simulation uses the same mechanism |
| [e.g., high dimensionality with sparsity] | Curse of dimensionality | Regularized estimation in §3.3 |

## PRIOR_WORK_MATRIX (Step 5.5)

| ID | Reference | Venue/Year | Paper Type | Problem / Estimand / Setting | Closest Overlap With Our Paper | Their Main Result or Claim | Their Assumptions / Scope | Their Evidence | What They Do Not Do | Our Exact Delta | Evidence We Must Show | Read In Full | Citation Verified | Novelty Risk |
|----|-----------|------------|------------|-------------------------------|-------------------------------|----------------------------|---------------------------|----------------|---------------------|-----------------|-----------------------|--------------|------------------|-------------|
| PW1 | Smith and Jones (2024) | JRSS-B / 2024 | methodology | sparse additive regression with clustered errors | same estimand, same high-dimensional regime | adaptive estimator with prediction guarantee | sub-Gaussian noise, iid clusters, known sparsity upper bound | theory + simulations | no valid cluster-robust inference; no asymptotic normality | cluster-robust inference under finite fourth moments, plus Wald intervals | Theorem 1, Theorem 3, Table 1, Sim 2, real-data comparison | Theorem 2 read; Sec. 4 simulations skimmed | yes | HIGH |

## TECHNICAL_RISK_REGISTER (Step 5.6)

| Risk ID | Component | Claim at Risk | Failure Mode | Why This Might Fail | Severity | Likelihood | Required Check or Mitigation | Owner | Status |
|---------|-----------|---------------|--------------|---------------------|----------|------------|------------------------------|-------|--------|
| TR1 | Theorem 2 lower bound | "The lower bound matches the upper bound" | a distribution of the lower-bound construction violates an assumption of Theorem 1, or the two theorems use different losses | the construction uses errors with heavier tails than (A1) allows | CRITICAL | medium | check every distribution of the construction against (A1)-(A3) and compare the losses, before the abstract calls the rate optimal | author + theory reviewer | OPEN |
| TR2 | Application finding 2 | "age modifies treatment effect" | observational confounding may explain the pattern | no sensitivity analysis yet; current evidence is associational only | HIGH | high | add sensitivity analysis or weaken claim to association | author + application reviewer | OPEN |
