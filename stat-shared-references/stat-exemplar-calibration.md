# Calibration Against Published Big Four Papers

This reference records how recent papers in the Big Four journals are actually written: their
length and punctuation profile, the logic of each part, and their vocabulary. Use it to judge a
draft against published practice instead of against memory. It complements
`stat-style-discipline.md`, which holds the house rules, and `stat-theory-writing.md`, which
covers theorem statements and proofs.

## The exemplar set

Sixteen papers, read in full (main text, abstract to discussion) from their arXiv sources. The
set spans the four journals, theory and methodology papers, and 2018 to 2025.

| Key | Venue | Type | arXiv | Short title |
|---|---|---|---|---|
| A1 | AoS 2022 | theory | 1903.08560 | Ridgeless least squares interpolation |
| A2 | AoS 2021 | theory | 1906.02903 | Transfer learning for nonparametric classification |
| A3 | AoS 2020 | theory | 1804.07203 | Hardness of conditional independence testing |
| A4 | AoS 2021 | methodology | 1905.02928 | Predictive inference with the jackknife+ |
| A5 | AoS 2021 | theory | 1810.08240 | Time-uniform confidence sequences |
| B1 | JRSS-B 2021 | methodology | 2006.06138 | Conformal inference of counterfactuals |
| B2 | JRSS-B 2021 | methodology | 1801.06229 | Anchor regression |
| B3 | JRSS-B 2023 | methodology | 2103.09763 | Conformalized survival analysis |
| J1 | JASA T&M 2025 | methodology | 2406.00700 | High-dimensional functional time series |
| J2 | JASA T&M 2024 | methodology | 2104.00673 | What cross-validation estimates |
| J3 | JASA T&M 2023 | methodology | 2001.01890 | Matrix-variate factor models |
| J4 | JASA T&M 2021 | methodology | 1811.04170 | Augmented synthetic control |
| J5 | JASA ACS 2023 | application | 2002.01711 | Dynamic causal effects in A/B testing |
| M1 | Biometrika 2022 | methodology | 1902.00772 | Semi-supervised mean estimation |
| M2 | Biometrika 2023 | theory | 2105.15197 | Debiased machine learning theorem |
| M3 | Biometrika 2018 | methodology | 1609.08816 | Causal effects with proxy variables |

Each venue has three to five papers. Venue tendencies below are therefore tentative, while
patterns shared by all sixteen are firm.

A second group, measured but not read as models, is in "Papers accepted in 2026" below.

## How to use this reference

1. Run the measured profile on the whole manuscript:
   `python3 "$HOME/.claude/skills/stat-shared-references/scripts/prose_metrics.py" --main main.tex --bands "$HOME/.claude/skills/stat-shared-references/exemplar_prose_bands.json" --venue JASA`.
   A CANDIDATE is a value above the range of both groups, the sixteen exemplars and the papers
   accepted in 2026, or below both; for habits such as hedges and semicolons, only above. With
   `--venue`, six measures (words of the abstract, the introduction and the main text, sections, main
   results, sentences per paragraph) are judged by what that venue's papers in each group show, and stay
   INFO when a group has none. All other measures keep the pooled comparison, and outside the four
   journals, where `--venue` is omitted, these six do too.
   A CANDIDATE is a prompt to look, not an error. A theory paper legitimately has more
   displays. Submission limits are in `stat-venue-checklists.md`. For an excerpt, skip the metrics
   and use the patterns below.
2. Check the draft's logic against the patterns in "Logic of each part" below.
3. Check vocabulary against "Terminology" below.
4. Where the house rules in `stat-style-discipline.md` are stricter than published practice,
   the house rules win. The list is in "House rules stricter than practice".
5. When polishing, a pattern below is never a licence to add a claim. Add a comparison, a
   sharpness remark or a case for an assumption only when the paper or its cited sources already
   establish it; otherwise flag it for the author.

## Measured profile

Main text only (appendix, supplement and proofs excluded). Medians, with the 10th to 90th
percentile range across the sixteen papers in brackets.

