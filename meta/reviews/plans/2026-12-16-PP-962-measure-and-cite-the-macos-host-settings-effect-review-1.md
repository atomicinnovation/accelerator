---
type: "plan-review"
id: "2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect-review-1"
title: "Plan Review: Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison"
date: "2026-12-16T01:35:11+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "documentation", "safety", "usability"]
review_number: 1
review_pass: 2
tags: ["build-system", "performance", "documentation", "macos", "measurement"]
last_updated: "2026-12-16T01:49:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison

**Verdict:** REVISE

The plan is well grounded. Its claims about `comparison_report`, `provenance`,
the record schema and the jj revsets check out against the code. The split
between a tested citation checker and thin `test_contributing.py` assertions
is sound, and keeping evidence outside the workspace protects
`commit.matched`. It needs revision in three places:
- the citation checker has gaps in its rules and tests. The noise phrase is
  checked in only one direction, and no test feeds a wrong figure;
- a report-format drift can make the checker pass silently;
- the operator flow has errors. The Phase 5 restack leaves `@` off the
  stack, Phase 3 checks out the baseline under an open IDE, a retake can
  overwrite a capture, and the host's security settings are never
  restored.

### Cross-Cutting Themes

- **The Phase 5 restack leaves the working copy off the item's stack**
  (flagged by: safety, usability, correctness). `jj new` comes before
  `jj rebase -b`, so `@` ends up as a sibling of the rebased stack. The
  plan is then not in it to tick, and Phase 6 would be written without
  Phase 1's module.
- **A report-format drift fails open** (flagged by: code-quality,
  usability, architecture). Two cases:
  - `_before_noise`'s `rpartition` returns `""` when the separator is
    missing, so the figure check passes every cell. The same happens with
    the restated `" (no ratio from zero)"` literal.
  - `NOISE_WORDS` restates words the report builds from the `Noise` enum.
- **The noise phrase is checked in one direction only** (flagged by:
  correctness, test-coverage). A beyond-noise change, or a change in
  presence, that carries "not distinguishable from noise on the reference
  host" passes.
- **The ad hoc checks fall short of the citation rules** (flagged by:
  code-quality, test-coverage). The checks of the cited records sit in one
  contributing test that no synthetic test drives. Several parsing rules
  have no test demanding them.
- **Operator state and evidence are fragile across reboots** (flagged by:
  usability, safety, correctness, documentation):
  - nothing records the hand-over state;
  - a retake can overwrite a capture;
  - the run-id capture can pick up the wrong run;
  - the Phase 5 glob matches older records.
- **The host is left changed** (flagged by: safety, usability). Full Disk
  Access, paused updates and the detached Cargo project are never restored.

### Tradeoff Analysis

- **Strictness vs authorial freedom in cells**: architecture suggests
  rendering the expected rows and checking containment, rather than parsing
  and judging hand-written cells. Rendering is stricter and smaller. Judging
  follows the work item's acceptance criteria, which are phrased as "the row
  holds the report's text". Recommendation: keep judging, and close the gaps
  in its rules.

### Findings

#### Major

- 🟡 **Safety / Usability / Correctness**: The restack leaves `@` off the
  item's stack
  **Location**: Phase 5, step 3
  `jj new` and then `jj rebase -b` leave `@` as an empty sibling of the
  rebased stack, so neither the plan nor Phase 1's module is in the working
  copy.
- 🟡 **Correctness / Test Coverage**: The noise phrase is not checked "exactly
  when" the change is within noise
  **Location**: Phase 1, §1–2 (`miscitations(cell)`)
  The phrase is stripped before the remaining noise words are scanned, so a
  beyond-noise cell or a change-in-presence cell that carries it passes.
- 🟡 **Test Coverage**: No test feeds a cell whose figure is wrong
  **Location**: Phase 1, §1
  The "figure is missing" check could be deleted and every listed test would
  still pass.
