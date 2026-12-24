---
type: "work-item"
id: "PP-1015"
external_id: "PP-1015"
aliases: ["draft-0fgbcx"]
title: "Build the CI experiment harness and ledger"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1039"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-23T01:39:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1015: Build the CI experiment harness and ledger

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As an agent running a PP-1014 improvement loop, I want to test a CI change
on a branch, against a paired baseline and with enough repetitions for the
decision rule, without merging and, for every run made through the
harness, without risk to releases or to `main`'s caches, so that every candidate is judged on evidence before a
pull request is raised. This item builds the branch-only experiment
harness on `ci-experiment/**` with the command that pushes its arms, the
guard and budget gate that every experiment passes first, the quota
command that keeps experiment caches within 20 GB, and the experiment
ledger under `meta/` in which every loop iteration is recorded.

## Context

Child of PP-1014, group "Tooling and preconditions"; the research names it
the experiment harness. Every improvement except [1] (PP-1039) and [2]
(PP-1033) waits for it, together with the CI timing tool (PP-1020) and the
baseline inventory (PP-1027). The epic's targets, decision rule,
guardrails, budget and cache plan bind this item. The epic's "Measurement
approach" section defines the decision rule (at least 5 runs per arm,
compared within one stratum, an OS and runner-CPU-count pair) and the
ledger's purpose; its "Confidence principles" and "Gate-change decisions"
sections define the gate changes and closures below target the ledger
records.

The research's section 6 compares the ways to run a targeted pipeline and
finds a branch-only workflow, triggered by pushes to `ci-experiment/**`,
the fastest loop: it needs no merge, holds only the jobs under test and
can carry a repetitions matrix. A same-repository draft pull request runs
the whole pipeline; `gh run rerun` samples against a warmer cache; and
`workflow_dispatch` must first reach `main`, which publishes a prerelease.
The research recommends PP-956's paired comparison: both arms from the
same `main` commit, run concurrently.

Two hazards shape the harness:

- **Release secrets.** A same-repository branch run could once read the
  releaser App key and the signing key. Since PR #301 they live only in
  the `publish` environment, which only `main` may deploy to. The
  environment's branch policy is the real barrier; the guard catches an
  experiment workflow that tries to cross it by mistake.
- **Shared cache.** GitHub scopes a branch run's saved caches to its own
  branch, so a branch run can restore `main`'s entries but cannot
  overwrite them. Its saves still count against the repository's storage,
  which is over its limit, so they can evict `main`'s warm entries. Cache
  saves inside a run would also warm later repetitions of the same arm and
  bias the comparison.

## Requirements

### Experiment runs

- An experiment is one hypothesis tested as two arms, baseline and
  candidate, from the same base commit on `main`. The candidate differs
  from the baseline only by the change under test.
- Each arm is pushed as one or more attempts, each on its own branch
  `ci-experiment/<slug>/<arm>/<attempt>`, where `<arm>` is `baseline` or
  `candidate` and `<attempt>` counts from 1. An attempt's commit holds the
  arm's tree plus the experiment workflow the harness produces for it.
- A push of an attempt branch runs only the jobs under test, each
  repeated over a repetitions matrix. No other trigger starts an
  experiment workflow, and no experiment branch starts the main pipeline.
- The harness produces each arm's experiment workflow from that arm's own
  `.github/workflows/main.yml`, so an experiment measures what the
  pipeline would run and the candidate can change a job's definition.
- The jobs under test, the operating systems and the repetition count are
  chosen per experiment. The repetition count defaults to the decision
  rule's minimum of 5 runs per arm.
- An arm is topped up, when too few runs land in the stratum being judged
  (for example when macOS jobs draw 5-CPU runners), by pushing a further
  attempt of that arm on the same arm tree. Its repetitions continue the
  arm's numbering, and the other arm is not re-run. A run its gate
  rejected is retried the same way, as a new attempt; its skipped
  repetitions' numbers are not reused.
- Every job under test is named `<slug> / <arm> / <os> / rep <n>`, unique
  within the experiment across attempts, and reports its runner's CPU
  count in its log. Each run's gate job is named
  `<slug> / <arm> / gate / attempt <a>` and runs on ubuntu. The job
  under test keeps its `main.yml` CPU-count report, and the harness
  refuses a job whose definition lacks it; the gate job reports its
  runner's CPU count as its first step. PP-1020's CI timing tool parses
  this name to group runs by arm and stratum.
