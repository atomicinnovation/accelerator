---
type: "plan-review"
id: "2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran-review-1"
title: "Plan Review: Count a Repetition as Landed Only When Its Job Ran Implementation Plan"
date: "2026-12-23T01:37:33+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "usability", "documentation", "performance"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-23T01:57:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Count a Repetition as Landed Only When Its Job Ran Implementation Plan

**Verdict:** REVISE

The plan is sound in its core logic and keeps its responsibilities well apart:
`RunTracker` only carries jobs, `history.py` alone judges, and one judgement
feeds the counts, the refusal and the output. It also catches the hard
ordering hazards: refusing before `_require_landed`, and not counting an
awaited attempt twice. What held it back was the operator-facing surface and
the tests for the planner's own decisions. The refusal's advice was a dead
end and blamed the candidate even for a baseline failure. Several README
sentences contradicted the plan's own code. The central judgement was one
dense function. And decisions 7 and the `_settle` ordering had no test that
would fail if they were implemented wrongly.

### Cross-Cutting Themes

- **The failed-repetition refusal's guidance** (flagged by: documentation,
  usability) — "fix the task or start a new slug" cannot work, because the
  failed job stays in the slug's history. The message also says the
  candidate is ruled out even when the baseline failed, and it omits the
  run id.
- **`jobs=None` carries several meanings** (flagged by: architecture,
  code-quality) — it stands for a successful run, an unread in-flight run and
  a run that failed to start. Nothing stops a history being built from the
  waiter's reads.
- **Where the job name lives** (flagged by: architecture, code-quality) —
  putting it in `generator.py` couples the counting model to workflow
  generation and loosens the type to `int | str`.
- **The double-count fix is spread across call sites** (flagged by:
  architecture, code-quality) — the starting count leaves out the awaited
  attempts in `_push_step`, and `_settle` adds them back.
- **The stated request cost** (flagged by: documentation, performance,
  correctness) — the push was said to read gate reasons, `startup_failure`
  was not excluded, and paging was left out.

### Tradeoff Analysis

- **Usability vs decision 1's terse output**: usability wanted pending
  repetitions shown apart from the landed ones. Decision 1 fixes the shape
  of the line. The fix keeps "landed" and adds `(<k> pending)` only when
  some are pending, so the decision stands.

### Findings

#### Critical

None.

#### Major

- 🟡 **Documentation / Usability**: Refusal remedy says "fix the task or start a new slug", but fixing the task cannot unblock the slug
  **Location**: Phase 1, Section 3 and Section 8
  The failed job stays in the slug's recorded history, so every later push of the slug refuses.
- 🟡 **Usability**: Refusal blames the candidate even when the failed repetition is in the baseline arm
  **Location**: Phase 1, Section 3; criterion 8
  The text "a failed task rules the candidate out" points the operator at the wrong commit.
- 🟡 **Documentation**: New `--repetitions` definition drops the attempt-level exclusions of decision 5
  **Location**: Phase 2, Section 5
  A cancelled run with a successful job would read as landed.
- 🟡 **Documentation**: API-cost wording says building a push's history reads gate reasons
  **Location**: Phase 2, Section 5
  Only `runs` reads gate reasons. A `startup_failure` run makes no jobs request.
- 🟡 **Code Quality**: `AttemptRepetitions.judged` concentrates too many branches and precedence rules in one function
  **Location**: Phase 2, Section 2
  The precedence chain should read as decision 2, in a per-repetition value object.
- 🟡 **Test Coverage**: No test that a failed job in an in-flight run refuses the push
  **Location**: Phase 2, Section 4 (decision 7)
  Only completed runs were seeded with failures.
- 🟡 **Test Coverage**: No test for the order of the checks in `_settle` for a waited-on cancelled run
  **Location**: Phase 1, Sections 4 and 7
  Criterion 7 seeded the run in the recorded history, so `_settle`'s ordering was never exercised.

#### Minor

- 🔵 **Architecture / Code Quality**: `repetition_job_name` in `generator.py` couples judgement to workflow generation and loosens the type
  **Location**: Phase 1, Section 1
- 🔵 **Architecture / Code Quality**: `jobs=None` mixes "not needed" with "not read"
  **Location**: Phase 1, Section 2 / Phase 2, Section 1
