---
type: "work-item-review"
id: "PP-1017-tidy-the-ci-caches-review-1"
title: "Work Item Review: Tidy the CI caches"
date: "2027-01-02T13:03:50+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1017"
work_item_id: "PP-1017"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2027-01-02T13:07:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Tidy the CI caches

**Verdict:** REVISE

The item is one coherent task with dated measurements and clear limits to its
scope. Six major findings remain. Most are criteria that a correct change
would fail, or requirements that no criterion checks. One is a coupling with
PP-1127, whose designs could leave the caches without a writer.

### Cross-Cutting Themes

- **Release-guard entry** (flagged by: clarity, completeness, scope,
  testability): no baseline for the comparison and no criterion for the
  decision.
- **Tools cache match** (flagged by: clarity, testability): the first run
  after the merge and the release jobs cannot meet the criterion.
- **Overlap with PP-1028 and PP-1127** (flagged by: dependency, scope): who
  owns the key, and who may save.

### Findings

#### Major

- 🟡 **Clarity**: "Compiles no more third-party crates" has no stated baseline
  **Location**: Requirements
  Requirement 4 drops the release-guard cache entry "if the job then compiles no
  more third-party crates on a full match". This can mean no more than it
  compiles today, or none at all.
- 🟡 **Clarity**: "Every job" reports a match, but release jobs restore no
  tools cache
  **Location**: Acceptance Criteria
  The criterion on qualifying runs says "every job whose tools did not change
  reports a tools cache match". Requirement 5 says `prerelease` and `release`
  restore no tools cache, and the epic's qualifying `main` runs include the
  prerelease.
- 🟡 **Dependency**: PP-1127 could leave no job that saves the caches
  **Location**: Dependencies
  The PP-1127 entry asks only that one job still saves the shared tools cache.
  It omits the cargo caches, and PP-1127's design a lets no non-release job save
  on `main`.
- 🟡 **Testability**: First run after the merge cannot report a tools cache
  match
  **Location**: Acceptance Criteria
  The sixth criterion wants a tools cache match from every job whose tools did
  not change, across the 8 `main` runs after the merge. The merge introduces a
  new key, so its own `main` run finds no entry.
- 🟡 **Testability**: The release-guard cache decision has no criterion
  **Location**: Requirements
  Requirement 4 drops the `cli -> target/release-guard` entry if
  `test-integration` compiles "no more third-party crates on a full match". No
  criterion checks this, and the baseline for "no more" is not named.
- 🟡 **Testability**: Dependency-change measurement has no defined trigger
  **Location**: Acceptance Criteria
  The last criterion needs install time and crates compiled on a second push of
  a pull request that changes a dependency. It names no run, and tool changes
  and Rust dependency changes affect different figures.

#### Minor

- 🔵 **Clarity**: GB and GiB are mixed despite the stated convention
  **Location**: Drafting Notes
  Drafting Notes say GB means 10^9 bytes unless GiB is written. Yet the cost
  formula uses 252, the GiB figure, with a price per GB, and the table sets
  270.7 GB against a 250 GB limit.
- 🔵 **Clarity**: Requirement 6 does not state the harness outcome plainly
  **Location**: Requirements
  Requirement 6 says the harness must "give an experiment that asks to save an
  entry of its own", then that it would treat an "only on `main`" condition "as
  a save" while the branch saves nothing. The link between the two is left to
  the reader.
- 🔵 **Completeness**: Three requirements have no acceptance criterion
  **Location**: Acceptance Criteria
  No criterion covers Requirement 4 (drop or keep the `cli ->
  target/release-guard` entry and record the numbers), Requirement 5 (release
  jobs unchanged), or the shared macOS prefix in Requirement 3.
- 🔵 **Dependency**: PP-1028 removes the reason for the separate E2E prefix
  **Location**: Acceptance Criteria
  A new test must fail if `test-e2e` or `test-visual-regression` uses the shared
  tools prefix, because they keep Rust outside the cached folder. PP-1028
  requires routing `RUSTUP_HOME` in those two jobs, which would remove that
  reason.
