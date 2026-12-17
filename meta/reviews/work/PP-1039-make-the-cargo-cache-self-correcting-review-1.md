---
type: "work-item-review"
id: "PP-1039-make-the-cargo-cache-self-correcting-review-1"
title: "Work Item Review: Make the cargo cache self-correcting"
date: "2026-12-17T10:41:07+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1039"
work_item_id: "PP-1039"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 7
tags: ["build-system", "ci", "caching", "rust-cache"]
last_updated: "2026-12-17T12:57:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Make the cargo cache self-correcting

**Verdict:** REVISE

PP-1039 is a complete, evidence-rich story. Its Context, ownership split
with PP-1017 and PP-1028, Blocks list and rejected alternatives are
strong, and nearly every criterion is in precondition/outcome form. It
needs revision for five major findings: the headline time saving cannot
fail, the guard's destructive `main` branch and its adoption by every
cargo build have no verification route, the "narrow key fragment" is
undefined, and the heavy recompile guard is bundled into an urgent
item that blocks five others.

### Cross-Cutting Themes

- **What the item is judged against** (flagged by: testability,
  completeness, clarity) — the time saving is only "recorded", the
  reference lanes and runs are not named, and the baseline sentence
  sits on the crate-count criterion.
- **The recompile guard** (flagged by: scope, testability, dependency,
  clarity) — it is the largest part of the item, has no verification
  route for its `main` branch, has no check that every cached build
  uses it, overlaps PP-1017's eviction ownership, and depends on
  rust-cache's internal key-prefix format.
