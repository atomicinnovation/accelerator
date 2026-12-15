---
type: "work-item-review"
id: "PP-1011-stop-the-frontend-build-racing-the-dist-assert-review-1"
title: "Work Item Review: Let compiles run alongside the frontend build"
date: "2026-12-13T21:27:46+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-953"
target: "work-item:PP-1011"
work_item_id: "PP-1011"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 6
tags: []
last_updated: "2026-12-14T01:04:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Let compiles run alongside the frontend build

**Verdict:** REVISE

The item does one job, is complete and explains its reasons well. Every
section has real content, the mechanism is explained before the
requirements rely on it, and the Technical Notes give exact calls,
constants and line references. It needs revising for two reasons. First,
its acceptance criteria are weaker than its own Requirement 1: a 10 ms
watcher cannot tell an atomic exchange from a fast delete-then-rename,
and nothing checks the "wholly one build" guarantee. Second, the choice
to fail loudly on filesystems that cannot exchange is stated as settled
in one place and left open in another, and it depends on CI and
contributor filesystems the item never records as an assumption.

### Cross-Cutting Themes

- **The fail-loudly choice is undecided and its premise unrecorded**
  (flagged by: completeness, scope, clarity, dependency, testability) —
  Open Questions says "None at present", but Drafting Notes say a
  reviewer may prefer falling back to PP-959's ordering. Requirement 4
  turns any filesystem that cannot exchange into a build failure, which
  rests on an unrecorded assumption that every CI runner and contributor
  environment supports `RENAME_EXCHANGE`/`RENAME_SWAP`. The fifth
  criterion has no reproducible way to set up its precondition.
- **The swapped-out tree's lifecycle lives only in Technical Notes**
  (flagged by: completeness, testability) — the rule that the previous
  tree is deleted at the start of the next build, not straight after the
  exchange, protects out-of-run release builds. No requirement or
  criterion states it, so a "tidier" implementation could break it
  without any criterion failing.
- **The criteria check less than the requirements promise** (flagged
  by: testability, clarity) — R1's atomicity and wholeness, R2's
  "only that build's files" (criterion 3 checks only `dist/assets/`)
  and R5's freshness after the exchange are each checked only partly,
  or only through tests written before staging existed.

### Findings

#### Major

- 🟡 **Testability**: 10 ms watcher cannot tell an atomic exchange from a
  fast delete-then-rename
  **Location**: Acceptance Criteria
  A delete-then-rename leaves a gap of microseconds to milliseconds, so it
  would almost always pass a 10 ms sampler. That is exactly the fallback
  the drafting notes reject.
- 🟡 **Testability**: Requirement 1's "belongs wholly to one build"
  guarantee has no criterion
  **Location**: Requirements
  The watcher checks only that the file exists. Nothing checks that the
  `index.html` a reader sees matches one build and that every asset it
  references is present.
- 🟡 **Testability**: The cannot-exchange criterion's precondition is
  hard to set up, and "unchanged" is undefined
  **Location**: Acceptance Criteria
  APFS, ext4, overlayfs and tmpfs all support exchange, so the failure
  must be simulated. The four causes (`EINVAL`, `ENOTSUP`, `ENOSYS`,
  missing symbol) are treated as one case, and the fate of the stamp and
  the staging directory on failure is not stated.
- 🟡 **Dependency**: Reliance on CI-runner and contributor filesystems is
  not recorded as a dependency or assumption
  **Location**: Requirements
  With fail-loudly, a runner image, container bind mount or contributor
  filesystem that cannot exchange breaks every frontend-change
  `mise run` there.

#### Minor

- 🔵 **Completeness / Clarity / Scope**: The open fail-loudly choice is
  recorded in Drafting Notes, not Open Questions
  **Location**: Open Questions
  Open Questions says "None at present" while Drafting Notes invite a
  fallback. The choice also widens the item from purely removing waits to
  adding a new failure mode.