- 🔵 **Dependency**: Writable cache and the user's budget are not listed
  **Location**: Dependencies
  The epic says the Actions cache becomes read-only when the organisation's
  budget runs out, and only the user can raise it. PP-1028 lists a writable
  cache as a prerequisite; this item mentions the budget only as out of scope.
- 🔵 **Dependency**: Sibling merges could disturb the 8-day window
  **Location**: Acceptance Criteria
  Storage and new entries are judged 8 days after the merge, and regressions
  over the next 8 qualifying runs. PP-1028 and PP-1016 may add caches, but no
  ordering keeps them out of that window.
- 🔵 **Dependency**: PP-1126 and PP-1039 constraints are missing
  **Location**: Dependencies
  Requirement 5 relies on PP-1126, whose test guards the release jobs' cache
  setup and names, but Dependencies omits it. PP-1039's entry says only that it
  is done, though it requires any shared cargo key to start with the manifest
  hash.
- 🔵 **Scope**: Parent epic still assigns the tools cache key to PP-1028
  **Location**: Dependencies
  This item takes over the tools cache key from PP-1028, but epic PP-1014 still
  lists "the mise cache keyed on tool pins" under PP-1028 and describes PP-1017
  without it.
- 🔵 **Scope**: Requirement 4 is a separable, conditional investigation
  **Location**: Requirements
  Requirement 4 drops the `cli -> target/release-guard` cargo cache entry only
  if a compile measurement allows it. The Summary and Acceptance Criteria do not
  mention it, and no storage saving is attributed to it.
- 🔵 **Testability**: Release jobs and the macOS prefix are not checked
  **Location**: Acceptance Criteria
  Requirement 5 keeps `prerelease` and `release` without a tools cache restore
  and with their own cargo cache names. Requirement 3 gives the macOS unit and
  integration jobs one shared prefix.
- 🔵 **Testability**: Pull-request cache check lacks a procedure
  **Location**: Acceptance Criteria
  The fourth criterion covers every cache entry created for a pull request over
  8 days, but does not say how or when to list them. Entries unused for 7 days
  are removed, so one listing on day 8 can miss some.
- 🔵 **Testability**: Storage reading can include other work's caches
  **Location**: Acceptance Criteria
  The 60 GB check reads total repository usage once, 8 days after the merge.
  Saving experiments for PP-1016 and PP-1028 wait for this item to free space,
  so their `ci-experiment-` entries could be in that total.

#### Suggestions

- 🔵 **Clarity**: "One copy of the Linux tools" overstates the sharing
  **Location**: Summary
  The Summary says the task "stores one copy of the Linux tools instead of
  seven". Requirement 3 shares an entry only among seven Linux Rust jobs, keeps
  `test-e2e` and `test-visual-regression` apart, and also merges two macOS jobs.
- 🔵 **Clarity**: Epic terms are used without a pointer at the point of use
  **Location**: Acceptance Criteria
  The criteria rely on "qualifying" runs, "the epic's rule for PP-1017" and "the
  ledger". The epic defines all three, but the item points to it only for the
  cache plan and guardrails.
- 🔵 **Completeness**: The special regression rule is not summarised
  **Location**: Acceptance Criteria
  The regression criterion relies on "the epic's rule for PP-1017" without
  stating it. The epic gives this item an exception: the pooled rule from before
  PP-1063, with no 2 s floor, which the ledger entry must mention.
- 🔵 **Completeness**: Frontmatter lags the body
  **Location**: Frontmatter: blocked_by, last_updated
  `blocked_by` lists PP-1039, PP-1020, PP-1027 and PP-1015, while Dependencies
  says all four are done and nothing blocks the item. `last_updated` is 23
  December 2026, yet the Context holds data read on 2 January 2027.
- 🔵 **Scope**: Three levers could be delivered or reverted separately
  **Location**: Requirements
  Saving only on `main`, re-keying the tools cache and sharing one entry across
  seven jobs serve one goal, but each could ship or be reverted alone. The item
  does not say whether they land together.
- 🔵 **Testability**: Harness criterion omits the case that breaks
  **Location**: Acceptance Criteria
  Requirement 6 describes a specific failure: the harness treats an "only on
  `main`" condition as a save, so an experiment branch saves nothing. The
  criterion says only that a saving experiment "still saves", without naming
  that input.

