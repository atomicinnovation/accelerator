---
type: "work-item-review"
id: "PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build-review-2"
title: "Work Item Review: Measure and cite the macOS host settings' effect on the build"
date: "2026-12-16T00:35:26+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-953"
target: "work-item:PP-962"
relates_to: ["work-item-review:PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build-review-1"]
work_item_id: "PP-962"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 2
review_pass: 3
tags: ["build-system", "performance", "documentation", "macos"]
last_updated: "2026-12-16T01:01:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Measure and cite the macOS host settings' effect on the build

**Verdict:** REVISE

PP-962 is now precise and close to ready. Every lens praised its Terms, its
exact record bar and its tests that take their expected strings from
`comparison_report`. Completeness and scope found no majors, and the bundle
of the citation with 0361's closing comparison is accepted as a deliberate
choice. Two majors remain, both in what the evidence and the tests check:
the "change in presence" row is described in two vocabularies, and the
IDE's own exclusion of `cli/target` leaves no evidence a reviewer can check.
The two majors meet the configured REVISE threshold of 2.

Compared with review 1 (verdict REVISE after 5 passes, with majors
6 → 2 → 4 → 4 → 4), the count is now 2, and neither is a slip from the
pass-5 edits. The `cli/target` major is the pass-5 detachment fix seen from
the evidence side: the item now says to detach the Cargo project, but not
how a reviewer sees that it was detached.

Checked against `meta/work/` while aggregating: PP-1011 is now `done`, but
the Context still calls it "still a draft". Every other child of 0361
(PP-953) is `done`.

### Cross-Cutting Themes

- **The "change in presence" row** (flagged by: clarity, testability) —
  Requirement 7's example uses prose ("ran under `none`, not under
  `devtools`"), while the test checks each standing "as `compare_records`
  gives it". A row written to the example fails the test as described.
- **The outside-work audit** (flagged by: scope, dependency, testability,
  completeness, clarity) — the audit has no named decider for
  "deliberately included", runs only once, sorts only by build-changing,
  leaves one-sided `blocks` edges, rests on a judgement no one checks, and
  is not mentioned in the Summary.
- **The stop case** (flagged by: scope, clarity, completeness) — it holds
  back the citation, which does not depend on the old baseline; "fetch
  failure" fits both the retake rule and the stop case; and Requirement 1
  asks for less evidence than its criterion.
- **What the tests and table cover** (flagged by: clarity, testability) —
  the number of change columns, which comparison entries count as
  subjects, the kind of change for wall-clock, and how the tests find the
  section are all left open.

### Findings

#### Critical

None.

#### Major

- 🟡 **Clarity**, **Testability**: The "change in presence" row is
  described in two vocabularies
  **Location**: Requirement 7 / Acceptance Criteria
  (`test_every_cited_change_matches_the_comparison`)
  Requirement 7 asks for each label's standing in words; the criterion
  checks the raw `compare_records` standing (`measured`, `flagged` with a
  caveat, `absent`). The branch is reachable, because `XprotectService` is
  exempt from the record bar.
- 🟡 **Testability**: The IDE's own exclusions have no evidence a reviewer
  can check
  **Location**: Requirement 4 / Acceptance Criteria (captures)
  The capture is a `grep` over `.iml` files plus a visual check in Project
  Structure that leaves no artefact. An automatic `cli/target` exclusion
  may not show in the `grep`, so `none` and `devtools` could pass with
  `cli/target` excluded.

#### Minor

- 🔵 **Clarity**: "Fetch failure" fits both the retake rule and the stop
  case
  **Location**: Requirements 1 and 5 / Dependencies: External
  Two of the listed stop-case causes are fetch failures, which Requirement
  5 retakes. The item does not say how to tell a permanent failure from a
  temporary one, or whether the stop case applies only to the baseline.
- 🔵 **Clarity**: "The closing comparison passes" reads as the 200 s target
  **Location**: Summary
  Requirement 9 means only "no differing condition", but next to 0361's
  200 s criterion the reader can take the stronger meaning.
