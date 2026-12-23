---
type: "work-item-review"
id: "PP-1027-record-the-ci-baseline-inventory-review-1"
title: "Work Item Review: Record the CI baseline inventory"
date: "2026-12-21T09:03:20+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1027"
work_item_id: "PP-1027"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 10
tags: []
last_updated: "2026-12-21T10:14:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Record the CI baseline inventory

**Verdict:** REVISE

The item is precise, well bounded and well linked. It defines its terms,
names the tool as the source of every figure, and proves that with
byte-for-byte offline regeneration. The lenses found one structural
ambiguity, the shape of a test reference. They also found requirements no
criterion checks, chiefly the per-run lane counts and the machine-readable
file that PP-1049 reads, and an external risk not recorded, the Actions
budget. Checking the item against the code on `main` found a blocker no
lens could see: the CI timing tool never marks a `main` run awaiting its
stable-release approval as qualifying, and every green `main` run waits
there.

### Cross-Cutting Themes

- **Test reference shape** (flagged by: clarity, testability). A test is
  listed once with all its OSes, but its reference contains one OS.
- **Requirements with no criterion** (flagged by: completeness,
  testability). These are the per-run lane counts with commits, the
  per-run CPU and cache state, the machine-readable file, the run fields,
  the API budget and the PP-1033 marking.
- **A PP-1045 contract fix and the window** (flagged by: clarity, scope,
  dependency). The item does not say whether such a fix closes the window
  or moves its start.
- **Lanes only pull-request runs run** (flagged by: completeness,
  testability). Identities come only from the baseline `main` run.

### Findings

#### Critical

- 🔴 **Verification against the code**: no `main` run can qualify while
  its stable release awaits approval
  **Location**: Context (qualifying run); Acceptance Criteria 1
  `tasks/shared/ci_timing/qualification.py` judges the run's conclusion,
  and a run awaiting an environment approval gets the reason
  `AWAITING_APPROVAL`. Every green `main` run since PP-1045's merge
  (50686327383, 50708091811, 50710528049, 50716900970) is `waiting` on
  `Approve release`. Rejecting the approval or letting it time out fails
  the run, so only approving a stable release would let a `main` run
  qualify. The 5 qualifying `main` runs AC 1 requires cannot be gathered
  as the tool stands. Needs a user decision.

#### Major

- 🟡 **Clarity / Testability**: the test reference includes one OS, but
  each test is listed once for all its OSes
  **Location**: Requirements: Tests, References; AC 3
- 🟡 **Completeness / Testability**: several requirements have no
  acceptance criterion
  **Location**: Acceptance Criteria
  These are the lane counts per run with commits, the CPU and cache state
  per run, the run fields, the baseline commit rule, the API budget and
  the PP-1033 marking.
- 🟡 **Testability**: nothing checks the machine-readable test file
  PP-1049 consumes
  **Location**: Requirements: Where and how
- 🟡 **Testability**: only whoever holds the gitignored copies can run the
  regeneration check
  **Location**: AC 7
- 🟡 **Dependency**: the risk that the Actions budget runs out during the
  window is not recorded
  **Location**: Dependencies
  The epic expects the budget to run out between 22 and 28 December,
  which makes the cache read-only.

#### Minor

- 🔵 **Clarity**: "lane" is used inconsistently with its own definition
  (Context; Requirements; AC 2 and 3)
- 🔵 **Clarity**: it is unclear what "bonus data" means for 5-CPU runs
  (Figures; AC 6)
- 🔵 **Clarity / Scope / Dependency**: it is unclear how a PP-1045
  contract fix affects the window (Requirements: The runs)
- 🔵 **Clarity**: the window rule does not cover pull-request runs whose
  branch carries an improvement (Requirements: The runs)
- 🔵 **Clarity**: the critical-path endpoints, and whether waits are
  "reported apart", are imprecise (Figures)
- 🔵 **Clarity**: how `main` re-run attempts count, and what "includes
  the run's prerelease" means (The runs; Context)