### Strengths

- ✅ The Terms paragraph defines tools cache, cargo cache and never restored
  before the figures use them.
- ✅ All seven Linux Rust jobs are named, and the two Linux jobs that stay
  apart are named with the reason.
- ✅ The Summary states the three concrete changes and their expected storage
  and cost effect, and says plainly that almost no job gets faster.
- ✅ The Context explains the motivation with dated measurements, defines its
  terms, and corrects an outdated claim from the draft.
- ✅ Resolved blockers are still named, and PP-1039, PP-1020, PP-1027 and
  PP-1015 are each marked done in their own files.
- ✅ The practical wait of PP-1016 and PP-1028 is explained by the harness's 20
  GB headroom rule, even though no formal block exists.
- ✅ The main requirements serve one purpose, lower cache storage and cost, and
  the Summary says plainly that the item claims almost no time saving.
- ✅ The out-of-scope list names new caches, save permissions, CodeQL caches
  and the size limit, and gives the owning item or person for most of them.
- ✅ The tools cache key criterion lists one negative case and three positive
  cases, so it translates directly into tests.
- ✅ The storage criterion gives a command, a date and a limit, and the
  Assumptions section explains how the limit was derived.

### Recommended Changes

1. **State the baseline of the release-guard comparison** and add a criterion
  for the decision (addresses the four findings on it).
2. **Start the window after the first `main` run has saved the new keys**, and
  count only jobs that restore a tools cache (addresses: First run after the
  merge cannot report a tools cache match; "Every job" reports a match).
3. **Use a deliberate test pull request** for the cost of a dependency change
  (addresses: Dependency-change measurement has no defined trigger).
4. **Cover both kinds of cache in the PP-1127 entry**, and list the budget,
  PP-1126, PP-1039 and the order with the siblings (addresses the dependency
  findings).
5. **Check the macOS pair and the release jobs in the workflow tests**
  (addresses: Release jobs and the macOS prefix are not checked).
6. **Use one unit throughout** (addresses: GB and GiB are mixed despite the
  stated convention).

## Per-Lens Results

### Clarity

**Summary**: The work item is mostly unambiguous: it defines its cache terms,
names the affected jobs and explains its numbers. Two statements have more
than one reasonable reading or conflict with another section: the comparison
in Requirement 4 and the tools-cache match criterion for release jobs. Unit
handling and the harness requirement also need tightening.

**Strengths**:

- The Terms paragraph defines tools cache, cargo cache and never restored
  before the figures use them.
- All seven Linux Rust jobs are named, and the two Linux jobs that stay apart
  are named with the reason.
- Requirement 2 states both what must change the key and what must not, and
  the second criterion mirrors it.
- The item says openly where it departs from its earlier draft and takes the
  key work over from PP-1028, which prevents conflicting readings across
  items.

**Findings**:

- 🟡 **"Compiles no more third-party crates" has no stated baseline** (major,
  high confidence), Requirements

  Requirement 4 drops the release-guard cache entry "if the job then compiles no
  more third-party crates on a full match". This can mean no more than it
  compiles today, or none at all.

  **Impact**: The two readings can give opposite decisions on whether to keep
  the entry.

  **Suggestion**: State the comparison explicitly, for example against the job's
  current count on a full match, and say which runs supply it.

- 🟡 **"Every job" reports a match, but release jobs restore no tools cache**
  (major, medium confidence), Acceptance Criteria

  The criterion on qualifying runs says "every job whose tools did not change
  reports a tools cache match". Requirement 5 says `prerelease` and `release`
  restore no tools cache, and the epic's qualifying `main` runs include the
  prerelease.

  **Impact**: Read literally, the criterion cannot be met on `main` runs.

  **Suggestion**: Limit it to jobs that restore a tools cache, and say how the
  first `main` run, which has no entry under the new key, counts.

