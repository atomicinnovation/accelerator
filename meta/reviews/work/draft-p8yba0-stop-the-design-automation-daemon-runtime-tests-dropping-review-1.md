---
type: "work-item-review"
id: "draft-p8yba0-stop-the-design-automation-daemon-runtime-tests-dropping-review-1"
title: "Work Item Review: Stop the design-automation daemon runtime tests dropping their socket on macOS"
date: "2026-12-26T13:05:59+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:draft-p8yba0"
work_item_id: "draft-p8yba0"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 22
tags: []
last_updated: "2026-12-26T14:12:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop the design-automation daemon runtime tests dropping their socket on macOS

**Verdict:** REVISE

This is a complete, well-evidenced bug report with one coherent purpose:
stop the daemon shutting itself down as idle while a request is running.
It has a strong reproduction, an occurrence table, and a deterministic
regression test that must fail before the fix. The weaknesses are in how
it would be verified. The 30-run reliability proof is internally
inconsistent (the 4-job cap does not fit the harness example) and can be
met in ways that hide the flake: raised idle budgets, no real contention,
a baseline that never exercises the run mechanism. Its timing and
stop-reason criteria are not observable as written. The blocking
relationships also exist only in prose.

### Cross-Cutting Themes

- **The 30-run reliability criterion is under-specified** (flagged by:
  testability, clarity, scope, dependency). The 4-job cap does not fit the
  harness example. "Equivalent load" is not defined. The idle budgets are
  not pinned. The pre-fix baseline can be met by the unit regression test.
  Unrelated flakes in the same job can use up the cap. And the gate covers
  the whole lane, which pulls out-of-scope flakes into the item.
- **Blocks recorded only as `relates_to`** (flagged by: dependency,
  completeness). PP-1022 and PP-1043 appear only as related items, so the
  frontmatter does not show that this item blocks them.
- **The "fix the other cause instead" branch** (flagged by: scope,
  testability). It leaves the scope open and has no matching criteria.

### Findings

#### Major

- 🟡 **Testability**: Reliability run can pass by raising the tests' idle budgets
  **Location**: Acceptance Criteria
  Nothing pins `ACCELERATOR_PLAYWRIGHT_IDLE_MS` during the 30 runs, so
  raising it would hide the defect.
- 🟡 **Testability**: Baseline check can be met without proving the 30-run mechanism can fail
  **Location**: Acceptance Criteria
  The "or the regression test" branch lets a unit-level reproduction stand
  in for the contended mechanism.
- 🟡 **Testability**: 'Equivalent load' has no observable definition
  **Location**: Acceptance Criteria
  Nothing shows that each repetition competed for CPU.
- 🟡 **Testability**: No timing check that the idle period counts from the last response
  **Location**: Acceptance Criteria
  The criteria never bound when idle shutdown happens relative to the last
  response.
- 🟡 **Testability**: Stop-reason check may produce no stop reason, and has no negative case
  **Location**: Acceptance Criteria
  The kill method is not named, there is no case for a missing
  `server-stopped.json`, and nothing checks that a wrong answer is not
  misreported as a stop.
- 🟡 **Clarity**: 4-job cap conflicts with the experiment-harness example
  **Location**: Acceptance Criteria
  The harness repeats whole jobs, so 30 harness repetitions would need
  about 30 jobs.
- 🟡 **Clarity**: Pre-fix reproduction criterion is always satisfied by AC1
  **Location**: Acceptance Criteria
  The "or" branch makes the criterion redundant and defeats its own
  stated purpose.
- 🟡 **Scope**: Whole-lane 30-run gate pulls out-of-scope flakes into the item
  **Location**: Acceptance Criteria
  Zero failures of any kind means fixing flakes the item declares out of
  scope.
- 🟡 **Dependency**: Blocks relationships recorded only as relates_to
  **Location**: Frontmatter
  The PP-1022 and PP-1043 blocks do not appear in the structured fields.
- 🟡 **Dependency**: Sibling flakes in the macOS integration job can block the 30-run validation
  **Location**: Acceptance Criteria
  Unrelated lane or setup failures could use up the 4-job cap.

#### Minor

- 🔵 **Scope / Testability**: "Fix that cause instead" contingency is unbounded and has no criteria
  **Location**: Requirements
- 🔵 **Testability**: Root-cause evidence can be synthetic rather than from CI
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Reliance on the harness or a lane repeat option is not captured
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Ordering among the evidence steps is implicit
  **Location**: Requirements
- 🔵 **Dependency**: The two known failures are not linked to any tracking item
  **Location**: Context
- 🔵 **Completeness**: Blocks missing from frontmatter (merged with the dependency finding)
  **Location**: Frontmatter
- 🔵 **Completeness**: References omit the evidence sources
  **Location**: References
- 🔵 **Clarity**: 'Runtime test' is ambiguous between one suite file and both
  **Location**: Requirements
- 🔵 **Clarity**: 'Wall clock' is used with two meanings
  **Location**: Assumptions
- 🔵 **Clarity**: Counting method does not match the date window or explain how the experiment runs were found
  **Location**: Context
