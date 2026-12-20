---
type: "work-item-review"
id: "draft-bp3vee-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail-review-1"
title: "Work Item Review: Lanes that run dev binaries from cargo's output path fail during concurrent builds"
date: "2026-12-20T19:46:31+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-bp3vee"
work_item_id: "draft-bp3vee"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 7
tags: []
last_updated: "2026-12-20T21:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Lanes that run dev binaries from cargo's output path fail during concurrent builds

**Verdict:** REVISE

The bug report is well grounded. It explains the cargo unlink-and-relink
mechanism, lists every bare-path reader by file and line, and points to an
existing remedy, so the scope is coherent and the item is complete for its
kind. It falls short on verification. The reproduction and the end-to-end
criterion both depend on timing. The guard criterion does not say what the
guard must catch or must leave alone. The task-side claim's lifetime and
failure mode are not criteria. Dependencies leave out the parent epic's
baseline gate and the sibling items that change how much the lanes overlap.

### Cross-Cutting Themes

- **Timing-dependent verification** (flagged by: testability, scope,
  completeness) — Three green runs on a "loaded machine" neither proves the
  fix nor stays within this bug: other flakes can fail a run, and an unfixed
  race can pass three runs.
- **Relationship to PP-1024's named flakes** (flagged by: scope, dependency)
  — PP-1024 lists "lexer-differential control" and "entrypoint cold cache"
  flakes, which touch the same files. The item does not say whether they are
  the same failure.
- **"Claim helpers" boundary** (flagged by: clarity, testability) — It is
  unclear whether the new task-side claim counts as one of the claim helpers
  the guard accepts, and whether it fails with the same message.

### Findings

#### Critical

None.

#### Major

- 🟡 **Testability**: The end-to-end criterion depends on timing and cannot
  show the race is gone
  **Location**: Acceptance Criteria
  Three clean runs are likely even with the bug present, and "loaded" cannot
  be set up the same way twice.
- 🟡 **Testability**: The reproduction steps do not trigger the bug reliably
  **Location**: Requirements
  No step forces the gap, so nobody can reliably watch the bug occur before
  the fix.
- 🟡 **Testability**: The guard criterion lacks completeness and
  false-positive conditions
  **Location**: Acceptance Criteria
  One detected reader is enough to make the guard red. Nothing requires it to
  catch the whole inventory or to leave the stub launchers alone.
- 🟡 **Testability**: The task-side claim's lifetime and failure mode are not
  acceptance criteria
  **Location**: Acceptance Criteria
  A task-side claim could delete its copy before the child process uses it,
  or crash with a traceback, and still pass every criterion.
- 🟡 **Scope**: The three-green-runs criterion makes this item depend on
  flakes it does not own
  **Location**: Acceptance Criteria
  Unrelated flakes tracked in PP-1024 can fail a whole run.
- 🟡 **Dependency**: The parent epic's baseline-inventory gate is not
  reflected in "Blocked by: none"
  **Location**: Dependencies
  PP-1014 holds every improvement except [1] and [2] until PP-1027 records the
  baseline. The item says neither that it waits nor why it is exempt.

#### Minor

- 🔵 **Clarity**: The hooks lane is described as already using the remedy,
  yet one of its tests is listed as a reader to migrate
  **Location**: Context
- 🔵 **Clarity**: "The first two" and "the other two" point to the wrong
  items
  **Location**: Drafting Notes
- 🔵 **Clarity**: "These two lanes" has two plausible referents
  **Location**: Technical Notes
- 🔵 **Clarity**: "Uplift" is used without being defined
  **Location**: Assumptions
- 🔵 **Clarity**: The scope of "claim helpers" and its failure message are
  unclear once a task-side claim is added
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: The reproduction omits the environment and the observed
  error output
  **Location**: Requirements
- 🔵 **Scope / Dependency**: Possible overlap with flakes PP-1024 already
  names
  **Location**: Dependencies
- 🔵 **Dependency**: Siblings that change lane concurrency or the
  pytest-driven builds are not named (PP-1021, PP-1041, PP-1016)
  **Location**: Dependencies
- 🔵 **Testability**: The first criterion does not say how each reader is
  checked
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: The Open Questions heading is present but empty
  **Location**: Open Questions
- 🔵 **Clarity**: "Under load" is defined against wording the criterion does
  not use
  **Location**: Drafting Notes
- 🔵 **Clarity**: It is unclear whether "each binary it claims is in
  DEV_BUILD_NAMES" is a constraint or a statement of fact
  **Location**: Requirements
