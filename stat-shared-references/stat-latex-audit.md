# LaTeX Integrity and Template Conformance

Use this reference when interpreting findings from the mechanical LaTeX audit, when the audit cannot reach a definitive verdict, or when a finding requires venue-specific judgment that the script cannot make alone.

## The script does the mechanical work

Compile the paper, then run this in the folder of `main.tex`:

```bash
python3 "$HOME/.claude/skills/stat-shared-references/scripts/latex_audit.py" --main main.tex --venue jasa --md-out audit/LATEX_AUDIT_REPORT.md
```

An appendix that `main.tex` inputs is read with it. A supplement that compiles by itself is compiled too, and named:

```bash
python3 "$HOME/.claude/skills/stat-shared-references/scripts/latex_audit.py" --main main.tex --supplement supplement/supplement_main.tex --supplement-mode separate-self-contained --venue jasa --md-out audit/LATEX_AUDIT_REPORT.md
```

Only JASA has a venue profile: `jasa`, `jasa-acs-short` for an ACS short communication, `jasa-review` for the Reviews section. For another venue leave `--venue` out and check the page by hand against `stat-venue-checklists.md`.

The script never runs TeX. It measures the PDF next to the main file (`--pdf` names another one), provided `pymupdf` is installed (`python3 -m pip install pymupdf`) and no file of the paper was edited after that PDF: the sources, the paper's own class and style files, the `.bib` files, the figures, and what `main.fls` lists. The logs and the `.aux` files have to be as recent. Without such a PDF it judges only what the source states. Type size and line spacing are judged on every page but the first and the one with the abstract, which the class sets. The report lists these pages under "Not checked": read them yourself, also where the introduction begins on them.

**Exit code 0 means that nothing failed among what was checked.** The report opens with "Not checked", which the command line prints too. Check those items by hand before you call the paper clean.

The script is authoritative for these mechanical checks:

| Check | Mechanical? | Where |
|---|---|---|
| Venue format: class, type size, line spacing, paper size, page count, margins | Yes | venue profile in `latex_audit_rules.py`. The rule is the page the journal asks for, so any way of producing it passes, the journal's own template included. In the PDF, pages whose text is smaller or closer than the rest are named. From the source alone: class, type size, paper, the line stretch that covers most of the text, and margins given to `geometry` |
| Abstract word count against the venue's maximum | Yes | venue profile |
| Every `\input`, `\include`, `\import` and `\subfile` names a file that LaTeX finds | Yes | `FAIL`: what is inside was not audited |
| `\ref` resolves to a `\label` in the same compilation unit | Yes | `\cref{a,b}` lists taken apart; a macro of the paper that hands a key on counts as the command it calls; labels imported with `\externaldocument` (xr) count; text inside `\iffalse`, `comment` and verbatim blocks does not |
| Every key of a natbib or biblatex citation command has an entry | Yes | in the `.bib` files that this compilation names, or as a `\bibitem`; the compiled `.bbl` stands in only for a `.bib` that is absent, with a `WARN`. A `separate-self-contained` supplement and each list of `multibib` need their own entries. A key that differs only in letter case is a `WARN` with BibTeX and a `FAIL` with biber; an undefined `\nocite` key is a `WARN`; entries never cited make one `WARN` with their number |
| Required fields of the entries the paper cites | Yes | per entry type, as the manual of BibTeX or biblatex states them, with the fields of `crossref` and, in biblatex, `xdata`; an article with a `note` in place of its `journal` is a `WARN`. An abbreviation such as `journal = jacm` counts only where the bibliography style defines it |
| Duplicate BibTeX keys, entries without a closing brace | Yes | duplicates `WARN`: BibTeX silently keeps the first |
| Preprint / venue-upgrade and non-standard-year flags on cited entries | No (heuristic) | `CANDIDATE` worklist; verification is owned by `stat-positioning-and-claims` |
| AI-tell cues: em-dashes past one per document, empty connectives, watchwords (outside comments, tables and verbatim) | No (heuristic) | `CANDIDATE` with file and line; the rates against published papers come from `prose_metrics.py` |
| Defensive-prose cues: disclaimed claims, negation before the point, reading guards, emphatic asides, draft history (same masked prose) | No (heuristic) | `CANDIDATE` with file and line; sorted by "Defensive Prose" in `stat-style-discipline.md` |
| `\includegraphics` names a file that LaTeX finds | Yes | resolves common extensions and the `\graphicspath` in force at the figure |
| Cross-file ref leaks (main ↔ supplement under `separate-self-contained`) | Yes | the canonical JASA / AoS / Biometrika / JRSS-B bug class; references through `\externaldocument` are an `INFO` |
| Logs of the main file and the supplement: TeX errors, no output, missing files, undefined references and citations, labels defined twice, overfull boxes | Yes | the last run in the newer one of `<name>.log` and `logs/<name>.compile.log` |

The script splits findings explicitly:

- **Mechanical** (`PASS` / `FAIL` / `WARN` / `INFO`): affects exit code.
- **Heuristic** (`CANDIDATE` / `REVIEW`): never affects exit code.

Treat `CANDIDATE` findings as review prompts, not verdicts. One defect is one finding: a missing key cited ten times appears once, with the file and line of its first use.

This reference does not duplicate the script's check list. To see what the script audits, read `--help` and `latex_audit_rules.py`.

## When to read this file