- 🔵 **Clarity**: Table symptoms and the Duration column are ambiguous
  **Location**: Context
- 🔵 **Clarity**: Experiment-harness jargon is undefined
  **Location**: Context

#### Suggestions

- 🔵 **Scope**: Building a new repeat mechanism may be a separate build-system concern
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: Open question has no owner or resolution point
  **Location**: Open Questions
- 🔵 **Dependency**: Record the runner image for comparability
  **Location**: Requirements
- 🔵 **Clarity**: Status of the two 'already known' failures is unclear
  **Location**: Context

### Strengths

- ✅ A complete bug reproduction: the environment, the competing lanes,
  the idle budgets, the trigger, the expected outcome and all three
  observed symptoms.
- ✅ An evidence table with run IDs, subtests, durations and budgets, plus
  an explicit counting method whose limits are stated.
- ✅ A deterministic regression test that must fail against the current
  daemon and pass after the fix.
- ✅ A single coherent purpose that is a well-chosen slice of PP-1024,
  with an explicit out-of-scope list.
- ✅ A bounded validation cost, with its statistical reasoning shown.
- ✅ Drafting Notes that correct the brief's experiment count openly.

### Recommended Changes

1. **Rewrite the reliability criteria around one defined mechanism.**
   (addresses: the cap/harness conflict, equivalent load, idle budgets,
   the baseline branch, sibling flakes, the whole-lane gate)
   Define a contended lane run in observable terms. Keep the idle budgets
   at their current values. Require a pre-fix baseline that uses the same
   mechanism and shows the failure. Count the baseline and the post-fix
   runs together against the job cap. Restrict the zero-failure gate to
   daemon-stopped failures, and record other failures for PP-1024.
2. **Make idle timing and stop-reason reporting assertable** (addresses:
   the timing check, the stop-reason check). Use automated tests with
   concrete margins, a named stop method, a case for a missing stop file
   and a negative case.
3. **Bound the scope to the idle-timer defect** (addresses: the
   contingency, the root-cause evidence). Raise any other cause as a
   sibling item under PP-1024, and require evidence of the idle stop
   reason from a real failing pre-fix run.
4. **Record `blocks` in the frontmatter, order the evidence steps, and
   clarify the terms, the counting method, the table, the wall clock and
   the known failures** (addresses: the remaining minors).

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: Mostly clear and concrete. The problems sit in the
verification criteria (the cap versus the harness, a redundant "or"
branch), in terms with two meanings ("runtime test", "wall clock"), and
in undefined experiment jargon.

**Findings**: two major (the cap conflicts with the harness; the pre-fix
criterion is redundant), five minor (runtime test, wall clock, counting
method, table, jargon), one suggestion (the known failures).

### Completeness

**Summary**: Complete. Every section is present and filled in, and the
bug content is strong. The gaps are small: frontmatter blocks and
evidence references.