- 🟡 **Code Quality**: `Citation`'s boolean flags lose the kind of change
  **Location**: Phase 1, §2 (`Citation`)
  A change-in-presence citation looks the same as a measured change beyond
  noise, so "no ×" cannot be expressed for it.
- 🟡 **Usability / Code Quality / Architecture**: A report-format change
  passes silently
  **Location**: Phase 1, §2 (`_before_noise`, `_NO_RATIO_FROM_ZERO`,
  `NOISE_WORDS`)
  A missing separator gives an empty figure, which every cell contains. The
  noise words are restated rather than derived from `Noise`.
- 🟡 **Standards**: `UncitableChange` breaks ruff N818
  **Location**: Phase 1, §2
  Tests are not exempt from pep8-naming, so `build-system:check` would fail.
  Every exception in the repo ends in `Error`.
- 🟡 **Safety / Correctness**: `jj rebase -b` moves a set nobody previews
  **Location**: Phase 5, step 3
  `-b` can carry unrelated unmerged ancestors, or planning commits that
  merged after the chosen commit.
- 🟡 **Safety / Usability**: The host's security settings are never
  restored
  **Location**: Phase 2, step 4
  Full Disk Access for Ghostty, paused security and app updates, and the
  detached Cargo project all stay in force indefinitely.
- 🟡 **Safety / Correctness**: A retake can overwrite or mislabel a capture,
  and the run id can be wrong
  **Location**: Phase 4, steps 3–5
  `tee` overwrites the capture before the rename. `ls -t | head -1` runs even
  when the session was refused.
- 🟡 **Usability**: No hand-over record carries state across reboots
  **Location**: Implementation Approach; Phase 5
  The change ids, the chosen commit, the run ids, whether Phase 3 ran and
  whether this is the stop case live nowhere known.
- 🟡 **Usability**: No gate on each record before the next condition
  **Location**: Phase 4, steps 4–5
  If an earlier record is dirty and is only found out later, every later
  session must be retaken.
- 🟡 **Usability**: Miscitation messages omit the step and the expected
  text
  **Location**: Phase 1, §2
  Every subject appears in both steps, so `wall-clock: …` does not say which
  row is wrong or what it should say.
- 🟡 **Correctness / Usability**: Phase 3 checks out the baseline after the
  IDE is open and the capture is taken
  **Location**: Phase 3, steps 2–4
  The re-indexing that follows the checkout can overlap the measured runs.
- 🟡 **Correctness**: The record bar accepts a record with failed tasks
  **Location**: Phase 4, step 5
  `measure:build` writes a record even when a task failed. The bar does not
  check `failed_tasks`.
- 🟡 **Documentation / Usability**: The hedged guidance is left unreconciled
  with the measured figures
  **Location**: Phase 6, §2
  The section says the settings "should help" and would sit next to rows that
  may be within noise.
- 🟡 **Documentation / Usability**: The "measure another Mac" pointer leads
  to a procedure that lacks this item's steps
  **Location**: Phase 6, §2; What We're NOT Doing
  `tasks/README.md` covers neither the reboot after each change nor the
  detached Cargo project, nor how to compare the records.

#### Minor

- 🔵 **Code Quality**: Steps and labels are plain strings and tuples
  (Phase 1, §2). A `ConditionStep` value would give the concept one home.
- 🔵 **Code Quality / Standards**: Failure is signalled three ways
  (Phase 1, §2). One uncitable subject aborts the whole step instead of being
  reported.
- 🔵 **Code Quality / Test Coverage**: The check of the cited records lives
  untested in one contributing test (Phase 6, §1). No synthetic test drives
  it.
- 🔵 **Architecture / Code Quality**: There are two parsers of the
  "Faster local builds" section (Phase 1, §2 and Phase 6, §1), and the
  heading constant is duplicated.
- 🔵 **Test Coverage**: A within-noise change from idle and an unjudged
  change from idle have no tests (Phase 1, §1).
- 🔵 **Test Coverage**: A failure test can pass by the wrong route unless it
  pins the reason (Phase 1, §1).