- 🔵 **Completeness / Testability**: no rule for the identities of a lane
  that only pull-request runs run (Tests; AC 2 and 4)
- 🔵 **Completeness**: the machine-readable file and the place the
  command is documented are not named (Where and how)
- 🔵 **Dependency**: the request to PP-1029 is recorded only on PP-1027
  (Dependencies)
- 🔵 **Dependency**: PP-1034, PP-1043 and PP-1037 are neither blocked nor
  excluded from the rule that closes the window (The runs)
- 🔵 **Dependency**: a PP-1045 contract bug would be a blocker, but
  Dependencies does not list it (Dependencies)
- 🔵 **Scope**: building the regeneration command is implied but not
  scoped (Where and how)
- 🔵 **Scope**: the inventory and the figures are bundled under the
  longest wait (What the inventory holds)
- 🔵 **Testability**: nothing checks that identities match across OSes
  (Assumptions)
- 🔵 **Testability**: the scheduled-workflow criterion is looser than the
  `main.yml` one (AC 5)
- 🔵 **Verification against the code**: `measure:compare-ci` compares two
  arms and refuses a run given in both, and it compares a critical path
  only in a `macos` stratum. The Technical Notes describe it as giving
  one set's spreads directly.

#### Suggestions

- 🔵 **Scope**: the Summary omits deliverables the Requirements add
- 🔵 **Clarity**: the Summary leaves [1] and [2] undefined, and its last
  sentence has an ambiguous actor
- 🔵 **Clarity**: "steps by workflow command" and "latest run" have no
  fixed reference point
- 🔵 **Dependency**: the GitHub login used to read the runs is not named
- 🔵 **Testability**: AC 8's "no gate changed" has no defined check

### Strengths

- ✅ Terms are defined before they carry weight: lane, qualifying run,
  baseline commit, and the identity rule.
- ✅ The tool is named as the source of every figure, and byte-for-byte
  offline regeneration proves the inventory came from it.
- ✅ The window has concrete bounds: a named merge commit and a closed
  list of children that are not improvements.
- ✅ Out of scope and the settled Open Questions send related work to
  PP-1049, the ledger items and PP-1029.
- ✅ The blocks and blocked_by entries in the frontmatter match the body.
- ✅ A lane that breaks PP-1045's contract is a bug to fix, never
  something to record around.

### Recommended Changes

1. **Resolve how a `main` run qualifies** (addresses: the critical
   finding). This needs a user decision.
2. **Fix the shape of a reference** (addresses: the test reference
   shape). Use one entry per leaf and identity, listing its OSes, with
   one reference per OS.
3. **Extend the criteria** (addresses: the requirements with no
   criterion, the machine-readable file, the scheduled-workflow
   criterion, the identity match, and the lanes only pull-request runs
   run).
4. **Make AC 7 verifiable by a reviewer** by re-fetching the named runs
   within GitHub's retention (addresses: the regeneration check).
5. **Record the Actions budget, a PP-1045 contract fix, and the children
   outside the window rule** (addresses: the dependency findings).
6. **Tighten the terms** (addresses: lane, bonus data, critical path,
   re-run attempts, the Summary, and the Technical Notes on
   `compare-ci`).

## Per-Lens Results

### Clarity

**Summary**: Precise and carefully worded. The main problem is that the
test reference contains one OS, while each test is listed once for all
its OSes. Smaller problems are the loose use of "lane", the "bonus data"
for 5-CPU runs, and how a PP-1045 fix affects the window.

**Findings**: the reference shape (major, high); lane usage (minor,
high); bonus data (minor, high); a PP-1045 fix and the window (minor,
medium); pull-request runs of improvement branches (minor, medium); the
critical-path endpoints (minor, medium); `main` re-runs and the meaning
of "includes the run's prerelease" (minor, medium); the Summary's [1],
[2] and actor (suggestion); step attribute and "latest run"
(suggestion).

### Completeness

**Summary**: A complete task. The gaps are requirements with no
criterion and artefacts named less precisely than the index document.

**Findings**: requirements with no criterion (minor, medium); the file
and command are not named (minor, medium); lanes only pull-request runs
run (minor, low).

