---
type: "plan"
id: "2026-12-05-decision-log-reviewable-by-construction"
title: "Reviewable by Construction: a Decision Log Kept by implement-plan and Verified by explore-pr Implementation Plan"
date: "2026-12-05T08:07:23+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
derived_from: ["codebase-research:2026-12-04-explore-pr-review-deck-effectiveness"]
relates_to: ["plan:2026-12-05-explore-pr-review-pace"]
tags: ["explore-pr", "implement-plan", "skills", "decision-log", "code-review"]
revision: "b7de4d7412e44ab8a4d42f5ea0ff0ce24665e491"
repository: "accelerator"
last_updated: "2026-12-05T16:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Reviewable by Construction: a Decision Log Kept by implement-plan and Verified by explore-pr Implementation Plan

## Overview

For an agent-written pull request, the implementing agent knows why the code
is shaped the way it is. Today it writes those reasons down nowhere a
reviewer can check, so explore-pr pays a reading pass to infer them again,
and raises as a `question` whatever it cannot source. This is proposal 11 of
`meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`,
planned as a pilot.

Three changes make an agent-written PR reviewable by construction:

1. **`implement-plan` keeps a decision log** as a `## Decision Log` section
   at the end of the plan it implements. Each entry is one choice a
   reasonable engineer could have made differently, with its alternatives,
   why, cost, and where the code enforces it: a path plus an anchor copied
   from one unique line. Entries are append-only, and a changed decision
   supersedes the old entry rather than editing it.
2. **`implement-plan` commits each concept at green**, with a
   `Decisions: D<n>, …` trailer, and never rewrites history. "By commit" in
   the deck then reads as the change's concepts, in order.
3. **explore-pr verifies the log instead of reconstructing it.** The passes
   check each entry against the code (`holds`, `drifted`, `not-enforced`,
   `not-found`) and adopt its reasons as sourced. Decisions found in the code
   that no entry records are marked *not in the log*. A PR without a log, for
   example a teammate's, is normal and falls back to today's reconstruction,
   with no warning.

The log is part of the shipped plugin skill, so it has to be useful without
explore-pr. Anyone reading the plan, or the PR diff that carries it, sees
why each choice was made and where to look.

## Current State Analysis

### The implementing side

- **The shipped `implement-plan` says nothing about decisions or commits.**
  `skills/planning/implement-plan/SKILL.md` is 114 lines. It reads the plan,
  implements phase by phase, ticks checkboxes (`:50`, `:76`) and validates
  the plan's frontmatter (`:81-90`). "Resuming Work" picks up "from the first
  unchecked item" (`:103-109`).
- **This repository's commit rule is local.** "At the very least, one commit
  after each completed phase" lives in
  `.accelerator/skills/implement-plan/instructions.md:1-4`, which plugin
  users do not get.
- **The commit skill sets the conventions:** imperative mood, why over what,
  files staged by name, and no attribution (`skills/vcs/commit/SKILL.md:33-72`).
  It also asks the user to confirm every commit (`:40-47`), which is too
  chatty for commit-per-concept.
- **Plans already hold reasons, but scattered.** The #258 plan
  (`.accelerator/tmp/explore-pr-258/head/meta/plans/2026-11-21-PP-891-tier-doi-links-by-venue-not-resolver.md`,
  2,458 lines, 122 KB) keeps "Agreed design choices" (`:181-275`). It also
  has free-form "Outcome" sections listing departures (e.g. `:1138-1197`).
  Neither names alternatives and costs consistently, and neither gives an
  anchor where a choice is enforced.
- **#258's commits were already mostly by concept**: "Name the queued
  services…", "Extract a queue engine…". Each was green, with test and code
  together, interleaved with "Record phase N's outcome" commits.

### What reads plan bodies

- **No CLI code parses a plan's body.** The corpus validates frontmatter only
  (`cli/corpus/src/frontmatter_validation/`). `template_shape.rs` checks
  `templates/*.md` frontmatter. The visualiser takes a plan's title from its
  frontmatter or first H1.
- **Skills that read plan bodies:**
  - `implement-plan` reads checkmarks, and the log will have none.
  - `validate-plan` walks "each phase in the plan" and its success criteria
    (`skills/planning/validate-plan/SKILL.md:109-131`). A `## Decision Log`
    section with `### D<n>:` entries is not shaped like a phase.
  - `review-plan` and `stress-test-plan` run before implementation, when the
    plan has no log yet.
  - explore-pr's `scripts/criteria_map.py` reads only the table under an
    acceptance-criteria heading (`:18-21`, `:52-66`), and stops at the next
    heading.
- **The plan template** (`templates/plan.md`) must stay as it is. If it
  carried an empty `## Decision Log` heading, every plan would claim a log,
  whether or not `implement-plan` implemented it. "No log" and "empty log"
  could then no longer be told apart.

### The reviewing side

- **How decisions are declared and drawn today.** Chapters and `design.json`
  declare `decisions` with `alternatives`, `rationale`, `consequences`,
  `where`, `adr`, `assessment`, `note` and `carriedBy`
  (`.claude/skills/explore-pr/reference/content-model.md:430-438`). The page
  draws them in `decisionCard` (`assets/page.html:1605-1620`) and filters
  them in `vDecisions` (`page.html:2155-2170`, with filter state at `:1719`).
- **Where reasons come from today.** "Where the why comes from"
  (`content-model.md:116-120`) lists the PR description, commits, ADRs, the
  plan, prior findings and the base copy. Anything unsourced becomes a
  `question` observation. The briefs repeat this
  (`reference/reading-pass-brief.md:60-64`, `reference/design-pass-brief.md:44-47`).
- **The briefs hand every pass the whole plan.** #258's shared brief named
  the 122 KB plan as context for each pass
  (`.accelerator/tmp/explore-pr-258/briefs/common.md:87-88`).
- **The evidence.** #258's deck has 39 decisions and 6 `question`
  observations, and #250's has 27 and 6. At least three of #258's were
  reasons the implementer knew (P-contact-03, P-engine-04, P-services-02).
- **Readiness gates** come from `assets/readiness.js:26-77`. A gate is
  `met | needs-you | not-met` and is left out when it has no items. The page
  draws those three states from `GATE_CHIP` (`page.html:1741`).
- **The build's checks** are composed in `check()`
  (`scripts/build.py:2260-2290`). The value vocabularies are in `VOCABULARY`
  (`:1907-1937`) and the field kinds in `TEXT_FIELDS` and the others
  (`:1823-1846`). Anchors use `side_lines` and `lines_holding` (`:997-1024`).
  Notes (`Note`) do not fail the build (`:122-125`).
- **`SKILL.md` is at its 360-line cap**
  (`.claude/skills/explore-pr/tests/test_documents.py:43-44`). Every edit must
  add no net lines.

## Desired End State

**Without explore-pr:**

- A plan implemented with `implement-plan` ends with a `## Decision Log`. Its
  intro sentence says what the section is. Its entries `D1…Dn` each carry
  Decided in, Status, Alternatives, Why, Cost, Enforced at, Pinned by, and
  Supersedes where it applies.
- Every active entry's anchors appear on exactly one line of their files at
  the end of every phase.
- With the user's one-time consent, the PR's commits are one per concept,
  each green, each naming the decisions it enforces in a `Decisions:` trailer.
  Without consent, there is one commit per phase.
- No commit is amended, squashed or rebased.

**In a deck for such a PR:**

- `data/decision-log.json` exists.
- Every active entry is adopted by exactly one decision with `logged` and
  `logCheck`. Its reasons are shown as coming from the log, and no `question`
  is raised about a logged reason.
- Decisions the code embodies but the log does not record carry the chip
  *not in the log*.
- The Decisions catalogue filters by log standing.
- Readiness has a "Decision log" gate.
- A verdict on a logged decision also reads that entry's lines in the plan,
  through plan 3's `decision-log` claim.

**In a deck for a PR whose plan has no log**, nothing changes from today:

- no `data/decision-log.json` is written;
- the build exits 0 with no warning or note about the absence;
- the Readiness gate reads *no decision log*.

**The pilot.** It has been run on the next PR an agent implements, measured
against plan 1a's #250 baseline and a control deck of the same PR built
without the log. Its outcome is recorded in a note.

**Verify with:**

- `mise run` exits 0;
- the explore-pr checks listed under "Verification commands" pass;
- the pilot note exists and answers each success criterion.

### Key Discoveries

- Nothing outside skills parses plan bodies, so a new section is safe for the
  CLI, corpus and visualiser. It needs no Rust change.
- A section heading that `implement-plan` alone writes is the cleanest signal
  of "a log was kept". Its absence is the normal case.
- explore-pr's anchor rule (`content-model.md:260-286`) already fits the log:
  "a piece of one line, copied, that no other line of the file contains;
  spacing ignored". The log reuses it, so the build checks enforcement anchors
  with the helpers it already has.
- A changed file is carried whole in `diff.json` (`content-model.md:252-258`),
  and plan 3 extracts every file as one whole-file hunk. So the build can
  check an anchor in any changed file, the plan included.
- The example in `implement-plan`'s `SKILL.md` can be parsed by explore-pr's
  own tests. That pins the format at both ends.
- On #258, the three reading passes cost $106 for 2,756 production lines
  (about $38.50 per 1,000), over 178 turns
  (`/private/tmp/claude-501/s/585452356443/scratchpad/explore-pr-costs.md`,
  run 258-1).

## Interfaces this plan defines

### 1. The decision log, in the plan

The log is the last section of the plan file, under a heading that is
exactly `## Decision Log`. The section ends at the next `## ` heading or the
end of the file. Only a heading outside fenced code blocks counts, and when
there are several, the last one is the log. That way a plan that quotes the
format in an example, as this one does, is never mistaken for one that
keeps a log. It opens with a fixed sentence, then holds one entry per
`### D<n>: <decision>` heading:

```markdown
## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Cache tokens for the life of the process

- **Decided in**: plan
- **Status**: superseded by D2
- **Alternatives**: fetch a token for every request
- **Why**: the identity service limits token requests per minute.
- **Cost**: a revoked token stays usable until the process restarts.
- **Enforced at**: `src/auth/token_cache.rs` — `pub struct TokenCache {`
- **Pinned by**: `tests/token_cache.rs::a_cached_token_is_reused`

### D2: Refresh a cached token five minutes before it expires

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D1
- **Alternatives**:
  - cache for the life of the process, as the plan chose
  - refresh on the first 401
- **Why**: workers outlive a token's one-hour life; a refresh on 401 would
  retry a request that may not be idempotent.
- **Cost**: one extra token request an hour per worker.
- **Enforced at**:
  - `src/auth/token_cache.rs` — `fn is_fresh(&self, now: Instant) -> bool`
  - `src/auth/client.rs` — `let token = self.cache.fresh_or_fetch(`
- **Pinned by**: `tests/token_cache.rs::a_token_near_expiry_is_refetched`
```

**Fields:**

- **Required:** Decided in (`plan` or `implementation`); Status (`active` or
  `superseded by D<m>`); Why; Enforced at.
- **Optional:** Alternatives, Cost, Pinned by and Supersedes.

**Format rules:**

- A field holding several values lists them as nested bullets. A wrapped
  value continues on lines indented by two spaces.
- `Enforced at` pairs a path with an anchor in code spans, joined by ` — `.
  ` -- ` is also read. An anchor that holds a backtick uses a double-backtick
  span.
- `Pinned by` names tests as `path::name`, or `none`.

**"No log" and "empty log" are different:**

- **No log**: a plan without the heading. No log was kept, so explore-pr
  falls back to reconstruction.
- **Empty log**: the heading with no entries. `implement-plan` kept a log and
  recorded nothing beyond the plan, so every decision a pass finds is *not in
  the log*.

### 2. Commit trailer

Each concept commit ends with a trailer after a blank line:

```text
Decisions: D2, D5
```

- A per-phase commit, made without consent to commit by concept, names every
  decision logged in that phase.
- A fix-up commit names the decision it revises.
- A commit that enforces no logged decision has no trailer.

explore-pr does not parse the trailer in this plan. It is there for humans
and for a later "By commit" chip.

### 3. `data/decision-log.json` (written by `scripts/decision_log.py`)

```jsonc
{
  "plan": "meta/plans/2026-12-10-PP-950-example.md",
  "inPullRequest": true,
  "entries": [{
    "id": "D2",
    "decision": "Refresh a cached token five minutes before it expires",
    "decidedIn": "implementation",
    "status": "active",
    "supersededBy": null,
    "supersedes": ["D1"],
    "alternatives": ["cache for the life of the process, as the plan chose", "refresh on the first 401"],
    "why": "workers outlive a token's one-hour life; …",
    "cost": "one extra token request an hour per worker.",
    "enforcedAt": [
      { "file": "src/auth/token_cache.rs", "anchor": "fn is_fresh(&self, now: Instant) -> bool" },
      { "file": "src/auth/client.rs", "anchor": "let token = self.cache.fresh_or_fetch(" }
    ],
    "pinnedBy": ["tests/token_cache.rs::a_token_near_expiry_is_refetched"],
    "span": { "file": "meta/plans/2026-12-10-PP-950-example.md", "side": "new",
              "start": 2471, "end": 2489,
              "anchor": "### D2: Refresh a cached token five minutes before it expires" }
  }],
  "problems": ["D4: no Enforced at"]
}
```

- **When the file exists:**
  - With no `## Decision Log` the script writes nothing and removes a stale
    file from an earlier run.
  - An empty log is `"entries": []`.
- **What `span` is:**
  - It uses plan 3's span shape (`{file, side?, start?, end?, anchor?}`).
    `start` is the entry's heading line, `end` its last non-blank line, both
    at head, and `anchor` is the heading line.
  - Plan 3's `decision-log` claim covers these lines for a decision whose
    `logged` names the entry.
- **`inPullRequest`** is true when the PR changes the plan, so the plan's
  lines can be checked and claimed.

### 4. Decision fields (chapter and `design.json` decisions)

```jsonc
"logged": "D2",
"logCheck": "holds|drifted|not-enforced|not-found",
"logNote": "md, ≤ 2 sentences: what the code shows at the anchors, unless it holds"
```

### 5. Readiness gate `decision-log`

- **With a log**, the gate's items are the deck's decisions:
  - `not-enforced` or `not-found` is not met;
  - `drifted`, or *not in the log*, needs the reviewer until the decision has
    their verdict;
  - `holds` is met.
- **Without a log**, the gate is shown with the new state `absent`, chip
  *no decision log*, and detail "No decision log: the reasons were
  reconstructed from the code". It is never `not-met`.

### Assumed from sibling plans

- **Plan 3, passages.** Decisions attach to passages through `carries`, and
  `carriedBy` may name passage ids. Plan 4 keys every check on decisions, not
  stops or passages.
- **Plan 3, the `decision-log` claim kind.** Plan 3 owns its mechanics. It
  reads `model["decisionLog"]["entries"][].span` and each decision's
  `logged`, both introduced in phase 2 here. On the plan file, lines up to
  the plan's review are `reviewed-record`, and log entries a decision adopts
  are `decision-log`. Everything else is `toRead`.
- **Plan 1a.** `scripts/profile_review.js` and
  `evals/baselines/pr-250/profile.{md,json}` supply the pace baseline for the
  pilot. Its phase 5's `scripts/build_cost.py` and
  `evals/baselines/build-cost/baseline.json` supply the pass-cost
  measurement and baseline.

## What We're NOT Doing

- **No new document type, path or config key.** No corpus, config, migration,
  visualiser or golden changes. The log lives in the plan.
- **No change to `templates/plan.md`, `create-plan`, `review-plan`,
  `validate-plan` or `stress-test-plan`.** The log's intro sentence ("Not a
  phase") tells any reader what the section is.
- **No reconstructed log.** explore-pr writes no log for a PR without one; it
  reconstructs reasons into the deck only, as today.
- **No history rewriting** in any form: no amend, squash, autosquash or
  rebase.
- **No parsing of the commit trailer and no "By commit" chips.** That is
  deferred until plan 3 settles the reading views.
- **No change to `describe-pr`, `raise-pr` or `review-pr`.**
- **No claim mechanics.** The `decision-log` claim is plan 3's. This plan
  supplies the spans and the `logged` link, and checks that the spans are
  current.
- **No cheaper-model trial.** That is plan 1b or 6's concern.

## Implementation Approach

Test-driven throughout. Each phase lists its failing tests first, then the
changes that turn them green. Phases land independently and in order.

1. **Phase 1, `implement-plan`.** The pilot can start as soon as phase 1 is
   in a plugin build the implementing session uses.
2. **Phases 2 and 3, explore-pr.** They can land while the pilot PR is being
   implemented. Both must land before its deck is built.
3. **Phase 4, the pilot.** It is a run and a measurement, not code.

Since explore-pr is project-local, it runs from the workspace; phases 2 and 3
need no release. `implement-plan` is a plugin skill loaded from the installed
plugin cache, so phase 1 reaches the pilot either through a prerelease build
or by starting the implementing session with the workspace as its plugin
directory.

### Sections each phase changes (for ordering landings with sibling plans)

| File | Phase | Sections | Shared with |
|---|---|---|---|
| `skills/planning/implement-plan/SKILL.md` | 1 | "Getting Started", "Verification Approach" and "Resuming Work" bullets; new "Decision Log" and "Committing by Concept" sections | none |
| `tests/unit/tasks/test_implement_plan_skill_structure.py` | 1 | new | none |
| `CHANGELOG.md` | 1 | `## [Unreleased]` | every plan that ships plugin changes |
| `.claude/skills/explore-pr/scripts/decision_log.py` | 2 | new | none |
| `.claude/skills/explore-pr/tests/test_decision_log.py` | 2 | new | none |
| `.claude/skills/explore-pr/SKILL.md` | 2 | step 2 "Context" bullet; step 4 command block and the paragraph after it (net zero lines) | 1a edits steps 8 and 10; plan 3 edits steps 5 and 6; all under the 360-line cap |
| `.claude/skills/explore-pr/reference/content-model.md` | 2 | workspace tree (one line); "Where the why comes from" (one sentence); `chapter-<id>.json` `decisions` schema (three fields); new section "The decision log" after "Anchors" | plan 3 rewrites "What a stop says" and the `stops` schema in the same jsonc block: whichever lands second rebases |
| `.claude/skills/explore-pr/reference/reading-pass-brief.md` | 2 | the paragraph at `:60-64`; "Sources" (`:73-84`); "Prior findings in your area" gains a log-entries line | plan 3's phase 6 rewrites the briefs: land this first, so the rewrite carries it |
| `.claude/skills/explore-pr/reference/design-pass-brief.md` | 2 | "Sources" (`:23-28`); step 3 of "Work out" (`:44-47`) | plan 3's phase 6, as above |
| `.claude/skills/explore-pr/scripts/build.py` | 2 | `assemble()` gains `"decisionLog"`; `TEXT_FIELDS` gains `logged`, `logCheck`, `logNote`; `VOCABULARY` gains `("decisions", "logCheck")` | 1a edits `assemble` (layers) and adds `PATH_READS`; plan 3 adds passage fields and vocabularies: adjacent insertions only |
| `.claude/skills/explore-pr/scripts/build.py` | 3 | new `decision_log_warnings` and its helpers; one call in `check()` | plan 3 adds placement and claim checks to `check()`; `readiness_warnings`, `evidence_warnings` and `unknown_carriers` are **not** touched |
| `.claude/skills/explore-pr/assets/catalogue.js` | 3 | `of()`: decisions gain `log` | plan 2 may change the tests catalogue |
| `.claude/skills/explore-pr/assets/readiness.js` | 3 | new `decisionLogGate`; one entry in `gates()` | plan 3 may change the `chapters` gate |
| `.claude/skills/explore-pr/assets/page.html` | 3 | `decisionCard`; `vDecisions` filter; `filters.decisions` initial state (`:1719`); `GATE_CHIP` (`:1741`) | none: 1a edits `vOverview`, `renderMeters`, `vNotes` and Activity; plan 3 edits `vChapter` and `filePane` |
| `.claude/skills/explore-pr/reference/page.md` | 2, 3 | bundled-files row for `scripts/decision_log.py`; Decisions and Readiness rows | 1a adds bundled-files rows |
| `.claude/skills/explore-pr/evals/evals.json` | 2 | two new evals | others append too: take the next free ids at landing |
| `.claude/skills/explore-pr/tests/*` | 2, 3 | `test_documents.py`, `test_build.py`, `test_design.py`, `readiness.test.js`, `catalogue.test.js` | 1a adds to `PAGE_MODEL_SUITES` |

---

## Phase 1: implement-plan keeps the log in the plan and commits each concept at green

### Overview

Teach the shipped `implement-plan` skill to:

- append a `## Decision Log` to the plan when implementation starts;
- log each decision it enforces, as it enforces it;
- keep the log append-only and its anchors current;
- ask once for consent to commit by concept;
- commit each concept at green with a `Decisions:` trailer;
- never rewrite history.

### Failing tests first

**File**: `tests/unit/tasks/test_implement_plan_skill_structure.py` (new)

A pure content scan, in the style of
`tests/unit/tasks/test_sync_work_items_skill_structure.py`. It pins the
behaviour the prose must ask for, not its wording, except for the format
tokens explore-pr parses.

```python
"""The implement-plan skill's decision log and commit contract.

A pure content scan. The log is read by people and parsed by review tooling,
so its heading, entry shape and field labels are fixed, and the skill must
keep it truthful: append-only, superseded rather than edited, its anchors
checked. Commits follow the concepts of the change and never rewrite what
was committed.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL = REPO_ROOT / "skills/planning/implement-plan/SKILL.md"
LOG_HEADING = "## Decision Log"
FIELD_LABELS = (
    "Decided in",
    "Status",
    "Alternatives",
    "Why",
    "Cost",
    "Enforced at",
    "Pinned by",
    "Supersedes",
)
FENCE = re.compile(r"^ *```(\w*)\n(.*?)^ *```", re.MULTILINE | re.DOTALL)


def _skill() -> str:
    return SKILL.read_text(encoding="utf-8")


def _fenced(language: str) -> list[str]:
    return [
        body for tag, body in FENCE.findall(_skill()) if tag == language
    ]


def _example_log() -> str:
    logs = [body for body in _fenced("markdown") if LOG_HEADING in body]
    assert len(logs) == 1, "one fenced example of the log"
    return logs[0]


def _section(heading: str) -> str:
    skill = _skill()
    start = skill.index(f"\n{heading}\n")
    end = skill.find("\n## ", start + 1)
    return skill[start : end if end != -1 else len(skill)]


def test_the_log_is_the_last_section_of_the_plan_it_implements():
    log = _section("## Decision Log")
    assert LOG_HEADING in log
    assert re.search(r"last section of the plan", log)


def test_the_log_is_started_before_the_first_change_even_if_empty():
    log = _section("## Decision Log")
    assert re.search(r"before the first change", log)
    assert re.search(r"no entries", log)
    assert re.search(r"without it", log)


def test_the_example_entry_carries_every_field_label():
    example = _example_log()
    assert re.search(r"^### D1: ", example, re.MULTILINE)
    for label in FIELD_LABELS:
        assert f"- **{label}**:" in example, label


def test_the_example_shows_a_superseded_entry_and_its_successor():
    example = _example_log()
    assert "**Status**: superseded by D2" in example
    assert "**Supersedes**: D1" in example


def test_the_example_opens_with_the_sentence_that_says_it_is_not_a_phase():
    assert "Not a phase." in _example_log()


def test_entries_are_append_only_and_changed_by_superseding():
    log = _section("## Decision Log")
    assert "append-only" in log
    assert re.search(r"never edit", log, re.IGNORECASE)
    assert "superseded by D" in log


def test_enforced_at_names_an_anchor_on_exactly_one_line_without_line_numbers():
    log = _section("## Decision Log")
    assert re.search(r"no other line of the file", log)
    assert re.search(r"[Nn]o line numbers", log)


def test_each_phase_ends_by_checking_every_active_anchor():
    verification = _section("## Verification Approach")
    assert "Enforced at" in verification
    assert re.search(r"exactly one line", verification)


def test_resuming_continues_the_logs_numbering():
    assert re.search(r"highest", _section("## Resuming Work"))


def test_the_log_holds_no_checkboxes():
    assert "- [ ]" not in _example_log()
    assert "- [x]" not in _example_log()
    assert re.search(r"[Nn]o checkboxes", _section("## Decision Log"))


def test_consent_to_commit_by_concept_is_asked_once_with_a_per_phase_fallback():
    committing = _section("## Committing by Concept")
    assert "AskUserQuestion" in committing
    assert re.search(r"\bonce\b", committing)
    assert re.search(r"once per phase", committing)


def test_a_concept_is_committed_only_when_green():
    committing = _section("## Committing by Concept")
    assert "green" in committing
    assert re.search(r"never on red", committing)


def test_each_commit_names_its_decisions_in_a_trailer():
    trailers = [body for body in _fenced("text") if "Decisions: D" in body]
    assert trailers
    assert re.search(r"trailer", _section("## Committing by Concept"))


def test_history_is_never_rewritten_and_fixes_are_new_commits():
    committing = _section("## Committing by Concept")
    assert re.search(r"[Nn]ever rewrite history", committing)
    for verb in ("amend", "squash", "rebase"):
        assert verb in committing, verb
    assert re.search(r"new commit", committing)


def test_commits_follow_the_commit_skills_conventions():
    committing = _section("## Committing by Concept")
    assert re.search(r"by name", committing)
    assert re.search(r"co-author", committing, re.IGNORECASE)
```

Run red with `mise run test:unit:tasks --filter implement_plan`.

### Changes Required

#### 1. The skill

**File**: `skills/planning/implement-plan/SKILL.md`

**"Getting Started"**: add after "Read the plan completely…":

```markdown
- If the plan does not end with its own `## Decision Log` section (a
  heading inside a fenced example does not count), append one now, before
  the first change (see Decision Log)
```

**"Verification Approach"**: add before "Fix any issues before proceeding":

```markdown
- Check every active Decision Log entry: each `Enforced at` anchor must
  appear on exactly one line of its file. Where code only moved, update the
  pointer; where the decision changed, add a superseding entry
```

**"Resuming Work"**: add:

```markdown
- Continue the Decision Log from its highest entry number
```

**New section "## Decision Log"**, after "Verification Approach":

````markdown
## Decision Log

Record, as you go, every choice a reasonable engineer could have made
differently. The log is how a reviewer, and whoever maintains the code next,
learns why it is shaped this way, and review tooling checks it against the
code, so keep it true.

- **Where**: a `## Decision Log` section, the last section of the plan. Add
  it, opening with the sentence in the example below, before the first
  change, even if no entry follows yet. A plan with the section and no
  entries says nothing was decided beyond the plan; a plan without it says
  no log was kept.
- **What**: one entry for each decision the code now enforces, whether the
  plan made it (`Decided in: plan`) or you made it while implementing
  (`Decided in: implementation`). Log a plan's decision when the code that
  enforces it lands, not before.
- **When**: in the same change as the code that enforces it, so the entry is
  committed with that code.
- **Append-only**: never edit an entry's decision, alternatives, why or
  cost. When a later phase changes or reverses a decision, add a new entry
  with `Supersedes: D<n>`, and change only the old entry's status to
  `superseded by D<m>`. `Enforced at` and `Pinned by` may follow code that
  moved.
- **Anchors**: `Enforced at` names each file that enforces the decision,
  and an anchor in it: a piece of one line, copied from the file and never
  retyped, that no other line of the file contains. Prefer a signature, a
  declaration or the guard itself. No line numbers: they go stale.
- **No checkboxes** in the log: resuming relies on the plan's checkmarks.

Number entries `D1`, `D2`, … in the order you log them. Several values go
in nested bullets. Use exactly this shape:

```markdown
## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Cache tokens for the life of the process

- **Decided in**: plan
- **Status**: superseded by D2
- **Alternatives**: fetch a token for every request
- **Why**: the identity service limits token requests per minute.
- **Cost**: a revoked token stays usable until the process restarts.
- **Enforced at**: `src/auth/token_cache.rs` — `pub struct TokenCache {`
- **Pinned by**: `tests/token_cache.rs::a_cached_token_is_reused`

### D2: Refresh a cached token five minutes before it expires

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D1
- **Alternatives**:
  - cache for the life of the process, as the plan chose
  - refresh on the first 401
- **Why**: workers outlive a token's one-hour life; a refresh on 401 would
  retry a request that may not be idempotent.
- **Cost**: one extra token request an hour per worker.
- **Enforced at**:
  - `src/auth/token_cache.rs` — `fn is_fresh(&self, now: Instant) -> bool`
  - `src/auth/client.rs` — `let token = self.cache.fresh_or_fetch(`
- **Pinned by**: `tests/token_cache.rs::a_token_near_expiry_is_refetched`
```
````

**New section "## Committing by Concept"**, after "Decision Log":

````markdown
## Committing by Concept

Commit so the history reads as the change's concepts, in order, each one
green: a reviewer can then read the change commit by commit.

- **Ask once**, before the first change, with AskUserQuestion: commit each
  concept as its tests go green, or commit once per phase. Without a yes to
  the first, commit once per phase.
- **A concept** is one behaviour: the failing test that demands it, the
  code that makes it pass, and the Decision Log entries that code enforces.
  Commit it once it is green and its checks pass, never on red: a failing
  test is never committed on its own. A refactor that stands apart from the
  behaviour is its own commit, made when green.
- **Messages and staging** follow the commit skill: imperative mood, why
  over what, files added by name and never all at once, and no co-author or
  generated-by lines.
- **Name the decisions** a commit enforces or revises in a trailer, after a
  blank line:

  ```text
  Decisions: D2, D5
  ```

  A per-phase commit names every decision logged in that phase.
- **Never rewrite history**: no amend, squash or rebase of a commit already
  made. A fix to an earlier concept is a new commit; its message names the
  concept it fixes, and its trailer the decision it revises.
````

The section uses the session's VCS commands, as the commit skill does. Its
fenced `text` block is not a shell block, so
`tasks.shared.skill_parsing.fenced_block_commands` and
`test_skill_cli_refs.py` see nothing to resolve.

#### 2. Changelog

**File**: `CHANGELOG.md`

Under `## [Unreleased]`, in an `### Added` subsection (create it if
missing):

```markdown
- **implement-plan keeps a decision log and commits by concept.** It appends
  a `## Decision Log` to the plan it implements, with an entry for every
  choice a reasonable engineer could have made differently: the
  alternatives, why, what it costs and an anchor where the code enforces it.
  Entries are append-only; a changed decision supersedes the old entry. With
  your consent, asked once, it commits each concept as its tests go green,
  naming the decisions in a `Decisions:` trailer, and otherwise once per
  phase. It never amends, squashes or rebases.
```

### Success Criteria

#### Automated Verification

- [x] The new tests fail before the skill changes and pass after:
  `mise run test:unit:tasks --filter implement_plan`
- [x] The whole build-system lane passes: `mise run test:unit:tasks`. This
  includes `test_skill_frontmatter_validation.py`, which still finds
  implement-plan's frontmatter-validation step, and `test_skill_cli_refs.py`.
- [x] `mise run check` exits 0
- [ ] `mise run` exits 0 — not run here: the coordinator runs the full
  default task once per plan.

#### Manual Verification

- [x] Run `implement-plan` from a session with the workspace as its plugin
  directory on a two-phase scratch plan:
  - it asks once about committing;
  - it appends the log before the first change;
  - it commits each concept at green with a trailer;
  - at the end of each phase it checks every anchor with a one-line search.
- [x] Reverse a decision in phase 2 of that scratch plan. The old entry
  changes only its status; the new entry carries `Supersedes`; no commit is
  amended.
- [x] `accelerator corpus frontmatter validate --file <scratch plan>` still
  passes with the log appended.

### Implementation notes

- **The skill text is the plan's, verbatim.** The "Decision Log" and
  "Committing by Concept" sections sit between "Verification Approach" and
  "If You Get Stuck".
- **Deviation: the tests read prose with whitespace collapsed.** As written,
  the plan's own prose failed two of its tests: "before the first change"
  and "no entries" wrap across lines, and the bold label is
  "Append-only". `_section` now collapses whitespace (`_unwrapped`), and
  the append-only check ignores case. Rewrapping the prose instead would
  break again on the next rewrap.
- **The CHANGELOG entry** goes at the end of `## [Unreleased]` → `### Added`,
  after the research-topic `report` entry. Sibling plans that append there
  will conflict only textually.
- **Manual run.** The run was headless (`claude -p --plugin-dir
  <workspace>`) on a two-phase slug plan whose phase 2 reverses phase 1's
  separator. It used scoped `--allowedTools`; the auto-mode classifier
  refused `bypassPermissions`.
  - AskUserQuestion cannot be answered headless, so the prompt had the
    agent write each question to `QUESTIONS.md` and assume "commit each
    concept". It asked about committing once, before the first change.
  - It appended the log before the first test edit.
  - It made five green concept commits, each with a `Decisions:` trailer.
  - It ended each phase with `grep -cF` over every active anchor.
  - D4 and D5 changed only their `Status` when D6 and D7 superseded them.
  - The op log shows only `commit` and snapshot operations.
  - Frontmatter validation passed.
  - Two runs cost $2.70 in all. The first could not commit, because the
    rtk hook prefixes commands with `rtk` and the allow rules missed them.
- **For phase 2:** in the run, a log entry's anchor was a comment line
  (`# Marks tests as a package…` in an `__init__.py`). The anchor rule
  allows that, so `decision_log.py` must not assume an anchor is code.
- **Lint version gap:** `uvx ruff check .claude/skills/explore-pr` uses
  ruff 0.17.6 and reports 44 pre-existing findings (CPY001, ISC004,
  PLR0917) in files this phase does not touch. The repository's pinned
  ruff 0.15.16 (`uv run ruff check`) reports none.

---

## Phase 2: explore-pr reads the log

### Overview

1. Parse the log into `data/decision-log.json`.
2. Extend the contract with `logged`, `logCheck` and `logNote`.
3. Tell the orchestrator and both passes to verify entries rather than
   reconstruct them, and to read the log instead of the whole plan.
4. Load the log into the page model, so plan 3's claim and phase 3's checks
   have it.

A PR without a log changes nothing.

### Failing tests first

#### 1. `tests/test_decision_log.py` (new)

Uses the `script` fixture from `tests/conftest.py`.

- **A plan without a log:**
  - `test_a_plan_without_a_decision_log_writes_nothing`: exit 0, prints "no
    decision log", writes no `data/decision-log.json`.
  - `test_a_stale_log_file_is_removed_when_the_plan_no_longer_keeps_one`
- **An empty log:**
  `test_a_log_heading_with_no_entries_is_an_empty_log_not_a_missing_one`
  gives `entries == []`.
- **Reading entries:**
  - `test_each_field_of_an_entry_is_read`: `decidedIn`, `status`, `why`,
    `cost`, one `enforcedAt` location, one `pinnedBy`.
  - `test_a_field_of_several_values_is_read_from_its_nested_bullets`:
    `alternatives` and `enforcedAt` with two each.
  - `test_a_wrapped_value_continues_on_its_indented_lines`
  - `test_a_superseded_entry_names_its_successor`: `status == "superseded"`,
    `supersededBy == "D2"`; the successor has `supersedes == ["D1"]`.
  - `test_pinned_by_none_is_an_empty_list`
  - `test_an_anchor_holding_a_backtick_is_read_from_a_double_backtick_span`
  - `test_a_double_hyphen_separates_a_path_from_its_anchor_too`
- **Spans:**
  - `test_an_entry_spans_its_heading_to_its_last_non_blank_line`: 1-based
    head line numbers; the anchor is the heading line.
  - `test_the_log_ends_at_the_next_second_level_heading`: an entry-like
    heading after a later `## ` section is not read.
  - `test_a_log_heading_inside_a_fenced_block_is_not_the_log`: a plan that
    quotes the format in a fenced example, as this plan does, and keeps no
    log of its own has no log.
  - `test_the_last_log_heading_outside_fences_is_the_log`: a plan that
    quotes the format and then ends with its own log yields only its own
    entries.
- **Which copy is read:**
  `test_the_head_copy_is_read_when_the_pull_request_changes_the_plan`:
  `inPullRequest` is true, and the working-tree copy is ignored. Without a
  head copy, it is false.
- **Problems:** `test_problems_are_listed_and_the_entry_is_kept` covers a
  missing `Enforced at`, `Decided in: meeting`, `superseded by D9` naming no
  entry, and a duplicate `D3`.
- **Errors:** `test_an_unreadable_plan_exits_2_naming_it`
- **The format pinned at both ends:**
  `test_implement_plans_own_example_is_read_without_problems` extracts the
  fenced `markdown` block holding `## Decision Log` from
  `skills/planning/implement-plan/SKILL.md` (repository root is
  `Path(__file__).resolve().parents[4]`), parses it, and asserts two entries,
  D1 superseded by D2, and `problems == []`.

#### 2. `tests/test_build.py`

- `test_the_decision_log_reaches_the_page_model_when_the_plan_keeps_one`:
  `assemble` puts `data/decision-log.json` in `model["decisionLog"]`.
- `test_a_workspace_without_a_decision_log_has_none_and_no_warning`:
  `model["decisionLog"] is None`, and no warning or note mentions "decision
  log".
- `test_a_decisions_log_check_is_one_of_its_four_words`: `logCheck: "maybe"`
  is a vocabulary warning.
- `test_logged_must_be_text`: `logged: 3` is reported and ignored.

#### 3. `tests/test_documents.py`

- `test_the_context_step_names_the_decision_log`: `"Decision Log"` is in
  `step(2)`.
- `test_the_extract_step_reads_the_decision_log`:
  `"scripts/decision_log.py"` is in `step(4)`.
- The existing `test_the_skill_stays_short_enough_to_load_whole` guards the
  360-line cap.
- The existing `test_every_bundled_file_a_document_names_exists` guards the
  script's path.

#### 4. `evals/evals.json`

Two new evals, with the next free ids at landing:

- **A PR whose plan ends with a `## Decision Log`:**
  - runs `decision_log.py`;
  - briefs each pass with the log and its entries rather than the whole
    plan;
  - decisions carry `logged` and `logCheck`;
  - raises no `question` about a logged reason.
- **A PR whose plan has no log:**
  - writes no `data/decision-log.json`;
  - briefs the passes as today;
  - the report does not call the absence a problem.

### Changes Required

#### 1. The parser

**File**: `.claude/skills/explore-pr/scripts/decision_log.py` (new)

```python
"""Read the decision log implement-plan keeps at the end of a plan.

Usage: decision_log.py PLAN_PATH WORKSPACE

PLAN_PATH is the plan's repository path. Its head copy under WORKSPACE/head/
is read when the pull request changes the plan, and the working tree's copy
otherwise. WORKSPACE/data/decision-log.json is written only when the plan
has a `## Decision Log` section: a plan without one is the normal case, and
any earlier file is removed.
"""

import json
import re
import sys
from pathlib import Path

LOG_HEADING = "## Decision Log"
FENCE = re.compile(r"^ *(```|~~~)")
NEXT_SECTION = re.compile(r"^## ")
ENTRY_HEADING = re.compile(r"^### (D\d+): (.+?)\s*$")
FIELD = re.compile(r"^- \*\*([A-Za-z ]+)\*\*:\s*(.*?)\s*$")
NESTED_VALUE = re.compile(r"^ {2,}- (.+?)\s*$")
CONTINUATION = re.compile(r"^ {2,}(\S.*?)\s*$")
CODE_SPAN = re.compile(r"^(`+) ?(.*?) ?\1$")
LOCATION_JOIN = re.compile(r"\s+(?:—|--)\s+")
SUPERSEDED = re.compile(r"^superseded by (D\d+)$")
DECIDED_IN = ("plan", "implementation")
REQUIRED = ("Decided in", "Status", "Why", "Enforced at")
NONE = "none"


def plan_text(plan: str, workspace: Path) -> tuple[str, bool]:
    head = workspace / "head" / plan
    if head.is_file():
        return head.read_text(encoding="utf-8"), True
    return Path(plan).read_text(encoding="utf-8"), False


def outside_fences(lines: list[str]) -> list[int]:
    fenced = False
    indices = []
    for index, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            indices.append(index)
    return indices


def log_lines(lines: list[str]) -> range | None:
    prose = outside_fences(lines)
    headings = [i for i in prose if lines[i].rstrip() == LOG_HEADING]
    if not headings:
        return None
    start = headings[-1] + 1
    end = next(
        (i for i in prose if i >= start and NEXT_SECTION.match(lines[i])),
        len(lines),
    )
    return range(start, end)


def unquoted(text: str) -> str:
    span = CODE_SPAN.match(text.strip())
    return span[2] if span else text.strip()


def location(text: str) -> dict | None:
    parts = LOCATION_JOIN.split(text, maxsplit=1)
    if len(parts) != 2:
        return None
    path, anchor = parts
    return {"file": unquoted(path), "anchor": unquoted(anchor)}
```

`location` returns `None` for a value with no anchor, and the entry reports
it as a problem.

The rest of the parser:

- `entry_blocks(lines, section)` yields `(id, decision, first_index,
  block_lines)` for each `ENTRY_HEADING`.
- `fields(block_lines)` folds `FIELD` lines, `NESTED_VALUE` items and
  `CONTINUATION` text into `{label: [values]}`.
- `entry(plan, id, decision, first_index, block_lines)` builds one JSON
  entry, including the `span`, and returns its problems. Its `end` is the
  last non-blank line of the block.
- `decision_log(plan, text, in_pull_request)` returns the document or
  `None`, and adds cross-entry problems: duplicate ids, and a `supersededBy`
  or `supersedes` naming no entry.
- `main(argv)` checks for two arguments (usage and exit 2), reads the plan
  (exit 2 naming it when unreadable), then either removes a stale file and
  prints `"{plan}: no decision log; the passes reconstruct the reasons"`, or
  writes `data/decision-log.json` and prints
  `"{plan}: {n} entries, {a} active"` and `note: {problem}` lines.

Every function is under the ruff complexity limits the skill's `ruff.toml`
extends.

#### 2. The orchestrator

**File**: `.claude/skills/explore-pr/SKILL.md` (net zero lines)

Step 2, the "Context" bullet (four lines, kept at four):

```markdown
- **Context**: the work item, plan, research and ADRs the description or
  branch name points to (`{work directory}`, `{plans directory}`). A plan's
  accepted risks, criterion map and `## Decision Log` feed the overview,
  Tests and the passes; a plan without the log is the normal case.
```

Step 4, the command block, gains one line after the `criteria_map.py` line:

```bash
python3 {skill dir}/scripts/decision_log.py {plan file} {workspace}
```

The paragraph after the block tightens from seven lines to six:

```markdown
The trees come from the merge base and head, so the diff matches GitHub's.
The commit export makes a few API calls per commit: skip both commit
commands at quick depth, and at standard depth for a pull request of more
than about 50 commits. Skip the review, criteria and log commands when there
is no review, criterion map or plan; the criteria map resolves tests in the
head tree, so a test the PR does not touch stays unresolved.
```

Assigning entries to passes needs no new step: the reading-pass brief's new
placeholder tells the orchestrator how to fill it.

#### 3. The contract

**File**: `.claude/skills/explore-pr/reference/content-model.md`

**Workspace tree**: add after `data/commits.json`:

```text
  data/decision-log.json  the plan's decision log, when it keeps one (scripts/decision_log.py)
```

**"Where the why comes from"**: prepend one sentence, so it opens:

```markdown
**Where the why comes from.** The plan's decision log first, when it keeps
one ("The decision log"); then the PR description, commit messages, …
```

**`chapter-<id>.json`**: in the `decisions` object, after `"carriedBy"`:

```jsonc
    "logged": "D3",                           // optional: the decision-log entry this verifies
    "logCheck": "holds|drifted|not-enforced|not-found",
                                              // with logged: what the code shows at the entry's anchors
    "logNote": "md, ≤ 2 sentences: what the code shows, unless it holds"
```

**New section `## The decision log`**, after "Anchors":

```markdown
## The decision log

A plan implemented by implement-plan ends with a `## Decision Log`: each
choice the implementer could have made differently, the alternatives, why,
what it costs, and anchors where the code enforces it.
`scripts/decision_log.py` reads it into `data/decision-log.json`. When the
PR's plan keeps one, the passes verify it rather than reconstruct the
reasons:

- every active entry is adopted by exactly one decision, which names it in
  `logged` and takes its `alternatives`, `rationale` and `consequences` from
  the entry, tightened but never contradicted. A superseded entry is
  history, and is never adopted;
- `logCheck` says what the code shows at the entry's anchors: `holds`;
  `drifted`, when it does something else there; `not-enforced`, when the
  anchor is there but nothing there enforces the choice; or `not-found`,
  when an anchor is not in its file at head. `logNote` says what was seen,
  for any but `holds`;
- a logged reason is sourced: never raise a `question` about it;
- a decision the code embodies that no entry records is declared without
  `logged`, and the page marks it *not in the log*.

A plan without the section is normal. No file is written, the reasons are
reconstructed as before, the build says nothing about it, and the Readiness
gate reads *no decision log*. A plan with the section and no entries is an
empty log, so every decision found is *not in the log*.

The build warns about an active entry no decision adopts, or two adopt; a
`logged` that names no entry or a superseded one; a logged decision without
`logCheck`; a `logCheck` the anchors contradict (`not-found` while an anchor
is in its file, or anything else while none is); a `logged` in a PR with no
log; and an entry whose lines in the plan moved since it was read (run the
script again). It notes problems in the log itself, decisions not in the
log, and an anchor in a file the PR does not change (*unverified*). A
verdict on a logged decision also reads its entry's lines in the plan.
```

The section names no warning that phase 3 has not added yet. If phase 3
lands later, ship the last paragraph with phase 3.

#### 4. The briefs

**File**: `.claude/skills/explore-pr/reference/reading-pass-brief.md`

Replace the last two sentences of the paragraph at `:60-64` ("Take each why
from a source … rather than inferring a reason.") with:

```markdown
it from the lines shown? Then delete it. When the PR has a decision log,
verify its entries rather than reconstruct their reasons (contract, "The
decision log"). Take every other why from a source (the PR description,
commit messages, ADRs, the plan, prior findings, the base copy), and where
none gives one, ask it as a `question` in `observations` rather than
inferring a reason.
```

In "Sources", replace the "Context" item with:

```markdown
- Context: {PR description path, work item, ADRs, and either the decision
  log `{workspace}/data/decision-log.json` or, when the plan keeps none, the
  plan}. With a log, read a section of the plan only when the log and the
  description leave a question.
```

After "**Prior findings in your area**", add:

```markdown
**Decision-log entries in your area**: {the active entries whose `Enforced
at` names a file of this pass, by id and decision; "none: the plan keeps no
log" when there is none}. Adopt each as one of your chapter's decisions,
with `logged` and `logCheck`, and name any decision you declare without
`logged` in your final message.
```

**File**: `.claude/skills/explore-pr/reference/design-pass-brief.md`

In "Sources", replace "the plan and work item" with "the work item, and the
decision log `{workspace}/data/decision-log.json` when the plan keeps one
(otherwise the plan)".

Replace step 3 with:

```markdown
3. **The decisions that shaped it**: the choices a reasonable engineer could
   have made differently. For each, the alternatives, why this one, what it
   costs, and whether an ADR records it. Assess each as sound, questionable
   or unsound, and say why in a sentence. When the PR has a decision log,
   adopt every active entry no chapter adopted, as the chapters did
   (contract, "The decision log"), and never question a logged reason.
```

#### 5. The page model

**File**: `.claude/skills/explore-pr/scripts/build.py`

- `assemble()`: add
  `"decisionLog": read_content(workspace / "data/decision-log.json", dict, faults)`.
  `read_content` returns `None` for a missing file without recording a fault
  (`build.py:134-137`), so a PR without a log adds nothing.
- `TEXT_FIELDS`: add `"logged"`, `"logCheck"`, `"logNote"`.
- `VOCABULARY`: add
  `("decisions", "logCheck"): ("holds", "drifted", "not-enforced", "not-found")`.

`decisionLog` is data, not content: `sources()` does not include it, so its
own fields are not put through the content checks.

#### 6. Documents

**File**: `.claude/skills/explore-pr/reference/page.md`

Add a bundled-files row: `scripts/decision_log.py`, "The plan's decision
log, `data/decision-log.json`, when the plan keeps one: each entry, its
status, its anchors and its lines in the plan".

### Success Criteria

#### Automated Verification

- [x] The new and changed tests fail first, then pass:
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests/test_decision_log.py .claude/skills/explore-pr/tests/test_build.py .claude/skills/explore-pr/tests/test_documents.py`
- [x] The whole skill suite passes:
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`
  and `node --test .claude/skills/explore-pr/tests/*.test.js`
- [x] Formatting and lint pass: `uvx ruff format --check .claude/skills/explore-pr`
  and `uvx ruff check .claude/skills/explore-pr` — run as `uv run ruff`,
  the repository's pinned ruff (see phase 1's lint version gap)
- [x] `SKILL.md` is still 360 lines or fewer
  (`test_the_skill_stays_short_enough_to_load_whole`)
- [ ] `mise run` exits 0 — not run here: the coordinator runs the full
  default task once per plan. `mise run check` exits 0.

#### Manual Verification

- [x] On `.accelerator/tmp/explore-pr-258` (its plan has no log), running
  `decision_log.py` on the plan prints "no decision log" and writes nothing.
  Rebuilding gives the same warnings as before the change.
- [x] On a copy of that workspace whose head plan has a hand-written
  three-entry log appended, the script writes the expected
  `data/decision-log.json`, and each entry's `span` opens on its heading.

### Implementation notes

- **Deviation: fences are matched by length, as CommonMark does.** The
  sketched `FENCE` toggled on any line starting ```` ``` ````, so a
  four-backtick fence quoting a three-backtick one, as this plan does,
  flipped out of the fence and read the quoted `## Decision Log` as the
  log. A fence now closes only on a bare run of its own character at least
  as long as its opening. Pinned by
  `test_a_log_heading_inside_a_fenced_block_is_not_the_log`, whose example
  nests fences; run on this plan, the script finds no log.
- **An entry's block ends at the next heading of level 1–3**, not only the
  next `### D<n>:`, so a stray `### Notes` inside the log does not stretch
  the previous entry's span.
- **Field values:** single-valued fields (Decided in, Status, Why, Cost)
  join nested or wrapped values with a space; `Supersedes` takes every
  `D<n>` it names. An invalid `Status` is kept as written and noted, so
  only `"active"` counts as active. `main` returns its exit status (0, or 2
  for usage and an unreadable plan), and the summary line says "1 entry"
  for one.
- **Problem wording** (phase 3 relays these as notes): `D4: no Enforced
  at`; `D5: Decided in "meeting" is neither plan nor implementation`;
  `D6: names D9, which is not in the log`; `D3: 2 entries share this id`;
  `D2: Enforced at "…" names no anchor`.
- **Comment anchors** are read verbatim (`test_an_anchor_on_a_comment_line_is_read_as_written`);
  the parser never assumes an anchor is code.
- **Contract: phase 3's sentences held back.** "The decision log" in
  `content-model.md` ships without its last paragraph (the build's
  warnings and notes, and the verdict reading the entry's lines), and
  without "the Readiness gate reads *no decision log*" and "the page marks
  it". Phase 3 adds them with the checks, gate and chip they describe.
- **`build.py` edits are keyed on decisions only:** one `assemble()` entry
  after `"rechecks"`, three `TEXT_FIELDS` and one `VOCABULARY` entry after
  `("decisions", "assessment")`. `model["decisionLog"]` holds the file as
  written, `entries[].span` included, for plan 3's claim.
- **Evals** are ids 11 and 12.
- **Manual runs.** On the #258 copy the script printed "no decision log",
  wrote nothing, and the build's warnings matched the pre-change
  `build.py` exactly (0 warnings, the same 2 notes). On a copy with a
  three-entry log (one superseded, one with two anchors and ` -- `), the
  JSON matched by hand, each span opened on its heading and ended on its
  `Pinned by` line, and every anchor sat on one line of its head file.
- **Not run:** `test:unit:tasks`, since nothing under `skills/` or
  `tests/unit/tasks/` changed; the bare `mise run`, left to the
  coordinator.

---

## Phase 3: Build checks, the chip, the filter and the gate

### Overview

Make the log's verification visible and enforced:

- the build warns where the deck and the log disagree, and stays silent when
  there is no log;
- each decision card shows its log standing;
- the Decisions catalogue filters by it;
- Readiness gains a "Decision log" gate, which reads *no decision log* when
  there is none.

### Failing tests first

#### 1. `tests/test_decision_log_checks.py` (new)

Builds workspaces as `tests/test_design.py` does (its `workspace` helper,
with a `DIFF` holding `src/a.rs` and the plan file), and calls
`build.assemble` and `build.check`.

- **With no log:**
  - `test_a_pull_request_without_a_decision_log_builds_clean`: no
    `data/decision-log.json`, decisions without `logged`, and no warning or
    note mentions the log.
  - `test_logged_without_a_log_is_a_warning`
- **Adoption:**
  - `test_an_active_entry_no_decision_adopts_is_a_warning`
  - `test_a_superseded_entry_needs_no_decision`
  - `test_an_entry_two_decisions_adopt_is_a_warning`
  - `test_logged_naming_no_entry_is_a_warning`
  - `test_adopting_a_superseded_entry_is_a_warning_naming_its_successor`
  - `test_a_logged_decision_without_a_log_check_is_a_warning`
- **The log check against the anchors:**
  - `test_holds_while_the_anchor_is_gone_is_a_warning`: the anchor is not in
    the changed file's head lines.
  - `test_not_found_while_the_anchor_is_there_is_a_warning`
  - `test_not_found_when_every_anchor_is_gone_is_accepted`
  - `test_an_anchor_in_a_file_the_pull_request_does_not_change_is_noted_unverified`
- **Unlogged decisions:**
  - `test_decisions_not_in_the_log_are_noted_once_together`: one `Note`
    listing their ids, not one each.
  - `test_with_an_empty_log_every_decision_is_noted_as_not_in_it`
- **The log's own state:**
  - `test_problems_in_the_log_are_notes_not_warnings`
  - `test_an_entry_whose_lines_moved_since_it_was_read_is_a_warning`: the
    span's anchor is not on `span.start` in the plan's head lines.
  - `test_spans_are_not_checked_when_the_pull_request_does_not_change_the_plan`

#### 2. `tests/readiness.test.js`

- `decision log: without a log the gate reads no decision log and is never
  not met`: state `absent`, detail naming it, `outstanding` empty.
- `decision log: a logged decision not enforced or not found is not met`
- `decision log: a drifted or unlogged decision needs you until it has your
  verdict`
- `decision log: every logged decision holding is met`
- `decision log: with an empty log every decision is unlogged`
- Update `a gate whose content is absent is left out`: with `{}` content,
  the only gate is `decision-log` in state `absent`. Absence is shown, not
  hidden.

#### 3. `tests/catalogue.test.js`

- `decisions carry their log standing: holds, drifted, not-enforced,
  not-found, unchecked or unlogged`
- `without a log, decisions carry no standing`

#### 4. `tests/test_build.py`

- `test_a_built_page_draws_the_log_chip_and_the_absent_gate_state`: string
  checks on `assets/page.html` for `LOG_CHIP` and for the `absent` entry in
  `GATE_CHIP`, in the style of the existing page-shell tests in
  `tests/test_page_shell.py`.

### Changes Required

#### 1. Build checks

**File**: `.claude/skills/explore-pr/scripts/build.py`

```python
LOG_CHECK_WHEN_NOTHING_FOUND = "not-found"


def decisions_declared(model: dict) -> list[tuple[str, dict]]:
    return [
        (where, item)
        for where, kind, item in evidenced_items(model)
        if kind == "decision"
    ]


def anchors_found(location: dict, diff: dict) -> bool | None:
    entry = diff.get(location["file"])
    if entry is None:
        return None
    return bool(lines_holding(location["anchor"], side_lines(entry, "new")))


def logged_without_a_log(model: dict) -> list[str]:
    return [
        f"{where}: decision {item.get('id', '?')}: logged names "
        f"{item['logged']}, but the plan keeps no decision log"
        for where, item in decisions_declared(model)
        if item.get("logged")
    ]


def adoption_problems(model: dict, entries: dict[str, dict]) -> list[str]:
    adopters: dict[str, list[str]] = {name: [] for name in entries}
    problems = []
    for where, item in decisions_declared(model):
        named = item.get("logged")
        if not named:
            continue
        label = f"{where}: decision {item.get('id', '?')}"
        if named not in entries:
            problems.append(f"{label}: logged names unknown entry {named}")
            continue
        adopters[named].append(item.get("id", "?"))
        successor = entries[named].get("supersededBy")
        if successor:
            problems.append(
                f"{label}: {named} is superseded; adopt {successor}"
            )
        if not item.get("logCheck"):
            problems.append(
                f"{label}: logged without logCheck; say whether the code "
                "holds to it"
            )
    problems += [
        f"decision log {name}: no decision adopts it; verify it in the "
        "chapter that enforces it"
        for name, adopting in adopters.items()
        if not adopting and entries[name].get("status") == "active"
    ]
    problems += [
        f"decision log {name}: adopted by {', '.join(adopting)}; one "
        "decision verifies each entry"
        for name, adopting in adopters.items()
        if len(adopting) > 1
    ]
    return problems
```

The remaining helpers follow the same shape:

- **`log_check_problems(model, entries, diff)`.** For each adopted entry, it
  works out `anchors_found` for every location:
  - Any `None` adds a `Note` saying "`<file>` is not a changed file;
    unverified".
  - Every checkable anchor missing, with none unverifiable, requires
    `logCheck == "not-found"`.
  - Any anchor found forbids `not-found`.
- **`unlogged_note(model)`.** It returns one `Note`: "N decisions are not in
  the decision log: d-…, d-…". It returns nothing when there are none.
- **`stale_spans(log, diff)`.** When `log["inPullRequest"]`, it warns for an
  entry whose `span.anchor` is not on `span.start` in the plan's head lines:
  "decision log D3: its lines in the plan moved; run decision_log.py again".
- **`decision_log_warnings(model, diff)`:**
  - with `model["decisionLog"] is None`, it returns
    `logged_without_a_log(model)`, which is empty for a deck that never
    names the log;
  - otherwise it returns `log["problems"]` as `Note`s, plus
    `adoption_problems`, `log_check_problems`, `unlogged_note` and
    `stale_spans`.

`check()` gains `warnings += decision_log_warnings(model, diff)`. Nothing
else in `check()` changes.

#### 2. Log standing for the catalogue

**File**: `.claude/skills/explore-pr/assets/catalogue.js`

```js
  function logStanding(decision, log) {
    if (!log) return null;
    if (!decision.logged) return 'unlogged';
    return decision.logCheck || 'unchecked';
  }
```

`of()`'s decisions become
`{ item, chapter, log: logStanding(item, content.decisionLog) }`, for design
and chapter decisions alike.

#### 3. The gate

**File**: `.claude/skills/explore-pr/assets/readiness.js`

```js
  const LOG_STATE = { holds: 'met', 'not-enforced': 'not-met', 'not-found': 'not-met' };
  const ABSENT_LOG = {
    id: 'decision-log', title: 'Decision log', state: 'absent',
    detail: 'No decision log: the reasons were reconstructed from the code',
    outstanding: [], jump: { route: 'decisions', filter: {} },
  };

  function decisionLogGate(content, decisions, statusOf) {
    if (!content.decisionLog) return ABSENT_LOG;
    const items = decisions.map(d => ({ ...d, standing: !d.logged ? 'unlogged' : d.logCheck || 'unchecked' }));
    return gate('decision-log', 'Decision log', items,
      d => LOG_STATE[d.standing] || (statusOf(d.target) ? 'met' : 'needs-you'),
      { route: 'decisions',
        notMet: outcome(n => `${counted(n, 'logged decision')} not enforced in the code`, { log: 'broken' }),
        needsYou: outcome(n => `${counted(n, 'decision')} drifted from the log or not in it, without your verdict`, { verdict: 'none' }),
        met: outcome('Every logged decision holds, and you have judged the rest') });
  }
```

In `gates()`:

- The decision items keep `logged` and `logCheck`:
  `.map(d => ({ target: …, label: …, logged: d.logged, logCheck: d.logCheck }))`.
- Insert `decisionLogGate(content, decisions, statusOf)` after the `design`
  gate.

#### 4. The page

**File**: `.claude/skills/explore-pr/assets/page.html`

- **`GATE_CHIP`** (`:1741`): add `absent: ['c-none', 'no decision log']`.
  The count row at `:1807` lists only `not-met`, `needs-you` and `met`, so an
  absent gate is shown but never counted against readiness. Check every
  other place that reads `gate.state` and keep `absent` out of anything that
  totals or blocks.
- **`LOG_CHIP`**:
  `{ holds: ['c-ok', 'holds'], drifted: ['c-warn', 'drifted'], 'not-enforced': ['c-bad', 'not enforced'], 'not-found': ['c-bad', 'not found'], unchecked: ['c-none', 'unchecked'], unlogged: ['c-warn', 'not in the log'] }`.
- **`decisionCard({ item: d, chapter, log })`:**
  - after the assessment chip, a chip `Log ${d.logged} · ${label}`, or
    `not in the log`, when `log` is set;
  - when `d.logged` is set, the "Because" eyebrow reads "Because (decision
    log)";
  - a `logNote` shows in the verdict box headed "Decision log
    `${d.logged}`".
- **`filters.decisions`** (`:1719`): add `log: ''`.
- **`vDecisions`**: when `CONTENT.decisionLog` is present, add
  `<label>Decision log ${filterSelect('decisions', 'log', [['', 'any'], ['holds', 'holds'], ['drifted', 'drifted'], ['broken', 'not enforced or not found'], ['unlogged', 'not in the log']])}</label>`.
  Match `broken` against `not-enforced` and `not-found`, and every other
  value exactly against the entry's `log`.

#### 5. Documents

**File**: `.claude/skills/explore-pr/reference/page.md`

- Decisions row: append "; with a decision log, each decision's standing
  against it (holds, drifted, not enforced or not found, or not in the log)
  and a filter by it".
- Readiness row: append "; a decision-log gate, which reads *no decision
  log* when the plan keeps none".

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
  `uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests/test_decision_log_checks.py`,
  `node --test .claude/skills/explore-pr/tests/readiness.test.js .claude/skills/explore-pr/tests/catalogue.test.js`
- [x] The whole skill suite, ruff format and ruff check pass (the commands
  under "Verification commands", ruff run as `uv run ruff`)
- [x] Rebuilding `.accelerator/tmp/explore-pr-258` exits with the same
  result as before, and prints no line mentioning the decision log
- [x] `node .claude/skills/explore-pr/scripts/smoke.js <258 page> --shots <dir>`
  reports `"ok": true`, including its readiness-gates-match-the-model check
  with the `absent` gate
- [ ] `mise run` exits 0 — not run here: the coordinator runs the full
  default task once per plan. `mise run check` exits 0.

#### Manual Verification

- [x] On the hand-made logged copy of the #258 workspace from phase 2:
  - mark one decision `logged: "D1"` with `logCheck: "holds"`, leave one
    unlogged, and point one entry's anchor at a missing line;
  - the build gives the expected warnings and the one note;
  - once they are fixed, the Decisions screenshot shows the chips, the
    filter narrows them, and Readiness shows the gate's states.
- [x] On the untouched #258 workspace, the Readiness screenshot shows
  "Decision log — no decision log" in a neutral tone, and the overall
  readiness counts are unchanged.

### Implementation notes

- **Deviation: `not-found` is right when any anchor is gone.** The plan
  had any anchor found forbid `not-found`, but the contract defines it as
  "an anchor is not in its file at head", so an entry with one of two
  anchors gone could be marked neither truthfully. The build now rejects
  `not-found` only when every anchor is in its file, and anything else
  when one is not; an unchanged file's anchor is noted *unverified* and
  never contradicts. Pinned by
  `test_not_found_when_one_of_its_anchors_is_gone_is_accepted`; the
  contract paragraph says so.
- **Warning and note wording:** every remark about an entry starts
  `decision log D<n>:`, so the log's own problems relay as
  `decision log D4: no Enforced at`; a decision's starts
  `<design|chapter c>: decision <id>:`. The unlogged note reads
  "N decisions are not in the decision log: …" (one decision: "is").
- **Helpers:** `decisions_declared`, `anchor_found` (singular: one
  location), `logged_without_a_log`, `adopters_of`, `adoption_problem(s)`,
  `contradicted_log_check`, `log_check_problems`, `unlogged_note`,
  `stale_spans` and `decision_log_warnings`, all above `check()`, whose
  only change is one call after `vocabulary_warnings`. `stale_spans`
  reads the plan from `diff[decisionLog.plan]`.
- **The gate** is `decisionLogGate` beside `gates()`, inserted after the
  `design` gate; the decision items gained `logged` and `logCheck`. With
  a log and no decisions it is left out, like any gate with no items.
  The invariants gate is untouched, for plan 2.
- **The page:** `withItsChapter` now passes `log` through, so a decision
  peeked at keeps its chip. The log chip sits after the assessment chip;
  a `logNote` shows only on a logged decision. `absent` is in
  `GATE_CHIP`; `readinessStrip` counts only the other three states, so
  #258's strip still reads "2 not met, 8 needs you".
- **Deviation: the gate's "needs you" link filters by standing too.** It
  opens Decisions at `{ log: 'needs-you', verdict: 'none' }`, and the
  page's `needs-you` log filter matches `drifted`, `unchecked` and
  `unlogged`: exactly what the gate counts, so a logged decision that
  holds is no longer listed. On the logged copy it opens 38 of 39.
- **Deviation: the page-shell checks live in `tests/test_page_shell.py`**,
  beside the other string checks on `assets/page.html`, not in
  `test_build.py`; there are three, for the absent gate, the chip and
  the filter.
- **Contract text held back by phase 2 is in:** the build paragraph of
  "The decision log", "the Readiness gate reads *no decision log*" and
  "the page marks it *not in the log*". `page.md`'s Decisions and
  Readiness rows say the same.
- **Manual runs.** #258 rebuilt to 0 warnings and the same 2 notes, with
  no line about the log; smoke `ok`, gates matching with `absent`, and
  the gate drawn as "Decision log — no decision log" in grey. On the
  logged copy (its `diff.json` and kept head regenerated so the plan
  carries the log): adopting superseded D1 and a stale D3 anchor gave the
  two expected warnings and one note; fixed, it built at 0 warnings. The
  screenshots show the chips (holds, drifted, not found, not in the log),
  the filter narrowing to 1, 37, 1 and 1, the gate not met and then
  needing you, and "Open the outstanding items" opening Decisions
  filtered to `broken`. Smoke on it was `ok`.
- **Not run:** `test:unit:tasks`, since nothing under `skills/` or
  `tests/unit/tasks/` changed; the bare `mise run`, left to the
  coordinator.

---

## Phase 4: The pilot

**Status: not started: runs on the first agent-implemented PR after
release.** It needs a real PR implemented with phase 1's skill, so it
stays open after this plan's PR merges.

### Overview

Run the whole loop once, on the next PR an agent implements from an approved
plan, and decide on evidence whether to keep it. This phase is a run and a
measurement. Its only artefacts are:

- the pilot's profile under `evals/baselines/`;
- a note recording the outcome.

### Preconditions

- Phase 1 is in the plugin build the implementing session loads: a
  prerelease, or a session started with the workspace as its plugin
  directory. Check this by finding the "Decision Log" section in the loaded
  skill's text.
- Phases 2 and 3 have landed before the deck is built.
- Plan 1a's phase 1 has landed (`scripts/profile_review.js` and the #250
  baseline), and so has its phase 5 (`scripts/build_cost.py` and the
  build-cost baseline).
- Plan 3's `decision-log` claim is not required. If it has landed, record
  how many plan lines it covered.

### Steps

1. **Choose the PR.** The next work item implemented with `implement-plan`
   from a reviewed plan, expected at standard depth (more than about 800
   added production lines). Say in the work item that it is the pilot.
2. **Implement as usual.** Answer "commit each concept" to the one-time
   question. At the end, confirm:
   - the plan ends with a `## Decision Log`;
   - every commit with logged work has a `Decisions:` trailer;
   - no commit was rewritten.

   If any of these failed, record why: it is a finding about phase 1.
3. **Build the pilot deck** at standard depth, as the skill directs.
4. **Build the control deck.** Copy the workspace after step 4 of the skill
   to `{tmp}/explore-pr-<n>-control/`, delete its
   `data/decision-log.json`, and build it in a separate session from the
   same depth and chapter plan, with briefs that hand the passes the plan as
   today. The control gives a comparison on the same PR, costs about $150,
   and is never shown to the reviewer.
5. **Review the pilot deck as usual** to completion, then export the records
   (the hosted store's `reviews` collection, or Your notes → copy records as
   JSON once plan 1a's phase 2 has landed).
6. **Measure:**
   - **Profile.** Make `evals/baselines/pr-<n>/{content,reviews}.json` and
     `profile.{md,json}` exactly as plan 1a's phase 1 makes #250's, then run
     `node .claude/skills/explore-pr/scripts/profile_review.js` on them.
   - **Reason questions.** Count `question` observations about an unknown
     reason in each deck:
     `jq '[.observations[]? | select(.severity == "question")] | length'`
     over `content/chapter-*.json` and `content/design.json`, then classify
     each by hand as "unknown reason" or not.
   - **Log verdict mix.** Use `jq` over the pilot's decisions for the counts
     of `logCheck` values, and of decisions without `logged`.
   - **Reviewer verdicts on decisions.** The agree, question and disagree
     counts of `design:` records.
   - **Pass cost.** Run
     `python3 .claude/skills/explore-pr/scripts/build_cost.py <build session> --workspace <deck> --json`
     on the pilot's and the control's build sessions. It gives each reading
     and design pass's turns, context, tokens, dollars and dollars per
     1,000 changed lines, by the cost analysis's method.
7. **Record the outcome** with `create-note`, in a note titled "Decision log
   pilot on PR #<n>". It gives each criterion below with its number, the
   control's and the baselines', and a decision: keep, adjust, or drop.

### Success criteria for the pilot

| Measure | Baseline | Pilot succeeds when |
|---|---|---|
| `question` observations about an unknown reason, per decision | #250 6/27 (0.22); #258 6/39 (0.15); the control deck | none about a logged decision, and at most half the control's rate overall |
| Active entries whose `logCheck` is `holds` | none yet | at least 80%. Every other verdict is traced in the note to a code defect, a stale log, or a pass error |
| Share of the deck's decisions that are logged | none yet | at least 75% |
| Reading-pass cost per 1,000 added production lines | #258-1 about $38.50 over 178 turns (`evals/baselines/build-cost/baseline.json`); the control deck | no higher than the control, with the difference reported. Plan 1b's budgets may move this, so compare only with the control |
| Reviewer's pace on records and on the plan file (plan 1a's profile) | #250 profile | reported. If plan 3's claim has landed, the plan lines covered by `decision-log` are reported too |
| Reviewer's question and disagree share on decisions | #250 1/37; #258 6/39 | reported, not judged. The aim is that disagreements are about choices, not about missing reasons |

The pilot is kept if:

- the first three criteria hold;
- the cost criterion holds;
- the reviewer, asked in the note, says the logged reasons sped up judging
  the decisions.

With one PR this is a signal, not proof. The note says so, and names the
next PR to repeat it on if the result is mixed.

**Expected saving, stated honestly.** Today each reading pass may read the
whole plan into its standing context. For #258 that is about 30k tokens,
re-read on every remaining turn. Replacing it with a log of about 5k tokens
saves at most 25k tokens times 50–60 turns per pass: roughly 1.5M cache-read
tokens, or about $2–3 a pass at list price. That is 5–10% of #258's
reading-pass cost. The larger possible saving is the turns a pass spends
searching the plan, commits and base copies for a reason. The control deck
measures that directly, and no figure is claimed before it.

### Success Criteria

#### Automated Verification

- [ ] `evals/baselines/pr-<n>/profile.md` is reproduced byte for byte by
  `profile_review.js` from the committed content and records
- [ ] The pilot note passes
  `accelerator corpus frontmatter validate --file <note>`

#### Manual Verification

- [ ] The note answers every row of the table, with numbers for the pilot,
  the control and the baselines
- [ ] The user has read the note and decided keep, adjust or drop

---

## Integration

Rebased onto plan 1a's `explore-pr-review-pace` (PR #281). The only
conflicts were in `reference/page.md`:

- the bundled-files table, where this plan's `scripts/decision_log.py` row
  now sits above plan 1a's `scripts/build.py` and `scripts/smoke.js` rows;
- the Readiness and Your notes rows, which keep this plan's decision-log
  gate and plan 1a's "or as records to profile".

`SKILL.md` stayed at 360 lines and the evals' ids did not clash. Plan 1a
moved the Readiness counts out of `readinessStrip` into `readinessCounts`,
so the test that absent gates are never counted now reads the latter.

The #258 copies predate plan 1a's path `reads`, so their paths were given
`reads` before the smoke check, which then reported `"ok": true` on both
the plain copy and the three-entry decision-log copy. The skill's Python
and Node suites, both ruff checks, `mise run check`,
`mise run test:unit:tasks` and the bare `mise run`, `docs:audit:check`
included, all pass.

## Testing Strategy

### Unit Tests

- **`implement-plan` prose** is pinned by a content scan:
  - the heading, field labels and example are format tokens explore-pr
    parses, so they are exact;
  - behaviour (append-only, supersede, anchors, consent once, green only, the
    trailer, no rewriting) is pinned by key phrases.
- **The parser** is tested on inline plans, covering every field, nested and
  wrapped values, spans, the end of the section, the head copy, problems and
  the exit codes. It is also run on `implement-plan`'s own example, so a
  change to either side that breaks the other fails a test.
- **Build checks** each have a positive and a negative case. "No log builds
  clean" is the guard for the hard requirement.
- **The page models** (`readiness.js`, `catalogue.js`) are tested in node,
  through the existing `PAGE_MODEL_SUITES` runner.

### Integration Tests

- The #258 workspace, rebuilt, is the no-log regression: same result, and no
  line about the log.
- `smoke.js` on the #258 page checks that the `absent` gate renders and
  matches its model.

### Manual Testing Steps

1. A scratch two-phase plan through `implement-plan`: consent asked once,
   log started before the first change, per-concept commits with trailers,
   a superseded decision, anchors checked at each phase end.
2. explore-pr's script on that scratch plan: `data/decision-log.json` matches
   the log.
3. The hand-made logged copy of the #258 workspace: warnings, notes, chips,
   filter and gate as described.

## Performance Considerations

- **The parser** reads one Markdown file. Its cost is negligible.
- **The build checks** use the anchor helpers already in use, one search per
  anchor. A large log of 100 entries with 2 anchors each adds 200 searches
  over head lines. That is negligible next to the existing anchor checks.
- **The passes' standing context** shrinks by the size of the plan less the
  size of the log. The pilot measures this.

## Migration Notes

- **Existing plans have no log** and are read as before: the normal case.
- **Existing decks are unchanged** until they are rebuilt. A rebuild without
  a log gives the same warnings.
- **Re-running after a head move** needs no new step: step 4 of the skill
  (re-run by `reference/re-running.md` step 2) runs `decision_log.py` again.
  A stale span warns until it has.
- **Plans implemented before phase 1 was installed**, and later resumed with
  it, gain a log at the first resumed change. Its entries cover only the
  decisions enforced from then on. The pilot should not use such a plan.

## Verification commands

```bash
mise run test:unit:tasks --filter implement_plan
uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests
node --test .claude/skills/explore-pr/tests/*.test.js
uvx ruff format --check .claude/skills/explore-pr
uvx ruff check .claude/skills/explore-pr
node .claude/skills/explore-pr/scripts/smoke.js <page> --shots <dir>
mise run check
mise run
```

## References

- Research: `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`,
  proposal 11, weakness 10, and "Cost".
- Sibling plan 1a: `meta/plans/2026-12-05-explore-pr-review-pace.md`, for
  the profiler and the #250 baseline.
- Shared interfaces for wave 2 (plan 3's passages, claims and the
  `decision-log` claim kind):
  `/private/tmp/claude-501/s/585452356443/scratchpad/wave2-interfaces.md`.
- Cost evidence: `/private/tmp/claude-501/s/585452356443/scratchpad/explore-pr-costs.md`,
  runs 250-1 and 258-1.
- A real plan and its deck:
  `.accelerator/tmp/explore-pr-258/head/meta/plans/2026-11-21-PP-891-tier-doi-links-by-venue-not-resolver.md`
  and `.accelerator/tmp/explore-pr-258/content/`.
- Patterns:
  - skill content scans: `tests/unit/tasks/test_sync_work_items_skill_structure.py`;
  - a plan parser: `.claude/skills/explore-pr/scripts/criteria_map.py`;
  - anchors: `scripts/build.py:997-1117`;
  - gates: `assets/readiness.js`.
