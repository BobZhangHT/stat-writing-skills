"""
cache_queue_lint.py — verification-WIP gate for the literature cache and the
project citation lock manifest.

Two jobs, both mechanical:

1. GATE (default): read a project's cited_results.lock.md and hard-fail any
   row whose recorded verification level is below the floor of its purpose:
   DRAFTING_FLOORS, or with --require-signed SIGNOFF_FLOORS, which covers every
   purpose. The purposes without a drafting floor are counted in the output,
   not gated. Only rows in force count: the manifest is append-only, so a later
   row for the same site, reference and purpose supersedes the earlier one, and
   the directive `replaces: <purpose>` in the bridge column retires a row whose
   claim was downgraded or whose citation was removed. A manifest without the
   protocol's table, or a row of it that cannot be read, is a FAIL: a gate that
   skips a row would pass it. This enforces the existing GAP rule of
   cited-results-lock-protocol.md at the places a paper actually passes
   through (stat-paper-write pre-review and final checklist,
   proofcheck convergence, stat-mock-review submission readiness). Global
   inbox backlog is reported as WARN only — a cap with no gate attached is
   decoration, but a global block would let unrelated backlog stop a paper.

2. QUEUE (--list-queue): print the inbox promotion queue for /lit-cache
   verify, ordered by: current-project blockers first (inbox bibkey matches a
   below-floor lock row), then canonical-role entries (role_in_literature in
   CANONICAL_ROLES — local metadata, never an external taxonomy), then age
   (oldest first).

The false-authority boundary applies: the script checks recorded states
against a recorded floor. It never judges whether a verification was done
well, and it never performs promotion itself.

Exit codes
----------
    0 : no gate breach (warnings allowed)
    1 : a gated row in force is below its floor, or a row (or the table) cannot be read
    2 : invocation or runtime error

Usage
-----
    python cache_queue_lint.py --lock papers/<project>/cited_results.lock.md
    python cache_queue_lint.py --lock ... --require-signed   # the sign-off floors, for every purpose
    python cache_queue_lint.py --list-queue                  # promotion queue only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cache_queue_lint_rules as rules  # noqa: E402

SCRIPT_VERSION = "1.3.0"

_HIDDEN_RE = re.compile(r"<!--.*?-->|^(```|~~~).*?^\1[ \t]*$", re.S | re.M)      # comments and code blocks
_PIPE_RE = re.compile(r"(?<!\\)\|")                      # a "\|" inside a cell is text
_RULE_RE = re.compile(r"\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?")
_BIBKEY_RE = re.compile(r"paper:([\w.-]+)")
_REPLACES_RE = re.compile(r"replaces:\s*`?(\w+)`?")
_ROLE_RE = re.compile(r"^role_in_literature:\s*(\S+)", re.M)


@dataclass
class Finding:
    id: str
    status: str        # FAIL | WARN | INFO
    message: str
    evidence: dict = field(default_factory=dict)


def state_rank(state: str) -> int:
    """Rank of a verification state; unknown/empty states rank below all."""
    s = state.strip().strip("`")
    return rules.STATE_ORDER.index(s) if s in rules.STATE_ORDER else -1


def _cells(line: str) -> list[str]:
    """The cells of a table line. The pipes at its two ends are optional, as in Markdown."""
    cells = _PIPE_RE.split(line)
    if not cells[0].strip():
        cells = cells[1:]
    if cells and not cells[-1].strip():
        cells = cells[:-1]
    return [c.replace("\\|", "|").strip().strip("`").strip() for c in cells]


def parse_lock_rows(text: str) -> tuple[list[dict], list[str]]:
    """(rows, problems) of the lock manifest's table, which starts at a header whose first cell is 'Citation site'
    and continues over blank lines and prose until another table starts. Every line of it is a row or a problem."""
    rows, problems, found, in_table = [], [], False, None
    # What is hidden keeps its line breaks, so that the line numbers stay right.
    text = _HIDDEN_RE.sub(lambda m: "\n" * m.group().count("\n"), text)
    if "<!--" in text:
        problems.append(f"line {text[:text.index('<!--')].count(chr(10)) + 1}: a comment is opened and never closed")
    lines = [""] + [line.strip() for line in text.splitlines()] + [""]
    for i, line in enumerate(lines):
        if "|" not in line or _RULE_RE.fullmatch(line):
            continue
        cells = _cells(line)
        if cells and cells[0].lower() == "citation site":
            found = in_table = True
            if len(cells) != rules.COLUMNS:
                problems.append(f"line {i}: the header has {len(cells)} columns instead of {rules.COLUMNS}")
        elif "|" not in lines[i - 1] and "|" in lines[i + 1] and _RULE_RE.fullmatch(lines[i + 1]):
            in_table = None                             # the header of another table
        elif in_table is None and _BIBKEY_RE.search(line):
            problems.append(f"line {i}: a table row with a citation that no header with the first column 'Citation site' "
                            "precedes")
            in_table = False
        elif in_table and (line.startswith("|") or _BIBKEY_RE.search(line)):
            if len(cells) != rules.COLUMNS:
                problems.append(f"line {i}: {len(cells)} cells instead of {rules.COLUMNS} (a | inside a cell is "
                                f"written \\|): {line[:90]}")
                continue
            purpose = re.sub(r"[ -]+", "_", cells[2].lower())
            if purpose not in rules.SIGNOFF_FLOORS and purpose != rules.RETIRED:
                problems.append(f"line {i}: '{cells[2]}' is not one of the purposes "
                                f"{', '.join(rules.SIGNOFF_FLOORS)} or, after a removal, {rules.RETIRED}")
            rows.append({"line": i, "site": cells[0], "reference": cells[1], "purpose": purpose, "level": cells[7],
                         "bridge": cells[8]})
    if not found:
        problems.append("no table with the header of citation-purpose-protocol.md (first column 'Citation site')")
    return rows, problems


def replaced_purposes(bridge: str) -> tuple[list[str], bool]:
    """(the purposes retired by the bridge cell, whether it mentions `replaces:` in a form that is not a directive).

    A directive is a part of its own between semicolons, `replaces: <purpose>`; `not-replaces: ...` is none."""
    parts = [p.strip().strip("`").strip() for p in bridge.split(";")]
    found = [_REPLACES_RE.fullmatch(p) for p in parts]
    good = [m.group(1) for m in found if m and m.group(1) in rules.SIGNOFF_FLOORS]
    return good, any("replaces:" in p and not (m and m.group(1) in good) for p, m in zip(parts, found))


def rows_in_force(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """(the rows that still bind, the directives that retired nothing), in an append-only manifest. For one site,
    reference and purpose the last row counts, higher or lower; `replaces: <purpose>` in the bridge column retires
    the earlier row of that site and reference with the named purpose."""
    force: dict[tuple, dict] = {}
    idle = []
    for r in rows:
        retired, unread = replaced_purposes(r["bridge"])
        if unread:
            idle.append(f"line {r['line']}: '{r['bridge'][:80]}' is not read as a directive; write 'replaces: <purpose>' "
                        "as a part of its own, separated by ';'")
        for old in retired:
            if force.pop((r["site"], r["reference"], old), None) is None:
                idle.append(f"line {r['line']}: no row in force for {r['site']}, {r['reference']}, {old}")
        force[(r["site"], r["reference"], r["purpose"])] = r
    return [r for r in force.values() if r["purpose"] != rules.RETIRED], idle


def check_lock(lock_path: Path, signed: bool = False) -> list[Finding]:
    rows, problems = parse_lock_rows(lock_path.read_text(encoding="utf-8", errors="replace"))
    findings = [Finding("unreadable_lock_manifest", "FAIL", f"{lock_path.name}, {p}. The gate cannot check it.", {})
                for p in problems]
    if not rows and not problems:
        findings.append(Finding(
            "empty_lock_manifest", "WARN",
            f"No manifest rows parsed from {lock_path}. If the project has "
            f"citations, the lock manifest has not been initialized "
            f"(stat-paper-plan Step 5.7).", {"lock": str(lock_path)}))
        return findings
    force, idle = rows_in_force(rows)
    findings += [Finding("replaces_without_effect", "WARN", f"{d}. Nothing was retired.", {}) for d in idle]
    if len(force) < len(rows):
        findings.append(Finding(
            "superseded_rows", "INFO",
            f"{len(force)} of {len(rows)} rows are in force; the others are superseded or retired and stay as history.",
            {"superseded": len(rows) - len(force)}))
    floors, ungated = rules.SIGNOFF_FLOORS if signed else rules.DRAFTING_FLOORS, {}
    for r in force:
        if r["purpose"] not in floors:
            if r["purpose"] in rules.SIGNOFF_FLOORS:
                ungated[r["purpose"]] = ungated.get(r["purpose"], 0) + 1
            continue
        row_floor = floors[r["purpose"]]
        if state_rank(r["level"]) < state_rank(row_floor):
            findings.append(Finding(
                "below_floor_high_stakes_row" if r["purpose"] in rules.HIGH_STAKES_PURPOSES else "below_floor_purpose_row",
                "FAIL",
                f"Lock row '{r['site']}' ({r['reference']}) has purpose "
                f"'{r['purpose']}' at level '{r['level']}', below the required "
                f"floor '{row_floor}'. Verify (promote the cache entry) and append a "
                f"row at the new level. Or downgrade the claim or remove the citation, "
                f"and append a row with 'replaces: {r['purpose']}' in the bridge column.",
                {"site": r["site"], "reference": r["reference"],
                 "purpose": r["purpose"], "level": r["level"], "floor": row_floor}))
    if ungated:
        findings.append(Finding(
            "rows_not_gated_before_signoff", "INFO",
            f"{sum(ungated.values())} row(s) in force have no floor before sign-off and were not checked "
            f"({', '.join(f'{k}: {n}' for k, n in sorted(ungated.items()))}); --require-signed checks them.", ungated))
    return findings


def scan_inbox(cache_root: Path) -> tuple[list[dict], list[Finding]]:
    findings = []
    inbox = cache_root / "inbox"
    if not inbox.is_dir():
        findings.append(Finding(
            "no_inbox", "INFO",
            f"No inbox at {inbox}; global backlog is zero.", {}))
        return [], findings
    entries = []
    now = time.time()
    for p in sorted(inbox.glob("*.md")):
        if not (p.name.endswith(".draft.md") or p.name.endswith(".update.md")):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        role_m = _ROLE_RE.search(text)
        entries.append({
            "file": p.name,
            "bibkey": re.sub(r"\.(draft|update)\.md$", "", p.name),
            "role": role_m.group(1).strip("`") if role_m else None,
            "age_days": round((now - p.stat().st_mtime) / 86400, 1),
        })
    if len(entries) > rules.INBOX_WARN_COUNT:
        findings.append(Finding(
            "inbox_backlog_count", "WARN",
            f"Inbox holds {len(entries)} pending entries "
            f"(> {rules.INBOX_WARN_COUNT}). Run /lit-cache verify.",
            {"count": len(entries)}))
    oldest = max((e["age_days"] for e in entries), default=0)
    if oldest > rules.INBOX_WARN_AGE_DAYS:
        findings.append(Finding(
            "inbox_backlog_age", "WARN",
            f"Oldest inbox entry is {oldest} days old "
            f"(> {rules.INBOX_WARN_AGE_DAYS}). Run /lit-cache verify.",
            {"oldest_days": oldest}))
    return entries, findings


def promotion_queue(entries: list[dict], blocking_bibkeys: set[str]) -> list[dict]:
    """Order: current-project blockers > canonical roles > age (oldest first)."""
    def key(e):
        return (
            0 if e["bibkey"] in blocking_bibkeys else 1,
            0 if e["role"] in rules.CANONICAL_ROLES else 1,
            -e["age_days"],
        )
    return [dict(e, blocking=e["bibkey"] in blocking_bibkeys) for e in sorted(entries, key=key)]


def compute_rules_digest() -> str:
    p = HERE / "cache_queue_lint_rules.py"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else "unknown"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Verification-WIP gate: lock-manifest floor check + inbox backlog scan.")
    p.add_argument("--lock", default=None,
                   help="Path to the project's cited_results.lock.md. Omit to "
                        "run only the global inbox scan.")
    p.add_argument("--cache-root", default=str(Path.home() / ".claude" / "literature_cache"))
    p.add_argument("--require-signed", action="store_true",
                   help="The floors of the author sign-off, for every purpose (final submission).")
    p.add_argument("--list-queue", action="store_true",
                   help="Print the ordered inbox promotion queue and exit 0.")
    p.add_argument("--json-out", default=None)
    args = p.parse_args(argv)

    findings: list[Finding] = []

    try:
        blocking: set[str] = set()
        if args.lock:
            lock_path = Path(args.lock).resolve()
            if not lock_path.exists():
                print(f"ERROR: lock manifest not found: {lock_path}", file=sys.stderr)
                return 2
            lock_findings = check_lock(lock_path, signed=args.require_signed)
            findings.extend(lock_findings)
            blocking = {key for f in lock_findings if f.status == "FAIL"
                        for key in _BIBKEY_RE.findall(f.evidence.get("reference", ""))}
        entries, inbox_findings = scan_inbox(Path(args.cache_root).resolve())
        findings.extend(inbox_findings)
        queue = promotion_queue(entries, blocking)
    except OSError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    payload = {
        "provenance": {
            "script_version": SCRIPT_VERSION,
            "rules_version": rules.RULES_VERSION,
            "rules_digest": compute_rules_digest(),
            "floors": rules.SIGNOFF_FLOORS if args.require_signed else rules.DRAFTING_FLOORS,
        },
        "findings": [asdict(f) for f in findings],
        "promotion_queue": queue,
        "summary": {
            "FAIL": sum(1 for f in findings if f.status == "FAIL"),
            "WARN": sum(1 for f in findings if f.status == "WARN"),
            "inbox_pending": len(entries),
        },
    }
    out = json.dumps(payload, indent=2)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(out, encoding="utf-8")
    else:
        print(out)

    if args.list_queue:
        return 0
    return 1 if any(f.status == "FAIL" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
