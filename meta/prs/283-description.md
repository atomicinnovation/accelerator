---
type: "pr-description"
id: "283"
title: "Keep a decision log while implementing, and have the deck verify it"
date: "2026-12-05T17:07:52+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/283"
pr_number: 283
tags: ["explore-pr", "implement-plan", "skills", "decision-log"]
revision: "efe8ef8cde67db13f580f6901c8c3ed15ac13e1a"
repository: "accelerator"
last_updated: "2026-12-05T17:07:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Keep a decision log while implementing, and have the deck verify it

## Summary

When an agent implements a plan, it knows why the code is shaped the way it
is, but it writes those reasons down nowhere a reviewer can check. So an
`explore-pr` deck pays a reading pass to infer them again, and raises as a
`question` whatever it cannot source. This PR implements plan 4,
"Reviewable by construction". `implement-plan` now keeps a decision log at
the end of the plan and commits each concept as its tests go green. The
deck then verifies the log against the code instead of reconstructing it.

Stacked on #281 (`main` ← #287 ← #275 ← #276 ← #278 ← #281 ← this).

## Changes

- **`implement-plan` keeps a decision log**
  (`skills/planning/implement-plan/SKILL.md`, "Decision Log"):
  - It appends a `## Decision Log` section to the plan it implements.
    Each `### D<n>:` entry records one choice a reasonable engineer could
    have made differently: when it was decided, its status, the
    alternatives, why, what it costs, and where the code enforces it. That
    location is a path plus an anchor copied from one unique line.
  - Entries are append-only. A changed decision gets a new entry that
    supersedes the old one, whose `Status` alone changes.
  - Each phase ends by checking that every active anchor is on exactly one
    line of its file. Where code only moved, the pointer is updated; where
    the decision changed, a superseding entry is added.
  - The log is useful without `explore-pr`: anyone reading the plan, or the
    PR diff that carries it, sees why each choice was made and where to
    look.
- **`implement-plan` commits by concept** ("Committing by Concept"). With
  the user's consent, asked once before the first change, it commits each
  concept as its tests go green. Each commit names its decisions in a
  `Decisions: D<n>, …` trailer. Without consent it commits once per phase.
  It never amends, squashes or rebases, so **By commit** in the deck reads
  as the change's concepts, in order.
  `tests/unit/tasks/test_implement_plan_skill_structure.py` pins the
  heading, entry shape, field labels and commit contract.
- **`scripts/decision_log.py`** reads the plan's log into
  `data/decision-log.json`: each entry, its status, its anchors and its
  span of lines in the plan. It reads the head copy when the PR changes the
  plan. A plan without a log is the normal case: the script writes nothing
  and removes any earlier file. The log's own problems are recorded, such
  as a missing field, an unknown `Decided in`, a duplicate id or a
  `Supersedes` that names no entry.
- **The passes verify instead of reconstructing**
  (`reading-pass-brief.md`, `design-pass-brief.md`, `SKILL.md`):
  - Each pass is given the active entries in its area.
  - It adopts each entry as one of its decisions, with `logged` and a
    `logCheck` of `holds`, `drifted`, `not-enforced` or `not-found`, and
    takes the entry's reasons as sourced.
  - With a log, a pass reads the plan itself only when the log and the
    description leave a question.
  - Without a log, the passes reconstruct the reasons as before.
- **The build checks the deck against the log** (`scripts/build.py`):
  - It warns when a decision adopts an entry that does not exist or has
    been superseded.
  - It warns when a `logCheck` contradicts the head tree: `not-found` is
    only right when an anchor is gone, and anything else is wrong when one
    is gone.
  - It warns when an entry's lines in the plan have moved since
    `decision_log.py` read them.
  - It relays the log's own problems, and adds one note naming the
    decisions that are *not in the log*.
  - A PR without a log gets no warning and no note.