- 🔵 **GB and GiB are mixed despite the stated convention** (minor, high
  confidence), Drafting Notes

  Drafting Notes say GB means 10^9 bytes unless GiB is written. Yet the cost
  formula uses 252, the GiB figure, with a price per GB, and the table sets
  270.7 GB against a 250 GB limit.

  **Impact**: Readers cannot tell which unit the limit, the price or the 60 GB
  criterion uses.

  **Suggestion**: State the unit for each of the three, and place the convention
  beside the first table.

- 🔵 **Requirement 6 does not state the harness outcome plainly** (minor,
  medium confidence), Requirements

  Requirement 6 says the harness must "give an experiment that asks to save an
  entry of its own", then that it would treat an "only on `main`" condition "as
  a save" while the branch saves nothing. The link between the two is left to
  the reader.

  **Impact**: An implementer may fix the detection but not the resulting save,
  or the reverse.

  **Suggestion**: State what the harness should do with a main-only condition
  when an experiment asks to save, and when it does not.

- 🔵 **"One copy of the Linux tools" overstates the sharing** (suggestion,
  medium confidence), Summary

  The Summary says the task "stores one copy of the Linux tools instead of
  seven". Requirement 3 shares an entry only among seven Linux Rust jobs, keeps
  `test-e2e` and `test-visual-regression` apart, and also merges two macOS jobs.

  **Impact**: A reader of the Summary alone expects one Linux entry in total and
  misses the macOS change.

  **Suggestion**: Name the seven Rust jobs as the group and mention the macOS
  pair.

- 🔵 **Epic terms are used without a pointer at the point of use** (suggestion,
  medium confidence), Acceptance Criteria

  The criteria rely on "qualifying" runs, "the epic's rule for PP-1017" and "the
  ledger". The epic defines all three, but the item points to it only for the
  cache plan and guardrails.

  **Impact**: A reader must search a long epic to learn that PP-1017 has its own
  regression rule, unlike its siblings.

  **Suggestion**: Add the three terms to the Terms paragraph, naming the epic
  section that defines each.

### Completeness

**Summary**: The work item is structurally complete for a task: every expected
section is present and substantive, and the work is defined precisely enough
to start. The gaps are small. Requirements 4, 5 and part of 3 have no matching
acceptance criterion, the special regression rule is only pointed to, and some
frontmatter lags the body.

**Strengths**:

- The Summary states the three concrete changes and their expected storage and
  cost effect, and says plainly that almost no job gets faster.
- The Context explains the motivation with dated measurements, defines its
  terms, and corrects an outdated claim from the draft.
- The Requirements are six specific, actionable items with an explicit
  out-of-scope list naming the work items that own the excluded work.
- Assumptions record how the storage and cost estimates were derived and what
  pull requests lose, including what has not been measured.
- Dependencies, Open Questions, Technical Notes and Drafting Notes are all
  populated or explicitly marked as none.

**Findings**:

- 🔵 **Three requirements have no acceptance criterion** (minor, high
  confidence), Acceptance Criteria

  No criterion covers Requirement 4 (drop or keep the `cli ->
  target/release-guard` entry and record the numbers), Requirement 5 (release
  jobs unchanged), or the shared macOS prefix in Requirement 3.

  **Impact**: The item could be closed with the release-guard decision
  unrecorded or the macOS jobs still separate.

  **Suggestion**: Add a criterion for the recorded release-guard outcome, and
  extend the prefix workflow test to the macOS pair and the release jobs.

- 🔵 **The special regression rule is not summarised** (suggestion, medium
  confidence), Acceptance Criteria

  The regression criterion relies on "the epic's rule for PP-1017" without
  stating it. The epic gives this item an exception: the pooled rule from before
  PP-1063, with no 2 s floor, which the ledger entry must mention.

  **Impact**: An implementer could apply the epic's general rule, or omit the
  required ledger note.

  **Suggestion**: Summarise the exception in one sentence, and add the note to
  the ledger criterion.

- 🔵 **Frontmatter lags the body** (suggestion, medium confidence),
  Frontmatter: blocked_by, last_updated

  `blocked_by` lists PP-1039, PP-1020, PP-1027 and PP-1015, while Dependencies
  says all four are done and nothing blocks the item. `last_updated` is 23
  December 2026, yet the Context holds data read on 2 January 2027.

  **Impact**: Someone reading only the frontmatter may think the item is blocked
  or its figures are older.

  **Suggestion**: Update `last_updated`, and clear `blocked_by` unless the
  project keeps completed blockers as history.