- 🔵 **Clarity**: The commit's required ancestors differ between sections
  **Location**: Requirement 3 / Acceptance Criteria 1 and 2
  Requirement 3 names landed children of 0361; the first criterion names
  every landed build-changing entry, which includes included outside work.
  The second criterion has no status for an included outside item later
  abandoned.
- 🔵 **Clarity**: The table's change columns are not counted
  **Location**: Requirement 7
  "The remaining columns hold the change" does not say how many there are
  or which content goes where, and the test locates rows by content.
- 🔵 **Completeness**, **Clarity**: No one decides whether outside work is
  "deliberately included"
  **Location**: Requirement 2
  The choice decides what the closing record measures, but no decider is
  named and no reason is recorded.
- 🔵 **Scope**: The stop case holds back the citation
  **Location**: Requirements 1 and 9
  The three condition records, the section and the tests do not depend on
  the baseline at `007b2dd6`, but nothing merges in the stop case.
- 🔵 **Scope**: The outside-work audit gates other people's work and is
  not in the Summary
  **Location**: Requirement 2 / Summary
  The audit serves only the closing comparison, can add blockers while in
  flight, and the Summary does not mention it.
- 🔵 **Dependency**: Outside work is searched for only once
  **Location**: Requirement 2
  A build-changing pull request that opens and merges after the snapshot
  enters the closing record unseen.
- 🔵 **Dependency**: Changes to the report format or record fields are not
  checked as couplings
  **Location**: Requirement 2 / Technical Notes
  Such work is not build-changing, so the audit ignores it, but it would
  break the citation or its tests.
- 🔵 **Dependency**: Items added to `blocks` get no reciprocal edge
  **Location**: Dependencies: Blocks
  Nothing requires a matching `blocked_by` on the held item, or telling
  its author.
- 🔵 **Testability**: "Exactly those the two comparisons produce" is wider
  than the subjects
  **Location**: Acceptance Criteria
  (`test_every_cited_change_matches_the_comparison`)
  A comparison also covers cargo unit totals and task-set changes, which
  are not subjects.
- 🔵 **Testability**: `git log -S` can return several commits
  **Location**: Requirement 9 / Acceptance Criteria (closing comparison)
  No rule chooses which match added or removed a task.
- 🔵 **Testability**: Build-changing marks are checked for presence, not
  correctness
  **Location**: Requirement 2 / Acceptance Criteria (updated list)
  Marking an item not build-changing discharges its edge, and no one
  checks the mark.

#### Suggestions

- 🔵 **Completeness**: Requirement 1 asks for "the failing output"; its
  criterion asks for the output "of both attempts".
  **Location**: Requirement 1
- 🔵 **Scope**: Say that a re-measured baseline serves only Requirement 9.
  **Location**: Requirement 1
- 🔵 **Dependency**: List Linear issue search and GitHub pull-request
  search as external dependencies.
  **Location**: Dependencies: External
- 🔵 **Dependency**: Pause Ghostty and IntelliJ IDEA updates for the
  sessions, and record each app's version in the captures.
  **Location**: Dependencies: Resources
- 🔵 **Clarity**: Qualify the bare uses of "change" ("cites the changes",
  "Given the change").
  **Location**: Summary / Acceptance Criteria
- 🔵 **Clarity**: Give each child of 0361's current state in one place,
  and drop the stale "PP-1011, still a draft".
  **Location**: Context
- 🔵 **Clarity**: Say that wall-clock is always a measured change.
  **Location**: Terms
- 🔵 **Clarity**: The Summary's "if the host has changed" is narrower than
  Requirement 1's four host conditions.
  **Location**: Summary
- 🔵 **Testability**: Say how the tests find the section, and reword the
  documentation criterion as "the three tests pass".
  **Location**: Acceptance Criteria (`CONTRIBUTING.md`)

### Strengths

- ✅ The Terms define every concept the criteria rely on, including the
  kinds of change in the order `compare_records` decides them.
