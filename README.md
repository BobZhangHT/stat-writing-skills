# stat-writing-skills

[![tests](https://github.com/gyf9712/stat-writing-skills/actions/workflows/tests.yml/badge.svg)](https://github.com/gyf9712/stat-writing-skills/actions/workflows/tests.yml)

A family of [Claude Code](https://claude.com/claude-code) skills for writing, polishing, and submitting statistics manuscripts to the Big Four statistics journals (JASA, Annals of Statistics, JRSS-B, Biometrika) and similar venues (AOAS, EJS, Bernoulli, Statistica Sinica, Biostatistics, JCGS, JASA ACS), plus ML theory venues (COLT, ALT).

The skills support three paper types with distinct section structure and theory weight:

- **Theory papers** (AoS, Bernoulli, JRSS-B, EJS, COLT, ALT, MSL)
- **Methodology papers** (JASA T&M, JRSS-B, Biometrika, Statistica Sinica)
- **Application papers** (AOAS, JASA ACS, Biostatistics, Statistics in Medicine, JCGS, JABES)

## Skills

| Skill | Purpose |
|---|---|
| `stat-paper-plan` | Build a structured outline from a narrative report or research notes. Produces `PAPER_PLAN.md`, `PRIOR_WORK_MATRIX.md`, `TECHNICAL_RISK_REGISTER.md` |
| `stat-paper-write` | Draft section-by-section LaTeX from the plan. Builds and audits `CLAIM_SUPPORT_MAP.md`. Handles main/supplement separation per venue. |
| `stat-paper-writing` | Full pipeline orchestrator: plan → figures → write → compile → improvement loop with Claude internal + Codex external review |
| `stat-polishing` | Polish existing prose to Big Four standards. Positioning audit, technical claim strength audit, then style discipline pass. Includes page-fit micro-edit and three-reader pre-submission test modes. |
| `stat-theory-polish` | Make existing theorem statements and proofs read as an expert human writes them, without changing the mathematics. Statements open with their hypotheses and display the conclusion, one claim per main-text result. Proofs open with their first real move, cite standard tools instead of re-proving them, reuse earlier displays, and close at the target. A polish never lengthens the theory, and every supplement item must serve the main line (patterns calibrated on published JASA/AoS/JRSS-B appendices). Owns the formal-statement pass. Checked by `theory_polish_check.py`. |
| `stat-mock-review` | Single-pass AE-style pre-submission mock review. Produces `MOCK_REVIEW.md` with synopsis, fatal / major / minor concerns, venue-fit risk, likely initial editorial action (verb, not number), and a prioritized rescue plan. |

## Shared References

Located in `stat-shared-references/`. The six skills share them.

| File | What it covers |
|---|---|
| `stat-writing-principles.md` | Narrative arc, paper types, abstract formulas, introduction structure |
| `stat-exemplar-calibration.md` | What 16 recent Big Four papers (AoS, JRSS-B, JASA, Biometrika; 2018-2025) and 25 papers accepted in 2026 actually do: measured length and punctuation profile, logic of each part (introduction moves, section openings, framing of results, simulation and data narration, discussion), standard vocabulary with a colloquial-to-standard map, house rules stricter than practice, venue tendencies |
| `stat-style-discipline.md` | Punctuation discipline (em-dash, colon, semicolon), emphasis-formatting discipline (no bold/italic in prose, venue table), AI-template removal, AI-vocab watchlist, Biometrika-style house bans (note that, is given by, homemade acronyms), COPSS-style scholar voice, paragraph and bullet discipline |
| `stat-evidence-checks.md` | What a reader needs to judge a simulation or a data analysis: six checks (multiple testing, data overlap, missing data, failed runs, type of band, choice of setting), Monte Carlo error, when a rate needs evidence, validation by goal, and the block that review prompts paste |
| `stat-figure-design.md` | No titles in figures, short captions (content, panels, units, uncertainty) with a per-venue table, statistical-question-driven figure-type selection, Big Four guardrails (no violins without sample support, no broken axes, no dual-y, no inset legends in Biometrika, no 3D, no pie, no splash framework figures), legend placement, sizing for journal columns, multi-panel rules |
| `stat-theory-writing.md` | The one style standard for theory (drafting, repair, polish): theorem statements, assumption blocks, concise human proofs, one main line for the supplement, comparison tables when the contribution needs one, minimax lower bound arguments |
| `stat-application-writing.md` | Application paper structure (data-first narrative), §2 Data and Background, §6 Application section, validation, domain interpretation |
| `stat-positioning-and-claims.md` | Positioning audit, technical claim strength audit, `CLAIM_SUPPORT_MAP.md` artifact, literature search protocol, common overclaim patterns |
| `stat-codex-dialogue.md` | Dialogue discipline for Codex MCP reviews: discuss until convergence rather than apply wholesale; when to accept, when to push back, when to log disagreement |
| `stat-latex-audit.md` | How to run `latex_audit.py` and read its report: what it checks in every paper, what it measures for JASA, what it leaves to a reader |
| `stat-reproducibility-audit.md` | Code, data, simulation reproducibility, and submission statements per Big Four expectations; per-venue table (JASA ACC, JRSS-B data/code policy, Biometrika code supplement, AOAS replication, Biostatistics D/C/R kite-marks); audit checklist and common failure modes |
| `stat-notation-audit.md` | Three layers covering symbols, acronyms and terminology, including topic-specific usage and new method names. |
| `stat-venue-checklists.md` | One table of submission facts (length, abstract, review, statement on AI use), each marked as rule, advice, house rule, not stated or not checked; what was checked has its source and the date it was read. The other files point to it. Then per-venue formatting, supplement, alt text and reproducibility |
| `stat-review-routing.md` | Coarse, human-facing map from a review finding to the owner skill, artifact, and first action. Normalizes the first handoff only; `scripts/routing_lint.py` checks that every named skill/artifact exists |

## Deterministic tooling

Mechanical checks live in tested Python (`stat-shared-references/scripts/`, standard library
only; to measure a PDF, `latex_audit.py` also needs the optional package `pymupdf`)
so the skill bodies stay focused on judgment. Every script separates **mechanical**
findings, which affect the exit code, from **heuristic** ones, which never do. A script
may flag a candidate; it may not certify correctness it cannot actually check — that
guard is what keeps a green run from being mistaken for a verified manuscript.

| Script | Checks | Exit code |
|---|---|---|
| `latex_audit.py` | Every paper: `\ref`↔`\label` (cleveref lists, `xr`), citations (natbib, biblatex, multibib, bibunits)↔the reference list of the same compilation, required `.bib` fields as the BibTeX or biblatex manual gives them, input and image files, references across files, duplicate keys, errors and warnings in both logs. JASA profiles: class, packages, abstract length, and in the PDF page count, paper, margins, lines per page, and the type size and spacing of every page but the first and the one with the abstract, which the report names (without a PDF, only what the source states). A PDF, log or `.aux` older than a file of the paper is not used. It never runs TeX; its report lists what it did not check (v1.7.0) | 1 on mechanical failure, 2 on a wrong call |
| `stat_consistency.py` | GRIM / GRIMMER for integer scores and statcheck-style recomputation of p-values, with the printed decimals as the rounding interval. Adjusted p-values are recomputed for Bonferroni and Šidák, and for Holm, Hochberg, BH and BY when the whole family is given; a single stepwise p-value is only compared with a bound. The model-conditional `mcse_blocks` check covers Monte Carlo tables. What cannot be settled gives the gate REVIEW, not PASS | 1 on inconsistency, 2 on unusable input |
| `bound_terms_check.py` | Term-level check of a simulated bound (envelope with the Monte Carlo error of both sides, tightness, term reconciliation, per-term level and form, exponents, shares); mechanical half of `theory-simulation` Step 1C′, imports `stat_consistency`; `--selftest` | 1 on failed check |
| `routing_lint.py` | Every owner skill and artifact named in `stat-review-routing.md` exists (referential integrity only, never routing correctness) | 1 on dangling reference |
| `review_regression.py` | Canonical concerns (`CS#`/`PW#`/`TR#`/theorem labels) raised in a prior `MOCK_REVIEW.md` are still dispositioned in the current one | 1 on a silently dropped concern |
| `cache_queue_lint.py` | Citation verification floor in `cited_results.lock.md`: while drafting, high-stakes rows at `independently_checked` and `attribution` rows (credit for a re-proved result) at `source_checked`; with `--require-signed`, the sign-off floor of every purpose. Only the row in force counts: a later row for the same site, reference and purpose supersedes the earlier one, and `replaces:` retires another purpose. Inbox backlog as WARN | 1 on a row in force below its floor or a manifest it cannot read, 2 on a wrong call or a missing file; `--list-queue` is no gate and returns 0 |
| `citation_lock.py` | Library, the same file in both repositories: reads the table of `cited_results.lock.md` and says which rows are in force and what a row still lacks to stand in for a proof, for the script above and for the checks of proof decisions and replaced proofs in `stat-theory-skills` | n/a |
| `tex_theorems.py` | Library, the same file in both repositories: which environments state results, what the title of a proof names, printed numbers through the `.aux` | n/a |
| `prose_metrics.py` | Prose profile of a manuscript's main text (abstract and introduction length, paragraph and sentence length, commentary after results, punctuation, filler, hype and `we` rates, sentence-initial connectives) compared with the p10–p90 bands of two groups in `exemplar_prose_bands.json`: 16 recent Big Four papers and 25 papers accepted in 2026. A value above both bands is a candidate for review, never an error, and so is one below both, except for habits such as hedges and semicolons, where a low value is no concern. With `--venue`, six measures of length and structure are judged by the range observed at that venue, and not at all when a group has no such range; the others keep the pooled comparison | 0 when the paper was measured, 2 on a wrong call or an unusable file |

Theory papers built from proof packages also pass `proof_architecture_check.py` (from
`stat-theory-skills`) before drafting (`stat-paper-write` Step 2.6). The check covers
`PROOF_ARCHITECTURE.md`: every known result is cited or re-proved with credit, and every step
two or more results use is extracted as a named lemma or kept inline for a stated reason.

Preprint and non-standard-year citations are emitted as advisory `CANDIDATE` findings:
the script builds the worklist, and `stat-positioning-and-claims.md` owns the actual
verification of every **load-bearing** citation — all of them, not a sample.

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

The sibling [`stat-theory-skills`](https://github.com/gyf9712/stat-theory-skills) repo
ships `skill_lint.py`, which checks that every file reference in a `SKILL.md` resolves
in the *installed* layout. Run it against this repo too:

```bash
python3 ../stat-theory-skills/stat-shared-references/scripts/skill_lint.py --skills-dir . --shared-dir stat-shared-references --install-root "$HOME/.claude/skills"
```

## Maintenance

[`MAINTENANCE.md`](MAINTENANCE.md) holds the rules that keep these skills from
re-growing, and the method for testing a rewritten one.

- **Two budgets.** Hot prefix ≤ 200–250 lines (routing, invariants, state machine, hard
  gates, compact contract) and total ≤ 700–800. Length is not a tidiness concern: the
  model runs the first ~200 lines as hard law and treats the rest as suggestions.
- **A `SKILL.md` grows only when the core state machine changes.** Deterministic check →
  script; fixed table → rule data or reference; worked example or prompt block →
  companion reference.
- **Compact empty contract inline, filled specimen out.**
- **Acceptance-testing a rewrite**: prose has no unit tests, so build a fixture per
  route, write an `EXPECT.md`, run the skill in a **fresh context** three times, check
  mechanically, and pass at ≥ 2 of 3 with no forbidden failure.

Current status against the total budget: all six are inside. `stat-mock-review` (212),
`stat-theory-polish` (226), `stat-paper-write` (541), `stat-paper-plan` (591), `stat-paper-writing`
(616), `stat-polishing` (643). Long templates and review prompts are in the `references/` folders of
`stat-paper-plan`, `stat-paper-write`, `stat-polishing` and `stat-theory-polish`.

## Design Philosophy

Three principles shaped the family.

**Positioning and technical claim strength are the highest-priority risks.** Big Four submissions are killed more often by weak positioning or unverified overclaim than by any other problem. `stat-positioning-and-claims.md` requires every comparative claim in the abstract, introduction, contribution list, theorem statements, and discussion to trace through `CLAIM_SUPPORT_MAP.md` to a verified row of `PRIOR_WORK_MATRIX.md` and `TECHNICAL_RISK_REGISTER.md` with a piece of read-in-full literature support.

**The prose should read like a senior statistician wrote it.** `stat-style-discipline.md` is strict about punctuation (at most one em-dash per paper, colons and semicolons only at the rate published papers use them, no prose parentheticals), emphasis formatting (no manual bold or italic for rhetorical importance; reserved for journal-conventional objects like theorem class headers and first-use term definitions), AI-template removal (no formulaic openings, empty connectives, watchwords like "delve" or "pivotal", hedge-stacking), Biometrika-style house bans (`Note that`, `is given by`, homemade method acronyms), and COPSS-style voice (confidence without hype, plain verbs, connective restraint, mathematical precision over praise).

**Figures and tables have one rule above all: no titles inside the figure.** The caption says what is plotted, the panels, the units and the uncertainty, in one to three sentences, and the text says what to conclude. Legends do not overlap data. `stat-figure-design.md` enforces this.

## External Review via Codex

Every skill integrates [Codex](https://github.com/openai/codex) (via the codex-exec bridge, see Installation) for an independent senior-statistician review at `gpt-6.3-astra` with `model_reasoning_effort: medium`. Codex catches positioning and claim-strength issues that Claude polishing misses, because it brings a different model family's judgment.

With the default `REVIEW_MODE = both`, Claude reviews first and Codex last: two passes over a plan or a draft, and in the improvement loop Claude in the rounds before the last one, Codex in the last.

**Codex is a dialogue partner, not an oracle.** The skill family treats Codex review as a conversation toward convergence, not a directive to be applied wholesale. For each Codex criticism, the author decides one of three outcomes: accept (apply the fix), push back via `mcp__codex__codex-reply` (provide context Codex lacked), or log disagreement (document both positions). The dialogue typically runs 2 to 4 rounds before convergence or diminishing returns. `stat-shared-references/stat-codex-dialogue.md` codifies the protocol.

This matters in practice: Codex is reliably right on AI-template detection, vague positioning, and missing assumptions, but reliably less accurate on very recent papers, specific theorem numbers, and numerical constants. The author's job is to evaluate each criticism on its merits, not to apply it on authority.

## Pipeline

```
/stat-paper-plan
    builds PAPER_PLAN.md, PRIOR_WORK_MATRIX.md, TECHNICAL_RISK_REGISTER.md
                ↓
figures (stat-figure-design.md)
    EDA figures, simulation tables, method comparisons
                ↓
/stat-paper-write
    builds CLAIM_SUPPORT_MAP.md, drafts LaTeX section by section,
    handles main/supplement separation per venue,
    runs positioning + claim audit before cross-review
                ↓
compile and latex_audit.py
    main paper and supplement (independent PDFs for a separate supplement)
                ↓
review and revision  (with Codex MCP)
    Round 1 Claude internal review and fix
    Round 2 Codex external review and fix
                ↓
Optional /stat-polishing pass on any section needing more refinement
```

## Installation

These skills are designed for [Claude Code](https://claude.com/claude-code). Place the skill folders under `~/.claude/skills/`:

```bash
git clone https://github.com/gyf9712/stat-writing-skills.git
mkdir -p ~/.claude/skills
cp -r stat-writing-skills/stat-* ~/.claude/skills/
cp stat-writing-skills/STAT_SKILLS_ROADMAP.md ~/.claude/skills/
```

Claude Code will pick up the skills automatically. Invoke them with `/stat-paper-plan`, `/stat-paper-write`, `/stat-paper-writing`, `/stat-polishing`, `/stat-theory-polish`, or `/stat-mock-review`.

If you also install the sibling [`stat-theory-skills`](https://github.com/gyf9712/stat-theory-skills) family, both repos share a single `stat-shared-references/` directory at `~/.claude/skills/stat-shared-references/`. The `cp -r` above merges this repo's shared references into that directory; `stat-theory-skills`' `install.sh` merges its own on top. Do not keep the two `stat-shared-references/` directories separate — several writing-side references (`citation-purpose-protocol.md`, `cited-results-lock-protocol.md`, `equivalence-ledger-protocol.md`, `literature-cache-protocol.md`) are owned by `stat-theory-skills` and must resolve under the same relative path for both families.

`/stat-theory-polish` runs `proof_index.py`, `theory_polish_check.py` and the review protocol that `stat-theory-skills` v1.18.0 or later installs in the same skills root; the skill checks for them before editing and stops when they are missing or older.

The skills call Codex through the MCP tools `mcp__codex__codex` / `mcp__codex__codex-reply`.
codex-cli 0.154 removed `codex mcp-server`, so these tools are now served by the codex-exec
bridge, which runs each call as `codex exec` and continues threads with `codex exec resume`. The
bridge ships with `stat-theory-skills` (`stat-shared-references/tools/codex-exec/server.py`, a
single stdlib file; copy it alone for a writing-only install):

```bash
claude mcp remove codex -s user        # only if an old `codex mcp-server` registration exists
claude mcp add codex -s user -- python3 ~/.claude/skills/stat-shared-references/tools/codex-exec/server.py
```

On Windows, give the full path of a real `python.exe`. Restart Claude Code afterwards. The
skills pin `gpt-6.3-astra` at `medium`, which needs a codex-cli whose model catalog lists it. If the `codex` on your PATH is
older, add `-e CODEX_BIN=/path/to/newer/codex` to `claude mcp add`. Set the same default in
`~/.codex/config.toml` (`model = "gpt-6.3-astra"`, `model_reasoning_effort = "medium"`), so unpinned
calls use it too.

## Roadmap

`STAT_SKILLS_ROADMAP.md` tracks improvements deferred from the initial Codex review. Highlights for the next iteration:

1. Venue-by-venue compliance refresh with `last_checked` dates and source URLs for all remaining venues
2. New `stat-submission-package` skill for cover letters, disclosures, statements, alt text, citations, inventory
3. PRIOR_WORK_MATRIX and TECHNICAL_RISK_REGISTER as hard gates in writing
4. Reproducibility packaging module
5. Prompt de-duplication across SKILL files
6. PDF-aware review path for figure quality
7. Domain packs (causal, survival, Bayesian, missing data, spatial-temporal, longitudinal, multiple testing, semiparametric)
8. Revision workflow (cover letter, referee response, point-by-point matrix)
9. Automated claim-extraction for `CLAIM_SUPPORT_MAP.md`
10. Skill-level prose cleanup to model the discipline the SKILL files enforce

## Status

The skills are usable for late-stage methodology and application papers. They are strongest for AOAS and JASA ACS, where section weighting, EDA emphasis, findings-first framing, and prose discipline matter most. For Big Four theory papers they are useful once the math and novelty are already settled.

They are not an autonomous submission system. Human sign-off is required on `CLAIM_SUPPORT_MAP.md`, `PRIOR_WORK_MATRIX.md`, and any `CRITICAL` or `HIGH` row of `TECHNICAL_RISK_REGISTER.md` before submission.

## Credits

The skill family was developed with extensive review by Codex MCP acting as a senior-statistician Associate Editor (first `gpt-5.4` at xhigh reasoning; the current pin is `gpt-6.3-astra` at medium, `stat-shared-references/stat-codex-dialogue.md`). The Codex review log is summarized in `STAT_SKILLS_ROADMAP.md`.

Some methodology was inspired by the Claude Code skill ecosystem (`paper-plan`, `paper-write`, `paper-writing`, `nature-polishing`, `research-review`), adapted and extended for statistics-specific writing conventions.

## License

MIT. See `LICENSE`.
