---
type: "plan-review"
id: "2026-12-22-PP-1052-count-a-topped-up-attempt-once-review-1"
title: "Plan Review: Count a Topped-Up Attempt Once Implementation Plan"
date: "2026-12-22T00:29:52+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-22-PP-1052-count-a-topped-up-attempt-once"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards"]
review_number: 1
review_pass: 2
tags: ["build-system", "ci", "experiments", "jj"]
last_updated: "2026-12-22T00:36:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Count a Topped-Up Attempt Once Implementation Plan

**Verdict:** REVISE

The fix is right and in the right place. Filtering the history template to
bookmarks on `ORIGIN` makes the naming agree with the revset that selects
the commits, and the tests tell it apart from a plain name dedupe or a
narrower "drop `@git`" filter. What needs work is the cross-boundary test
wiring. The push test would pick up `test_push.py`'s own `SLUG` and fail in
the settings read. The builder's way through `Experiment` is left
unspecified. The filtered test commands use an undocumented `-- --filter`
form. And the built bookmark state is asserted only before the history
read's own fetch.

### Cross-Cutting Themes

- **Slug ambiguity in the cross-boundary tests** (flagged by: correctness,
  standards, test-coverage). `test_push.py` defines `SLUG = "aa-check-cli"`
  while the shared experiment pushes under `"aa-check"`, so the dry-run test
  as written reads an empty history and fails with `UnknownSlugError`, both
  before and after the fix.
- **The hybrid ports are composed in each test** (flagged by: architecture,
  code-quality). Each test swaps `revisions`/`attempt_branches` itself. A
  test that forgets the swap silently reads the empty `FakeRepository`.
- **The shared module mixes layers** (flagged by: architecture,
  code-quality). `jj_experiment.py` would hold both the pure real-jj
  `Experiment` and the scenario that depends on `push_world`.
- **The "on origin" rule is split across vcs.py** (flagged by:
  architecture, code-quality). The selecting revset stays inline while the
  naming template gets a name.
- **`--filter` invocation form** (flagged by: standards, test-coverage).

### Tradeoff Analysis

- **Layering vs D1/D2**: architecture and code-quality would move the
  stand-in and the topped-up builder out of `jj_experiment.py`. D1 and D2
  (coordinator decisions) anchor them there, so they stay. The import cost
  is limited to collecting `push_world`.

### Findings

#### Major

- 🟡 **Correctness / Standards / Test Coverage**: test_push.py's SLUG is
  'aa-check-cli', not the shared experiment's 'aa-check'
  **Location**: Phase 2, Section 4
  The dry-run test would fail in the settings read both before and after
  the fix, never with `NothingToPush`.
- 🟡 **Standards / Test Coverage**: `--filter` is passed after `--`, unlike
  the documented form
  **Location**: Phase 1 and Phase 2 Success Criteria
  `test:unit:tasks` declares `--filter` as a usage flag; the documented form
  is `mise run test:unit:tasks --filter "..."`.
- 🟡 **Code Quality**: The builder's route through `Experiment` is
  unspecified and duplicates its repository and workflow
  **Location**: Phase 2, Section 3
  `Experiment` always builds a plain `JjExperimentRepository` and the toy
  workflow, and the plan does not say how the builder swaps either.
- 🟡 **Test Coverage**: Bookmark state is asserted before the read but not
  after the read's own fetch
  **Location**: Phase 2, Sections 2–4; D4
  A future jj whose fetch erases `@git` would leave the tests green and
  empty.

#### Minor

- 🔵 **Architecture / Code Quality**: The shared real-jj module mixes the
  repository builder with a World-dependent scenario
  **Location**: Phase 2, Section 3 / D2
- 🔵 **Architecture / Code Quality**: Each test composes the hybrid ports
  itself, and `ToppedUpArm` holds a contradicting `FakeRepository`
  **Location**: Phase 2, Sections 3–4
- 🔵 **Code Quality**: A third copy of the "workflow plus completed run"
  seeding; why no gate job is needed is not said
  **Location**: Phase 2, Section 3
