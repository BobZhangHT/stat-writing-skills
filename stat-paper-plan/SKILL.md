---
name: stat-paper-plan
description: "Generate a structured paper outline for a statistics or ML theory paper. Supports theory, methodology, and application paper types. Use when user says \"统计论文大纲\", \"stat paper outline\", \"plan the stat paper\", \"统计应用论文\", \"application paper outline\", or wants to create a paper plan for AoS, JASA T&M, JASA ACS, AOAS, JRSS-B, Biometrika, Bernoulli, EJS, Statistica Sinica, Biostatistics, JCGS, COLT, or ALT."
argument-hint: [topic-or-narrative-doc]
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, Agent, WebSearch, WebFetch, mcp__codex__codex, mcp__codex__codex-reply
---

# Stat Paper Plan: From Research Results to Paper Outline

Generate a structured outline for a statistics, applied statistics, or ML theory paper from: **$ARGUMENTS**

## Constants

- **CLAUDE_REVIEWER_MODEL = `opus` (alias, always the latest Opus)** — Claude model invoked via the Agent tool as a subagent for fast internal review.
- **CODEX_REVIEWER_MODEL = `gpt-6.3-astra`** — External LLM invoked via Codex MCP for senior-statistician external review. Uses `model_reasoning_effort: medium`. Policy: `../stat-shared-references/stat-codex-dialogue.md` (Reviewer Model Policy).
- **REVIEW_MODE = `both`** — Options: `claude` (internal only, fast), `codex` (external only, deep), `both` (claude first, then codex on final draft). Default `both` for high-stakes submissions; switch to `claude` for quick iteration.
- **TARGET_VENUE = `AOS`** — Default venue. Supported:
  - **Theory/methodology venues**: `AOS` (Annals of Statistics), `JASA` (JASA Theory & Methods), `JRSSB`, `BIOMETRIKA`, `BERNOULLI`, `EJS`, `STATSINICA`, `MSL`
  - **Application venues**: `AOAS` (Annals of Applied Statistics), `JASA_ACS` (JASA Applications and Case Studies, formerly JASA_APP), `BIOSTATISTICS`, `STATMED` (Statistics in Medicine), `JCGS`, `JABES`
  - **ML theory conferences**: `COLT`, `ALT`
- **PAPER_TYPE = `auto`** — Auto-detect from content. Options:
  - `theory` — main contribution is theoretical results (rates, bounds, characterizations)
  - `methodology` — main contribution is a new method with theory + empirics
  - `application` — main contribution is solving a real scientific problem; data and findings drive the paper
  - `auto` — infer from the input narrative and target venue
- **MAX_PAGES** — The venue's length in the Submission Facts table of `../stat-shared-references/stat-venue-checklists.md`; read what it counts and whether it is a rule or advice. Where the table has no number, take the length of three recent papers in the venue.
- **Caveat**: the table carries the date of each check. Read the venue's live page again before submission.

## Inputs

The skill expects one or more of these:

1. **NARRATIVE_REPORT.md** or **STORY.md** — research narrative with claims, theorems, evidence
2. **Theorem statements and proof outlines** — formal results with their proof plans
3. **Simulation results** — JSON files, tables, figures from experiments
4. **IDEA_REPORT.md** — from idea-discovery pipeline
5. **Existing draft** — partial LaTeX or notes to restructure
6. **For application papers**:
   - **DATA_DESCRIPTION.md** — dataset description, source, variables, exploratory analysis
   - **APPLICATION_REPORT.md** — analysis results, scientific findings, domain interpretation
   - **EDA outputs** — exploratory figures, tables, summary statistics

If none exist, ask the user to describe the paper's main theorem, method, or application in 3-5 sentences.

### Detecting Paper Type

If `PAPER_TYPE = auto`, infer from inputs:

- **Application paper signals**: a specific dataset is named in the narrative; the scientific question precedes the method; substantive findings are emphasized; target venue is AOAS, JASA_ACS, BIOSTATISTICS, STATMED, JCGS, or JABES
- **Theory paper signals**: focus is on rates, bounds, or characterizations; data is secondary or absent; target venue is AOS, BERNOULLI, EJS, COLT, ALT, or MSL
- **Methodology paper signals**: focus is on a new method with both theory and empirics; data analysis is illustrative rather than central; target venue is JASA T&M, JRSSB, BIOMETRIKA, STATSINICA

If signals are mixed, ask the user explicitly. The paper type determines section structure, theory depth, and length allocation.

## Files, Gates and End States

The project root is the folder that holds, or will hold, `paper/`: the current folder unless the user names another. `<project-name>` is the name of that folder unless the user gives one.

