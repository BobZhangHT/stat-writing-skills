# Review Prompts for stat-paper-write

The prompts of Step 6 (Cross-Review) of `SKILL.md`. Replace the text in square brackets before sending; the block named
in `[paste the "Prompt Block for Reviews" ...]` is in `../../stat-shared-references/stat-evidence-checks.md`. The last
pass of `REVIEW_MODE` gets the block below as well, at the end of its prompt.

## For the Last Pass: Claims and Risks

```
Claims and risks. Below are CLAIM_SUPPORT_MAP.md and TECHNICAL_RISK_REGISTER.md, updated from this draft.
[paste both]
- Which claim of the abstract, introduction, contribution list or discussion says more than its row supports, or
  has no row?
- Which risk marked CLOSED does the draft not close? Which open risk touches a claim that was not downgraded?
- Which risk is missing?
```

## Pass A: Claude Subagent, Theory or Methodology Paper

```yaml
Agent(subagent_type="general-purpose"):
  model: opus
  prompt: |
    Review this [VENUE] statistics paper draft.
    Paper type: [theory/methodology].

    Focus on:
    1. Are theorem statements precise and self-contained?
    2. Are assumptions clearly stated, labeled, and discussed?
    3. Is the comparison with prior work explicit and fair?
    4. Is the theory concise: one claim per result, proofs pointed to, any sketch
       naming the new idea, no supplement item the main line does not use?
    5. Do the simulations check what the theory predicts, where the paper relies on it?
    6. Which of the evidence checks below fail?
    7. Is notation consistent throughout?
    8. Is the contribution clear by the end of the Introduction?
    9. Are the limitations that matter stated once, where they apply, without defensive sentences around them?
    10. For methodology papers: is the real data analysis substantive?

    [paste the "Prompt Block for Reviews" of stat-evidence-checks.md]

    Verdict first: ready to submit, minor revision, major revision, or fundamental problems.
    For each issue: severity (CRITICAL/MAJOR/MINOR), location, fix.

    [paste full draft]
```

## Pass A: Claude Subagent, Application Paper

```yaml
Agent(subagent_type="general-purpose"):
  model: opus
  prompt: |
    Review this [VENUE] application paper draft.
    Paper type: application
    Target venue: [AOAS / JASA ACS / Biostatistics / etc.]

    Focus on:
    1. Is the scientific question clearly stated in the first paragraph
       of the Introduction?
    2. Does the Data and Background section provide adequate
       description with EDA?
    3. Are statistical challenges motivated directly from data features?
    4. Is the methodology appropriately scoped to the problem
       (not over-generalized)?
    5. Is theory appropriately light in main body (1-2 theorems max)?
    6. Are simulation DGPs informed by the real data characteristics?
    7. Are domain-standard comparison methods included?
    8. Is the application section the longest one, with
       multiple analyses?
    9. Are substantive findings clearly identified and interpreted?
    10. Which of the evidence checks below fail?
    11. Does the Discussion include practical recommendations?
    12. Are data and code availability statements present?
    13. Is the tone measured (avoiding overclaiming)?
    14. Are both audiences served — statisticians and domain readers?
    15. Are captions short (content, panels, units, uncertainty), with the
        reading of each figure in the text?

    [paste the "Prompt Block for Reviews" of stat-evidence-checks.md]

    Verdict first: ready to submit, minor revision, major revision, or fundamental problems.
    For each issue: severity (CRITICAL/MAJOR/MINOR), location, fix.

    [paste full draft]
```

## Pass B: Codex, Theory or Methodology Paper