- A mechanical `FAIL` requires venue-specific interpretation (e.g., the supplement separation rule does not apply at one specific venue).
- The audit found nothing, but you suspect a real LaTeX issue the script does not cover.
- You are setting up a venue profile and need to know what is mechanically checkable versus what should stay in prose.
- A venue fact is marked *advice* or *not checked* in `stat-venue-checklists.md`, so the script does not check it.

## What is mechanical and what is judgment

Mechanical, owned by the script:

- The pages of the compiled PDF, or what the source states about them
- Cross-checks (`\ref` ↔ `\label`, `\cite` ↔ `.bib`, `\input` and `\includegraphics` ↔ file system)
- Word counting against the venue's maximum
- Errors and warnings in the compile logs

Judgment, owned by this file and the calling skills:

- Whether a `FAIL` should block submission or is acceptable under a venue-specific waiver
- Whether the right `--supplement-mode` was chosen (`separate-self-contained` vs `linked-appendix`)
- Whether the venue profile in `latex_audit_rules.py` is current (verify against the live IFA page)
- Whether a `WARN` for unused BibTeX entries should be cleaned up or kept (e.g., entries staged for a planned revision)
- Resolving disagreements between the mechanical audit and the venue checklist in `stat-venue-checklists.md`

## A worked example: the cross-file reference bug

This is the most common LaTeX bug in statistics submissions and the one the script catches as finding id `cross_file_ref_supplement_to_main` (or `..._main_to_supplement`). Including the worked example here so the interpretation stays separate from the mechanical check.

**Pattern that fails.** A supplement file with subsection headings like:

```latex
\subsection{Proof of Theorem~\ref{thm:saturation}}
\begin{proof}
By Theorem~\ref{thm:saturation}, ...
\end{proof}
```

where `thm:saturation` is defined in the main paper, not the supplement. When the supplement compiles standalone (the canonical case for JASA, AoS, JRSS-B, Biometrika under `separate-self-contained`), the `\ref` resolves to `??` and the subsection heading reads "Proof of Theorem ??". Reviewers notice on first read.

**Pattern A: textual reference (default).**

```latex
\begin{proof}[Proof of Theorem~1 of the main paper]
Fix $n$ and write ...
\end{proof}
```

The theorem number is written as text, so the supplement compiles cleanly alone, and the proof starts with its first move. `theory_polish_check.py` credits a proof with exactly this title to the main theorem when it is given the freshly compiled main `.aux`. If the main paper's numbering changes during revision, update the textual references; the checker reports a number that no longer resolves.

**Pattern B: restate the theorem (only when the venue requires it).**

```latex
\begin{theorem}[Theorem 1 of the main paper]\label{thm:saturation-S}
...full statement...
\end{theorem}
\begin{proof}[Proof of Theorem~\ref{thm:saturation-S}]
...
\end{proof}
```

Record the pair under `relocations` in `POLISH_MAP.json`. The reader has already read the statement, so this pattern spends space without adding information unless the venue asks for it.

## Severity semantics

The script's severity grades are calibrated to submission risk, not to typographical aesthetic. Use them to decide what blocks versus what can ship as a known minor issue.

| Severity | Meaning | Recommended action |
|---|---|---|
| `CRITICAL` | The paper will not compile or a referenced file is missing | Block submission; fix before any further audit |
| `HIGH` | The paper compiles but a referee will notice on first read (`??` symbols, missing citations, venue non-conformance) | Block submission until cleared |
| `MEDIUM` | The paper compiles cleanly but contains a visible defect a careful referee will note (overfull box, minor venue conformance) | Fix before submission unless the venue policy is genuinely silent on the item |
| `LOW` | Informational or cosmetic (unused bib entry, alternative-form citation that the venue tolerates) | Optional cleanup |
| `REVIEW` | Heuristic finding requiring author judgment | Read each one; treat as a prompt, never as a verdict |

## Venue profile maintenance

Venue profiles live in `latex_audit_rules.py` as Python dicts. To add or refine a profile:

1. Read the venue's current instructions and its LaTeX template. Encode what the page must look like, not the commands that produce it, and record the source and the date in the profile (`source`, `checked`).
2. Add or edit the dict entry. Keep fields declarative; no functions in the rules module. The journal's own template must pass.
3. Bump `RULES_VERSION` (semver) when behavior changes. The audit emits a `rules_digest` automatically; the two together pin provenance.
4. Add or update test fixtures in `tests/fixtures/latex_audit/` so the new rule is exercised at least once.
5. Run `python3 -m unittest tests.test_latex_audit` to verify the suite still passes.

Only a value that the Submission Facts table of `stat-venue-checklists.md` marks as a rule goes into a profile, and a test compares the two. A house value, advice or an unchecked entry does not become a `FAIL`. The thresholds with which the script recognizes double spacing, and the width below which it warns about a margin, are its own and are marked so in the module.

## What the script does not check

- Whether the paper compiles today. It reads an existing PDF, log and `.aux`; it does not invoke TeX.
- The page rules of any venue but JASA.
- Files that a package reads by itself, unless `<name>.fls` lists them (`latexmk` and `pdflatex -recorder` write it), and which unit of `bibunits` cites which entry: the units share one list here.
- Keys and file names that a macro computes, and the fields of entry types for which the manuals state none. The report names those it met.
- Figure-title detection in Python or R source files.
- Anonymity, alt text, the AI statement and the reproducibility checklist: `stat-venue-checklists.md`.
- Theorem-import correctness (owned by `proof-writer`'s Cited Results Audit).
- Positioning, novelty, comparative-claim accuracy (owned by `stat-positioning-and-claims.md`).

If you need any of these, run the relevant skill's audit separately; do not extend the LaTeX audit's scope.
