---
type: "work-item-review"
id: "PP-959-stop-rebuilding-unchanged-inputs-review-1"
title: "Work Item Review: Stop rebuilding unchanged inputs"
date: "2026-11-29T09:57:16+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-953"
target: "work-item:PP-959"
work_item_id: "PP-959"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: ["build-system", "performance", "frontend", "rust"]
last_updated: "2026-11-30T00:16:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop rebuilding unchanged inputs

**Verdict:** REVISE

PP-959 is a precise, well-sized task. Its Requirements name exact globs,
freshness markers and the Cargo profile split. Each requirement traces to a
research row (B3, B4, B6) and to at least one acceptance criterion. The
weakness is on the staleness side of the new caching. The criteria prove that
work is skipped. They do not prove that work still runs when an input changes.
Three such gaps are major, so the verdict is REVISE. The remaining findings
are minor wording, scoping and dependency notes.

### Cross-Cutting Themes

- **The `emptyOutDir` race has no scope decision** (flagged by: completeness,
  scope, clarity, testability) — Context names the race, and the research
  counts its removal as a B3 benefit. No requirement, criterion or drafting
  note says whether this item fixes it, only avoids it on no-op runs, or
  leaves it for later.
- **The first criterion's precondition is narrower than its outcome**
  (flagged by: clarity, testability) — "no frontend change" does not exclude
  a change to the visualiser's own Rust sources, yet the outcome forbids any
  visualiser recompile.
- **"Three tasks" includes a build script** (flagged by: scope, clarity) —
  the launcher's `build.rs` is not a mise task, so the Summary mixes two
  senses of "task".
- **The launcher and release-profile edges are under-specified** (flagged by:
  clarity, testability, dependency) — the no-recompile criterion is not
  limited to non-release profiles, the release criterion checks presence and
  not currency of the SHA, and the release builds that rely on `PROFILE` are
  not named.

### Findings

#### Major

- 🟡 **Testability**: No criterion checks that `npm ci` reruns when
  `package.json` or `package-lock.json` changes
  **Location**: Acceptance Criteria
  Requirement 3 says `npm ci` runs "only when they change". The criteria
  cover the unchanged and deleted-`node_modules` cases, but not a changed
  lockfile triggering a reinstall.

- 🟡 **Testability**: Placeholder criterion omits the "newer than sources"
  precondition and is near-tautological
  **Location**: Acceptance Criteria
  The hazard in Context is a placeholder newer than the sources that makes
  mise skip the real build. "When `build:frontend` runs" assumes the very
  thing under test, so a broken freshness check would still pass.

- 🟡 **Testability**: Release metadata criterion checks only presence, not
  that the SHA is current
  **Location**: Acceptance Criteria
  An implementation that stops watching `.git/HEAD` in every profile would
  print a stale SHA in an incremental release build and still pass.

#### Minor

- 🔵 **Completeness / Scope / Clarity / Testability**: `emptyOutDir` race is
  raised in Context with no matching requirement or scope decision
  **Location**: Context / Requirements
  Skipping an unchanged build makes the race rarer. It can still happen
  whenever `build:frontend` genuinely runs.

- 🔵 **Clarity**: Launcher no-recompile criterion is not scoped to
  non-release profiles
  **Location**: Acceptance Criteria
  Release builds still react to `.git/HEAD` by design. The item never says
  whether any `mise run` lane builds the launcher with the release profile.

- 🔵 **Clarity / Testability**: First criterion's outcome is broader than its
  precondition
  **Location**: Acceptance Criteria
  The precondition also does not require the last run to have done a real,
  non-placeholder build.

- 🔵 **Testability**: "Not recompiled" outcomes give no way to observe a
  recompile
  **Location**: Acceptance Criteria
  The `measure:build` record captures task outcomes, not crate recompiles.
  Name the evidence, such as an absent `Compiling accelerator-visualiser`
  line or cargo's `fresh: true`.

- 🔵 **Testability**: "`dist/` reflects the change" has no definite outcome
  for config-only source changes
  **Location**: Acceptance Criteria
  Many edits to `tsconfig*.json` or `package.json` leave `dist/` content
  unchanged. State the outcome as freshness of `dist/.vite/manifest.json`.