| File, in the project root | Step | What has to hold before drafting |
|---|---|---|
| `PAPER_PLAN.md` | 1-6, 8 | every theorem, claim and finding is matched to its evidence, present or planned, and the evidence checks are answered for every simulation and data analysis |
| `PROOF_ARCHITECTURE.md`, if there are proof packages | 3 | `proof_architecture_check.py --stage plan` exits 0, run with `--lock` once the lock file exists. Its INFO lines are work for drafting and keep no plan a DRAFT |
| `PRIOR_WORK_MATRIX.md` | 5.5 | 5 to 10 rows, every one with `Citation Verified = yes`; a row with `Novelty Risk = HIGH` is reframed or matched to evidence |
| `TECHNICAL_RISK_REGISTER.md` | 5.6 | the author has signed off every `CRITICAL` and `HIGH` row; and whatever the severity, a risk to a claim of the abstract, introduction, contribution list or discussion is `CLOSED`, or the claim is downgraded in writing |
| `papers/<project-name>/cited_results.lock.md` | 3, 5.7 | the file exists and still has the rows it had. A row is in force for each matrix row that resolves to a cache entry, and for each `IMPORT` or `REPROVE_ATTRIBUTED` row of the proof register, at its Lock site, for its Reference and with a purpose that its decision allows (Step 3) |
| `PAPER_PLAN_REVIEW.md` | 7 | the passes of `REVIEW_MODE` have run, and every issue, minor ones too, is fixed, answered or recorded as a disagreement |

`PAPER_PLAN.md` carries one of two states. The state sums up the files when it was written; if a file has changed since, the table decides and the state is corrected:

- **READY**: everything in the last column holds.
- **DRAFT**: something does not. Write what is missing first under "Next Steps", with what would close it and who has to act, and tell the user. A DRAFT plan is a useful result; drafting the paper waits for READY.

A sign-off comes from the author, and a `yes` from a check that was run. Never fill in either to reach READY.

## Workflow

### Step 1: Extract Claims, Theorems, Data, and Evidence

Read all available documents. What to extract depends on paper type.

**For theory and methodology papers, extract:**

1. **Main theorems** (1-3 primary theoretical results for theory; 2-4 for methodology)
2. **Supporting results** (lemmas, propositions, corollaries)
3. **One-sentence contribution** (what the paper proves or proposes)
4. **Assumptions** needed for each result
5. **Evidence**: which simulations verify which theorems, which real data demonstrates practical value
6. **Known limitations**
7. **The closest prior result** for each main result, and what improves on it: a rate, an assumption, a property or a concept

**For application papers, additionally extract (often this is the dominant input):**

1. **The scientific question** (what substantive question is the paper answering)
2. **The dataset**: source, size, structure, variables, time period, collection method
3. **Key data characteristics**: features of the data that pose statistical challenges (dependence, missingness, dimension, heterogeneity, censoring, mixed types)
4. **Domain context**: what the field currently knows or assumes
5. **Limitations of current domain practice**: what standard methods are used and why they are inadequate
6. **Substantive findings**: what the analysis revealed about the scientific question
7. **Comparison methods**: which methods practitioners use that should be benchmarked
8. **Validation strategy**: the kind that fits the goal, prediction or inference (`../stat-shared-references/stat-evidence-checks.md`)
9. **Reproducibility**: data availability, code, computational requirements
10. **Light theoretical results** (typically 1-2 main theorems max)

Build the matrices below. The columns are fixed; `references/matrix-examples.md` shows filled rows.

**Theorems-Evidence Matrix**, one row per numbered result. `Verified by` names the simulation or comparison that the paper relies on, or says why there is none; `Status` is Proved, Proof planned or Open.

```markdown
| Result | Statement (informal) | Assumptions | Verified by | Status |
|--------|---------------------|-------------|-------------|--------|
```

**Claims-Evidence Matrix**, one row per claim that the abstract, the introduction or the discussion will make. `Status` is Supported, Partially supported or Open.

```markdown
| Claim | Evidence | Status | Section |
|-------|----------|--------|---------|
```

**Findings-Evidence Matrix**, for application papers and often their most important planning artifact. An exploratory finding is marked as one, with the number of patterns examined, and its validation uses data that did not suggest it or a correction for the selection.

```markdown
| Finding | Statistical evidence | Validation | Domain significance | Section |
|---------|---------------------|------------|--------------------|---------|
```

**Data-Challenges Matrix**, for application papers. For missing data the response starts with the target parameter and the mechanism.

```markdown
| Data feature | Statistical challenge | Methodological response |
|--------------|----------------------|------------------------|
```

These matrices ensure that the application paper's structure flows from data → challenge → method → finding, rather than from method → demonstration.

### Step 2: Determine Paper Type and Structure

Before committing to a structure, read `../stat-shared-references/stat-writing-principles.md` for the narrative arc.