- ✅ The record bar is a literal `jq -e` expression, so "clean" has one
  meaning.
- ✅ The tests take their expected strings from `comparison_report`, and
  fail, naming the subject, on any kind they do not handle.
- ✅ Captures prove each setting was in force by a strict order of
  timestamps, and app start times are rejected with a reason.
- ✅ Every Requirement has a matching criterion, including the
  re-measured baseline and the stop case.
- ✅ The bundle with 0361's closing comparison is stated and justified,
  and the 200 s verdict stays with 0361.
- ✅ Frontmatter `blocked_by` and `blocks` match the Dependencies section,
  and each child that is not a blocker carries a reason.
- ✅ Resources and external systems are named with what their failure
  does, including keeping `007b2dd6`'s launcher release published.
- ✅ Both identifier schemes are given on first mention, and Drafting
  Notes explain each unusual choice.

### Recommended Changes

1. **Choose one vocabulary for the "change in presence" row** (addresses:
   The "change in presence" row is described in two vocabularies)
   Define a fixed mapping from each standing and caveat to its words in
   Terms, use it in Requirement 7's example, and have the test check the
   mapped words.
2. **Require checkable evidence that `cli/target` is not excluded**
   (addresses: The IDE's own exclusions have no evidence a reviewer can
   check)
   For `none` and `devtools`, add to each capture a Project Structure
   screenshot, or the `.idea/` entry that shows the Cargo project
   detached. Make the criterion judge that evidence.
3. **Tighten the outside-work audit** (addresses: No one decides whether
   outside work is "deliberately included"; Outside work is searched for
   only once; Items added to `blocks` get no reciprocal edge; Changes to
   the report format or record fields are not checked as couplings;
   Build-changing marks are checked for presence, not correctness)
   Name 0361's owner as the decider, with a reason per entry. Re-run the
   query just before choosing the commit. Require a matching `blocked_by`
   on each held item. Possibly flag work that changes the report format or
   record schema, and add an objective first-pass trigger for
   build-changing.
4. **Sharpen the stop case** (addresses: "Fetch failure" fits both the
   retake rule and the stop case; The stop case holds back the citation;
   the both-attempts suggestion; the baseline-serves-Requirement-9
   suggestion)
   Say what shows a retake cannot fix the cause (for example, a 404),
   limit the stop case to the baseline, record both attempts' output, and
   say the baseline serves only Requirement 9. Either let the citation
   merge in the stop case, or say in Drafting Notes why it waits.
5. **Fix the Summary** (addresses: "The closing comparison passes" reads
   as the 200 s target; The outside-work audit is not in the Summary; the
   host-conditions suggestion)
   Define "passes" as no differing condition, mention the audit as part of
   the closing-comparison job, and say "any of the four host conditions".
6. **Align the ancestry set** (addresses: The commit's required ancestors
   differ between sections)
   Use one phrase in Requirement 3 and the first criterion, and allow
   "abandoned" for included outside items.
7. **Pin the table and the test's coverage** (addresses: The table's
   change columns are not counted; "Exactly those the two comparisons
   produce" is wider than the subjects; wall-clock and section-placement
   suggestions)
   Make the change one column, or name each column. Limit the test to
   wall-clock and the four process keys. Say wall-clock is a measured
   change. Say the tests find `### Measured effect` under "Faster local
   builds on macOS" and fail if it is missing or duplicated.
8. **Give a rule for tracing tasks** (addresses: `git log -S` can return
   several commits)
   For example, the earliest commit after which the task is in `default`,
   or record every match with the reason for the one chosen.
9. **Tidy the Context and Dependencies** (addresses: stale PP-1011 status;
   Context history; external-dependency and app-version suggestions)
   Mark PP-1011 done, condense the history of children, list Linear and
   GitHub pull-request search, and pause and record app versions.

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: The item is unusually careful about clarity. It defines
nearly every term it relies on and pins both identifier schemes on first
use. The remaining ambiguities are narrow: the presence-change row,
"fetch failure", "passes", the ancestry set and the table's columns.

