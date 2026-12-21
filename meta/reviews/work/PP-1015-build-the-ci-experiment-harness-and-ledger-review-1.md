---
type: "work-item-review"
id: "PP-1015-build-the-ci-experiment-harness-and-ledger-review-1"
title: "Work Item Review: Build the CI experiment harness and ledger"
date: "2026-12-20T16:19:51+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1015"
work_item_id: "PP-1015"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-20T16:27:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Build the CI experiment harness and ledger

**Verdict:** REVISE

PP-1015 is a well-populated, carefully bounded story: every section is
substantive, the PP-1020 boundary is explicit, and the guard and budget
criteria use one-rule-per-fixture and at-and-past-boundary checks. Its
weaknesses are internal tensions in the mechanism (where the API budget is
measured, whether the gate checks once or continuously, how a push-only
trigger allows top-ups and retries, one workflow versus one per arm) and
acceptance criteria that miss stated requirements (interleaving, ledger
fields, local gate, `actions: write`) or depend on PP-1020 and a budget
raise for closure.

### Cross-Cutting Themes

- **Closure depends on PP-1020 and a budget raise** (flagged by:
  completeness, scope, dependency, testability) — the A/A criterion records
  a comparison only PP-1020 can produce, and opt-in saving cannot be shown
  until the budget is raised; the item does not say whether it can close
  without them.
- **The API-request budget is measured on a token the in-run gate cannot
  see** (flagged by: clarity, dependency) — the dedicated agent token is an
  unowned assumption, and the guard forbids passing it into the run.
- **CPU-count reporting and job-name contract with PP-1020** (flagged by:
  clarity, dependency, testability) — unclear whether this item injects the
  CPU-count step, and the name format PP-1020 parses is unspecified.
- **Requirements with no criterion** (flagged by: completeness,
  testability) — interleaving, local gate, `actions: write`, no main
  pipeline on experiment branches.

### Findings

#### Major

- 🟡 **Scope**: Story bundles several independently deliverable components on the epic's critical path
  **Location**: Requirements
  Harness, guard, budget gate, quota command and ledger could each ship separately; the item blocks 22 siblings.
- 🟡 **Testability**: Interleaving of arms has no acceptance criterion
  **Location**: Acceptance Criteria
  A harness running one arm after the other passes every listed criterion.
- 🟡 **Testability**: Concurrency limits are checked only at gate time, never while runs execute
  **Location**: Acceptance Criteria
  Nothing observes that a paired push stays within the concurrency caps.
- 🟡 **Testability**: Ledger criterion checks existence, not the required fields
  **Location**: Acceptance Criteria
  Four bare headings would satisfy it.
- 🟡 **Testability**: One fixture per guard rule does not cover every cache action or both forms of the gate-job rule
  **Location**: Acceptance Criteria
  Three cache-saving actions and two gate forms each need detection.
- 🟡 **Dependency**: An acceptance criterion depends on PP-1020, which is listed only as Related
  **Location**: Dependencies
  The A/A comparison and possibly the CPU-count step depend on PP-1020.
- 🟡 **Dependency**: The user-provisioned agent token is a prerequisite but appears only as an assumption
  **Location**: Assumptions
  The API-rate rule and the quota command rely on it.
- 🟡 **Clarity**: One harness workflow or a workflow derived per arm is left ambiguous
  **Location**: Requirements: Experiment runs / Acceptance Criteria
  "The harness's own experiment workflow" presupposes a single file.
- 🟡 **Clarity**: API-request budget names a token the in-CI gate cannot observe
  **Location**: Requirements: Guard and budget gate / Assumptions
- 🟡 **Clarity**: Gate checks once at run start, but its rules read as continuous
  **Location**: Requirements: Guard and budget gate
- 🟡 **Clarity**: Push-only trigger conflicts with topping up and retrying on the same commit
  **Location**: Requirements: Experiment runs

#### Minor

