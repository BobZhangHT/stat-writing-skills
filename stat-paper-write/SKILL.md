---
name: stat-paper-write
description: "Draft a statistics, applied statistics, or ML theory LaTeX paper section by section from an outline. Supports theory, methodology, and application paper types. Use when user says \"写统计论文\", \"write stat paper\", \"draft statistics LaTeX\", \"统计应用论文写作\", \"write application paper\", or wants to generate LaTeX for AoS, JASA T&M, JASA ACS, AOAS, JRSS-B, Biometrika, Bernoulli, EJS, Statistica Sinica, Biostatistics, JCGS, COLT, or ALT."
argument-hint: [venue-or-section]
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, Agent, WebSearch, WebFetch, mcp__codex__codex, mcp__codex__codex-reply
---

# Stat Paper Write: Section-by-Section LaTeX Generation

Draft a statistics, applied statistics, or ML theory LaTeX paper based on: **$ARGUMENTS**

## Constants

- **CLAUDE_REVIEWER_MODEL = `opus` (alias, always the latest Opus)** — Claude model invoked via the Agent tool for internal subagent review.
- **CODEX_REVIEWER_MODEL = `gpt-6.3-astra`** — External LLM invoked via Codex MCP for senior-statistician external review at `model_reasoning_effort: medium`. Policy: `../stat-shared-references/stat-codex-dialogue.md` (Reviewer Model Policy).
- **REVIEW_MODE = `both`** — Options: `claude`, `codex`, `both`. Default `both` for journal submissions. Switch to `claude` for quick drafting iteration.
- **SUPPLEMENT_MODE** — controls how the skill writes supplementary material and how the main paper refers to it.
  - `separate_self_contained`: the main paper and supplement are separate submission artifacts. Do not use cross-file LaTeX references. Cite the supplement textually or bibliographically from the main paper. The supplement compiles on its own and assumes the reader has read the main paper.
  - `linked_appendix`: the supplement is expected to be explicitly referenced from the main paper, or the venue normally treats appendix/supplement linkage as part of the workflow. Cross-references from the main paper to the supplement are allowed when the venue supports them.
- **Default `SUPPLEMENT_MODE` mapping used by this skill family**:
  - `separate_self_contained`: AOS, AOAS, BERNOULLI, BIOMETRIKA, EJS, JASA, JASA_ACS, JRSSB, STATSINICA, MSL, JCGS, JABES, STATMED
  - `linked_appendix`: BIOSTATISTICS, COLT, ALT
- **Override rule**: these are defaults, not absolute claims. If the user provides current journal instructions or a venue template that clearly supports a linked appendix, override the default.
- **TARGET_VENUE = `AOS`** — Default venue. Supported:
  - **Theory/methodology**: `AOS`, `JASA`, `JRSSB`, `BIOMETRIKA`, `BERNOULLI`, `EJS`, `STATSINICA`, `MSL`
  - **Application**: `AOAS`, `JASA_ACS` (alias `JASA_APP`), `BIOSTATISTICS`, `STATMED`, `JCGS`, `JABES`
  - **ML theory conferences**: `COLT`, `ALT`
- **PAPER_TYPE = `auto`** — `theory`, `methodology`, `application`, or `auto`.
- **ANONYMOUS = `auto`** — `true` where the Submission Facts table of `../stat-shared-references/stat-venue-checklists.md` hides the authors from the reviewers (JASA, COLT, ALT), `false` where it says that reviewers see them (Biometrika). Where it says *not stated* or *not checked*, read the venue's live page before writing a file with names, and ask the user if the page is silent. When `true`, the manuscript and its supplement carry no names, affiliations, funding, acknowledgments or self-citations that identify the authors. Linked code is anonymous too, also at a journal that leaves this to the authors (house).
- **DBLP_BIBTEX = true** — Fetch real BibTeX from DBLP/CrossRef/MathSciNet.

## Inputs

1. **PAPER_PLAN.md** — outline with Theorems-Evidence Matrix, section plan, assumption map (from `/stat-paper-plan`)
2. **PRIOR_WORK_MATRIX.md** and **TECHNICAL_RISK_REGISTER.md** — the prior work and the risks behind the claims (same source)
3. **NARRATIVE_REPORT.md** — the research narrative
4. **Generated figures** — PDF/PNG files in `figures/`
5. **LaTeX includes** — `figures/latex_includes.tex`, if the figures were made first
6. **Bibliography** — existing `.bib` file, or will create one

If no PAPER_PLAN.md exists, ask the user to run `/stat-paper-plan` first or provide a brief outline.

## Files, Gates and End States

The files are in the project root, the folder that holds `paper/`; `<project>` is the name of that folder unless the user gives one.

| File | Step | Gate |
|---|---|---|
| `PAPER_PLAN.md` and the files of the plan | before 1 | the plan is READY: the files, as they are now, satisfy the table "Files, Gates and End States" of `/stat-paper-plan`. The `State` line only sums them up |
| `CLAIM_SUPPORT_MAP.md` | 2.5, 5.5 | every claim of the front matter has a row, and every such row is `SUPPORTED` or `SUPPORTED with qualification` |
| `TECHNICAL_RISK_REGISTER.md` | 5.5 | updated from the full draft; no risk to a claim of the front matter is open without a written downgrade of the claim, and the author has signed off every `CRITICAL` and `HIGH` row, new ones included |
| `PROOF_ARCHITECTURE.md`, if there are proof packages | 2.6 | the check exits 0 |
| `papers/<project>/cited_results.lock.md` | 2.5, 5.5 | every claim of the map that rests on a cited paper has its row, and the check exits 0. With the literature cache absent such a claim has no row: the reading recorded in the map stands behind it, and the missing cache verification is an open item. A proof decision gets no such exception (Step 2.6) |
| `PAPER_DRAFT_REVIEW.md` | 6 | the passes of `REVIEW_MODE` have run, and every issue, minor ones too, is fixed, answered or recorded as a disagreement |
| `paper/` | 7, 8 | it compiles, the final checks hold, and no marker is left |