- 🔵 **Clarity**: Requirement 5 says the stub "keeps its behaviour" while
  Requirement 3 changes it
  **Location**: Requirements
  Name the behaviour that must stay: write a placeholder only when
  absent, and treat a zero-byte file as absent.
- 🔵 **Clarity**: Unclear whether a stub placeholder in `dist/` counts as
  "the previous build"
  **Location**: Requirements
  Once the stub runs alongside a real first build, `dist/` may hold a
  placeholder, so it is unclear whether to exchange or to plain-rename.
- 🔵 **Clarity**: The waiting compiles are named three different ways
  **Location**: Summary
  "clippy and pup compile", "lint-only compiles", "stub-gated compiles",
  and criterion 2 names only two tasks.
- 🔵 **Clarity**: "The gap", "readers" and "A later change" are used
  before they are introduced
  **Location**: Context
  Define the first two, and name the change that introduced the stamp.
- 🔵 **Dependency**: The change that introduced the build stamp is cited
  but not named
  **Location**: Context
  Name it as a completed prerequisite alongside PP-959.
- 🔵 **Dependency**: Ordering with PP-958 is left open even though both
  change the same waiting compiles
  **Location**: Dependencies
  Say whether the two can land in either order. Otherwise criterion 2 may
  point at clippy passes that no longer exist.
- 🔵 **Testability**: Freshness after the exchange relies on tests that
  predate staging
  **Location**: Acceptance Criteria
  Add a direct criterion that the stamp's mtime is no later than the
  build's start and that a no-change rerun skips the build.
- 🔵 **Testability**: The start-ordering criterion depends on unstated
  scheduler conditions
  **Location**: Acceptance Criteria
  State how start and finish times are observed, and the job count.
- 🔵 **Testability**: The leftover-asset check covers only
  `dist/assets/`, not all of `dist/`
  **Location**: Acceptance Criteria
  Compare the whole tree with a clean build, excluding only
  `.build-complete`.

#### Suggestions

- 🔵 **Completeness / Testability**: The swapped-out tree's lifecycle and
  other constraints in Technical Notes have no requirement or criterion
  **Location**: Requirements / Technical Notes
  Deletion at the start of the next build, the staging directory being
  ignored by `.gitignore` and `biome.jsonc`, and the zero-byte stub rule.
- 🔵 **Scope**: Title and Summary frame the item around the payoff, not
  the bulk of the work
  **Location**: Summary
  Most requirements describe the atomic swap. R3 is a one-line change
  that could be reverted on its own.
- 🔵 **Dependency**: Consumers that need the real build are not named
  **Location**: Requirements
  Confirm that the release embed and the `embed-dist` test pass depend
  on `build:frontend` directly, not through the stub.
- 🔵 **Clarity**: "Filesystem cannot exchange" also covers platform and
  libc support
  **Location**: Requirements
  A missing symbol is a libc or OS limit. Say what the error must
  identify.
- 🔵 **Clarity**: Unclear which invocation "when `mise run` runs" means
  **Location**: Acceptance Criteria
  The bare default task, or an explicit three-task command?

### Strengths

- ✅ Every requirement serves one outcome, and R5 plus the Technical Notes
  say explicitly what must not change.
- ✅ The Context explains why, not just what: the cost removed (about
  16 s), the readers outside the run, and why `emptyOutDir: false` is
  ruled out.
- ✅ The criteria use Given/When/Then with concrete preconditions, and
  cover the first build, the stub and the freshness tests.
- ✅ Criterion 3 compares against a clean build, and the note on Vite's
  deterministic hashes justifies that now the manifest is gone.
- ✅ The Dependencies explain why PP-962 is related but not blocked, and
  the Drafting Notes record the reframing away from PP-959's scope.
- ✅ The Technical Notes give exact calls, constants, libc and OS floors,
  errno values and line references.

### Recommended Changes

1. **Settle the fail-loudly choice and record its premise** (addresses:
   the open fail-loudly choice; reliance on CI-runner and contributor
   filesystems; fail-loud widening the item)
   Either keep fail-loudly and add an Assumption naming the CI runner
   images and contributor environments that must support the exchange,
   or switch R4 to falling back to PP-959's ordering. Either way, make
   Open Questions and Drafting Notes agree.