### Dependency

**Summary**: Dependencies are mapped thoroughly, and the frontmatter and
body match. Four couplings are not recorded.

**Findings**: the Actions budget (major, medium); PP-1029's side of the
request (minor, medium); PP-1034, PP-1043 and PP-1037 (minor, medium); a
PP-1045 contract bug as a blocker (minor, medium); the GitHub login
(suggestion).

### Scope

**Summary**: Mostly one coherent unit with firm boundaries. Building the
regeneration command is implied, the inventory and the figures are
bundled, and a PP-1045 fix's effect on the window is undefined.

**Findings**: the implied tool (minor, medium); the bundled baselines
(minor, medium); a PP-1045 fix and the window (suggestion); the Summary
omits deliverables (suggestion).

### Testability

**Summary**: Unusually verifiable criteria, each with a named oracle. The
gaps are the reference shape, who can run AC 7, the requirements with no
criterion, and the machine-readable file.

**Findings**: the reference shape (major, high); AC 7 can only be run by
whoever holds the copies (major, medium); requirements with no criterion
(major, high); the machine-readable file is unchecked (major, medium);
the identity match across OSes (minor, medium); lanes only pull-request
runs run (minor, medium); AC 5 is loose (minor, medium); AC 8 has no
defined check (suggestion).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

Before this pass the item recorded three coordinator decisions: one shared
inventory module under `tasks/shared/ci_timing/` is the only writer and
reader of `PP-1014-baseline-inventory.json`, and each reference has a
one-line text form that round-trips exactly; a `workflow_dispatch` run of
`runtime-pin-guard.yml` counts as a scheduled one; and PP-1050 is a
blocker in prose only, because a `blocked_by` link to it fails validation
(`DANGLING-REF`) while it is outside this corpus.

### Previously Identified Issues

- 🔴 **Verification against the code**: no `main` run can qualify while
  its stable release awaits approval — Resolved (PP-1050 blocks this item)
- 🟡 **Clarity / Testability**: reference shape — Resolved, but see the
  new finding on whether the run is part of a reference
- 🟡 **Completeness / Testability**: requirements with no criterion —
  Resolved in the main; two window rules still lack one (minor)
- 🟡 **Testability**: machine-readable file unchecked — Resolved
- 🟡 **Testability**: only the copy holder can run regeneration —
  Partially resolved; re-fetching may not reproduce (new major)
- 🟡 **Dependency**: Actions budget — Resolved
- 🔵 Minor and suggestion findings of pass 1 — Resolved, except that
  PP-1029's side of the request is still not recorded on PP-1029

### New Issues Introduced

- 🟡 **Clarity**: unclear whether the run is part of a test reference and
  its text form, or recorded beside it
- 🟡 **Clarity**: "qualifying run" says "green", yet a qualifying `main`
  run may have `check-measure-harness` fail; "required job" is undefined
- 🟡 **Testability**: AC 10 compares test entries with an index document
  that does not hold them
- 🟡 **Testability**: re-fetching may not reproduce the files once release
  approvals resolve
- 🟡 **Testability**: the figures are checked only against the code that
  computes them; wall time and the 5-CPU section have no criterion
- 🟡 **Dependency**: PP-1049 has not taken up the shared module or the
  check key (its copy here keys checks "by job, OS and mise task")
- 🟡 **Scope**: the shared module and generator are bundled with the
  wait-bound recording
- 🔵 **Clarity**: check key worded differently in the criterion; window
  stated by time in the Summary and by ancestry in Requirements; the
  identities rule's pull-request-only exception; the digest example
  cannot round-trip; epic jargon unglossed
- 🔵 **Completeness**: PP-1050 absent from `blocked_by`; two window rules
  with no criterion; regeneration inputs omit the scheduled and left-out
  runs
- 🔵 **Dependency**: PP-1029 not updated; no owner for naming checks by
  key in the ledger; CI-changing work from outside the epic; PP-1034 not
  linked
