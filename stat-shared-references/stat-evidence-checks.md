# Evidence Checks for Simulations and Data Analyses

What a reader needs in order to judge the numbers of a paper. Each rule is stated once, here; the planning,
drafting, polishing and reviewing skills point to this file.

## When to Read

- When planning a simulation study or a data analysis (`stat-paper-plan`)
- When drafting or polishing a section that reports one, or a claim in the abstract, introduction or
  discussion that rests on one (`stat-paper-write`, `stat-polishing`)
- When reviewing a manuscript that has one (`stat-mock-review`)

## The Six Checks

Ask each question of every simulation and data section. A check that does not apply needs no sentence in the
paper.

| Check | Question | What the paper states |
|---|---|---|
| Multiple testing | How many tests, outcomes, subgroups or models stand behind this finding? | the family, the error rate controlled and the procedure; or that the p-values are unadjusted and the analysis is exploratory |
| Data overlap | Did the same observations choose something and then judge it? | which data chose, which data judged, and what keeps the judgment valid |
| Missing data | Are values missing, and which parameter is the target? | the target parameter, the assumed mechanism, the method, and how the conclusion changes if the mechanism is wrong |
| Failed runs | Did any replication, fit or chain fail? | how many, for which method and setting, why, and how they enter the results |
| Type of band | Is there a band, or a claim about a whole curve? | pointwise or simultaneous, the level and the range; and the test or band that fits the claim |
| Choice of setting | Can the reader tell which setting to use? | the choice, its goal, its conditions and its basis; or nothing |

### Multiple testing

- The family is what was examined, not what is reported.
- Name the error rate and the procedure, and check the condition of the procedure. Bonferroni and Holm control
  the family-wise error rate under any dependence. Benjamini–Hochberg controls the false discovery rate under
  independence or positive regression dependence on the true nulls, Benjamini–Yekutieli under any dependence.
- Intervals shown only for the parameters that were selected can lose their coverage too. Use simultaneous
  intervals, or control the false coverage rate (Benjamini and Yekutieli, 2005, JASA).
- A descriptive comparison without a test needs no adjustment. Call it descriptive.

### Data overlap

- The data can choose variables, a tuning parameter, a model, a cut-off, a subgroup, the hypothesis or the
  method. What is then at risk is a p-value, an interval, a prediction error, or the word "confirm".
- What keeps the judgment valid depends on what is reported.
  - A prediction error: an assessment sample that no choice of the development has touched, preprocessing and
    tuning included. An external data set used once is such a sample. When cross-validation itself supplies the
    estimate for a tuned method, it is nested.
  - A p-value or an interval: the choice on one part of the data and the inference on the other; inference that
    conditions on the selection, or holds simultaneously over everything that could have been selected; or an
    independent data set.
  - Cross-fitting serves an inference when the target parameter is fixed in advance and the paper gives or cites the
    distribution of the combined estimate, as for nuisance functions fitted on the other folds. The folds may then
    select different nuisance models. It does not repair a choice of the target: when the selected models define
    different target parameters, pooling their ordinary tests does not establish inference for a common parameter.
- Split by the unit that carries the dependence, such as the patient, the site or a block of time, not by row. A
  forecast is trained on the past and judged on the future, with a gap where the dependence calls for one.
- A pattern found by exploring the data is confirmed on held-out data, or tested with a correction for the
  selection and for the number of patterns examined.

### Missing data

- Write the target parameter first, then the mechanism, then the method.
- The mechanism is an assumption: missing completely at random, at random given named variables, or not at
  random. The observed data alone cannot tell the last two apart, so give the subject-matter reason and a
  sensitivity analysis.
- Whether the complete cases are biased depends on the target. Suppose that missingness does not depend on $Y$
  given the covariates $X$. Then a correctly specified regression of $Y$ on $X$ is consistent on the complete
  cases, provided that their covariates still identify the coefficients (a binary covariate that takes one value
  among them does not), while the mean of $Y$ among them is in general not the population mean.
- A simulation removes values by the assumed mechanism: a model for the probability of being missing, with the
  variables it depends on, calibrated to the rate in the data. Matching the rate alone does not reproduce the
  problem. One setting in which the assumed mechanism is wrong shows what the method then does.

### Failed runs

- A failure is a solver that does not converge, a degenerate interval, a chain that does not mix, or a run
  stopped by time or memory.
- Give the number out of the total by method and setting, the cause, and the handling: counted as failures in
  the metric, rerun under a rule fixed in advance, or excluded. Results without the failed runs describe only
  the data sets on which the method worked.
- When a failure has a cost fixed in advance (a loss, a missed interval, no rejection), the comparison of methods
  uses all data sets. A comparison on the data sets where both methods ran is conditional on that, and it can rank
  them differently: call it conditional and print the number of data sets and the failures of each method beside it.
- Example: 2505.23046 (AoS) reports 826 failures among 22,800 runs, gives their single cause, and counts them as
  failures in the results.

### Type of band

