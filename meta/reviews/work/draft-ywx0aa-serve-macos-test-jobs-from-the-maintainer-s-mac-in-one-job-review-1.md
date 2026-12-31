---
type: "work-item-review"
id: "draft-ywx0aa-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job-review-1"
title: "Work Item Review: Serve macOS test jobs from the maintainer's Mac in one-job virtual machines"
date: "2026-12-30T15:15:47+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1129"
work_item_id: "PP-1129"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T15:18:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Serve macOS test jobs from the maintainer's Mac in one-job virtual machines

**Verdict:** REVISE

The item is complete, and its limits, defences and measured background are
clear. Two sections contradict each other on what the trial decides, the
accounts on the Mac are not named, the stages have no entry conditions, and many
required safeguards have no acceptance criterion.

### Cross-Cutting Themes

- **The trial's wiring** (flagged by: clarity, testability) — `CI passed`
  ignores trial jobs in one section and depends on them in another.
- **What each stage needs** (flagged by: dependency, scope) — nothing says what
  must be on `main` before the trial, or that failed walls end the work.
- **PP-1119 is linked but not explained** (flagged by: completeness,
  dependency).

### Findings

#### Critical

None.

#### Major

- 🟡 **Clarity / Testability**: Trial jobs both do and do not decide `CI passed`
  **Location**: Requirements 7; Acceptance Criteria, The switch
  The watcher cannot be proved under the trial's own rules.
- 🟡 **Clarity**: It is unclear which macOS account runs the host program
  **Location**: Requirements 2
  One reading puts the GitHub sign-in in the account a VM escape lands in.
- 🟡 **Dependency**: The stages do not say what must be merged before the trial
  **Location**: Requirements 7
  The trial could start before the timing tools leave its jobs out.
- 🟡 **Scope**: An epic's worth of work is declared as one story
  **Location**: Frontmatter: kind
  One status covers parts that finish at very different times.
- 🟡 **Scope**: The feasibility proof is bundled with the build
  **Location**: Requirements 7
  If the walls fail, most of the remaining scope changes.
- 🟡 **Testability**: The live start-check test does not say how a refused job
  reaches a VM
  **Location**: Acceptance Criteria, Who gets in
  By design the host program refuses such a job first.
- 🟡 **Testability**: Many required safety behaviours have no criterion
  **Location**: Requirements 1, 2, 4 and 5
  Every criterion could pass while these safeguards are missing.
- 🟡 **Testability**: "Every difference is explained" has no pass or fail rule
  **Location**: Acceptance Criteria, Same results
  Any difference can be explained as flakiness.
- 🟡 **Testability**: No criterion decides whether waiting got shorter
  **Location**: Acceptance Criteria, Use and removal
  The story can be completed with no improvement.

#### Minor

- 🔵 **Clarity**: "It holds no secret" has two possible subjects; the allowed job
  list may not name the jobs that will run; the Summary states a wider audience
  than the Requirements; the stop after three refusals is underspecified.
- 🔵 **Completeness**: The host program is not described as a whole; the image
  has no criteria; PP-1119 is not explained.
- 🔵 **Dependency**: The maintainer's steps are not tied to stages; the
  duplicated job definitions and open epic work are not named; the conflict with
  PP-1014 is missing from Dependencies.
- 🔵 **Scope**: The timing tools' change can be delivered separately; the look
  back over 20 runs keeps the story open.
- 🔵 **Testability**: A "try" is not defined; the secret search has no detection
  method; the token and cache checks can give a wrong result; image and account
  properties are never verified.

#### Suggestions

- 🔵 **Clarity**: Gloss the undefined terms.
- 🔵 **Completeness**: Set aside a place for approvals and evidence.
- 🔵 **Dependency**: Say what happens when an outside system fails.
- 🔵 **Scope**: Offer the fork approval setting as a step that can be done now.
- 🔵 **Testability**: Name the stored runs behind "every figure is unchanged".