- 🔵 **Dependency**: PP-954 is in relates_to and References but not in
  Dependencies
  **Location**: Dependencies
- 🔵 **Dependency**: The root cause relies on cargo's uplift behaviour, which
  is not recorded as an external dependency
  **Location**: Assumptions
- 🔵 **Scope**: The task-side claim is the largest piece that could be split
  off
  **Location**: Technical Notes
- 🔵 **Testability**: The override criterion could state an observable that
  rules out claiming
  **Location**: Acceptance Criteria

### Strengths

- ✅ A single root cause and a single remedy tie every requirement together.
- ✅ The reader inventory names exact files and line ranges, so it is a closed
  list rather than an open-ended "every lane".
- ✅ Context explains the mechanism precisely and names the two lanes that
  trigger it.
- ✅ Overrides are stated the same way in Requirements and Acceptance Criteria.
- ✅ The Assumptions exclude look-alike stub launcher paths, and the Technical
  Notes say why the narrower alternative was rejected.
- ✅ Tests come first: the guard test and per-reader tests are red before the
  fix.

### Recommended Changes

1. **Replace the timing-dependent verification with deterministic checks**
   (addresses: end-to-end criterion, reproduction, three-green-runs scope).
   Add a reproduction that forces the gap by moving a binary away briefly.
   Make each migrated reader's test assert that it resolves to a claimed copy,
   and that each claim retries through a simulated gap. Narrow the full-run
   criterion to "no 'No such file or directory' from a `cli/target/debug/`
   binary".
2. **Tighten the guard criterion** (addresses: guard completeness, the
   claim-helpers boundary). The guard must report every inventory entry on
   `main` and nothing for the excluded paths. Name the claim helpers it
   accepts, including the task-side one.
3. **Add criteria for the task-side claim** (addresses: task-side lifetime and
   failure mode). Its copy must still exist when the child process exits. A
   timeout must fail with a task error that names the path and prints no
   traceback.
4. **Settle the dependencies** (addresses: baseline gate, PP-1024 overlap,
   siblings, PP-954). State why this fix is or is not under the baseline gate.
   Record the PP-1024 overlap check. Name PP-1021, PP-1041, PP-1016 and
   PP-954.
5. **Clarity fixes** (addresses: the clarity minors). Define "uplift", fix the
   positional references, and say the hooks lane uses the remedy only in part.

## Per-Lens Results

### Clarity

**Summary**: The item is clear overall. The remaining problems are small:
ambiguous referents, the hooks lane being both covered and not covered, and
some drift in terms.

**Findings**: Five minor findings (hooks lane described inconsistently,
positional referents, "these two lanes", undefined "uplift", unclear
claim-helper scope) and two suggestions ("under load" wording, the
DEV_BUILD_NAMES intent).

### Completeness

**Summary**: The item is thorough for a bug report. The only gaps are that the
reproduction gives no environment or error excerpt, and Open Questions is
empty.

**Findings**: One minor finding (reproduction environment) and one suggestion
(empty Open Questions).

### Dependency

**Summary**: The fix is inside one repository and needs no new upstream work.
The Dependencies section does not mention the parent epic's baseline gate or
the sibling items that change how much the lanes overlap.

**Findings**: One major finding (baseline gate), two minor findings (PP-1024
overlap, concurrency siblings) and two suggestions (PP-954, cargo toolchain
assumption).

### Scope

**Summary**: The item is a coherent, right-sized bug. The end-to-end criterion
ties completion to flakes this item does not own, and it may overlap with
PP-1024.

**Findings**: One major finding (three-run criterion), one minor finding
(PP-1024 overlap) and one suggestion (a possible split).

### Testability

**Summary**: The item is mostly testable. The race-dependent reproduction and
criterion cannot show the bug before the fix or its absence after it. Guard
completeness and the task-side claim behaviour are not criteria.

**Findings**: Four major findings (end-to-end criterion, reproduction, guard
conditions, task-side claim), one minor finding (how each reader is checked)
and one suggestion (override observable).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: End-to-end criterion depends on timing — Resolved
  (narrowed to a smoke check for this failure only; the proof moved to
  per-reader and simulated-gap tests)
- 🟡 **Testability**: Reproduction does not trigger the bug reliably —
  Partially resolved (a forced reproduction was added, but it relies on a
  manual one-second window)
- 🟡 **Testability**: Guard criterion lacks completeness and false-positive
  conditions — Resolved
- 🟡 **Testability**: Task-side claim lifetime and failure mode not
  criteria — Resolved
- 🟡 **Scope**: Three-run criterion depends on flakes the item does not own
  — Resolved
