---
type: "work-item-review"
id: "draft-aeztay-count-a-repetition-as-landed-only-when-its-job-ran-review-1"
title: "Work Item Review: Count a repetition as landed only when its job ran"
date: "2026-12-23T00:36:17+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-aeztay"
work_item_id: "draft-aeztay"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-23T00:38:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Count a repetition as landed only when its job ran

**Verdict:** REVISE

A well-evidenced, highly testable bug report with a clear root cause, an
explicit scope boundary and a newly recorded decision that a failed
repetition makes the push refuse. Four major findings block it: the word
"landed" carries two meanings, a timeout sits on both the top-up and the
refusal paths, the live-run fixture relies on attempt conclusions Context
does not record, and no criterion checks the `cancelled`/`skipped`
reasons `ci-experiment:runs` must name.

### Cross-Cutting Themes

- **Live-run fixture under-specified** (flagged by: completeness,
  testability, clarity) — Context lists runs by repetition and omits the
  gate-rejected attempts (baseline 2, candidate 1), so the fixture
  criterion does not pin one history.
- **Not-landed reasons not checked** (flagged by: completeness,
  testability) — only the `failed` reason has a criterion.
- **Refusal widens the bug** (flagged by: scope, dependency) — the
  refusal is a new policy affecting every experiment on the harness;
  the Summary and Dependencies should say so.

### Findings

#### Major

- 🟡 **Clarity**: "Landed" is used in two incompatible senses
  **Location**: Context / Expected behaviour
  Context defines landed as counted toward the target (pending
  included), while the title and headings use it to mean the job
  succeeded; "settled" is never defined.
- 🟡 **Clarity**: A timeout is classed both as a cancellation (top up)
  and as a failure (refuse)
  **Location**: Requirements: Expected behaviour / Failed repetitions
  The prose places one real-world event on both paths without naming
  the GitHub conclusion that decides it.
- 🟡 **Testability**: Live-run fixture criterion relies on conclusions
  Context does not record
  **Location**: Acceptance Criteria
  Baseline attempt 2 and candidate attempt 1 have no recorded state.
- 🟡 **Testability**: No criterion checks that runs reports name
  `cancelled` and `skipped` reasons
  **Location**: Requirements: Expected behaviour
  The operator-facing purpose could go unimplemented while every
  criterion passes.

#### Minor

- 🔵 **Clarity**: The refusal exemption covers only cancellations
  "before it ran"
  **Location**: Requirements: Failed repetitions
- 🔵 **Clarity**: The landed vocabulary is attributed to PP-1015, but
  PP-1052 defines it; the epic's failed-task rule is not stated in that
  form
  **Location**: Context
- 🔵 **Clarity**: What replaces the push's "gate passed" progress
  wording is not stated
  **Location**: Requirements: Expected behaviour
- 🔵 **Completeness**: Live-run fixture depends on attempt data the
  Context does not record (merged into the theme above)
  **Location**: Context
- 🔵 **Completeness**: No criterion requires runs to show why a
  cancelled or skipped repetition did not land (merged into the theme
  above)
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: No explicit upstream statement while PP-1015 is
  still in progress
  **Location**: Dependencies
- 🔵 **Dependency**: Manual criterion depends on the live E1 experiment
  and GitHub, which Dependencies does not record
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Behaviour change affects every experiment on the
  harness, but only PP-1043 is recorded
  **Location**: Requirements: Failed repetitions
- 🔵 **Scope**: Failed-repetition refusal is a new policy feature inside
  a counting bug fix
  **Location**: Requirements: Failed repetitions
- 🔵 **Scope**: Summary describes less than Requirements and Acceptance
  Criteria deliver
  **Location**: Summary
- 🔵 **Testability**: In-flight run whose repetition job is not yet
  listed has no criterion
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Cancelled-after-runner-pickup exclusion is only
  checked for the refusal path
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Does not treat the attempt as landed" has no
  defined observable outcome
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Manual live check has an open-ended expected value
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Clarity**: "An ubuntu-latest arm" runs together arm and OS
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Primary evidence source is uncommitted scratch
  notes
  **Location**: References
- 🔵 **Dependency**: PP-1043 does not record this item as a blocker
  **Location**: Frontmatter: blocks
- 🔵 **Scope**: Not-landed reason reporting in ci-experiment:runs is an
  enhancement on top of the fix
  **Location**: Requirements: Expected behaviour
- 🔵 **Scope**: Item is sizeable for a bug kind
  **Location**: Frontmatter: kind
- 🔵 **Testability**: Refusal scope across arms is not shown in a
  criterion
  **Location**: Requirements: Failed repetitions

### Strengths

- ✅ Full reproduction with live run IDs and the job-level shape read
  from the GitHub API; root cause traced to named functions.
- ✅ Expected behaviour sorts every repetition-job conclusion into an
  explicit category; most criteria are Given/When/Then and state that
  they fail on the current code.