A change made after a gate has held opens it again for whatever the change touches. The end state, given in the reply to the user, is read from the files at the end:

- **COMPLETE DRAFT**: every section of the plan is written and every gate holds.
- **PARTIAL DRAFT**: the user asked for some sections only, or a gate does not hold. Name the sections written, each gate that does not hold, what would close it, and who has to act. For a request of some sections the audit (5.5) and the review (6) cover these sections.

When the plan is a DRAFT or a gate cannot be met now, say so first. If the user wants text before that, write only the sections that do not depend on what is missing.

## Writing References

Read these shared references when they improve writing quality:

- **Read `../stat-shared-references/stat-positioning-and-claims.md` before drafting the abstract, introduction, contribution list, theorem statements, related work, or discussion.** This is the primary defense against the two most common Big Four rejection drivers: weak positioning and overclaim. The reference describes the positioning audit, the technical claim strength audit, and the `CLAIM_SUPPORT_MAP.md` artifact.
- Read `../stat-shared-references/stat-writing-principles.md` before drafting the Abstract, Introduction, or when prose needs statistics-specific voice.
- Read `../stat-shared-references/stat-exemplar-calibration.md` before drafting the introduction, the reading after each result, the simulation and data sections, and the discussion. It records how sixteen recent Big Four papers structure each part, and what 25 papers accepted in 2026 have in common.
- **Read `../stat-shared-references/stat-style-discipline.md` during every drafting and clarity pass.** This is the primary defense against AI-shaped prose. It covers the punctuation rules (at most one em-dash per paper, colons and semicolons only at the published rate, no prose parentheticals outside a small whitelist), the same hard emphasis rules (no manual bold or italic outside first-defined technical term and venue-required math bold), AI-template patterns to remove, paragraph and bullet discipline, and COPSS-style scholar writing patterns.
- Read "Layer 3: terminology" in `../stat-shared-references/stat-notation-audit.md` before introducing a name for a concept, condition, method or stage.
- **Read `../stat-shared-references/stat-figure-design.md` before generating or polishing any figure.** It covers the no-title rule, caption discipline, legend placement, sizing, and overlap prevention.
- **Read `../stat-shared-references/stat-evidence-checks.md` before drafting or reviewing a simulation or a data analysis.** It has six checks (multiple testing, data overlap, missing data, failed runs, type of band, choice of setting) and says how much Monte Carlo error to show, when a rate needs evidence, and which validation fits the goal.
- Read `../stat-shared-references/stat-venue-checklists.md` during setup and final checks.
- Read `../stat-shared-references/stat-theory-writing.md` when writing assumptions, theorems, proofs, or comparison tables (especially for theory and methodology papers). It is the one style standard for theory, shared with `/stat-theory-polish`.
- Read `../stat-shared-references/stat-application-writing.md` when writing an application paper (PAPER_TYPE = application), especially the Data and Background section and the Application / Real Data Analysis section.

The references of this skill:

- `references/latex-setup.md`: the preambles of the common venues (for another venue, such as JABES or MSL, take its current template), the files of the project, the preamble of a separate supplement, `math_commands.tex` (Steps 1 and 2).
- `references/application-sections.md`: the section-by-section guide for an application paper (Step 3).
- `references/review-prompts.md`: the prompts of the cross-review (Step 6).

## Main and Supplement Separation

The handling of the supplement depends on `SUPPLEMENT_MODE` (see Constants above).

For `SUPPLEMENT_MODE = separate_self_contained` (default for JASA, AoS, AOAS, JRSS-B, Biometrika, EJS, Bernoulli, Statistica Sinica, JASA ACS, JCGS, JABES, Statistics in Medicine, MSL):

The main paper and supplement are independent PDFs uploaded separately. The supplement is an independent file, not a document for an independent reader.

For `SUPPLEMENT_MODE = linked_appendix` (default for Biostatistics, COLT, ALT):

The supplement is part of the same review workflow, and cross-references between the main paper and the supplement are expected. Use `\ref` across files when the venue's submission system supports it.

The rest of this section describes `separate_self_contained`, which is the more demanding case. The `linked_appendix` case relaxes these rules.

**The supplement must compile alone.** It cannot rely on `\ref`, `\eqref`, `\cite` to labels that live only in the main paper, because the main paper is not compiled when the supplement is compiled. Its reader has read the main paper, so it does not rebuild the paper's setup (`../stat-shared-references/stat-theory-writing.md`, "The supplement assumes the main text").

What this means in practice:

1. **Do not restate what the main paper states.** Title each proof with the result's type and its compiled number in the main paper (for example `Proof of Theorem~1 of the main paper`) and start the argument. Restate a theorem only when the venue requires it. When the supplement proves a different form, state the difference and show how it gives the published result.

2. **No notation section.** Point to the main paper for its notation and assumptions ("Assumption 2 of the main paper"), and define a new object in the proof where it is first needed. A convention that several proofs need and the main text lacks may come first, in a sentence or two.

3. **Avoid cross-references between main and supplement files.** Instead, use textual references that remain readable even when the cross-reference does not resolve:
   - In the main paper: "the full proof is given in Section S.1 of the Supplement" rather than `\ref{sec:proof}` to a label in the supplement
   - In the supplement: "Theorem 1 of the main paper" rather than `\ref{thm:main}` to a label in the main paper
   - The numbers are written by hand: recheck them against the compiled main paper after every renumbering

4. **Compile the supplement as a separate document.** Use `\documentclass` again at the start of the supplement file, with the same class as the main paper. The supplement should produce its own title page (e.g., "Supplementary Material for `[paper title]`").

5. **Bibliography**: each file prints its own, from the same `.bib` file: `\bibliography{references}` in the main file, and `\bibliography{../references}` in the separate supplement, which compiles in its own folder.

6. **Page numbering**: the supplement should restart page numbering at 1, often using S1, S2, ... (capital S prefix).

