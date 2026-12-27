---
type: "pr-review"
id: "343-review-1"
title: "[PP-1072] Remove the experiment harness's daily macOS job-hours limit"
date: "2026-12-25T13:35:54+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:343"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "documentation", "compatibility"]
review_number: 1
pr_number: 343
tags: ["ci-experiment", "budget-gate"]
last_updated: "2026-12-25T13:35:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #343 - [PP-1072] Remove the experiment harness's daily macOS job-hours limit

**Verdict:** COMMENT

The removal is clean. Every reference to the limit is gone, the remaining checks and their thresholds are unchanged, the gate closure's module set is the same as `main`'s, and the replacement tests do exercise the old scenario (a 12-hour macOS job from midnight to `NOW` on the gated day). Two things matter more than the tidy-up. First, the remaining rules only protect real work at admission time, and the 4-hour limit was the only thing that split a long off-peak macOS pair into alternation, which re-checks the gate between repetitions. Second, while old and new bases coexist, old runs rejected for the retired limit are misreported. Smaller items: fetching and parsing that only the removed accounting needed is still in place, and the README does not say which slugs keep the old rule.

### Cross-Cutting Themes

- **The rules guard admission, not occupancy** (flagged by: safety, documentation): every remaining rule is checked when an attempt is pushed and once more in the run's single `experiment-gate` job. Nothing ever pre-empts an experiment that is already running. Without the hours limit, a long off-peak macOS pair runs as one multi-repetition block on 2 macOS runners. The README line "the other rules already keep macOS runners for real runs" reads as an ongoing guarantee.
- **Retired gate title during the changeover** (flagged by: compatibility, correctness, architecture, documentation, test-coverage): `GateReason.from_title` no longer recognises `DAILY_MACOS_JOB_HOURS`. In the `runs` report the attempt degrades to NO_VERDICT. In a push, the attempt is awaited before `HarnessDiffersError` can fire, so the push reports a possible "harness defect".
- **Leftovers from the accounting** (flagged by: code-quality, correctness, architecture, test-coverage): `ListedJob`/`JobRecord` timestamps, `may_hold_jobs_counted_on`, and fetching the jobs of finished experiment runs no longer feed any rule.
- **Base-dependent rules are not documented** (flagged by: documentation, correctness, architecture): slugs from older bases keep the 4-hour limit. Their old gate also counts every experiment run's macOS hours in the repository, including new-base runs that are no longer capped.

### Tradeoff Analysis

- **Throughput vs runner availability**: pairing long macOS experiments off-peak is the point of the change, since it fixes the E1 stall. Leaving a yield point in place (a cap on how long a paired macOS block may run, or cancelling in-flight experiment runs when a real macOS job appears) gives up a little throughput to keep the guarantee the README describes. This is a design call for you. Either add a yield point, or reword the README so it states the guarantee that actually holds.

### Strengths

- ✅ The limit, its `Budget` field, its check, the private helpers, `ExperimentRunPlan.macos_job_hours` and `ListedJob.is_unfinished` are all removed together. No orphaned imports remain, and `MACOS_LIMITS` is removed rather than shrunk to one element.
- ✅ The gate closure's module set is unchanged: `gate.py` still imports `actions_state` directly. The changed closure modules (`budget`, `actions_state`, `run_plan`) make `HarnessDiffersError` refuse old-base slugs, so the push pre-check and the gate never apply different rules.
- ✅ The real-work protections are untouched and still pinned by tests that use `_only(...)`: `MACOS_CONCURRENCY` (1 at peak, 2 off-peak), `REAL_MACOS_JOB`, `REAL_JOB_QUEUED` and `BUSY_PIPELINE`. Alternation at peak or with another macOS run in flight is kept.
- ✅ The replacement tests really cover the old limit's scenario. The 12-hour job falls on the gated UTC day, and the 11-hour and 180-minute schedule cases fail against both the old 4-hour rule and the 12-hour alternative.
- ✅ Unknown annotation titles fall back safely, with no crash, and the PR notes say so openly.
- ✅ The docs (README, PP-1014 and the four loop items) are updated in step, and no help text still mentions job-hours.

### General Findings