**Strengths**:
- A Terms list defines every domain word the requirements depend on.
- Both identifier schemes are given on first mention.
- The record bar is an exact `jq` expression.
- Fixed strings are spelled out where a test depends on them.
- Technical Notes say the example figures only illustrate the format.
- Drafting Notes give the reasoning behind non-obvious choices.

**Findings**:
- 🟡 major (high) — Requirement 7 / Acceptance Criteria: Requirement 7 and
  its criterion describe the presence-change row differently. The example
  uses prose; the criterion uses the raw `compare_records` standing. A row
  written to the example fails the test. Define one form.
- 🔵 minor (medium) — Requirements 1 and 5 / Dependencies: "Fetch failure"
  fits both the retake rule and the stop case. Say which governs at
  `007b2dd6`, what shows a retake cannot fix it, and whether the stop case
  is limited to the baseline.
- 🔵 minor (high) — Summary: "The closing comparison passes" could be read
  as meeting the 200 s target. Say it means no differing condition.
- 🔵 minor (medium) — Requirement 3 / Acceptance Criteria 1 and 2: the
  sections disagree on which landed work the commit must contain, and an
  abandoned included outside item has no accepted status.
- 🔵 minor (medium) — Requirement 7: the number and content of the
  table's change columns are unclear.
- 🔵 suggestion (medium) — Summary / Acceptance Criteria: "change" carries
  several meanings; qualify "cites the changes" and "Given the change".
- 🔵 suggestion (medium) — Requirement 2: no one is named to decide
  whether outside work is deliberately included.
- 🔵 suggestion (medium) — Context: the history of children and blockers
  is hard to follow; give each child's current state in one place.
- 🔵 suggestion (low) — Terms / Requirement 7: the kinds of change are
  defined for processes, but wall-clock is also a subject.
- 🔵 suggestion (low) — Summary / Requirement 1: "if the host has changed"
  is narrower than Requirement 1's trigger.

### Completeness

**Summary**: Structurally complete for a task. Every expected section is
present and well populated, the Requirements map almost one-to-one onto
criteria, and the stop case is covered throughout. Two small gaps remain.

**Strengths**:
- Frontmatter is complete and matches the Dependencies section.
- The Context explains why the item was split out and bundled.
- A Terms glossary defines every concept the criteria depend on.
- Every Requirement has a matching criterion, including conditional
  paths.
- Dependencies, Assumptions, Open Questions and Technical Notes are
  substantive.
- References point to the procedure, the section extended, the baseline
  and the superseded plan phase.

**Findings**:
- 🔵 minor (medium) — Requirements: no named owner for including outside
  build-changing work rather than blocking it. Name the decider and
  require a reason per included item.
- 🔵 suggestion (medium) — Requirements: Requirement 1 asks for "the
  failing output"; its criterion asks for the output of both attempts.

### Dependency

**Summary**: Dependencies are mapped thoroughly. Blockers match the
frontmatter, each non-blocker child has a reason, edge-discharge rules
are explicit, and the stop-case blocker names its decider. What remains
is at the edges of Requirement 2's audit and a few unlisted external
systems.

**Strengths**:
- Frontmatter `blocked_by` and `blocks` match the Dependencies section.
- The rules for discharging an edge are explicit.
- The stop-case blocker is conditional and fully specified.
- The 0369 (PP-961) coupling gives its reason.
- Resources and external services are named with their implications.

**Findings**:
- 🔵 minor (medium) — Requirement 2: outside build-changing work that opens
  after the snapshot is not captured. Re-run the query just before the
  commit is chosen.
- 🔵 minor (medium) — Technical Notes / Requirement 2: in-flight changes to
  the report format or record fields are not checked as couplings.
- 🔵 minor (medium) — Dependencies: Blocks: no reciprocal `blocked_by` or
  owner notice for items added to `blocks`, 0369 included.