7. **Equation, theorem, figure, table numbering**: prefix with S in the supplement. For example, Theorem S.1, Equation (S.3), Figure S.2.

The preamble of a separate supplement and an example of a textual reference are in `references/latex-setup.md`.

### Cross-Reference Discipline

When working with separated main and supplement files:

- **Within the main paper**: use `\ref`, `\eqref`, `\cite` freely
- **Within the supplement**: use `\ref`, `\eqref`, `\cite` freely (to labels defined within the supplement)
- **Between main and supplement**: use textual references only ("Section S.1 of the Supplement", "Theorem 1 of the main paper")

For some journals (e.g., AoS-style IMS submissions) the supplement is sometimes attached as appendices to the same compiled PDF. In that case standard cross-references work. The pipeline should default to separated compilation since this is the more robust path and works for all venues.

## Workflow

### Step 0: Backup and Clean

If `paper/` exists, back up to `paper-backup-{timestamp}/`. Never silently destroy existing work. Clean stale section files from previous structures.

### Step 1: Initialize Project

1. Create `paper/` and `paper/supplement/` directories
2. Set up venue template (class file, bibliography style)
3. Settle the macro file: the one the project has, under its own name, or else a new `math_commands.tex` (Step 2)
4. Create section files matching PAPER_PLAN structure. The number of sections is flexible: a theory paper may have 6, a methodology paper 8, an application paper typically 7, or 9 with a validation section of its own, and the application is the longest

### Step 2: The macro file

If the project already has a macro file, keep it and its name, and add only what is missing. Otherwise copy the macros in `references/latex-setup.md` into `math_commands.tex` and add the notation of the paper. The main paper and the supplement import the same file; it is "the macro file" below.

### Step 2.5: Build CLAIM_SUPPORT_MAP.md before drafting front matter

Before drafting the abstract, introduction, contribution list, theorem statements, or discussion, build `CLAIM_SUPPORT_MAP.md`. Read `../stat-shared-references/stat-positioning-and-claims.md` for the full protocol.

Every claim that will appear in the front matter gets a row, with the backing that its type needs and a `Status` (SUPPORTED, SUPPORTED with qualification, NEEDS WORK, OVERCLAIMED, UNVERIFIED):

- a positioning claim: a row of `PRIOR_WORK_MATRIX.md`, and literature support that was read and verified, not just cited
- a technical claim: a row of `TECHNICAL_RISK_REGISTER.md`, or its derivation in the paper
- a claim that is both, such as "weaker assumptions than X": both

Drafting of the abstract, introduction, contribution list, theorem statements, and discussion does not begin until every claim that will appear there has `Status = SUPPORTED` or `SUPPORTED with qualification`. UNVERIFIED claims require literature search; OVERCLAIMED claims require either re-positioning or weakening, with a concrete replacement sentence prepared. A claim that rests on a theorem of the paper whose proof you have not seen is `NEEDS WORK`. When the user wants the text all the same, write the claim as the theorem states it, marked `[AUTHOR: proof of Theorem 1 not seen]`; the draft stays partial.

To verify or refute a claim by literature search, follow Step 3 and "Literature Search Tools" of `../stat-shared-references/stat-positioning-and-claims.md`. The search covers recent preprints, and its queries and date go into the map. If the search cannot be run, or a source cannot be read, the claim stays `UNVERIFIED`: weaken it to what the sources at hand support, with a row for the weaker claim, or leave it out, and list it as open in the report.

**Citations.** Every claim of the map that rests on a cited paper, also one verified long ago, needs its own row in `papers/<project>/cited_results.lock.md`: a row for the same paper at another site or for another purpose does not cover it. Compare the map with the rows and append what is missing, as "The citation lock" in Step 4.5 of `../stat-shared-references/stat-positioning-and-claims.md` says. With the literature cache absent there is nothing to append, and the claims are reported as an open item.

Save `CLAIM_SUPPORT_MAP.md` in the project root and reference its `Claim ID` values when drafting (in comments or notes). Each claim in the drafted prose should be traceable back to a row in the map.

### Step 2.6: Proof architecture gate (theory / methodology papers with proof packages)

Proof packages re-derive known results and inline shared steps, because uncheckable citations are inadmissible. Copied into the paper unchanged, they credit no one and repeat steps. Before drafting the theory section or supplement, the gate below must exit 0. Format and dispositions: `../stat-shared-references/proof-architecture-register.md`.

```bash
python3 "$HOME/.claude/skills/stat-shared-references/scripts/proof_architecture_check.py" --register PROOF_ARCHITECTURE.md --stage draft --lock "papers/<project>/cited_results.lock.md"
```

For an `IMPORT` or `REPROVE_ATTRIBUTED` decision the gate checks that its lock row is in force for the source named under Reference, stands at the level a proof needs (`independently_checked` for `load_bearing`, `source_checked` for `standard_tool` and `attribution`), and has in its bridge column the form of the tool (`form: ...`) or, for a re-proof, the relation and an obligation that the register lists under Sources (`variant; PROOF_PACKAGE_x.md#O1`), with nothing there marked `TBD`. Whether the source states the result, whether that form is the one the proof uses and whether its hypotheses hold here is known only from the reading behind that row. The decision needs the row also when there is no literature cache, since a proof rests on the source. Until the source has a cache entry (`../stat-shared-references/literature-cache-protocol.md`) the decision is `PENDING`, this gate does not hold, and the draft stays partial.

Draft by the register:
- `IMPORT`: the citation replaces the local re-derivation; keep every necessary check that the paper's setting meets the cited hypotheses, and every step from its conclusion to the consequence used.
- `REPROVE_ATTRIBUTED`: credit the owner at the first use of the result ("a version of X; we include a proof for completeness"), so the proof still opens with its first move.
- `EXTRACT`: a named lemma, cited by every consumer and never re-proved inline.

### Step 3: Write Each Section

Process sections in order. The plan decides which sections there are, their order and their numbers; the numbers below are those of a common layout, and a requirement follows the role of a section, not its number. For each section:

1. **Read the plan** — what theorems, claims, evidence belong here
2. **Read NARRATIVE_REPORT.md** — extract relevant content
3. **Draft content** — write complete LaTeX
4. **Insert figures/tables** — use snippets from `figures/latex_includes.tex`
5. **Add citations** — use `\citet{}` / `\citep{}` (natbib, author-year for most stat journals)
6. **A fact that the project files do not contain**, such as a software version or an approval number, is not invented. Write `[AUTHOR: what is needed]` at its place and list it in the report; the draft is partial until the author supplies it

#### Section-Specific Guidelines

**§0 Abstract:**
- Use the 5-6 sentence pattern from stat-writing-principles.md
- State the problem, gap, main result (with rate if applicable), approach, verification, implication
- State the most important conclusion with its condition. A number is optional ("Abstract Formulas" in `stat-writing-principles.md`)
- Within the venue's limit (Submission Facts in `stat-venue-checklists.md`), self-contained
- No citations, no undefined notation
- No `\begin{abstract}` wrapper — that goes in main.tex

**§1 Introduction:**
- **Problem statement** (1-2 paragraphs): the statistical problem, why it matters
- **Prior work and gap** (2-3 paragraphs): what is known, existing rates/methods, what remains open
- **Contribution** (1 paragraph): main result(s) in plain language
- **Proof technique overview** (1 paragraph): key insight
- **Contributions**: in prose, or 2-4 numbered items when parallel; each claim with its condition
- **Paper organization** (optional, 1-2 sentences): roadmap
- Target: 2-3 pages
- Citations should be thorough — stat reviewers check related work carefully

**§2 Problem Setup / Model / Assumptions:**
- Define the model formally: $Y_i = f(X_i) + \varepsilon_i$ or similar
- Fix notation (the macro file of Step 2)
- State all assumptions with labels (A1), (A2), ...
- Use `\begin{assumption}[Name]` environments
- After stating assumptions, discuss: which are standard, which are novel, comparison with prior work
- Include examples of functions/parameters satisfying the assumptions
- Target: 2-3 pages

**§3 Main Results:**
- State theorems with `\begin{theorem}` environments, opening with the hypotheses ("Under Assumptions (A1)-(A3)," or "Grant Assumptions (A1)-(A3)."), one claim per numbered result, conclusion displayed
- After a main result, a short reading of one to three sentences that say what the statement cannot (what drives the rate, how it compares, which setting it tells the user to choose); after another result, only when the reader needs it
- Compare each main result with the closest prior one. A table is for a contribution that is easier to see beside several prior results; the contribution decides whether it compares rates, assumptions, properties or concepts ("Comparison Tables" in `stat-theory-writing.md`)
- Point to the proofs once ("All proofs are in the Supplementary Material") or with one clause after each theorem. A sketch only when the key idea is new and the reader needs it to trust or use the result: one prose paragraph, not a `proof` environment ("Proof Sketches in the Main Text")
- A corollary or remark only when the main line uses it; a corollary's proof is one sentence once its substitution, symmetry, uniformity and probability accounting are checked (`stat-theory-writing.md`, "Concise proofs"), and a full proof otherwise. An extension is one sentence in the Discussion unless the author wants it developed as an announced supplement section
- Target: 3-5 pages

Read `../stat-shared-references/stat-theory-writing.md` before drafting this section.

**§4 Estimation / Method (if separate):**
- Formal definition of the estimator/procedure
- Algorithm pseudocode if applicable
- Tuning parameter selection: oracle vs data-driven; when the paper supports a choice, which one, for which goal, under which conditions and on what basis
- Computational complexity analysis
- Implementation notes
- Target: 1-3 pages

**§5 Simulation Studies:**
- **Design subsection**: state DGPs, sample sizes, replications, metrics, comparison methods
- Each DGP must specify: model, parameter values, distribution choices, purpose
- **Results subsection(s)**: one per major finding
- Lead with what the reader should notice, not setup details
- State the number of replications, and let the reader judge the Monte Carlo error of the main metrics and the main comparisons, in the table, the figure or the supplement (`../stat-shared-references/stat-evidence-checks.md`, "Monte Carlo error")
- Give the number, cause and handling of failed runs. Where methods or settings share the simulated data, the uncertainty is that of the paired contrast in the form the paper reports it (a difference, a ratio, a difference of RMSEs)
- A rate gets a plot or a table when the theorem states an exact rate and the text needs the evidence. A simulation that is to support a rate compares the error with the rate itself, not with $n$ alone, in the form for its kind of claim (`../stat-shared-references/rate-verification-designs.md`): for an exact rate the ratio stays within its tolerance, for an upper bound it does not grow
- Discuss when the proposed method underperforms and why
- Target: 2-4 pages

Simulation table template:
```latex
\begin{table}[t]
\centering
\caption{Estimation error (MSE $\times 10^2$) averaged over 1000 replications.
Standard errors in parentheses. The oracle is an infeasible benchmark.}
\label{tab:sim1}
\begin{tabular}{lcccc}
\toprule
& $n = 200$ & $n = 500$ & $n = 1000$ & $n = 5000$ \\
\midrule
Proposed  & $4.52$ (0.31) & $1.23$ (0.08) & $0.48$ (0.03) & $0.09$ (0.01) \\
\midrule
Method A  & $6.78$ (0.45) & $2.15$ (0.14) & $0.91$ (0.06) & $0.21$ (0.01) \\
Method B  & $8.91$ (0.52) & $3.42$ (0.21) & $1.54$ (0.10) & $0.38$ (0.02) \\
\midrule
Oracle    & $3.89$ (0.27) & $1.05$ (0.07) & $0.41$ (0.03) & $0.08$ (0.01) \\
\bottomrule
\end{tabular}
\end{table}
```