### Dependency

**Summary**: Dependencies are mapped well: the four listed blockers are all
marked done, and the practical wait of PP-1016 and PP-1028 is stated. The main
gap is PP-1127, whose candidate designs could leave no job able to save the
caches this item restricts to main. Smaller gaps are PP-1028's effect on the
new prefix test, the need for a writable cache, the post-merge measurement
window, and PP-1126's lasting constraints.

**Strengths**:

- Resolved blockers are still named, and PP-1039, PP-1020, PP-1027 and PP-1015
  are each marked done in their own files.
- The practical wait of PP-1016 and PP-1028 is explained by the harness's 20
  GB headroom rule, even though no formal block exists.
- The transfer of the tools cache key from PP-1028, and the handover of
  PP-1015's live saving check, are both stated.
- GitHub's removal rules and storage price are named as external dependencies.

**Findings**:

- 🟡 **PP-1127 could leave no job that saves the caches** (major, high
  confidence), Dependencies

  The PP-1127 entry asks only that one job still saves the shared tools cache.
  It omits the cargo caches, and PP-1127's design a lets no non-release job save
  on `main`. PP-1127 says the two items must agree on who saves.

  **Impact**: With pull requests restore-only, such a design leaves those caches
  with no writer.

  **Suggestion**: Cover both cache kinds, and record that whichever item is
  refined second takes the other's answer.

- 🔵 **PP-1028 removes the reason for the separate E2E prefix** (minor, high
  confidence), Acceptance Criteria

  A new test must fail if `test-e2e` or `test-visual-regression` uses the shared
  tools prefix, because they keep Rust outside the cached folder. PP-1028
  requires routing `RUSTUP_HOME` in those two jobs, which would remove that
  reason.

  **Impact**: PP-1028 may meet a test that pins an outdated rule.

  **Suggestion**: Note in Dependencies that PP-1028 may revise this rule and its
  test, and remove the transferred key work from PP-1028's Summary.

- 🔵 **Writable cache and the user's budget are not listed** (minor, high
  confidence), Dependencies

  The epic says the Actions cache becomes read-only when the organisation's
  budget runs out, and only the user can raise it. PP-1028 lists a writable
  cache as a prerequisite; this item mentions the budget only as out of scope.

  **Impact**: If the cache is read-only, `main` cannot save the new entries, so
  the tools cache match criterion fails.

  **Suggestion**: Add a writable Actions cache, kept by the user's budget, to
  Dependencies.

- 🔵 **Sibling merges could disturb the 8-day window** (minor, medium
  confidence), Acceptance Criteria

  Storage and new entries are judged 8 days after the merge, and regressions
  over the next 8 qualifying runs. PP-1028 and PP-1016 may add caches, but no
  ordering keeps them out of that window.

  **Impact**: A sibling merged early could break the 60 GB or pull-request entry
  criterion, or blur the cause of a regression.

  **Suggestion**: State that cache-adding siblings merge after the window
  closes, or that their entries are counted separately.

- 🔵 **PP-1126 and PP-1039 constraints are missing** (minor, high confidence),
  Dependencies

  Requirement 5 relies on PP-1126, whose test guards the release jobs' cache
  setup and names, but Dependencies omits it. PP-1039's entry says only that it
  is done, though it requires any shared cargo key to start with the manifest
  hash.

  **Impact**: An implementer may find these rules only when a workflow test
  fails.

  **Suggestion**: List both as completed items whose constraints still apply,
  with one line on each.

### Scope

**Summary**: The work item is one coherent, medium-sized task: cut wasted
GitHub Actions cache storage by changing what is saved, how it is keyed and
how many copies exist. Its boundaries with PP-1028, PP-1127 and PP-1126 are
explicit, and the task kind fits. The remaining concerns are minor: the parent
epic does not reflect the tools-key work taken from PP-1028, one requirement
is a conditional side investigation, and the three main levers could be
delivered separately.

