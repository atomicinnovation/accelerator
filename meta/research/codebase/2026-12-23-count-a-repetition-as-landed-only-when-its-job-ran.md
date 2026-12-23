---
type: "codebase-research"
id: "2026-12-23-count-a-repetition-as-landed-only-when-its-job-ran"
title: "How the CI experiment harness classifies runs and counts landed repetitions"
date: "2026-12-23T00:40:13+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-aeztay"
parent: "work-item:draft-aeztay"
relates_to: ["codebase-research:2026-12-22-PP-1052-count-a-topped-up-attempt-once", "codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
topic: "How the CI experiment harness classifies runs and counts landed repetitions"
tags: ["research", "codebase", "build-system", "ci", "experiments", "ci-experiment"]
revision: "50953c1dee1d1499337dbc82521af0d944fb1666"
repository: "accelerator"
last_updated: "2026-12-23T00:40:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the CI experiment harness classifies runs and counts landed repetitions

**Date**: 2026-12-23T00:40:13+00:00
**Author**: Toby Clemson
**Git Commit**: 50953c1dee1d1499337dbc82521af0d944fb1666
**Branch**: harness-landed (jj workspace)
**Repository**: accelerator

## Research Question

For the bug work item
`meta/work/drafts/draft-aeztay-count-a-repetition-as-landed-only-when-its-job-ran.md`:

- How does the experiment harness classify an attempt's run?
- How does it count landed and settled repetitions? The code in scope is
  `RunTracker._classified`, `standing_of`, `ArmHistory.landed_repetitions` and
  `settled_repetitions`, `_settle` and its progress line, and `runs_with`.
- What per-job data do GitHub's API and the existing fakes expose for
  repetition jobs?
- How do the refusal path and exit codes work?
- What test seams does each acceptance criterion need? This includes
  PP-1052's real-jj fixtures.

## Summary

- **The run's verdict stands in for every repetition.** The harness reduces a
  run to one `AttemptRunState`, and the gate job alone decides it.
  - `RunTracker._classified` (`tasks/ci_experiment/runs.py:212-249`) reads the
    run's jobs only to find the gate job (`_gate_job_of`, `runs.py:251-267`).
  - `_gate_job_of` stops paging once it finds the gate job, and it never looks
    at a repetition job.
  - `standing_of` (`history.py:198-209`) maps `GATE_PASSED` to `LANDED`.
  - `ArmHistory` (`history.py:129-143`) then adds
    `len(plan.repetitions.repetitions)` for every attempt that counts.
  - `_settle` (`push.py:421-443`) works the same sum out again from
    `AttemptRunState.GATE_PASSED`.
- **The fix needs a per-repetition outcome.** It should be carried on the
  classified run, or derived next to it, and summed by both `ArmHistory` and
  `_settle`, so that neither works the count out separately.
- **The jobs listing has every field the fix needs.** Checked live on
  2026-12-23 against runs 51145425368, 51114887796 and 50941781142:
  - Each repetition job is named `<slug> / <arm> / <os> / rep <n>`. Its
    `status` and `conclusion` are reliable, and `runner_name` is `""` or
    `null` when no runner picked it up.
  - When the gate fails, the matrix appears as one `skipped` job with the
    unexpanded name `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`.
  - For a run that is not `success`, the listing `_gate_job_of` already reads
    holds the repetition jobs.
- **The fakes need extending.**
  - `FakeGitHub._repetitions_of` (`push_world.py:356-380`) gives every
    repetition job the default name `"a job"` and the conclusion `success`.
  - `FakeGitHub.start_run(..., gate_conclusion=...)` (`push_world.py:382-409`)
    seeds only the gate job, with no repetition jobs at all.
  - `RunScript` (`push_world.py:291-298`) has no per-repetition conclusions.
- **Existing tests rely on the defect.** Each pins "a run concluded `failure`
  whose gate passed is landed":
  - the `GATE_PASSED` row of
    `test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`
    (`test_runs.py:272-301`);
  - the last `LANDING_STATES` row (`test_push.py:958-966`) and the test built
    on it, `test_landed_repetitions_follow_each_attempts_run`
    (`test_push.py:968-1002`);
  - the `_runs_world` candidate/1 attempt and its expected
    `candidate: 7 landed repetitions` (`test_commands.py:365-447`).

  None of them seeds repetition jobs, so after the fix they would read each
  repetition as `missing`.
- **A refusal exits by its class.**
  - A failed-repetition refusal should subclass `ChangeRequiredError`, which
    `commands.refused` (`commands.py:166-171`) maps to exit 1.
  - `test_every_refusal_class_is_exercised_by_the_exit_code_test`
    (`test_commands.py:255-256`) forces any new refusal class to be added to
    `_refusals()` (`test_commands.py:120-252`).
- **PP-1052's tests survive the counting change.**
  `a_top_up_also_named_on_git` (`jj_experiment.py:248-273`) seeds runs
  concluded `success`, which need no jobs listing.
  - The `runs` output requirement is a risk. It asks the output to show, "for
    each attempt whose gate passed, how many of its repetitions landed".
    `test_runs_lists_a_top_up_also_named_on_git_once` asserts the exact
    attempt lines (`test_commands.py:475-480`), and the work item requires
    that test to pass unchanged.
  - Two ways through: the extra text appears only when a repetition did not
    land, or the work item is amended. See Open Questions.

## Detailed Findings

### Run classification (`tasks/ci_experiment/runs.py`)

- `AttemptRunState` (`runs.py:28-34`) has five values: `IN_FLIGHT`,
  `GATE_PASSED` ("gate passed"), `REJECTED`, `CANCELLED` and
  `FAILED_TO_START`. `AttemptRun` (`runs.py:37-43`) holds `id`, `status`,
  `conclusion`, `state` and `gate_job_id`. It holds nothing per repetition.
- `run_for` (`runs.py:158-177`) lists the runs for a branch, filters them to
  the experiment workflow path and head branch, takes the highest id and
  classifies it. `run_status` (`runs.py:179-184`) reads one run by id. The
  poller uses it.
- `_classified` (`runs.py:212-249`):
  - A run whose status is not `completed` → `IN_FLIGHT`, with no jobs request.
  - A completed run concluded `success` → `GATE_PASSED`, with no jobs request.
  - A completed run concluded `startup_failure` → `FAILED_TO_START`.
  - Otherwise it lists the jobs and looks for the gate job by its name,
    `gate_job_name(branch)`, which is
    `"<slug> / <arm> / gate / attempt <n>"` (`gate_job.py:30-31`).
    - No gate job → `FAILED_TO_START`.
    - Run concluded `cancelled` → `CANCELLED`. This is checked **before** the
      gate, so a cancelled run is never `GATE_PASSED`.
    - Gate `success` → `GATE_PASSED`. **The repetition jobs are never read.**
    - Gate `cancelled` → `CANCELLED`; any other gate conclusion → `REJECTED`.
- `_gate_job_of` (`runs.py:251-267`) pages through
  `repos/<repo>/actions/runs/<id>/jobs?per_page=100&page=N`. It returns as soon
  as a page holds the gate job, and stops when a page has fewer than 100
  jobs. To read every repetition, the loop must go on to the last page and
  not stop at the gate. For a run whose plan is under 100 jobs this adds no
  request.

### Standing and counting (`tasks/ci_experiment/history.py`)

- `AttemptStanding` (`history.py:85-94`) has four values: `LANDED`,
  `LANDING`, `PENDING` and `NOT_LANDED`. `.counts` is true for everything
  except `NOT_LANDED`.
- `standing_of` (`history.py:198-209`):
  - No run, pushed under `RUN_LISTING_PATIENCE` (5 min) ago → `PENDING`. No
    run after that → `NOT_LANDED`.
  - `IN_FLIGHT` → `LANDING`; `GATE_PASSED` → `LANDED`; anything else →
    `NOT_LANDED`.
- `ArmHistory.landed_repetitions` (`history.py:129-135`) sums
  `len(attempt.pushed.plan.repetitions.repetitions)` over the attempts that
  count. `settled_repetitions` (`history.py:137-143`) sums the same over the
  `LANDED` attempts.
  - Both are per-attempt, all-or-nothing. The fix needs a per-repetition sum.
  - A natural shape is for each `ArmAttempt` to expose the repetitions that
    landed and those that settled, each as a set of repetition numbers or
    their count.
- These depend on the standing:
  - `unsettled` (`history.py:145-152`, `LANDING` or `PENDING`) feeds
    `_awaited_before_macos_pushes`.
  - `pending_plans` (`history.py:174-180`) feeds the budget readings.
  - `lacking_toward` and `repetitions_toward` (`history.py:182-190`) plan the
    top-up from `landed_repetitions`.
  - `next_first_repetition` (`history.py:161-166`) is the highest repetition
    *ever pushed* + 1. Repetition numbers are therefore never reused, and the
    top-up of acceptance criterion 3 (1 landed of 1–5) plans 6–9 by
    construction once `landed_repetitions` is 1.
- A repetition is counted per *number*, not per (OS, number). `os_counts`
  (`run_plan.py:65`) gives every OS the same repetitions, so a plan on two
  OSes has two jobs for each repetition number. The work item assumes one
  job per repetition (see Open Questions).

### Push (`tasks/ci_experiment/push.py`)

- `push_experiment` (`push.py:216-228`) loops through these steps:
  - `_locked_push_step`, then `_push_step`.
  - When the step is `PushedAlternating` or `AwaitingRuns`, `_settle`, and
    then loop again.
  - Each loop rebuilds the histories from GitHub (`_history_of`,
    `push.py:469-475`, which calls `run_for` once per attempt).
- `_push_step` (`push.py:244-295`):
  1. Builds both arms' histories, then calls `_settings`.
  2. If a macOS attempt is unsettled and this is not a dry run, returns
     `AwaitingRuns`, whose `landed` is each arm's `settled_repetitions`.
  3. Computes `landed`, then `_next_attempt` per named arm, then
     `NothingToPush`, `require_admissible`, the schedule and the budget.
  4. A dry run returns `WouldPush`. Otherwise it pushes paired or
     alternating.

  The experiment-wide failed-repetition check belongs **right after the
  histories are built, before the `AwaitingRuns` return**. There it covers
  dry runs, both arms and the "found in recorded history" case, and it pushes
  nothing.
- `_pushed_alternating` (`push.py:362-396`) reports
  `pushed <branch> reps a-b; landed repetitions: <counts>` from
  `settled_repetitions`. `attempts_remain` uses `lacking_toward`.
- `_settle` (`push.py:421-443`):
  1. `waiter.wait_until_complete(...)`.
  2. `landed = dict(step.landed)` (settled counts from before), then
     `+= len(plan.repetitions)` for each awaited run in `GATE_PASSED`.
  3. Reports `"<branch> run <id> <state>; landed repetitions: baseline N,
     candidate M"` (`push.py:436-439`). Here `<state>` is the
     `AttemptRunState` string, for example "gate passed".
  4. Calls `_require_landed` for each run.

  The acceptance criteria want the gate outcome and the landed counts
  reported separately, the repetitions that did not land listed with their
  reasons, and a refusal when a repetition failed.
- `_require_landed` (`push.py:446-466`):
  - `CANCELLED` → `RunCancelledError` (exit 1).
  - `FAILED_TO_START` → `RunFailedToStartError` (exit 1).
  - `REJECTED` with a gate job → it reads the annotations and raises
    `attempt_rejected(...)` (exit 1 or 75).
  - `GATE_PASSED` returns, so the loop carries on and the next `_push_step`
    tops up.
  - A run concluded `cancelled` that holds a `failure` repetition
    (acceptance criterion 7) is classified `CANCELLED` today. The
    failed-repetition refusal must therefore be checked **before** the
    `RunCancelledError` branch, or that message wins.
  - After `_settle`, the loop's next `_push_step` would see the failure in the
    history anyway. Refusing inside `_settle` names it sooner.
- `alternating_arm` (`schedule.py:83-85`) picks the arm with fewer
  `landed_repetitions`. The corrected counts therefore change which arm
  alternates next.

### Polling (`tasks/ci_experiment/schedule.py`)

- `RunWaiter.wait_until_complete` (`schedule.py:140-158`) polls every 30 s
  through `run_status`. A run is complete once its state is not `IN_FLIGHT`.
- `RunTracking` (`schedule.py:51-56`) is the port that `push.py` and
  `runs_with` use (`run_for`, `run_status`, `gate_reasons`). Any new
  per-repetition data should come through it, for example as a field on
  `AttemptRun`, so that the fakes stay at the `gh api` level.
- **Cost:** the in-flight criteria (criteria 13 and 14) need the jobs of an
  *in-flight* run, which today costs one request. Listing the jobs on every
  in-flight read would double the requests of each 30 s poll.
  - `test_polling_counts_every_request_until_the_hours_limit`
    (`test_push.py:1293-1307`) asserts exactly 20 calls.
  - The `commands.runs` docstring says "one request per attempt"
    (`commands.py:341`), and the README's API budget is 1,000 requests an
    hour.
  - One way out: list the jobs of an in-flight run in `run_for`, which
    builds the history, but not in `run_status` while polling. The waiter
    only needs to know whether the run completed.

### `ci-experiment:runs` (`tasks/ci_experiment/commands.py`)

- `runs_with` (`commands.py:382-407`) prints, per arm, one line per attempt,
  `"<branch> reps a-b " + _run_line(...)`, and then one total per arm,
  `"<arm>: N landed repetitions"`, from `ArmHistory.of(...)`.
- `_run_line` (`commands.py:410-420`) prints `"no run yet"` or
  `"<id> <status> <conclusion|->"`. For a `REJECTED` run it adds the gate's
  reason titles.
  - The per-attempt landed count and the list of repetitions that did not
    land, with `cancelled`, `failed`, `skipped` or `missing`, belong here.
  - The command does not refuse on a failed repetition, so `runs_with` must
    not call the push's refusal.

### Refusals and exit codes

- The hierarchy (`refusals.py:1-32`):
  - `ExperimentRefusedError` has two branches: `TransientRefusalError` (exit
    75, `os.EX_TEMPFAIL`) and `ChangeRequiredError` (exit 1).
  - `GhRequestFailedError` and `GhRequestRejectedError` sit on those
    branches.
- `commands.refused` (`commands.py:166-171`) chooses the exit code by class.
  `push_with` (`commands.py:184-188`) wraps `push_experiment`. A dry run that
  raises refuses with the same code.
- `runs.py` has the run refusals: `RunCancelledError` (`runs.py:134-142`),
  `RunFailedToStartError` (`runs.py:145-150`), and
  `AttemptRejectedError` / `AttemptRejectedTransientlyError`
  (`runs.py:104-131`). Each message is built in its constructor. A new
  failed-repetition refusal fits beside them:
  - It is a `ChangeRequiredError`.
  - It names the attempt branch (`ci-experiment/<slug>/<arm>/<n>`), the
    repetition number and the job name.
- Two tests guard the exit codes:
  - `_all_refusal_classes()` (`test_commands.py:~100-117`) walks every
    subclass of `ExperimentRefusedError` across `tasks.ci_experiment`.
  - `test_every_refusal_class_is_exercised_by_the_exit_code_test`
    (`test_commands.py:255-256`) requires every class to have an instance in
    `_refusals()`.
  - `test_a_refused_push_exits_by_the_class_of_its_refusal`
    (`test_commands.py:259-...`) monkeypatches `push_experiment` to raise
    each instance and checks the exit code.
- The README's exit-code paragraph (`tasks/README.md:~1700-1715`) lists the
  refusals that exit 1. It should gain "a failed repetition".

### What GitHub exposes for repetition jobs (checked live, 2026-12-23)

Each run was read with `gh api repos/atomicinnovation/accelerator/actions/runs/<id>/jobs`:

- **Run 51145425368** (baseline 3) concluded `failure`.
  - Gate `e1-release-guard-macos / baseline / gate / attempt 3`: `completed`,
    `success`, `runner_name` "GitHub Actions 1000050850".
  - Repetition `e1-release-guard-macos / baseline / macos-latest / rep 3`:
    `completed`, `cancelled`, `runner_name` `""`, `started_at` 19:11:29Z,
    `completed_at` 19:26:30Z.
- **Run 51114887796** (baseline 2) concluded `failure`.
  - Gate: `failure`.
  - Repetition jobs: one job,
    `e1-release-guard-macos / baseline / ${{ matrix.os }} / rep ${{ matrix.rep }}`,
    `skipped`, `runner_name` `null`.
- **Run 50941781142** (baseline 1) concluded `success`. The gate and
  `... / macos-latest / rep 1` both concluded `success`, each with a runner.
- Every job carries `run_attempt`.
  - The jobs endpoint's default `filter=latest` lists only the latest
    attempt's jobs, which is the right view if a run is re-run in the GitHub
    UI.
  - `runner_name` is `""` on one job and `null` on another. The work item
    judges a repetition by its conclusion alone, so the field is not needed.
- `tasks/ci_experiment/actions_state.py` already parses the jobs listings
  (`JobPhase`, `ListedJob`, `_jobs_of`, `actions_state.py:30-60,249-257`),
  but only for the budget: phase, macOS label and timestamps. It keeps
  neither the name nor the conclusion. It would be the place to share a
  status constant (`COMPLETED`, `IN_PROGRESS` and `QUEUED_STATUSES` are
  defined there), not the place to model a repetition.
- The repetition job name comes from `name_by_repetition`
  (`generator.py:248-262`), as
  `f"{slug} / {arm} / ${{{{ matrix.os }}}} / rep ${{{{ matrix.rep }}}}"`, so
  matching a listed job to a repetition means parsing
  `<slug> / <arm> / <os> / rep <n>`. A parser next to `gate_job_name`, or a
  name-for-(os, rep) function, keeps the format in one place.

### Test seams

#### Fakes (`tests/unit/tasks/ci_experiment/actions_api.py`, `push_world.py`)

- `job_record(status, labels, created_at, *, started_at, completed_at, name="a job", job_id=1, conclusion)`
  (`actions_api.py:76-96`) has no `runner_name` field. A field would be
  needed only to exercise "with or without a runner name" in criteria 1, 2
  and 11.
- `FakeActionsApi` answers runs, jobs (`jobs: dict[run_id, list[job]]`),
  workflows and annotations from plain dicts, so a test can seed any job
  list directly. `test_runs.py` does this (`_gate`, `_repetition` at
  `test_runs.py:250-270`; `_repetition` is already named
  `"aa-check / candidate / ubuntu-latest / rep 6"`).
- `FakeGitHub` (`push_world.py:301-409`):
  - `start_run(branch, commit, *, status, conclusion, created_at, gate_conclusion, gate_name)`
    seeds the gate job only.
  - The **history-level** criteria (1–8, 10–12, 18) need a way to seed
    repetition jobs with chosen conclusions and statuses, named by repetition,
    or to omit one. One option is a `repetitions=` argument mapping a
    repetition number to a conclusion or status. Another is a helper that
    appends `job_record`s with the right names.
  - The in-flight criteria (13, 14) need a jobs listing on a run whose status
    is `in_progress`. Today the fake serves `self.jobs[run_id]` whatever the
    run's status, so seeding is enough once production reads it.
- `RunScript` (`push_world.py:291-298`) has `polls_in_progress`,
  `conclusion`, `gate` and `annotations`. `_progress` (`push_world.py:334-354`)
  writes the gate job and `_repetitions_of`'s jobs when the script completes.
  - The **alternating-push** criteria (9, 17) need `RunScript` to carry
    per-repetition conclusions.
  - They also need `_repetitions_of` to name each job
    `<slug> / <arm> / <os> / rep <n>`. Today every job is `"a job"`, so once
    production matches by name, every scripted run concluded `failure`
    would read as `missing`.
  - A script for a run concluded `success` can keep all-success
    repetitions.
- `World.seed` (`push_world.py:458-487`) lands an attempt with a chosen
  `pushed_at`. Together with `start_run`, it gives the 13-attempt Context
  fixture (criterion 18).
  - Each E1 attempt carries one repetition, numbered as the attempt, on
    `macos-latest`.
  - The design must be macOS, or `generated_workflow` must accept the OS.

#### Existing tests that change

- `test_runs.py:272-301`: replace the `GATE_PASSED` row, as criterion 5
  requires.
- `LANDING_STATES` (`test_push.py:958-966`) and
  `test_landed_repetitions_follow_each_attempts_run`
  (`test_push.py:968-1002`): the test expects candidate/8 reps 8-11, from 3
  counted attempts against a target of 7. The
  `{"conclusion": "failure", "gate": "success"}` row no longer lands, so the
  planned range moves. Either seed a `success` repetition job, or recompute
  the expectation.
- `test_runs_lists_each_attempt_then_each_arms_landed_repetitions`
  (`test_commands.py:409-447`): candidate/1 (reps 1–5, run concluded
  `failure`, gate passed) falls from 5 landed to 0, so the expected total
  falls from `candidate: 7` to 2 if its repetition jobs stay unseeded. Its
  request count `5 + 3 + 2` holds only if no request is added for runs that
  are in flight or have no run.
- `test_history.py:67-104` parametrises the run-state → standing mapping.
  It stays valid only if the attempt-level standing survives beside the
  per-repetition counts.
  - No test exercises `ArmHistory.landed_repetitions` or `settled_repetitions`
    directly.
  - They are covered only through the `runs_with` totals, top-up planning and
    the alternating-push messages.
  - Criterion 4 and criteria 13 and 14 would be the first direct `ArmHistory`
    tests.

#### PP-1052's real-jj fixtures (`jj_experiment.py`)

- `Experiment` (`jj_experiment.py:104-214`) builds a real jj repository
  with a local `origin`. `push_top_up`, `leave_on_git` and `bookmarks_on`
  create the `@git` bookmark case.
- `LocalOriginStandingInForGitHub` (`jj_experiment.py:216-220`) overrides
  `origin()` so that a `World`'s `FakeGitHub` answers for it.
- `ToppedUpArm.ports()` (`jj_experiment.py:232-237`) swaps the real
  repository into `World.ports()`.
- `a_top_up_also_named_on_git` (`jj_experiment.py:248-273`) seeds two
  completed `success` runs through `world.github.start_run`.
- These tests use it:
  - `test_runs_lists_a_top_up_also_named_on_git_once`
    (`test_commands.py:450-480`);
  - `test_a_top_up_also_named_on_git_is_counted_once_in_planning`
    (`test_push.py:1005-1027`);
  - the `test_vcs.py` history tests (fixtures imported at
    `test_vcs.py:28`).
- Because the runs concluded `success`, the per-repetition fix leaves their
  counts alone: 6 landed, top-up rep 7. The `runs` *line format* is the
  risk (see Summary).
- To combine a real jj history with varied repetition jobs, a test assigns
  `world.github.jobs[run_id]` by hand after `start_run`, which returns the
  run id.
  - `RunScript` and `_progress` cannot be used as they are, because
    `_repetitions_of` reads `self.workflows[head_sha]`.
  - `github.workflows` is aliased to `FakeRepository.workflows_by_commit`,
    which knows no jj commit ids, so the read would raise `KeyError`.
  - Such a test must register `world.github.workflows[commit]` itself.

### Seams per acceptance criterion

1. Cancelled repetition, no runner; `runs` shows 0 landed and `cancelled`
   → `runs_with` test with a `World`; seed via `start_run` plus a repetition
   job (`conclusion="cancelled"`, run `failure`, gate `success`).
2. As 1 with a runner name, plus a `--repetitions 1 --dry-run` top-up of
   rep 2 → the same seeding (`runner_name` optional), then
   `push_experiment(..., dry_run=True)` asserting `WouldPush` with
   `RepetitionRange(2, 2)`.
3. and 4. Attempt 1, reps 1–5, `ubuntu-latest`, rep 1 `success`, 2–5
   `cancelled` → a top-up of 6–9, and `ArmHistory` landed and settled both 1
   → a push dry-run test, plus an `ArmHistory.of` unit test built from an
   `AttemptRun` carrying the per-repetition outcomes, or from a
   `RunTracker` over `FakeActionsApi`.
5. Gate passed, repetition `failure` → not landed → rewrite the
   `test_runs.py:272-301` row (or a history-level test).
6. to 8. Failed or `timed_out` repetition → the push refuses with exit 1 and
   names the attempt, the rep and the job; a run concluded `cancelled` with a
   failed rep; the other arm short → `_refusal(request, world)`
   (`test_push.py:83-86`) asserts `.code == 1` and that the message contains
   the branch name, `rep 3` and the job name. Use `world.repository.pushes`
   to assert that nothing was pushed, both with and without `dry_run`.
9. Alternating push with a scripted `failure` repetition → stop, exit 1
   → `_at_peak(world)` plus `RunScript` with per-repetition conclusions;
   assert the pushes count stays at 1. This follows
   `test_a_cancelled_run_stops_the_command` (`test_push.py:1310-1320`).
10. `runs` with a failed rep exits 0 and shows `failed` → `runs_with`
    returns a string and does not raise.
11. Only cancelled or skipped reps → no refusal, top-up planned → a dry-run
    `WouldPush`.
12. `skipped` and `missing` reasons → `runs_with` with a seeded repetition
    job `skipped`, or with none.
13. and 14. An in-flight run with unlisted, `queued`, `in_progress` and
    `cancelled` reps → `ArmHistory` built through a `RunTracker` over
    `FakeActionsApi` with an `in_progress` run and seeded jobs. This needs
    production to list the jobs of in-flight runs.
15. and 16. Unchanged behaviour → the existing `test_history.py` pending
    tests and a `success`-run test.
17. Alternating push, rep cancelled → the progress line and a top-up of the
    next rep → `RecordedProgress.lines`, plus `_pushed(world)` /
    `_alternating(...)` helpers (`test_push.py:~1280-1290`).
18. The 13-attempt Context fixture → `runs_with` asserting the two total
    lines (`baseline: 1`, `candidate: 2`).
19. Assert tokens, not wording → use `in`, or parse the tokens, rather than
    whole-line equality for the new lines.
20. PP-1052 intact → run the tests listed above unchanged.

## Code References

- `tasks/ci_experiment/runs.py:28-43`: `AttemptRunState` and `AttemptRun`.
- `tasks/ci_experiment/runs.py:134-150`: `RunCancelledError` and
  `RunFailedToStartError`.
- `tasks/ci_experiment/runs.py:212-249`: `_classified`, where the gate
  decides and the repetition jobs go unread.
- `tasks/ci_experiment/runs.py:251-267`: `_gate_job_of`, which pages the
  jobs and stops at the gate.
- `tasks/ci_experiment/history.py:85-94`: `AttemptStanding` and `.counts`.
- `tasks/ci_experiment/history.py:129-143`: `landed_repetitions` and
  `settled_repetitions`, which sum whole attempts.
- `tasks/ci_experiment/history.py:161-166`: `next_first_repetition`, so
  numbers are never reused.
- `tasks/ci_experiment/history.py:198-209`: `standing_of`.
- `tasks/ci_experiment/push.py:244-295`: `_push_step`, where the
  experiment-wide refusal belongs after the histories are built.
- `tasks/ci_experiment/push.py:362-396`: `_pushed_alternating` and its
  progress line.
- `tasks/ci_experiment/push.py:421-466`: `_settle`, its progress line and
  `_require_landed`.
- `tasks/ci_experiment/schedule.py:51-56`: the `RunTracking` port.
- `tasks/ci_experiment/schedule.py:140-158`: `wait_until_complete`.
- `tasks/ci_experiment/commands.py:166-188`: `refused` and `push_with`,
  where an exit code follows a class.
- `tasks/ci_experiment/commands.py:382-420`: `runs_with` and `_run_line`.
- `tasks/ci_experiment/gate_job.py:30-31`: `gate_job_name`.
- `tasks/ci_experiment/generator.py:248-262`: `name_by_repetition`.
- `tasks/ci_experiment/run_plan.py:32-69`: `RepetitionRange` and the
  `os_counts` of `ExperimentRunPlan`.
- `tasks/ci_experiment/refusals.py:1-32`: the refusal hierarchy.
- `tasks/README.md:1580-1590`: the `--repetitions` and `ci-experiment:runs`
  wording, which states the defective rule.
- `tasks/README.md:~1700-1715`: the exit-code list.
- `tests/unit/tasks/ci_experiment/actions_api.py:76-96`: `job_record`.
- `tests/unit/tasks/ci_experiment/push_world.py:291-409`: `RunScript` and
  `FakeGitHub` (`_progress`, `_repetitions_of`, `start_run`).
- `tests/unit/tasks/ci_experiment/jj_experiment.py:216-273`: PP-1052's
  real-jj fixture.
- `tests/unit/tasks/ci_experiment/test_runs.py:250-301`: `_gate`,
  `_repetition` and the pinning test.
- `tests/unit/tasks/ci_experiment/test_push.py:958-1002`: `LANDING_STATES`
  and the top-up test.
- `tests/unit/tasks/ci_experiment/test_push.py:1293-1320`: the request-count
  and cancelled-run tests.
- `tests/unit/tasks/ci_experiment/test_commands.py:120-265`: `_refusals()`
  and the exit-code tests.
- `tests/unit/tasks/ci_experiment/test_commands.py:365-480`: the `runs_with`
  tests, PP-1052's included.

## Architecture Insights

- **The harness talks to GitHub through two thin layers.**
  - `RunTracker` is the only reader of run and job JSON, and turns it into
    domain values (`AttemptRun`).
  - `ArmHistory` is the only place that turns those values into counts.
  - The defect comes from that boundary passing too little: one state per
    run.
  - The fix should widen what `AttemptRun` carries, for example each
    repetition's outcome, rather than have `history.py` or `push.py` read
    jobs.
- **`_settle` keeps a second copy of the counting rule.** The work item's
  technical note already flags this. The fix should derive the counts in one
  place, for example by asking an `ArmAttempt`-like value for its landed
  repetitions.
- **Every refusal message is built in its exception's constructor**, and
  `commands.refused` chooses the exit code by class. A
  `FailedRepetitionError(ChangeRequiredError)` fits this pattern, and the
  exit-code test enforces it.
- **The fakes work at the `gh api` level** (`FakeActionsApi` routes on
  endpoints). Production changes to which endpoints are read, such as
  listing the jobs of in-flight runs or paging past the gate, show up in the
  tests' request counts. Several tests assert those counts exactly.

## Historical Context

- `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`:
  PP-1052's research. The defect was in `JjExperimentRepository.history`,
  and the fix filters it to the origin remote. It also designed the real-jj
  fixtures reused here.
- `meta/plans/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md` and
  `meta/validations/2026-12-22-PP-1052-count-a-topped-up-attempt-once-validation.md`:
  PP-1052's plan and validation. The tests listed there must stay green.
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  and `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`:
  the harness's original design, including the "landed" rule and the gate.
- `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`:
  the epic, with the decision rule and the 5-repetition target.
- `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md` and
  `meta/measurements/PP-1014-experiment-ledger.md`: E1 and its ledger, where
  the over-count was found.
- `meta/reviews/work/draft-aeztay-count-a-repetition-as-landed-only-when-its-job-ran-review-1.md`:
  the review of this work item.
- No ADR covers the experiment harness.

## Related Research

- `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- **Multi-OS plans.**
  - A plan on several OSes has one job per (OS, repetition), but
    `landed_repetitions` counts repetition numbers.
  - The work item assumes one job per repetition, which holds for E1. It
    does not say whether repetition *n* lands when every OS's job for *n*
    succeeded, or whether each (OS, *n*) counts on its own.
  - The first reading keeps today's unit of counting, and needs a decision
    in the plan.
- **The `runs` line format against PP-1052's "unchanged" criterion.** If
  every gate-passed attempt line gains a landed count, the exact-line
  assertion in `test_runs_lists_a_top_up_also_named_on_git_once` breaks.
  Either print the per-attempt detail only when some repetition did not
  land, or accept a one-line change to that test and amend the criterion.
- **The cost of reading in-flight runs' jobs.**
  - Criteria 13 and 14 need the jobs of in-flight runs. Reading them in
    `run_for`, which builds the history, but not in `run_status`, which
    polls, keeps polling at one request.
  - The `runs` docstring ("one request per attempt") and the README
    request-budget text would need to change either way.
- **The in-flight gate.** The work item does not say how an in-flight run
  counts while its gate has not concluded, when no repetition job is listed
  yet. By "its run is in flight and the job is not yet listed" it is landed
  but not settled, which is today's `LANDING`.
- **The repetition job name parser.** A job whose name is the unexpanded
  matrix template (gate failed) or matches no repetition of the plan should
  be ignored when attributing outcomes. That attempt is already not landed
  by its gate.