2. **Add a criterion that proves the exchange is atomic, not just fast**
   (addresses: 10 ms watcher cannot tell an atomic exchange from a fast
   delete-then-rename)
   For example: after the swap, the previous tree is still on disk under
   the staging name with its directory inode unchanged. That holds for an
   exchange and fails for delete-then-rename.
3. **Strengthen the watcher criterion to check wholeness** (addresses:
   Requirement 1's "belongs wholly to one build" guarantee has no
   criterion)
   On each sample, `index.html` must match the old or new build byte for
   byte, and each asset it references must exist.
4. **Make the cannot-exchange criterion reproducible** (addresses: the
   cannot-exchange criterion's precondition; "filesystem cannot exchange"
   also covers libc)
   Allow simulated failure for each of the four causes. Define
   "unchanged" as the same file list, contents and `.build-complete`
   mtime. Say what happens to the staging directory.
5. **Turn the tree-lifecycle note into a requirement and criterion**
   (addresses: the swapped-out tree's lifecycle and other Technical Notes
   constraints)
   Previous tree kept until the next build starts. At most one previous
   tree remains. Staging is ignored by `git` and `biome`.
6. **Tighten the remaining criteria** (addresses: freshness after the
   exchange; start-ordering conditions; leftover-asset check; which
   `mise run`)
   Add a direct stamp-freshness criterion, compare all of `dist/`, and
   state the invocation, the job count and how timing is observed.
7. **Clarify terms and links** (addresses: R5 versus R3; the stub
   placeholder as previous build; three names for the waiting compiles;
   undefined referents; the unnamed stamp change; PP-958 ordering)
   Name the stub behaviour R5 keeps, define "stub-gated compiles" once,
   say how a placeholder `dist/` is treated, define "the gap" and
   "readers", name the stamp change, and state the PP-958 ordering.

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: PP-1011 is clear overall. It says early that relative paths
start at `cli/visualiser/frontend/`, it explains each mechanism before
relying on it, and its criteria describe outcomes you can observe. The
remaining problems are small: the waiting compiles go by three names, R5
says the stub keeps its behaviour although R3 changes it, it is unclear
whether a stub placeholder counts as "the previous build", the
fail-loudly decision is settled in one section but open in another, and a
few referents in Context arrive without being introduced.

**Strengths**:
- Path-root convention stated up front.
- Mechanism explained step by step before the Requirements depend on it.
- Given/When/Then criteria with concrete observable states.
- The reframing is recorded and used consistently.
- Exact exchange calls, constants and errno values.

**Findings**:
- 🔵 minor / high — Requirements — Requirement 5 says the stub "keeps its
  behaviour" while Requirement 3 changes it. Name the behaviour that must
  stay the same.
- 🔵 minor / medium — Requirements — Unclear whether a stub placeholder
  in `dist/` counts as "the previous build". Say whether to exchange or
  plain-rename when only a placeholder is there.
- 🔵 minor / medium — Summary — The waiting compiles are named three
  different ways. Pick "stub-gated compiles" and define it once.
- 🔵 minor / high — Open Questions — Open Questions says "None" while
  Drafting Notes leave the fail-loudly choice open.
- 🔵 minor / medium — Context — "The gap", "readers" and "A later
  change" are used before they are introduced.
- 🔵 suggestion / medium — Requirements — "Filesystem cannot exchange"
  also covers platform and libc support. Say what the error must
  identify.
- 🔵 suggestion / low — Acceptance Criteria — Unclear which invocation
  "when `mise run` runs" means.

### Completeness

**Summary**: A thoroughly populated task. Every expected section is
present and substantive, the frontmatter is complete and matches the
body, and the Context explains the forces well. The only gaps are about
placement: an open design choice sits in Drafting Notes while Open
Questions says none, and the swapped-out tree's lifecycle appears only in
Technical Notes.