- 🔵 **Testability**: the left-out runs have no defined population; the
  API budget has no evidence; the measure lane when its job fails; the
  round-trip cases omit quotes, backslashes and separators; AC 17 misses
  changes under `tasks/`

### Assessment

Seven major findings, so the item still needs revision. All are
structural or wording fixes inside the decided design. The scope finding
is answered by recording why the module stays here: the coordinator
placed the shared model in this item so that the generator and PP-1049's
reader cannot drift. PP-1049's side of the contract cannot be edited
from this item and is raised with the coordinator.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: whether the run is part of a reference — Resolved
- 🟡 **Clarity**: "qualifying run" and the failing harness job — Resolved
  (judged jobs defined; the baseline `main` run is the latest whose
  `check-measure-harness` succeeded)
- 🟡 **Testability**: AC 10 against an index without tests — Resolved
- 🟡 **Testability**: re-fetching after approvals resolve — Resolved
  (copy digests; a differing re-fetch is inconclusive)
- 🟡 **Testability**: figures checked against their own code — Resolved
  (hand-computed fixture)
- 🟡 **Dependency**: PP-1049 has not taken up the module and key —
  Partially resolved: recorded in Dependencies for PP-1049's owner;
  PP-1049 itself is not edited from this item
- 🟡 **Scope**: module bundled with the recording — Resolved by recorded
  rationale; a staged delivery is still suggested (minor)
- 🔵 Pass 2 minors — Resolved, except PP-1050 still absent from
  `blocked_by` (cannot validate yet)

### New Issues Introduced

- 🟡 **Clarity / Testability**: the window ends at the first improvement
  merge, which this item blocks, so "every run in the window" has no
  fixed population when the inventory is recorded
- 🟡 **Clarity**: unclear whether the contract-break rule covers every run
  in the set or only the runs that supply identities
- 🟡 **Dependency**: improvement children split out later would not carry
  the `blocked_by` edge that keeps them out of the window
- 🔵 **Clarity**: "pull-request-only lane" broader than its name; "failed
  tests included"; which job stands for the published prerelease; who
  "the user" and "the operator" are; "pipeline" defined late; the ubuntu
  stratum's CPU count
- 🔵 **Testability**: no check for an improvement on a pull-request
  branch; the shell-argument check is vague; the critical-path figure's
  shape; the no-change criterion covers only two directories; the fetch
  list's completeness
- 🔵 **Completeness**: re-run attempts and partial lanes in the index have
  no criterion
- 🔵 **Dependency**: PP-1029 could close before the run list exists;
  PP-1049 note omits PP-1050 and pull-request-only lanes; reuse of
  PP-1020's comparison code is an unstated assumption
- 🔵 **Scope**: staged delivery; kind; the Summary's ledger sentence

### Assessment

Three major findings, all wording and boundary fixes within the decided
design. The item needs one more pass.

## Re-Review (Pass 4) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity / Testability**: the window has no end at recording —
  Resolved (a recorded cut-off bounds the runs to account for)
- 🟡 **Clarity**: which runs the contract-break rule covers — Resolved
- 🟡 **Dependency**: improvements split out later — Resolved
- 🔵 Pass 3 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Clarity**: "stratum" is defined as an OS and CPU count but
  Figures groups ubuntu whatever its CPU count
- 🟡 **Clarity**: "baseline `main` run" names both the single run behind
  the baseline commit and a per-lane fallback run
- 🟡 **Testability**: regeneration does not name its inputs beyond the
  saved copies (the chosen runs, cut-off, fetch log, pull-request
  evidence and git ancestry)
- 🟡 **Testability**: no defined source runs for each pipeline's jobs,
  steps and checks
- 🔵 **Clarity**: "the set" undefined; the 3-CPU condition's reach; a job
  awaiting approval; the cross-OS critical path; dense Summary; the
  actor who raises a contract bug; aggregate tasks in check keys
- 🔵 **Testability**: the shell clause verifies little and the text
  form's stability is untested; check keys have no text form; fixture
  gaps; a digest for every run; fetches across a window edge; the
  scheduled run's outcome; non-blocking contract bugs unchecked
