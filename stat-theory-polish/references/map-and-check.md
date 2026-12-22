# Polish Map and Check

Steps 0, 3 and 5 of `stat-theory-polish`. `POLISH_MAP.json` records every structural change to a labeled
unit; `theory_polish_check.py` (shipped by `stat-theory-skills` v1.18.0 or later) compares the snapshot
with the result through it.

## POLISH_MAP.json

- `renames`: every label change;
- `relocations`: every main result whose proof sits at a restated, labeled copy in a separate
  supplement. A proof titled with the result's type and compiled number ("Proof of Theorem 1 of the
  main paper") needs none: the checker credits it through the compiled main `.aux`;
- `unrestated`: every restated copy of a main-text result, assumption or definition that was dropped,
  mapped to the original. The statements and their hypotheses must agree, and a result's proof stays in
  the supplement under its titled form. Point every other use to the main text, in words
  that say "of the main paper";
- `folds`: every auxiliary result absorbed by the one proof that used it, mapped to its immediate
  consumer, both named as before the polish. The consumer's final proof must still use every input of
  the folded proof directly. `D -> L -> T` is two entries and is accepted or rejected as a whole. A
  folded result, its host and its inputs take no cut, split or replacement in the same pass. A fold
  that drops strength the author stated needs the author's approval first;
- `replacements`: every appendix or supplement auxiliary unit deleted in favour of another label,
  a citation (`by: citation`, a lock site; run the check with `--lock`) or a whitelisted schema
  (`by: schema`, a name from `SCHEMA_WHITELIST`). A citation or schema also needs
  `package_obligation`, `<path>#O<k>` relative to the map, closed `CLOSED-LOCAL`: the package keeps
  the derivation the paper drops. A main-text unit is never replaced;
- `cuts`: every labeled appendix or supplement unit cut as an unused derivation, with the reason. A
  stated conclusion appears here only with the author's approval, named in the reason. An inline
  deletion has no key: it goes in the Step 1 trace and, when it carried an obligation, through the
  preservation review;
- `splits`: every stack split into new corollaries, so the equivalence check compares them
  together.

Two results merge only through `folds` or `replacements`; there is no many-to-one entry, and no
entry turns a claim into a remark.

```json
{"renames": {"lem:old": "lem:new"},
 "relocations": {"thm:main": "supplement:thm:main-S"},
 "replacements": {"supplement:lem:hoeffding": {"by": "schema", "target": "Hoeffding",
                                               "package_obligation": "PROOF_PACKAGE_thm1.md#O3"}},
 "unrestated": {"supplement:thm:rate-S": "main:thm:rate"},
 "folds": {"supplement:lem:remainder": "supplement:thm:main-S"},
 "cuts": {"supplement:lem:aux": "unused derivation, superseded by the direct bound in the main proof"},
 "splits": {"thm:main": ["cor:consistency", "cor:mean"]}}
```

## Counting the inventory

Count each passage of the Step 0 inventory, without its LaTeX comments, in word-equivalents, the
unit the checker uses: prose words plus the non-space characters of math divided by 6, so spacing
never changes the count. Record each cost as an integer number of sixths of a word, so totals are
exact. Save the passage to a file and run:

```bash
uv run python -I -c "import sys; sys.path.insert(0, sys.argv[1]); import theory_polish_scope as s; print(round(6 * s.cost(open(sys.argv[2], encoding='utf-8-sig').read())))" "$HOME/.claude/skills/stat-shared-references/scripts" passage.tex
```

Match passages before and after by identity, not by position. A removed passage counts zero after, an
added one zero before, and the integer total after must not exceed the integer total before. Divide
by 6 only to display a total.

## Running the check

Pass the supplement mode of Step 0 to both scripts: their defaults differ (`latex_audit.py` defaults to
`none`, which lets the supplement borrow the main bibliography). Two files that import each other's
labels (`\externaldocument`, `xr` package) stay `separate-self-contained`; the checker reads them as one label
space (`labels_imported`), and the keys of the map may still carry `main:` and `supplement:`. Add `--register PROOF_ARCHITECTURE.md`
only when that file exists, and `--lock <path to cited_results.lock.md>` only when it exists; the map's
`by: citation` replacements need it. The checker rejects a path that does not exist.
Where `uv` is missing or refuses the command, write `python3` for `uv run python`. The file names are those that
`/stat-paper-write` gives; use the paper's own.

```bash
# separate supplement (a linked appendix compiled as its own file: linked-appendix in both lines)
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/theory_polish_check.py" --supplement-mode separate-self-contained --before-main "polish_backup/<stamp>/main.tex" --after-main main.tex --before-supplement "polish_backup/<stamp>/supplement/supplement_main.tex" --after-supplement supplement/supplement_main.tex --map POLISH_MAP.json --main-aux main.aux --supplement-aux supplement/supplement_main.aux --before-main-aux "polish_backup/<stamp>/main.aux" --before-supplement-aux "polish_backup/<stamp>/supplement/supplement_main.aux"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/latex_audit.py" --main main.tex --supplement supplement/supplement_main.tex --supplement-mode separate-self-contained
# linked appendix included in main.tex by \input: index it once, through the main file
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/theory_polish_check.py" --before-main "polish_backup/<stamp>/main.tex" --after-main main.tex --map POLISH_MAP.json --main-aux main.aux --before-main-aux "polish_backup/<stamp>/main.aux"
uv run python "$HOME/.claude/skills/stat-shared-references/scripts/latex_audit.py" --main main.tex
```

`latex_audit.py` reports undefined references and citations. Pass a supplement `.aux` only for a
supplement compiled as its own file.

## Remediation

- `statement_changed`: confirm the edit is layout-only, or attach a ledger row.
- `hypothesis_reference_changed`: attach a ledger row.
- `dependency_closure_lost`: confirm the dependency is now cited or obsolete, or restore it.
- `proof_coverage_uncertain`: give the proof an explicit title.
- `theory_length_grew` (FAIL): cut until the total is at most the original; the inventory of Step 0
  must not grow either ("Counting the inventory").
- `supplement_orphan_unit` / `supplement_orphan_section` (FAIL): cut an unused derivation. A stated
  conclusion goes only with the author's approval; without it, keep the unit and report the FAIL as
  the author's decision. Never add a pointer or a citation only to pass the check.
- `section_pointer_unverified`: compile, then pass the `.aux`.
- `relocation_unverified`, `replacement_*`: correct the map entry or the package reference, use an
  existing admissible lock row, or keep the unit and report the citation candidate.
- `fold_invalid`, `unrestated_invalid` (FAIL): restore the result, or correct the proof or the map.
  `fold_unverified`, `unrestated_unverified`: settle the named use in the preservation review.
- `source_not_read`: load the file with `\input{...}`, or read and compare by hand what stands there.
- `proof_title_unresolved`, `baseline_proof_uncertain`: compile, pass the `.aux` of that side, and
  give the proof an exact title with the result's type, its compiled number and its document
  ("Proof of Proposition 2 of the main paper", "Proof of Lemma S.3"). An attribution you cannot settle
  from the compiled `.aux` stays unresolved and is reported; never settle it with a generic title.
- `technical_before_main_proofs`: move the auxiliary proof after the main ones, or record why the
  reader needs it earlier.
- `ref_type_mismatch` (FAIL): correct the result word before the `\ref`.
- `counted_scope_changed`: reconcile the theory text that crossed into or out of the counted
  region before calling the difference a saving. The check is a heuristic; Step 7 reconciles moved
  theory text on the matched inventory even when it is silent.