- 🔵 **Architecture**: Recorded attempts are judged against today's job-name format
  **Location**: Implementation Approach
- 🔵 **Code Quality / Architecture**: The double-count fix is split across `_push_step` and `_settle`
  **Location**: Phase 2, Section 3
- 🔵 **Code Quality**: Outcomes are partial for not-landed attempts; `job` meaningless on landed outcomes
  **Location**: Phase 1, Section 3 and Phase 2, Section 2
- 🔵 **Code Quality**: The plan does not say how `run_for` and `run_listed_for` share code
  **Location**: Phase 2, Section 1
- 🔵 **Code Quality**: The `RunScript.repetitions` default of `{}` fails when the dataclass is defined
  **Location**: Phase 1, Section 5
- 🔵 **Test Coverage**: No test that several failed repetitions are all listed
  **Location**: Phase 1, Section 7 (decision 8)
- 🔵 **Test Coverage**: No test that other job conclusions are treated like `cancelled`
  **Location**: Phase 2, Section 2 (decision 6)
- 🔵 **Test Coverage**: No test separates "first OS in the plan's order" from other orderings
  **Location**: Phase 2, Section 2
- 🔵 **Test Coverage**: The waiter's use of `run_listed_for` is guarded only indirectly
  **Location**: Phase 2, Section 1
- 🔵 **Test Coverage**: No history-level test that a `success` job in an in-flight run is settled
  **Location**: Phase 2, Section 2 (criterion 14)
- 🔵 **Test Coverage**: The new `repetition_job` fake may lose the job durations the budget tests rely on
  **Location**: Phase 1, Section 5
- 🔵 **Correctness**: A job not marked completed in a completed run counts as landing for good
  **Location**: Phase 2, Section 2
- 🔵 **Correctness**: The alternating loop keeps pushing top-ups while runners stay short
  **Location**: Implementation Approach / criterion 17
- 🔵 **Correctness**: Phase 1 does not say what `judged` does when there is no run
  **Location**: Phase 1, Section 3
- 🔵 **Correctness**: Phase 1's progress line counts a failed repetition as landed before refusing
  **Location**: Phase 1, Section 4
- 🔵 **Documentation**: The `runs` README says every attempt with an unlanded repetition gets detail, but rejected or cancelled attempts get none
  **Location**: Phase 3, Section 5
- 🔵 **Documentation**: The Phase 1 README overclaims "in any run" before in-flight jobs are read
  **Location**: Phase 1, Section 8
- 🔵 **Usability**: The refusal omits the run id that the refusals beside it carry
  **Location**: Phase 1, Section 3
- 🔵 **Usability**: `runs` does not say that pushes of the slug are now blocked
  **Location**: Phase 3, Section 2
- 🔵 **Usability**: "N of M repetitions landed" silently includes pending repetitions
  **Location**: Phase 3, Section 2
- 🔵 **Usability**: Unusual conclusions are reported as `cancelled`, contradicting GitHub's page
  **Location**: Decision 6
- 🔵 **Performance**: The stated cost leaves out paging of large in-flight runs
  **Location**: Performance Considerations; Phase 2, Section 5
- 🔵 **Performance**: The judgement is recomputed on every access, with a linear job lookup
  **Location**: Phase 1, Section 3 and Phase 2, Section 2

#### Suggestions

- 🔵 **Architecture / Code Quality**: `judged` takes a run and a standing (allowing mismatches), and its signature changes between phases
  **Location**: Phase 2, Section 2
- 🔵 **Documentation**: The "stops ... naming the command that resumes it" sentence does not fit a refusal that cannot be resumed
  **Location**: Phase 1, Section 8
- 🔵 **Usability**: A refusal on an in-flight failure leaves the run consuming runners
  **Location**: Decision 7
- 🔵 **Test Coverage**: Some new `RunTracker` contract details have no assertion
  **Location**: Phase 2, Section 1
- 🔵 **Correctness**: Reading until a short page costs an extra request when the job count is a multiple of 100
  **Location**: Phase 1, Section 2; Phase 2, Section 5
- 🔵 **Performance**: Completed runs are re-read on every alternating push step
  **Location**: Phase 1, Section 2

### Strengths