**Strengths**:
- Complete, consistent frontmatter.
- The Context explains why, names the cost and rejects the obvious
  alternative.
- The Requirements are concrete enough to start without questions.
- Seven criteria cover the main outcome and its edge cases.
- Dependencies, Assumptions and References are filled in with real
  content.
- Precise Technical Notes.

**Findings**:
- 🔵 minor / high — Open Questions — An open design choice is recorded in
  Drafting Notes, not Open Questions.
- 🔵 suggestion / medium — Requirements — When the swapped-out tree is
  deleted is stated only in Technical Notes. Add a requirement covering
  its lifecycle.

### Dependency

**Summary**: Couplings are recorded well. PP-959 is a named, completed
blocker, and PP-958 and PP-962 are related with reasons. The gaps: the
change that introduced the stamp is not named, reliance on CI and
contributor filesystems is treated as fact rather than recorded, and the
ordering with PP-958 is left open.

**Strengths**:
- PP-959 is in both `blocked_by` and Dependencies, with what it provides.
- The non-blocking relation to PP-962 is explained.
- The frontmatter and the Dependencies section agree, and the parent is
  recorded.
- The libc and OS floors are explicit.
- Other files the change touches are named.

**Findings**:
- 🟡 major / medium — Requirements — Reliance on CI-runner and
  contributor filesystems is not recorded as a dependency or assumption.
  Name the runner images and environments that must support the
  exchange.
- 🔵 minor / medium — Context — The change that introduced the build
  stamp is cited but not named.
- 🔵 minor / medium — Dependencies — Ordering with PP-958 is left open
  even though both change the same waiting compiles.
- 🔵 suggestion / low — Requirements — Consumers that need the real build
  are not named. Confirm they depend on `build:frontend` directly.

### Scope

**Summary**: A well-bounded, single-purpose task. All five requirements
serve one outcome, and the kind "task" fits the size. The only scope
signals: the title frames the item around the wait removed while most of
the work is the swap, and fail-loudly adds a new failure mode beyond the
stated purpose.

**Strengths**:
- Every requirement serves the same outcome.
- The boundaries of what must not change are stated explicitly.
- A clean line drawn with PP-962.
- The reframing avoids duplicating PP-959.
- "task" suits the size.

**Findings**:
- 🔵 minor / medium — Requirements — Fail-loudly on filesystems that
  cannot exchange widens the item beyond its purpose. Settle the
  boundary before planning.
- 🔵 suggestion / medium — Summary — Title and Summary frame the item
  around the payoff, not the bulk of the work.

### Testability

**Summary**: Well set up for verification, with Given/When/Then criteria
and reasoned oracles. The main gaps: the 10 ms watcher cannot tell an
atomic exchange from a fast delete-then-rename, nothing checks R1's
wholeness guarantee, the cannot-exchange precondition is hard to create
and undefined, and freshness after the exchange is left to tests written
before staging existed.

**Strengths**:
- Explicit Given/When/Then with concrete preconditions.
- The watcher turns a race into an active check.
- Comparing against a clean build is a solid oracle, and it is
  justified.
- The first-build and stub edge cases each have a criterion.
- R3 is checked by behaviour, not only by inspecting the config.

**Findings**:
- 🟡 major / high — Acceptance Criteria — 10 ms watcher cannot tell an
  atomic exchange from a fast delete-then-rename. Add an inode or
  old-tree-survives check.
- 🟡 major / high — Requirements — Requirement 1's "belongs wholly to one
  build" guarantee has no criterion.
- 🟡 major / medium — Acceptance Criteria — The cannot-exchange
  criterion's precondition is hard to set up, and "unchanged" is
  undefined.
- 🔵 minor / medium — Acceptance Criteria — Freshness after the exchange
  relies on tests that predate staging.
- 🔵 minor / medium — Acceptance Criteria — The start-ordering criterion
  depends on unstated scheduler conditions.
- 🔵 minor / medium — Acceptance Criteria — The leftover-asset check
  covers only `dist/assets/`, not all of `dist/`.