- 🟡 **Dependency**: Parent epic's baseline gate not reflected — Resolved
  (exemption argued in Dependencies)
- 🔵 Clarity, completeness and dependency minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: The forced reproduction depends on an unstated timing
  window and may not fail on `main`. It also runs through mise, whose
  `build:cli:dev` dependency would restore the binary.
- 🟡 **Dependency**: The `blocks` edges to PP-1021 and PP-1041 are not
  recorded on those items. The reason given for blocking PP-1021 (sharding)
  is weak.
- 🔵 **Dependency / Scope**: Ownership and ordering of the PP-1024 flake
  reconciliation are unclear.
- 🔵 **Clarity**: "Bare" carries two meanings. The `accelerator_env()`
  overlay goes by several names. The guard's "through a claim helper" rule
  is not defined in source terms. [1] and [2] are unexplained.
- 🔵 **Testability**: The path forms the guard must detect are not stated.
  The three-run check does not say how early stops count. The override
  observable is vague. The forced reproduction does not name both
  conformance binaries.
- 🔵 **Completeness**: The observed failures are not itemised.
  `CLAIM_TIMEOUT_SECONDS` is not stated.
- 🔵 **Scope**: The contingent split does not divide the criteria between its
  halves.

### Assessment
The item is much stronger. The two remaining majors have to be fixed before
it is ready: make the reproduction deterministic, and settle the blocks edges.

## Re-Review (Pass 3) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: The forced reproduction depends on a timing window —
  Resolved (the binary stays absent and the suite runs without mise)
- 🟡 **Dependency**: The blocks edges are not recorded on the other items —
  Resolved (`blocks` is the canonical side; PP-1021 was moved to Related
  with a reason)
- 🔵 Clarity, completeness, scope and dependency minors from pass 2 — Mostly
  resolved

### New Issues Introduced
- 🟡 **Testability / Clarity**: The expected guard finding count on `main`
  is ambiguous, because several inventory entries hold more than one path
  expression.
- 🟡 **Testability**: The three-run smoke check cannot tell a fixed build
  from a broken one.
- 🟡 **Clarity**: The guard's exemption for files that define a claim helper
  changes with the fix, and could exempt the `accelerator_env()` overlay's
  file.
- 🔵 **Testability**: How a test sees the resolved binary is not stated. The
  task-side timeout is checked only by a manual run. The PP-1024
  reconciliation has no rule for deciding it.
- 🔵 **Clarity**: "This epic", "[1]/[2]" and "reader" are used before they are
  defined. The Requirements' allow-list does not mention the
  temporary-directory exemption.
- 🔵 **Scope / Dependency / Completeness**: The guard's breadth, the
  cross-item acceptance criterion, the PP-1024 ordering, the exemption being
  recorded only here, and the forced reproduction covering only two lanes.

### Assessment
The fixes are local: list the exact guard findings, pin the exempt files,
add a stress reproduction, and make the smoke check explicitly non-proving.

## Re-Review (Pass 4) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability / Clarity**: Guard finding count ambiguous — Resolved
  (eight findings listed by file and line)
- 🟡 **Testability**: Three-run smoke check cannot tell fixed from broken —
  Resolved (labelled as a smoke check; a stress reproduction was added)
- 🟡 **Clarity**: Guard exemption set changes with the fix — Resolved (the
  exempt files are named, and the shared core moves to `tasks/shared/`)
- 🔵 The pass 3 minors (lookup observation, task-side timeout test,
  reconciliation evidence, referents) — Resolved

### New Issues Introduced
- 🟡 **Testability**: The guard fixtures omit the aliased, segment-split form
  that `tasks/test/helpers.py:35` and `:44` use.
- 🟡 **Testability**: The stress reproduction has no baseline on `main`, so
  zero failures after the fix may prove nothing. Its loop is not the dev
  build.
- 🔵 **Testability**: How "no traceback", "directory removed" and "only
  after the timeout" are observed is not stated. "Red on `main`" is met
  trivially because the lookups do not exist yet. The smoke-check rerun rule
  is unbounded.
- 🔵 **Clarity**: Where the task-side claim and the timeout constant live.
  Who counts as "the caller" for overrides. "Invoking process". "Task
  error".
- 🔵 **Dependency / Scope / Completeness**: PP-1024 is related only by prose.
  The gate exemption is not recorded on the epic. CI log retention. The
  stress outcome is predicted, not observed. The PP-1024 criterion edits
  another item.

### Assessment
Two testability gaps remain. Both are fixed by adding fixture cases and a
recorded baseline.

## Re-Review (Pass 5) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Guard fixtures omit the aliased, segment-split form —
  Resolved