- 🔵 **Completeness**: a lane from a non-baseline `main` run has no
  criterion or JSON entry
- 🔵 **Dependency**: later tool changes and regeneration; PP-1049's early
  start; the shared API budget; whether recording waits on the Actions
  limit
- 🔵 **Scope**: staged delivery versus the blocks edge; no bound on the
  wait for runs; the 5-CPU section's consumer

### Assessment

Four major findings, all definitions or named inputs within the decided
design. One more pass.

## Re-Review (Pass 5) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: "stratum" — Resolved (two strata; the 5-CPU section is
  not one)
- 🟡 **Clarity**: two meanings of "baseline `main` run" — Resolved (lane
  source runs)
- 🟡 **Testability**: regeneration inputs — Partially resolved: named,
  but git ancestry may be missing from a clean clone (below)
- 🟡 **Testability**: source runs for checks — Resolved (check source
  runs)
- 🔵 Pass 4 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Clarity**: "identities from the baseline commit alone" and "count
  at the baseline commit" contradict lane source runs
- 🟡 **Clarity**: Context gives applying gate-change mappings to this
  item; Out of scope gives it to PP-1049
- 🟡 **Clarity**: whether `test:*` aggregate tasks are baseline checks
- 🟡 **Testability**: a clean clone may lack pull-request commits, so
  ancestry cannot be computed offline
- 🔵 **Clarity**: "qualifying runs" versus the set in Figures; a run-on
  Figures sentence; which contract fixes reset the window; baseline
  count per lane or per pipeline; garden-path fallbacks; Summary
  appositives; overloaded "check" and "Bonus data"
- 🔵 **Testability**: the fetch log does not name runs or other API
  reads; step attribution unchecked; the CLI-argument test has no
  target; the 5-CPU section's contents unchecked; PP-1020's results
  unchanged unchecked; the no-improvement proxy's fields; even-sized
  medians
- 🔵 **Completeness**: the new task is unnamed; its README entry has no
  criterion
- 🔵 **Dependency**: only the baseline part of PP-1029 should wait; the
  scheduled run may expire earlier
- 🔵 **Scope**: no decision point if the runs are slow to gather; the
  figures' consumer is unnamed

### Assessment

Four major findings, all consistency or verifiability fixes within the
decided design. One more pass.