- 🔵 suggestion / medium — Technical Notes — Checkable constraints in
  Technical Notes have no criteria.

## Re-Review (Pass 2) — 2026-12-13T21:45:18+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: 10 ms watcher cannot tell an atomic exchange from a
  fast delete-then-rename — Resolved (inode criterion)
- 🟡 **Testability**: Requirement 1's "belongs wholly to one build" has
  no criterion — Resolved (handle-based wholeness check)
- 🟡 **Testability**: Cannot-exchange precondition hard to set up,
  "unchanged" undefined — Resolved (four simulated causes; the stamp's
  state and the error's content are still open, see below)
- 🟡 **Dependency**: Reliance on CI and contributor filesystems not
  recorded — Partially resolved (the Assumption names the PR runners,
  but not the release pipelines, and contradicts itself)
- 🔵 **Completeness / Clarity / Scope**: Fail-loudly choice left open —
  Resolved
- 🔵 **Clarity**: R5 versus R3 on the stub's behaviour — Resolved
- 🔵 **Clarity**: Stub placeholder as "the previous build" — Resolved
  (R6), but its criterion now cannot force the timing, see below
- 🔵 **Clarity**: Three names for the waiting compiles — Resolved
- 🔵 **Clarity**: "The gap", "readers", "a later change" — Resolved
- 🔵 **Dependency**: Stamp change not named — Partially resolved (named
  by title, no identifier)
- 🔵 **Dependency**: Ordering with PP-958 — Resolved (PP-958 is done)
- 🔵 **Testability**: Freshness after exchange — Resolved
- 🔵 **Testability**: Start-ordering conditions — Partially resolved
  (the mise output it reads is unconfirmed)
- 🔵 **Testability**: Leftover check only covers `dist/assets/` —
  Resolved
- 🔵 **Completeness / Testability**: Tree lifecycle only in Technical
  Notes — Resolved (R7 and the one-swapped-out-tree criterion)
- 🔵 **Scope**: Title and Summary frame only the payoff — Still present
- 🔵 **Dependency**: Real-build consumers not named — Resolved (named,
  but no criterion checks them, see below)
- 🔵 **Clarity**: "Filesystem cannot exchange" versus libc — Resolved
- 🔵 **Clarity**: Which `mise run` — Resolved

### New Issues Introduced

- 🟡 **Clarity**: "Staging directory" / "staging name" refers to two
  trees — it holds the new build before the exchange and the old one
  after, and R4, R7 and two criteria depend on which is meant.
- 🟡 **Testability**: Placeholder-appears-mid-build criterion has no way
  to force its interleaving — the window between "found absent" and the
  rename is narrow, so the test is flaky or checks a different path.
- 🟡 **Dependency**: Release and cross-compile pipelines not listed as
  consumers of the new hard failure — they depend on `build:frontend`
  directly. (They run on `macos-latest`, so the risk is low, but it is
  not recorded.)
- 🔵 **Clarity**: R1 says "one atomic exchange" but the first build
  renames; unclear whether the unsupported-exchange failure applies then.
- 🔵 **Clarity**: R4's "intact" conflicts with the criterion's
  "apart from `.build-complete`".
- 🔵 **Testability**: The unsupported-exchange criterion leaves the
  stamp's state and the error's checkable content open.
- 🔵 **Testability**: No criterion checks that real-build consumers keep
  their `build:frontend` dependency.
- 🔵 **Clarity**: The path-relativity rule contradicts the item's own
  repository-relative paths.
- 🔵 **Clarity**: `types:frontend:check` fits neither group in R3.
- 🔵 **Clarity**: The exchange-support Assumption contradicts itself.
- 🔵 **Dependency**: External dependency on runner images and libc only
  in Assumptions.
- 🔵 **Dependency**: PP-960's `measure:build` cold state now leaves a
  swapped-out tree.
- 🔵 **Scope**: The Summary names one benefit while the Requirements
  deliver two.
- 🔵 Suggestions: file slug predates the reframe; parent PP-953 not
  placed in context and its Decomposition omits PP-1011; watcher and
  inode checks not placed in a test lane; first-build criterion ignores
  the staging name; "pup" and "warm no-op run" not glossed; passive
  "an exchange made to report"; the stamp change has no identifier;
  the headline saving rests on an unmeasured assumption.

### Assessment

Every major finding from pass 1 is resolved or nearly so. The item now
has the right criteria for atomicity, wholeness and the unsupported
path. The three new majors are narrower and come from the added
precision: the staging directory's two roles need separate names, the
first-build placeholder race needs a seam (or a simpler design that
removes it), and the release pipelines should be recorded as consumers.
One more pass of edits should bring the item to COMMENT or APPROVE.

## Re-Review (Pass 3) — 2026-12-14T00:18:18+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: "Staging" refers to two trees — Resolved (one fixed
  swap directory; staged build and swapped-out tree named per role)