```
mcp__codex__codex:
  model: gpt-6.3-astra
  sandbox: read-only
  config: {"model_reasoning_effort": "medium"}
  prompt: |
    You are a senior statistician serving as Associate Editor for
    [AoS / JASA Theory and Methods / JRSS-B / Biometrika / etc.].
    Paper type: [theory / methodology].

    Below is the complete draft of a manuscript main body. Please review
    it at the standard of a Big Four statistics journal.

    [paste main body — abstract, intro, setup, results, method,
     simulations, application if applicable, discussion]

    [if separate supplement: also paste the supplement]

    Please provide:

    (1) Top-line verdict: Accept / Minor Revision / Major Revision /
        Reject, with one-paragraph justification naming the binding
        constraint.

    (2) Three to five most important issues, ranked by what would
        change the editorial decision. For each, give the minimum
        concrete fix: which sentence, which assumption, which equation,
        which simulation table, which figure.

    (3) Theorem audit: for each main theorem, check that
        (a) all assumptions used in the proof are stated,
        (b) the rate or bound is correctly compared with the closest
            prior work,
        (c) constants are discussed where they matter,
        (d) any main-text sketch names the new idea; a theorem
            without one points to its proof.
        Flag any technical claims that look suspicious.

    (4) Writing voice: does this read like a senior statistician wrote
        it, or like an AI-shaped first draft?

        Specifically check for AI tells:
        - em-dashes used to connect clauses
        - reveal colons, second colons in a sentence, or prose colons (followed by words, not a display or list) above about 2.1 per 1000 words
        - chained semicolons, `; moreover,`-type joins, or semicolons above about 4.3 per 1000 words
        - body-prose parentheticals outside the whitelist in stat-style-discipline.md (citations, equation numbers, cross-references, labels, acronym first use, units, short technical qualifiers, short math annotations)
        - manual bold or italic outside first-defined technical term and venue-required math bold
        - formulaic openings that announce without content ("In this section, we present ...")
        - empty connectives ("It is worth noting that", "Importantly,",
          "Notably,", "Crucially,")
        - connectives whose relation does not hold, runs of additive
          connectives (Moreover, Furthermore, In addition), paragraph
          openings on However, Thus or Moreover that belong inside the
          paragraph, and adjacent sentences with no link
        - watchwords (delve, pivotal, landscape, underscore,
          noteworthy, leveraging, comprehensive, novel as decoration)
        - hedge-stacking (may potentially, could possibly) and defensive sentences (disclaimers of claims nobody made, repeated warnings, excuses, draft history; hypotheses, scope, negative results and unfavorable evidence are not defensive)
        - rule-of-three tic
        - one-sentence paragraphs that are not lead-ins to a display, result or list
        - excessive bullets outside contribution lists, assumption
          lists, algorithms, simulation setups
        - generic closing phrases ("opens exciting new avenues")

        Count each, and list specific lines where revision is needed.

    (5) Big Four standards check:
        - precision before elegance
        - mathematical rigor (assumptions before theorems, proofs
          pointed to, no side branches in the supplement)
        - honest scope (boundary stated)
        - substantive contribution
        - measured voice
        - reproducibility
        - main-supplement consistency with SUPPLEMENT_MODE (separate:
          no cross-file references, the supplement compiles alone, proofs
          titled by the result's type and compiled main-paper number;
          linked: every cross-reference resolves); main proofs first; no
          rebuilt setup; S-prefixed numbering)

    (6) Figures and tables: check that captions are short and give content,
        panels, units and uncertainty, with no conclusion in them, that
        no figure has a title inside it, and that no legend or label
        overlaps, as far as the prose or LaTeX shows it.

    (7) [paste the "Prompt Block for Reviews" of stat-evidence-checks.md]

    (8) Mock referee report: write a referee report at the level the
        author should expect from this venue, with Summary, Strengths,
        Weaknesses, Detailed Comments, Recommendation, Confidence.

    Do not soften. Senior statisticians prefer hard feedback delivered
    in a measured voice.
```

## Pass B: Codex, Application Paper

```
mcp__codex__codex:
  model: gpt-6.3-astra
  sandbox: read-only
  config: {"model_reasoning_effort": "medium"}
  prompt: |
    You are a senior applied statistician serving as Associate Editor
    for [AOAS / JASA Applications and Case Studies / Biostatistics /
    Statistics in Medicine / etc.]. Paper type: application.

    Below is the complete draft of an application paper. Please review
    at the standard of an applied-statistics top venue.

    [paste main body and supplement]

    Please provide:

    (1) Top-line verdict and binding constraint.

    (2) Scientific substance: does the paper answer a substantive
        applied question, or is it a methodology paper with a token
        application? If the latter, recommend repositioning.

    (3) Data and Background: is the section substantive enough?
        Does the EDA reveal the statistical challenges? Is the dataset
        appropriate?

    (4) Methodology scope: is the method appropriately scoped (not
        over-generalized)?

    (5) Theory weight: is theory appropriately light (1-2 theorems
        max in main body)? Should anything move to the supplement?

    (6) Simulation studies: are DGPs informed by real data
        characteristics? Are domain-standard methods compared?
        [paste the "Prompt Block for Reviews" of stat-evidence-checks.md]

    (7) Application section: is this the longest section? Does it
        have multiple sub-analyses? Are findings substantive and
        interpreted? Does the validation, there or in its own section,
        fit the goal?

    (8) Substantive findings: name them. Are they actually new? Are
        they overstated?

    (9) Reproducibility: data availability, code availability, replication
        scripts. Flag gaps.

    (10) Writing voice: same AI-tell audit as theory/methodology case.

    (11) Mock referee report at the level expected from the venue.

    Do not soften.
```

## Dialogue Rounds with Codex

Use `mcp__codex__codex-reply` with the `threadId`. Useful patterns:

- "On issue N: I disagree because [specific reason and evidence]. Please reconsider in light of this. If you still think the issue stands, identify what specifically remains wrong; if you withdraw the criticism, say so."
- "Issue 2 is the most important. Please draft three sentences that would replace lines [X-Y] and resolve the criticism."
- "If we move Theorem 3 to the supplement and replace it with a corollary, does the main contribution still hold?"
- "Would a table comparing the closest three prior works say more than the sentence after Theorem 1? If so, which columns should it have?"
- "Write a mock author response to your referee report, identifying which points we can address in revision and which require new experiments."