**§6 Real Data Analysis (if applicable):**
- Dataset description: source, size, variables, preprocessing
- Why this dataset is appropriate
- Results with uncertainty quantification (confidence intervals, bootstrap)
- Compare with the same methods used in simulations
- Validation of the kind that fits the goal, chosen before the results (`../stat-shared-references/stat-evidence-checks.md`)
- Domain interpretation
- Target: 2-3 pages

**§7 Discussion:**
- Contribution summary (rephrased, not copied)
- Connections to prior work: how results improve or extend existing theory
- Limitations not already stated where they arise, as specific open problems (no separate limitations section)
- Open problems: specific technical questions (e.g., "whether the log factor can be removed")
- Extensions: natural generalizations the framework supports
- Target: 1-2 pages
- Tone: measured, honest, specific

**Supplement:**
- Short. Every section is pointed to from the main text, and every lemma is used by a main-text result's proof. A side result the main line does not need is left out, not parked here; in a draft the author already has, removing a stated result is the author's decision.
- Few formal results, main proofs first in main-text order where the dependencies allow, auxiliary arguments after them, and no rebuilt setup: "Fewer formal results", "Supplement layout" and "The supplement assumes the main text" in `../stat-shared-references/stat-theory-writing.md`. Open with the first proof unless that layout allows something before it.
- In a separate supplement, title each main proof with the result's type and its compiled number in the main paper ("Proof of Theorem 1 of the main paper", "Proof of Proposition 2 of the main paper") and refer to the main paper in words, never by `\ref`. A linked appendix uses `\ref`.
- Cite standard tools by name instead of re-proving them (`../stat-shared-references/stat-theory-writing.md`, "Concise proofs").
- Each proof compresses its verified proof package by "Concise proofs": the package keeps every calculation, the paper writes "a direct calculation gives" only for one the package holds, and no obligation is dropped.
- Additional simulations and data analysis go after proofs, and only those the main text points to. An application paper may put the data and preprocessing details its proofs use before them.
- In `separate_self_contained` mode, write the supplement as a separately compiled document that imports the same macro file; a `linked_appendix` is compiled in the form the venue takes, inside the main paper or as a linked file compiled after it.

#### Application Papers

When PAPER_TYPE is `application`, read `../stat-shared-references/stat-application-writing.md` and draft every section by `references/application-sections.md` instead of the list above. In short: the abstract names the finding, the data section describes the data and the challenges they pose, the theory is light, the simulations are built from the data, the application is the longest section, and the Discussion gives practical recommendations and the limits of the data.

### Step 4: Build Bibliography

1. Scan all `\citet{}` and `\citep{}` references across all .tex files
2. Build citation key list
3. For each key:
   - Check existing `.bib` files
   - If not found and DBLP_BIBTEX = true:
     - **Step A: DBLP** — `curl -s "https://dblp.org/search/publ/api?q=TITLE+AUTHOR&format=json&h=3"` then `curl -s "https://dblp.org/rec/{key}.bib"`
     - **Step B: CrossRef DOI** — `curl -sLH "Accept: application/x-bibtex" "https://doi.org/{doi}"`
     - **Step C: Mark `[VERIFY]`** — last resort, do NOT fabricate
   - For statistics: also check MathSciNet (if accessible)
4. Write `references.bib` with ONLY cited entries
5. Use consistent key format: `{firstauthor}{year}{keyword}` (e.g., `bickel2009simultaneous`)

**Key differences from ML bib management:**
- Prefer `@article{}` entries with complete journal metadata (volume, number, pages)
- Statistics journals cite more books — use `@book{}` properly
- Include edition and publisher for textbook references
- Many stat references have DOIs — include them

### Step 5: Clarity Pass

After drafting all sections, run two passes: first content/structure, then style.

**Content and structure pass:**
- All assumptions labeled and referenced correctly
- Theorem preambles list which assumptions are needed
- Each main result compared with the closest prior one; a comparison table, if there is one, accurate in every cell
- Proofs are pointed to; any sketch names the new idea and is ordinary prose
- The six checks of `../stat-shared-references/stat-evidence-checks.md` answered for every simulation and data section, and the Monte Carlo error of the main comparisons can be judged
- Notation consistent throughout (check the macro file)
- Convergence symbols used correctly ($\xrightarrow{d}$, $\xrightarrow{p}$, $O_p$, $o_p$)

**Style discipline pass.** Read `../stat-shared-references/stat-style-discipline.md` and run its checklist "How to Audit Your Own Prose" on every section. The limits that are broken most often:

- At most one em-dash per paper. Colons and semicolons in prose at the published rate, about 1.3 and 1.7 per 1000 words, rarely above 2.1 and 4.3; no reveal colon, no second colon in a sentence, no chain of semicolons.
- No parenthetical in prose outside the whitelist of that file, and no manual bold or italic except a technical term at its first definition and the bold that a venue requires for vectors and matrices.
- No opening that announces without content, no empty connective, no watchword, no stacked hedges, no generic conclusion.
- Every sentence that negates, concedes or limits is sorted by "Defensive Prose": keep substantive limits, delete or restate the rest.
- Paragraphs of 2 to 5 sentences, rarely more than 7. Bullets only for contributions, assumptions, algorithms and simulation settings.
- Sentences link old to new, and a connective names a relation that holds ("Linking Sentences and Paragraphs").
- A plain, confident voice: "achieves the minimax rate", not "achieves remarkable performance".

**General clarity:**
- Subject-verb proximity
- Context before new information
- One idea per paragraph
- Precise language: "rate" not "performance", "achieves" not "gets"

**Statistics-specific language:**
- "We establish" / "We prove" (for theoretical results)
- "We propose" / "We introduce" (for new methods)
- "We show" / "We demonstrate" (for empirical findings)
- "Our estimator achieves the rate..." (not "our method performs well")
- "Under Assumptions (A1)-(A3)" (not "under mild conditions")
- "The minimax lower bound shows..." (not "our result is optimal" without proof)