| Quantity | Median [p10, p90] | Reading |
|---|---|---|
| Abstract | 176 words [138, 213] | Biometrika 109 to 139; JASA 177 to 222, some of them above the journal's limit |
| Introduction | 1516 words [614, 2340] | Biometrika 370 to 660; AoS up to 4000 |
| Main text prose | 6979 words [3456, 9161] | Biometrika 2240 to 4470 |
| Sentences per paragraph | 3.75 [2.5, 4] per paper; paper p90 about 7 | Short paragraphs, one step each |
| One-sentence paragraphs that are not lead-ins | 10% [4%, 26%] of all paragraphs | A lead-in to a display, result, proof or list is a paragraph, but not one of these |
| Words per sentence | 19 [16, 21]; paper p90 about 34 | Long sentences are rare, not banned |
| Sentences of commentary after a main result | 3 [1.3, 4] | Counted after a result or a group of adjacent results, skipping a proof in between |
| Displays per 1000 words | 5.7 [4.0, 7.1] | |
| "we", "our" and "us" per 1000 words | 21.5 [15.7, 26.4] | First person plural throughout |
| Prose colons per 1000 words | 1.3 [0.4, 2.1] | A colon followed by words, not a display or list |
| Semicolons per 1000 words | 1.7 [0.3, 4.3] | |
| Em-dashes per 1000 words | 0 [0, 1.6] | Most papers use none |
| Parenthetical asides of four or more words | 1.0 [0, 4.0] per 1000 words | House rule is stricter |
| Filler openers ("Importantly", "Notably") | 0.2 [0, 0.4] per 1000 words | Essentially absent |
| Hype words ("novel", "powerful", "superior") | 0.4 [0.1, 1.1] per 1000 words | Rare; concentrated in a few papers |
| Sentences inside a paragraph opening with a logical connective | 18% [13%, 22%] | Specification and sequence most common, then contrast and consequence |
| Paragraphs opening with a contrast, consequence or additive connective | 2% [0%, 3%] | `However` usually sits inside the paragraph |
| Additive connectives (`Moreover`, `Furthermore`, `In addition`, `Also`) | 0.8 [0.4, 1.25] per 1000 words | Less frequent than contrast, consequence, specification or sequence |
| Sentences opening with "In this section" | 2 per paper [0, 5] | Used as a content preview, not as filler |
| Bulleted or numbered lists in the main text | 2.5 per paper [0, 5.5] | |
| Introduction with any list | 6 of 16 | Contributions are usually prose |
| Introduction with an explicit outline of the paper | 9 of 16 (counted by hand) | From one sentence to a paragraph or an enumerated outline; 2 more point to sections inside the contributions |
| Performance numbers quoted in simulation prose | 0 to 9 per paper, typically 0 to 3 | Numbers live in tables and figures |

## Papers accepted in 2026

Twenty-five journal papers whose arXiv pages announce acceptance in 2026; the journal record of 21
of them was found in Crossref. They show current practice and were not chosen as models of style.
For the logic of each part and for wording, follow the sixteen exemplars.

| Venue | arXiv |
|---|---|
| AoS | 2505.23046, 2508.05818, 2508.13831, 2504.10719, 2411.13763 |
| JASA T&M | 2501.02703, 2408.09155, 2505.01357, 2411.15624, 2206.12041 |
| JASA ACS | 2410.03619, 2501.07336 |
| JRSS-B | 2601.01471, 2409.04970, 2504.06903, 2602.22590, 2402.09698 |
| Biometrika | 2502.10010, 2512.16759, 2512.05333, 2309.15769, 2406.00866 |
| AOAS | 2609.09389, 2604.03827, 2601.07044 |

Medians, with the 10th to 90th percentile range in brackets:

| Quantity | Accepted in 2026 | Sixteen exemplars |
|---|---|---|
| Abstract, words | 179 [137, 204] | 176 [138, 213] |
| Introduction, words | 1180 [613, 2143] | 1516 [614, 2340] |
| Main text prose, words | 6671 [4678, 8771] | 6979 [3456, 9161] |
| Sections | 7 [5.4, 8] | 6.5 [5, 8] |
| Words per sentence | 20 [18, 24.6] | 19 [16, 21] |
| Theorems, propositions and corollaries in the main text | 6 [2, 11.6] | 6 [2.5, 11] |
| Displays per 1000 words | 4.1 [2.1, 8.9] | 5.7 [4.0, 7.1] |
| Sentences inside a paragraph opening with a logical connective | 17% [14%, 26%] | 18% [13%, 22%] |
| Median caption of a paper, words | 20 [8, 49] | 27 [4, 68] |

The exemplars were measured when a line break with a length (`\\[2pt]`) still counted as a display. In two of the 25
papers of 2026 this had added a fifth or more to the count and in the others at most 4%, so the upper end for the
exemplars may be a little too high. The last row takes the median over all captions of the main text (figures, tables, algorithms) within each
paper first; 24 of the 25 papers and 15 of the sixteen exemplars have captions. Pooled over the main texts of the
25 papers, the 140 figure captions have a median of 35 words and a 90th percentile of 73
(30 of them are panel labels or titles under eight words); the 43 table captions have 16 and 52.