- 🟡 **Testability**: Placeholder race has no way to force its
  interleaving — Resolved (always-exchange removes the race; the
  placeholder criterion is now deterministic). A mid-build stub write
  still has no automated scenario, see below.
- 🟡 **Dependency**: Release pipelines not listed as consumers —
  Resolved (Consumers entry, `macos-latest` APFS)
- 🔵 **Clarity**: R1 "one atomic exchange" versus first-build rename —
  Resolved
- 🔵 **Clarity**: R4 "intact" versus stamp carve-out — Resolved (stamp
  written into the staged build; live stamp untouched)
- 🔵 **Testability**: Stamp state and error content open — Resolved
- 🔵 **Testability**: Real-build consumers unchecked — Resolved
- 🔵 **Clarity**: Path-relativity rule — Partially resolved (bare
  `.gitignore` and `biome.jsonc` now read as root files)
- 🔵 **Clarity**: `types:frontend:check` role — Resolved
- 🔵 **Clarity**: Self-contradicting Assumption — Resolved
- 🔵 **Dependency**: External runner-image coupling — Resolved
- 🔵 **Dependency**: `measure:build` cold state — Resolved (R8), though
  PP-960 is missing from `relates_to`
- 🔵 **Scope**: Summary names one benefit — Resolved
- 🔵 **Testability**: Watcher and inode checks not placed in a lane —
  Resolved (`test:unit:tasks` with a fake build; real Vite by hand)
- 🔵 **Testability**: Start-ordering observable — Resolved
- 🔵 Suggestions: "pup", "warm no-op", stamp change identifier, passive
  injection, parent context — Resolved. File slug — Still present
  (deliberately skipped).

### New Issues Introduced

- 🟡 **Clarity**: "Any `dist/` it created empty" has two readings — if
  the stub wrote its placeholder into the `dist/` the build created,
  deleting it on failure would break R1's guarantee.
- 🔵 **Testability**: Watcher and reader-thread checks can pass
  vacuously — no requirement that samples span the exchange.
- 🔵 **Testability**: "mtime no later than the build's start" cannot be
  observed from outside.
- 🔵 **Testability**: No criterion that the next run rebuilds after a
  failed exchange.
- 🔵 **Testability**: No automated scenario for the stub writing into
  `dist/` mid-build, or for `EEXIST` on creation.
- 🔵 **Testability**: The swap tests are not said to make the real
  exchange call on the CI runners.
- 🔵 **Dependency**: PP-960 missing from `relates_to` and References.
- 🔵 **Dependency**: Linux CI lanes reaching `build:frontend` not named
  as consumers; the Linux host for the hand checks is not named.
- 🔵 **Completeness**: No section to record the hand-verified results.
- 🔵 **Scope**: The narrowed supported environments are not in the
  Summary.
- 🔵 **Clarity**: The Summary blames the wait on emptying rather than on
  PP-959's `wait_for`; the unit-test criterion lists checks by
  shorthand; a clipped Technical Notes sentence.