- 🔵 **Safety**: experiment jobs now press against the plan's macOS concurrency (typically 5 for Free and Team) at any time of day. Any 30-minute lull in real runs, during working hours included, can start a block of any length. A PR alone needs about 4 macOS jobs at once.
- 🔵 **Code Quality**: once the timestamps go, `GhActions.records`' lookback to the previous day may no longer be needed. Check one case first: a run in `waiting` status created yesterday is found only by the `created` listing, because the status listings cover only `queued` and `in_progress`.

## Inline Comments

### `tasks/ci_experiment/schedule.py:76-78` — Long off-peak macOS pairs hold 2 runners for hours with no point where they give way to real runs
**Severity**: major | **Confidence**: medium | **Lens**: Safety + Documentation

🟡 **Safety** (with **Documentation**)

Only `MACOS_CONCURRENCY` can split a pair now. Off-peak, after 30 minutes with no real-run activity, both arms therefore push their whole shortfall as one run each. macOS defaults to `max_parallel=1` (`design.default_max_parallel`), so the repetitions run one after another, and a pair holds 2 macOS runners for about repetitions × timeout. The budget is checked at push time and once in the run's single `experiment-gate` job. Later repetitions are never re-checked, and nothing cancels an in-flight experiment when a real run arrives. Before this PR, the planned-hours part of the removed check (`timeout × macos_count`) was what sent long pairs into alternation, and alternation re-runs the gate between single-repetition attempts. `test_off_peak_a_long_macos_pair_is_still_pushed_together` shows such a block is now admitted.

**Impact**: a PR (around 4 macOS jobs) or a `main` run with its darwin release jobs that arrives mid-block queues behind up to 2 experiment jobs for hours. `REAL_MACOS_JOB` and `REAL_JOB_QUEUED` stop only *new* experiments. The README line "the other rules already keep macOS runners for real runs" (tasks/README.md:2254) states a guarantee that holds only at admission.

**Suggestion**: restore a yield point without any daily accounting. Options:

- alternate when the pair's planned macOS duration exceeds a short window, such as an hour;
- cap the repetitions in each paired macOS attempt;
- have the 30-second poll cancel the slug's in-flight macOS run when `REAL_MACOS_JOB` or `REAL_JOB_QUEUED` becomes breached. Cancelled repetitions are owed again anyway.

If you choose none of these, reword the README to say the rules pause *new* experiments and a running one keeps its runners until it ends.

---

### `tasks/ci_experiment/budget.py:18` — Retired DAILY_MACOS_JOB_HOURS title is misreported as a harness defect during a push wait
**Severity**: minor | **Confidence**: high | **Lens**: Compatibility + Correctness + Architecture + Documentation + Test Coverage

🔵 **Compatibility** (with **Correctness**, **Architecture**, **Documentation**, **Test Coverage**)

Removing this member takes the title out of the vocabularies `GateReason.from_title` reads. In `push.py`, `_push_step` returns `AwaitingRuns` for an in-flight attempt *before* `require_admissible` runs, and `require_admissible` is where `HarnessDiffersError` is raised. So a new-harness push on an old-base slug first waits for that slug's in-flight attempt. If the attempt's own (old) gate rejects it for `DAILY_MACOS_JOB_HOURS` alone, `_require_landed` raises `GateReachedNoVerdictError`, whose message says the gate failed "without naming a reason … a harness defect fails every attempt the same way". The real fix, `HarnessDiffersError`, only appears on the next run. If the old gate gave other reasons as well, the macOS one is silently left out. The `runs` report and the README's NO_VERDICT text ("failed without naming any reason") have the same problem.

**Suggestion**: keep retired reasons readable without enforcing them, for example a small `RetiredBudgetLimit` enum in `_VOCABULARIES`, classed as transient. Alternatively, call `_require_the_running_gate` before returning `AwaitingRuns`, so a push from the wrong base refuses before it waits. Either way, add a `test_runs.py` case that feeds `gate_reasons` a `DAILY_MACOS_JOB_HOURS` annotation, both on its own and beside `DAILY_RUNS`.

---

### `tasks/ci_experiment/actions_state.py:55-56` — Fetching and parsing that only the removed accounting needed are still in place
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality + Correctness + Architecture