- 🔵 suggestion (high) — Dependencies: External: Linear and GitHub
  pull-request search are not listed.
- 🔵 suggestion (low) — Dependencies: Resources: IDE and terminal versions
  are not held stable across sessions; the EAP build updates often.

### Scope

**Summary**: The item knowingly bundles the host-settings citation with
0361's closing comparison, sharing only the `devtools` record. The bundle
is documented and defended, and the work fits one host and one operator.
The main costs are that the stop case holds back the citation, and the
outside-work audit widens the item into epic release gating.

**Strengths**:
- The bundle is stated in the Summary and justified in Drafting Notes.
- Out-of-scope boundaries are explicit: the 200 s verdict, the 2×2 grid,
  PP-1011, later children.
- Requirement 2 freezes the children and bounds the outside query.
- Effort is estimated, and `task` fits a single bounded delivery.

**Findings**:
- 🔵 minor (medium) — Requirements: a closing-comparison failure holds
  back the independently deliverable citation. Let the citation merge in
  the stop case, split the closing comparison out, or record why not.
- 🔵 minor (medium) — Requirements: the outside-work audit turns a
  measurement task into epic release gating, and the Summary does not
  mention it.
- 🔵 suggestion (low) — Summary: the re-measured baseline is
  closing-comparison scope, presented as a prerequisite of the
  measurement.

### Testability

**Summary**: Unusually strong on verifiability. Almost every criterion
maps to a mechanical check. The gaps are the presence-row vocabulary, the
lack of textual evidence for IDE auto-exclusions, and judgement-based
steps (build-changing marks, tracing tasks) with no settling rule.

**Strengths**:
- The record bar gives a definitive pass or fail.
- Host drift cannot pass unnoticed, because the closing comparison's
  first line includes the four host conditions.
- Captures prove each setting by a strict order of timestamps.
- The comparison test takes its strings from `comparison_report` and fails
  loudly on unhandled kinds.
- The noise vocabulary is enumerated.
- The stop case has its own criterion with observable outcomes.
- Every bullet in Requirement 7 is checked by at least one test.

**Findings**:
- 🟡 major (medium) — Acceptance Criteria / Requirement 7: the "change in
  presence" row is checked in a vocabulary the documented row does not
  use. Choose the raw standings or a fixed mapping.
- 🟡 major (medium) — Requirement 4 / Acceptance Criteria: IDE
  auto-exclusions have no textual capture, so "none of the three folders
  excluded" cannot be verified. Require a screenshot or config evidence.
- 🔵 minor (medium) — Acceptance Criteria: "exactly those the two
  comparisons produce" does not limit the test to wall-clock and process
  subjects.
- 🔵 minor (medium) — Requirement 9 / Acceptance Criteria: `git log -S` can
  return several commits, with no rule for choosing one.
- 🔵 minor (medium) — Requirement 2 / Acceptance Criteria: build-changing
  marks are checked for presence only, not correctness.
- 🔵 suggestion (low) — Acceptance Criteria: the documentation criterion
  depends on a reader; say how the tests find the section.

## Re-Review (Pass 2) — 2026-12-16T00:48:25+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**, **Testability**: The "change in presence" row is
  described in two vocabularies — Resolved. The row now copies the
  report's own text.
- 🟡 **Testability**: The IDE's own exclusions have no evidence a reviewer
  can check — Resolved. Project Structure and Cargo tool window
  screenshots are judged.
- 🔵 **Clarity**: "Fetch failure" fits both rules — Partially resolved.
  Permanent and temporary causes are separated, but two different
  permanent causes are not classified.
- 🔵 **Clarity**: "The closing comparison passes" — Resolved for the
  normal case. The stop case now has no single closing rule (new major).
- 🔵 **Clarity**: Ancestry set — Resolved. The Technical Note still says
  "each landed child".
- 🔵 **Clarity**: Table columns — Resolved.
- 🔵 **Completeness**, **Clarity**: No decider for included work —
  Resolved.