## Re-Review (Pass 6) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: identities "from the baseline commit alone" — Resolved
- 🟡 **Clarity**: who applies gate-change mappings — Resolved (PP-1049)
- 🟡 **Clarity**: `test:*` aggregates as checks — Resolved (excluded)
- 🟡 **Testability**: ancestry in a clean clone — Resolved (recorded
  among the operator's choices, checked against git where present)
- 🔵 Pass 5 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Clarity / Testability**: AC 1 applies the contract-fix window
  reset to every fix, though Requirements limit it to fixes for lane
  source run breaks
- 🟡 **Testability**: the regeneration fixture test Dependencies relies
  on has no criterion
- 🔵 **Clarity**: ubuntu critical-path jobs and the ubuntu spreads; the
  tool's strata versus the inventory's; the pull-request job list's
  source; "window" undefined; lane source runs after a reset; dense
  criteria; "before" for the scheduled run
- 🔵 **Testability**: no failure outcome for an ancestry mismatch;
  re-fetching `main` runs is nearly always inconclusive; the first
  improvement merge unrecorded; the naming rule for the proxy
- 🔵 **Completeness**: the index's contents not listed together; the
  recorded choices' format
- 🔵 **Dependency**: runner contention from experiment runs; the
  `check-measure-harness` precondition; PP-961
- 🔵 **Scope**: criteria not split by delivery stage; "documents under
  `meta/`" open-ended; the Summary omits the recorded choices

### Assessment

Two major findings, both fixed after this pass along with most minors:
AC 1 now limits the reset to lane source run breaks, and a criterion
requires the committed regeneration fixture test. One more pass.

## Re-Review (Pass 7) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity / Testability**: AC 1's contract-fix clause — Resolved
- 🟡 **Testability**: no regeneration fixture criterion — Resolved
- 🔵 Pass 6 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Completeness**: regeneration's "exactly these inputs" omitted
  facts the index must hold (first improvement merge, contract fixes,
  overlapping runs, bugs for other runs)
- 🟡 **Testability**: the first improvement merge, overlapping runs and
  evidence patterns had no criterion
- 🟡 **Dependency**: PP-1047 and PP-1044 are PP-1014 children neither
  blocked nor classified as not improvements, so either could close the
  window
- 🟡 **Clarity**: "main" names a workflow, branch, pipeline and file, and
  the source of each pipeline's job list was stated two ways
- 🔵 **Clarity**: strata senses; the check-key sentence; the Tests bullet
  narrower than lane source runs; terms used before definition; "a fix
  to PP-1045's contract"; overlap span; "the user"
- 🔵 **Testability**: index versus JSON scope; the comparison-code
  baseline output; self-reported API counts
- 🔵 **Dependency**: PP-1050 gates recording, not the module
- 🔵 **Scope**: the figures' consumer; criteria not split by stage; the
  check-key text form ahead of the ledger extension

### Assessment

Four major findings, each fixed after this pass: the recorded choices
now hold every fact no copy supplies, with a criterion; PP-1044 (which
verifies [1]) and PP-1047 (a fix for flaky lanes that changes no gate,
with no improvement number in the epic) are listed as not improvements;
and each pipeline's job list is its check source run's jobs plus the
rest of `main.yml` at the baseline commit, marked not run. One more pass.

## Re-Review (Pass 8) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Completeness**: regeneration inputs omitted facts — Resolved
- 🟡 **Testability**: first merge, overlaps and patterns unchecked —
  Resolved
- 🟡 **Dependency**: PP-1047 and PP-1044 unclassified — Resolved
- 🟡 **Clarity**: the source of each pipeline's job list — Resolved
- 🔵 Pass 7 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Clarity**: "the inventory" shifts between the pair of files, the
  JSON file and the index
- 🟡 **Clarity**: "created" and "latest" undefined for re-run attempts
- 🟡 **Testability**: any golden-file test meets the format-version
  guard, and nothing regenerates the real inventory after later changes
- 🔵 **Clarity**: the check-key exclusion wording; two senses of
  stratum; window and set used before definition; `ci-experiment/`
  runs in the accounting; the PP-1020 mappings sentence; bare "the
  baseline"
- 🔵 **Testability**: overlapping runs have no candidate population;
  mixed task-and-command steps; invariants checked only by hand; other
  items' updates not listed; the first criterion bundles a dozen checks
- 🔵 **Completeness**: per-pipeline not-run jobs and the choices' format
  version have no criterion
- 🔵 **Dependency**: merge order of PP-1050 and the module; PP-1029's
  baseline part tracked only in prose
- 🔵 **Scope**: two stages without grouped criteria; accounting cost
  grows with the window; the check-key text form ahead of its consumer

### Assessment

Three major findings, fixed after this pass: "the inventory" is defined
as the two files, an attempt's time as its start, the format version is
tied to a table of fixture digests, and the task now checks the
inventory's invariants. One more pass.

## Re-Review (Pass 9) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: "the inventory" — Resolved (the two files)
- 🟡 **Clarity**: attempts' time — Partially resolved: defined, but
  "created" survived in Summary, the window and AC 1 (fixed after this
  pass)
- 🟡 **Testability**: the format-version guard — Resolved (digest table)
- 🔵 Pass 8 minors — Resolved, apart from those restated below

### New Issues Introduced

- 🟡 **Scope**: the reusable module and generator are bundled with the
  time-bound recording; a sibling item for the module is suggested
  (raised before in pass 2; a design decision, not changed here)
- 🟡 **Testability**: no oracle for which real steps run a mise task
  (fixed: the index records each step's attribution by a stated rule)
- 🟡 **Testability**: the accounted population was not frozen (fixed:
  attempts up to the cut-off as a recorded listing showed them)
- 🟡 **Clarity**: creation time and attempt time mixed (fixed)
- 🟡 **Clarity**: the set was an operator's choice with no left-out
  reason for unchosen runs (fixed: the set is every admitted attempt)
- 🟡 **Clarity**: two senses of stratum (fixed: a separate critical-path
  section)
- 🟡 **Dependency**: PP-1049's contract omitted where checks come from
  (fixed in Dependencies; PP-1049 itself still needs the update)
- 🔵 **Dependency**: PP-1034 carries improvement number [15] in the epic
  but is exempted as a probe with no blocking edge; module merge order
  against PP-1050; no fallback if PP-1029 does not take up the runs
- 🔵 **Clarity**: jargon before definition; the check-key wording;
  "changes no test" (fixed)
- 🔵 **Testability**: overlap candidates; README and choices-version
  criteria; ancillary API reads; who verifies regeneration
- 🔵 **Scope**: figures could follow the run selection; "task" kind;
  check-key text form ahead of its consumer

### Assessment

Seven major findings. Six are fixed after this pass; the seventh, the
scope split, is a design decision returned to the coordinator. Across
nine passes each round of fixes has drawn new major findings, mostly
on wording added to answer the round before, so the review is stopped
here with the item left at `draft`.

## Re-Review (Pass 10) — 2026-12-21

**Verdict:** COMMENT

All five lenses, run fresh on the item as split: the model and generator
now belong to PP-1051, and this item only records the baseline with its
task.

### Previously Identified Issues

- 🟡 **Scope**: module and generator bundled with the recording —
  Resolved (split into PP-1051)
- 🟡 Pass 9 testability, clarity and dependency majors — Resolved, or
  moved with the generator to PP-1051

### New Issues Introduced

- 🟡 **Testability**: the overlap record had no defined set of runs to
  check against, so "none did" could not be checked (fixed: those runs
  are every run on a `ci-experiment/` branch and of a workflow PP-1043,
  PP-1015's harness or PP-1034 added, as the listing showed them, listed
  in the index with their spans)
- 🔵 **Scope**: the 5-CPU section criterion re-checked generator output
  that PP-1051 owns (fixed: criterion removed; the third criterion still
  requires those runs to be listed as left out)
- 🔵 **Completeness / Testability**: the need for a baseline `main` run
  with a successful `check-measure-harness` job had no criterion (fixed:
  added to the fourth criterion)

Open minors, left as they are:

- 🔵 **Clarity / Completeness / Dependency**: PP-1050 is a blocker that
  appears only in the prose; it can go into `blocked_by` once the item
  exists. No owner is named for raising it.
- 🔵 **Dependency**: PP-1049's own `blocked_by` still names PP-1027 and
  not PP-1051, which contradicts "its build waits only on PP-1051"; this
  needs fixing in PP-1049.
- 🔵 **Dependency**: PP-1029's baseline part has no tracked edge if
  PP-1029 closes first.
- 🔵 **Clarity**: the set and the cut-off are defined in terms of each
  other; "run" is used where "attempt" is meant (5-CPU rule, overlap
  spans, scheduled run); epic terms ("decision rule", "arm", bracketed
  numbers) are used before they are defined.
- 🔵 **Clarity / Testability**: the first and the regeneration criteria
  are dense, and the first bundles about ten checks; the runner-label
  requirement and its criterion compare at different points (cut-off
  against baseline commit, and jobs no run executed).
- 🔵 **Testability**: the listing that completeness is judged against is
  recorded by time only, not by content; "with its published prerelease"
  names no evidence beyond qualification.
- 🔵 **Scope / Completeness**: no time-box on the wait for qualifying
  runs, which 21 items depend on; the Assumptions section is thin; the
  other-item updates are tied to an item that finishes late; the audit
  records (API reads, overlaps) add to the operator's work.

### Assessment

One major finding, fixed. With no critical finding and fewer majors than
the threshold, the verdict is COMMENT. The item converged once the
generator moved out, and is set to `ready`, with the minors above left
open.