- 🔵 **Testability**: Launcher criterion depends on a multi-workspace jj
  setup with no reproducible equivalent
  **Location**: Acceptance Criteria
  State the warm precondition, and give the underlying trigger: the parent
  repository's `.git/HEAD` moves.

- 🔵 **Clarity**: Local jargon and research labels used without a gloss
  **Location**: Context
  B3/B4/B6, "stub-gated `build.rs` assert", "embed-dist", "configuration" and
  "workspace" (jj or Cargo) rely on outside knowledge.

- 🔵 **Scope**: The launcher build-script change (B6) can ship and roll back
  apart from B3/B4
  **Location**: Requirements
  B6 serves the cross-workspace scenario, not the warm no-op run the Summary
  uses to justify priority. The grouping was agreed, so this is a note only.

- 🔵 **Dependency**: Overlap with sibling PP-958 (Cut Rust compile cost) is
  not captured
  **Location**: Dependencies
  PP-958 changes which configurations compile `accelerator-visualiser`, so it
  can confound the first criterion and conflict in the task definitions.

- 🔵 **Dependency**: Release builds that rely on the `PROFILE` switch are not
  named
  **Location**: Requirements
  The release and prerelease tasks, the CI release workflow and PP-954's
  local-launcher smoke test become consumers of the switch.

#### Suggestions

- 🔵 **Scope / Clarity**: Summary calls the launcher build script a "task"
  **Location**: Summary
  Use "two tasks and one build script", or name each by its identifier.

- 🔵 **Clarity**: Two warm no-op records, and the link between baseline and
  merging is implicit
  **Location**: Dependencies
  Say the 1 Nov record is the gating baseline and the 17 Nov record is only
  the source of current per-task costs.

- 🔵 **Dependency**: Final criterion relies on PP-960's harness, a macOS
  reference host and mise's skip output
  **Location**: Acceptance Criteria
  Record `measure:build` as the verification instrument, run by an operator
  after merge on a macOS host.

### Strengths

- ✅ Requirements name exact artefacts: the full `sources` glob list,
  `dist/.vite/manifest.json` and `node_modules/.package-lock.json`.
- ✅ Context explains why `dist/index.html` would fail as a freshness marker,
  so Requirement 2 and the placeholder criterion follow from it.
- ✅ Requirement 4 states the profile split in full, and Technical Notes say
  what Cargo sets `PROFILE` to.
- ✅ Each of B3, B4 and B6 maps to its own Context paragraph, requirement and
  criteria. The combined size (S + XS + S) suits one task.
- ✅ The closing criterion quotes exact `measure:build` JSON fields, which the
  17 Nov record already shows for the docs tasks.
- ✅ Context quantifies cost with figures that match the 17 Nov record
  (16.47 s and 5.08 s), and says they exclude downstream recompiles.
- ✅ Dependencies explain why nothing blocks the item. The PP-962 edge matches
  PP-962's own frontmatter. The PP-960 cold-state coupling is built into a
  requirement and a criterion.
- ✅ Technical Notes account for `cli/launcher/tests/version.rs`, the one
  consumer of the VERGEN values.
- ✅ Drafting Notes record each design choice and the alternative rejected.

### Recommended Changes

1. **Add a lockfile-change criterion** (addresses: No criterion checks that
   `npm ci` reruns)
   Given a change to `package-lock.json` or `package.json` since the last
   run, when `mise run` runs, then `deps:install:node` is not skipped and
   `node_modules/.package-lock.json` matches the new lockfile.

2. **Rewrite the placeholder criterion** (addresses: Placeholder criterion
   omits the "newer than sources" precondition)
   Given `dist/` holds only the stub placeholder, written after the latest
   change to every source, when `mise run build:frontend` runs, then the task
   is not skipped and `dist/.vite/manifest.json` exists afterwards.

3. **Make the release criterion check SHA currency** (addresses: Release
   metadata criterion checks only presence; Launcher no-recompile criterion
   is not scoped)
   Given a release build, then a new commit, when the release build reruns,
   then `accelerator version` prints the new `HEAD` SHA. Name the release
   build task. Limit the no-recompile criterion to non-release profiles, or
   state that `mise run` never builds a release launcher.