- 🔵 **Scope**: The stop case holds back the citation — Resolved, but the
  fix exposed the bundle as separable (new major).
- 🔵 **Scope**: The audit is not in the Summary — Partially resolved. The
  Summary names it, but the audit still sits in a child task.
- 🔵 **Dependency**: Outside work searched once — Resolved.
- 🔵 **Dependency**: Report-format couplings — Partially resolved. They
  are marked, but get no edge and no notice.
- 🔵 **Dependency**: No reciprocal edge — Partially resolved. A pull
  request with no work item cannot carry the edge.
- 🔵 **Testability**: Subjects wider than the comparison — Resolved.
- 🔵 **Testability**: `git log -S` rule — Resolved.
- 🔵 **Testability**: Build-changing marks unchecked — Resolved.
- 🔵 Suggestions (both attempts, baseline serves Requirement 9, external
  search, app updates, "change", wall-clock, host conditions, section
  location) — Resolved. The PP-1011 history is now contradictory (new
  minor).

### New Issues Introduced
- 🟡 **Scope**: The epic's closing work and the citation can be delivered
  separately. Letting the citation merge in the stop case shows the split.
  Suggests a sibling task under 0361, or a title naming both jobs.
- 🟡 **Clarity**: The stop case has no single closing rule. The Summary,
  Requirement 1, Dependencies and the two criteria disagree on whether the
  owner's decision replaces Requirement 9 and lets the item close.
- 🔵 **Completeness**, **Testability**: New Requirement 2, 4 and 9 duties
  have no criterion: the reciprocal edge and notice, the report-format
  mark, merge commits, reasons, app versions, the extra `git log -S`
  matches.
- 🔵 **Dependency**: The Context says PP-1011 "did not block this item";
  the Dependencies say it did, until it was marked not build-changing.
- 🔵 **Dependency**: Holds on outside pull requests with no work item have
  no way to be recorded.
- 🔵 **Dependency**: Report-format work gets no edge in Dependencies.
- 🔵 **Dependency**: The IntelliJ IDEA EAP build can expire during the
  sessions.
- 🔵 **Testability**: No criterion checks AC power, although the record
  holds `host.power.source`.
- 🔵 **Testability**: Nothing shows `measure:build` was started from an
  exempted app.
- 🔵 **Testability**: The order of records is not checked, and "previous
  record" is not defined.
- 🔵 **Clarity**: `devtools` means different states for the baseline and
  the condition record (Cargo detachment).
- 🔵 **Clarity**: "Nothing has merged except Requirements 3 to 8"
  conflicts with the stop-case note and Requirement 2's edge edits.
- 🔵 **Clarity**: "Item" and bare `blocked_by` have several referents in
  Requirement 2.
- 🔵 **Clarity**: The build-changing definition's referents are loose, and
  0371's status under it is not stated.
- 🔵 **Clarity**: "Change in presence" also covers a process absent from
  both records, which is no change.
- 🔵 **Clarity**: Two different permanent causes are not classified for the
  stop case.
- 🔵 **Scope**: The outside-work audit governs 0361, not this task.
- 🔵 Suggestions: a title naming both jobs; move assumptions into
  Assumptions; status may lag readiness; a criterion for the extra
  `git log -S` matches; exercise the tests' failure paths; align the
  ancestry Technical Note; gloss "pup", the cargo unit and task-set
  entries, and 0368's Phase 8 check.

### Assessment
Both pass-1 majors are resolved, and most minors are resolved. Two new
majors appear, and both trace to one decision: letting the citation merge
in the stop case. Scope reads that as proof the item is two jobs. Clarity
finds that the stop case no longer has one closing rule. The majors went
2 → 2, but the count is not the whole story: the new majors share one
root, and one decision settles both. The minors are mostly gaps between
the new Requirement 2 duties and the criteria, plus small wording slips.
The item is not yet ready for implementation. Decide the stop-case shape
first, then apply targeted edits.

## Re-Review (Pass 3) — 2026-12-16T01:01:40+00:00