- 🔵 **Test Coverage**: Some parsing and report-lookup rules have no test
  demanding them (Phase 1, §2): three cells per row, exactly one table, and
  exactly one report line.
- 🔵 **Standards**: A test-support module that carries logic belongs in
  `tests/support/` (Phase 1). `guard_commands.py` and `artefacts.py` are the
  precedent.
- 🔵 **Standards**: `subjects(comparison)` returns changes, not subjects
  (Phase 1, §2).
- 🔵 **Documentation**: "Ratios carry over to other Macs" states an
  assumption as a fact (Phase 6, §2).
- 🔵 **Documentation / Usability**: The subject keys, "warm no-op" and the
  units are not explained for contributors (Phase 6, §2).
- 🔵 **Documentation**: 0361's existing Technical Notes go stale when the
  baseline is re-measured (Phase 7, §3).
- 🔵 **Documentation / Usability / Correctness**: The Phase 5 glob also
  matches every earlier committed `devtools` record (Phase 5, §1).
- 🔵 **Safety / Correctness**: A bare `jj abandon` after `jj new` would
  target the records change, and jj may already have abandoned the empty
  change (Phase 3, step 6).
- 🔵 **Safety**: Letting the agent run checks in Phase 4 conflicts with
  resuming it only at Phase 5 (Phase 4, §1).
- 🔵 **Usability**: The record bar prints only true or false, and errors
  when no record was kept (Phase 4, step 5).
- 🔵 **Correctness**: The phrase checks run over raw text, so re-wrapping a
  line breaks them (Phase 6, §1).

#### Suggestions

- 🔵 **Architecture**: Consider rendering the expected rows instead of
  judging hand-written cells (Implementation Approach).
- 🔵 **Architecture**: Consider splitting the citation rule from the
  Markdown reading (Phase 1).
- 🔵 **Code Quality**: The sketch has an unused `WALL_CLOCK` import, and
  `CONDITION_STEPS` is not used by the module (Phase 1, §2).
- 🔵 **Code Quality**: Split `MeasuredEffect.of` into helpers with domain
  names (Phase 1, §2).
- 🔵 **Test Coverage**: Re-check the record bar and the order in a test
  over the committed records (Phase 5).
- 🔵 **Test Coverage**: Host fields typed `str | NoReading` make the
  containment check raise an error rather than fail (Phase 6, §1).
- 🔵 **Documentation**: Record the comparability line and the commit in
  0361's Closing comparison (Phase 7, §3).
- 🔵 **Documentation**: Link the README pointer to a heading anchor
  (Phase 6, §2).
- 🔵 **Standards**: State the table's layout and that it is exempt from the
  80-column width (Phase 6, §2).
- 🔵 **Safety**: Delete a retaken record by its exact run id, and note how
  to recover it (Phase 4, step 5).
- 🔵 **Safety**: Give the evidence folder a retention rule and keep the
  plan copy fresh (Phase 2, §1).
- 🔵 **Usability**: Name screenshots so they pair with their captures
  (Phase 4, step 3).
- 🔵 **Usability**: Say that Ghostty needs a restart after Full Disk Access
  is granted, and what a denial looks like (Phase 2).

### Strengths

- ✅ Every expected cell is cut from `comparison_report`, so the document,
  the test and the tool share one vocabulary. The rendered strings, the
  `rpartition` and the `removesuffix` logic were checked against the source.
- ✅ The failure paths the committed records never reach are driven
  test-first over synthetic records, beyond what the acceptance criteria
  require.
- ✅ `Citation.of` matches the kind of change before it reads the report, so
  an uncitable kind fails naming its subject even when the report has no
  line for it.
- ✅ The commit layout (records change parented on `main`, the stack rebased
  on top) uses `measured_commit` skipping changes that touch only
  `meta/measurements/`.
- ✅ Evidence is kept outside the workspace and the scratchpad, and the plan
  says why.
- ✅ The jq record bar fails safe on `commit.matched`, and the measured
  commit is checked after the first session.
- ✅ The plan names the domain well (`MeasuredEffect`, `Citation`,
  `miscitations`) and its code sketches have no comments.
