---
type: "plan-review"
id: "2026-12-30-PP-1087-depth-argument-for-explore-pr-review-1"
title: "Plan Review: A Depth Argument for explore-pr Implementation Plan"
date: "2026-12-30T02:55:10+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1087-depth-argument-for-explore-pr"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "documentation", "usability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T02:57:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: A Depth Argument for explore-pr Implementation Plan

**Verdict:** REVISE

The main design holds: the argument is settled in one place as "the agreed
depth", the refusal comes before any `gh` command, the line count nets to zero
and the tests match the wording. Five major findings remain. Two are gaps in
the new section's wording, one is in `land-pr`'s step, and two are paid runs
that would pass even if the skill were wrong.

Four lenses ran, the configured minimum. The rest were skipped because the
change is prose and tests, with no runtime, data, security or structural
surface.

### Cross-Cutting Themes

- **The new section states its rule without its limits** (flagged by:
  correctness, documentation, usability) — it does not say that it applies only
  when `--depth` is present, nor that a recorded depth overrides it.
- **Case 19 stops too early** (flagged by: correctness, test coverage) — no
  subagent could have been spawned by then.
- **Resumed turns lack the skill's script permission** (flagged by:
  correctness, usability) — a denial would waste a paid run.

### Tradeoff Analysis

- **Evidence vs cost**: following case 19 further costs more. Moving the runs
  that do not need #262 to a much smaller pull request more than pays for it.

### Findings

#### Major

- 🟡 **Correctness**: The refusal rule is not conditioned on `--depth` being
  present
  **Location**: Phase 1, "The depth argument"
  With no `--depth`, the value is literally missing, so the commonest
  invocation could be refused.
- 🟡 **Documentation, Usability, Correctness**: The section states an absolute
  rule and omits its one exception
  **Location**: Phase 1, "The depth argument" and "Re-running"
  Two passages define the agreed depth and neither mentions the other. The
  wrong reading overwrites the recorded depth, which no script prevents.
- 🟡 **Correctness, Test Coverage**: Case 19 stops before a subagent could be
  spawned
  **Location**: Phase 3, the runs
  "Spawns no subagents" would hold whatever the skill did next.
- 🟡 **Test Coverage**: The missing and invalid recorded-depth runs give the
  depth the skill would pick anyway
  **Location**: Phase 3, the runs
  `quick` is what the depth table recommends for #262, so the runs cannot tell
  a used argument from an ignored one.
- 🟡 **Usability**: `land-pr` must choose the depth before it is told the
  change's size or risk
  **Location**: Phase 2, step L3
  The choice now comes before the reconnaissance that used to inform it, and
  the step names no other source.

#### Minor

- 🔵 **Usability**: The refusal message does not say how to fix `--depth=` or a
  repeated argument
  **Location**: Phase 1, "The depth argument"
- 🔵 **Usability, Correctness**: Resumed turns lose the skill's script grant
  **Location**: Phase 3, the command flags
- 🔵 **Test Coverage**: Three rules in the new section have no static test
  **Location**: Phase 1, failing tests
- 🔵 **Test Coverage**: A wording fix can leave earlier runs as evidence for
  text that has changed
  **Location**: Phase 3, judge and record
- 🔵 **Test Coverage**: The focus in case 15 and the recorded `quick` are not
  stated precisely enough to judge
  **Location**: Phase 1, eval cases; Phase 3, manual verification
- 🔵 **Documentation**: The build bullet loses its pointer to the list of checks
  **Location**: Phase 1, step 9
- 🔵 **Documentation**: The review-profile trigger leaves `SKILL.md`, and its
  command is incomplete
  **Location**: Phase 1, "Reading notes back"

#### Suggestions

- 🔵 **Documentation**: Depth is listed among the "other" questions, and Views
  follows the chosen depth, not the deck's
  **Location**: Phase 2, step L3

### Strengths

- ✅ One place sets the agreed depth, so steps 4 to 7 need no edit, and a test
  guards that.
- ✅ Every bad form in the criteria falls under one refusal, ahead of the first
  `gh` command.
- ✅ Each cut names where its content survives and what it saves; the arithmetic
  holds.
- ✅ Tests come first, and the two that pass from the start are named as guards.
- ✅ The cheap setup check comes before the costly runs, and each run has a stop
  point, a cap and an estimate.

### Recommended Changes

1. **Say when the section applies and name its exception** (addresses: the
   first two major findings), and hold both in the static tests.
2. **Make the recorded-depth runs able to fail** (addresses: the third and
   fourth): follow case 19 to the first chapter, and give `deep` in the other
   two, stopping when the commit export starts.
3. **Tell `land-pr` what to judge the depth from** (addresses: the fifth).
4. **Lower the cost**: use a smaller pull request wherever #262 is not needed.
5. **Fix the minor findings** in the same edit.

## Per-Lens Results

### Correctness

**Summary**: Sound in its main logic. The arithmetic nets to zero, the twelve
tests match the text, and setting the agreed depth once reaches every step that
uses it. The section's condition and case 19's stop point need fixing.