How many of the 25 papers do each of the following. The counts say what is common; none of them is
a rule of a journal. The rules drawn from them are in the file that owns the subject.

| Practice | Papers | Rule in |
|---|---|---|
| A performance number in the abstract | 0; one gives a statistical rate and one the order of convergence of an algorithm | `stat-writing-principles.md`, "Abstract Formulas" |
| Monte Carlo standard errors in a simulation table | 1, for one of its five metrics | `stat-evidence-checks.md`, "Monte Carlo error" |
| Monte Carlo error shown in at least one figure | 5 | the same |
| A plot or regression of the error against its rate | 1 | `stat-evidence-checks.md`, "Evidence for a rate" |
| A table that compares rates | 1; three more compare assumptions, properties or concepts | `stat-theory-writing.md`, "Comparison Tables" |
| A conclusion inside a caption | about 5, judged by hand | `stat-figure-design.md`, "Caption Discipline" |
| Best values set in bold | 1 | `stat-figure-design.md`, "Tables" |
| A recommendation on which setting to use | at least 11 | `stat-evidence-checks.md`, "Choice of setting" |
| A proof sketch in the main text | 1 | `stat-theory-writing.md`, "Proof Sketches in the Main Text" |
| Contributions set as a list | 3 | `stat-writing-principles.md`, "Contribution Statements" |
| A separate section on the limitations of the paper | 0 | `stat-writing-principles.md`, "Discussion Section" |

With four ICML and NeurIPS papers of the same period, the main texts hold 180 theorems, propositions
and corollaries. Of these, 174 open with their hypotheses or setting and 147 carry no list of several
conclusions; the median statement has 47 words.

## Logic of each part

### Introduction

- **Open on the object or the problem**, not on a survey of a field. Opening on the growth of a
  research area is rare (one of sixteen). The setting appears in symbols, a displayed model or the data
  structure, within the first three paragraphs at AoS. JASA papers more often describe the
  problem in words and formalize it in Section 2, though some display the model in the
  introduction.
- **Make the gap concrete with one device**: a named existing method that fails in a named
  regime, shown by a counterexample, a two-line calculation, a rival rate, a figure, or a number.
  Saying that a topic has received little attention is rare and is never the only evidence of a
  gap. The paper returns to this failure later and resolves it explicitly, in theory, in
  simulation, or both.
- **State the idea in one or two sentences** before the contributions.
- **State the main result in the introduction with its scope in the same sentence**: the
  conditions, the regime, the logarithmic factor, the model class. A guarantee is almost always
  stated with its condition, in the abstract, the introduction, and the theorem.
- **Contributions in prose** in most papers, sometimes with parallel openers (First, Second). A
  short enumerated list is acceptable when the claims are parallel and each carries its scope.
  Content is technical (a rate, a guarantee, a condition), not adjectival. The strongest papers
  say which parts are standard.
- **Related work** is grouped by approach, and each group ends with a one-sentence contrast with
  this paper. It sits inside the introduction, in its own subsection (more common at AoS), or is
  cited where each tool enters.
- **Roadmap and notation paragraphs are optional.** When present, the roadmap is one or two
  sentences. Many papers introduce notation at the point of use instead of in a notation section.

### Section openings and transitions

- A section opens directly with a definition, a model, or a decomposition, or with a one-clause
  link back to what the previous section left open, often the limit of the previous result. A
  one-clause preview of the section's content ("This section shows that ...") is common. An
  opener that announces without saying anything is not.
- Bridges between results are one sentence that says what the next result delivers.
- Many sections end by naming the defect or question that the next section resolves.

### Linking sentences

- Most sentences open on their subject. The next sentence often starts from a term the previous
  one introduced (a median 28% of adjacent pairs repeat a content word early, against 10% for random
  pairs), or from `This` or `These`; `This` is the most frequent of the sentence openers counted,
  about 1.7 per 1000 words.
- Connectives name a relation. Inside paragraphs, specification (`In particular`, `For example`)
  and sequence (`Then`, `We now`, `Finally`) are the most common, then contrast (`However`, used in
  every paper, about 0.7 per 1000 words) and consequence (`Thus`, `Therefore`). Additive
  connectives (`Moreover`, `Furthermore`, `In addition`) are less frequent than any of these four.
- Contrast and consequence usually sit inside a paragraph. A paragraph opens on its subject, a
  condition or a sequence marker. The rules are in "Linking Sentences and Paragraphs" in
  `stat-style-discipline.md`.

### Presenting results

Main results are framed on both sides. Results rarely appear back to back; when two closely
related results do, they share one reading right after the pair.