- ✅ The stop case is precise, and the plan says the condition records go
  on without the baseline.
- ✅ The plan uses jj equivalents for every `git` command in the work item,
  and each was checked to be correct.

### Recommended Changes

1. **Fix the restack** (addresses: the restack leaves `@` off the stack;
   `jj rebase -b` moves a set nobody previews). Preview the set, note the op
   id, rebase, then `jj new <rebased tip>` and check the order.
2. **Model each kind's citation rule explicitly** (addresses: `Citation`'s
   boolean flags; the noise phrase checked in one direction; a format change
   passing silently). Use per-kind required and forbidden phrases, derive
   the noise words from `Noise`, and fail loudly on a missing separator or
   suffix.
3. **Fill the test gaps** (addresses: no wrong-figure test; within-noise and
   unjudged changes from idle; failure routes; untested parsing rules; the
   untested check of the cited records).
4. **Rename the exception to `UncitableChangeError`, unify the failure
   signals, and prefix messages with the step and the expected text**
   (addresses: N818; mixed failure styles; vague messages).
5. **Harden the operator flow** (addresses: no hand-over record; no gate per
   record; the Phase 3 order; retake overwrites; run id; glob; bare abandon;
   failed tasks; host restore; diagnostics). Add a hand-over file, a gate
   after each session, safer capture and run-id commands, a restore step,
   and `failed_tasks` in the retake check.
6. **Tighten the documentation** (addresses: hedged guidance; the "measure
   another Mac" pointer; the assumption as fact; the terms; 0361 going
   stale).

## Per-Lens Results

### Architecture

**Summary**: The plan is structurally sound. The citation logic sits in a
test-support module and the harness is left alone. The main weakness is that
the expected text comes from cutting up the rendered report and from
restating its wording, and in one place that fails open.

**Strengths**: the checker is split from thin assertions; the catch-all arm
fails loud; the expected text is derived from the report; the blast radius is
small; the commit layout protects `commit.matched`; the evidence is
isolated; the stop case is well separated.

**Findings**:
- 🔵 minor (high): The noise vocabulary is restated, so the "no other noise
  words" check fails open on drift. Phase 1, §2. Derive the words from
  `Noise`, or cut the verdict from the report line.
- 🔵 minor (medium): The expected figures come from cutting up a display
  string with a restated literal. Phase 1, §2. Assert the separator and
  suffix are present before cutting.
- 🔵 minor (high): There are two independent parsers of the "Faster local
  builds" section. Phase 1, §2 and Phase 6, §1. Give one place ownership of
  the section's location.
- 🔵 suggestion (medium): Consider rendering the expected table instead of
  parsing and judging it. Implementation Approach.
- 🔵 suggestion (low): The citation rule is a build-measurement concept
  placed at the top of the test tree. Phase 1.

### Code Quality

**Summary**: The design fits the codebase. The `Citation` model loses the
kind of change in its boolean flags, failures are signalled in mixed ways,
the keys are plain strings, a slicing helper can fail silently, and one
contributing test carries untested logic.

**Strengths**: the expected cells are derived from the report; the support
module has its own tests; the kind is decided before the report is read; the
names follow the domain; frozen, slotted dataclasses match the existing
style.

**Findings**:
- 🟡 major (high): `Citation`'s boolean flags lose the kind of change it
  must judge. Phase 1, §2.
- 🔵 minor (medium): Problems are raised in some places and collected in
  others. Phase 1, §2.
- 🔵 minor (medium): Steps and labels are plain strings and tuples.
  Phase 1, §2.
- 🔵 minor (medium): `rpartition(", ")[0]` silently falls back to an empty
  figure. Phase 1, §2.
- 🔵 minor (medium): One contributing test carries a lot of untested logic.
  Phase 6, §1.
- 🔵 suggestion (medium): The heading constant is duplicated and the sketch
  has an unused import. Phase 1, §2.
- 🔵 suggestion (low): `MeasuredEffect.of` risks becoming one long parsing
  function. Phase 1, §2.

