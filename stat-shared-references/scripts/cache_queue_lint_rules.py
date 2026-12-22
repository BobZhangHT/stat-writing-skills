"""
Rule data for cache_queue_lint.py. Data only.

Policy sources (this file encodes existing policy; it introduces none):

- Verification floors: citation-purpose-protocol.md, "Verification Gate by
  Site x Purpose" (its sign-off row is SIGNOFF_FLOORS), and
  cited-results-lock-protocol.md, "Consistency Validation".
- State order: cache-verification-states.md (4 states).
- Inbox warning thresholds and the hard-fail/warn split: the Statlib-review
  Codex dialogue, threadId 019fbdf0-0438-7b62-b22f-75349d01e175 — current-
  project gate breaches block; global backlog only warns. Rationale: Statlib's
  failure mode was verification WIP exceeding verification capacity (PRs
  unreviewed for months); a cap enforced where nobody passes is decoration, so
  the block attaches to project gates and the global queue merely surfaces.
- Promotion queue order: current-project blockers > canonical-role entries >
  age. Canonical role is LOCAL cache metadata (role_in_literature), never an
  external taxonomy.

Bump RULES_VERSION on any change.
"""

RULES_VERSION = "1.2.0"

# Columns of the manifest table (citation-purpose-protocol.md, schema).
COLUMNS = 10

# cache-verification-states.md, ascending trust.
STATE_ORDER = [
    "unverified_extract",
    "source_checked",
    "independently_checked",
    "human_signed",
]

# Purposes whose claim rests on the cited result (cited-results-lock-protocol.md).
HIGH_STAKES_PURPOSES = {"load_bearing", "benchmark_claim", "comparative"}

# The lowest level that a row in force may have at the author sign-off, for every purpose of
# citation-purpose-protocol.md.
SIGNOFF_FLOORS = {
    "load_bearing": "human_signed",
    "benchmark_claim": "human_signed",
    "comparative": "human_signed",
    "technique_inheritance": "independently_checked",
    "standard_tool": "independently_checked",
    "lineage_positioning": "independently_checked",
    "background_motivation": "source_checked",
    "attribution": "independently_checked",
}

# The purpose of the row that records a removal; it has no floor.
RETIRED = "none"

# While drafting, only these purposes are gated. attribution credits the owner of a result the paper proves
# locally (proof-architecture-register.md): the source must be inspected while drafting, and the claimed
# relation compared independently at sign-off.
DRAFTING_FLOORS = {
    "load_bearing": "independently_checked",
    "benchmark_claim": "independently_checked",
    "comparative": "independently_checked",
    "attribution": "source_checked",
}

# Global inbox backlog: warning-only, never affects exit code.
INBOX_WARN_COUNT = 20
INBOX_WARN_AGE_DAYS = 14

# role_in_literature values that mark an entry as canonical for promotion
# ordering (verification cost amortizes across papers).
CANONICAL_ROLES = {"anchor", "canonical_first", "standard_tool", "technique_source"}
