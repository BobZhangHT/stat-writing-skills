# Review Prompts for stat-paper-plan

The prompts of Step 7 (Cross-Review) of `SKILL.md`. Replace the text in square brackets before sending. The block named
in `[paste the "Prompt Block for Reviews" ...]` is in `../../stat-shared-references/stat-evidence-checks.md`.

## Pass A: Claude Subagent, Theory or Methodology Paper

```
Agent(subagent_type="general-purpose"):
  model: opus
  prompt: |
    Review this paper outline for a [VENUE] statistics paper.
    Paper type: [theory/methodology]

    [full outline including Theorems-Evidence Matrix]

    Score 1-10 on:
    1. Theorem clarity — are results stated precisely enough to evaluate?
    2. Assumption reasonableness — are conditions standard or too restrictive?
    3. Comparison with prior work — is each main result compared with the closest prior one, and a claim of
       optimality with the known optimal rate?
    4. Proof coverage — can every proof be located from the main text, and does any planned
       sketch earn its space (a new idea the reader needs)?
    5. Simulation design — do the simulations check what the theory predicts, where the paper relies on it?
    6. Positioning — is the contribution clearly distinguished from prior work?
    7. Page budget feasibility
    8. For COLT/ALT: does it fit the venue scope?

    [paste the "Prompt Block for Reviews" of stat-evidence-checks.md, asking for what the plan leaves open]

    For each weakness, suggest the MINIMUM fix.
    End with a verdict: ready for drafting, ready after these fixes, or in need of another structure.
```

## Pass A: Claude Subagent, Application Paper

```
Agent(subagent_type="general-purpose"):
  model: opus
  prompt: |
    Review this paper outline for a [VENUE] application paper.
    Paper type: application
    Target venue: [AOAS / JASA ACS / Biostatistics / etc.]

    [full outline including Findings-Evidence Matrix, Data-Challenges Matrix,
    and section plan]

    Score 1-10 on:
    1. Scientific question — is it clearly stated and substantive?
    2. Dataset clarity — is the data described with enough detail to evaluate fit?
    3. Statistical challenge motivation — do data features genuinely demand new methodology?
    4. Methodology scope — is the method appropriately scoped (not over-generalized)?
    5. Theory weight — is theory appropriately light (1-2 theorems main, rest supplement)?
    6. Simulation design — are DGPs informed by the real data?
    7. Application section weight — is it planned as the largest section (4-6+ pages)?
    8. Substantive findings — are specific findings identified in the plan?
    9. Comparison breadth — are domain-standard methods included for comparison?
    10. Validation — does the planned kind fit the goal (prediction or inference)?
    11. Reproducibility — are data and code availability addressed?
    12. Audience balance — does the plan serve both statisticians and domain readers?

    [paste the "Prompt Block for Reviews" of stat-evidence-checks.md, asking for what the plan leaves open]

    For each weakness, suggest the MINIMUM fix.
    End with a verdict: ready for drafting, ready after these fixes, or in need of another structure.
```

## Pass B: Codex

```
mcp__codex__codex:
  model: gpt-6.3-astra
  sandbox: read-only
  config: {"model_reasoning_effort": "medium"}
  prompt: |
    You are a senior statistician serving as Associate Editor for a top
    statistics journal: [AoS / JASA / JRSS-B / Biometrika / AOAS / etc.].
    Paper type: [theory / methodology / application].

    The author has provided a paper plan. Please review it as if it were
    the introduction-and-outline portion of a submission, focused on
    whether the work as planned can clear the bar for this venue.

    Plan:
    [paste full PAPER_PLAN.md including matrices, structure, figures,
     and citation plan]

    Please provide:

    (1) Top-line verdict: is this plan competitive at [VENUE], borderline,
        or below bar? Be specific about which dimension is the binding
        constraint (novelty, depth of theory, application substance,
        positioning, scope).

    (2) Three to five most important issues, ranked by what would change
        the editorial decision. For each, name the minimum fix in
        concrete terms. Avoid generic suggestions like "more experiments";
        instead specify: which simulation under which DGP, which theorem
        with which assumption relaxed, which comparison with which
        existing method on which dataset.

    (3) For theory papers: assess the comparison with the closest prior
        results and whether the proposed assumptions are weaker, stronger,
        or comparable to theirs. Identify any rate that is suspicious or
        that should be expected to be tight only up to log factors.

    (4) For methodology papers: assess whether the simulation studies
        will plausibly support the claims given the planned DGPs, and
        whether the real-data analysis carries enough weight.

    (5) For every planned simulation or data analysis, in a paper of any
        type:
        [paste the "Prompt Block for Reviews" of stat-evidence-checks.md,
         asking for what the plan leaves open]

    (6) For application papers: assess whether the scientific question
        and dataset are substantive enough for [VENUE], whether the data
        section and the application together carry enough weight, and whether
        comparison with domain-standard methods is adequate.

    (7) Positioning relative to prior work: are there obvious recent
        papers (within the last 2-3 years) the author may have missed?
        Cite specifically when you can; if you are uncertain, say so.

    (8) Voice and submission-readiness: from the plan, do you expect
        the eventual draft to read like a senior statistician wrote it,
        or like an AI-shaped first draft? Identify any planning signals
        that point to the second outcome.

    Be direct and specific. Conservative reviewers reject more papers
    than aggressive ones do; do not soften.
```

## Follow-Up Rounds with Codex

Use `mcp__codex__codex-reply` with the `threadId`. Useful patterns:

- "If we add [specific simulation], does that close the gap on issue 2?"
- "On issue 3: I disagree because [specific reason and evidence]. Please reconsider in light of this; if you still think the issue stands, identify what specifically remains wrong."
- "Which comparison with prior work would you expect to see in this paper, and is a table the right form? We'll compare with what we have."
- "For the application paper, name three domain-standard methods you would expect to see as comparison."
- "Give me a mock referee report at the level of [JASA / AoS] with: Summary, Strengths, Weaknesses, Recommendation."