- Both arms' repetitions are interleaved in time rather than one arm
  after the other. Where the budget allows only one experiment job at a
  time, as for macOS outside off-peak, the arms' attempts alternate (see
  the push command below).

### Caches

- Experiment jobs restore caches from `main`'s entries, using the keys
  `main` would compute for the same job.
- By default an experiment saves no cache. An experiment whose hypothesis
  concerns saving opts in, and then saves only under the experiments' own
  key prefix.
- Experiment caches stay within a 20 GB (20 × 10^9 bytes) quota: a quota
  command lists the entries under the experiments' prefix and deletes the
  least recently used, oldest created first among ties, until their
  total is within the quota. It deletes nothing outside
  the prefix. The push command runs it before pushing an experiment that
  opts in to saving, and an agent can run it by hand. Immediately after
  either run, the prefix totals at most 20 × 10^9 bytes.
- No experiment job holds a permission that can delete or write another
  branch's caches, such as `actions: write`.

### Guard and budget gate

- The **experiment guard** fails if any experiment workflow:
  - contains a job that releases, publishes, signs or tags: one that
    grants `contents`, `packages`, `id-token` or `attestations` write,
    runs `gh release`, creates or pushes a git tag, or copies a `main.yml`
    job that deploys to the `publish` environment or needs one that does
  - declares an environment
  - references a secret other than `GITHUB_TOKEN`, including through
    `secrets: inherit`
  - grants `actions: write` or `write-all` to any job
  - saves a cache, through any of the cache actions `main.yml` uses,
    under a key outside the experiments' own prefix
  - triggers on anything but pushes to `ci-experiment/**`
  - lacks the gate job described below, or lets a job under test start
    without it
- A workflow counts as an experiment workflow if it triggers on
  `ci-experiment/**`, whatever its file name.
- Because the guard allows no secret but `GITHUB_TOKEN` and no
  environment at all, a secret or environment added to `main.yml` later is
  forbidden without editing the guard.
- The guard runs in the repository's test suite, alongside the workflow
  invariants in `tests/unit/tasks/test_workflows.py`, against its fixtures
  and against the experiment workflow the harness produces from the
  current `main.yml` for every job it can test. The guard also runs in
  the first job of every experiment run, which every job under test
  needs. The push command produces each attempt's experiment workflow
  itself, and refuses to produce one for a job that deploys to the
  `publish` environment or needs one that does.