- ✅ Unchanged behaviours and PP-1052's fix are pinned as explicit
  regression criteria.
- ✅ Clear Out of scope list; the refusal rule is bounded in both
  directions and the open question is closed with a recorded decision.

### Recommended Changes

1. **Define landed and settled once and use them consistently**
   (addresses: "Landed" is used in two incompatible senses)
2. **Decide timeouts by conclusion alone** (addresses: timeout on both
   paths; refusal exemption covers only "before it ran")
3. **Add the full attempt table to Context** (addresses: live-run
   fixture theme; scratch-notes reference)
4. **Add criteria for the `cancelled`, `skipped` and `missing` reasons,
   the in-flight unlisted job, a cancel after pickup, and the
   experiment-wide refusal** (addresses: testability gaps)
5. **State the progress line's content and what the push does next**
   (addresses: "gate passed" wording; undefined observable outcome)
6. **Widen the Summary and Dependencies** (addresses: scope and
   dependency findings)

## Per-Lens Results

### Clarity

**Summary**: Precise and well evidenced; the main risk is the two senses
of "landed" and a timeout sitting on both the top-up and refusal paths.

**Findings**: 2 major ("landed" two senses; timeout on both paths),
4 minor (refusal exemption wording; vocabulary attribution; progress
line wording; live-run fixture), 1 suggestion (arm and OS conflated).

### Completeness

**Summary**: Very complete; every section present. Gaps: fixture data,
an unfollowable scratch-notes reference, and a reporting requirement
without a criterion.

**Findings**: 2 minor (fixture data; reasons criterion), 1 suggestion
(scratch notes reference).

### Dependency

**Summary**: Main couplings recorded; missing an explicit Blocked by
line, the manual check's reliance on the live experiment and GitHub,
and the effect on other experiments.

**Findings**: 3 minor (no Blocked by; live experiment and GitHub;
other experiments), 1 suggestion (PP-1043 does not list this blocker).

### Scope

**Summary**: One coherent defect with clear boundaries; the refusal and
reporting widen it and the Summary should say so.

**Findings**: 2 minor (refusal is new policy; Summary under-describes),
2 suggestions (reason reporting is an enhancement; sizeable for a bug).

### Testability

**Summary**: Very testable; gaps in the fixture, reason reporting, the
in-flight unlisted job and the manual check's expected value.

**Findings**: 2 major (fixture; `cancelled`/`skipped` reasons), 4 minor
(in-flight unlisted job; cancel after pickup; undefined observable
outcome; open-ended manual check), 1 suggestion (cross-arm refusal).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-23T00:38:43+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: "Landed" is used in two incompatible senses — Resolved
  (landed and settled defined once in Context; headings aligned)
- 🟡 **Clarity**: A timeout is classed both as a cancellation and as a
  failure — Resolved (judged by conclusion alone; Assumptions note
  GitHub may report a timeout as `cancelled`)
- 🟡 **Testability**: Live-run fixture relies on unrecorded conclusions
  — Resolved (13-attempt table read from GitHub added to Context)
- 🟡 **Testability**: No criterion checks `cancelled`/`skipped` reasons —
  Resolved (criteria for `cancelled`, `skipped` and `missing`)
- 🔵 **Clarity**: Refusal exemption covers only "before it ran" —
  Resolved
- 🔵 **Clarity**: Vocabulary attributed to PP-1015; failed-task rule
  wording — Resolved (PP-1052 named; rule stated as this item's
  decision grounded in PP-1014's decision rule)
- 🔵 **Clarity**: Progress line wording — Resolved
- 🔵 **Dependency**: No Blocked by; live experiment and GitHub; other
  experiments — Resolved
- 🔵 **Scope**: Refusal and Summary scope — Resolved (Summary names
  both added behaviours and why)
- 🔵 **Testability**: In-flight unlisted job; cancel after pickup;
  undefined outcome; open-ended manual check; cross-arm refusal —
  Resolved
- 🔵 **Completeness**: Scratch-notes reference — Resolved (replaced by
  the GitHub runs read for the Context table)
- 🔵 **Dependency**: PP-1043 does not list this blocker — Partially
  resolved (noted to add on promotion; a draft has no ID yet)

### New Issues Introduced
- 🔵 **Clarity**: Whether a cancelled run's failed repetition refuses —
  fixed after this pass (the check reads every completed run's jobs;
  criterion added)
- 🔵 **Clarity**: "Alternating push" and how an attempt is named —
  fixed after this pass
- 🔵 **Testability**: Runner-name criterion had no action — fixed after
  this pass
- 🔵 **Testability**: Output wording left open — fixed after this pass
  (tests assert counts, numbers, job names and reason tokens)
- 🔵 **Completeness**: PP-1043 in both `blocks` and `relates_to` —
  fixed after this pass

### Assessment
No critical or major findings remain; the scope lens found nothing. The
minor findings from this pass were addressed in the work item. The work
item is ready for implementation.