**Findings**:

- 🟡 major, medium confidence — the refusal rule is not conditioned on
  `--depth` being present. Say so in the first sentence and assert it.
- 🟡 major, high confidence — case 19 stops before a subagent could be spawned.
  Stop at the first chapter's passages instead.
- 🔵 minor, medium confidence — resumed turns lose the skill's script grant.
  Add rules for its `python3` and `node` scripts to every turn.
- 🔵 minor, medium confidence — two rules each claim to set the agreed depth.
  Add the exception to the first.

### Test Coverage

**Summary**: Proportionate, and nearly every criterion maps to a test or a run.
Two checks could pass while the behaviour is wrong. No run can be dropped.

**Findings**:

- 🟡 major, high confidence — case 19 stops before subagents could be spawned.
- 🟡 major, high confidence — the missing and invalid recorded-depth runs give
  the depth the skill would pick anyway. Give `deep` and wait for
  `export_commits.py`.
- 🔵 minor, medium confidence — a wording fix can leave earlier runs as evidence
  for changed text. Record the revision, and repeat the runs that rest on the
  edited sentence.
- 🔵 minor, medium confidence — three rules have no static test: the value is
  always the next word, the numbers hold whatever the size, and the focus is
  what is left.
- 🔵 minor, medium confidence — two pass conditions are imprecise: where case
  15's focus shows, and that the quick run records `quick`.

### Documentation

**Summary**: The cuts are mostly safe, and nothing else refers to the moved
text by heading. The section contradicts "Re-running" for existing workspaces.

**Findings**:

- 🟡 major, medium confidence — the section omits its one exception.
- 🔵 minor, high confidence — the build bullet loses its pointer to the content
  model's checks, and the fact that the page is written even on exit 1.
- 🔵 minor, high confidence — the review-profile trigger leaves `SKILL.md`, and
  the command lacks its arguments.
- 🔵 suggestion, medium confidence — L3 lists Depth among the "other" answers
  and ties Views to the chosen depth.

### Usability

**Summary**: Small, discoverable and consistent with the skill's own names.
The gaps are in steering: the unstated exception, an error text that does not
correct two refused forms, and `land-pr`'s missing evidence.

**Findings**:

- 🟡 major, medium confidence — the given depth is stated as absolute.
- 🟡 major, medium confidence — `land-pr` chooses before it knows the change's
  size or risk.
- 🔵 minor, high confidence — the refusal does not say how to fix `--depth=` or
  a repeated argument.
- 🔵 minor, medium confidence — resumed turns depend on a script permission the
  method does not mention.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T02:57:14+00:00

**Verdict:** COMMENT

All four lenses ran again. None found a critical or major issue.

### Previously Identified Issues

- ✅ **Correctness**: The refusal rule is not conditioned on `--depth` being
  present — Resolved
- ✅ **Documentation, Usability, Correctness**: The section omits its one
  exception — Resolved
- 🔵 **Correctness, Test Coverage**: Case 19 stops before a subagent could be
  spawned — Resolved for correctness; partially for test coverage, which asked
  what counts if the run ends earlier
- ✅ **Test Coverage**: The missing and invalid recorded-depth runs give the
  depth the skill would pick anyway — Resolved
- ✅ **Usability**: `land-pr` must choose the depth before it is told the
  change's size or risk — Resolved
- ✅ All seven minor findings and the suggestion — Resolved

### New Issues Introduced

- 🔵 **Correctness, Test Coverage**: Consecutive hand-made runs are not told to
  start from a fresh workspace — one left behind would hold the new head, and
  "exports no commits" would prove nothing.
- 🔵 **Test Coverage**: Case 19 may end before its stop point — the plan does
  not say how to judge that.
- 🔵 **Usability**: The spend gate does not name `build_cost.py`, and a stopped
  run reports no cost of its own.
- 🔵 **Documentation, Usability**: Phase 1 still says it can merge alone, and
  its manual check contradicts what the cuts table drops on purpose.
- 🔵 **Documentation**: The profile command assumes JSON records that the
  Markdown route does not give.
- 🔵 **Test Coverage** (suggestion): Say what shows that "just a quick page" was
  taken as quick, not only that depth was not asked.

### Assessment

The plan is acceptable, and all six points above were then fixed in it. While
fixing the third, the author of this review found that `build_cost.py` prices
Opus at $15 and $75 per million tokens, against a list price of $4 and $20 for
Opus 5.5 in November 2026. The estimates taken from it were too high, so the
plan now says which dollars they are in, and its caps are lower.

The lenses did not see those last edits. They change no skill wording apart from
one sentence in `acting-on-notes.md`. The plan's wording and tests were applied
to a scratch copy afterwards: `SKILL.md` has 363 lines, ten tests fail before
the edits and all pass after them.

One accepted limit: "one to four chapters" is easily met on #343's 88 production
lines. #262 is also a quick-sized change, and would cost more to read.