- ✅ Functional core and imperative shell are kept: `RunTracker` carries plain jobs, and all judging is pure in `history.py`.
- ✅ One judgement feeds `ArmHistory`, `_settle`, the refusal and `runs`, which removes today's duplicated `GATE_PASSED` sum.
- ✅ Expected job names are looked up rather than parsed, so an unexpanded matrix name can never be mistaken for a repetition.
- ✅ Decisions 3 and 4 keep polling and the waiter's listing at one request each, guarded by the existing request-count tests.
- ✅ The plan spots the double count in `AwaitingRuns.landed` and the `RunCancelledError` ordering hazard before implementation.
- ✅ Every deliberate change to an existing test is named, with its recalculated expectation.
- ✅ The Context-table fixture replays the real E1 incident.
- ✅ The phases add one safe capability each and are ordered so each can merge on its own.

### Recommended Changes

1. **Reword the refusal** (addresses: the remedy, the candidate blame, the missing run id, the in-flight note): the slug can no longer be pushed, so fix the task and then start a new slug; give the reason by arm; put the run id on each line; and for an in-flight run, add `gh run cancel <id>`.
2. **Fix the README and docstring wording** (addresses: the `--repetitions` exclusions, the API cost, the `runs` detail, the Phase 1 overclaim, the resumable sentence, paging).
3. **Restructure the judgement** (addresses: `judged` complexity, partial outcomes, `jobs=None`, the signature, recomputation): a `RepetitionJobs` value object, `RunJobs` indexed by name, `judged`/`unlisted` constructors fixed from Phase 1, `ATTEMPT_NOT_LANDED`, `InFlightJobsNotReadError`, and judging once in `ArmHistory.of`.
4. **Add the missing tests** (addresses: every test-coverage finding).
5. **Settle the edge cases** (addresses: correctness): a job not completed in a completed run counts as `cancelled`, the loop's termination is stated and tested, Phase 1 says what happens with no run, and in Phase 1 the refusal comes before the progress lines.
6. **Clean up the structure** (addresses: the name module, the shared-code step, the double count, the `RunScript` default, the fake's durations, the name contract, the re-read follow-up).

## Per-Lens Results

### Architecture

**Summary**: Responsibilities are kept clearly apart, with one judgement model. The structural risks are small: the counting model's dependency on the generator, `jobs=None` carrying two meanings, judging against today's name format, and an `ArmHistory` method that serves only the push.

**Findings**: minor (high): the job name in `generator.py`, where the established pattern is a `gate_job.py`-style module. Minor (medium): `jobs=None` leaves the history-read rule unenforced. Minor (medium): the job-name format is a contract with pushed history. Suggestion (medium): `settled_repetitions_besides` exists only for the push. Suggestion (low): `judged` takes both a run and a standing.

### Code Quality

**Summary**: The split is clean and the duplicated sum goes. The main risk was `judged` packing every rule into one function. Smaller issues: hidden meanings of `None`, coupling to the generator, run_for and run_listed_for code sharing left unspecified, and a mutable dataclass default.

**Findings**: major (medium): `judged` complexity. Minor: partial outcomes and a meaningless `job` field; `jobs=None`'s meanings; the name in the generator; a likely flag argument between `run_for` and `run_listed_for`; the `RunScript` default of `{}`; the double-count invariant split across `_push_step` and `_settle`. Suggestion: `judged`'s signature changing between phases.

### Test Coverage

**Summary**: Strong criterion-to-test mapping and well-reasoned deliberate changes. The gaps were in the planner's decisions and in ordering rules.

**Findings**: major (high): no in-flight failure refusal test; no `_settle` ordering test. Minor: several failed repetitions; other conclusions; first OS in plan order; the waiter's `run_listed_for` guarded only indirectly; an in-flight `success` job settled; the fake's durations. Suggestion: contract assertions for `run_listed_for` and for in-flight state.

### Correctness

**Summary**: The logic holds, and the ordering and double-count hazards are handled. The remaining issues were edge cases.

**Findings**: minor (low): a job not completed in a completed run stays landing for good. Minor (medium): the alternation loop has no stated bound under a steady shortage; Phase 1's `judged` with no run; Phase 1's progress count before the refusal. Suggestion: an extra page at multiples of 100.

### Usability

**Summary**: Additive, quiet output with clear reason tokens. The new refusal's guidance and context were the weak point.

**Findings**: major (high): the dead-end remedy; blaming the candidate for a baseline failure. Minor: the missing run id; `runs` silent on the blocked slug; "landed" includes pending; raw conclusions hidden. Suggestion: the in-flight run keeps using runners.

### Documentation

**Summary**: Each phase updates the documentation in step, but some of the specified wording contradicted the plan's code.

**Findings**: major (high): the `--repetitions` exclusions; the API cost wording. Major (medium): the remedy. Minor: the `runs` detail rule; Phase 1's "in any run". Suggestion: the resumable-stop sentence.

### Performance

**Summary**: Careful about the cost that matters, which is API requests. What remained was small.

**Findings**: minor: in-flight paging missing from the stated cost; recomputation and linear lookup. Suggestion: completed runs re-read on every alternation step.

## Plan Changes After Pass 1

Every finding was addressed in the plan:

- The refusal's wording, its arm-specific reasons, the run id, the in-flight note and the absence of landed counts are recorded as decision 9.
- The README `--repetitions`, Failed repetitions (Phase 1 limited to completed runs, widened in Phase 2), API-requests and `runs` paragraphs and the `runs` docstring are rewritten; the resumable-stop sentence is kept apart.
- A new `repetition_job.py` holds an `int`-typed `repetition_job_name` and a matrix variant. The format is pinned as a contract with pushed history (decision 10).
- `RunJobs` indexes jobs by name. The judgement is split into a `RepetitionJobs` value object with named queries, and `AttemptRepetitions.judged(branch, plan, run)` / `unlisted(...)` keep the same signatures from Phase 1. There is one outcome per repetition, with `ATTEMPT_NOT_LANDED`. `job` and `conclusion` appear only on reasoned outcomes. `InFlightJobsNotReadError` enforces decision 3. Repetitions are judged once, in `ArmHistory.of`.
- `run_for` = `_with_in_flight_jobs(_classified(...))`; no flag is passed.
- `AwaitingRuns` and `PushedAlternating` carry `settled_besides_awaited` from one `_settled_besides`, and `_settle` substitutes `judged.settled`.
- `_settle` reads as named steps: judge, refuse, report, `_require_landed`. In Phase 1 the refusal now comes before the progress lines.
- A job not completed in a completed run is `cancelled` with its raw status (decision 11). The alternation's end under a steady shortage is stated and tested (decision 12). Raw conclusions are printed beside the reason (decision 6). Pending repetitions are shown as `(<k> pending)`, and `runs` ends with a line saying the push refuses the slug.
- The `RunScript` default uses `field(default_factory=dict)`, and the fake keeps job durations.
- New tests: in-flight failure refusal; `_settle` ordering for a cancelled run waited on; several failures; other conclusions; plan order; the waiter barred from `run_for`; in-flight `success` settled; in-flight state kept; `run_listed_for` matching `run_for`; in-flight paging; no-run judgement; the alternation ending at exit 75.
- Remembering completed runs across push steps is recorded under What We're NOT Doing as a follow-up.


## Re-Review (Pass 2) — 2026-12-23T01:48:52+00:00

**Verdict:** COMMENT

All seven lenses were re-run, since each had findings in pass 1. After
deduplication there are no critical findings, 1 major, 14 minor and 5
suggestions. One major is below the threshold of 3, so the verdict is
COMMENT.

### Previously Identified Issues

- 🟡 **Documentation / Usability**: The refusal remedy could never unblock the slug — Resolved
- 🟡 **Usability**: The refusal blamed the candidate for a baseline failure — Resolved
- 🟡 **Documentation**: `--repetitions` dropped decision 5's exclusions — Resolved
- 🟡 **Documentation**: The API-cost wording said a push reads gate reasons — Resolved
- 🟡 **Code Quality**: `judged` concentrated too many branches — Resolved
- 🟡 **Test Coverage**: No in-flight failure refusal test — Resolved
- 🟡 **Test Coverage**: No `_settle` ordering test — Resolved
- 🔵 **Architecture / Code Quality**: `jobs=None` meanings — Partially resolved (`InFlightJobsNotReadError` enforces the dangerous case; `None` still covers successful and failed-to-start runs)
- 🔵 All other pass-1 minor findings and suggestions (architecture, code quality, test coverage, correctness, usability, documentation, performance) — Resolved

### New Issues Introduced

- 🟡 **Test Coverage / Correctness**: The progress-line tests are split across the wrong phases — Phase 2's decision-12 test asserted `cancelled` detail that only Phase 3 adds, and nothing in Phase 2 pinned `_settle`'s switch from the gate-passed sum to the judged sum.
- 🔵 **Documentation / Correctness**: The README said polling and listing a run cost one request each, contradicting the plan's own test for a completed `failure` run.
- 🔵 **Documentation**: The `--repetitions` sentence "re-running any push of a slug resumes it" was not updated.
- 🔵 **Documentation**: The work item still carried the replaced remedy and the candidate-only reason.
- 🔵 **Performance / Usability**: Ending a shortage-bound alternation at the request limit spends the shared hourly budget, the exit-75 advice repeats the loop, and the README still says a cancelled run stops it.
- 🔵 **Architecture / Code Quality**: `AttemptStanding.LANDED` no longer means landed; `AttemptStanding.counts` is left dead.
- 🔵 **Architecture / Code Quality**: The kind of error `InFlightJobsNotReadError` is goes unstated.
- 🔵 **Code Quality**: `RepetitionOutcome.conclusion` also holds a status.
- 🔵 **Code Quality**: "Landing" and "pending" name the same repetition state.
- 🔵 **Code Quality**: `unlisted(..., pending: bool)` is a flag argument that repeats the patience rule.
- 🔵 **Code Quality**: Each outcome repeats attempt-level data, and its fields are filled by convention.
- 🔵 **Test Coverage**: Criterion 9 passes even if `_settle` never refuses.
- 🔵 **Test Coverage**: The decision-12 test has a loose assertion and a hand-calibrated seed.
- 🔵 **Correctness**: The `success`-run shortcut ignores a job-level `continue-on-error` or `if:` on the job under test.
- 🔵 **Correctness**: `judged` did not say what a `NOT_LANDED` run with no jobs read gives.
- 🔵 Suggestions: the refusal could print the command that starts a new slug (usability); the two `judged` methods differ, and `RepetitionJobs.judged` lacks the attempt identity (code quality); `_jobs_of` returns (record, endpoint) pairs (code quality); the counted-once test is labelled red-first but passes before the change, and its script wiring is unstated (test coverage); no `runs` test for a cancelled run with a failed repetition (test coverage).

### Assessment

The plan is now in good shape: every pass-1 major is resolved, and the one
new major is about which phase a test sits in, not about design. Every
pass-2 finding was then addressed in the plan, as listed below. Because
the iteration stops at COMMENT, these last edits have not been re-reviewed.

### Plan Changes After Pass 2

- Phase 2's decision-12 test now asserts only the counts and the
  request-limit refusal (exit 75, not a budget refusal), with a seed derived
  from a rehearsal and an exact push count. A new Phase 2 test pins
  `baseline 0` on the progress line after a gate-passed run with a
  cancelled repetition. The `cancelled`/job tokens moved to Phase 3.
- Criterion 9 also asserts that no progress line was printed for
  candidate/1's run. The counted-once test is labelled a guard, with its
  completion scripted through `world.github.scripts`. A `runs` test covers
  a cancelled run with a failed repetition: only `; not landed: ...`, with
  no count.
- Decision 12 now states the spent shared budget, and the Phase 3 README
  sentence tells the operator not to re-run until runners are available. The
  follow-up covers the shortage case.
- Decision 13: the generator removes job-level `continue-on-error` and `if:`
  from the job under test, so a `success` run means every repetition job
  succeeded. Phase 1 §1a has a generator test for it.
- Decision 14: `AttemptStanding` stays as the run's settlement, because
  renaming its members would rewrite tests that PP-1052 touched.
  `AttemptStanding.counts` is deleted.
- Decision 15 and `ExperimentSettings.new_slug_command`: the refusal ends
  with the first-push command for a new slug. A test asserts its `--job` and
  `--os` tokens.
- `RepetitionStanding.LANDING` became `PENDING`, the one word for a
  repetition that counts but has not settled.
- `RepetitionOutcome` is now `(repetition, standing, job: RepetitionJob |
  None)`, built through `reasoned`/`unreasoned`, with `RepetitionJob(name,
  observed)`. The attempt identity (branch, run id, in flight) lives once on
  `AttemptRepetitions`, and `ArmHistory.failed_attempts` replaces
  `failed_repetitions`.
- `unlisted(pending=...)` became `awaiting_listing` and `never_listed`,
  chosen from the `AttemptStanding` already worked out.
  `RepetitionJobs.judged` became `verdict()`.
- `InFlightJobsNotReadError` subclasses `RuntimeError`, outside the refusals
  and `_refusals()`.
- A `NOT_LANDED` run with no jobs read gives every repetition
  `ATTEMPT_NOT_LANDED`; a `startup_failure` test row covers it.
- `_jobs_of` checks the gate's id on the page where it is found and returns
  the `RunJobs` and the gate id.
- README: the polling and listing cost now includes completed non-success
  runs; the `--repetitions` resume sentence names the failed-repetition
  exception and the newly resumable cases; "a run is cancelled" became "a
  run is cancelled as a whole".
- The work item is amended for decision 9 (the slug cannot be pushed, fix
  then start a new slug, a reason for each arm).

## Re-Review (Pass 3) — 2026-12-23T01:57:02+00:00

**Verdict:** COMMENT

A focused pass over only the sections the coordinator's decisions changed:
decision 12 now stops the push under a lasting runner shortage instead of
running on until the request limit refuses. Decisions 13 and 14 were
accepted as they stood. The correctness, test-coverage and usability lenses
ran. They found 2 majors, 6 minors and 4 suggestions, all addressed in the
plan below.

### Previously Identified Issues

- 🔵 **Performance / Usability**: A shortage-bound alternation spent the shared hourly request budget — Resolved (the push now stops after 2 waits in a row lost to cancellation, exit 75)

### New Issues Introduced

- 🟡 **Test Coverage**: The bounded-request test compared targets 5 and 50, which take the same path with or without the stop, so it could not fail.
- 🟡 **Usability**: "Re-run once runners are available" gave no way to tell when that is. The README's generic exit-75 advice also invited a retry loop through the shortage.
- 🔵 **Correctness**: The streak took one wait's attempts in arm order and counted attempts that ran side by side as "in a row". The message assumed exactly 2.
- 🔵 **Correctness**: Decision-6 conclusions such as `action_required` count as cancelled, but the stop's lines dropped the observed conclusion.
- 🔵 **Test Coverage**: The cancelled-run guard test could not fail. No Phase 2 test showed the last run's progress line coming before the stop.
- 🔵 **Usability**: The resume clause broke the refusals' "re-running continues the experiment" voice. The lines repeated the repetition number and differed from the progress lines. "Cancelled" was ambiguous between a whole run and its jobs in the exit-code lists. The `push` docstring did not scope the stop to macOS pushes that wait.
- 🔵 Suggestions: "the same repetition" is really the owed one under a new number; the progress-line assertion should name `landed repetitions`; Phase 3's sentence overstated what one `cancelled` line means; the manual criterion should check the resume line's shape.

### Assessment

The stop is sound and sits in the right phase, test-first. Every pass-3
finding has been addressed, as listed below. These last edits have not been
re-reviewed.

### Plan Changes After Pass 3

- The bounded-request test now rehearses the requests up to the stop and
  seeds the record so that exactly those fit under the limit. The push must
  stop with the shortage refusal, the record must end at exactly the limit,
  and without the stop the request limit refuses.
- `CancellationStreak` counts waits, not attempts. The attempts one
  `_settle` settles are lost together only if every one is lost. The
  threshold is `CANCELLED_WAITS_BEFORE_STOPPING = 2` (under alternation, 2
  attempts). A new test covers one wait over two in-flight attempts. The
  message names every branch in the streak.
- Each line of the stop's message reads `<branch> run <id>: rep <n>
  cancelled (<job>)`, with the observed conclusion in brackets when it is
  not `cancelled`. A history row counts `action_required` as lost.
- The message, README and docstring say how to tell runners are back
  (`gh run list --status queued`). They say a re-run starts the count
  afresh and stops again after at most 2 more attempts, and the message
  ends "once runners are available, re-running continues the experiment:".
  Exit codes gains a no-retry-loop caveat, and "a cancelled run" becomes "a
  run cancelled as a whole".
- The cancelled-run guard test was dropped. The stop test now asserts that
  baseline/2's progress line came before the refusal.

---
*Review generated by /accelerator:review-plan*