- 🔵 Suggestions: verification mode untagged on several criteria;
  unsupported environments not documented for developers; value to
  PP-953 rests on an unmeasured assumption; file slug.

### Assessment

All three pass-2 majors are resolved. One new major remains, a single
ambiguous phrase on the failure path, with an obvious fix: remove the
created `dist/` only while it is still empty, which `rmdir` does
atomically. The rest are minor tightenings. The item is acceptable for
planning as it stands, and is better with those fixes.

## Re-Review (Pass 4) — 2026-12-14T00:31:11+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: "Any `dist/` it created empty" has two readings —
  Resolved (removed only while still empty; a placeholder stays)
- 🔵 **Testability**: Watcher and reader-thread checks can pass
  vacuously — Resolved (at least one sample of each build)
- 🔵 **Testability**: Stamp start time unobservable — Resolved
- 🔵 **Testability**: No rebuild check after a failed exchange —
  Resolved
- 🔵 **Testability**: No mid-build stub or `EEXIST` scenario — Resolved
- 🔵 **Testability**: Real exchange on CI runners — Resolved
- 🔵 **Dependency**: PP-960 missing from `relates_to` — Resolved
- 🔵 **Dependency**: Linux CI consumers; Linux hand-check host —
  Resolved, with small follow-ons below
- 🔵 **Completeness**: No section for hand-verified results — Resolved
- 🔵 **Scope**: Narrowed support not in the Summary — Resolved
- 🔵 **Clarity**: Summary cause, ignore-file paths, shorthand labels,
  clipped sentence — Resolved
- 🔵 File slug — Still present (deliberately skipped)

### New Issues Introduced

- 🟡 **Clarity**: The leftover-file criterion's rationale (Vite's
  deterministic hashes) assumes real Vite, but the preamble lets it run
  over the fake build step; several criteria do not say which.
- 🔵 **Testability**: Over a fake build, the leftover check passes
  vacuously unless the fake names assets by a source hash.
- 🔵 **Testability / Completeness**: The `tasks/README.md` clause in R4
  has no criterion.
- 🔵 **Testability**: The real-Vite watcher may miss the new build if it
  stops sampling at exit; "only build output beside `dist/`" is
  unbounded; the overlap check assumes the tasks are not skipped.
- 🔵 **Clarity**: "Build" names the task, the build step and the output;
  R1 and R7 guarantees have no stated end; R4 mixes the no-`dist/` and
  previous-build cases; "the tree from the second build's exchange" is
  ambiguous; "16 s gap" mixes the wait and the gap; macOS jobs listed
  under the Linux path.
- 🔵 **Dependency**: `ubuntu-24.04` missing from External; how the
  one-off Linux run happens; glibc 2.28+ for developer machines.
- 🔵 Suggestions: errors outside the unsupported set; the stub-assert
  criterion's lane; overlap with other PP-953 children; the size versus
  the unmeasured speed-up; support change as a separate decision; file
  slug.

### Assessment

The pass-3 major is resolved. One new major remains, about whether
some criteria run real Vite or the fake build step, plus wording
tightenings. Findings now come from ever finer reading rather than from
gaps in the design: each pass resolves its predecessor's majors and
surfaces a smaller set. The item is ready for planning.

## Re-Review (Pass 5) — 2026-12-14T00:36:08+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: Fake build or real Vite in the leftover-file criterion
  — Resolved (preamble; fake names assets by source hash; real-Vite
  comparison moved into the hand check)
- 🔵 **Testability / Completeness**: README clause has no criterion —
  Resolved
- 🔵 **Testability**: Watcher tail, unbounded listing, skipped tasks —
  Resolved
- 🔵 **Clarity**: "Build" senses, unbounded guarantees, R4 cases,
  ambiguous tree reference, "16 s gap", macOS under Linux path —
  Resolved
- 🔵 **Dependency**: `ubuntu-24.04`, Linux hand-check host, developer
  glibc — Resolved
- 🔵 Suggestions: errors outside the unsupported set, stub-assert lane,
  sibling overlap — Resolved. File slug — Still present (deliberately
  skipped).