**Verdict:** COMMENT

Work item is acceptable but could be improved — see the minor findings
below.

### Previously Identified Issues
- 🟡 **Scope**: The closing work and the citation can be delivered
  separately — Resolved as a major. It is now a minor, which scope calls
  "a trade-off to confirm rather than a defect", because the Drafting
  Notes record the operator's choice.
- 🟡 **Clarity**: The stop case has no single closing rule — Resolved. The
  rule is now the same in all five places.
- 🔵 **Completeness**, **Testability**: New duties without criteria —
  Resolved, except author notices, which still leave no artefact.
- 🔵 **Dependency**: PP-1011 history — Resolved. The wording "marked so"
  is still indirect (suggestion).
- 🔵 **Dependency**: Pull requests with no work item — Resolved. The
  criterion's wording does not yet allow for them (new minor).
- 🔵 **Dependency**: Report-format edge — Resolved.
- 🔵 **Dependency**: EAP expiry — Resolved.
- 🔵 **Testability**: AC power, launching app, record order — Resolved.
- 🔵 **Clarity**: Baseline `devtools` state, "merged" scope, "item"
  referents, build-changing referents and 0371, absent-from-both rows —
  Resolved.
- 🔵 **Clarity**: Two different permanent causes — Partially resolved. A
  retakeable failure between them is not classified.
- 🔵 **Scope**: The audit governs 0361 — Still present (minor).

### New Issues Introduced
- 🔵 **Clarity**: "Condition" has three meanings: a settings state, a
  measurement-condition field, and the four host fields.
- 🔵 **Clarity**: The second criterion has no valid state for a held-back
  pull request with no work item, and Requirement 2 names no final status
  for a held-back entry.
- 🔵 **Clarity**: "No Cargo project attached or automatic exclusion turned
  off" can be read with the opposite meaning. "The detached Cargo project
  included" has the same problem.
- 🔵 **Clarity**: The Summary's "So" and "For the same reason" follow the
  200 s sentence, not the reason they depend on.
- 🔵 **Clarity**: "Two consecutive attempts" is unclear when a retakeable
  failure comes between them.
- 🔵 **Dependency**: Outside work opened and merged between the two
  queries, or pushed straight to `main`, is in neither list.
- 🔵 **Dependency**: The query bound (`mise.toml`, `tasks/`) is narrower
  than the build-changing definition, and no Assumption accepts the gap.
- 🔵 **Dependency**: A build-changing child added to 0361 later has no
  edge to PP-962, and its baseline record is not named.
- 🔵 **Scope**: Held-back entries other than 0369 have no stated release in
  the stop case.
- 🔵 **Testability**: Only code review checks the tests' failure paths,
  which conflicts with the repository's test-first rule. A row-checking
  helper with synthetic inputs would test them.
- 🔵 **Testability**: No criterion checks that the list holds every result
  of each query.
- 🔵 **Testability**: "Its author is told" leaves no artefact.
- 🔵 **Testability**: `git log -S` has no zero-hit path, and the commit it
  finds is not always the merge commit.
- 🔵 Suggestions: status may lag readiness; the waiting procedure for
  0361's children is now moot; the owner's hold-or-include decisions as a
  listed precondition; tests for the absolute-seconds clause and the
  column layout; a stop-case criterion that checks the recorded signals;
  "the citation (Requirements 3 to 8)" mislabels the measurement work; the
  pull-request query does not exclude 0361's children; PP-1011's
  reclassification wording; define "warm no-op" and "EAP".

### Assessment
No lens found a major or a critical finding, so the verdict is COMMENT.
The majors went 2 → 2 → 0 in this review. The item is ready for
`/create-plan`. The minors are worth fixing, but none of them blocks
planning. Most cluster in two places: wording slips, and the edges of the
outside-work audit. Each pass has found new detail in the audit, so more
rules there are likely to bring more findings. The plan can settle most of
the remaining audit detail, or a later split can move the audit to 0361.