- 🔵 **Completeness**: Several stated requirements have no matching acceptance criterion
- 🔵 **Completeness**: Done-definition does not say how externally blocked criteria are treated
- 🔵 **Scope**: Ledger carries epic-wide records unrelated to the harness
- 🔵 **Scope**: Closure depends on PP-1020 and on an external budget raise
- 🔵 **Testability**: Ban on `actions: write` has no criterion
- 🔵 **Testability**: Running the guard and gate locally is not verified
- 🔵 **Testability**: Guard failure in a run is not shown to block jobs under test
- 🔵 **Testability**: A/A criterion stays open on PP-1020 and has no expected outcome
- 🔵 **Testability**: Job-name labelling has no checkable format
- 🔵 **Dependency**: PP-1017 is recorded as both Blocks and Related
- 🔵 **Dependency**: PP-1020 consumes the job-naming contract, but this is not recorded
- 🔵 **Dependency**: Downstream items that add cache mechanisms must extend the guard
- 🔵 **Dependency**: The in-run API-rate rule depends on agent-token state the run cannot see
- 🔵 **Clarity**: Deriving forbidden secrets is redundant with forbidding every secret
- 🔵 **Clarity**: No actor or trigger named for the cache-quota command

#### Suggestions

- 🔵 **Completeness**: Open Questions says 'None' while unresolved points remain elsewhere
- 🔵 **Completeness**: Dependencies section appears sparse relative to the Context
- 🔵 **Scope**: Summary omits the cache-quota command
- 🔵 **Testability**: Opt-in cache clause 'none is scoped to main' is always true
- 🔵 **Dependency**: The outstanding release-secrets confirmation does not say what happens if it fails
- 🔵 **Clarity**: Epic terms used without a pointer to their definitions
- 🔵 **Clarity**: 'Window' clashes with the epic's defined term
- 🔵 **Clarity**: Unclear whether this item or PP-1020 adds the CPU-count reporting

### Strengths

- ✅ Every section is present and substantive; the Summary names actor, capability and benefit.
- ✅ The boundary with PP-1020 and the cache ownership split with PP-1017 are explicit.
- ✅ Guard and budget criteria use one-rule fixtures and at-and-past-boundary checks.
- ✅ Key terms (experiment, arm, real run, off-peak, A/A) are defined inline.
- ✅ The Blocks list matches the epic's improvement children; the release-secrets precondition is evidenced.
- ✅ The Context says which control is the real barrier to the release secrets.

### Recommended Changes

1. **Settle the mechanism** (addresses: the four clarity majors, in-run API-rate) — name the branch layout, how top-ups and retries start, that the harness generates each arm's experiment workflow, that the gate checks once per run against its planned jobs while `max-parallel` holds concurrency, and that the API budget is checked by the local gate the push command always runs.
2. **Close the criteria gaps** (addresses: interleaving, concurrency, ledger fields, guard fixtures, `actions: write`, local gate, guard failure blocks, job-name format, opt-in clause).
3. **Make closure self-contained** (addresses: PP-1020 dependency, budget raise, A/A comparison) — keep the A/A run and run IDs here, record the comparison as follow-on ledger work, and state how the budget-blocked live check is treated.
4. **Record dependencies** (addresses: token, PP-1017, PP-1020 contract, cache mechanisms, release confirmation).
5. **Justify the bundle** (addresses: scope major, ledger scope) — record why the parts must land together.

## Per-Lens Results

### Clarity

**Summary**: Precise and well written, with inline definitions; main problems are internal tensions (one workflow vs per arm, gate once vs continuous, API token, push-only vs top-up/retry) and epic terms without pointers.

**Findings**: 4 major (workflow ambiguity, API token, gate timing, push-only trigger), 2 minor (derived secrets redundant, quota actor), 3 suggestions (epic terms, 'window', CPU-count ownership).

### Completeness

**Summary**: Thoroughly populated story; gaps are requirements without criteria, externally blocked criteria, and Open Questions saying 'None'.

**Findings**: 2 minor, 2 suggestions as listed above.

### Dependency

**Summary**: Downstream mapping is accurate; gaps are labelling — PP-1020 as Related despite an AC depending on it, the agent token only an assumption, PP-1017 double-recorded, cache-mechanism coupling unstated.