### Test Coverage

**Summary**: The layered strategy is good. Under mutation, though, the core
citation rule has holes: no wrong-figure test, the noise phrase tested in one
direction only, and branches with no test demanding them.

**Strengths**: the uncitable paths are tested; the expected cells are
literals; the fixtures are reused; every code phase is checked red first.

**Findings**:
- 🟡 major (high): No test feeds a cell whose figure is wrong. Phase 1, §1.
- 🟡 major (medium): The "exactly when" direction of the noise phrase is
  untested. Phase 1, §1–2.
- 🔵 minor (high): A within-noise change from idle and an unjudged change
  from idle have no tests. Phase 1, §1.
- 🔵 minor (medium): A failure test can pass by the wrong route unless it
  pins the reason. Phase 1, §1.
- 🔵 minor (high): Parsing and report-lookup rules have no test demanding
  them. Phase 1, §2.
- 🔵 minor (medium): The record-citation checks are only seen failing
  because the subsection is missing. Phase 6, §1.
- 🔵 suggestion (medium): The first acceptance criterion is checked only by
  one-off jq commands. Phase 5.
- 🔵 suggestion (low): `str | NoReading` host fields make the containment
  check raise an error. Phase 6, §1.

### Correctness

**Summary**: Almost every claim about the code holds: the rendered strings,
the `rpartition` and `removesuffix` logic, the jq field paths, the
provenance and the revsets. There are four substantive problems: the noise
rule is checked in one direction, the restack misplaces `@`, the Phase 3
checkout comes too late, and failed tasks are not in the record bar.

**Strengths**: the expected cells derive correctly; every `ProcessChange`
variant is handled; the provenance claims are correct; the jq paths match
the schema; the revsets are correct; the expected first line of the
comparison matches; the "before pushing" record is the right one.

**Findings**:
- 🟡 major (high): `jj new` before the rebase leaves `@` off the item's
  stack. Phase 5, step 3.
- 🟡 major (high): The noise-phrase check catches only its absence.
  Phase 1, §2.
- 🟡 major (medium): The baseline checkout switches after the reboot, the
  IDE opening and the capture. Phase 3.
- 🟡 major (medium): The record bar accepts a build with a failing task.
  Phase 4, step 5.
- 🔵 minor (medium): The run-id capture can record the wrong run. Phase 4,
  step 4.
- 🔵 minor (high): The record glob matches every earlier committed
  `devtools` record. Phase 5, §1.
- 🔵 minor (medium): The claim that merged planning commits stay where they
  are holds only for commits merged before the chosen commit. Phase 5,
  step 3.
- 🔵 minor (medium): The phrase checks run over raw text. Phase 6, §1.
- 🔵 suggestion (medium): jj abandons the empty baseline change by itself,
  so an explicit `jj abandon` fails. Phase 3, step 6.

### Standards

**Summary**: The plan follows the conventions closely. One certain break is
that `UncitableChange` lacks the `Error` suffix, which ruff N818 flags. The
other findings are smaller ones: placement, a name, the failure style and
the table layout.

**Strengths**: the vocabulary matches the work item; there are no comments;
the test style matches; the imports are idiomatic; jj is used throughout;
the frontmatter is conventional.

**Findings**:
- 🟡 major (high): `UncitableChange` breaks the `Error`-suffix rule and ruff
  N818. Phase 1, §2.
- 🔵 minor (medium): A test-support module that carries logic sits outside
  `tests/support/`. Phase 1.
- 🔵 minor (medium): `subjects(comparison)` returns changes, not subjects.
  Phase 1, §2.
- 🔵 suggestion (low): The module signals failure in three different ways.
  Phase 1, §2.
- 🔵 suggestion (low): The table's layout differs from the existing aligned
  table. Phase 6, §2.

### Documentation

**Summary**: Tying the subsection to the report through tests is a strong
guard on accuracy. The weak spots are the prose around the figures:
- the hedged lead-in;
- a pointer to a procedure that lacks the needed steps;
- an assumption stated as fact;
- unexplained terms;
- 0361's notes going stale.