4. **Decide the `emptyOutDir` race** (addresses: `emptyOutDir` race theme)
   Either set `emptyOutDir` in the new `build` block and add a criterion, or
   state that the race remains on real-build runs and is out of scope.

5. **Tighten the frontend criteria** (addresses: First criterion's outcome is
   broader; "`dist/` reflects the change"; "Not recompiled" outcomes)
   Start the first criterion from a completed real build with no file
   changes since. State rebuild outcomes as manifest freshness. Name the
   evidence for "not recompiled".

6. **Restate the launcher trigger** (addresses: Launcher criterion depends on
   a multi-workspace jj setup)
   Give the warm precondition and the `.git/HEAD` trigger as an equivalent.

7. **Add Related entries** (addresses: Overlap with PP-958; Release builds
   that rely on `PROFILE`; Final criterion relies on PP-960's harness)
   Name PP-958, the release and prerelease tasks, PP-954, and `measure:build`
   as the post-merge verification instrument.

8. **Polish wording** (addresses: "Three tasks"; Local jargon; Two warm no-op
   records; B6 bundling)
   Say "two tasks and one build script". Gloss B3/B4/B6, the `embed-dist`
   assert and "configuration". Write "jj workspace". Explain the two records.

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: PP-959 is a precise, well-anchored work item. It names concrete
tasks, files, globs and freshness markers, and its Requirements line up
closely with its Context and Acceptance Criteria. The remaining gaps are at
the edges: an absolute launcher criterion that Requirement 4 qualifies, a
narrow precondition, the unscoped `emptyOutDir` race, and local jargon.

**Strengths**:
- Requirements name exact artefacts instead of vague properties.
- Context explains why `dist/index.html` would fail, so problem and solution
  read as one intent.
- Requirement 4 states the profile split in full; Technical Notes close the
  `PROFILE` ambiguity.
- Criteria use Given/When/Then with named tasks; the `measure:build`
  criterion quotes exact JSON fields.
- Drafting Notes record why each design choice was made.

**Findings**:
- 🔵 minor (medium) — Acceptance Criteria — Launcher no-recompile criterion
  is not scoped to non-release profiles. If any `mise run` lane builds the
  launcher with the release profile, the criterion and Requirement 4 cannot
  both hold. State that `mise run` builds only non-release profiles, or narrow
  the criterion.
- 🔵 minor (medium) — Acceptance Criteria — First criterion's outcome is
  broader than its precondition. Widen the precondition to "no source
  changes", or limit the outcome to `dist/`-triggered recompiles.
- 🔵 minor (medium) — Context — Unclear whether the `emptyOutDir` race is in
  scope. Say whether it is resolved, avoided on no-op runs only, or tracked
  elsewhere.
- 🔵 minor (medium) — Context — Local jargon and research labels used without
  a gloss: B3/B4/B6, "stub-gated `build.rs` assert", "embed-dist", "lint-only
  compiles", "configuration", and "workspace" (jj or Cargo).
- 🔵 suggestion (medium) — Summary — "Three tasks" includes something that is
  not a task; "the frontend `npm ci`" is called `deps:install:node`
  elsewhere.
- 🔵 suggestion (low) — Dependencies — Two warm no-op records, and the link
  between baseline and merging is implicit.

### Completeness

**Summary**: This task is structurally complete. Every expected section is
present with real content, and the frontmatter is fully populated. The cited
figures match the referenced record. The one gap: Context names the
`emptyOutDir` race but never resolves it as in or out of scope.

**Strengths**:
- Each rebuild trigger has its own Context paragraph, requirement and
  criteria covering both skip and rebuild paths.
- Requirements are concrete enough to start work without asking anything.
- Context quantifies cost with checkable figures.
- Every optional section is filled in or deliberately closed.
- Drafting Notes record the decisions and rejected alternatives.
- Frontmatter is complete and consistent with the body.

**Findings**:
- 🔵 minor (medium) — Context / Requirements — `emptyOutDir` race raised in
  Context with no matching requirement or scope decision. Either add a
  requirement and criterion, or state that the race is only reduced.

### Dependency

**Summary**: PP-959's dependencies are mapped well. The Blocked-by line says
why none is needed. The PP-962 edge matches PP-962's frontmatter. The PP-960
cold-state coupling is built into a requirement and a criterion. Three
couplings are implicit: PP-958, the release builds that rely on `PROFILE`,
and the `measure:build` harness and host.

**Strengths**:
- The Blocked-by entry explains why there is no blocker and gives the
  baseline path.
- The PP-962 entry states the condition for releasing the edge and matches
  PP-962 from both ends.
- The PP-960 coupling is recorded and built into Requirement 3 and a
  criterion.
- Technical Notes name `cli/launcher/tests/version.rs` and explain why it
  stays green.

**Findings**:
- 🔵 minor (medium) — Dependencies — Overlap with sibling PP-958 (Cut Rust
  compile cost, research row B2) not captured. Add a Related entry; whichever
  lands second re-checks the "no visualiser recompile" criterion.
- 🔵 minor (medium) — Requirements — Release builds that rely on the
  `PROFILE` switch are not named: release and prerelease tasks, the CI
  release workflow, and PP-954's local-launcher smoke test.
- 🔵 suggestion (high) — Acceptance Criteria — Final criterion relies on
  PP-960's harness, a macOS operator run, and mise's version-specific skip
  output.

### Scope

**Summary**: PP-959 is a well-bounded task. It groups three small changes
(S, XS, S) under one theme, and the grouping was agreed on purpose. B6 uses a
different mechanism in a different component, so it could ship alone. The
`emptyOutDir` race is not scoped in or out.

**Strengths**:
- Each requirement maps one-to-one to a research row.
- The combined size suits a single task.
- Design choices that could have widened scope were narrowed.
- Summary, Requirements and Criteria describe the same three changes.
- The item stays within one ownership domain and declares parent and blocks.

**Findings**:
- 🔵 minor (medium) — Requirements — B6 can ship and roll back apart from
  B3/B4. Consider saying in the Summary that B6 targets the cross-workspace
  scenario rather than the warm no-op measurement.
- 🔵 minor (medium) — Context — `emptyOutDir` race is described as a problem
  but not scoped in or out.
- 🔵 suggestion (low) — Summary — Summary calls the launcher build script a
  "task".

### Testability

**Summary**: PP-959 is mostly testable. Most criteria give a precondition, an
action and an observable outcome, and the closing criterion points at a
concrete `measure:build` field. The gaps are on the staleness side: no
lockfile-change rerun check, a placeholder criterion without its key
precondition, a release criterion that passes with a stale SHA, and
"not recompiled" with no named evidence.

**Strengths**:
- The closing criterion is machine-checkable against a proven record shape.
- Criteria use Given/When/Then with a concrete trigger and named task.
- The deleted-`node_modules` criterion pins the exact path.
- The `tsBuildInfoFile` survival check verifies the benefit, not only the
  mechanism.
- Drafting Notes explain why criteria avoid timing thresholds.

**Findings**:
- 🟡 major (high) — Acceptance Criteria — No criterion checks that `npm ci`
  reruns when `package.json` or `package-lock.json` changes. A `sources` set
  that never invalidates would pass every listed criterion.
- 🟡 major (high) — Acceptance Criteria — Placeholder criterion omits the
  "newer than sources" precondition and is near-tautological.
- 🟡 major (medium) — Acceptance Criteria — Release metadata criterion checks
  only presence, not that the SHA is current after a new commit. Also name
  the release build command.
- 🔵 minor (high) — Acceptance Criteria — "Not recompiled" outcomes give no
  way to observe a recompile.
- 🔵 minor (medium) — Acceptance Criteria — First criterion's precondition is
  too narrow, and does not require a prior real build.
- 🔵 minor (medium) — Acceptance Criteria — "`dist/` reflects the change" has
  no definite outcome for config-only source changes.
- 🔵 minor (medium) — Acceptance Criteria — Launcher criterion depends on a
  multi-workspace jj setup without a reproducible equivalent.
- 🔵 suggestion (low) — Context — `emptyOutDir` race is described but no
  criterion says whether it should be resolved.

## Re-Review (Pass 2) — 2026-11-29T22:51:09+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: No criterion checks that `npm ci` reruns — Resolved
  (the new criterion's "matches" wording raises a new issue below)
- 🟡 **Testability**: Placeholder criterion omits the "newer than sources"
  precondition — Resolved
- 🟡 **Testability**: Release metadata criterion checks only presence —
  Resolved
- 🔵 **Completeness / Scope / Clarity / Testability**: `emptyOutDir` race has
  no scope decision — Resolved (the follow-up has no ID yet)
- 🔵 **Clarity**: Launcher no-recompile criterion is not scoped to
  non-release profiles — Resolved
- 🔵 **Clarity / Testability**: First criterion's outcome is broader than its
  precondition — Resolved
- 🔵 **Testability**: "Not recompiled" outcomes give no way to observe a
  recompile — Resolved
- 🔵 **Testability**: "`dist/` reflects the change" for config-only changes —
  Resolved
- 🔵 **Testability**: Launcher criterion depends on a multi-workspace jj setup
  — Partially resolved (a cheaper equivalent trigger is still suggested)
- 🔵 **Clarity**: Local jargon used without a gloss — Resolved
- 🔵 **Scope**: B6 can ship apart from B3/B4 — Still present (grouping agreed;
  scope now also suggests saying the priority rationale covers B3/B4 only)
- 🔵 **Dependency**: Overlap with PP-958 not captured — Resolved (frontmatter
  edge missing, below)
- 🔵 **Dependency**: Release builds relying on `PROFILE` not named — Resolved
- 🔵 **Scope / Clarity**: Summary calls the build script a "task" — Resolved
- 🔵 **Clarity**: Two warm no-op records — Resolved
- 🔵 **Dependency**: Final criterion relies on PP-960's harness — Resolved

### New Issues Introduced

- 🟡 **Testability**: "`node_modules/.package-lock.json` matches the new
  lockfile" cannot pass if read literally — npm's hidden lockfile omits the
  root entry and uninstalled optional packages. The deleted-`node_modules`
  criterion also names no artefact.
- 🔵 **Clarity**: Which jj workspace's commit moves `.git/HEAD` is described
  three ways — Context says the main workspace; the Summary and the
  criterion say any other workspace.
- 🔵 **Clarity**: `build:frontend`'s `outputs` value is implied — Requirement
  1 never says the manifest is the only declared output.
- 🔵 **Clarity**: Requirement paths are not anchored to
  `cli/visualiser/frontend/`.
- 🔵 **Clarity**: The Summary says the churn is removed, but release-profile
  launcher rebuilds stay by design.
- 🔵 **Testability**: "tsBuildInfoFiles survive" always passes, because the
  same run's `tsc -b` recreates them.
- 🔵 **Testability**: No criterion checks that dev builds print `unknown` for
  the SHA and timestamp.
- 🔵 **Testability**: "Visible change" and "`dist/` reflects the change" have
  no defined check.
- 🔵 **Testability**: Release-profile criterion leaves the build command and
  timestamp comparison open.
- 🔵 **Completeness**: References omits the baseline record and PP-943,
  PP-954, PP-955 and PP-958.
- 🔵 **Dependency**: `relates_to` frontmatter lacks PP-960 and PP-958, and
  PP-958 does not mention the re-check rule.
- 🔵 **Dependency / Completeness**: The `emptyOutDir` follow-up item has no
  ID.
- 🔵 **Dependency**: The npm registry is an unnamed external dependency of
  the reinstall criteria.
- 🔵 **Dependency**: `test:unit:frontend-licenses` runs its own Vite build;
  the item does not say whether it shares `vite.config.ts` or writes
  `dist/` (low confidence).
- 🔵 **Clarity** (suggestion): "its output" has two possible referents in two
  criteria.
- 🔵 **Clarity** (suggestion): "The churn also feeds the IDE indexer" is
  vague.
- 🔵 **Testability** (suggestion): How to observe "is skipped" is not stated.
- 🔵 **Scope** (suggestion): The final criterion stretches completion past
  merge to an operator measurement; name who owns it.

### Assessment

All three pass-1 major findings are resolved. One new major finding remains:
the hidden-lockfile "matches" outcome cannot pass as written. With one major
finding, under the threshold of two, the work item is acceptable but could be
improved. The jj workspace wording and the implied `outputs` value are the
next most valuable fixes, because each could make a criterion pass without
testing anything.

## Re-Review (Pass 3) — 2026-11-29T23:00:27+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Hidden lockfile "matches" cannot pass — Resolved (the
  input change is still unspecified, below)
- 🔵 **Clarity**: Which jj workspace moves `.git/HEAD` — Resolved ("the
  first jj workspace" is a new loose referent, below)
- 🔵 **Clarity**: `outputs` value implied — Resolved
- 🔵 **Clarity**: Requirement paths not anchored — Partially resolved (the
  rule's wording excludes the paths it is meant to cover)
- 🔵 **Clarity**: Summary omits the release exception — Resolved
- 🔵 **Testability**: tsBuildInfo survival always passes — Resolved
- 🔵 **Testability**: No dev-build `unknown` criterion — Resolved
- 🔵 **Testability**: "Visible change" undefined — Resolved
- 🔵 **Testability**: Release command and timestamp open — Resolved (where to
  run the commands is still open, below)
- 🔵 **Completeness**: References incomplete — Resolved
- 🔵 **Dependency**: `relates_to` incomplete — Resolved (PP-943, below)
- 🔵 **Dependency / Completeness / Scope**: `emptyOutDir` follow-up has no ID
  — Still present
- 🔵 **Dependency**: npm registry unnamed — Resolved
- 🔵 **Dependency**: `test:unit:frontend-licenses` Vite build — Resolved
- 🔵 **Clarity**: "its output" — Resolved
- 🔵 **Clarity**: IDE indexer sentence — Resolved
- 🔵 **Testability**: How to observe "is skipped" — Resolved
- 🔵 **Scope**: Post-merge measurement ownership — Resolved
- 🔵 **Scope**: B6 bundled by theme only — Still present (agreed grouping)

### New Issues Introduced

- 🔵 **Dependency**: PP-943 lists PP-959 in `relates_to` and argues merge
  order is free because PP-959 does not reach a warm no-op record; PP-959
  says it does.
- 🔵 **Dependency**: CI jobs that run `deps:install:node` and
  `build:frontend` are not named; any cache of `node_modules` or `dist/`
  there could look fresh.
- 🔵 **Dependency** (low confidence): dev-build readers of the VERGEN SHA and
  timestamp, beyond `version.rs`, are not identified.
- 🔵 **Scope** (low confidence): whole-run "no recompile" criteria could pull
  in rebuild causes outside this item.
- 🔵 **Clarity**: Loose referents — "both `tsc -b` runs", "the harness",
  "the launcher criterion", "the first jj workspace".
- 🔵 **Clarity**: "then" inside Given clauses collides with the Then clause.
- 🔵 **Clarity**: The path rule's wording excludes `src/**`, `dist/...` and
  `node_modules/...`.
- 🔵 **Clarity**: The Summary's "redo work when nothing changed" framing does
  not fit B6, which removes a dependency.
- 🔵 **Testability**: The release criterion uses `cargo build --release` as a
  proxy for `build:cli:cross-compile`.
- 🔵 **Testability**: Where to build and where to run `git rev-parse HEAD` is
  unspecified across jj workspaces.
- 🔵 **Testability**: No lasting automated guard for the `PROFILE` split.
- 🔵 **Testability**: The npm skip precondition has no reference point and
  ignores mtime-only rewrites.
- 🔵 **Testability**: The reinstall version check is vacuous unless the
  change bumps a dependency consistently in both files.
- 🔵 **Clarity** (suggestion): The race sentence does not name what overlaps.
- 🔵 **Clarity** (suggestion): "its tasks" should point at `summary.tasks`
  `presence`.
- 🔵 **Testability** (suggestion): Exercise each `sources` entry once.
- 🔵 **Testability** (suggestion): Say where the pre-merge `measure:build`
  record is kept.

### Assessment

No critical or major findings remain, so the work item is ready for
implementation. The remaining findings are minor and finer-grained than in
earlier passes. The most useful are the PP-943 contradiction, the CI cache
question, the "first jj workspace" referent and the npm criteria's inputs.

## Re-Review (Pass 4) — 2026-11-29T23:17:54+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🔵 **Dependency**: PP-943 contradiction — Resolved
- 🔵 **Dependency**: CI consumers not named — Resolved
- 🔵 **Dependency**: Dev-build VERGEN readers — Resolved
- 🔵 **Scope**: Whole-run "no recompile" criteria — Partially resolved (the
  pass-3 drafting note now conflicts with the absolute criteria; raised to
  major below)
- 🔵 **Clarity**: Loose referents — Resolved
- 🔵 **Clarity**: "then" inside Given clauses — Resolved
- 🔵 **Clarity**: Path rule wording — Partially resolved (root-level files
  such as `mise.toml` are not covered)
- 🔵 **Clarity**: Summary framing for B6 — Resolved (it now omits the
  timestamp, below)
- 🔵 **Testability**: Release proxy for `build:cli:cross-compile` — Resolved
- 🔵 **Testability**: Where to build and run `git rev-parse HEAD` — Resolved
  ("parent repository" against "main jj workspace" is undefined, below)
- 🔵 **Testability**: No lasting `PROFILE` guard — Resolved
- 🔵 **Testability**: npm skip precondition — Resolved
- 🔵 **Testability**: Reinstall version check vacuous — Resolved (a
  `package.json`-only source is still untested, below)
- 🔵 **Clarity**: Race sentence, "its tasks" — Resolved
- 🔵 **Testability**: `sources` per entry, record location — Resolved
- 🔵 **Dependency / Completeness / Scope**: `emptyOutDir` follow-up has no ID
  — Still present
- 🔵 **Scope**: B6 bundled by theme only — Still present (agreed grouping)

### New Issues Introduced

- 🟡 **Testability**: The "no recompile" criteria are absolute, but the
  drafting note scopes them to `dist/` and `.git/HEAD` causes. A recompile
  for another cause fails the criterion while the note says the item still
  closes. Suggested fix: check cargo's fingerprint dirty reason.
- 🔵 **Testability**: The absent-line checks have no positive control.
- 🔵 **Testability**: No criterion fails if `package.json` is missing from
  `deps:install:node`'s `sources`.
- 🔵 **Dependency**: PP-958 has no reciprocal re-check note, and this item's
  PP-958 note omits the launcher criterion.
- 🔵 **Clarity**: The path convention does not cover `mise.toml`.
- 🔵 **Clarity**: The Summary mentions only the SHA, not the timestamp.
- 🔵 **Clarity**: Requirement 3's "its output stays inside `node_modules`"
  can be read two ways.
- 🔵 **Clarity**: "Parent repository" and "main jj workspace" are not
  defined relative to each other.
- 🔵 **Testability** (suggestion): No lasting regression guard for B3/B4.
- 🔵 **Testability** (suggestion): Name the binary path in the
  `accelerator version` criteria.
- 🔵 **Clarity** (suggestion): Name the release-profile `measure:*` tasks.
- 🔵 **Clarity** (suggestion): Say where the required mise version is
  defined.

### Assessment

Completeness found nothing. One major finding returned, and a pass-3 edit
caused it: the drafting note narrowed the "no recompile" criteria without
narrowing their wording. With one major finding, under the threshold of two,
the work item remains acceptable. The other findings are small.

## Verdict Change — 2026-11-30T00:16:20+00:00

**Verdict:** APPROVE (was COMMENT)

The reviewer approved the work item after the pass-4 findings were fixed
without a further review pass. The fixes made the no-recompile criteria
check cargo's dirty reason, added positive controls and a `package.json`-only
check, added a build-system test for the B3/B4 freshness setup, and settled
the remaining wording. The `emptyOutDir` follow-up is captured as
draft-4h880w, and PP-943 and PP-958 now carry matching notes.