**Application paper-specific language:**
- "Our analysis of [dataset] suggests..." (lead with the data)
- "We find that..." paired with the specific finding
- "In contrast to the standard [domain method], our approach reveals..."
- "These findings indicate..." paired with substantive interpretation
- "We recommend that practitioners..." (in Discussion)
- Avoid: "We prove" (rare in app papers), "minimax optimal" (rarely relevant)
- Acknowledge uncertainty: "consistent with...", "suggests but does not establish..."
- Name the data: use the dataset's actual name throughout, not "the data"
- Tell the reader what to notice: "Figure X shows...; the notable feature is..."

### Step 5.5: Front-matter positioning and claim audit

After drafting all sections, before cross-review, run the positioning and claim audit on the front matter (abstract, introduction, contribution list, theorem statements, related work, discussion).

1. Extract every positioning claim and every technical claim from the drafted prose verbatim.
2. Compare each extracted claim with the corresponding row of `CLAIM_SUPPORT_MAP.md`. Each prose claim should match a SUPPORTED or SUPPORTED-with-qualification row.
3. For any prose claim that does not have a backing row, either:
   - Add it to `CLAIM_SUPPORT_MAP.md` and run the literature search and verification protocol from `../stat-shared-references/stat-positioning-and-claims.md`, or
   - Remove or soften the prose claim until it matches the available support.
4. For any qualification recorded in `CLAIM_SUPPORT_MAP.md` (e.g., "weaker on noise, identical on signal strength"), confirm the qualification appears in the prose, not buried in an appendix remark.
5. Forward-search each "first to" or "only" claim from the closest prior paper, and check that no obvious paper of the last two or three years is missing. A comparative claim ("weaker assumptions than", "improves the rate from") is verified by reading the relevant theorem, not by citation alone.
6. Update `TECHNICAL_RISK_REGISTER.md` from the full draft: add the risks that drafting has shown, close a row only when its check was done, and downgrade in writing every claim of the front matter whose risk stays open. A new `CRITICAL` or `HIGH` row goes to the author for sign-off.
7. Codex MCP can run an independent audit using the prompt template in `../stat-shared-references/stat-positioning-and-claims.md` (the Codex Integration section). For high-stakes submissions, run this independent audit.
8. **Mechanical verification-floor gate (script).** First repeat the citation check of Step 2.5 on the drafted text: the script sees only the rows that exist, so a citation without a row passes it unseen. Then run the citation lock gate; it hard-fails any high-stakes row (`load_bearing` / `benchmark_claim` / `comparative`) below `independently_checked`, any `attribution` row below `source_checked`, and a manifest it cannot read. With the literature cache absent the manifest can be empty, which the script reports as the WARN `empty_lock_manifest`: then every such claim needs its reading in `CLAIM_SUPPORT_MAP.md` (source, place in it, date), and the missing cache verification goes into the report as an open item.

   ```bash
   python3 "$HOME/.claude/skills/stat-shared-references/scripts/cache_queue_lint.py" --lock "papers/<project>/cited_results.lock.md"
   ```

   A line that the script cannot use (`unreadable_lock_manifest`) is corrected in place, as "Update Discipline", item 6, of the lock protocol says. For a row below its floor there are three remedies, and each ends with a new row in the manifest: verify the entry (`/lit-cache verify` reaches `source_checked`; `independently_checked` takes the independent check of `../stat-shared-references/lit-cache-verify-protocol.md`), weaken the claim so that it needs a lower purpose, or remove the citation. After the last two, the new row retires the old one with `replaces: <old purpose>` (`../stat-shared-references/cited-results-lock-protocol.md`); without it the old row keeps failing. Do not proceed to Cross-Review with an open FAIL.

Update `CLAIM_SUPPORT_MAP.md` as the audit produces refinements. The map is a living document until submission. The audit is closed when every claim of the front matter has a row and every such row is `SUPPORTED` or `SUPPORTED with qualification`; `NEEDS WORK`, `UNVERIFIED` and `OVERCLAIMED` keep it open. The author signs the map before submission.

### Step 6: Cross-Review

The draft is reviewed in up to two passes, depending on `REVIEW_MODE`.

#### Pass A: Internal Claude subagent review

Use when `REVIEW_MODE = claude` or `both`. Fast structural check.

Invoke the Agent tool with `subagent_type="general-purpose"` and `model: opus`, with the Pass A prompt for the paper type in `references/review-prompts.md`: one prompt for theory and methodology papers, one for application papers. The last pass of `REVIEW_MODE`, whichever it is, also gets the claim map and the risk register.

If the environment supports continuing the same Agent review thread, reuse it with the revised draft and a short changelog. Otherwise invoke `Agent(subagent_type="general-purpose")` again with the revised draft and the same review rubric.

Apply CRITICAL and MAJOR fixes from Pass A before moving to Pass B. Record the pass in `PAPER_DRAFT_REVIEW.md`, also when it is the only one: what was given to the reviewer, the verdict, every issue with its severity, and how it was closed. A pass of an earlier session that was not asked for a verdict is listed as `not requested`.

#### Pass B: External senior-statistician dialogue with Codex MCP

Use when `REVIEW_MODE = codex` or `both`. This is the high-stakes pass that brings independent judgment from GPT-6.3-Astra with medium reasoning. Recommended before any journal submission.

If Codex cannot be reached, write Pass B as `NOT_RUN` with the reason in `PAPER_DRAFT_REVIEW.md` and tell the user; the draft stays partial until it has run or the user drops the pass. A review by another model does not count as this pass ("Reviewer Model Policy" in `../stat-shared-references/stat-codex-dialogue.md`).

**The dialogue principle.** Codex's review is one senior reader's opinion, not a directive. The job of Pass B is to discuss with Codex until both sides converge on what the draft needs, not to apply Codex's feedback wholesale. Read `../stat-shared-references/stat-codex-dialogue.md` before starting. A qualifier accepted from the dialogue goes into the claim itself, once (`../stat-shared-references/stat-style-discipline.md`, "Defensive Prose").