**Strengths**: the figures are tied to the report; the template explains
each row; the retake list is not restated; the tests double as
documentation; the runbook says who acts.

**Findings**:
- 🟡 major (medium): The existing hedged guidance is not reconciled with the
  measured figures. Phase 6, §2.
- 🟡 major (medium): The "measure another Mac" pointer leads to a procedure
  missing this item's steps. Phase 6, §2.
- 🔵 minor (medium): "Ratios carry over" states an assumption as a fact.
  Phase 6, §2.
- 🔵 minor (medium): The subject keys and "warm no-op" are not explained.
  Phase 6, §2.
- 🔵 minor (medium): 0361's existing Technical Notes go stale when the
  baseline is re-measured. Phase 7, §3.
- 🔵 minor (medium): The verification glob also matches older records.
  Phase 5, §1.
- 🔵 suggestion (medium): Record the comparability evidence in 0361.
  Phase 7, §3.
- 🔵 suggestion (low): The pointer names a README passage that has no
  heading. Phase 6, §2.

### Safety

**Summary**: Measurement integrity is well guarded. The gaps:
- the restack leaves `@` in the wrong place, and nothing previews what
  `-b` moves;
- the host's security changes are never undone;
- a retake can overwrite a capture.

**Strengths**: the evidence sits outside the workspace and the scratchpad;
the record bar fails safe; the records change starts from `main`;
`jj diff --name-only` is checked before the restack; the exempt set is
captured before any reboot; checkboxes are not ticked during the sessions.

**Findings**:
- 🟡 major (high): After the restack, `@` is an empty sibling of the stack
  and the plan is not in it. Phase 5, step 3.
- 🟡 major (medium): `jj rebase -b` may move more than the item's commits,
  and nothing previews it. Phase 5, step 3.
- 🟡 major (high): The host's security settings are changed and never
  restored. Phase 2, step 4.
- 🟡 major (medium): A retake can overwrite or mislabel the only copy of a
  capture. Phase 4, steps 3–5.
- 🔵 minor (high): A bare `jj abandon` after `jj new <commit>` would abandon
  the records change. Phase 3, step 6.
- 🔵 minor (medium): Letting the agent run checks in Phase 4 conflicts with
  resuming it at Phase 5. Phase 4, §1.
- 🔵 suggestion (medium): Delete retaken records by their exact run id.
  Phase 4, step 5.
- 🔵 suggestion (low): The evidence folder is the only copy and has no
  retention rule. Phase 2, §1.

### Usability

**Summary**: The operator phases are clearly marked and copy-pasteable. The
weakest points are the hand-overs across reboots, the Phase 5 restack, and
failure messages that would leave a contributor guessing, or say nothing,
after a report change.

**Strengths**: who acts is clear; the evidence location is explained; the
command blocks are complete; the vocabulary is shared; the test names read
as examples; the stop case is precise.

**Findings**:
- 🟡 major (high): No hand-over record carries state across the reboots
  that end the agent's session. Implementation Approach; Phase 5.
- 🟡 major (high): After the restack, the working copy does not hold the
  plan. Phase 5, step 3.
- 🟡 major (high): There is no gate to check each record before the next
  condition. Phase 4, steps 4–5.
- 🟡 major (medium): Miscitation messages omit the step and the expected
  text. Phase 1, §2.
- 🟡 major (medium): A report-format change can make the citation check
  pass silently. Phase 1, §2.
- 🔵 minor (high): Phase 3 checks out the baseline after opening the IDE,
  and its exit step points into Phase 4. Phase 3.
- 🔵 minor (high): The record bar gives only true or false, and errors on a
  fetch-failed session. Phase 4, step 5.
- 🔵 minor (high): The record glob matches seven earlier records. Phase 5,
  step 1.
- 🔵 minor (medium): The subsection leaves the reader to interpret raw
  figures with mixed units. Phase 6, §2.