- 🟡 **Testability**: Stress reproduction has no baseline — Partially
  resolved (a baseline was added, but with no cap)
- 🔵 The pass 4 minors (observation methods, red-on-path, rerun cap,
  module location, override chain) — Resolved

### New Issues Introduced
- 🟡 **Clarity / Testability**: The claimed-copy lifetime criterion mixes up
  the child and the claiming process, and its test checks the wrong one.
- 🟡 **Testability**: The stress baseline has no limit, and a zero-failure
  result after the fix has little statistical power.
- 🟡 **Testability**: The subprocess timeout test has no seam for making the
  binary absent without touching the real `cli/target/`.
- 🟡 **Dependency**: The ordering on PP-1024 is recorded only as Related.
- 🔵 **Clarity**: What counts as one reader; guard fixtures versus the
  fixture exemption; pronouns; the gate's terms.
- 🔵 **Testability**: `time` measures the whole run, not each test. The
  actual result on `main` is not stated for conformance. Overrides are not
  isolated. The guard could flag its own test sources.
- 🔵 **Dependency / Scope / Completeness**: CI log retention; the inventory is
  pinned to `main`; the gate exemption is unconfirmed; the guard could be a
  separate deliverable.

### Assessment
These are local gaps in how the criteria are specified. Fixed by naming the
processes, demoting the stress run to supporting evidence, adding a
target-directory seam, and making PP-1024 a scoped `blocks` edge.

## Re-Review (Pass 6) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Testability**: Claimed-copy lifetime — Resolved (task
  process and child are named, and there is one check for each lifetime)
- 🟡 **Testability**: Stress baseline has no limit — Resolved (demoted to
  supporting evidence, capped at 320 runs)
- 🟡 **Testability**: No seam for the subprocess timeout test — Resolved
  (the target directory and timeout are parameters; no test touches the real
  `cli/target/`)
- 🟡 **Dependency**: The ordering on PP-1024 is recorded only as Related —
  Resolved (a scoped `blocks` edge)

### New Issues Introduced
- 🟡 **Testability**: The rule that each failing research test takes at
  least 5 seconds conflicts with fixture caching.
- 🟡 **Testability**: The guard proves the inventory complete only for paths
  rooted at `REPO_ROOT`, and that limit is not stated.
- 🟡 **Dependency**: "Blocked by: none" rests on an unconfirmed reading of the
  baseline gate, while Open Questions says None.
- 🔵 **Clarity**: The conformance case actually fails in the overlay. The
  overlay's lookup is worded as a path. The fixture allowance. Who removes
  the claimed copy.
- 🔵 **Testability / Scope / Dependency**: The override pairs are not listed.
  The smoke check's discriminating power. The open-ended "derived from"
  exemption. The PP-1024 split. The refactor of the pytest-side helpers.

### Assessment
Fixed by making the timing rule apply to the first test only, naming the
repository root names (with a recorded search showing nothing else reads
cargo's output), listing the override pairs, and raising the gate exemption
as an Open Question. The smoke criterion stays: it was a coordinator
requirement.

## Re-Review (Pass 7) — 2026-12-20

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Per-test timing conflicts with fixture caching —
  Resolved (only the first test that needs the binary must wait)
- 🟡 **Testability**: Limit of the guard's completeness not stated —
  Resolved (the repository root names are listed, and a search recorded on
  2026-12-20 shows no other reader of cargo's output)
- 🟡 **Dependency**: The gate exemption is unconfirmed — Resolved (raised
  as an Open Question with its conditional blocker; later widened to
  PP-1020, PP-1027 and PP-1015)

### New Issues Introduced
None critical or major. Minor items remain, some fixed after this pass:
- 🔵 **Clarity**: The conformance criterion spoke of failing tests that never
  run — fixed. What remains in `tests/support/artefacts.py`. One lookup per
  binary for the hooks test. The stress stopping rule.
- 🔵 **Testability**: The smoke check's discriminating power (kept as a
  coordinator requirement). Red evidence can only be checked once. The
  `Path(...)`/`.joinpath` forms. Unknown names in the task-side claim.
- 🔵 **Dependency**: The PP-1024 edge's breadth and split — noted. PP-1029
  log expiry — noted. The gate question's breadth — widened. The guard
  constraint is recorded only on this side.
- 🔵 **Scope**: The pytest-side and task-side work could be separate
  increments. The shared-module refactor reaches existing callers. The
  PP-1024 reconciliation is bookkeeping.

### Assessment
The item is ready for implementation. The remaining minors can be settled
during planning.