🔵 **Code Quality** (with **Correctness**, **Architecture**)

Nothing in production reads `ListedJob.started_at`/`completed_at` (or the `JobRecord` copies) any more. Even so, `JobRecord.from_api` still parses them strictly through `_optional_moment`, and that can raise `MalformedRecordError` on the gate's admission path. `RunRecord.may_hold_jobs_counted_on` still fetches the job list of every *completed* experiment run updated today, but a finished run now contributes only its `created_at` (to `DAILY_RUNS`), and `plan_or_worst_case` is read only for in-flight runs. The predicate's name also describes a rule that no longer exists.

**Impact**: each gate and pre-check makes one extra jobs request for every experiment run finished today, and none of them changes a verdict. On a long experiment day this pushes the gate towards the API-request limit, and with it `COULD_NOT_READ_GITHUB`. These modules are already in the changed gate closure, so tidying them here costs no extra slug compatibility.

**Suggestion**: fetch jobs only for in-flight runs, rename or drop `may_hold_jobs_counted_on`, and remove the two timestamps along with the test plumbing that only builds them: `_finished_macos_job`'s timings and `push_world.repetition_job(started_at=, completed_at=)`.

---

### `tasks/README.md:2253-2255` — Say which slugs keep the 4-hour limit, and that they share it with new-base runs
**Severity**: minor | **Confidence**: high | **Lens**: Documentation + Correctness + Architecture

🔵 **Documentation** (with **Correctness**, **Architecture**)

The paragraph now says macOS job-hours are not limited, with no qualification. A slug begun from an earlier base must be pushed from a workspace at that base (`HarnessDiffersError`), so it keeps the 4-hour rule. Today only the PR description says so. It is also stricter than "keeps its own 4 hours". The old gate's `_macos_job_hours_on` summed every experiment run in the repository that day, so it now counts new-base runs too, and those are no longer capped. Once new-base macOS experiments pass about 4 hours in a UTC day, every old-base macOS attempt is refused until midnight UTC: the same stall this PR fixes.

**Suggestion**: add a sentence in the style of the probe and job-token transition sections, for example: "A slug begun from a base that still limits macOS job-hours keeps that limit, and counts every experiment's macOS hours against it; start a new slug to drop it." The same applies to E1.

---

### `tasks/ci_experiment/schedule.py:71-74` — Nothing pins that only the macOS concurrency reading splits a pair; the scheduler owns that knowledge
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage + Architecture + Code Quality

🔵 **Test Coverage** (with **Architecture**, **Code Quality**)

No test has an off-peak macOS pair breach a non-macOS limit (for example 24 runs already today) and still expect `PAIRED`. The one off-peak `ALTERNATING` case breaches `MACOS_CONCURRENCY` and `RUNS_IN_FLIGHT` together, so it cannot tell the two apart. Dropping or widening this filter would fail no test. The scheduler also now picks one enum member out of the gate's full reading list. With `MACOS_LIMITS` gone, nothing in `budget.py` says which limits make a pair split.

**Suggestion**: add `schedule_policy(_pair("macos-latest"), <24 runs today>, NOW) is Schedule.PAIRED`. Consider moving the question onto the gate, for example `gate.exceeds_macos_concurrency(state, paired, now)` alongside `macos_job_limit`.

---

### `tests/unit/tasks/ci_experiment/test_push.py:1236-1247` — No push-level replacement for the 'macOS hours already used today' scenario
**Severity**: suggestion | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

`_three_and_a_half_macos_hours_used` was the end-to-end trigger for the old limit, and it is gone. The new test covers only a long *planned* pair in an empty world. The incident behind this PR, E1 stalling after about 4 hours of use with nothing real queued, is now covered only at unit level, where `ListedJob` values are built directly.

**Suggestion**: add a push test that seeds `world.github` with a completed experiment run holding several hours of finished `macos-latest` jobs from earlier today, and assert that `push_experiment(_macos_request(), ...)` returns `PushedPaired`.

---

### `tests/unit/tasks/ci_experiment/test_budget.py:258-267` — Peak 'long day' test adds little over the existing peak test
**Severity**: suggestion | **Confidence**: low | **Lens**: Test Coverage