**Findings**: 2 major, 4 minor, 1 suggestion as listed above.

### Scope

**Summary**: One clear purpose with well-drawn boundaries, but bundles five separately deliverable parts under one story that blocks 22 siblings.

**Findings**: 1 major, 2 minor, 1 suggestion as listed above.

### Testability

**Summary**: Strong given/when/then criteria for guard and gate; gaps are interleaving, live concurrency, ledger fields, per-action cache fixtures and several unverified requirements.

**Findings**: 4 major, 5 minor, 1 suggestion as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Scope**: Story bundles several independently deliverable components — Partially resolved (rationale recorded; kept as one item)
- 🟡 **Testability**: Interleaving of arms has no acceptance criterion — Resolved
- 🟡 **Testability**: Concurrency limits checked only at gate time — Resolved
- 🟡 **Testability**: Ledger criterion checks existence, not fields — Resolved
- 🟡 **Testability**: One fixture per guard rule misses cache actions and gate forms — Resolved
- 🟡 **Dependency**: AC depends on PP-1020 listed only as Related — Resolved
- 🟡 **Dependency**: Agent token only an assumption — Resolved
- 🟡 **Clarity**: One workflow or one per arm — Resolved
- 🟡 **Clarity**: API budget on a token the in-run gate cannot see — Partially resolved
- 🟡 **Clarity**: Gate once vs continuous — Resolved
- 🟡 **Clarity**: Push-only trigger vs top-up and retry — Resolved
- 🔵 All earlier minor and suggestion findings — Resolved, except the A/A expected outcome (partially resolved)

### New Issues Introduced
- 🟡 **Clarity**: API-request limit still listed among the in-run gate's rules
- 🟡 **Testability**: The release/publish/sign/tag guard rule has no detection indicators
- 🔵 **Testability**: No criterion for the push command running the quota command; macOS alternation untested; planned macOS job-hours uncounted; guard-blocks-jobs criterion has no method
- 🔵 **Clarity**: token vs `gh` token; `max-parallel` and "in flight" referents; deferred criteria not identified
- 🔵 **Dependency**: token blocker understated; deferred checks have no owner; SSH push credential only an assumption
- 🔵 **Completeness**: prerelease confirmation missing from the done paragraph
- 🔵 **Scope**: quota and opt-in saving not needed by every child; deferred checks unowned

### Assessment
Two majors remain, so the work item needs one more revision: move the API
limit to the push command alone and list the release rule's indicators.

## Re-Review (Pass 3) — 2026-12-20

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: API-request limit still listed among the in-run gate's rules — Resolved
- 🟡 **Testability**: Release/publish/sign/tag rule has no detection indicators — Resolved
- 🔵 **Testability**: Quota call, macOS alternation, planned job-hours, guard-blocks method — Resolved
- 🔵 **Clarity**: Token identity, `max-parallel`/in-flight referents, references — Resolved; deferred criteria partially resolved
- 🔵 **Dependency**: Token blocker, SSH credential, References labels — Resolved; deferred owners mostly resolved
- 🔵 **Completeness**: Prerelease confirmation in done paragraph — Resolved
- 🔵 **Scope**: Bundle rationale — Partially resolved; slicing order not yet stated

### New Issues Introduced
- 🔵 **Clarity**: Gate job's status as an experiment job; quoted deferral matched two criteria; macOS alternation "plan" undefined; credential model differs from the epic; rejected runs and the daily count
- 🔵 **Testability**: Alternation criterion met by a back-to-back plan; API boundary at exactly 1,000; in-run guard not shown blocking a direct push; retry numbering
- 🔵 **Dependency**: Receiving items (PP-1043, first saving child) do not record the handed-over checks; PP-1027 missing from relates_to
- 🔵 **Scope**: Rationale's first sentence contradicts the next; no slicing order; biased A/A reopens a closed item

All of the above minors were then addressed in the work item, except the
handover lines on PP-1043 and the cache-saving children, which belong to
those items.

### Assessment
No critical or major findings remain. The work item is ready for planning.