- 🔵 **Correctness**: "No copy of `_generated` remains under tests/" cannot
  be satisfied
  **Location**: Phase 1 Manual Verification
  `test_generator.py` and `test_run_plan.py` have unrelated `_generated`
  helpers.
- 🔵 **Correctness**: The `WouldPush` assertion names a field `AttemptCommit`
  does not have
  **Location**: Phase 2, Section 4
- 🔵 **Correctness**: Parsing an empty local-bookmark side must not give
  `{''}`
  **Location**: Phase 2, Section 1
- 🔵 **Standards**: D3's anchor is not unique in its file
  **Location**: Decision Log D3
- 🔵 **Standards**: D5's Enforced at has no path and anchor, and its Pinned
  by is not `none`
  **Location**: Decision Log D5
- 🔵 **Standards**: Pinned by gives descriptions instead of `path::name` ids
  **Location**: Decision Log D2–D4
- 🔵 **Standards**: Decided in values carry parenthetical text
  **Location**: Decision Log D1–D5
- 🔵 **Standards**: Renaming `_run`/`_workflow` edits test bodies the work
  item requires unchanged
  **Location**: Phase 1, Section 1
- 🔵 **Test Coverage**: The push test's SLUG (merged into the major above)

#### Suggestions

- 🔵 **Architecture / Code Quality**: Name the selecting revset alongside
  the naming template
  **Location**: Phase 2, Section 5
- 🔵 **Architecture**: `PushedAttempts` admits duplicate branches with no
  stated invariant
  **Location**: What We're NOT Doing
- 🔵 **Architecture**: Real committer time and FakeTime coexist in one
  scenario
  **Location**: Phase 2, Section 3
- 🔵 **Code Quality**: `BookmarksOn.remote` encodes the remote in a string
  **Location**: Phase 2, Section 1
- 🔵 **Correctness**: State that `push_to` must precede `leave_on_git` for
  the same name
  **Location**: Phase 2, Section 1
- 🔵 **Correctness**: "Fresh commits on the candidate" is not what
  `local.commit` builds
  **Location**: Phase 2, Section 2
- 🔵 **Standards**: Two shared constants name the same pipeline path
  **Location**: Phase 1
- 🔵 **Standards**: Module docstring and local imports in test_commands
  **Location**: Phase 1, Section 1; Phase 2, Section 4
- 🔵 **Test Coverage**: World's FakeGitHub serves workflow contents only
  for FakeRepository commits
  **Location**: Phase 2, Section 3

### Strengths

- ✅ The fix sits at the single adapter that turns bookmarks into attempts,
  and it is built from the existing `ORIGIN` constant, so selection and
  naming agree.
- ✅ The three red history tests tell the chosen fix apart from a plain
  name dedupe (the `candidate/3@git` case) and from an "exclude git" filter
  (the third-remote case).
- ✅ Each red test states its exact wrong output ([1, 2, 2], [1, 2, 2, 2],
  [1, 2, 3], two lines and 7 landed, `NothingToPush`), and the reviewers
  traced each one against the code.
- ✅ The dry-run test goes through `push_experiment` and asserts both the
  branch and the repetition range. Every attempt has a completed run, so
  standing never depends on the real committer time.
- ✅ D1's stand-in overrides only `origin()`, so fetch, push, file reads and
  admission all run over real jj.
- ✅ Phase 1 removes `test_commands.py`'s import of a private helper from
  `test_push.py`.

### Recommended Changes

1. **Carry the slug on `ToppedUpArm`** (addresses: the SLUG mismatch). Use
   `topped_up.slug` in both cross-boundary tests.
2. **Use the documented `--filter` form** (addresses: the `--filter`
   invocation).