**IMPORTANT**: Section count is flexible (5-9 sections). Choose what fits the content. The page counts below are planning estimates of these skills, not limits of a venue; MAX_PAGES caps the total.

**Theory paper (main contribution is theorems/bounds):**
```
1. Introduction (2-3 pages)
2. Problem Setup and Assumptions (2-3 pages)
3. Main Results (3-5 pages)
   — theorem statements, comparison with the closest prior results
4. Estimation / Methodology (1-2 pages)
   — the estimator/test/procedure if not already in Setup
5. Simulation Studies (2-3 pages)
6. Discussion (1-2 pages)
— Supplement: full proofs, additional simulations
```

**Theory paper with real data:**
```
1. Introduction (2-3 pages)
2. Problem Setup and Assumptions (2-3 pages)
3. Main Results (3-5 pages)
4. Simulation Studies (2-3 pages)
5. Real Data Analysis (2-3 pages)
6. Discussion (1-2 pages)
— Supplement: full proofs, additional results
```

**Methodology paper:**
```
1. Introduction (2-3 pages)
2. Background and Notation (1-2 pages)
3. Proposed Method (3-4 pages)
   — algorithm, implementation, tuning
4. Theoretical Properties (2-3 pages)
   — consistency, rates, efficiency
5. Computation (1-2 pages)
   — algorithm complexity, practical considerations
6. Simulation Studies (3-4 pages)
7. Application / Real Data Analysis (2-3 pages)
8. Discussion (1-2 pages)
— Supplement: proofs, additional simulations and data analysis
```

**Application paper (AOAS, JASA ACS, Biostatistics, JCGS):**
```
1. Introduction (2-3 pages)
   — scientific question, data, statistical challenges,
     findings preview, contributions
2. Data and Scientific Background (2-4 pages)
   — domain context, dataset description, EDA figures,
     statistical challenges revealed by the data
3. Methodology (3-4 pages)
   — model formulation, estimation, inference (scoped to problem)
4. Theoretical Properties (1-2 pages, LIGHT)
   — 1-2 main theorems only (consistency, asymptotic distribution)
   — heavy theory in supplement
5. Simulation Studies (2-3 pages)
   — DGPs informed by the real data
   — comparison with domain-standard methods
6. Application / Real Data Analysis (4-6 pages) ← LARGEST SECTION
   — analysis setup
   — main analysis with substantive findings
   — comparison with existing approaches in the field
   — validation that fits the goal (prediction or inference)
   — substantive interpretation
7. Discussion (1-2 pages)
   — substantive findings summary
   — methodological summary
   — practical recommendations for practitioners
   — limitations
   — extensions and open questions
— Supplement: full proofs, data description, additional
  simulations, additional analyses, software docs
```

**Application paper alternative (heavily validated):**
```
1. Introduction
2. Data and Background
3. Methodology
4. Theoretical Analysis (light)
5. Computation
6. Simulation Studies
7. Main Application
8. Sensitivity and Validation
9. Discussion
```

Use the alternative when validation is itself a major contribution (e.g., demonstrating robustness across multiple datasets or settings).

A requirement for the data section, the simulations, the application or the validation belongs to the role of the section. It holds under whatever number the plan gives that section, and a planned validation section carries the validation.

Read `../stat-shared-references/stat-application-writing.md` before locking in the application paper structure.

**COLT/ALT theory paper** (12 pages before the appendix: the limit at COLT; at ALT, which sets none, a planning budget, because reviewers need not read further):
```
1. Introduction (2 pages)
2. Problem Setup and Preliminaries (1-2 pages)
3. Main Results (3-4 pages)
4. Proof Techniques / Analysis (2-3 pages)
   — enough of the argument for a reviewer who does not open the appendix
5. Experiments (at most 1 page, optional)
6. Discussion and Open Problems (at most 1 page)
— Appendix: complete proofs
```

### Step 3: Section-by-Section Planning

Fill the template for the paper type in `references/section-plan-templates.md`: one for theory and methodology papers, one for application papers. For each section it asks for the content, the planned figures and tables, and the estimated length. An application paper gives the most space to the data section and the application, and its simulations are built from the data.

Two decisions are taken here and not left to drafting:

- **Comparison with prior work.** For each main result, name the closest prior result and what improves on it. Plan a table when the contribution is easier to see beside several prior results; the contribution decides whether it compares rates, assumptions, properties or concepts ("Comparison Tables" in `../stat-shared-references/stat-theory-writing.md`). Otherwise plan the sentence that follows the theorem.
- **Evidence.** Answer the six checks of `../stat-shared-references/stat-evidence-checks.md` for every planned simulation and data analysis: multiple testing, data overlap, missing data, failed runs, type of band, choice of setting. Fix the kind of validation by the goal, before there are results.