- What a statement needs depends on what it says:

  | Statement | Support |
  |---|---|
  | at a point fixed in advance | a pointwise band or test |
  | the curve is not zero, or two curves differ, somewhere | a test of the whole curve, or a simultaneous band. The test does not say where, nor with which sign |
  | it differs from zero on the days that the analysis picked out | a simultaneous band, or tests that control the family-wise error |
  | it is positive throughout a range fixed in advance | a simultaneous band, or a one-sided pointwise test that rejects at every point of the range |

- For two estimated curves the inference is for their difference and uses their dependence. Whether two separate bands
  overlap does not settle it.
- The caption gives the type, the level and the source of the band: sampling uncertainty of an estimate,
  quantiles over replications, or Monte Carlo error.
- Pointwise asymptotic normality does not justify a p-value for a whole function. 2601.01471 (JRSS-B) says so and
  proves a simultaneous band for its test.

### Choice of setting

- A setting is a tuning parameter, a kernel, a working model, a number of folds, a block length, a weight, or a
  variant of the method.
- When the paper supports a choice, state which one, for which goal, under which conditions and on what basis.
  Keep three bases apart: a theorem under its assumptions, simulations in the settings examined, and convention.
- Two goals can need two choices. 2409.04970 (JRSS-B) gives one criterion when patient benefit comes first and
  another when a planned power must be reached.
- When the paper does not support a choice, write no recommendation; name the setting that was used.

## Reporting Rules That Depend on the Paper

The counts behind these rules are in `stat-exemplar-calibration.md` ("Papers accepted in 2026").

### Monte Carlo error

State the number of replications, and let the reader judge the Monte Carlo error of the main metrics and the main
comparisons. A standard error, an interval or an error bar does this, in the table, the figure or the supplement;
not every cell needs one. For a proportion such as size, power or coverage, over independent replications with the
same success probability and a number $B$ of them that did not depend on their outcomes, giving $B$ is enough: the
reader can compute $\sqrt{\hat p(1-\hat p)/B}$. Near 0 or 1 this can be far too small (it is 0 when $\hat p=0$), so
give a binomial interval: with no event in 100 runs the one-sided 95% upper limit is still 0.03. When the runs went on
until the results looked precise enough, the interval must be valid for that stopping rule. Replications that are
weighted, dependent, or a fixed mix of settings with different probabilities need the standard error of their own
design. When failed runs are left out, $B$ is the number of runs that remain, and the paper gives that number.

When methods or settings share the simulated data, the comparison is paired, and the standard error belongs to the
contrast that is printed. For independent, identically distributed pairs and regular summaries:
- a difference of means: the standard deviation of the differences per replication, over the root of the number of pairs;
- a difference of RMSEs, a ratio or a quantile: a bootstrap that resamples whole replications, or the delta method for
  both summaries jointly.

Where replications depend on one another, as when several use one data set, take the independent unit instead of the
replication in both. Some summaries can need a justification of their own: a quantile where the distribution jumps, or
a ratio whose denominator is within a few of its standard errors of zero.

The standard errors of the two separate summaries do not determine the paired one, so the loss of every replication is
kept. If only averages were kept, rerun from the recorded seeds, or print the separate errors and claim no paired
comparison.

These rules are about what the paper prints. `/theory-simulation` records the Monte Carlo error of every reported
quantity in its own files.

### Evidence for a rate

A plot or table of the error against its rate belongs in the main text when a theorem states an exact rate and
the argument needs this evidence. Otherwise show what the reader will use: the error, coverage, size or power at
the sample sizes of interest. A rate that is checked follows `rate-verification-designs.md`.

### Validation of a data analysis

Choose the kind by the goal, before seeing the results, and report what came out.
- **Prediction**: held-out data, cross-validation or an external data set.
- **Inference** about an effect, an association or a structure: diagnostics of the assumptions, a sensitivity
  analysis, or confirmation on independent data.

An analysis with both goals needs one of each. No analysis needs the whole list.

## Prompt Block for Reviews

Paste this block into a review prompt, so that every reviewer asks the same questions.

```
Evidence checks. Answer each one for every simulation and data section, or say that it does not apply.
- Multiple testing: how many tests, outcomes, subgroups or models stand behind each finding, and how is that handled?
- Data overlap: did the same observations choose something (variables, a tuning parameter, a subgroup, the
  hypothesis) and then judge it? If so, what keeps the reported p-value, interval or prediction error valid, and does
  that argument hold here?
- Missing data: are the target parameter and the missingness mechanism stated? Does the method identify that target
  under that mechanism, how do the conclusions change if the mechanism is wrong, and does the simulation use it?
- Failed runs: are their number, cause and handling given? Is the comparison about all data sets, with a cost of
  failure fixed in advance, or only about the runs where all methods worked? In the second case, is it called
  conditional, with its denominator, and not put in the place of the overall result?
- Type of band: is each band marked pointwise or simultaneous, and does the test or band fit each statement about a
  curve (at one point, somewhere, where, or throughout a range)?
- Choice of setting: if the paper supports a choice, does it say which one, for which goal, under which conditions and
  on what basis?
- Monte Carlo error: can the reader judge it for the main comparisons, for the contrast that is printed, paired where
  methods share the simulated data?
- Validation of a data analysis: does it fit the goal (prediction or inference), and was it chosen before the results?
```