3. **Let `Experiment` take its repository type and its workflow maker**
   (addresses: the builder's route; contradicting ports). Give
   `ToppedUpArm` a `ports()` method.
4. **Re-assert the built state after each read** (addresses: the state
   asserted only before the fetch).
5. **Fix the decision log format, the `_generated` check, the `WouldPush`
   assertion, the `bookmarks_on` parsing and the ordering note** (addresses:
   the minors).

## Per-Lens Results

### Architecture

**Summary**: The fix sits at the single adapter boundary and is closed
against new remotes. The weaker points are in the test architecture: the
shared module mixes a low-level builder with a cross-boundary scenario, and
"on origin" is spelled three ways in vcs.py.

**Findings**:
- minor/high — Phase 2 §3 — Shared real-jj module mixes the repository
  builder with a World-dependent scenario. Suggests a separate
  `topped_up_arm.py`, or putting the scenario in `push_world`.
- minor/medium — Phase 2 §4 — Each test composes the hybrid ports itself.
  Suggests `ToppedUpArm.ports()`.
- suggestion/medium — Phase 2 §5 — "On origin" is still spelled in three
  places in vcs.py.
- suggestion/low — What We're NOT Doing — `PushedAttempts` admits duplicate
  branches with no stated invariant; a fail-loud check could be a
  follow-up.
- suggestion/medium — Phase 2 §3 — Real committer time and FakeTime coexist
  in one scenario; make the builder's every-attempt-has-a-run contract
  explicit.

### Code Quality

**Summary**: The production change is small and well judged. The risk sits
in the test scaffolding: the builder's route through `Experiment` is
unspecified, and `ToppedUpArm` carries two repositories that disagree.

**Findings**:
- major/high — Phase 2 §3 — The builder's route through `Experiment` is
  unspecified and duplicates its repository and workflow.
- minor/high — Phase 2 §§3–4 — `ToppedUpArm` holds a `World` whose fake
  repository contradicts the real one.
- minor/medium — D2 — One shared module mixes the pure-jj fixture with the
  fake-GitHub world builder.
- minor/medium — Phase 2 §3 — A third copy of the run seeding; the gate
  fields are left out without saying why.
- suggestion/medium — Phase 2 §5 — Name the selecting revset alongside the
  naming template.
- suggestion/low — Phase 2 §1 — `BookmarksOn.remote` encodes the remote in
  a string.

### Test Coverage

**Summary**: The tests fit the risk and pass the mutation check. The gaps
are in durability: the state is asserted only before the read's fetch, the
SLUG is mixed up, and the filter commands use an undocumented form.

**Findings**:
- major/medium — Phase 2 §§2–3; D4 — The bookmark state is asserted before
  the read but not after the read's own fetch.
- minor/medium — Phase 2 §4 — The push test's SLUG resolves to
  `test_push.py`'s `aa-check-cli`.
- minor/medium — Success Criteria — The filter commands use an undocumented
  `-- --filter` form.
- suggestion/low — Phase 2 §3 — World's FakeGitHub serves workflow contents
  only for FakeRepository commits.

### Correctness

**Summary**: The fix is sound, and every red and green expectation traces
correctly through the code, except that the push test's wiring would fail
in the settings read because of the `SLUG` mismatch.

**Findings**:
- major/high — Phase 2 §4 — `test_push.py`'s SLUG is `aa-check-cli`, not
  `aa-check`.
- minor/high — Phase 1 Manual — "No copy of `_generated` remains" cannot be
  satisfied.
- minor/medium — Phase 2 §4 — The `WouldPush` assertion names a field
  `AttemptCommit` lacks; read the range through `plan_of`.
- minor/medium — Phase 2 §1 — An empty local side must parse as an empty
  set.
- suggestion/medium — Phase 2 §1 — `push_to` must come before `leave_on_git`
  for the same name.
- suggestion/low — Phase 2 §2 — `local.commit` builds a chain, not siblings
  on the candidate.

### Standards

**Summary**: The plan mostly follows conventions, but the `--filter` form,
the decision log format and the clashing `SLUG` depart from them.

**Findings**:
- major/medium — Success Criteria — `--filter` is passed after `--`.
- major/high — Phase 2 §§3–4 — Two module-level `SLUG` constants with
  different values.
- minor/high — D3 — The anchor is not unique.
- minor/high — D5 — Enforced at has no path and anchor; Pinned by is not
  `none`.
- minor/medium — D2–D4 — Pinned by gives descriptions, not `path::name`.
- minor/low — D1–D5 — Decided in carries parenthetical text.
- minor/medium — Phase 1 §1 — Renaming helpers edits test bodies.
- suggestion/medium — Phase 1 — Two constants name the pipeline path.
- suggestion/low — Module docstring and local imports.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-22

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness / Standards / Test Coverage**: test_push.py's SLUG is
  'aa-check-cli', not the shared experiment's 'aa-check' — Resolved (both
  tests take slug, branches and ports from `ToppedUpArm`)