**Strengths**:

- The main requirements serve one purpose, lower cache storage and cost, and
  the Summary says plainly that the item claims almost no time saving.
- The out-of-scope list names new caches, save permissions, CodeQL caches and
  the size limit, and gives the owning item or person for most of them.
- The transfer of the tools cache key from PP-1028 is stated and justified:
  saving only on main would leave main's storage growing with each mise.toml
  change.
- The harness change belongs in this item, because saving only on main would
  otherwise break PP-1015's saving experiments.
- The declared kind and the M size match the described work: one workflow
  file, a small key helper, and the tests and harness rules that pin them.

**Findings**:

- 🔵 **Parent epic still assigns the tools cache key to PP-1028** (minor, high
  confidence), Dependencies

  This item takes over the tools cache key from PP-1028, but epic PP-1014 still
  lists "the mise cache keyed on tool pins" under PP-1028 and describes PP-1017
  without it.

  **Impact**: Two children appear to own the same work, so it could be planned
  twice or PP-1028 mis-sized.

  **Suggestion**: Update both child entries in the epic, and PP-1028's summary,
  to record the transfer.

- 🔵 **Requirement 4 is a separable, conditional investigation** (minor, medium
  confidence), Requirements

  Requirement 4 drops the `cli -> target/release-guard` cargo cache entry only
  if a compile measurement allows it. The Summary and Acceptance Criteria do not
  mention it, and no storage saving is attributed to it.

  **Impact**: An independent experiment could delay the main storage change, or
  be skipped unnoticed.

  **Suggestion**: Move it to a follow-up, or keep it with its expected saving
  and an acceptance criterion covering both outcomes.

- 🔵 **Three levers could be delivered or reverted separately** (suggestion,
  medium confidence), Requirements

  Saving only on `main`, re-keying the tools cache and sharing one entry across
  seven jobs serve one goal, but each could ship or be reverted alone. The item
  does not say whether they land together.

  **Impact**: If a job regresses after a combined merge, the cause is harder to
  isolate and the whole saving may be reverted.

  **Suggestion**: Keep one item, but state that each lever is a separately
  revertible commit.

### Testability

**Summary**: Most criteria are strong: three are automated tests with named
inputs, and storage has a numeric threshold and a named command. The gaps are
two requirements with no criterion, a cache-match criterion that the first run
after the merge cannot meet, and a ledger criterion that depends on a pull
request that may not occur.

**Strengths**:

- The tools cache key criterion lists one negative case and three positive
  cases, so it translates directly into tests.
- The storage criterion gives a command, a date and a limit, and the
  Assumptions section explains how the limit was derived.
- The regression check relies on rules defined in the parent epic, including
  what a qualifying run is and the special rule for PP-1017, so it has a
  definite pass or fail.
- The Context section records dated storage figures by kind and by ref, which
  gives a baseline for the before-and-after comparison.

**Findings**:

- 🟡 **First run after the merge cannot report a tools cache match** (major,
  high confidence), Acceptance Criteria

  The sixth criterion wants a tools cache match from every job whose tools did
  not change, across the 8 `main` runs after the merge. The merge introduces a
  new key, so its own `main` run finds no entry. Jobs in pull-request runs
  started before that save also miss.

  **Impact**: A correct implementation fails as written.

  **Suggestion**: Count only runs started after the first `main` run has saved
  the new keys, and define "did not change" as the same key as `main`.

- 🟡 **The release-guard cache decision has no criterion** (major, high
  confidence), Requirements

  Requirement 4 drops the `cli -> target/release-guard` entry if
  `test-integration` compiles "no more third-party crates on a full match". No
  criterion checks this, and the baseline for "no more" is not named.

  **Impact**: The item can close without the measurement, or with a disputed
  result.

  **Suggestion**: Add a criterion: the ledger records the crate count on a full
  match with and without the entry, from named runs, and the entry is dropped
  only if the count does not rise.