**Proof plan** (papers with proof packages): reconcile `PROOF_ARCHITECTURE.md` against every package (`../stat-shared-references/proof-architecture-register.md`). Resolve each attribution-candidate, mint `SI-` rows for steps two or more results share, and assign Locations. For every `IMPORT` / `REPROVE_ATTRIBUTED` row, open the source and compare its statement with the obligation of the package. Only then add the row of `cited_results.lock.md` (Step 5.7 says how the file is created) and write its first two cells into the register, as Lock site and Reference. The purpose is `load_bearing` or `standard_tool` for an import and `attribution` for a re-proof. The bridge column holds `form: <constants, dimension, dependence>` for a standard tool, and the relation and the package obligation for a re-proof (`variant; PROOF_PACKAGE_x.md#O1`). Mark whatever is still open there with `TBD`: the gate goes by that mark. The script compares the source in the two files, for a re-proof also the obligation with the Sources of the row, and asks for the level and for these entries, filled in. Whether they are true, and whether the hypotheses of the source hold here, is known from this reading only. Such a row points to a cache entry, so the decision stays `PENDING` while its source has none, also when there is no cache at all. Then run `python3 "$HOME/.claude/skills/stat-shared-references/scripts/proof_architecture_check.py" --register PROOF_ARCHITECTURE.md --stage plan --lock "papers/<project-name>/cited_results.lock.md"`; leave `--lock` out only while that file does not exist. The INFO list, with every `PENDING` row in it, is the work left before `stat-paper-write` Step 2.6.

The rest of the supplement is planned in "Planning for Main and Supplement Separation" below.

### Step 4: Figure and Table Plan

For **theory and methodology papers**:

```markdown
## Figure Plan (theory/methodology)

| ID | Type | Description | Data Source | Section | Priority |
|----|------|-------------|-------------|---------|----------|
| Fig 1 | Conceptual | Problem illustration or method overview | manual | §1 | HIGH |
| Fig 2 | Line plot | Rate check, in the form for its kind of claim (`../stat-shared-references/rate-verification-designs.md`) | sim results | §5 | HIGH if a simulation supports a rate |
| Fig 3 | Box plot or dots with intervals | Method comparison across DGPs | sim results | §5 | HIGH |
| Fig 4 | Line/scatter | Real data analysis results | data | §6 | MEDIUM |
| Table 1 | Comparison | This paper beside the closest prior results | manual | §3 | HIGH if a sentence cannot show it |
| Table 2 | Simulation | MSE/coverage comparison, with replications and Monte Carlo error | sim results | §5 | HIGH |
| Table 3 | Real data | Method comparison on real data | data | §6 | MEDIUM |
```

For **application papers** (figures are weighted toward §2 EDA and §6 application):

```markdown
## Figure Plan (application paper)

| ID | Type | Description | Data Source | Section | Priority |
|----|------|-------------|-------------|---------|----------|
| Fig 1 | EDA overview | Visual summary of the dataset | real data | §2 | HIGH |
| Fig 2 | EDA | Visualization of statistical challenge in data | real data | §2 | HIGH |
| Fig 3 | EDA | Secondary data feature (dependence, missingness, etc.) | real data | §2 | MEDIUM |
| Table 1 | Descriptive | Variables, counts, summary statistics | real data | §2 | HIGH |
| Fig 4 | Sim | Method comparison (informed by real-data DGPs) | sim results | §5 | HIGH |
| Table 2 | Sim | Comparison metrics, with replications and Monte Carlo error | sim results | §5 | HIGH |
| Fig 5 | Application main | Primary analysis result | analysis | §6 | HIGH |
| Fig 6 | Application | Comparison with domain-standard method | analysis | §6 | HIGH |
| Fig 7 | Validation | Result of the validation planned for the goal | analysis | §6 | HIGH |
| Fig 8 | Sensitivity | Main result under the alternatives to a modeling choice | analysis | §6 | MEDIUM if the conclusions rest on that choice |
| Table 3 | Application | Estimated parameters with CI | analysis | §6 | HIGH |
```

For application papers, **the EDA figures in §2 and the analysis figures in §6 are the paper's most important visuals**. Plan them carefully, with short captions and the reading of each figure in the text (`../stat-shared-references/stat-figure-design.md`).

### Step 5: Assumption Dependency Map

Create a visual dependency map:

```markdown
## Assumption Dependencies

Theorem 1 (Upper bound) ← (A1) sub-Gaussian noise
                        ← (A2) Sobolev smoothness
                        ← (A3) Design density bounded

Theorem 2 (Lower bound) ← (A2) Sobolev smoothness
                        ← its construction: Gaussian noise, uniform design

Theorem 3 (CLT)         ← (A1)-(A3) [same as Thm 1]
                        ← (A4) Bandwidth condition

Proposition 1 (Computation) ← no statistical assumptions

Note: Thm 2 matches Thm 1 because its construction satisfies
(A1)-(A3), Thm 1 is uniform over that class, both use the same loss
and risk, and the two rates agree to the stated precision (say
whether up to a log factor). A lower bound on a subclass
is one for the full class; a construction outside (A1)-(A3)
would say nothing about Thm 1.
```