- The **budget gate** decides once per run, in that same first job and
  before any job under test starts, whether the run may proceed. It
  counts the current Actions state together with the run's own planned
  jobs, and fails the run when admitting it would breach the agent budget
  or the pause rule the user confirmed on the epic (the epic's "The
  improvement loop" section):
  - at most 1 macOS experiment job at a time, or 2 off-peak; off-peak means
    no real run has been queued or in progress for the last 30 minutes
  - at most 5 concurrent experiment jobs in all
  - at most 24 experiment runs a day, counting runs the gate rejected,
    and at most 2 in flight, where in flight includes queued
  - at most 4 macOS job-hours a day, counting hours already used today
    plus each planned macOS job at its timeout, which the harness sets on
    every experiment job; a job's hours count to the UTC day it started
  - experiments pause while any real run has a job queued for more than 3
    minutes, while a real run has a macOS job queued or running, or while
    3 or more real runs are in progress
- Concurrency is held after admission by `max-parallel`: a run's
  contribution is the sum of its jobs under test's `max-parallel`, with
  macOS jobs also summed separately against the macOS limit. A run's gate
  job finishes before any of its jobs under test starts, so it adds
  nothing to that sum. The gate admits a run
  only when its contribution, added to that of every other experiment run
  queued or running, stays within both concurrent job limits. Counting
  queued runs means two arms' gates deciding at once each count the
  other. The pause rule stops new runs being admitted; a run already
  admitted finishes.
- A failed gate names the limit or rule it hit, so the agent can wait and
  retry. A real run is any run in this repository that is not an
  experiment.
- The harness's **push command** runs the guard and every gate rule
  locally before pushing, and refuses to push on a breach, so an agent
  learns of one without spending a run. It also enforces one limit the
  run cannot see: at most 1,000 GitHub API requests an hour. By the
  user's decision this enforces the epic's API budget for experiment
  traffic only: it counts the API requests the harness's own commands
  make (the push command's gate pre-check and polling, and the quota
  command), not the login's global rate-limit count. The count is held in
  one record shared by every workspace of the repository on the machine,
  updated atomically, over a rolling hour. Before each push the command
  adds the requests that push needs, and while it polls between attempts
  every request is recorded; when the next request would pass 1,000, it
  stops before pushing further, exits non-zero naming the limit, and
  leaves attempts already pushed running. Requests by other agent
  tooling on the same login, such as PP-1020's timing tool and raising
  pull requests, are outside this count.
- For a macOS experiment under the one-job limit, the push command pushes
  one repetition per attempt, alternating baseline and candidate and
  waiting for each attempt to finish before pushing the next, so no two
  consecutive repetitions belong to the same arm.

### Experiment ledger

- One document under `meta/measurements/` records every iteration of every
  PP-1014 improvement loop: the hypothesis, its predicted saving and
  falsifier, the experiment's run IDs per arm, the decision with its
  measured saving, and, for a merged change, the post-merge comparison.
- An iteration is complete once its decision is recorded and, if the
  change merged, its post-merge comparison.
- The ledger also holds the other records the epic sends to it:
  - each gate change, with what replaces it and the baseline tests its
    replacements cover
  - each stage or loop the user closes below target, with its shortfall
  - each child abandoned by the user's decision, with its reason
- The ledger opens with a template for each kind of entry, naming the
  fields above, so every agent records the same fields.

### Boundary with the CI timing tool

- PP-1020's CI timing tool reads experiment runs and compares the arms
  within a stratum. This item computes no timings and does not apply the
  decision rule; it produces runs the tool can group by arm and stratum,
  through the job-name format and CPU-count report above, and a ledger to
  record the tool's result in.

## Acceptance Criteria

- [x] Given a baseline and a candidate attempt pushed from the same `main`
      commit, when the harness is asked for one job on one OS with 5
      repetitions, then each push starts one run containing the gate job
      and 5 repetitions of that job, no other job, and no run of the main
      pipeline.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, steps 1–2: runs 50869219661 and 50869223385 each had one gate job and 5 repetitions of `check-cli`, no other job and no `Main` run.
- [x] Given a candidate arm whose `main.yml` changes a step of the job
      under test, when the experiment runs, then the candidate's
      repetitions run the changed step and the baseline's run the
      original.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, step 6: candidate run 50871087817's repetition showed the marker step, baseline run 50871088433's did not.
- [x] Given no real run queued or in progress, and both arms of an
      ubuntu experiment pushed together with 5 repetitions each and a
      `max-parallel` of 2 each, both admitted by their gates on the first
      attempt, then the jobs API shows the arms overlapping in
      time: neither arm's last repetition finishes before the other arm's
      first repetition starts.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, step 2: no real run was queued or in progress (every other run had completed by 15:28:45 and none was created while the arms ran); each arm's `ci-experiment.yml` sets `max-parallel: 2`; both gates admitted on attempt 1; baseline repetitions 18:27:44–18:32:26 and candidate 18:27:35–18:31:37 overlap.
- [x] Given an arm whose runs give fewer than 5 runs in the judged
      stratum, when the arm is topped up, then a further attempt runs on
      the same arm tree with repetitions numbered on from the arm's last,
      including any its gate rejected, and the other arm is not re-run.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, step 5: `candidate/2` (run 50872900408) ran rep 6 only and the baseline was not re-run.
- [x] Given a completed experiment, then every job under test is named
      `<slug> / <arm> / <os> / rep <n>` and every gate job
      `<slug> / <arm> / gate / attempt <a>`, no two jobs in the experiment
      share a name, and every job's log, the gate's included, carries its
      runner's CPU count.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, step 3: the 12 attempt-1 jobs and the top-up's 2 (gate attempt 2 and rep 6) follow the formats with none of the 14 repeated, and every repetition's and gate's log, the top-up's included, reports its CPU count. The repetition format is shown for repetitions that ran: one skipped behind a failed gate keeps its unexpanded matrix name, `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}` (steps 7 and 8).
- [x] For every job the harness can test, the restore keys in the
      experiment workflow it produces equal the keys `main.yml` computes
      for the same job and commit.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_generator.py::test_rust_cache_restores_under_mains_key_and_never_saves`, `test_mise_restores_under_mains_key_and_never_saves`, `test_actions_cache_becomes_its_restore_action_at_the_same_commit`.
- [x] Given an experiment that does not opt in to saving, on a job for
      which `gh cache list` shows at least one `main` entry matching its
      restore keys before the run, when its runs complete, then no cache
      entry was saved by them, and each repetition's log shows a hit on a
      listed `main` entry.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, steps 1 and 4: `check-cli`'s `main` entry was listed before the push, every repetition restored the listed rust-cache and mise-action `main` keys without saving, and no entry exists on any attempt's ref.
- [ ] Given an experiment that opts in to saving, then every entry its
      runs saved has a key under the experiments' prefix.
      *Pending*: Owned by the first of PP-1017, PP-1016 and PP-1028 to opt in to saving, at its first saving experiment (Phase 9 step 10, deferred in the ledger). D89 admits a saving push only while cache usage plus the 20 × 10^9-byte quota is within the 250 GB limit; on 2026-12-23 usage was 266,683,214,668 bytes, so about 36.7 × 10^9 bytes must be freed first.
- [x] Given a faked listing of experiment cache entries totalling more
      than 20 GB, when the quota command runs, then the least recently
      used experiment entries are deleted until the total is within 20 GB,
      and no entry outside the prefix is touched; given a total of exactly
      20 × 10^9 bytes, it deletes nothing; given entries with equal last
      use, the oldest created goes first.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_cache_quota.py`: `test_the_least_recently_used_go_first_until_within_the_quota`, `test_at_exactly_the_quota_nothing_is_evicted`, `test_among_equal_last_use_the_oldest_created_goes_first`, `test_an_entry_outside_the_prefix_is_never_chosen_even_if_listed`, `test_trimming_entries_outside_the_listed_prefix_touches_none_of_them`.
- [x] For each of the guard's rules, a fixture experiment workflow that
      breaks only that rule makes the guard fail and name the rule. The
      release rule has a violating fixture for each of its indicators. The
      cache rule has a violating fixture for each of `Swatinem/rust-cache`,
      `jdx/mise-action` and `actions/cache`, and each one's restore-only
      form passes. The gate rule has one fixture missing the gate job and
      one with a job under test that does not need it.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`, `test_every_rule_has_a_breakage`, `test_each_compliant_variant_breaks_no_rule`, `test_the_compliant_workflow_breaks_no_rule`.
- [x] The experiment workflow the harness produces from the current
      `main.yml` passes the guard in the test suite for every job that
      can be repeated on its own (no `needs:`, no artifacts, at most an
      `os` matrix) and is outside the publishing chain (neither deploys
      to the `publish` environment nor needs one that does); asked for
      any other job, the harness refuses, naming it.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_generator.py::test_every_generated_workflow_passes_the_guard`, `test_the_supported_jobs_are_those_with_no_upstream_or_hand_off`, `test_a_publishing_job_is_refused_naming_the_publisher_it_reaches`, `test_a_job_that_cannot_repeat_alone_is_refused_naming_the_supported_jobs`.
- [x] Given a secret or environment added to a fixture copy of `main.yml`,
      then an experiment workflow referencing it fails the guard with no
      change to the guard.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_guard.py::test_a_secret_added_to_the_pipeline_is_caught_with_no_guard_change`, `test_an_environment_added_to_the_pipeline_is_caught_with_no_change`.
- [x] Given a fixture workflow that triggers on `ci-experiment/**` under
      any file name, then the guard treats it as an experiment workflow.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_guard.py::test_workflows_triggered_by_the_attempt_branch_are_experiment_workflows`, `test_every_workflow_held_to_the_cpu_count_report_is_guarded`.
- [x] Given each limit and pause rule the in-run gate enforces, a
      simulated Actions state that breaches only that limit makes the gate
      fail and name it, and a state within every limit lets the run
      proceed; each limit is shown at and just past its boundary,
      including macOS job-hours used plus a planned job's timeout, and
      runs and job-hours either side of UTC midnight. A simulated state
      with another experiment run queued shows its `max-parallel` counted
      against the concurrent job limits, and two queued ubuntu runs with
      a `max-parallel` of 2 each are admitted together while a third of 2
      is not.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_budget.py` (every limit at and past its boundary, UTC midnight, queued siblings, `test_two_queued_ubuntu_runs_are_admitted_together`, `test_a_third_queued_ubuntu_run_breaches_concurrency_and_runs_in_flight`); `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_rejects_a_breaching_state_naming_the_limit`, `test_the_gate_admits_a_compliant_attempt_in_a_quiet_state`.
- [x] Given no repetition count, the push command produces a workflow
      with 5 repetitions of each job under test, and every job in the
      workflows it produces declares `timeout-minutes`; the gate's
      planned macOS job-hours equal the sum of the planned macOS jobs'
      timeouts.
      *Evidence*: `tasks/ci_experiment/push.py` `DEFAULT_REPETITIONS = 5`; `tests/unit/tasks/ci_experiment/test_generator.py::test_by_default_five_repetitions_run_from_the_first`, `test_a_job_keeps_mains_timeout`, `test_a_job_without_a_timeout_takes_the_designs`; `tests/unit/tasks/ci_experiment/test_run_plan.py::test_planned_macos_job_hours_sum_the_macos_jobs_timeouts`.
- [x] Given an attempt pushed directly, bypassing the push command, while
      a pull-request run has a macOS job queued or running (one arm of the
      pause rule; simulated states cover the rest), then the run's jobs API shows the gate job
      failed and every job under test skipped. The same holds for an
      attempt pushed directly whose workflow grants `actions: write`, with
      the gate job naming that guard rule.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, step 8: run 50948930316's gate failed naming `REAL_MACOS_JOB` while pull-request run 50948251182 had macOS jobs queued or running, and its repetition was skipped; step 7: run 50873464441's gate failed naming the `actions: write` rule (`CAN_WRITE_OTHER_CACHES`) and its repetition was skipped.
- [x] Given a violating experiment workflow or a breaching Actions state,
      when the push command runs, then it exits non-zero naming the same
      rule or limit and pushes nothing. Given a recorded count of the
      harness's own requests in the past hour that, with the push's own
      requests, reaches exactly 1,000, it pushes; given one more, it
      refuses naming the API-request limit.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_push.py::test_every_guard_rule_refuses_the_push_with_exit_1`, `test_every_budget_limit_refuses_the_push_with_exit_75`, `test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`, `test_one_request_past_the_limit_pushes_nothing`.
- [x] Given harness commands run in separate invocations, including two
      at once from different workspaces, then each invocation's API
      requests are added to the shared recorded count with none lost, and
      requests older than an hour drop out of it.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_two_processes_reserving_at_once_lose_no_request`, `test_the_record_belongs_to_the_repository_not_the_working_directory`, `test_a_request_drops_out_of_the_count_exactly_at_the_hour`.
- [x] Given an experiment that opts in to saving and a faked experiment
      cache listing over 20 GB, when the push command runs, then it trims
      the prefix to within 20 GB before pushing; given a restore-only
      experiment, it makes no quota call.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_push.py::test_a_saving_push_trims_the_prefix_after_admission_and_before_pushing`, `test_a_restore_only_push_makes_no_quota_request`.
- [x] Given a macOS experiment of 5 repetitions per arm under the one-job
      limit, when the push command runs against a faked Actions API, then
      it pushes 10 single-repetition attempts, alternating the arms, and
      pushes each only after the previous attempt's run has finished.
      Given runs that stay in progress, every polling request is added to
      the recorded count, and when the next request would pass 1,000 the
      command exits non-zero naming the API-request limit, pushing no
      further attempt and leaving those pushed intact.
      *Evidence*: `tests/unit/tasks/ci_experiment/test_push.py::test_a_macos_experiment_at_peak_alternates_single_repetitions`, `test_polling_counts_every_request_until_the_hours_limit`.
- [x] The experiment ledger exists under `meta/measurements/` with a
      template for iterations, gate changes, closures below target and
      abandoned children, each naming the fields the Requirements list
      for its kind.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`; `tests/unit/tasks/test_experiment_ledger.py`.
- [x] Given an A/A experiment, whose candidate is identical to its
      baseline, on one ubuntu job with at least 5 repetitions per arm, then
      it runs end to end, the jobs API shows no moment with more
      experiment jobs in progress than the budget allows, and its run IDs
      are recorded as the ledger's first iteration with its decision
      pending the CI timing tool's comparison.
      *Evidence*: `meta/measurements/PP-1014-experiment-ledger.md`, iteration `aa3-check-cli`, steps 1, 2 and 9: runs 50869219661 and 50869223385 ran end to end with at most 4 repetitions in progress against a limit of 5, recorded as the ledger's first iteration (decision since given: rejected, within noise).
- [x] `mise run` exits 0 with the guard in the test suite.
      *Evidence*: bare `mise run` exited 0 on 2026-12-20 after the PP-1045 reconciliation.

Every live criterion waits for the confirming prerelease (see
Dependencies) and for a `main` commit that contains the harness, and the
item stays open until they are met. This item's pull request therefore
delivers everything except the live criteria. After it merges, the agent
running PP-1043 runs the live criteria as that item's first step, records
them in the ledger, and moves this item to done; a live check that needs a
real pull-request macOS job runs the first time one is queued or running
after the merge.
Two checks may follow closure without holding it open:

- "every entry its runs saved has a key under the experiments' prefix":
  if the Actions budget has not been raised, this criterion's live run
  moves to whichever of PP-1017, PP-1016 and PP-1028 first opts in to
  saving, as each of those items records; the guard's cache-rule fixtures cover
  the prefix rule meanwhile.
- The A/A iteration's comparison and decision, outside the A/A criterion
  above, are recorded in the ledger once PP-1020 can produce them, by the
  agent running PP-1043, the first experiment to use the harness. If the
  decision rule accepts the A/A candidate, the harness is biased: a new
  work item under PP-1014 fixes it, and no further experiment is judged
  until it is done.

## Open Questions

- None for the user. Planning decides how the harness produces the
  experiment workflow (the leading design is in Technical Notes) and the
  order in which the parts land: generator, guard and ledger on fixtures
  first, then the gate and push command, then the quota command and
  opt-in saving, then the live A/A run. The restore-only ubuntu path may
  unblock PP-1043 before the macOS and cache-saving parts land.
- A child item that needs to experiment on `ci-passed`,
  `assemble-runtime` or `smoke-runtime` must first extend the generator
  to repeat that job; the harness refuses all three today (see
  Dependencies and Drafting Notes).

## Dependencies

- Blocked by: none for building and the fixture-based criteria. The live
  criteria wait for the confirming prerelease below, which the next
  merge to `main` produces.
- Precondition: the release secrets live only in the main-only `publish`
  environment. PR #301 merged and the repository-level copies are
  deleted; one more prerelease after the deletion is the final
  confirmation, and the first live experiment run waits for it. Any
  loosening of the `publish` environment's branch policy pauses
  experiments.
- Risk: the organisation's Actions budget runs out between 22 and 28
  December at the current rate, after which the cache is read-only. The
  live opt-in saving run cannot happen until the user raises the budget.
  The rest of the harness restores only, but its live restore criterion
  needs a job whose current keys still match an entry `main` saved, so
  after a re-key such as PP-1039's it waits for `main` to save again.
- Risk: live runs use the user's own `gh` login and SSH key, whose scope
  is wider than the guardrails need: they could release, write `main`'s
  caches or exceed the budget if used outside the harness. The guard and
  the budget gate, in the push command and in every run, are the
  controls for harness-driven runs; nothing in this item constrains
  direct use of the credentials, so agents drive experiments only
  through the push command.
- Risk: the user's `gh` login's global rate limit is shared with the
  user's own activity and other agent tooling, so harness commands can
  fail when it is exhausted; they then push nothing. Unattended loops
  (PP-1038, PP-1025, PP-1032, PP-1036) also need the user's login and
  SSH key usable without interaction on the agents' machine.
- Related: PP-1020 builds the CI timing tool. It consumes this item's
  job-name format and CPU-count report, and its comparison completes the
  A/A iteration; the harness itself does not wait on it.
- Related: PP-1039 computes the rust-cache keys that experiments restore
  with.
- Blocks: PP-1043, PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028,
  PP-1030, PP-1034, PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018,
  PP-1032, PP-1026, PP-1042, PP-1023, PP-1035, PP-1019, PP-1036. PP-1017
  changes how `main.yml` saves caches and is tested through the harness,
  whose cache rewriting must handle the form PP-1017 leaves. A child that
  adds a cache mechanism to `main.yml`, such as PP-1028 or PP-1016's
  sccache backend, extends the guard's cache rule and the harness's
  rewriting to cover it.
- Constraint on children: the harness experiments only on jobs that can
  be repeated on their own. `ci-passed` and `smoke-runtime` need upstream
  jobs and `assemble-runtime` hands off artifacts, so all three are
  refused; a child that needs to experiment on one of them extends the
  generator first.

## Assumptions

- Counting only the harness's own requests is an acceptable reading of
  the epic's 1,000-an-hour budget for experiments, per the user's
  credentials decision; other agent tooling's requests are outside it.
- A "day" in the budget is a UTC day.
- The in-run budget gate needs only read access to Actions runs and jobs,
  which a branch run's `GITHUB_TOKEN` can be granted without
  `actions: write`.
- Pushing workflow files goes over SSH through `jj git push` with the
  user's existing SSH key, because the user's `gh` login has no
  `workflow` scope, as the research found.
- Pushing a new branch that points at an existing commit triggers a push
  run, so an attempt's branch always starts a run.

## Technical Notes

- `tests/unit/tasks/test_workflows.py` already reads `main.yml` and pins
  that only `publish`-environment jobs read `ACCELERATOR_RELEASE_SECRET_KEY`
  and `ACCELERATOR_RELEASER_SECRET`; its helpers (`_environment_name`,
  `_all_steps`, `_reads_a_release_secret`) fit the guard.
- `main.yml` saves caches through three actions, each of which the cache
  rule must cover: `Swatinem/rust-cache` (key from
  `tasks/shared/cache_pins.py`, prefix `v0-rust`), `jdx/mise-action`
  (`cache_key_prefix`) and `actions/cache` (the design-automation trees).
  rust-cache's `save-if`, mise-action's cache settings and
  `actions/cache/restore` give restore-only variants.
- Every `main.yml` job today holds `actions: write`. The cargo cache guard
  (`tasks/shared/cargo_cache_guard.py`) deletes entries only when
  `GITHUB_REF` is `main`, so it does nothing on an experiment branch, but
  the experiment jobs drop the permission all the same.
- Producing the experiment workflow from the arm's `main.yml` by a task
  that extracts the chosen jobs, adds the repetitions matrix, the gate job
  and the CPU-count report, sets job names and permissions, and rewrites
  cache saves, is the leading design.
- `tasks/shared/github_actions_cache.py` already wraps `gh cache list` and
  `gh cache delete` for the cargo cache guard; the quota command can share
  it.
- `host:cpu-counts` (`mise.toml`, `tasks/host.py`) reports a runner's CPU
  count; PP-1020 adds it to every `main.yml` job, and the harness adds it
  to jobs under test from base commits that predate that change.

## Drafting Notes

- Enriched from the extracted skeleton by an agent working for the
  coordinator of PP-1014's tooling group, without the user present;
  decisions below were taken by that agent.
- Made the guard and budget gate the first job of every experiment run,
  as well as part of the test suite. An experiment branch is pushed
  without a pull request, so a guard that ran only in the test suite would
  never see an agent's experiment workflow. The `publish` environment's
  branch policy stays the real barrier to the secrets.
- Put the budget's mechanical enforcement here, as the skeleton asked,
  while documenting the loop for agents and verifying unsupervised running
  stay with the stage loop children (PP-1038, PP-1025, PP-1032, PP-1036),
  as the epic defers them.
- Made experiments restore-only by default, with saving opt-in under the
  prefix: saves inside a run would warm later repetitions and bias the
  comparison, and the cache store is over its limit. This tightens the
  cache plan without changing it.
- Added guard rules beyond the epic's two checks: no environment of any
  kind, no secret but `GITHUB_TOKEN`, no `actions: write`, triggers only
  on `ci-experiment/**`, and no job without the gate. Each only adds
  confidence, and the allow-list form makes the epic's "derive the
  forbidden set from the real workflows" note hold without a derived
  deny-list.
- Took each arm's jobs from its own `main.yml`, so experiments measure the
  real job definitions and workflow changes can be tested.
- Settled the mechanism the review found ambiguous: attempts on separate
  branches for top-ups and retries, a once-per-run gate whose concurrency
  holds through `max-parallel`, the API-request limit enforced by the
  push command because the run cannot see the agents' requests, and a
  fixed job-name format that PP-1020 parses.
- Credentials, the user's choice on 2026-12-20: live experiment runs use
  the user's current auth, their existing `gh` login and SSH key (pushes
  through `jj git push`); no dedicated agent token or key is provisioned.
  So the API-request limit counts only the harness's own requests,
  persisted across invocations, rather than a token's global count.
- Kept the harness, guard, gate, quota command and ledger in one item.
  Every blocked child needs the harness, guard, gate and ledger before
  its first experiment: a safe run, within budget, recorded. The quota command and opt-in saving
  serve only children that test cache saving (PP-1017, PP-1016, PP-1028);
  they stay here for cohesion with the cache rule, being small. The ledger's non-experiment records are
  templates the epic sends there, cheap beside the iteration template.
- Put the ledger under `meta/measurements/`, beside the PP-1039 arm
  records.
- Added an A/A experiment as the end-to-end check: it exercises the whole
  harness on ubuntu within the budget and gives the loops a noise
  reference. Its comparison waits on PP-1020 and does not hold this item
  open.
- Kept the boundary with PP-1020: the harness produces labelled runs and
  the ledger; the timing tool reads runs, compares arms and applies the
  decision rule. PP-1017 keeps the main and pull-request side of the cache
  plan; this item owns the experiments' prefix and quota.
- Moved the writable cache from a blocker to a risk, as the epic now does.
- Narrowed "the jobs under test" to one job under test per experiment,
  with one or more operating systems, a coordinator decision taken during
  planning. Two jobs under test on the same OS and repetition would share
  the fixed name `<slug> / <arm> / <os> / rep <n>`, and PP-1020's grouping
  by arm and stratum would mix their timings. A hypothesis touching several
  jobs runs one experiment per job. Every acceptance criterion already
  names one job.
- Split delivery at the merge, a coordinator decision taken during
  planning: the pull request delivers the harness, guard, gate, push and
  quota commands and ledger with their fixture- and stub-based tests; the
  live criteria need a `main` commit containing the harness, so the agent
  running PP-1043 runs them after the merge.
- Reconciled the CPU-count report with PP-1045, which merged first, as
  both items agreed the second to merge would. Every `main.yml` job now
  reports, so the generator carries the job's own step through unchanged
  and refuses an arm whose job lacks it, rather than inserting one; the
  gate job reports first in PP-1045's shell form; and a test holds every
  generated workflow, for every supported job, OS, arm and cache policy,
  to PP-1045's invariant. The requirement and criterion that had the
  harness add a missing report changed to match. Comparing the guard's
  experiment-workflow detection with PP-1045's showed the guard missed a
  push trigger whose `branches:` is one string; it now reads it as one
  pattern. Plan decisions D75 to D77.
- Made the guard check every workflow PP-1045's invariant holds, a
  coordinator decision: one rule now decides which workflows an
  experiment push runs, counting `create` triggers and judging branch
  filters against the attempt branches' shape. PP-1045's invariant uses
  it, and the guard applies it alongside its own cautious clauses. Plan
  decision D78.
- Narrowed the jobs the harness can test to those that can be repeated
  on their own (no `needs:`, no artifacts, at most an `os` matrix) and
  are outside the publishing chain, a planning decision (plan Decision 2,
  D12). `ci-passed`, `assemble-runtime` and `smoke-runtime` are outside
  the publishing chain but are refused for their structure: repetitions
  would need upstream jobs or collide on artifact names. The criterion
  on which jobs pass the guard changed to match. A child item that needs
  to experiment on one of them must extend the generator first.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
  ("Measurement approach", "Cache plan", "Confidence principles",
  "Gate-change decisions", "The improvement loop")
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (sections 6 and 7)
- See also: PP-1020 (CI timing tool), PP-1017 (cache hygiene), PP-1039
  (cargo cache keys), PP-1043 (the first experiment to use the harness),
  PR #301 (release secrets in the `publish` environment)