- 🔵 minor (medium): No step restores the host. Phase 2 and Phase 7.
- 🔵 suggestion (medium): The "measure another Mac" pointer stops before
  the comparison step. Phase 6, §2.
- 🔵 suggestion (medium): Screenshots have no naming convention. Phase 4,
  step 3.
- 🔵 suggestion (medium): The Full Disk Access prerequisite does not mention
  the restart, nor what a denial looks like. Phase 2.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-16T01:49:01+00:00

**Verdict:** COMMENT

All eight lenses ran again over the revised plan. Before this pass, the
work item's record bar gained `.failed_tasks == []`, and the plan's two
retake commands were merged into that one bar. Four decisions were
settled and not reviewed again:
- the record bar includes `failed_tasks`, and `tasks/README.md` is not
  changed;
- the steps for measuring another Mac stay in the subsection's pointer;
- the checker judges hand-written cells;
- no test re-checks committed records against the record bar.

The pass found no critical or major findings. It found 16 minor findings
and 11 suggestions after merging duplicates. The plan is acceptable as
it stands.

### Previously Identified Issues

- 🟡 **Safety / Usability / Correctness**: The restack leaves `@` off the
  item's stack — Resolved
- 🟡 **Correctness / Test Coverage**: The noise phrase is not checked
  "exactly when" — Resolved
- 🟡 **Test Coverage**: No test feeds a cell whose figure is wrong —
  Resolved
- 🟡 **Code Quality**: `Citation`'s boolean flags lose the kind of change —
  Resolved
- 🟡 **Usability / Code Quality / Architecture**: A report-format change
  passes silently — Resolved
- 🟡 **Standards**: `UncitableChange` breaks ruff N818 — Resolved
- 🟡 **Safety / Correctness**: `jj rebase -b` moves a set nobody previews —
  Partially resolved. The descendants preview lists `main` commits in the
  merged-planning-commit case.
- 🟡 **Safety / Usability**: The host's security settings are never
  restored — Partially resolved. The restore runs before Phase 5 and only
  on success.
- 🟡 **Safety / Correctness**: A retake can overwrite or mislabel a capture
  — Partially resolved. A refused capture does not stop the session.
- 🟡 **Usability**: No hand-over record — Resolved
- 🟡 **Usability**: No gate on each record — Resolved
- 🟡 **Usability**: Miscitation messages omit the step and expected text —
  Resolved
- 🟡 **Correctness / Usability**: Phase 3 checks out the baseline late —
  Resolved
- 🟡 **Correctness**: The record bar accepts failed tasks — Resolved, in
  the plan and in the work item
- 🟡 **Documentation / Usability**: The hedged guidance is unreconciled —
  Partially resolved. Where the warm no-op caveat goes is unclear.
- 🟡 **Documentation / Usability**: The "measure another Mac" pointer lacks
  steps — Resolved
- 🔵 **Code Quality**: Steps and labels are plain strings — Partially
  resolved. The table is still keyed by strings.
- 🔵 **Code Quality / Standards**: Failure is signalled three ways —
  Resolved
- 🔵 **Code Quality / Test Coverage**: The record checks live untested in
  one contributing test — Resolved for records. The check across steps
  is still there.
- 🔵 **Architecture / Code Quality**: Two parsers of the section —
  Partially resolved. The heading has one home, but the span does not.
- 🔵 **Test Coverage**: within-noise and unjudged changes from idle —
  Resolved
- 🔵 **Test Coverage**: failure tests pin their reason — Resolved
- 🔵 **Test Coverage**: untested parsing rules — Resolved
- 🔵 **Standards**: test-support placement — Resolved
- 🔵 **Standards**: `subjects` name — Resolved
- 🔵 **Documentation**: "Ratios carry over" as fact — Resolved
- 🔵 **Documentation / Usability**: unexplained terms — Resolved
- 🔵 **Documentation**: 0361's notes go stale — Resolved
- 🔵 **Documentation / Usability / Correctness**: Phase 5 glob — Resolved
- 🔵 **Safety / Correctness**: bare `jj abandon` — Resolved
- 🔵 **Safety**: agent checks in Phase 4 — Resolved
- 🔵 **Usability**: record bar diagnostics — Resolved
- 🔵 **Correctness**: phrase checks over raw text — Resolved
- 🔵 Suggestions: all resolved, except rendering the table and
  re-checking the record bar in a test, which are declined by the
  settled decisions