- **Before**: definitions and assumptions are stated before the result, and one plain sentence
  previews its conclusion. Some papers give a heuristic first, marked as heuristic
  ("Intuitively", an approximate display).
- **The statement** is compact. A simplified version in the main text, with an explicit pointer
  to the general version in the appendix, is a common way to keep it short.
- **After** (median three sentences, rarely more than six): a plain reading of the conclusion;
  the conditions translated into familiar sufficient cases (sub-Gaussian errors, Lipschitz
  functions, a Gaussian design); a comparison with the best known rate or condition, the
  competitor from the introduction, or the naive estimator; sharpness, or which constants are
  artifacts of the proof; for a bound with several terms, what each term means; and a one-clause
  pointer to the proof.
- **Assumptions** are each read in words, with their role. Each is anchored by a case that
  satisfies it, sometimes a case that violates it, or a note on when it holds automatically or
  can be checked. Papers say which assumptions only simplify the exposition.

### Simulation studies

- **Purpose first** in most papers, usually tied to the theorem the study checks.
- **Design next**, usually covering the data-generating process, the methods compared (with what
  each is built to do), replications, and metrics; the order varies. Nearly every study includes a
  naive, oracle or negative-control reference.
- **Results as trend, then mechanism, then link to theory** ("as Theorem 2 predicts"). Each
  failing competitor gets one sentence with its reason. Performance numbers stay in tables,
  figures and captions; the prose quotes few or none. Captions carry the design, and in these papers
  often the takeaway too; the house rule leaves it to the text. Where Monte Carlo error is shown, a
  caption or table note says what it is.

### Real-data analysis

- The stronger analyses state the scientific question or goal before the data, test a key
  assumption on the data where possible, and report effects with uncertainty (intervals,
  placebo or negative-control checks). Benchmark-style analyses without a question, and effects
  without uncertainty, occur but are not to be imitated.
- The running example or failure from the introduction often reappears here.

### Discussion

- Optional. Several papers end after the data analysis, especially under a length limit.
- When present it is short, typically 200 to 700 words: a summary of one to three sentences that
  repeats the conditions, then one or two specific open problems or extensions. New results are
  rare there, and the abstract is not restated.
- **None of the sixteen has a standalone limitations section** (one has a limitations paragraph
  inside a practical-guidance section). Limitations are stated where their cost arises, after the
  result they bound, or recast as specific open problems.

### Concision devices

- Proofs, general versions and extra experiments go to the appendix, each behind a one-clause
  pointer.
- A table or an algorithm replaces comparative prose or repeated derivations.
- Captions carry design details, so the text does not repeat them.
- One running example is reused rather than several introduced.
- Standard concepts are cited, not redefined. Extensions get one sentence before being deferred.
- The most common weakness, even in published papers, is repetition between the abstract, the
  introduction and the contribution statement. Avoid it.

### Logic devices

- A running competitor or baseline, introduced with the gap and carried through theory,
  simulation and discussion.
- A running example, often with an early figure.
- Section order that mirrors the structure of the argument, with parallel phrasing for parallel
  results.
- Loops that close explicitly: a question then its answer, a failure then its mechanism.
- Labelled conditions defined once and reused by label; short "Recall that" reminders of
  notation.

## Terminology

### Standard terms the exemplars use

| Notion | Standard term |
|---|---|
| How fast an error goes to zero | rate of convergence; converges at rate; minimax rate; rate optimal (up to a logarithmic factor) |
| Matching bounds | upper bound, lower bound; the bound is sharp or attained |
| A loose constant | an artifact of the proof |
| Guarantee at every sample size | finite-sample, non-asymptotic |
| Guarantee without a model | distribution-free; without distributional assumptions (still name what is assumed, such as i.i.d. or exchangeable data) |
| Probability statements | with probability at least $1-\delta$; with probability tending to one; almost surely |
| Modes of convergence | converges in probability, in distribution, almost surely; $O_P$, $o_P$; asymptotically normal |
| Holds over a class | uniformly over $\mathcal{P}$; pointwise versus uniform validity |
| Testing | size, nominal level, valid at level $\alpha$, type I error control, power against an alternative |
| Intervals | coverage, marginal versus conditional coverage, target coverage level, conservative, undercoverage |
| What is estimated | estimand, target of inference, parameter, functional |
| Recoverability | identifiable, identification |
| Robustness to a wrong model | well-specified, misspecified; doubly robust; consistent under misspecification of the outcome model |
| Ideal comparator | oracle; the naive estimator; the plug-in estimator |
| Accuracy | mean squared error, bias, variance, excess risk, prediction risk |
| Noise level | signal-to-noise ratio, noise level |
| User-chosen constants | tuning parameter, regularization parameter, chosen by cross-validation |
| Sample reuse | sample splitting, cross-fitting |
| Data model | data-generating process; i.i.d. copies; exchangeable |
| Monte Carlo | replications, Monte Carlo standard error |
| Conditions | regularity conditions, moment conditions, under Assumptions 1 to 3 |

