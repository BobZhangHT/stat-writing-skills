# Section Plan Templates for stat-paper-plan

Read this in Step 3 of `SKILL.md`. Fill one template and save it in the "Structure" part of `PAPER_PLAN.md`. The page
estimates are planning figures of these skills, not limits of a venue. The supplement is planned in `SKILL.md`,
"Planning for Main and Supplement Separation".

## Theory or Methodology Paper

```markdown
### §0 Abstract
- **Problem**: [the specific statistical problem addressed]
- **Gap**: [what is unknown or suboptimal]
- **Main result**: [the most important conclusion in plain language, with its condition; the rate if there is one]
- **Approach**: [proof technique or method, in one sentence]
- **Verification**: [simulation or data confirmation]
- **Implication**: [what this enables]
- **Estimated length**: within the venue's limit (Submission Facts in `stat-venue-checklists.md`); Biometrika abstracts run 110-140 words
- **Self-contained check**: understandable without the paper?

### §1 Introduction
- **Problem motivation**: [why this problem matters, specific not generic]
- **Prior work and gap**: [what is known, what rates exist, what's open]
- **Contribution**: [main result(s) in plain language]
- **Proof technique overview**: [key insight, novel tools]
- **Contributions**: [prose, or 2-4 numbered items; specific, verifiable, each with its condition]
- **Results preview**: [strongest result surfaced early]
- **Paper organization**: [optional; roadmap of remaining sections]
- **Key citations**: [5-10 papers to position against]
- **Estimated length**: 2-3 pages

### §2 Problem Setup / Model / Assumptions
- **Model**: [formal model specification]
- **Notation**: [key symbols defined here]
- **Assumptions**: [list with labels (A1), (A2), ...]
- **Assumption discussion**: [which are standard, which are novel, comparison with prior work]
- **Estimated length**: 2-3 pages

### §3 Main Results
- **Theorem statements**: [list each theorem/proposition]
- **Comparison with the closest prior results**: [the sentence after the theorem, or a table when the contribution is easier to see beside several prior results; what it compares (rates, assumptions, properties, concepts) follows from the contribution, see "Comparison Tables" in `stat-theory-writing.md`]
- **Proof pointers**: [one global sentence, or a clause after each theorem; a sketch only for a theorem whose key idea is new and needed by the reader]
- **Corollaries and remarks**: [only those the main line uses; extensions as one Discussion sentence, or an announced supplement section when the author wants one developed (`stat-theory-writing.md`, "Remark Patterns")]
- **Estimated length**: 3-5 pages

### §4 Estimation / Method (if separate from §2-3)
- **Estimator/procedure definition**: [formal specification]
- **Algorithm**: [pseudocode if applicable]
- **Tuning parameters**: [how chosen, adaptive or oracle; if the paper supports a choice: which one, for which goal, under which conditions, on what basis]
- **Computational complexity**: [time and space]
- **Estimated length**: 1-3 pages

### §5 Simulation Studies
- **DGP designs**: [list each data generating process]
  - DGP 1: [model, parameter values, purpose]
  - DGP 2: [model, parameter values, purpose]
  - DGP 3: [adversarial/challenging case]
- **Sample sizes**: [e.g., n = 100, 500, 2000, 10000]
- **Number of replications**: [from the target precision of the main metric. Two ways to state it: as an approximate 95% half-width (coverage near 95% to within 0.5 points needs a standard error of 0.0025, about 7,600 replications), or as a relative standard error $\varepsilon$ (a rejection rate near a small level $\alpha$ needs $(1-\alpha)/(\alpha\varepsilon^2)$). Say which one is meant]
- **Comparison methods**: [3-5 existing methods]
- **Metrics**: [MSE, coverage, power, computation time, etc.]
- **Monte Carlo error and failed runs**: [how the reader will judge the error of the main comparisons, paired where methods share the simulated data; how a failed run is counted, `../../stat-shared-references/stat-evidence-checks.md`]
- **Rate verification**: [if a simulation is to support a rate: exact rate or upper bound, and the design for that kind of claim, `../../stat-shared-references/rate-verification-designs.md`]
- **Figures planned**:
  - Fig X: [type, what it shows]
  - Table X: [what it shows]
- **Estimated length**: 2-4 pages

### §6 Real Data Analysis (if applicable)
- **Dataset**: [source, size, why appropriate]
- **Preprocessing**: [steps, variables used]
- **Comparison methods**: [same as simulations if possible]
- **Domain interpretation**: [what the results mean substantively]
- **Validation**: [the kind that fits the goal, chosen before the results, `../../stat-shared-references/stat-evidence-checks.md`]
- **Estimated length**: 2-3 pages

### §7 Discussion
- **Contribution summary**: [rephrased, not copied from intro]
- **Connections to prior work**: [how results relate or improve]
- **Limitations**: [assumptions that may be restrictive]
- **Open problems**: [specific technical questions remaining]
- **Extensions**: [natural generalizations]
- **Estimated length**: 1-2 pages
```