### Step 5.5: Build the Prior Work Matrix (required)

Before locking the outline, create `PRIOR_WORK_MATRIX.md` in the project root. Drafting does not begin until the closest 5-10 papers have been compared at the level of problem, assumptions, results, and evidence. This is the primary defense against the most common reason papers are rejected from Big Four venues: the result is real but is not positioned against an existing close paper.

Use this schema:

```md
# PRIOR_WORK_MATRIX

| ID | Reference | Venue/Year | Paper Type | Problem / Estimand / Setting | Closest Overlap With Our Paper | Their Main Result or Claim | Their Assumptions / Scope | Their Evidence | What They Do Not Do | Our Exact Delta | Evidence We Must Show | Read In Full | Citation Verified | Novelty Risk |
|----|-----------|------------|------------|-------------------------------|-------------------------------|----------------------------|---------------------------|----------------|---------------------|-----------------|-----------------------|--------------|------------------|-------------|
```

A filled row is in `references/matrix-examples.md`.

Rules:
- The matrix must contain 5-10 rows covering the closest existing work.
- For each row, the `Our Exact Delta` column must be a sentence the author can defend in a referee report.
- Any row with `Novelty Risk = HIGH` must be either reframed (so the delta is clearer) or matched to specific evidence the paper will show.
- `Citation Verified` must be `yes` before the row is allowed to influence drafting. Use the DBLP and CrossRef commands in Step 4 of `../stat-paper-write/SKILL.md`.
- Without network access, or when a source cannot be reached: build the rows from the papers in the project's own files, write `no` in `Citation Verified` with the reason, and list the searches still to be run. Do not add a paper from memory; without any paper the matrix has no rows. The plan stays a DRAFT.
- `Read In Full` records which parts of the cited paper were actually read (theorem, abstract, full paper). For comparative claims that depend on the cited paper's assumptions or rates, the relevant theorem must be read in full, not just the abstract. Citing a paper for what we assume it says is the most common source of overclaim in statistics papers. **Each `Read In Full` value should resolve to a literature cache entry**: format `paper:<bibkey>#<result_id>` per `../stat-shared-references/literature-cache-protocol.md` (shipped by `stat-theory-skills`; the cache itself is `~/.claude/literature_cache/`). Cache hits at `independently_checked` or higher satisfy `Read In Full` without re-fetching; cache misses require the fresh-read protocol below and a cache write-back to the inbox. If the cache root does not exist, every lookup is a miss: run the fresh-read protocol, skip the write-back, and write `cache absent` in `Read In Full` beside what was read.
- `Citation Verified` reflects the cache entry's verification state: `yes` requires the cache entry at `source_checked` or higher. With the cache absent, `yes` requires the DBLP/CrossRef check plus the fresh read recorded in `Read In Full`, marked `cache absent`.

The matrix feeds directly into `CLAIM_SUPPORT_MAP.md`, built in `stat-paper-write` Step 2.5 from this matrix and from `TECHNICAL_RISK_REGISTER.md`. Every positioning claim and every technical comparative claim in the drafted paper must trace back through `CLAIM_SUPPORT_MAP.md` to a row of `PRIOR_WORK_MATRIX.md` and through the project's `papers/<project>/cited_results.lock.md` to a cache reference. With the cache absent, the fresh-read evidence in `CLAIM_SUPPORT_MAP.md` supports drafting, and the missing cache reference stays an open item through submission review.

Read `../stat-shared-references/stat-positioning-and-claims.md` for the full positioning-audit and claim-strength-audit protocol, including how to search for missing close prior work, recent preprints among it. The first step in any literature search is now a cache-consult per `literature-cache-protocol.md`.

### Step 5.6: Build the Technical Risk Register (required)

Also before drafting, create `TECHNICAL_RISK_REGISTER.md` in the project root. This identifies hidden risks in the theorems, simulations, and claims so they are surfaced before language hardens.

```md
# TECHNICAL_RISK_REGISTER

| Risk ID | Component | Claim at Risk | Failure Mode | Why This Might Fail | Severity | Likelihood | Required Check or Mitigation | Owner | Status |
|---------|-----------|---------------|--------------|---------------------|----------|------------|------------------------------|-------|--------|
```

`Severity` is CRITICAL, HIGH, MEDIUM or LOW; `Status` is OPEN or CLOSED. Filled rows are in `references/matrix-examples.md`.