**Step B.1: Initial review call.** Call `mcp__codex__codex` with the model and effort of the Constants, `sandbox: read-only`, and the Pass B prompt for the paper type in `references/review-prompts.md`. It asks for a verdict, the most important issues with their minimum fix, an audit of the theorems or of the application, the evidence checks, the writing voice, the figures and tables, and a mock referee report. Paste the supplement as well when it is a separate file.

**Step B.2: Targeted dialogue rounds.**

Use `mcp__codex__codex-reply` with the `threadId` to dig in. The dialogue is the value, not the initial review. Patterns for these rounds are at the end of `references/review-prompts.md`.

Verify any specific paper, theorem number, page reference, or numerical constant that Codex cites. LLMs are confident even when wrong on these.

**Step B.3: Convergence and documentation.**

Every issue, of this pass and of Pass A, is closed in one of three ways (`../stat-shared-references/stat-codex-dialogue.md` for the dialogue):

- Fixed: the criticism is correct, and the fix is applied.
- Answered: it is wrong or rests on a misunderstanding, and the record says why. With Codex this takes a pushback through `mcp__codex__codex-reply` with the context it lacked, and a reply that settles the point. A pushback without a reply closes nothing.
- Disagreement: after a round or two without convergence, both positions are recorded.

Apply accepted criticisms (not all criticisms). Read any proposed replacement sentence carefully; Codex is good at structure but can introduce technical inaccuracies that need verification before paste.

Where Codex and Claude reviews disagree, surface the disagreement to the user. These disagreements often signal genuine ambiguity that benefits from human judgment.

Save the Codex dialogue to `PAPER_DRAFT_REVIEW.md` in the project root, with the format specified in `../stat-shared-references/stat-codex-dialogue.md`: `threadId`, initial review verbatim, round-by-round pushback log, accepted criticisms with fixes, rejected criticisms with reasoning, outstanding disagreements.

**After the review.** The accepted changes open the checks of Step 5.5 again for the claims, citations and risks they touch, and Step 2.6 for a proof that changed. Close them before Step 8 decides the end state.

### Step 7: Reverse Outline Test

1. Extract topic sentences of every paragraph
2. Read them in sequence — they should form a coherent argument
3. Check theorem coverage — every theorem from the plan appears
4. Check evidence mapping — every simulation supports a stated claim
5. Fix gaps

### Step 8: Final Checks

Take the checks that can still change the text first, and compile and audit last, so that the PDFs are built from the files that passed. When a later check changes a source file, a figure, a table or the bibliography, repeat the checks that this change touches (Steps 2.6 and 5.5 among them), then compile and audit again.

**General checks (all paper types):**

For the mechanical compile and reference checks below, read `../stat-shared-references/stat-latex-audit.md` for the full audit protocol including the cross-check scripts and the warning patterns to search for in the log.

- [ ] All `\ref{}` / `\label{}` resolve within each compilation: the main paper and a separate supplement each alone, a linked appendix together with the main paper
- [ ] **No cross-references between main and supplement files** when `SUPPLEMENT_MODE = separate_self_contained` (use textual references like "Section S.1 of the Supplement")
- [ ] **Supplement assumes the main text**: no notation section and no restated theorem unless the venue requires it; each main proof titled with its result's type and number ("Proof of Theorem 1 of the main paper" in a separate supplement), the number checked against the compiled main paper; new objects defined at first use; macros imported from the macro file of Step 2
- [ ] **Supplement compiles independently** from the main paper (`separate_self_contained`)
- [ ] **Supplement uses S-prefixed numbering** for theorems, equations, sections (Theorem S.1, Section S.2, etc.)
- [ ] **LaTeX integrity audit has no FAIL**: compile the main paper and the supplement, then run the command in `../stat-shared-references/stat-latex-audit.md`; check by hand what its report lists under "Not checked"
- [ ] **Template conformance**: class, packages, font, line spacing, paper, margins and page count match the venue's rules; the audit measures them for JASA only, so for another venue compare the PDF with Submission Facts by hand
- [ ] All `\citet{}` / `\citep{}` have BibTeX entries in both main and supplement
- [ ] Notation consistent (the macro file of Step 2 is included in both main and supplement; symbol, acronym and terminology audit per `../stat-shared-references/stat-notation-audit.md`)
- [ ] No TODO/FIXME/VERIFY/AUTHOR markers remain
- [ ] **Citation verification-floor gate passes**: every claim that rests on a cited paper has its row or, with the literature cache absent, its recorded reading and a line among the open items (Step 5.5, item 8), and `python3 "$HOME/.claude/skills/stat-shared-references/scripts/cache_queue_lint.py" --lock "papers/<project>/cited_results.lock.md"` exits 0 (no high-stakes row below `independently_checked`, no `attribution` row below `source_checked`). For the final submission add `--require-signed`: it checks the rows of every purpose against the sign-off floors, `human_signed` for the high-stakes ones.
- [ ] **Proof architecture gate passes** (papers with proof packages): `proof_architecture_check.py --register PROOF_ARCHITECTURE.md --stage draft --lock ...` exits 0, and the drafted proofs follow each row's disposition (Step 2.6)
- [ ] Abstract is self-contained
- [ ] Title is specific and informative
- [ ] references.bib contains ONLY cited entries
- [ ] No stale section files
- [ ] Section files match main.tex `\input` paths
- [ ] Venue-specific requirements met (read `../stat-shared-references/stat-venue-checklists.md`)
- [ ] Reproducibility audit passes when data/code/simulations are in scope (read `../stat-shared-references/stat-reproducibility-audit.md`: availability statements, venue kite-marks, replication artifacts)
- [ ] Page count within the venue's length, counted as Submission Facts says
- [ ] Where ANONYMOUS is `true`: nothing in the manuscript, the supplement, the PDF metadata or linked code identifies the authors
- [ ] Where the venue also takes a copy with the names (JASA): a second main file holds the names, institutions, funding and acknowledgments that the user supplied, and is the same paper otherwise
- [ ] Keywords / AMS subject classification included (if required)