- 🟡 **Standards / Test Coverage**: `--filter` is passed after `--` —
  Resolved
- 🟡 **Code Quality**: The builder's route through `Experiment` is
  unspecified — Resolved (`repository_type` and `workflow_of` parameters)
- 🟡 **Test Coverage**: Bookmark state is asserted before the read but not
  after its fetch — Resolved (asserted before and after every read)
- 🔵 **Architecture / Code Quality**: Each test composes the hybrid ports
  itself — Resolved (`ToppedUpArm.ports()`)
- 🔵 **Architecture / Code Quality**: The shared module mixes layers —
  Accepted tradeoff (D1/D2 keep them in `jj_experiment.py`; recorded in
  D2's Cost)
- 🔵 **Code Quality**: Run seeding leaves the gate fields unexplained —
  Resolved
- 🔵 **Correctness**: The `_generated` manual check is unsatisfiable —
  Resolved
- 🔵 **Correctness**: The `WouldPush` assertion field — Resolved
  (`plan_of`, single-attempt unpack)
- 🔵 **Correctness**: Empty local-bookmark parsing — Resolved
- 🔵 **Standards**: Decision log format (D1–D5) — Resolved
- 🔵 **Standards**: Renaming helpers edits test bodies — Resolved (stated
  as the only body edits)
- 🔵 **Architecture / Code Quality**: Name the selecting revset — Resolved
- 🔵 **Architecture**: `PushedAttempts` invariant — Resolved (recorded in
  What We're NOT Doing)
- 🔵 **Architecture**: Two clocks — Resolved (the builder's contract is
  stated)
- 🔵 **Correctness**: `push_to`/`leave_on_git` ordering; the
  `local.commit` chain — Resolved
- 🔵 **Test Coverage**: FakeGitHub workflows — Resolved (never read for
  completed runs; confirmed by correctness)

### New Issues Introduced

- 🔵 **Test Coverage / Correctness**: The Phase 2 filter `named_on` also
  matches two unrelated tests — fixed after this pass (narrowed to
  `named_on_git or named_on_every_remote or name_on_git or off_origin`,
  which matches no existing test)
- 🔵 **Standards**: D5's anchor is not unique — fixed (`rather than passed,
  and stop here`)
- 🔵 **Standards**: D1/D2 Why lines over 80 columns — fixed
- 🔵 **Standards**: The decision log opening differs from the template —
  fixed
- 🔵 **Code Quality**: `ToppedUpArm` keeps a second copy of the slug —
  fixed (`Experiment.slug` and `Experiment.branch`)
- 🔵 **Code Quality**: Bookmark helpers take arguments in inconsistent
  orders — fixed (commit first; `push_to` takes `remote` by keyword)
- 🔵 **Code Quality**: `BookmarksOn` string-encoded remotes — addressed
  (the plan states that it mirrors jj's own spelling)
- 🔵 **Architecture**: `_is_on_origin` left out of the named rule — fixed
  (one named revset used by both)
- 🔵 **Standards**: Two pipeline-path constants — not applied: it keeps
  the pure-jj `Experiment` free of a `push_world` dependency
- 🔵 **Code Quality**: `ToppedUpArm` still exposes `world` — not applied
  (low confidence; the tests use `ports()`)

### Assessment

No critical or major findings remain. The plan is ready to implement. The
post-pass fixes are small and mechanical. The decision log parser reports
no problems, and the frontmatter validates.