Rules:
- Any claim that appears in the abstract, introduction, contribution list, or discussion must have either `Status = CLOSED` or an explicit written downgrade of the claim.
- `CRITICAL` and `HIGH` rows require human sign-off before the paper proceeds to drafting. Record it in `Status` with its date, "OPEN, accepted by the author 2026-05-04".
- The register is updated in `stat-paper-write` after the first full draft (Step 5.5) and goes to its last review pass (Step 6).

### Step 5.7: Initialize the citation lock manifest (required)

`papers/<project-name>/cited_results.lock.md` is the project's canonical record of which cache entries the project's citations depend on, with the verification level at decision time. It prevents retroactive contamination if the global literature cache is later edited.

The file is created once, by the first step that needs a row: Step 3, an earlier proof repair, or this one. If it does not exist, create it with the header and the empty table below. If it exists, read it and keep every row, since an empty table written over it would erase decisions about proofs.

Then append one row per `PRIOR_WORK_MATRIX.md` row whose `Read In Full` resolves to a cache entry, unless a row in force already records the same. The schema and ownership rules live in the shared `../stat-shared-references/cited-results-lock-protocol.md`.

```markdown
---
artifact: project_citation_lock
project: <project-name>
generated: <YYYY-MM-DD>
generator: <the skill that creates the file, its version and step, e.g. stat-paper-plan Step 5.7>
---

# Citation Lock Manifest

| Citation site | Reference | Citation purpose | Role in literature | Role relative to current paper | Source version at decision | Entry hash at decision | Verification level at decision | Axis or lineage bridge recorded | Decision date |
|---|---|---|---|---|---|---|---|---|---|
| `PRIOR_WORK_MATRIX.md#row-1` | `paper:<bibkey>#<result_id>` | `lineage_positioning` | (from cache `role_in_literature`) | `lineage_predecessor` (typical for prior work matrix) | (from cache) | (from cache) | (from cache `verification_status`) | `primary_line: <line>` | <today> |
```

Downstream skills (`stat-paper-write` Steps 2.5 and 5.5, `stat-polishing` Step 3 (positioning audit), `proof-repair` Steps 4 and 5C) append rows for new citation sites; they do not edit existing rows, except to correct a line that the scripts cannot use (Update Discipline, item 6, in the protocol). `proof-writer` writes none: the skill that calls it does. See `cited-results-lock-protocol.md` for the full ownership map and update discipline.

When no row qualifies, for example because the literature cache is absent, a new file keeps its empty table. The gate of `stat-paper-write` then reports a WARN, which stays an open item, while a missing file stops it. With a proof register, run its check again when this step is done, with `--lock`.

If a `PRIOR_WORK_MATRIX.md` row's `Read In Full` cell does not resolve to a cache entry yet (i.e., the paper has not been read or cached), leave that row out of the lock manifest at initialization. The downstream skill that first uses the citation creates the row when it triggers the literature search and cache write-back.

### Step 6: Citation Scaffolding

```markdown
## Citation Plan
- §1 Intro: [foundational refs] (problem motivation), [prior work refs] (existing rates)
- §2 Setup: [refs for model class], [refs for assumption conditions]
- §3 Main Results: [refs for the closest prior results], [refs for proof techniques]
- §5 Simulations: [refs for comparison methods]
- §6 Real Data: [refs for dataset], [refs for domain context]
```

**Citation rules:**
1. NEVER generate BibTeX from memory
2. Verify via DBLP/CrossRef/Semantic Scholar
3. Prefer published versions over arXiv when available
4. For statistics references, check MathSciNet as well
5. Flag uncertain citations with `[VERIFY]`

### Step 7: Cross-Review

The plan is reviewed in up to two passes, depending on `REVIEW_MODE`.

#### Pass A: Fast internal review with Claude subagent

Use when `REVIEW_MODE = claude` or `both`. The Claude subagent reviews for structural and content completeness.

Use the Pass A prompt for the paper type in `references/review-prompts.md`: one prompt for theory and methodology papers, one for application papers. It scores each part of the plan from 1 to 10, to compare the rounds of one plan, and asks for a verdict and for the minimum fix of each weakness.

Apply feedback before moving to Pass B, and record the verdict, the scores, the issues and what was done about each in `PAPER_PLAN_REVIEW.md`. A pass of an earlier session that was not asked for a verdict is listed as `not requested`.

#### Pass B: External senior-statistician dialogue with Codex MCP (GPT-6.3-Astra, medium)

Use when `REVIEW_MODE = codex` or `both`. The external review brings independent judgment from a different model family. This is the recommended final check before drafting begins for serious submissions.

If Codex cannot be reached, write Pass B as `NOT_RUN` with the reason in `PAPER_PLAN_REVIEW.md` and tell the user; the plan stays a DRAFT until it has run or the user drops the pass. A review by another model does not count as this pass ("Reviewer Model Policy" in `../stat-shared-references/stat-codex-dialogue.md`).

**The dialogue principle.** Codex's review is one senior reader's opinion, not a directive. The job of Pass B is to discuss with Codex until both sides converge on what the plan needs, not to apply Codex's feedback wholesale. Read `../stat-shared-references/stat-codex-dialogue.md` before starting. The reference covers when to accept, when to push back with `mcp__codex__codex-reply`, when to log disagreement, common areas where Codex is right or wrong, and the convergence test.

**Step B.1: Initial review call.** Call `mcp__codex__codex` with the model and effort of the Constants, `sandbox: read-only`, and the Pass B prompt in `references/review-prompts.md`. It asks for a verdict, the most important issues with their minimum fix, the theory, methodology or application questions, the positioning, and the expected voice of the draft.

Save the returned `threadId`. The plan author then runs the dialogue per `../stat-shared-references/stat-codex-dialogue.md`. For each issue Codex raises, decide one of three: accept (apply the fix), push back (use `mcp__codex__codex-reply` with the same `threadId`, provide the context Codex lacked, and decide again on its reply), or log disagreement (after a round or two without convergence, record both sides in the review log).

**Step B.2: Targeted follow-up rounds.**

Use `mcp__codex__codex-reply` to iterate. The dialogue is the value, not the initial review. Patterns for these rounds are at the end of `references/review-prompts.md`.

Verify any specific paper, theorem number, or numerical constant Codex cites; LLMs are confident even when wrong on these.

**Step B.3: Convergence and documentation.**

Stop iterating when both sides agree on what the plan needs, or when remaining disagreements are documented with the author's reasoning, or when the dialogue reaches diminishing returns (typically 2 to 4 rounds). Do not iterate indefinitely.

Save the dialogue to `PAPER_PLAN_REVIEW.md` in the project root, including:
- `threadId` for resumability
- Initial verdict
- Round-by-round summary of pushback and Codex's replies
- Final list of accepted criticisms with applied fixes
- Final list of rejected criticisms with the author's reasoning
- Outstanding disagreements between Claude review and Codex review (these often signal genuine ambiguity worth checking with a human supervisor)
- Mock referee report if requested

Apply the accepted criticisms (not all criticisms) before finalizing the plan. Carry the documented disagreements forward; they may matter at submission time.

### Step 8: Output

Save to `PAPER_PLAN.md`:

```markdown
# Statistics Paper Plan