## Application Paper

Use this template instead of the one above when PAPER_TYPE is `application`.

```markdown
### §0 Abstract (application paper)
- **Scientific question**: [what substantive question is being asked]
- **Dataset**: [which dataset enables it]
- **Statistical challenge**: [what data feature makes standard analysis inadequate]
- **Proposed approach**: [method developed or adapted]
- **Application finding**: [the most important discovery — name it]
- **Validation**: [how the finding was checked]
- **Implication**: [what this means for the domain]
- **Estimated length**: within the venue's limit (Submission Facts in `stat-venue-checklists.md`)

### §1 Introduction (application paper)
- **Scientific question and stakes**: [first paragraph hook]
- **Dataset introduction**: [brief, with relevance to the question]
- **Statistical challenges**: [features that demand new methodology]
- **Limitations of current approaches**: [what the domain does today, why it falls short]
- **Proposed approach**: [high-level method description]
- **Substantive findings preview**: [what the analysis discovered — crucial]
- **Contributions**: [prose, or 2-4 numbered items, spanning methodology and findings]
- **Organization**: [section roadmap]
- **Estimated length**: 2-3 pages

### §2 Data and Scientific Background (application paper)
- **Domain context**: [1-3 paragraphs accessible to non-experts]
- **Data source and collection**: [study design, time period, sampling]
- **Data structure**: [sample size, variables, hierarchical/temporal structure]
- **EDA figures planned**: [list — these often become key visuals]
  - Fig X: [type, what it reveals]
- **Descriptive table**: [variables, units, summary statistics]
- **Statistical challenges revealed**: [pivot from data features to methodological need]
- **Preprocessing**: [brief; details to supplement]
- **Estimated length**: 2-4 pages

### §3 Methodology (application paper)
- **Model formulation**: [tied to data, not over-generalized]
- **Estimation**: [estimator/algorithm scoped to the problem]
- **Tuning parameter selection**: [practical guidance]
- **Inference / uncertainty quantification**: [bootstrap, asymptotic CI, posterior]
- **Computational considerations**: [implementation notes]
- **Estimated length**: 3-4 pages

### §4 Theoretical Properties (application paper — LIGHT)
- **Main theorem(s)**: [1-2 max, with all assumptions]
- **Conditions verification for the application**: [whether conditions hold for the data]
- **Reference to supplement**: [where full proofs and extensions live]
- **Estimated length**: 1-2 pages

### §5 Simulation Studies (application paper)
- **DGP designs informed by real data**:
  - DGP 1: [mirrors real data characteristics — sample size, distributions, dependence; missing values generated by the mechanism the analysis assumes, for the stated target parameter]
  - DGP 2: [stress test — more extreme conditions]
  - DGP 3: [comparison setting matching prior literature]
- **Sample sizes**: [include the real data n]
- **Replications**: [from the target precision of the main metric, as in the methodology plan]
- **Comparison methods**: [methods used by the domain practitioners]
- **Metrics aligned with application**: [prediction error, calibration, coverage, etc.]
- **Estimated length**: 2-3 pages

### §6 Application / Real Data Analysis (application paper — CENTERPIECE)
- **Analysis setup**: [restate question, describe analytic pipeline]
- **Main analysis**:
  - Sub-analysis 1: [what is fit, what is found, figure/table reference]
  - Sub-analysis 2: [additional view or stratification]
- **Comparison with existing approaches**: [domain-standard methods on same data]
- **Validation**: [the kind that fits the goal, chosen before the results]
  - Prediction: held-out data, cross-validation or external data
  - Inference: diagnostics, sensitivity analyses (model specification, hyperparameters, data subsets) or independent data
- **Tests behind each finding**: [how many tests, outcomes or subgroups, how that is handled, and whether the same data suggested and confirmed the finding]
- **Substantive interpretation**: [what the findings mean for the domain]
- **Figures planned** (3-6 high-quality figures, each with a short caption and its reading in the text)
- **Estimated length**: 4-6 pages

### §7 Discussion (application paper)
- **Substantive findings summary**: [what we learned about the scientific question]
- **Methodological summary**: [what the method contributes]
- **Practical recommendations**: [when and how to use, software, computation]
- **Data limitations**: [selection, measurement, missingness]
- **Methodological limitations**: [assumptions that may not hold elsewhere]
- **Generalizability**: [where the method should extend, where it shouldn't]
- **Open questions**: [scientific and methodological]
- **Estimated length**: 1-2 pages
```