- **The page shows each decision's standing**:
  - Each decision card gets a chip: *holds*, *drifted*, *not enforced*,
    *not found*, *unchecked* or *not in the log*. A logged decision also
    shows the log's reason and note.
  - **Decisions** can filter by standing.
  - **Readiness** gains a decision-log gate (`assets/readiness.js`). It
    reads *no decision log* when the plan keeps none, and is then never
    counted against readiness.
  - The gate's "needs you" link opens Decisions filtered to the decisions
    it counts.
- **Contract and evals**: "The decision log" in `content-model.md`, the
  bundled-files and view rows in `page.md`, and evals 11 and 12, for a PR
  with a log and one without. The CHANGELOG has an entry under
  `[Unreleased]` → Added.
- **Integration with #281**: plan 1a moved the Readiness counts into
  `readinessCounts`, so the test that an absent gate is never counted now
  reads that function.
- **Plan record**:
  `meta/plans/2026-12-05-decision-log-reviewable-by-construction.md`
  records each phase, its deviations, and the integration.

## Context

- Plan: `meta/plans/2026-12-05-decision-log-reviewable-by-construction.md`
  (proposal 11 in
  `meta/research/codebase/2026-12-04-explore-pr-review-deck-effectiveness.md`).
- It comes second of the six explore-pr plans in #278 (order 1a, 4, 3, 1b,
  2, 5). Plan 3 builds on `data/decision-log.json`, `entries[].span`
  included, for its `decision-log` claim kind.

## Testing

- [x] The skill's suites pass: 463 pytest tests
  (`uv run --with pytest python -m pytest -q .claude/skills/explore-pr/tests`)
  and 351 Node tests (`node --test .claude/skills/explore-pr/tests/*.test.js`).
  New suites: `test_decision_log.py` and `test_decision_log_checks.py`,
  with additions to `test_build.py`, `test_page_shell.py`,
  `test_documents.py`, `readiness.test.js` and `catalogue.test.js`.
- [x] `uv run ruff check` and `uv run ruff format --check` are clean.
- [x] `mise run check` and `mise run test:unit:tasks` (6,064 tests) pass.
- [x] **The bare `mise run` exited 0 end to end, `docs:audit:check`
  included**, with the docs-audit fix then underneath (now on `main`).
- [x] **The new `implement-plan` was exercised headless in phase 1**, on a
  scratch two-phase plan whose phase 2 reverses a choice made in phase 1.
  - It asked once about committing by concept, before the first change.
  - It appended the log before the first test edit.
  - It made five green concept commits, each with a `Decisions:` trailer.
  - It checked every active anchor at the end of each phase.
  - It superseded two entries, changing only their `Status`.
  - Its op log shows no rewrite of history.
- [x] A #258 deck rebuilt and smoke-checked `"ok": true`, both as it is
  (no log) and as a copy whose plan carries a three-entry log. The no-log
  build warns about nothing new. On the logged copy, the warnings, chips,
  filter and gate behaved as expected. The #258 copies predate #281, so
  their reading paths were first given `reads`.

## Notes for Reviewers

- **Phase 4, the pilot, is deliberately left open**, by the user's
  decision. It runs on the first agent-implemented PR after release: one
  real PR implemented with the new `implement-plan`, reviewed with
  `explore-pr`, and profiled against the #250 baseline. Only then is it
  decided, on that evidence, whether to keep the log. The plan stays open
  after this PR merges.
- **A PR without a log is normal**, for example one a teammate wrote by
  hand. It falls back to today's reconstruction with no warning, and the
  gate reads *no decision log*.
- Deviations from the plan, each recorded in its implementation notes:
  - **Fences are matched by length, as CommonMark does.** Otherwise a
    four-backtick fence quoting a three-backtick one, as the plan itself
    does, would read the quoted `## Decision Log` as the log.
  - **`not-found` is accepted when any one anchor is gone**, matching the
    contract's definition. An anchor in a file the PR leaves unchanged is
    *unverified* and never contradicts.
  - **The gate's "needs you" link also filters by standing**, so it opens
    only the decisions the gate counts.
  - **The skill-structure tests read prose with whitespace collapsed**, so
    rewrapping the skill text does not break them.

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