🔵 **Test Coverage**

This is `test_a_peak_state_refuses_a_second_macos_job` with a finished 12-hour run added. With the limit gone from the enum, `_only` can no longer be broken by the removed rule, and the test no longer checks the concurrency detail.

**Suggestion**: assert `"2 against a limit of 1" in breach.detail`, which proves the finished run does not count towards concurrency. Or fold the long-day state into the existing peak test as a parametrised case.

---

## Per-Lens Results

### Architecture
**Summary**: The removal fits the structure. The gate closure's module set is unchanged, and the changed closure modules (budget, actions_state, run_plan) make HarnessDiffersError refuse old-base slugs, which is the designed tradeoff. Minor: the scheduler now decides which limits are macOS-scoped; retired titles become unreadable; ListedJob parses timestamps nothing reads.
**Comments**: schedule.py:74 (merged into the scheduler comment); budget.py removed member (merged into the retired-title comment); actions_state.py:55-56 (merged).
**General Findings**: suggestion: state in the README that budget rules follow the slug's base (merged into the README comment).

### Code Quality
**Summary**: The removal in budget, commands, run_plan and schedule is clean. The data-collection side of the removed accounting remains: GhActions.records' job fetching for completed experiment runs, may_hold_jobs_counted_on, and the ListedJob/JobRecord timestamps.
**Comments**: actions_state.py:55-56 dead fields (merged); test_budget.py long-day fixtures (folded into the actions_state comment); schedule.py:71-75 reading filter (merged into the scheduler comment).
**General Findings**: major, downgraded to minor and merged into the actions_state comment: leftover job fetching. Recorded as a general note: the previous-day lookback caveat for `waiting` runs.

### Test Coverage
**Summary**: The replacement tests really exercise the old scenario, and the other macOS protections stay pinned. Gaps: nothing pins the concurrency-only filter, the push-level used-hours scenario is gone, and legacy annotations are covered only generically.
**Comments**: schedule.py:71-77 (merged); test_push.py:1236-1247; test_budget.py:258-267.
**General Findings**: legacy DAILY_MACOS_JOB_HOURS annotation test (merged into the retired-title comment); leftover timing plumbing in push_world (merged into the actions_state comment).

### Correctness
**Summary**: The limit is removed cleanly, and experiments still cannot take every macOS runner at once (the cap is still 1 at peak and 2 off-peak, and REAL_MACOS_JOB is kept). The findings concern the changeover window and leftover fetching.
**Comments**: actions_state.py:55-56 leftover fetching (merged); old-base slugs starved by new-base hours (re-anchored from an invalid budget.py line to the README comment).
**General Findings**: a push awaits before the harness-identity check and reports a spurious NO_VERDICT (merged into the retired-title comment).

### Safety
**Summary**: The real-work rules are untouched, but they are checked only at admission, and nothing pre-empts a running experiment. The hours limit was the only thing that split long off-peak macOS pairs into alternation.
**Comments**: schedule.py:71-78, major; README:2253-2257 admission-only claim (merged into the major comment).
**General Findings**: experiments now press on the plan's macOS concurrency all day (kept as a general finding).

### Documentation
**Summary**: The docs are updated consistently, with no stale mentions in code or help text. Gaps: the README omits that old-base slugs keep the limit; the NO_VERDICT text is inaccurate for retired titles; "already keep" overstates the guarantee.
**Comments**: README:2251-2257 old-base slugs (posted); README:2253-2255 claim (merged into the major comment).
**General Findings**: NO_VERDICT wording (merged into the retired-title comment); PP-1015's evidence cites a deleted test (dropped: PP-1072 deliberately keeps PP-1015 as history).

### Compatibility
**Summary**: Mostly safe. The old harness never sees a title it does not know, and HarnessDiffersError correctly refuses old-base slugs. Gap: the push awaits before that check, and a DAILY_MACOS_JOB_HOURS-only rejection then surfaces as a harness-defect NO_VERDICT.
**Comments**: budget.py:18 LEFT (posted, merged).
**General Findings**: the PR note covers the runs report but not the push-wait path (merged).

---
*Review generated by /accelerator:review-pr*