**Audits owned by other files.** Each line is done when its checklist is answered; the lists are not repeated here.

- [ ] Positioning and claims: the audit of Step 5.5 is closed, with the author's sign-off recorded on the map
- [ ] Style: the checklist "How to Audit Your Own Prose" in `../stat-shared-references/stat-style-discipline.md`, and every CANDIDATE of `prose_metrics.py --bands` looked at
- [ ] Figures and tables: the "Pre-Submission Figure Checklist" and "Tables" in `../stat-shared-references/stat-figure-design.md`
- [ ] Simulations and data: the six checks and the reporting rules of `../stat-shared-references/stat-evidence-checks.md`

**Theory/methodology-specific checks:**

- [ ] All assumptions labeled and cross-referenced correctly
- [ ] Each main result compared with the closest prior one, in the text or in a comparison table
- [ ] **Theory draft check passes**: `../stat-shared-references/scripts/theory_polish_check.py` exits 0, run for the build at hand with the commands in `../stat-theory-polish/references/map-and-check.md`. A separate supplement: `--after-main main.tex --after-supplement supplement/supplement_main.tex --main-aux main.aux --supplement-aux supplement/supplement_main.aux`. A linked appendix compiled as its own file: the same with `--supplement-mode linked-appendix`. An appendix included by `\input`: `--after-main main.tex --main-aux main.aux` only, so it is indexed once. A supplement proof titled "Proof of Theorem 1 of the main paper" needs no map, only the freshly compiled `.aux`. Pass the map only when a main result is restated with its own label in the supplement: `relocations` link the two (`{"thm:main": "supplement:thm:main-S"}`). Pass the compiled `.aux` files that exist so printed pointers ("Section S.2") can be confirmed. Exit 0 is not the end: decide every REVIEW (an unconfirmed pointer, an announced extension the author must want) and act on the CANDIDATE style signals
- [ ] Supplement organized with main proofs first, auxiliary arguments after them, and a reason for each single-use lemma kept
- [ ] Every rate that a simulation is said to support is compared with the rate itself, in the form for its kind of claim (`../stat-shared-references/rate-verification-designs.md`)

**Application-specific checks:**

- [ ] The "Application Paper Submission Checklist" in `../stat-shared-references/stat-application-writing.md` is answered

## Key Rules

### General (all paper types)

- **Large file handling**: If Write fails due to size, use Bash to write in chunks.
- **Do NOT generate author information**. Anonymous where ANONYMOUS is `true`; a placeholder elsewhere. The copy with the names is filled in only with what the user supplies.
- **Write complete sections, not outlines**. Output should be compilable LaTeX.
- **One file per section**. Modular structure.
- **Author-year citations**. Use natbib `\citet`/`\citep` for all stat journals.
- **Clean bib**. Only cited entries, complete metadata, proper entry types.
- **Measured tone**. Statistics papers are more formal than ML conference papers.
- **Backup before overwrite**. Never destroy existing work.
- **In `separate_self_contained` mode, main and supplement are independent documents**. No cross-references between them; use textual references ("Section S.2 of the Supplement"). Each file compiles standalone. A `linked_appendix` uses `\ref` across them and is compiled in the form the venue takes, inside the main paper or as a linked file compiled after it. The supplement assumes the reader has read the main paper and does not restate it.
- **Positioning and claim audit is non-negotiable**. Before drafting front matter, build `CLAIM_SUPPORT_MAP.md`. After drafting, audit it. No claim ships without the backing of its type: prior work and verified literature for positioning, a checked risk or a derivation for a technical claim, both for a comparison. Read `../stat-shared-references/stat-positioning-and-claims.md`.
- **Style discipline is non-negotiable**. Read `../stat-shared-references/stat-style-discipline.md` and apply it in the clarity pass (Step 5).
- **Figure discipline is non-negotiable**. Read `../stat-shared-references/stat-figure-design.md`. No titles in figures; legends do not overlap data; captions are short and give content, panels, units and uncertainty, and the conclusion is in the text.
- **The reader can judge every number**. Replications, Monte Carlo error of the main comparisons, failed runs, and the six checks of `../stat-shared-references/stat-evidence-checks.md`.

### Theory/methodology paper rules

- **Assumptions are first-class** — state, label, discuss, compare
- **Compare with the closest prior result**, in the text or in a table, whichever suits the contribution
- **Concise theory, one main line**: follow "Concise proofs" and "One main line" in `stat-theory-writing.md`; a pointer, not a sketch, unless the idea is new
- **Simulations check what the paper relies on** — evidence for a rate when a theorem states an exact one and the text needs it; otherwise the error, coverage, size or power the reader will use

### Application paper rules

- **The dataset is the protagonist** — name it, use it consistently, structure the paper around it
- **The data section is substantive** — at least 2 pages with EDA figures and a descriptive table, not a token paragraph
- **The application is the centerpiece** — make it the longest section, with multiple sub-analyses
- **Theory is light in main body** — at most 1-2 theorems; a further result goes to the supplement only when the main line uses it or the text announces it
- **Simulations must mirror the real data** — sample size, distributions and dependence informed by the data section, missing values generated by the assumed mechanism
- **Compare with what practitioners use** — not just statistical baselines but domain-standard methods
- **Validate by the goal** — prediction by held-out data, cross-validation or external data; inference by diagnostics, a sensitivity analysis or independent data; chosen before the results
- **Lead with findings** — abstract and introduction must name what was discovered
- **Tell the reader what to see** — every figure of the application needs guided narrative in the text
- **Quantify uncertainty for every estimate** — CIs, posterior intervals, bootstrap, etc.
- **Be honest about limits** — explicit "what this analysis cannot conclude" earns credibility
- **Practical recommendations in Discussion** — application papers serve practitioners
- **Reproducibility is non-negotiable** — data availability, code repository, replication script must be addressed
- **Serve both audiences** — statisticians AND domain scientists should follow the paper
- **Domain terminology must be defined on first use** — don't assume statistical readers know clinical/economic/ecological jargon