### New Issues Introduced

#### Minor

- 🔵 **Architecture / Code Quality**: The section's span is still found in
  two places (`_measured_effect_in` and `_host_settings_prose`), and the
  prose is flattened twice.
- 🔵 **Architecture / Code Quality**: `record_miscitations` also checks
  prose phrases that depend on no record.
- 🔵 **Code Quality / Architecture**: The check across steps (which steps
  exist, and judging each one) sits in the thin contributing test. It
  stops at the first failing step, and no synthetic test drives it.
- 🔵 **Correctness / Usability / Architecture**: An unknown record label
  raises a bare `ValueError` from `HostSettings(label)` instead of a
  reasoned failure.
- 🔵 **Code Quality / Correctness / Test Coverage**: The pointer that
  regenerates the rows is mixed into the miscitation list. It breaks the
  message prefix, contradicts `== []` if appended unconditionally, and no
  test demands it.
- 🔵 **Test Coverage**: Some rules have no test that fails when they are
  removed: "from idle" being required, noise words being forbidden on a
  change from idle beyond noise, and other noise words in a cell within
  noise.
- 🔵 **Correctness**: Figure containment is unanchored, so a first median
  with an extra leading digit passes.
- 🔵 **Correctness**: The descendants preview in Phase 5 necessarily
  lists `main` commits in the merged-planning-commit case it allows.
- 🔵 **Correctness**: The preflight reads `hostname -s`, while the
  harness records `scutil --get LocalHostName`.
- 🔵 **Correctness**: Nothing checks that the re-measured baseline's
  `commit.id` starts with `007b2dd6`.
- 🔵 **Documentation**: Phase 6, §3 does not say whether the warm no-op
  caveat goes into `CONTRIBUTING.md`, or where.
- 🔵 **Documentation**: The takeaway sentence repeats figures that no
  test checks.
- 🔵 **Safety**: A refused capture does not stop step 4, which then
  stamps the voided capture with the new run id.
- 🔵 **Safety / Usability**: The host is restored before Phase 5's checks
  and only on success, and `host-before.txt` lacks the Cargo state.
- 🔵 **Safety**: The restack preview does not show bookmarks, so it could
  rewrite a commit that carries another item's bookmark.
- 🔵 **Usability**: The "measure another Mac" pointer passes `--keep`
  without saying that the records join the contributor's change.

#### Suggestions

- 🔵 **Code Quality**: `_noise_rule`'s anonymous pair is unpacked two
  different ways.
- 🔵 **Test Coverage**: The step tests may never show that rows are
  chosen by their step.
- 🔵 **Documentation**: Tie "the reference host" to `engywook`, and
  explain the ratio and noise.
- 🔵 **Documentation**: Say that per-process CPU is a lower bound.
- 🔵 **Documentation**: In the stop case, 0361's pending-comparison
  sentence is left unchanged.
- 🔵 **Standards**: The plan's `last_updated` was not bumped.
- 🔵 **Safety**: Abandon the baseline change by the id noted in
  `handover.md`.
- 🔵 **Usability**: Make the offered row a valid citation, and fill the
  regeneration pointer with the record paths.
- 🔵 **Usability**: Capture `$run_id` once instead of having it re-typed.
- 🔵 **Usability**: The README link lands far above the passage it names.
- 🔵 **Correctness**: Check comparability with the previous record in the
  per-session gate.

### Assessment

The plan is in good shape. Every major finding from pass 1 is resolved,
or narrowed to a minor follow-up. What remains is a set of small
cohesion seams in the checker, a few missing tests, and some sharper
operator steps. None of it calls for a design change. All of the
remaining findings are mechanical, so they are applied to the plan after
this pass.