### Strengths

- ✅ The defence table says what each measure does not stop.
- ✅ The maintainer's limits, the default of the switch and the jobs in and out
  of scope are explicit.
- ✅ Time limits have numbers and a defined start.
- ✅ The wall test needs a positive control.
- ✅ Every open question has a recommendation.

### Recommended Changes

1. **Prove the final wiring on a pull request that is never merged** (addresses:
   trial jobs and `CI passed`).
2. **Split the host program over two named accounts** (addresses: which account).
3. **Give each stage a start condition and a result, with a yes or no after the
   walls** (addresses: stages, feasibility).
4. **Say why it stays one item** (addresses: epic's worth of work).
5. **Add criteria for the host program's limits, VM deletion, the image and the
   account** (addresses: safety behaviours).
6. **Define flaky, and set a waiting-time target** (addresses: pass or fail rule,
   waiting).

## Per-Lens Results

### Clarity

**Summary**: Core terms and most actors are defined. Two pairs of sections
disagree: the trial's wiring, and the account of the host program.

**Findings**: two major, four minor, one suggestion, as listed above.

### Completeness

**Summary**: Every section is present and substantive. The gaps are small, and
none stops a plan.

**Findings**: three minor, one suggestion, as listed above.

### Dependency

**Summary**: Neighbouring items and outside systems are explained well. The main
gap is the order inside the item.

**Findings**: one major, four minor, one suggestion, as listed above.

### Scope

**Summary**: Everything serves one purpose and the boundaries are clear. The
size is that of a small epic.

**Findings**: two major, two minor, one suggestion, as listed above.

### Testability

**Summary**: Most criteria are concrete. Two live tests conflict with the
design, and many safeguards have no criterion.

**Findings**: five major, four minor, one suggestion, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

Two fresh reviewers read the changed item through all five lenses. They raised
three new major findings, which by the rule means REVISE. The three were then
fixed in the item. The verdict above is for the item after those fixes. No third
reviewer has read them.

### Previously Identified Issues

- 🟡 **Clarity / Testability**: Trial jobs and `CI passed` — Resolved, with the
  rehearsal pull request
- 🟡 **Clarity**: Which macOS account — Resolved, with the registrar and the VM
  keeper
- 🟡 **Dependency**: What must be merged before the trial — Resolved
- 🟡 **Scope**: An epic's worth of work — Partially resolved: now minor. The
  maintainer asked for one item, and the item says how to split it
- 🟡 **Scope**: Feasibility proof bundled — Resolved, with a yes or no after
  stage 2
- 🟡 **Testability**: Live start-check test — Resolved
- 🟡 **Testability**: Safety behaviours without a criterion — Resolved
- 🟡 **Testability**: No rule for a difference — Resolved
- 🟡 **Testability**: No target for waiting — Resolved

### New Issues Introduced

- 🟡 **Clarity**: The cache fallback contradicts the cache criterion — Fixed:
  `cache-mode: read` is now required, and the fallback is gone
- 🟡 **Clarity**: Is the choice made per job or per run? — Fixed: per job, the
  longest first
- 🟡 **Testability**: No criterion for a disallowed pull request while the switch
  is on — Fixed: a criterion was added
- 🔵 **Clarity**: A switch cleared on the website; the trial's rules; a hang
  against a time-out; the choosing job as a term — Fixed
- 🔵 **Dependency**: The host program in the stage order; `macos-latest`; sample
  collection; a stored run before one can exist — Fixed
- 🔵 **Testability**: The registrar's input; stages for criteria; moved jobs in
  the median; two jobs at once — Fixed
- 🔵 **Testability**: How a listener is provided in each blocked range, the list
  of default passwords, and a check that the Mac stays awake — Left to the plan

### Assessment

The item is ready for a plan. The open questions have recommendations, and the
maintainer answers them with the plan's approval.