- 🟡 **Dependency-change measurement has no defined trigger** (major, medium
  confidence), Acceptance Criteria

  The last criterion needs install time and crates compiled on a second push of
  a pull request that changes a dependency. It names no run, and tool changes
  and Rust dependency changes affect different figures. Only one of the last 9
  pull-request runs was of this kind.

  **Impact**: The criterion may wait indefinitely or be met with an
  unrepresentative run.

  **Suggestion**: Specify a deliberate test pull request for each kind, pushed
  twice, and list the figures to record.

- 🔵 **Release jobs and the macOS prefix are not checked** (minor, high
  confidence), Acceptance Criteria

  Requirement 5 keeps `prerelease` and `release` without a tools cache restore
  and with their own cargo cache names. Requirement 3 gives the macOS unit and
  integration jobs one shared prefix. The prefix criterion covers only Linux
  jobs, and no criterion covers the release jobs.

  **Impact**: Either requirement could be broken with every criterion passing.

  **Suggestion**: Extend the workflow test criterion to the macOS pair and the
  two release jobs.

- 🔵 **Pull-request cache check lacks a procedure** (minor, medium confidence),
  Acceptance Criteria

  The fourth criterion covers every cache entry created for a pull request over
  8 days, but does not say how or when to list them. Entries unused for 7 days
  are removed, so one listing on day 8 can miss some. How to tell whether a
  branch held the change is also unstated.

  **Impact**: Violations could go unseen.

  **Suggestion**: Name the listing command, take it at least twice in the
  window, and define how a branch qualifies.

- 🔵 **Storage reading can include other work's caches** (minor, medium
  confidence), Acceptance Criteria

  The 60 GB check reads total repository usage once, 8 days after the merge.
  Saving experiments for PP-1016 and PP-1028 wait for this item to free space,
  so their `ci-experiment-` entries could be in that total.

  **Impact**: The check could fail for reasons unrelated to this change.

  **Suggestion**: Exclude entries under the `ci-experiment-` prefix, or state
  that no saving experiment runs before the reading.

- 🔵 **Harness criterion omits the case that breaks** (suggestion, medium
  confidence), Acceptance Criteria

  Requirement 6 describes a specific failure: the harness treats an "only on
  `main`" condition as a save, so an experiment branch saves nothing. The
  criterion says only that a saving experiment "still saves", without naming
  that input.

  **Impact**: Tests using an unconditional save step could pass while the
  failure remains.

  **Suggestion**: State that the test starts from a step that saves only on
  `main`, for both cache actions, and expects a save on the experiment branch.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2027-01-02

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity / Testability**: release-guard comparison without a baseline or
  a criterion — Resolved
- 🟡 **Clarity / Testability**: tools cache match that the release jobs and the
  first run cannot meet — Resolved
- 🟡 **Dependency**: PP-1127 could leave no job that saves the caches —
  Resolved
- 🟡 **Testability**: dependency-change measurement without a trigger —
  Resolved
- 🔵 **Clarity**: GB and GiB mixed — Resolved
- 🔵 **Completeness / Testability**: macOS pair and release jobs not checked —
  Resolved
- 🔵 **Dependency**: budget, PP-1126, PP-1039, order with the siblings,
  PP-1028's routing — Resolved
- 🔵 **Scope**: the epic and PP-1028 still name the tools cache key under
  PP-1028 — Still present: those two items are outside this change

### New Issues Introduced

- 🟡 **Testability**: The match criterion is close to always true — corrected
  after this pass
- 🔵 **Testability**: Two cache checks need data their commands do not give —
  corrected after this pass
- 🔵 **Testability**: No result defined for fewer than 8 qualifying runs —
  corrected after this pass
- 🔵 **Testability**: Install-affecting settings are not listed — corrected
  after this pass
- 🔵 **Clarity**: "The change", "entry" and the breadth of the Summary —
  corrected after this pass
- 🔵 **Dependency**: PP-1063 coupling is missing — corrected after this pass
- 🔵 **Dependency**: Ordering on PP-1016 and PP-1028 is recorded only here —
  Still present, for the same reason as above

### Assessment

Acceptable, with one major finding in this pass, which is under the limit of
two. It was corrected afterwards, but not reviewed again. One reviewer ran the
clarity, dependency and testability lenses; completeness and scope had no
major finding and were not run again.