**Title**: [working title]
**One-sentence contribution**: [what the paper proves, proposes, or discovers]
**Venue**: [target venue]
**Type**: [theory / methodology / application]
**Date**: [today]
**State**: [READY / DRAFT, from "Files, Gates and End States"]
**Page budget**: [estimated pages main + supplement]

## Theorems-Evidence Matrix
[from Step 1 — present for all paper types]

## Claims-Evidence Matrix
[from Step 1 — present for all paper types]

## Findings-Evidence Matrix (application papers only)
[from Step 1]

## Data-Challenges Matrix (application papers only)
[from Step 1]

## Prior Work Matrix
[from Step 5.5 — saved as separate file `PRIOR_WORK_MATRIX.md` and summarized here]

## Technical Risk Register
[from Step 5.6 — saved as separate file `TECHNICAL_RISK_REGISTER.md` and summarized here. Any `CRITICAL` or `HIGH` rows must be acknowledged before drafting.]

## Structure
[from Steps 2-3, section by section]

## Assumption Dependency Map
[from Step 5]

## Figure and Table Plan
[from Step 4]

## Citation Plan
[from Step 6]

## Reviewer Feedback
[from Step 7, summarized]

## Next Steps
- [ ] [DRAFT only, first: each condition that does not hold, what would close it, who has to act]
- [ ] /stat-paper-write to draft LaTeX, once the state is READY
- [ ] Figures from the figure plan, EDA figures included for application papers (`../stat-shared-references/stat-figure-design.md`)
- [ ] Compile the main paper and the supplement, then run the audit of `../stat-shared-references/stat-latex-audit.md`
```

## Key Rules

### General rules (all paper types)

- **Large file handling**: If the Write tool fails due to file size, retry using Bash to write in chunks.
- **Do NOT generate author information** — leave anonymous or placeholder
- **Theorems-Evidence Matrix is the backbone** — every theorem maps to its proof and to the check the paper relies on, if any; every simulation supports a claim
- **Assumptions are first-class citizens** — plan them as carefully as the theorems
- **Simulation DGPs must be specific** — state the model, parameters, and purpose for each
- **Page budget**: hard where Submission Facts says rule, soft where it says advice.
- **Proof plan matters** — decide main body vs supplement allocation during planning, not during writing
- **Open problems in Discussion** — statistics reviewers value honest identification of what remains unknown

### Theory/methodology paper rules

- **The comparison with the closest prior result is planned in §3** — in the text or in a table, whichever suits the contribution
- **Front-load the contribution** — the one-sentence contribution, with the main rate if there is one, is clear by the end of the Introduction

### Application paper rules

- **Application papers are data-first** — the dataset and scientific question drive the entire paper plan; method serves the application, not vice versa
- **Findings-Evidence Matrix is mandatory** — every claimed finding must map to specific evidence and validation
- **Data-Challenges Matrix is mandatory** — every methodological choice must be motivated by a documented data feature
- **The data section must be substantive** — plan 2-4 pages with EDA figures, not a token paragraph
- **The application must be the largest section** — plan 4-6+ pages with multiple analyses
- **Theory must be light** — plan 1-2 theorems max in main body; a further result goes to the supplement only when the main line uses it or the text announces it
- **Simulation DGPs must be informed by the real data** — sample size, distributions and dependence mirror what the data section shows; missing values follow the assumed mechanism
- **Domain-standard methods must be in the comparison** — not just statistical baselines
- **Validation must be planned upfront** — the kind that fits the goal, prediction or inference
- **Reproducibility must be planned** — data availability, code repository, replication script all need to be addressed in the plan
- **Both audiences must be served** — the plan should be evaluated for clarity to statisticians AND domain scientists
- **Lead with findings** — application paper abstracts and introductions must name what was discovered, not just what method was used

### Reference reading

- For application papers, **read `../stat-shared-references/stat-application-writing.md`** before finalizing the plan
- For theory papers, **read `../stat-shared-references/stat-theory-writing.md`** when planning §3
- For all papers, **read `../stat-shared-references/stat-venue-checklists.md`** before locking the venue
- For all papers, **read `../stat-shared-references/stat-style-discipline.md`** when planning the contribution bullets, abstract structure, and figure plan
- For all papers, **read `../stat-shared-references/stat-figure-design.md`** when planning the figures and tables
- For all papers with a simulation or a data analysis, **read `../stat-shared-references/stat-evidence-checks.md`** in Step 3

### Planning for Main and Supplement Separation

Plan how the main paper and supplement relate, based on `SUPPLEMENT_MODE` defaults (see `stat-paper-write` Constants for the venue mapping).

For `SUPPLEMENT_MODE = separate_self_contained` (default for JASA, AoS, JRSS-B, Biometrika, AOAS, EJS, Bernoulli, Statistica Sinica, JASA ACS, JCGS, JABES, Statistics in Medicine, MSL): the main paper and supplement will be submitted as two independent PDF files with no cross-file LaTeX references. Plan the section split with this constraint in mind.

For `SUPPLEMENT_MODE = linked_appendix` (default for Biostatistics, COLT, ALT): the supplement is part of the same review workflow and cross-references are expected. The planning constraint is lighter.

The rest of this subsection describes the more demanding `separate_self_contained` case.

- Decide what goes in the main body and what goes in the supplement during planning, not during writing.
- The supplement compiles alone but assumes the reader has read the main paper: plan no notation section and no restated theorems unless the venue requires them. Plan few formal results, with the main proofs first and the auxiliary arguments after them (`stat-theory-writing.md`, "Fewer formal results", "Supplement layout", "The supplement assumes the main text").
- Cross-references between main and supplement are fragile. Plan for textual references ("Section S.2 of the Supplement") rather than `\ref` cross-file links.
- For application papers, plan only what the main text points to, in the order of `stat-theory-writing.md` ("Supplement layout"): proofs first, then data and preprocessing details, additional simulations, additional analyses and reproducibility. Data details that the proofs use come before the proofs.
- For theory papers, plan the main line: every supplement unit is used by a main-result proof, or is an analysis or extension the main text announces, and every supplement section is pointed to from the main text (`stat-theory-writing.md`, "One main line"). Plan a main-text sketch only for a theorem whose key idea is new and that the reader needs to trust or use the result.
- For methodology papers, plan which theoretical properties go to the supplement (often full proofs and extensions) and which stay in the main body (typically consistency and asymptotic distribution statements, with a pointer to the proofs).

When planning, write down the supplement structure explicitly:

```markdown
## Supplement Structure

| Section | Content | Pages (est.) |
|---------|---------|--------------|
| S.1 | Proofs of main results (Theorems 1-3), in main-text order | 8-12 |
| S.2 | Auxiliary results used by several proofs | 5-8 |
| S.3 | Additional simulation studies | 4-6 |
| S.4 | Additional data analysis [for application papers] | 4-6 |
| S.5 | Reproducibility and software details | 2-3 |
```

This planning step prevents the common failure mode of compiling a supplement that depends on main paper labels and breaks when uploaded as a separate file.