### Colloquial or metaphorical wording, and the standard term

These are contextual examples. Check the technical meaning before substituting. A tight family of
probability measures stays "tight".

| Avoid | Use |
|---|---|
| the error goes down like, decays fast | converges at rate $n^{-1/2}$ |
| optimal (unqualified) | minimax rate optimal over the class, or unimprovable, with the class named |
| tight, nearly tight | sharp; attains the lower bound up to a constant |
| works for any distribution | distribution-free, with what remains assumed (for example, exchangeability) |
| robust (nothing tested) | name the misspecification it tolerates |
| the method breaks, fails | is inconsistent; undercovers; its size exceeds the nominal level |
| too wide, when coverage exceeds the nominal level | conservative; otherwise wide or inefficient |
| false alarms, detection ability | type I error, power |
| ground truth, the truth | the true parameter; the estimand; the data-generating process |
| knob, hyperparameter | tuning parameter |
| runs, trials | replications |
| error bars | say what they show: standard errors, Monte Carlo standard errors, or 95% intervals |
| significantly better (no test) | smaller mean squared error by a factor of two; reserve "significant" for tests |
| beats, outperforms, superior | has smaller risk than; attains higher power than |
| under mild conditions | under Assumptions 1 to 3, named |
| the model learns, sees, knows, wants | the estimator uses; is fitted to; depends on |
| energy (of a signal or statistic) | sum of squares, squared norm, variance |
| explodes, blows up | diverges, grows without bound |
| kicks in | holds once $n \ge n_0$ |
| sweet spot | the optimal choice of the tuning parameter |
| pipeline, framework (for one procedure) | procedure, method, estimator |
| the simulations prove | the simulations agree with Theorem 2 |

### New terms and acronyms

- A new object is defined in words or by a display first, then named in a defining sentence
  ("We call ...", "We say ... is ... if", "We refer to ... as"), set in italics at first use and in
  plain text afterwards.
- Methods are often named descriptively or with a short suffix on a known method rather than
  with a new acronym. Defined abbreviations vary widely, from 0 in two Biometrika papers to about
  18 in one JASA methodology paper, many of them method labels. Theory papers define fewer (0 to
  about 7).
- One standard term per notion throughout the paper.

### Stock formulations

"we show", "we prove", "we establish", "it follows that", "Recall that", "In particular", "In
contrast", "Intuitively" or "Roughly speaking" for heuristics, "provided that", "under Assumption
2", "In words", "an artifact of the proof". Hedges mark real uncertainty only ("we conjecture",
"we are not aware of").

## House rules stricter than practice

These rules in `stat-style-discipline.md` are deliberately stricter than the exemplars. Keep them.

- Prose parenthetical asides: prohibited, while the exemplars use about one per 1000 words.
- "Note that" at the start of a sentence: cut, while the exemplars use about 0.7 per 1000 words.
- Coined labels: the exemplars occasionally coin a term in quotation marks; the house rule is to
  use the standard term or a plain description.
- Manual emphasis: the exemplars occasionally italicize a key sentence; the house rule allows
  italics only at a term's first definition.
- Captions: the exemplars often close with the takeaway; the house rule is content, panels, units and
  uncertainty (`stat-figure-design.md`).

## Do not imitate

Habits seen in one or two exemplars that should not become rules: priority claims ("we are the
first") and hype adjectives; "significantly" without a test; effects reported without
uncertainty; a discussion that restates the abstract; many acronyms; a method name italicized at
every use; conversational asides and praise of cited work; restating the method several times;
an "In this section" opener on every section.

## Venue tendencies (tentative)

- **AoS**: the formal target displayed early; long introductions with related work in its own
  subsection; a proof pointer after each result; discussion of sharpness.
- **JRSS-B**: more conversational; a roadmap is often absent; the discussion may extend the method.
- **JASA T&M**: an organisation paragraph; assumptions often in one block; simulations
  calibrated to the data; question-first data analysis with intervals. Abstracts at most 200
  words.
- **JASA ACS** (one paper): more acronyms and evaluative language; follow the general patterns
  instead.
- **Biometrika**: short in every part (abstract about 110 to 140 words, introduction 370 to 660);
  the main text may omit the discussion and the numerical section.