### New Issues Introduced

- 🟡 **Testability**: No criterion (or requirement) covers the build
  step failing before the exchange — the commonest failure; an
  implementation that swaps in a partial staged output would pass.
- 🟡 **Testability**: Nothing confirms the real exchange call runs — the
  inode and reader-thread criteria would also pass for a two-rename
  swap, so the automated atomicity proof rests on an unverifiable
  criterion.
- 🟡 **Testability**: The reader-thread criterion is not deterministic
  (one-way signal) and does not say the handle is reopened per sample,
  nor define "one whole output".
- 🔵 **Testability**: The retention criterion needs a source change
  before each further run; the `EEXIST` criterion needs a named seam.
- 🔵 **Completeness / Scope**: The ignore behaviour has a criterion but
  no requirement; `test:unit:tasks` on both `test-unit` legs is
  assumed, not stated (it is: `test:unit` includes it).
- 🔵 **Clarity**: "Run" has three senses (a `mise run`, an executing
  `build:frontend`, a skipped one); R1's "before" and "previous
  output" omit the empty and placeholder states.
- 🔵 **Dependency**: Dev builds not classified against R3
  (`build:server:dev` depends on neither task); the
  `workflow_dispatch` fallback needs the workflow on the default
  branch.
- 🔵 **Scope**: The critical-path assumption is still unchecked.
- 🔵 Suggestions: R4's split when `dist/` appears mid-run; the fake
  build step "writing the stub's placeholder" mixes test and system
  actors; musl 1.2.6+ support unstated; Summary opens with history;
  file slug.

### Assessment

The pass-4 major is resolved. Pass 5's testability lens read the
criteria as test specifications and found three real gaps, which push
the count over the REVISE threshold. One is a genuine requirement gap
(a build step that fails before the exchange); the other two concern
how the automated tests prove atomicity. All have direct fixes.

## Re-Review (Pass 6, testability only) — 2026-12-14T01:04:33+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Build step failing before the exchange — Resolved
  (Requirement 9, with failing and killed-run criteria)
- 🟡 **Testability**: Nothing confirms the real exchange call runs —
  Resolved (wrapped `renameat2`/`renamex_np`, called once with both
  paths, unskipped on both CI legs)
- 🟡 **Testability**: Reader thread not deterministic — Resolved
  (two-way handshake; `dist/` reopened each sample)
- 🔵 **Testability**: Retention criterion and `EEXIST` seam — Resolved
- 🔵 Minors from the other lenses in pass 5 (ignore requirement, "run",
  R1 states, R4 split, dev builds, `workflow_dispatch`, musl) — fixed
  in the work item but not re-reviewed, since only testability ran.

### New Issues Introduced

- 🔵 **Testability**: Whether `dist/` is created before or after the
  build step is unstated, and a criterion depends on it.
- 🔵 **Testability**: Build-step failure when `build:frontend` created
  `dist/` has no criterion.
- 🔵 **Testability**: Exchange failure after `dist/` appeared
  (`EEXIST`) has no criterion.
- 🔵 **Testability**: The kill criterion names no signal and no
  observable evidence of cleanup.
- 🔵 **Testability**: The ignore criterion's procedure and lane are not
  concrete.
- 🔵 Suggestions: no evidence for "unskipped"; the "unsupported" phrase
  is not pinned.

### Assessment

All three pass-5 majors are resolved, and the testability lens finds
no new major. The remaining points are narrow test-procedure details.
The item is ready for planning.

### Edits after pass 6 (not re-reviewed)

- `dist/` is created immediately before the exchange, so a failed build
  step has no `dist/` of its own to clean up (Requirement 1 and 9).
- The "unsupported" error phrase is pinned; the kill criterion names
  `SIGKILL` and observable clean-up; the ignore criterion uses
  `git check-ignore` and the Biome patterns; the swap tests have no skip
  condition; a criterion covers an exchange failure after `dist/`
  appeared mid-run.