- **The one-off purge** (flagged by: dependency, testability, clarity)
  — no actor, no order relative to the merge, and a cutoff ("before
  the fix") that is not checkable.
- **The `include-flate-compress` patch removal** (flagged by:
  completeness, scope) — a separate change that the Summary and
  Context do not mention.
- **Behaviour before PP-1017 lands** (flagged by: scope, clarity) —
  "only `main` saves the cache" is PP-1017's future state, and the
  guard's standing deletion is eviction that Context gives to PP-1017.

### Findings

#### Major

- 🟡 **Testability / Completeness / Clarity**: Promised time saving has
  no pass/fail criterion
  **Location**: Acceptance Criteria
  The only saving criterion says the saving "is recorded", which any
  value meets. The reference lanes and runs are not named, and the
  baseline-run sentence sits on the crate-count criterion.
- 🟡 **Testability**: No verification route for the guard's
  fail-and-purge behaviour on `main`
  **Location**: Acceptance Criteria
  The item does not say whether unit tests with fixture cargo JSON and
  a fake cache client, or a staged CI run, verify the destructive
  branch.
- 🟡 **Testability**: Nothing verifies that every cached cargo build
  uses the guarded helper
  **Location**: Requirements
  No test fails when a task in a cached job calls cargo directly, so a
  bypass makes the guard silent.
- 🟡 **Scope**: Recompile guard bundled with the urgent key fix it
  could follow
  **Location**: Requirements
  Requirements 1, 2 and 6 deliver the saving. Requirements 3–4 are a
  separate detector that could hold back the urgent fix and its five
  blocked items.
- 🟡 **Clarity**: "Narrow key fragment" is undefined
  **Location**: Requirements
  The item does not say which rust-cache input carries the pin hashes,
  or whether the llvm-cov and tool pins form one fragment.

#### Minor

- 🔵 **Dependency / Testability / Clarity**: The one-off purge has no
  actor, order or checkable cutoff
  **Location**: Requirements
  If the purge runs before the merge, `main` saves new pre-fix entries
  and "no entry saved before the fix remains" fails.
- 🔵 **Completeness / Scope**: Patch removal is absent from Summary and
  Context
  **Location**: Summary / Context
  Requirement 5 is a separate, security-motivated dependency upgrade
  that shares review and rollback with the key fix.
- 🔵 **Scope**: Guard's automatic deletion overlaps PP-1017's ownership
  of eviction
  **Location**: Context
  Standing deletion on `main` is eviction, not a one-off purge.
- 🔵 **Clarity**: "Key prefix" collides with rust-cache's `prefix-key`
  **Location**: Requirements
  Read as `prefix-key`, the guard would delete every Rust entry on
  `main`.
- 🔵 **Dependency**: The guard depends on rust-cache's internal
  key-prefix format
  **Location**: Technical Notes
  A rust-cache upgrade, for example to pick up PR #395, could silently
  stop the prefix from matching.
- 🔵 **Dependency**: Later items that must adopt the helper and pass the
  workflow test are not listed
  **Location**: Dependencies
  PP-1026, PP-1023 and PP-1028 add or reorder rust-cache steps or cargo
  builds.
- 🔵 **Clarity**: Named exception is a task in one place and a variable
  in another
  **Location**: Requirements
  The scope of the test's allow-list differs between the two readings.
- 🔵 **Clarity**: Unclear whether the `check-architecture` nightly
  install step exists or must be added
  **Location**: Requirements
  Requirement 1 reads as present state; Assumptions read as a change.
- 🔵 **Clarity**: Mixed terms for the crates and builds the guard checks
  **Location**: Requirements
  Third-party, registry and `registry|git|sparse` crates; three names
  for checked builds; two message-format flags.
- 🔵 **Clarity**: "Only `main` saves the cache" contradicts the item's
  place before PP-1017
  **Location**: Drafting Notes
  Pull requests may still save entries when this item merges.
- 🔵 **Clarity**: Epic-defined terms and `#292` used without a pointer
  **Location**: Summary / Context
  CI timing tool, reference runs, cache plan, ledger, ranked-list [1];
  `#292` sits next to upstream rust-cache numbers.
- 🔵 **Testability**: Workflow test's set of hashed variables is
  open-ended
  **Location**: Requirements
  "The other variables rust-cache hashes" is not listed.
- 🔵 **Testability**: Zero-recompile criterion has no sample or lane
  scope
  **Location**: Acceptance Criteria
  One green ubuntu run could satisfy it.
- 🔵 **Testability**: Toolchain-in-key criterion covers only
  `check-architecture`
  **Location**: Acceptance Criteria
  No check that the stable toolchain is installed before rust-cache in
  other jobs.

#### Suggestions

- 🔵 **Clarity**: "The user" in Dependencies is an unnamed actor
  **Location**: Dependencies
- 🔵 **Dependency**: The writable-cache blocker omits the expected
  read-only window (22–28 December)
  **Location**: Dependencies
- 🔵 **Dependency**: The baseline relies on reference-run logs that
  expire in mid-February 2027 unless PP-1029 archives them
  **Location**: Acceptance Criteria

### Strengths

- ✅ Context gives specific evidence: rust-cache issue #268, the
  unreleased PR #395, no re-save on an exact match, and the 1-against-667
  crate comparison.
- ✅ The ownership split with PP-1017 and PP-1028 is explicit.
- ✅ The Blocks list matches the epic's "after [1]" edges exactly.
- ✅ Concrete referents throughout: manifest sections, pins, run IDs,
  versions and file paths.
- ✅ Nearly every acceptance criterion has a precondition and an
  observable outcome; both guard exemptions have their own criteria.
- ✅ The guard's detection rule is given as an exact `jq` filter.
- ✅ Requirement 6 turns key correctness into a lasting regression test.
- ✅ External preconditions (writable cache, `actions: write`) and the
  ledger fallback are recorded.
- ✅ Rejected alternatives and user decisions are recorded with reasons.

### Recommended Changes

1. **Decide whether to split the guard** (addresses: Recompile guard
   bundled; overlap with PP-1017's eviction)
   Either move Requirements 3–4 and their criteria to a sibling story
   under PP-1014, or keep them and state in Context that this item owns
   guard-triggered deletion.
2. **Give the time saving a pass condition** (addresses: Promised time
   saving has no pass/fail criterion; baseline-run sentence; reference
   lanes)
   Name the lanes and runs, move the baseline sentence to the
   measurement criterion, and state the threshold or that the epic's
   decision rule applies.
3. **Add verification for the guard** (addresses: No verification route
   for `main`; nothing verifies helper adoption)
   Require unit tests of the helper for each branch, with fixture cargo
   JSON and a fake cache client. Add a Requirement 6 case that fails
   when a cached-job task calls cargo directly.
4. **Define the key fragment and the deletion prefix** (addresses:
   "Narrow key fragment" undefined; "key prefix" collision; internal
   key-prefix format)
   Name the rust-cache input that carries the pins. Give the deletion
   prefix its own name. Record that it is tied to the pinned rust-cache
   version.
5. **Pin down the purge** (addresses: one-off purge actor, order and
   cutoff)
   Name who runs it, when relative to the merge, and give a checkable
   cutoff.
6. **Mention the patch removal in Summary and Context**, or move it to
   its own task (addresses: Patch removal absent).
7. **Tidy terminology** (addresses: named exception; mixed crate and
   build terms; nightly-install step; "only `main` saves"; epic terms
   and `#292`; open-ended variable list)
8. **Tighten the minor criteria and dependencies** (addresses:
   zero-recompile scope; toolchain-in-key scope; consumers PP-1026,
   PP-1023, PP-1028; read-only window; expiring logs; unnamed actor)

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: Dense but mostly precise, with concrete referents and
defined mechanism jargon. Problems remain with "narrow key fragment",
"key prefix", the scope of a named exception, the `check-architecture`
nightly step, and shifting terms for crates, builds and reference lanes.

**Strengths**:
- Concrete referents throughout.
- Explicit ownership boundary with PP-1017 and PP-1028.
- Technical Notes explain the non-obvious mechanics.
- PR versus `main` guard behaviour is consistent and justified.
- Rejected alternatives are recorded with reasons.

**Findings**:
- 🟡 major / medium — Requirements — "Narrow key fragment" is undefined
  and its relation to the rust-cache key inputs is unclear.
- 🔵 minor / high — Requirements — Named exception is a task in one
  place and a variable in another.
- 🔵 minor / high — Requirements — Unclear whether the
  `check-architecture` nightly-install step exists or must be added.
- 🔵 minor / medium — Requirements — "Key prefix" collides with
  rust-cache's `prefix-key`; read that way, every Rust entry on `main`
  would be deleted.
- 🔵 minor / medium — Requirements — Mixed terms for the crates and
  builds the guard checks, and two message-format flags.
- 🔵 minor / medium — Drafting Notes — "Only `main` saves the cache"
  contradicts the item's place before PP-1017.
- 🔵 minor / medium — Acceptance Criteria — Baseline-run sentence is
  unclear and sits on the crate-count criterion; "reference lanes" is
  unnamed.
- 🔵 minor / medium — Summary — Epic-defined terms and `#292` used
  without a pointer.
- 🔵 minor / medium — Requirements — Who performs the one-off purge, and
  how, is not stated.
- 🔵 suggestion / medium — Dependencies — "The user" is an unnamed
  actor with no trigger.

### Completeness

**Summary**: A very complete story. Every expected section is present
and substantive. The gaps are small: the item relies on the epic for
how it is judged, and the motivation for the patch removal appears only
in Technical Notes.

**Strengths**:
- Complete, consistent frontmatter.
- Summary names the beneficiary, the need and estimated savings.
- Context gives specific, dated evidence and ownership boundaries.
- Each requirement has at least one Given/When/Then criterion.
- Dependencies, Assumptions and Drafting Notes are substantive.
- Rejected alternatives are recorded.

**Findings**:
- 🔵 minor / medium — Summary / Context — Motivation for removing the
  include-flate patch appears only in Technical Notes.
- 🔵 suggestion / low — Context — Judging criteria and reference lanes
  are only in the epic.

### Dependency

**Summary**: Coupling is mapped well; Blocks matches the epic's edges,
and the external preconditions are recorded. Implicit couplings remain:
purge order versus merge, the rust-cache key-prefix format, later
consumers of the helper and workflow test, and the read-only date.

**Strengths**:
- Blocks matches the epic's "after [1]" edges exactly.
- Ownership boundaries with PP-1017 and PP-1028 are explicit.
- External preconditions are captured.
- The ledger dependency has a fallback.
- Upstream preconditions for removing the patch are verified.

**Findings**:
- 🔵 minor / high — Requirements — The order of the one-off purge
  relative to merging the key fix is not stated.
- 🔵 minor / medium — Technical Notes — The guard depends on
  rust-cache's internal key-prefix format, and that is not recorded.
- 🔵 minor / medium — Dependencies — PP-1026, PP-1023 and PP-1028 must
  adopt the helper and pass the workflow test but are not listed.
- 🔵 suggestion / medium — Dependencies — The writable-cache blocker
  omits the 22–28 December read-only window.
- 🔵 suggestion / low — Acceptance Criteria — The baseline relies on
  reference-run logs that expire unless PP-1029 archives them.

### Scope

**Summary**: The key-correctness core hangs together and the boundaries
are stated. Two other pieces ride along: the recompile guard, likely
the heaviest part, and the `include-flate-compress` upgrade, which the
Summary omits.

**Strengths**:
- Explicit ownership split with PP-1017 and PP-1028.
- Scope decisions recorded in Drafting Notes.
- One repository, one team.
- A rejected alternative stops scope growth.

**Findings**:
- 🟡 major / medium — Requirements — Recompile guard bundled with the
  urgent key fix it could follow.
- 🔵 minor / high — Requirements — `include-flate-compress` patch
  removal is a separate change the Summary does not mention.
- 🔵 minor / medium — Context — Guard's automatic cache deletion
  overlaps PP-1017's ownership of eviction.

### Testability

**Summary**: Mostly very testable, with concrete pins, versions and run
IDs. Gaps: no pass/fail threshold for the saving, no verification route
for the guard's `main` branch, no check that builds use the helper, and
an open-ended hashed-variable list.

**Strengths**:
- Criteria state preconditions and observable outcomes.
- The detection rule is an exact `jq` filter.
- Both exemptions have their own criteria.
- Requirement 6 makes key correctness a regression test.
- Concrete before/after run IDs.

**Findings**:
- 🟡 major / high — Acceptance Criteria — Promised time saving has no
  pass/fail criterion.
- 🟡 major / medium — Acceptance Criteria — No verification route for
  the guard's fail-and-purge behaviour on `main`.
- 🟡 major / medium — Requirements — Nothing verifies that every cached
  cargo build uses the guarded helper.
- 🔵 minor / medium — Requirements — Workflow test's set of
  rust-cache-hashed variables is open-ended.
- 🔵 minor / medium — Acceptance Criteria — Zero-recompile criterion
  has no sample or lane scope.
- 🔵 minor / low — Acceptance Criteria — Toolchain-in-key criterion
  covers only `check-architecture`.
- 🔵 suggestion / low — Acceptance Criteria — Purge criterion's cutoff
  is not tied to a checkable timestamp.

## Re-Review (Pass 2) — 2026-12-17T11:37:18+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability / Completeness / Clarity**: Promised time saving has no
  pass/fail criterion — Partially resolved (the criterion now applies the
  epic's decision rule, but its baseline arm is not defined)
- 🟡 **Testability**: No verification route for the guard's `main`
  behaviour — Resolved (Requirement 7)
- 🟡 **Testability**: Nothing verifies helper adoption — Resolved
  (Requirement 6)
- 🟡 **Scope**: Recompile guard bundled with the urgent key fix —
  Partially resolved (kept by user decision; no delivery order stated)
- 🟡 **Clarity**: "Narrow key fragment" undefined — Resolved (pin
  fragment)
- 🔵 **Dependency / Testability / Clarity**: One-off purge actor, order
  and cutoff — Resolved (no credential named; see new issues)
- 🔵 **Completeness / Scope**: Patch removal absent from Summary and
  Context — Resolved (scope still flags it as separable)
- 🔵 **Scope**: Guard deletion overlaps PP-1017 — Resolved
- 🔵 **Clarity**: "Key prefix" collides with `prefix-key` — Resolved
  (job cache prefix)
- 🔵 **Dependency**: Guard depends on the rust-cache key format —
  Resolved
- 🔵 **Dependency**: Consumers not listed — Partially resolved (PP-1015,
  PP-1030, PP-1021 and PP-1016 not named)
- 🔵 **Clarity**: Named exception scope — Resolved
- 🔵 **Clarity**: `check-architecture` nightly step — Resolved
- 🔵 **Clarity**: Mixed crate and build terms — Resolved
- 🔵 **Clarity**: "Only `main` saves" — Resolved
- 🔵 **Clarity**: Epic terms and `#292` — Resolved
- 🔵 **Testability**: Hashed-variable list open-ended — Resolved
  (wording of "set after" still flagged)
- 🔵 **Testability**: Zero-recompile scope — Partially resolved (now
  covers jobs that do not run on a pull request)
- 🔵 **Testability**: Toolchain-in-key scope — Resolved
- 🔵 **Clarity**: Unnamed actor; 🔵 **Dependency**: read-only window,
  expiring logs — Resolved

### New Issues Introduced

- 🟡 **Testability**: Zero-recompile criterion covers `prerelease` and
  `release`, which do not run on pull-request re-runs.
- 🟡 **Testability**: No check that each job passes `cache-hit` to the
  guard or has `actions: write`, so the guard can be off silently.
- 🟡 **Completeness / Testability / Clarity**: The timing baseline arm
  is not in the appendix: only 49881498629 is marked stale, and there
  are no per-task times for `build:cli:dev` or `test:unit:cli`.
- 🟡 **Scope**: No delivery order between the small key fix and the
  helper and guard migration, against the 22–28 December deadline.
- 🔵 **Completeness / Clarity**: `pup:check` compiles 125 third-party
  crates on stale and fresh keys alike (research), which conflicts with
  zero recompiles in all 10 jobs.
- 🔵 **Testability**: Guard tests miss no-hit, clean-hit and
  deletion-failure cases; deletion-failure behaviour is unspecified.
- 🔵 **Testability**: Pin-fragment selectivity has no criterion or test.
- 🔵 **Testability**: "No run restores a pre-fix key" is unbounded.
- 🔵 **Clarity**: Several terms for a cache hit; "lane" has more than
  one meaning; the path-dependency rule is causal in one place and
  co-occurrence in another; "a variable rust-cache hashes ... set after
  that step" is self-contradictory as worded.
- 🔵 **Scope**: Tool pins address cache-bin staleness, not cargo
  fingerprints; patch removal is separable.
- 🔵 **Dependency**: No coordination with PP-1033, the other urgent
  `main.yml` item; no credential for the manual purge; PP-1015 and
  PP-1030 missing from Consumers.
- 🔵 Suggestions: purge before-list not recorded (testability);
  "such entries expire unused" unclear and refs other than PR and
  `main` unstated (clarity); other-Rust-jobs saving has no criterion
  (testability); purge is operational (scope); PP-1020 and PP-961
  (dependency).

### Assessment

The edits resolved all five pass-1 major findings fully or in part. The
item is much sharper. Four new major findings remain, mostly in what
pass 1's additions now make checkable: the baseline arm, the release-path
jobs, the guard wiring and the delivery order. The `pup:check` evidence
also needs an answer before the zero-recompile criterion can hold. The
item needs one more revision before implementation.

## Re-Review (Pass 3) — 2026-12-17T11:59:40+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: Zero-recompile criterion covers jobs that do not run
  on a pull request — Resolved (split into pull-request and release-path
  criteria; release-path window still open, see new issues)
- 🟡 **Testability**: No check that each job wires the guard — Resolved
  (requirement 7)
- 🟡 **Completeness / Testability / Clarity**: Timing baseline arm not
  defined — Resolved (defined; no fallback if a stratum is short, see new
  issues)
- 🟡 **Scope**: No delivery order — Resolved (requirement 9, two pull
  requests)
- 🔵 **Completeness / Clarity**: `pup:check` recompiles — Resolved
  (`cli/.pup` cached)
- 🔵 **Testability**: Guard tests miss no-hit, clean-hit and
  deletion-failure cases — Resolved
- 🔵 **Testability**: Pin-fragment selectivity — Resolved (test may be
  circular, see new issues)
- 🔵 **Testability**: Unbounded pre-fix-key criterion — Partially resolved
  (bounded, but checks a restored key that a miss lacks)
- 🔵 **Clarity**: Cache-hit terms, "lane", path-dependency rule, hashed
  variable wording — Resolved
- 🔵 **Scope**: Tool pins and patch removal — Resolved
- 🔵 **Dependency**: PP-1033, purge credential, missing consumers —
  Resolved
- 🔵 Pass 2 suggestions — Resolved

### New Issues Introduced

- 🟡 **Clarity / Testability**: Helper scope differs: "every cargo
  build" (requirement 4) against "runs cargo" (requirement 7); not every
  subcommand accepts the guard's JSON flag.
- 🟡 **Testability**: The workflow test is never shown to fail: no
  negative fixture per case in requirement 7.
- 🟡 **Testability**: The pin-change criteria name no verification
  method (real pin bump or the unit and workflow tests).
- 🟡 **Testability**: The rebuilt job cache prefix is checked only
  against a fake client, never against real rust-cache keys.
- 🔵 **Completeness**: Granting `actions: write` is listed as a need,
  not as work; the stale `check-architecture` comment fix appears only
  in Technical Notes.
- 🔵 **Scope / Dependency**: Blocks does not say which pull request
  releases each item; the helper migration is cross-cutting and
  overlaps PP-1026 and PP-1033.
- 🔵 **Dependency**: The writable-cache blocker covers only pull
  request 1; the purge can close the baseline window before the arm is
  confirmed; the release criterion waits on a release run only the user
  starts.
- 🔵 **Clarity**: "key" means both the whole key and the `key` input;
  "four crates" against five; "come first" and "Their" in the baseline
  criterion; non-push runs on `main`; terms defined only in Technical
  Notes.
- 🔵 **Testability**: Post-merge criterion checks a restored key on a
  miss; patch-removal effect has no comparison runs; release-path
  criterion has no window; baseline arm has no fallback.
- 🔵 Suggestions: two-pull-request order criterion (completeness);
  scope beyond the research's S estimate (scope); PP-958 relation
  unexplained (dependency); per-task or per-job saving and "8 jobs"
  counting (clarity); circular pin-fragment test (testability).

### Assessment

All four pass 2 major findings are resolved. The four new major findings
are narrower: one wording conflict about which cargo calls go through the
helper, and three gaps in how the tests themselves are verified. The item
is close to ready; one more revision should settle it.

## Re-Review (Pass 4) — 2026-12-17T12:24:48+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity / Testability**: Helper scope differs between requirements
  4 and 7 — Partially resolved (scope settled; the "named list" then
  read as a helper exemption in requirement 7, see new issues)
- 🟡 **Testability**: Workflow test never shown to fail — Resolved
  (negative fixture per case)
- 🟡 **Testability**: Pin-change criteria have no verification method —
  Resolved
- 🟡 **Testability**: Job cache prefix checked only against a fake
  client — Resolved (real keys, first `main` run after pull request 2)
- 🔵 **Completeness**: `actions: write` and the comment fix not
  requirements — Resolved (comment fix had no criterion, see new issues)
- 🔵 **Scope / Dependency**: Blocks per pull request; helper migration
  order — Resolved
- 🔵 **Dependency**: Cache blocker scope, baseline before purge, release
  run — Resolved
- 🔵 **Clarity**: "key" two meanings, crate count, baseline wording,
  non-push `main` runs, terms in Technical Notes — Resolved
- 🔵 **Testability**: Restored key on a miss, patch-effect runs,
  release window, baseline fallback, circular pin test — Resolved

### New Issues Introduced

- 🟡 **Scope**: Key fix and guard are two independently deliverable
  units (raised again on the two-pull-request evidence).
- 🟡 **Clarity**: The "named list" exempts calls from the guard in
  requirement 4 but from the helper in requirement 7.
- 🟡 **Testability**: No criterion shows the real guard detecting a real
  recompile.
- 🟡 **Testability**: The purge criterion can fail when `main` re-saves
  under the same key string; `gh cache list` truncates at 30 entries.
- 🟡 **Dependency**: `test-unit` reports no CPU count, so the macOS
  stratum of `test:unit:cli` cannot be formed.
- 🔵 **Completeness**: No criterion for the post-merge comparison or the
  comment fix.
- 🔵 **Clarity**: Several names for the skip rules; requirement 9 splits
  requirement 7 by keyword; toolchain assumption contradicts requirement
  1; 12 December unexplained; "the first" and "its" in the Summary;
  first criterion's evidence; which jobs get `actions: write`;
  "qualifying" and "stratum" undefined locally.
- 🔵 **Testability**: Real deletion path verified only statically;
  toolchain detection unspecified; release-path steps not observable;
  baseline eligibility needs save dates; non-gating checks in the
  checklist.
- 🔵 **Dependency**: Other decision-rule baselines not recorded;
  PP-1040 and PP-1022 missing from Consumers; merge-order ownership of
  helper moves; RustSec database not recorded.
- 🔵 **Scope**: Patch removal and `.pup` cache mixed into the key fix's
  measurement. Suggestions: helper creates obligations on many items;
  no revised size estimate.

### Assessment

All pass 3 major findings are resolved apart from the helper-list
wording. The new major findings came from deeper reading of the
verification and measurement design. After this pass, the user kept the
item as one story and chose a CPU-count step with a strict macOS
baseline; the other findings were fixed mechanically in the work item.

## Re-Review (Pass 5) — 2026-12-17T12:31:29+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Scope**: Key fix and guard in one story — Still present, settled
  by user decision (kept as one story after passes 1 and 4)
- 🟡 **Clarity**: The named list exempted calls from the helper —
  Resolved (unguarded calls)
- 🟡 **Testability**: No end-to-end proof of the guard — Partially
  resolved (temporary commit added, but its setup is underspecified)
- 🟡 **Testability**: Purge criterion fails on re-saved keys — Resolved
  (cache IDs, `--limit 1000`)
- 🟡 **Dependency**: No CPU count for `test-unit` — Resolved
  (`host:cpu-counts` step, strict macOS baseline)
- 🔵 Pass 4 minor findings — Resolved, apart from the real deletion path
  on `main`, which is still verified only against a stub

### New Issues Introduced

- 🟡 **Clarity / Testability**: The temporary commit sets `RUSTFLAGS` in
  "a task" but expects a warning in every test or check job.
- 🟡 **Clarity**: Baseline-arm membership is ambiguous for runs with
  several jobs, and its selection has no cap or "all" rule.
- 🟡 **Testability**: Zero-recompile criteria read `Compiling` lines,
  which miss `Checking` lines from `cargo check`, `clippy` and `pup`.
- 🟡 **Testability**: The guard's computed prefix is never logged, and
  `release` does not run on every `main` run.
- 🟡 **Testability**: The job-level regression check needs job
  durations and compile counts that requirement 2 does not record.
- 🔵 **Completeness**: No criterion for the `test-unit` CPU-count step.
- 🔵 **Clarity**: "macOS stratum" conflicts with the stratum
  definition; pin fragment not defined for `shared-key`; guarded call
  against guarded build; "the merge" in the first criterion.
- 🔵 **Testability**: "Each build" conflicts with the out-of-cache rule;
  nightly key change rests on rust-cache hashing every toolchain
  (confirmed in the pinned source); real deletion untested.
- 🔵 **Dependency**: Cache blocker should also hold the purge and the
  measurement; GitHub eviction and runner sizes are external
  couplings; PP-1022 and PP-1026 handled unevenly.
- 🔵 **Scope**: Helper is a standing convention; tool-binary pins
  overlap PP-1028.
- 🔵 Suggestions: cargo-pup 0.1.8 coupling; "the step's own table";
  other-jobs saving unit; host:cpu-counts overlaps PP-1020; which job
  times `build:cli:dev`; no outcome if the decision rule fails.

### Assessment

The pass 4 fixes held, apart from two new wording errors they introduced
(the temporary commit and the baseline arm). The remaining new major
findings are precise measurement points: `Checking` lines, a logged
prefix and job-level baseline figures. All but one have mechanical fixes.
The open decision is what happens if pull request 1's timing fails the
decision rule.

## Re-Review (Pass 6) — 2026-12-17T12:36:02+00:00

**Verdict:** REVISE

Lenses re-run: clarity, testability (the lenses with major findings in
pass 5).

### Previously Identified Issues

- 🟡 **Clarity / Testability**: Temporary commit sets `RUSTFLAGS` in one
  task — Resolved (set in the shared helper)
- 🟡 **Clarity**: Baseline-arm membership and selection — Resolved (per
  job, every eligible job)
- 🟡 **Testability**: `Compiling` lines miss `Checking` builds — Resolved
- 🟡 **Testability**: Computed prefix not observable — Resolved (always
  logged; `release` in follow-up checks)
- 🟡 **Testability**: Job-level baseline figures missing — Resolved
- 🔵 Pass 5 clarity and testability minor findings — Resolved

### New Issues Introduced

- 🟡 **Clarity / Testability**: The timing criterion is met whether the
  decision rule holds or fails, and overrides the epic's "a regression
  rejects the candidate before merge" without saying so.
- 🟡 **Clarity**: Unclear whether toolchain pins belong in the pin
  fragment; the `deps:install:<tool>` rule would pull in
  `deps:install:nightly`.
- 🟡 **Testability**: macOS jobs other than `test-unit` and
  `test-integration` report no CPU count, so their regression check and
  run qualification cannot be put in a stratum.
- 🔵 **Clarity**: "job id" could mean the numeric job ID; "every test or
  check job" may include jobs with no guarded call; PP-1022 listed as
  blocked and not blocked; "it" in the consumer rule; helper, guard and
  task used loosely.
- 🔵 **Testability**: Number of zero-recompile re-runs unstated; stub
  `gh` does not pin `--limit` or `--ref`; nightly hashing not observed;
  no criterion for the baseline record; manifest-hash oracle unstated;
  unguarded list unchecked; temporary-commit evidence has no home.

### Assessment

All pass 5 major findings are resolved. Two of the three new major
findings have mechanical fixes. The third, what the timing criterion
requires when pull request 1 is slower rather than merely not faster
enough, needs the user's decision.

## Re-Review (Pass 7) — 2026-12-17T12:50:52+00:00

**Verdict:** COMMENT

Lenses re-run: clarity, testability.

### Previously Identified Issues

- 🟡 **Clarity / Testability**: Timing criterion passable whatever the
  result — Resolved (three verdicts; a regression blocks pull request 1)
- 🟡 **Clarity**: Toolchain pins and the pin fragment — Resolved
- 🟡 **Testability**: macOS jobs without a CPU count — Resolved
  (recorded, not judged until PP-1020)
- 🔵 Pass 6 clarity and testability minor findings — Resolved, apart
  from "every test or check job" in the guard criterion, which still
  differs from requirement 9 (see below)

### New Issues Introduced

- 🟡 **Testability**: The real cache listing and deletion under the job
  token is not verified before a real fault; no case checks that the
  guard step gets a `gh` token.
- 🔵 **Clarity / Testability**: The guard criterion says "every test or
  check job" where requirement 9 says jobs that make a guarded call;
  the expected warning set is not recorded in advance.
- 🔵 **Clarity**: "A run qualifies on the jobs that report a CPU count"
  has two readings, and the "differs from the key before the merge"
  comparison is unclear; baseline-arm jobs outside a defined stratum
  have no label.
- 🔵 **Testability**: The prefix-against-real-keys test does not say
  what it computes the prefix from; cases (b) and (d) do not list the
  setting mechanisms they detect; the stable-pin key change is checked
  only through install order.
- 🔵 Suggestions: which `main` entries are stale for the purge; which
  pull request "after the merge" means in the follow-up checks; the
  helper convention's scope differs between Requirements and
  Dependencies; no evidence named for the first post-merge save.

### Assessment

Every pass 6 major finding is resolved, and the clarity lens found no
major issue. One major finding remains, below the threshold of two that
forces REVISE, so the verdict is COMMENT: the item is acceptable for
planning, and the remaining findings are improvements that need no
further decision from the user.

## Verdict Changed — 2026-12-17T12:57:43+00:00

**Verdict:** APPROVE

After pass 7, every remaining finding was fixed in the work item:

- the one major finding: workflow-test case (i) requires `GH_TOKEN` for
  every step that runs the guard, and the first `main` run after pull
  request 2 runs the guard's read-only cache listing in every job;
- the minor findings and suggestions: the expected warning jobs are
  recorded before the probe, the run-qualification and stratum wording
  is precise, the prefix test names its inputs, cases (b) and (d) list
  the mechanisms they detect, the stable rustc version is checked in
  every rust-cache log, the first save has named evidence, and the
  helper convention has one scope.

The user changed the verdict to APPROVE and set the work item's status
to `ready`. These last fixes were not re-reviewed by the lenses.