**Findings**: two minor (blocks missing from frontmatter, References),
one suggestion (the open question's owner).

### Dependency

**Summary**: The consumers are named, but the blocks are recorded only
as relates_to. The validation depends on infrastructure and on sibling
flakes that are not named, and the evidence ordering is implicit.

**Findings**: two major (blocks; sibling flakes), three minor (the
harness or repeat option, ordering, the known failures), one suggestion
(the runner image).

### Scope

**Summary**: A coherent bug-sized unit. The risk is at its boundary: the
whole-lane gate and the "fix another cause instead" contingency.

**Findings**: one major (the whole-lane gate), one minor (the
contingency), one suggestion (the repeat mechanism as separate tooling).

### Testability

**Summary**: Strong reproduction and regression test. The weak points
are the idle-timing check, the stop-reason procedure, and the ways the
30-run proof can hide the flake.

**Findings**: five major (idle budgets, the baseline, load, timing, the
stop reason), two minor (alternative-cause criteria, synthetic
root-cause evidence).

## Re-Review (Pass 2) — 2026-12-26T13:11:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Reliability run can pass by raising idle budgets — Resolved (budgets pinned)
- 🟡 **Testability**: Baseline can be met without the 30-run mechanism — Resolved
- 🟡 **Testability**: 'Equivalent load' undefined — Resolved (busy loop per CPU, logged)
- 🟡 **Testability**: No idle-timing check — Partially resolved (bounds added, but margins and the pre-fix distinction are weak)
- 🟡 **Testability**: Stop-reason check — Partially resolved (observable underspecified)
- 🟡 **Clarity**: 4-job cap vs harness — Resolved
- 🟡 **Clarity**: Redundant pre-fix "or" branch — Resolved
- 🟡 **Scope**: Whole-lane gate — Resolved (daemon-stopped failures only)
- 🟡 **Dependency**: Blocks only as relates_to — Resolved in frontmatter; reciprocal records still missing
- 🟡 **Dependency**: Sibling flakes consume the cap — Resolved
- 🔵 Minor findings from pass 1 — mostly resolved (terms, counting method, table, references, ordering)

### New Issues Introduced
- 🟡 **Scope**: The different-cause rule ties closure to a sibling item of unknown size
- 🟡 **Clarity**: Unclear whether unrelated failures count toward the "30 consecutive" runs
- 🟡 **Clarity**: The baseline stops at its first failure yet requires an idle stop; escalation is unclear
- 🟡 **Testability**: The 500 ms boundary margin is likely to flake under contention
- 🟡 **Testability**: The idle-from-last-response criterion does not tell the current daemon from the fixed one
- 🟡 **Testability**: The 30-run gate rests on an unmeasured failure rate
- 🟡 **Testability**: Load escalation is unbounded
- 🟡 **Dependency**: PP-1022/PP-1043 do not record this item as a blocker
- 🔵 Minors: repeat-mechanism naming, idle-budget definition, harness dependency, parent blockers, stderr investigation, known failures, stop-reason observable

### Assessment
The structure is much improved, but the verification criteria still need
precision. Revised: the reliability gate is limited to idle stops, with
other causes handed to a sibling item. The baseline is a fixed 30 runs
with a 3-failure threshold and one bounded load increase. The timing
criteria use recorded stop times with generous margins, and each fails
pre-fix. The repeat mechanism is a single named workflow_dispatch job.
Stop-reason and stderr criteria are concrete. Blocks are narrowed to
PP-1043, and the parent's blockers are declared not to apply.

## Re-Review (Pass 3) — 2026-12-26T13:14:12+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Scope**: Different-cause rule ties closure to a sibling — Resolved (gate limited to idle stops; the sibling takes on its own block)
- 🟡 **Clarity**: Unrelated failures vs "30 consecutive" — Resolved, then refined (counted/excluded/failed defined)
- 🟡 **Clarity**: Baseline stop condition and escalation — Resolved (a fixed 30 runs, k ≥ 3, one load increase)
- 🟡 **Testability**: 500 ms boundary margin — Resolved (generous margins, recorded times)
- 🟡 **Testability**: Idle criterion does not tell pre-fix from post-fix — Resolved (a 4000 ms command; fails pre-fix)
- 🟡 **Testability**: Unmeasured failure rate — Partially resolved, then closed by deriving N from k
- 🟡 **Testability**: Unbounded escalation — Resolved
- 🟡 **Dependency**: Reciprocal blocked_by — Still present by design; noted in Dependencies for when the tracker ID exists

### New Issues Introduced
- 🟡 **Scope**: The idle-timer fix can only ship behind the CI reproduction gate
- 🟡 **Dependency**: The workflow_dispatch job must be on the default branch before the baseline
- 🟡 **Testability**: The response-finish time must be recorded by the daemon for the lower bounds to hold
- 🟡 **Testability**: The post-fix signal is not pinned to a measurement
- 🔵 Minors: statistical power at the threshold, an exclusion cap, overlapping requests, the stderr escape clause, "the brief", the meaning of "PP-1043 macOS repetitions", the shared helper, the 'failed' definition, job limits, the Playwright install flake, reproduction outside CI, Open Questions

### Assessment
Revised: the work is now two merges. Merge A adds stop reporting and the
repeat job, and has to land on main before the dispatch. Merge B is the
fix, which does not wait on the baseline's outcome. The daemon records
both its last-response time and its stop time. The post-fix signal is the
helper's "daemon stopped (idle)" error. N is derived from k, and
exclusions are capped. The stderr criterion has a marker and a narrow
fallback. Overlap is covered by the single-flight protocol note. Job
limits and the install flake are captured.

## Re-Review (Pass 4) — 2026-12-26T13:17:15+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Scope**: Fix gated on the CI reproduction — Resolved (merge B lands on its own tests whatever the baseline shows)
- 🟡 **Dependency**: workflow_dispatch must be on the default branch — Resolved (merge A comes first)
- 🟡 **Testability**: Response-finish time recorded by the daemon — Resolved
- 🟡 **Testability**: Post-fix signal pinned — Resolved (the helper's `daemon stopped` error with reason `idle`)
- 🔵 Pass-3 minors — Resolved (N derived from k, an exclusion cap, the single-flight note, the stderr marker, job limits, the install flake)

### New Issues Introduced
- 🟡 **Clarity**: The counted, failed and excluded categories overlap
- 🟡 **Clarity**: The no-recorded-reason rule contradicts the Requirements routing rule
- 🟡 **Testability**: Helper classification is untested for the `daemon-stopping` envelope and for an interrupted navigate
- 🔵 Minors: k after the load increase, the meaning of "job budget", the "current lib/daemon.js" reference point, the k < 3 closure path, client-anchored timing bounds, the late-request upper bound, stderr from a failing test, load verification, the block release event, dispatch on a moving main, `server-stopped.json` consumers, the owner

### Assessment
Revised: the categories are now mutually exclusive, with failed taking
precedence over excluded and excluded over counted. Every non-idle stop,
including a no-reason stop seen only after the fix, goes to a sibling
item. The stop-reason cases now cover all observed symptoms, plus a
negative case on a live daemon's error envelope. k is defined only over
the 30 runs at the accepted load. The job budget is the 4-job limit. The
pre-fix daemon reference point is merge A. If k < 3 the item stays open
in refinement. The timing bounds are anchored to the client's clock and
have upper bounds. There is a load verification criterion. Runs are
dispatched on exact SHAs. The block lifts when the post-fix run passes.
The launcher is named as a reader of `server-stopped.json`.

## Re-Review (Pass 5, clarity and testability) — 2026-12-26T13:20:10+00:00

**Verdict:** REVISE

Re-ran only the two lenses whose pass-4 findings were major. Completeness,
scope and dependency had only minor findings in pass 4, and those minors
were addressed.

### Previously Identified Issues
- 🟡 **Clarity**: Overlapping run categories — Resolved (exclusive, with precedence)
- 🟡 **Clarity**: No-reason rule contradiction — Resolved (every non-idle stop goes to a sibling)
- 🟡 **Testability**: Helper classification untested for some symptoms — Resolved (all observed symptoms plus a negative case)

### New Issues Introduced
- 🟡 **Clarity**: "Run" is overloaded
- 🟡 **Clarity**: The idle-budget rule says "or lower" in one place and "unchanged" in another
- 🟡 **Clarity**: Unclear whether the post-fix campaign runs when the baseline is inconclusive
- 🟡 **Testability**: No criterion checks that the launcher accepts the extended server-stopped.json
- 🔵 Minors: excluded baseline lane runs, k and the job limit used before they are defined, the repeat mechanism's naming, log fields for the load check, stderr checked by chance, confidence at low k, in-flight race preconditions, all requests through the helper, client-clock upper bounds, recording the pre-fix failure

### Assessment
Revised: new terms are defined (lane run, contended lane run, dispatched
job, workflow run ID, macOS job limit, baseline and post-fix campaigns,
"fails with an idle stop"), and "run" is no longer overloaded. The idle
budgets must be exactly 10000 and 20000 ms. An inconclusive baseline
means no post-fix campaign is dispatched. New criteria cover the launcher
reading the new file shape and every request going through the helper.
The repeat mechanism now logs the loop count and budgets. Stderr is
checked by a deliberately failing test. The in-flight cases have race
preconditions. The client clock bounds the recorded times on both sides.
The pre-fix failure is recorded. The deterministic tests carry the
correctness claim, and the campaigns are stated to be supporting evidence.

## Re-Review (Pass 6, clarity and testability) — 2026-12-26T13:22:30+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: "Run" overloaded — Resolved
- 🟡 **Clarity**: Idle-budget rule inconsistent — Resolved (exact values)
- 🟡 **Clarity**: Post-fix campaign when the baseline is inconclusive — Resolved (not dispatched)
- 🟡 **Testability**: Launcher acceptance criterion — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Unclear whether baseline lane runs with other stop reasons stay among the 30
- 🟡 **Testability**: Unclear how the deliberately failing stderr test coexists with the baseline and `mise run`
- 🟡 **Testability**: Post-fix "Failed" cannot tell in-flight from between-request idle stops
- 🔵 Minors: the meaning of "accepted", subtest duration versus the idle window, the conditional Summary, merge A and B used before they are defined, the existing test's location, the daemon-stopping trigger, the late-request margin, the pre-fix procedure, a seeded violation for the helper check, the busy-loop liveness check, where the dispatch command lives

### Assessment
Revised: they stay among the 30, and only a failed load check replaces a
lane run. A `stderr_probe` input runs an opt-in failing test outside the
lane runs. The helper reports whether a stop was in flight or between
requests, and only in-flight idle stops fail. Between-request idle stops
are excluded and raised. All minors addressed.

## Re-Review (Pass 7, clarity and testability) — 2026-12-26T13:25:15+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Baseline lane runs with other stops — Resolved
- 🟡 **Testability**: Stderr probe vs baseline — Resolved (`stderr_probe` input)
- 🟡 **Testability**: In-flight vs between-request idle stops — Partially resolved (classification introduced but not observable)

### New Issues Introduced
- 🟡 **Clarity**: In-flight vs between-requests classification is ambiguous at shutdown races
- 🟡 **Clarity**: Between-requests idle stops are handled inconsistently
- 🟡 **Testability**: The late-request precondition depends on an unrecorded arrival time
- 🟡 **Testability**: The in-flight classification has no observable rule
- 🟡 **Testability**: The short-budget tests have no guard against stopping before the first request
- 🔵 Minors: field instants, terminology drift, the stderr probe covering one file, an incomplete helper check, N always 30

### Assessment
Replaced the in-flight versus between-requests split with a *premature
idle stop*, judged entirely from the daemon's own record: requests in
flight at shutdown, or shutdown before the idle budget had passed since
last activity. Pre-fix, this also catches the between-requests case seen
in run 51609594601, where the timer counted from arrival. Non-premature
idle stops follow the sibling rule consistently. The recorded fields'
instants are defined. A shared precondition rule (retry once, then fail
as `precondition`) guards every timing test. Race-free in-flight
triggers use a local test server. There is a stderr probe per file. The
helper check covers imports and aliases. N is fixed at 30 with its
reasoning.

## Re-Review (Pass 8, clarity and testability) — 2026-12-26T13:27:41+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 In-flight/between-requests ambiguity and inconsistency — Resolved (premature idle stop judged from recorded fields)
- 🟡 Late-request precondition / short-budget guard — Resolved (shared precondition rule)
- 🟡 Unobservable classification — Resolved

### New Issues Introduced
- 🟡 **Clarity/Testability**: The launcher criterion says two new fields, Merge A adds four
- 🟡 **Clarity**: The meaning of "daemon stop" is unclear when every test sends SIGTERM at teardown
- 🟡 **Clarity/Testability**: The premature-idle helper case depends on the pre-fix daemon, which merge B removes
- 🟡 **Testability**: The raw-networking ban conflicts with the local test servers
- 🟡 **Testability**: The baseline has no verdict if it runs out of macOS jobs
- 🔵 Minors: the in-flight and last-activity terms, which tests count as timing tests, the scope of Expected, the daemon-stopping and SIGKILL assertions, upper bounds and cold start, the probe vs "Counted", a lasting stderr check

### Assessment
Fixed: all four fields are named. Only failures through the helper's
`daemon stopped` error count as stops, so teardown SIGTERM is excluded.
The premature case uses a daemon stub. The ban covers outbound requests
only, with a positive seed. The baseline reserves a job and has a verdict
when it runs out. The terms are defined, the timing tests are named, and
Expected is scoped to idle. The envelope is asserted, and the SIGKILL
text is fixed. The upper-bound slack is stated and a warm-up is added.
The probe is excluded from "Counted". The lasting stderr check was not
adopted; the one-off probe plus the helper's forwarding stays.

## Re-Review (Pass 9, clarity and testability) — 2026-12-26T13:30:37+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-8 majors (field count, teardown SIGTERM, pre-fix helper case, networking ban, baseline job budget) — Resolved

### New Issues Introduced
- 🟡 **Testability**: On the pre-fix daemon, "premature" also catches stops from test pacing, so k alone cannot confirm the in-flight cause
- 🟡 **Testability**: The daemon-stopping case needs a timing window the test cannot hold open
- 🔵 Clarity minors (no majors): stderr probe rule, command referents, load check vs precedence, scope of "runtime test", import boundary, "own assertion", the meaning of "passes", the counting window
- 🔵 Testability minors: real-daemon field correctness, import forms, warm-up failure pre-fix, the scope of the Summary claim

### Assessment
Fixed: the helper reports which condition held (`in flight` or `early`).
The baseline records k_inflight, and the root-cause record cites both
counts. A new assumption explains why early stops before the fix are the
defect, not pacing. The daemon-stopping case uses a stub. A new
criterion checks the real daemon's recorded fields. All clarity and
testability minors are addressed: one probe rule, named warm-up and timed
commands, the load check applied first, the import boundary and seeds,
the pre-fix failure defined as a premature idle stop helper error,
"passes" defined, the counting window stated, and the Summary scoped to
test failures.

## Re-Review (Pass 10, clarity and testability) — 2026-12-26T13:32:36+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-9 majors (pacing vs in-flight evidence, daemon-stopping window) — Resolved

### New Issues Introduced
- 🟡 **Clarity**: The load-check precedence contradicts the post-fix classification order
- 🟡 **Clarity**: The reason for landing merge B after the baseline conflicts with the inconclusive path
- 🟡 **Testability**: The helper's `in flight`/`early` label is never verified
- 🟡 **Testability**: The non-timing in-flight test has no precondition guard
- 🔵 Minors: the Summary's condition, warm-up wording, the scope of signal stops, `fetch` inside evaluate, the campaign asymmetry, dispatch-to-job cardinality, import forms, field values, the precondition race window

### Assessment
Fixed: the load check is now step zero in both campaigns. Merge B waits
only for the baseline dispatches, and the reason is restated. Stubs
verify the `in flight`, `early` and boundary labels. The in-flight test
gains a warm-up and the precondition rule. The precondition rule now
covers a first command that was never accepted. All minors addressed.

## Re-Review (Pass 11, clarity and testability) — 2026-12-26T13:35:56+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-10 majors (load-check precedence, merge-B ordering, label verification, in-flight test guard) — Resolved

### New Issues Introduced
- 🟡 **Testability**: A client gap between the warm-up and the timed command can cause a legitimate idle stop that is read as a failure
- 🟡 **Testability**: Unclear which lane runs are classified when a dispatch makes more than needed
- 🔵 Clarity minors (no majors): the out-of-scope bullet vs reporting, "daemon stub" undefined, inconclusive consequences, the merge-B ordering wording, near-synonyms
- 🔵 Testability minors: transitive-import seeds, stderr marker, Counted measured, signal and wall-clock regression, SIGTERM field bounds

### Assessment
Fixed: the precondition rule now covers any non-premature idle stop
before the timed command was accepted. Lane runs are classified in
execution order. The baseline samples the first 30 that pass the load
check. Post-fix, any premature idle stop is Failed. "Daemon stub" is
defined. Inconclusive consequences apply to both paths. Seeds cover
transitive imports. The stderr probe writes a fixed marker and has a
local check. Counted uses each file's `node --test` summary. Existing
signal and wall-clock tests are pinned. The SIGTERM field bounds are
added.

## Re-Review (Pass 12, clarity and testability) — 2026-12-26T13:38:36+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-11 majors (pacing between warm-up and timed command, sample selection) — Resolved

### New Issues Introduced
- 🟡 **Testability**: The idle-budget load check is ill-defined once suite files contain tests with their own budgets
- 🟡 **Testability**: "Still pass, unchanged" conflicts with routing every request through the helper
- 🔵 Clarity minors (no majors): contended lane runs at the raised level, an ambiguous "it", the last stop-reason case's source, a forward reference and `server-info.json`, the precondition checks, both conditions holding, partial blocks, the breadth of "runtime test"
- 🔵 Testability minors: `wall-clock` helper case, gaps in the Counted/Excluded split, a hung cold start

### Assessment
Fixed: the load check is pinned to each file's default idle budget, and
tests that set their own are exempt. "Unchanged" now means assertions
unchanged, with routing through the helper allowed, and the backstop
test's expected envelope is stated. A `wall-clock` stub case is added.
Excluded is now the catch-all, after Counted, which is measured against
recorded expected counts. A hung cold start is left to Playwright's
launch timeout. Load level is part of the contended-lane-run
definition. The pronoun, stub source, forward reference, precondition
checks and both-conditions rule are fixed. `server-info.json` is defined.

## Re-Review (Pass 13, clarity and testability) — 2026-12-26T13:41:17+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-12 majors (default idle budget load check, "unchanged" vs helper routing) — Resolved

### New Issues Introduced
- 🟡 **Testability**: Unclear which merge the timing tests land in, so k could be inflated
- 🟡 **Testability**: The client-clock upper cross-check can race
- 🔵 Clarity minors (no majors): "idle" vs "premature", "paused" vs restart, stub request handling, unclassified baseline runs, sibling blocking, Summary breadth, minor referents
- 🔵 Testability minors: helper errors in the log, unseeded checker forms, where the logged budget comes from, upper-bound slack, an untestable sentence in a checkbox

### Assessment
Fixed: the timing tests land in merge B. The client-clock upper bound
gets 50 ms. The repeat mechanism logs failing tests' helper errors and
each file's printed default budget. A seed exists for every claimed
form, and the checker runs on the real files. Timing-test exclusions are
tallied. The launch-timeout note moves to Technical Notes. The wording
is aligned on premature idle stops, the timer is "disarmed and armed
afresh", stub and signal sources are named, the sibling rule covers
every lane run and blocks E1 macOS, the Summary is widened, and the
referents and stop-reason categories are made explicit.

## Re-Review (Pass 14, clarity and testability) — 2026-12-26T13:45:57+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-13 majors (which merge holds the timing tests, the client-clock race) — Resolved

### New Issues Introduced
- 🟡 **Clarity**: The helper's rule for returning an envelope versus raising `daemon stopped` is unstated
- 🟡 **Testability**: No threshold for the new timing tests' own flake rate
- 🟡 **Testability**: Client-clock checks have tight slack and unstated timestamp points
- 🟡 **Testability**: A post-fix premature stop in a lane run that fails the load check is discarded
- 🔵 Minors: when the helper reads the stop file, the requested lane-run count, the probe leaving lane runs intact, uneven parallel cases, "signal" and "refuses" ambiguity, the referent of "after that", the PP-1043 block wording, the Summary's evidence wording, glossary dispersion

### Assessment
Fixed: the helper's decision rule is stated. It raises on a
`daemon-stopping` envelope or no answer, and otherwise returns. It waits
for the stop file for up to 5000 ms or until the process exits, and the
`envelope` property holds the error code. Times are `Date.now()` epoch
milliseconds, with stated timestamp points and 5000 ms upper slack. The
new tests must have zero failures in the post-fix campaign. A post-fix
premature stop fails the campaign whatever the load check says. 40 lane
runs are requested per dispatch. The probe ordering is checked. The
parallel cases are evened out, the terms tightened, and the block wording
aligned. The glossary dispersion was not changed.

## Re-Review (Pass 15, clarity and testability) — 2026-12-26T13:49:48+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-14 majors (return vs raise rule, timing-test flake threshold, clock points, load-failed premature stops) — Resolved

### New Issues Introduced
- 🟡 **Clarity**: "Passes" is defined more narrowly in Dependencies than in the Acceptance Criteria
- 🟡 **Testability**: The premature-stop check relies on an unstated order between recording last activity and arming the timer
- 🔵 Minors: Failed defined twice, raised-load selection, the Summary's breadth and certainty, loose referents, the merge commit vs PR head, the probe not covering an exiting daemon, the helper's 5000 ms timeout branch, the precondition when the timed command is never sent, "any import form", the unit of baseline category counts, the negative-case check

### Assessment
Fixed: "passes" is defined once, under the post-fix criterion, and
Dependencies refers to it. The daemon takes its last-activity timestamp
before arming the timer, and a test checks this. Failed is now defined
only once. A `load_level` dispatch input is added. The Summary is widened
and hedged. The referents are fixed. Campaigns use the commit each merge
produces on the default branch. The probe daemon exits before the test
fails. The timeout branch has defined text. The precondition rule covers
a timed command that was never sent. The import forms are bounded. The
category counts are per lane run over the sample. The negative case
asserts a returned envelope, which fixes a contradiction with the
helper's rule.

## Re-Review (Pass 16, clarity and testability) — 2026-12-26T13:52:52+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-15 majors (the definition of "passes", last activity before arming) — Resolved, then refined

### New Issues Introduced
- 🟡 **Clarity**: "Never hold this item open" conflicts with the post-fix exclusion limit
- 🟡 **Testability**: Recording last activity before arming the timer had no observable check
- 🔵 Minors: precondition vs sibling precedence, "both" referents, whether a dispatch runs all 40, the stub definition vs the stays-alive case, phrase ambiguities, the recorded wall-clock reason, the "about 5000 ms" bound, the source of expected counts, the probe evidence, the evaluate-exemption forms

### Assessment
Fixed: sibling stops "never fail" the item but count toward the exclusion
limit, and a `precondition` failure follows the new-test rule. The
arming order is checked by its outcome (timing-test stops are never
`early`). Each dispatch makes all 40 lane runs. Stub behaviour is set per
case. There is a new test that the wall-clock reason is recorded, and
SIGINT is explicitly not verified. The timeout window is 5000–6000 ms.
Expected counts come from an uncontended run. The probe run ID and
markers are recorded. The evaluate exemption is bounded to string and
template `expression` literals, each seeded.

## Re-Review (Pass 17, clarity and testability) — 2026-12-26T13:56:20+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-16 majors (the conflict between "never hold open" and the exclusion limit, the unobservable arming order) — Partially resolved, then refined

### New Issues Introduced
- 🟡 **Clarity**: Sibling stops both "never fail" the item and can keep it open
- 🟡 **Clarity**: The expected passed count could subtract the probe twice
- 🟡 **Testability**: The helper returns an in-flight command's shutdown error envelope instead of raising
- 🔵 Minors: which merge lands each test, checker list order, the probe subject and the meaning of "fallback", job-duration arithmetic, sibling exclusions only for load-verified runs, the Summary's referents, "being served", an unfalsifiable ordering check, incomplete in-flight stub variants, the classifier never seeing a real daemon file, the log missing assertion messages, the launcher fixture reason, the single-flight scope of Expected

### Assessment
Fixed: sibling-rule exclusions no longer count toward the limit of 10, and
the Drafting Notes say that only the job limit can make them matter. The
expected count is the total including the probe, minus 1. The helper
raises on any error envelope that coincides with a recorded stop or
daemon exit within 500 ms, with a stub case for it. Merge A's contents
are listed. The checker list is ordered. The probe sentence is fixed,
and the fallback stated as a condition. The job duration is based on 40
runs. "In flight" is used consistently. The unfalsifiable ordering check
is dropped (the rule stays as a design rule). There are in-flight stub
variants with and without `early`. Timing tests classify the real file
through the helper. Full failure messages are logged. The launcher
fixtures name their reasons. Expected is scoped to single-flight use.

## Re-Review (Pass 18, clarity and testability) — 2026-12-26T13:59:37+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 Pass-17 majors (sibling stops vs the exclusion limit, the expected-count reading, error envelopes during shutdown) — Resolved

### New Issues Introduced
- 🟡 **Testability**: The cold-start trigger seen in CI was not covered by any deterministic test
- 🔵 **Clarity** (synthetic: the agent's output was malformed, with placeholder text in its only finding): the helper's 500 ms rule would catch the `wall-clock-exceeded` answer it must return. The agent's summary also mentioned that a new test hit by a non-idle stop fell under two rules.
- 🔵 Testability minors: the restore procedure assumes a single-file fix, the "timing-test clause" was not identifiable, the 500 ms window was not pinned, the evaluate exemption had no limit, precondition retries were invisible, premature stops between a test's last request and teardown were not counted, and the logging was first checked only in CI

### Assessment
One major finding, so the verdict is COMMENT. All findings were still
addressed. A cold-start test (200 ms budget, no warm-up) lands in merge B
and must fail before the fix. `wall-clock-exceeded` is always returned.
New tests hit by sibling-rule stops follow the sibling rule. The restore
procedure covers every changed `lib/` file. The phantom clause is
removed. The 500 ms window is pinned by a 300 ms and a 1000 ms stub
case. A mixed must-fail fixture limits the evaluate exemption.
Precondition retries are logged and counted. Not adopted: teardown-time
stop checks, and a local dry run of the repeat mechanism. Both remain
open for the implementer.

## Re-Review (Pass 19, confirmation of pass-18 edits) — 2026-12-26T14:03:19+00:00

**Verdict:** REVISE

### New Issues Introduced
- 🟡 **Testability**: Merge-A tests that fork a real daemon set no idle budget, so the pre-fix defect can hit them
- 🟡 **Testability**: The 200 ms cold-start budget will flake under contention
- 🟡 **Testability**: Stub cases rely on sub-second timer margins
- 🟡 **Testability**: The post-fix verdict trusts the daemon's self-recorded fields for non-premature idle stops
- 🔵 Clarity minors (no majors): the cold-start test vs the precondition and pre-fix wording, two definitions of the pre-fix daemon, the terms used before they are defined in the campaign rules, "classified" and "replaced", the sample across dispatches, where the probe test lives, sibling granularity, the title's actor

### Assessment
Fixed: merge-A daemon tests use a 120 s budget (wall-clock test: its
budget plus 60 s). The cold-start test uses a 2000 ms budget and a browser
wrapper that waits 6000 ms, with its own precondition trigger. Stubs are
event-ordered (the file is written before answering, or 3000 ms after),
and the timeout window is 5000–10000 ms. In the post-fix campaign, any
idle stop that fails an existing test is Failed. Client deadlines are
12000/13000 ms. The pre-fix daemon is defined once. "Replaced" and
baseline "classified" are defined. The sample spans dispatches at one
load level. The probe checker lives in its own file. There is one sibling
per stop kind. Not changed: the title (kept as the brief requested) and
the glossary layout.

## Re-Review (Pass 20, clarity and testability) — 2026-12-26T14:06:06+00:00

**Verdict:** REVISE

### New Issues Introduced
- 🟡 **Clarity**: The sibling-stop paragraph relies on loose referents and an unnamed "new-test rule"
- 🟡 **Clarity**: `sigterm` and `sigint` stops are missing from the sibling kinds
- 🟡 **Testability**: Last activity being set on response is untested before the baseline relies on it
- 🔵 Minors: load-failed runs vs the sibling rule, an incomplete load-check restatement, non-premature idle stops in new tests after the fix, overloaded "fail", the stderr escape hatch vs the requirement, the process-exited branch untested, retry counts unused, transitive depth, the browser override assumption

### Assessment
Fixed: the paragraph is replaced by a numbered **Stop classification**
rule (premature idle stop; post-fix any other idle stop is Failed;
everything else, including signals, is a sibling stop). It applies to
every lane run, including replaced ones. The **New-test rule** is named.
A merge-A test pins last activity to the response time. The stderr
requirement is conditional. An exit-without-file stub case is added.
Retry totals are recorded. There is a two-level transitive fixture. The
browser override is noted as existing and must not change in merge B.

## Re-Review (Pass 21, clarity and testability) — 2026-12-26T14:09:28+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Pass-20 majors (sibling paragraph referents, missing signal kinds, last activity untested before the baseline) — Resolved

### New Issues Introduced
- 🟡 **Testability**: The blanket 120 s budget makes the no-traffic case a two-minute test
- 🟡 **Testability**: The cold-start precondition is timed from `server-info.json`, not from when the timer started
- 🔵 Clarity minors (no majors): `premature` substring wording, rule 2 rationale vs precondition and deliberate idle tests, the unit of k, "replaced" used twice, "this lands in merge A", retry logging order, the helper's wait wording, undefined terms
- 🔵 Testability minors: "no recorded reason" can't be told from the timeout, the Counted formula assumes one skipped test, missing member-call seeds

### Assessment
Fixed: the no-traffic case uses 2000 ms and probe daemons stop by
SIGTERM. The cold-start test follows the recorded-field precondition
rule. Non-premature stops omit `premature`. Rule 2 is scoped. k is per
lane run. "Replaced" is kept for the load check. The merge-A note is
moved to the top level. Retry logging comes after the rule and covers
cold start. The wait is stated as a stop condition. The sibling kinds
are listed. The SIGKILL and exit cases exclude `within 5000 ms` and are
bounded to 2000 ms. Counted matches exact uncontended passed and skipped
counts. Member-call seeds are added.

## Re-Review (Pass 22, clarity and testability) — 2026-12-26T14:12:27+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 Pass-21 majors (the 120 s no-traffic case, the cold-start precondition timing) — Resolved

### New Issues Introduced
- 🟡 **Testability**: The `early` judgement cannot separate client pacing from the defect
- 🔵 Clarity minors (no majors): "legitimate" vs defect wording, "accepted" used in three senses, the "It" referent, the Out of scope referent, the names in merge A's test list, scattered glossaries, a redundant "no request in flight", the probe budget wording
- 🔵 Testability minors: the precondition retry untested, repeat-mechanism logging first checked in CI, the checker's property broader than the requirement, the stderr escape hatch vs the local test

### Assessment
One major finding, so the verdict is COMMENT: the item is acceptable as
it stands. Edits made after this pass: the helper reports the client-side
gap, an `early`-only stop with a gap of at least the budget is a sibling
stop and does not count toward k, and a stub case covers this. Also
fixed: stub cases for the precondition rule, the "legitimate" wording,
the "It" referent, the Out of scope referent, the stronger checker
property stated as the requirement, and the escape hatch limited to the
CI runner. Left as minor notes for refinement: the double meaning of
"accepted", the glossary layout, the names in merge A's list, and a local
dry run of the repeat mechanism.

The review loop ran 22 passes. Five lenses ran in passes 1–4; later
passes re-ran only clarity and testability, the lenses that still had
major findings. Completeness, scope and dependency had only minor
findings from pass 4 onwards.
