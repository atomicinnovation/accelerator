---
type: "plan"
id: "2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs"
title: "Estimate the Release Time from Prerelease Runs Implementation Plan"
date: "2026-12-24T14:03:00+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1046"
parent: "work-item:PP-1046"
derived_from: ["codebase-research:2026-12-24-PP-1046-release-time-estimate"]
relates_to: ["work-item:PP-1020", "work-item:PP-1029", "work-item:PP-1036", "work-item:PP-1042", "work-item:PP-1014", "plan:2026-12-20-PP-1020-build-the-ci-timing-tool", "plan:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease", "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "measurement", "release", "ci-timing"]
revision: "8f194778266cd9a674f5d7f99234c75ff855eccc"
repository: "accelerator"
last_updated: "2026-12-24T18:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Estimate the Release Time from Prerelease Runs Implementation Plan

## Overview

Add an offline `measure:estimate-release` command to the CI timing tool. It
estimates the time from release approval to publication by walking the
release path of a workflow file and giving each step a time:

- a step the `prerelease` job also runs takes the median of that step's
  recorded execution times over a given set of `main` run records;
- a release-only step takes an allowance from a committed allowances file,
  backed by a cited measurement that the tool re-reads, or by a recorded
  acceptance;
- a step its own `if:` skips on every `main` run counts as zero and is named;
- the runner-speed probe is excluded and named.

The report gives the total beside the 10–15 minute aim, every step with its
source, what is incomplete, unused allowances, and what the estimate leaves
out. This plan also saves copies of the runs it uses, writes the first
allowances, and checks the real estimate.

## Current State Analysis

The research (`meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md`)
found most of the inputs already in the tool:

- `StepRecord(name, command, execution_seconds)`
  (`tasks/shared/ci_timing/record.py:160-163`) keeps each step's command,
  `run.strip()` or the full `uses` ref, and its whole-second execution time.
  A skipped step is `NotReported(STEP_DID_NOT_RUN)`. A step that did not
  exist at the run's commit is absent.
- `WorkflowStep(name, run, uses, condition)` and `WorkflowJob(key, needs,
  condition, environment, steps, …)` (`workflow.py:35-207`) parse the
  workflow. `needs_closure` walks upstream only. Nothing walks downstream,
  and there is no constant for `approve-release` or `release`.
- `exact_arithmetic.median` (`exact_arithmetic.py:9-14`) averages an even
  count's two middle values and raises on an empty input.
- `probe_step.runs_the_probe` (`probe_step.py:9-10`) recognises the probe by
  its whole command, `RUNNER_SPEED_COMMAND`.
- `record_for` (`read_path.py:30-44`) rebuilds a record from a saved copy,
  offline when asked. `_copy_source`/`counted_refusals` (`tasks/measure.py`)
  are the task helpers every CI timing command uses.
- `accuracy.py:32-38` defines an `Allowance` enum for reference figures, a
  different concept.
- `tests/unit/tasks/test_workflows.py:894-1010` already fences the CI timing
  tasks out of every workflow, keyed on a hand-kept set of task bodies.
  `tests/unit/tasks/test_mise.py:243-306` fences every measure-reaching task
  out of `check` and `default`. No test forbids a workflow from running a
  `measure:*` task in general.

What the research found blocking:

- The 8 December reference prereleases predate six of today's release-path
  steps, so an estimate over them is always incomplete. They have no saved
  copy on this machine.
- No release has run on the current pipeline, so the release-only steps
  `release:prepare`, `release:sign` and `release:finalise` have no
  measurement of their own.
- The record joins API steps to workflow steps by name at the run's own
  commit. An estimate that applies today's definitions to older records has
  to join on content.

The current runs. These read-only API reads were made for this plan:

| Run/attempt | Merge | Prerelease job | Prepare | Sign | Finalise | Withdraw step |
|---|---|---|---|---|---|---|
| 51498542558/4 | PR #334 | success | 3590 s | 8 s | 627 s | absent |
| 51522550007/2 | PR #333 | success | 5051 s | 13 s | 683 s | present, skipped |

Both await approval, so their copies are provisional. Their prerelease steps
had finished before the copies were taken. Apart from the `Withdraw` step
and one action input, which matching ignores, both prerelease jobs are
defined the same as on `main` today (c9da3956). Run 51581491839, at
c9da3956, failed.

## Desired End State

- `mise run measure:estimate-release` with a `--run` for each saved run
  (51498542558/4, 51522550007/2 and any later qualifying merge), `--offline`
  and `--copies <copies root>` prints:
  - an estimate that is not incomplete and has no unused allowance;
  - the release job's three `prerelease:*` steps sourced from the
    `prerelease` job, with `prerelease:prepare`'s median the median of
    "Prepare prerelease" over the runs read, within 5% (72.0 min over the
    two named runs alone);
  - the `Withdraw` step counted as zero because its condition skips it;
  - the probe excluded;
  - the three `release:*` steps sourced from cited allowances that
    reproduce within 5%;
  - the left-out list.
- The allowances file is committed and readable.
- The saved copies of the runs used sit at
  `~/.local/share/accelerator/pp-1046-release-estimate/copies/`, with a
  `SHA256SUMS` beside them.
- No workflow runs a `measure:*` task. `measure:estimate-release` is outside
  `check` and `default`, and `mise run` exits 0.

### Key Discoveries

- The release job's 21 workflow steps, and the prerelease job's, match by
  content on `main` today. Only `release:prepare`, `release:sign` and
  `release:finalise` match nothing.
- `Get releaser token` and `Refresh releaser token for the push` use the same
  action (`actions/create-github-app-token`), so their times pool. The
  release job uses that action three times and the attest action twice.
- `test_workflows.py` already has `tasks_reached_by`, `steps_of` and
  `workflow_paths`, and `check-measure-harness` runs
  `test:integration:measure`. A `measure:*` fence keyed on the task-name
  prefix does not catch that job, as intended.
- `calibration_file.py` sets the pattern for a committed TOML file the tool
  reads strictly: a format version, refused unknown keys, and exact
  decimals.

## What We're NOT Doing

- Changing any measured job's work or any workflow.
- Changing the run record or its `schema_version`.
- Filtering the given runs by qualification. The report shows each run's
  qualification; picking the runs is the caller's job, as PP-1036's will be.
- Recording the estimate in the experiment ledger or comparing it in a
  loop. Both belong to PP-1036.
- A check that fails when the release path gains a release-only step with no
  allowance. The estimate names it instead, as the work item decided.
- Estimating job setup, post steps, the runner queue or the
  `accelerator-release` lock wait. The report names them as left out.
- Reading the workflow at a commit through VCS. The command reads a workflow
  file, by default the checked-out `.github/workflows/main.yml`.
- A JSON output.

## Implementation Approach

The domain logic is pure and lives in new modules under
`tasks/shared/ci_timing/`. A thin `@task` reads the inputs and prints the
report string. The phases build the model bottom-up:

1. step identity;
2. release path;
3. prerelease step times;
4. allowances;
5. the estimate and its report;
6. the command and its guards;
7. the real data.

Each phase is test-first. Its tests are written and seen failing before any
production code. Each phase leaves `mise run` green and can merge alone.

Every new name speaks the domain: `StepIdentity`, `ReleasePath`,
`PrereleaseStepTimes`, `ReleaseStepAllowance`, `ReleaseEstimate`. The
allowance concept is called `ReleaseStepAllowance` throughout, so it never
reads as `accuracy.Allowance`. No code comment names a work item, an ADR, a
phase or a decision.

---

## Phase 1: Step Identity Across Commits

### Overview

Define how a step defined at the estimate commit is recognised in a record
built at an older commit, as decided (D7).

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_step_identity.py` (new)

Write these and see each fail:

- `test_a_mise_run_step_is_known_by_its_task` — `run: mise run
  prerelease:prepare` gives `TaskRun(("prerelease:prepare",))`.
- `test_a_task_keeps_its_arguments` — `mise run lint:check --fix` and
  `mise run lint:check` are different identities.
- `test_a_step_running_several_tasks_lists_each_in_order` — `mise run a &&
  mise run b`, a two-line `run`, a `run` with a blank line between its two
  `mise run` lines, and `mise run a ::: b` each give `TaskRun(("a", "b"))`.
- `test_the_order_of_the_tasks_is_part_of_the_identity` — `mise run b ::: a`
  differs from `mise run a ::: b`.
- `test_a_run_mixing_a_task_and_a_command_is_a_command` — `cd x && mise run
  a` gives `ShellCommand`.
- `test_a_parallel_group_without_mise_run_is_a_command` — `cd x ::: b`
  gives `ShellCommand`.
- `test_an_action_is_known_without_its_version` — `uses:
  actions/checkout@9c09…` gives `ActionUse("actions/checkout")`, equal to
  the same action at another ref.
- `test_a_local_or_docker_action_is_known_by_its_whole_reference` — `uses:
  ./.github/actions/x` and `uses: docker://alpine:3` give an `ActionUse` of
  the whole reference, from the definition and from the recorded command
  alike.
- `test_any_other_step_is_known_by_its_command_text` — a `run` with no task
  gives `ShellCommand(run.strip())`, and a whitespace-free `run: make` is a
  `ShellCommand`, not an action.
- `test_a_whitespace_free_local_script_is_classified_by_its_text` —
  `run: ./x.sh` gives `ActionUse("./x.sh")`, since the record keeps only the
  text and a definition is classified by the same text.
- `test_every_main_yml_step_is_classified_by_its_kind` — over every step of
  every job in `.github/workflows/main.yml`: a `uses` step gives an
  `ActionUse` whose action holds no `@`; a `run` of only `mise run` lines
  gives a `TaskRun` of every task those lines name; any other `run` gives a
  `ShellCommand`. The expected kind is worked out from the parsed step's own
  `uses` and `run`, not through `identity_of_command`.
- `test_a_step_record_without_a_command_has_no_identity` —
  `identity_of_step_record(step)` is `None` when `command` is
  `NotReported`, whether GitHub supplied the step or no workflow step
  matches it.
- `test_the_probe_identity_is_the_identity_of_the_probe_command` —
  `identity_of_command(RUNNER_SPEED_COMMAND) == PROBE_IDENTITY`.

#### 2. Production code

**File**: `tasks/shared/ci_timing/step_identity.py` (new)

```python
@dataclass(frozen=True, slots=True)
class TaskRun:
    tasks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ActionUse:
    action: str


@dataclass(frozen=True, slots=True)
class ShellCommand:
    text: str


type StepIdentity = TaskRun | ActionUse | ShellCommand

PROBE_IDENTITY: Final = TaskRun((RUNNER_SPEED_TASK,))


def identity_of_definition(step: WorkflowStep) -> StepIdentity: ...
def identity_of_command(command: str) -> StepIdentity: ...
def identity_of_step_record(step: StepRecord) -> StepIdentity | None: ...
```

The rules:

- A `run` is parsed in two stages. It is first split into invocations on
  new lines and `&&`, dropping blank ones. When every invocation is `mise
  run <rest>`, each `<rest>` is split on mise's ` ::: ` separator into task
  texts, arguments included, and the step is a `TaskRun` of all of them in
  order. Otherwise it is a `ShellCommand` of the stripped text.
- A recorded command with no whitespace is an `ActionUse` when it is shaped
  `owner/name[/path]@ref` (the part before `@`) or starts with `./` or
  `docker://` (the whole text). Any other recorded command is parsed as a
  `run`.
- `identity_of_definition(step)` is `identity_of_command(step.command)`, so
  the definition and the record go through one classifier and cannot
  disagree; the classification test over `main.yml` is what pins the join. A whitespace-free `run: ./x.sh` is
  therefore an `ActionUse("./x.sh")` on both sides, which matches the same
  way.
- `PROBE_IDENTITY` is the one definition of the probe step that the estimate
  uses. `probe_step.runs_the_probe` keeps recognising the probe by its whole
  command, and the probe-identity test keeps the two in step.
- Each identity has a `__str__` for the report: the tasks joined by `, `,
  the action name, or the command's first line.

### Success Criteria

#### Automated Verification

- [x] The new tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter step_identity`
- [x] `mise run build-system:check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] The classification test covers every step of `main.yml`, so a new
      step shape that the identity misclassifies fails it.

#### Implementation Notes

- Red: with the module absent the file failed to collect; against a stub
  whose functions raised `NotImplementedError`, all 217 of the file's tests
  failed. Green: all 217 pass.
- The classification test is parametrised over every step of `main.yml`:
  194 cases for 194 steps. Mutating the classifier to keep an action's
  `@ref` failed 67 of them; mutating it to accept a `run` with any `mise
  run` line failed only the unit case, since no `main.yml` step mixes a
  task with a command joined by `&&`.
- Four tests beyond the plan's list: an action in a subdirectory keeps its
  path, a step record is known by its recorded command, every identity kind
  appears in `main.yml` (so the classification test cannot pass vacuously
  on one kind), and each identity's report text.
- The whole `test:unit:tasks` lane passed (11572 passed, 1 skipped) before
  this phase was committed. The bare `mise run` was run once, at the end of
  Phase 2, over both phases.

---

## Phase 2: The Release Path Through the Job Graph

### Overview

Find the jobs from `approve-release`'s approval up to and including
`release`, and the branch to count where the path branches.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_release_path.py` (new)

Use an inline fixture workflow parsed with `Workflow.parse`, like
`test_qualification.py:389-441`. The fixture has:

- `build` → `approve-release` → `stage` → `left` and `right` in parallel →
  `release`;
- `assemble`, needed by `release` but not after `approve-release`;
- `docs`, after `release`.

Tests:

- `test_the_path_holds_the_jobs_after_approval_up_to_release` — the jobs are
  `stage`, `left`, `right` and `release`, with no `approve-release`,
  `assemble`, `docs` or `build`.
- `test_the_counted_chain_follows_the_longer_branch` — with `left` > `right`,
  the counted chain is `stage, left, release`; swapping the totals counts
  `right`.
- `test_equal_branches_count_the_first_in_workflow_order` — the tie keeps
  the need that comes first among the workflow's jobs, as
  `JobGraph._chain_to` does. The fixture lists `release`'s needs as
  `[right, left]` while the workflow defines `left` first, so the test pins
  workflow order, not `needs` order.
- `test_a_workflow_without_the_approval_or_release_job_has_no_path` — raises
  `NoReleasePathError`.
- `test_a_release_job_that_does_not_follow_approval_has_no_path` — both jobs
  exist but `release`'s needs closure lacks `approve-release`: raises
  `NoReleasePathError`.
- `test_main_yml_has_a_release_path_ending_in_release` — today's `main.yml`
  gives a path whose last job is `release` and that holds neither
  `approve-release` nor a job after `release`. It does not pin the jobs in
  between, which the release-restructuring items will change.

#### 2. Production code

**File**: `tasks/shared/ci_timing/workflow.py`

- Add `APPROVE_RELEASE_JOB_KEY = "approve-release"` and
  `RELEASE_JOB_KEY = "release"`.
- Add `Workflow.job_keyed(key)` (public), with `needs_closure` and
  `prerelease()` using it.

**File**: `tasks/shared/ci_timing/release_path.py` (new)

```python
@dataclass(frozen=True, slots=True)
class ReleasePath:
    jobs: tuple[WorkflowJob, ...]

    @classmethod
    def of(cls, workflow: Workflow) -> Self: ...

    def counted_chain(
        self, totals: Mapping[str, Fraction]
    ) -> tuple[str, ...]: ...
```

- `of` keeps each job whose `needs_closure` holds `approve-release` and that
  is in `release`'s closure, leaving out `approve-release`, in workflow
  order. It raises `NoReleasePathError` when either job is missing or
  `release`'s closure lacks `approve-release`.
- `counted_chain` takes each path job's total keyed by job key, and walks
  back from `release` to the need on the path with the largest chain total.
  A tie keeps the need first in workflow order, the rule
  `JobGraph._chain_to` applies to measured jobs (D16).

**File**: `tasks/shared/ci_timing/errors.py` — add `NoReleasePathError`,
subclassing `CiTimingRefusedError` like its siblings, so `counted_refusals`
turns it into a one-line refusal with exit 1.

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_path`
- [x] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [x] None beyond review.

#### Implementation Notes

- Red: with `NoReleasePathError` absent the file failed to collect; against
  a stub whose methods raised `NotImplementedError`, all 8 tests failed.
  Green: all 8 pass, as do the existing workflow and qualification tests
  over the renamed `job_keyed`.
- Mutating the walk to prefer the later of two equal branches failed only
  the tie test, so the tie rule is pinned.
- A refusal for a missing job names that job, and the test matches the
  quoted key, so a missing `release` cannot pass on the
  `approve-release` message.
- The counted chain starts from the `release` job by key rather than from
  the last job on the path, so it does not depend on the order the
  workflow file lists its jobs.
- End of phase: `mise run build-system:check` exited 0; the targeted
  tests (419) passed; the corpus check
  `this_repositorys_own_corpus_is_clean` passed; the bare `mise run`
  exited 0 on its first attempt, its `test:unit:tasks` lane at 11583
  passed, 1 skipped.

---

## Phase 3: Prerelease Step Times

### Overview

Give each release-path step its source from the `prerelease` job's
definitions and the given records:

- a pooled median;
- a sum of per-task medians;
- zero for a condition-skipped step;
- excluded for the probe;
- release-only;
- no recorded time.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_prerelease_step_times.py`
(new)

Records are built with `doubles.run_record`/`job_record` and
`StepRecord`s. The prerelease job record is the one named as the fixture
workflow's `prerelease` job.

- `test_a_step_matched_by_task_takes_the_median_of_its_times`
- `test_a_step_matched_by_action_ignores_version_and_inputs`
- `test_a_step_matched_by_command_text`
- `test_a_task_run_twice_in_the_prerelease_job_pools_its_times`
- `test_an_even_count_takes_the_mean_of_the_middle_two`
- `test_a_step_missing_from_one_record_takes_the_median_of_the_rest`
- `test_a_step_with_no_time_in_any_record_has_no_recorded_time`. This covers
  a step skipped in every record with no condition of its own, and a step
  absent from every record because it was added after them.
- `test_a_step_its_condition_skips_on_every_main_run_counts_zero`. The step
  and its prerelease match carry the same `if:`, and every recorded
  occurrence did not run, with at least one present. It is
  `SkippedByCondition(condition)`.
- `test_a_condition_skip_needs_at_least_one_recorded_skip` — a conditioned
  step absent from every record has no recorded time.
- `test_a_condition_skip_needs_the_same_condition_on_the_match` — every
  occurrence skipped, but the prerelease match's `if:` differs, or the
  match has none: no recorded time, not zero.
- `test_a_step_skipped_in_some_records_and_run_in_others_takes_the_median_of_the_runs`
  — no zero is pooled in.
- `test_a_conditioned_step_that_ran_takes_its_median`
- `test_the_runner_speed_probe_is_excluded`
- `test_a_step_running_two_matched_tasks_sums_their_medians`
- `test_a_step_running_two_tasks_matches_a_step_running_both_first` — a
  prerelease step running exactly `a ::: b` gives that step's median.
- `test_a_single_task_takes_no_time_from_a_step_running_it_among_others` —
  a release step running `a`, where only a prerelease step running `a ::: b`
  holds `a`: release-only.
- `test_a_sum_with_a_part_that_has_no_recorded_time_has_no_recorded_time` —
  never a partial sum; the whole step is named, with the part as its
  `missing_part`.
- `test_a_step_running_a_matched_and_an_unmatched_task_is_release_only`
- `test_a_step_matching_nothing_is_release_only`
- `test_a_record_without_the_prerelease_job_contributes_nothing`
- `test_a_record_whose_prerelease_job_did_not_succeed_contributes_nothing` —
  a failed or cancelled job's partial times are not pooled.
- `test_each_record_reports_the_standing_of_its_prerelease_job` — found and
  green, found and not green, or not found under the job's listed names.

#### 2. Production code

**File**: `tasks/shared/ci_timing/prerelease_step_times.py` (new)

```python
@dataclass(frozen=True, slots=True)
class MedianOfPrereleaseSteps:
    identity: StepIdentity
    prerelease_steps: tuple[str, ...]
    times: tuple[Fraction, ...]

    @property
    def seconds(self) -> Fraction: ...


@dataclass(frozen=True, slots=True)
class SumOfTaskMedians:
    parts: tuple[MedianOfPrereleaseSteps, ...]

    @property
    def seconds(self) -> Fraction: ...


@dataclass(frozen=True, slots=True)
class SkippedByCondition:
    condition: str

    @property
    def seconds(self) -> Fraction: ...


@dataclass(frozen=True, slots=True)
class ExcludedProbe:
    @property
    def seconds(self) -> Fraction: ...


@dataclass(frozen=True, slots=True)
class NoRecordedTime:
    identity: StepIdentity
    prerelease_steps: tuple[str, ...]
    missing_part: StepIdentity | None

    @property
    def seconds(self) -> None: ...


@dataclass(frozen=True, slots=True)
class ReleaseOnly:
    identity: StepIdentity


type TimedFromPrerelease = (
    MedianOfPrereleaseSteps
    | SumOfTaskMedians
    | SkippedByCondition
    | ExcludedProbe
    | NoRecordedTime
)


class PrereleaseJobStanding(Enum):
    GREEN = "its prerelease job succeeded; its times are used"
    NOT_GREEN = "its prerelease job did not succeed; its times are not used"
    ABSENT = "no job of the record has the prerelease job's name"


@dataclass(frozen=True, slots=True)
class PooledPrereleaseStep:
    prerelease_steps: tuple[str, ...]
    condition: str | None
    times: tuple[Fraction, ...]
    recorded_skips: int


@dataclass(frozen=True, slots=True)
class PrereleaseStepTimes:
    by_identity: Mapping[StepIdentity, PooledPrereleaseStep]
    standings: Mapping[RunReference, PrereleaseJobStanding]

    @classmethod
    def of(
        cls, prerelease: WorkflowJob, records: Sequence[CiRunRecord]
    ) -> Self: ...

    def source_of(
        self, step: WorkflowStep
    ) -> TimedFromPrerelease | ReleaseOnly: ...
```

- Times come from `Reported` execution seconds via `exactly`, only from a
  prerelease `JobRecord` that is `green`. They are pooled across every such
  record and every prerelease step of the same identity.
- Each record's prerelease job is found by the current workflow's
  `prerelease()` job and its `listed_names`, as the rest of the tool finds
  it. A record holding it under no listed name is `ABSENT`, so a renamed job
  shows as a standing in the runs read rather than as unexplained missing
  times.
- `source_of` applies its rules in this order, each a small named helper,
  and the first that applies wins:
  1. the step's identity is `PROBE_IDENTITY`: `ExcludedProbe`;
  2. a prerelease step has exactly the step's identity, the whole task list
     included: the condition skip when D1's three conditions hold, else the
     median of its times, else `NoRecordedTime`;
  3. a `TaskRun` of several tasks whose every task is exactly a prerelease
     step's identity: `SumOfTaskMedians`, or `NoRecordedTime` of the whole
     step with `missing_part` naming the first part without a time;
  4. otherwise: `ReleaseOnly`.

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter prerelease_step_times`
- [x] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [x] None beyond review.

#### Implementation Notes

- Red: with the module absent the file failed to collect; against a stub
  whose `of` and `source_of` raised `NotImplementedError` and whose
  `seconds` were unimplemented, all 26 of the file's tests failed. Green:
  all 26 pass.
- The plan's
  `test_a_step_skipped_in_some_records_and_run_in_others_takes_the_median_of_the_runs`
  is named `test_a_step_skipped_in_some_records_takes_the_median_of_its_runs`,
  since the longer name overruns the 80-column line.
- One test beyond the plan's list:
  `test_a_condition_skip_needs_every_match_to_carry_the_condition`. Two
  prerelease steps of one identity pool their times, so the condition the
  skip rule compares is the one every match carries, or none (D19).
- Mutating the pool to take the first match's condition failed only that
  test; mutating the skip rule to accept no recorded skip failed only
  `test_a_condition_skip_needs_at_least_one_recorded_skip`.
- A recorded step whose identity no current prerelease step has is ignored:
  times are pooled only for the definitions of today's `prerelease` job.
- End of phase: `mise run build-system:check` exited 0 and the whole
  `test:unit:tasks` lane passed (11612 passed, 1 skipped). The bare `mise run` was run once, at the
  end of Phase 4, over both phases.

---

## Phase 4: Release-Step Allowances and Their Evidence

### Overview

Read the allowances file strictly, and check each cited allowance against a
re-read record of its cited run.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_release_step_allowances.py`
(new)

- `test_a_cited_allowance_is_read_with_its_citation`
- `test_an_accepted_allowance_is_read_with_who_and_why`
- `test_an_allowance_keyed_by_action_or_command_is_read_as_that_identity` —
  `action = "…"` gives an `ActionUse`, `command = "…"` the identity
  `identity_of_command` gives that text.
- Refusals, each raising `UnreadableReleaseStepAllowancesError` in
  `calibration_file.py`'s `refused()` style: the file's path, the entry's
  position and its step key, then the fault, as in `<path> is not a release
  step allowances file: allowance 3 (tasks = ["release:sign"]) has unknown
  keys ['second']`. Each test asserts the message:
  - an unknown key;
  - no or two step keys (`tasks`/`action`/`command`);
  - both or neither of `citation` and `acceptance`;
  - a non-decimal or non-positive `seconds`;
  - a wrong `format_version`;
  - two allowances for one identity, naming both positions and the
    identity;
  - a missing file, an unreadable file, and a file that is not TOML. Unlike
    `calibration_file.py`, a missing file is never read as empty, so a
    mistyped `--allowances` path cannot pass for an estimate with every
    allowance missing.
- `test_cited_evidence_holds_within_five_percent` — 5051 s cited, re-read
  5051 s, allowance 5300 s: holds. Allowance 5400 s: does not hold, naming
  the difference. Allowance 4790 s, below: does not hold.
- `test_the_tolerance_is_taken_of_the_measurement` — measured 100 s,
  allowance 95.2 s holds; 5% of the allowance would refuse it.
- `test_cited_evidence_needs_the_stored_measurement_to_match_the_record`
- `test_cited_evidence_from_an_unreadable_run_is_unavailable` — gives
  `CitedRunUnavailable` carrying the read's refusal and remedy.
- `test_cited_evidence_naming_a_missing_job_does_not_hold`
- `test_cited_evidence_naming_a_missing_or_ambiguous_step_does_not_hold`
- `test_a_skipped_cited_step_does_not_hold`

#### 2. Production code

**File**: `tasks/shared/ci_timing/release_step_allowances.py` (new)

```python
RELEASE_STEP_ALLOWANCES_FILE: Final = Path(__file__).with_name(
    "release_step_allowances.toml"
)
RELEASE_STEP_ALLOWANCES_FORMAT_VERSION: Final = 1


@dataclass(frozen=True, slots=True)
class MeasurementCitation:
    run: RunReference
    job: str
    step: str
    measured_seconds: Fraction
    why: str


@dataclass(frozen=True, slots=True)
class RecordedAcceptance:
    accepted_by: str
    why: str


@dataclass(frozen=True, slots=True)
class ReleaseStepAllowance:
    identity: StepIdentity
    seconds: Fraction
    evidence: MeasurementCitation | RecordedAcceptance


@dataclass(frozen=True, slots=True)
class EvidenceHolds:
    remeasured_seconds: Fraction


@dataclass(frozen=True, slots=True)
class EvidenceDoesNotHold:
    why: str


@dataclass(frozen=True, slots=True)
class CitedRunUnavailable:
    why: str


type CitationCheck = EvidenceHolds | EvidenceDoesNotHold | CitedRunUnavailable


def load_release_step_allowances(
    path: Path,
) -> tuple[ReleaseStepAllowance, ...]: ...


def check_citation(
    citation: MeasurementCitation,
    allowance_seconds: Fraction,
    cited: CiRunRecord | UnreadableRun,
) -> CitationCheck: ...
```

- The allowance must lie within 5% of the re-read measurement, either side,
  and the stored `measured_seconds` must equal it.
- Only `EvidenceHolds` counts the allowance. `CitedRunUnavailable` leaves
  the step incomplete like `EvidenceDoesNotHold`, but says the copy is
  missing rather than the measurement wrong, and carries the copy source's
  remedy.

**Refactor first, under the existing accuracy tests**: the estimate and the
accuracy check share three things that today are private to `accuracy.py`.
Move them, with `accuracy.py` importing them back and its tests staying
green, before the new tests are written:

- `UnreadableRun` to `tasks/shared/ci_timing/unreadable_run.py`;
- `DURATION_TOLERANCE` and a public `within_duration_tolerance(value, *,
  of: reference)`, extracted from `_within`, to
  `tasks/shared/ci_timing/duration_tolerance.py`. The band is 5% of the
  keyword `of`: accuracy passes its reference figure, the citation check
  the re-read measurement;
- the name lookups behind `_job` and `_step_execution`, as
  `job_named_in(record, name) -> JobRecord | RecordLookupFault` and
  `step_named_in(job, name) -> StepRecord | RecordLookupFault` in
  `tasks/shared/ci_timing/record_lookup.py`, with `RecordLookupFault(why)`
  defined there, so a missing or ambiguous job or step is reported the same
  way by both. Accuracy keeps its job-id lookup, its `Unmeasured` wrapper and
  its minutes conversion on top; the citation check reads seconds.

**File**: `tasks/shared/ci_timing/errors.py` — add
`UnreadableReleaseStepAllowancesError`, subclassing
`CiTimingRefusedError`.

The file format:

```toml
format_version = 1

[[allowance]]
tasks = ["release:prepare"]
seconds = "5051"

[allowance.citation]
run = "51522550007/2"
job = "Create prerelease"
step = "Prepare prerelease"
measured_seconds = "5051"
why = "…"
```

An unevidenced allowance has `[allowance.acceptance]` with `accepted_by` and
`why` instead. A cited run is re-read from the `--copies` root the estimate
is given, so its saved copy must sit there; the README paragraph and
`--copies`' help say so (Phase 6).

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_step_allowances`
- [x] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [x] None beyond review.

#### Implementation Notes

- Refactor first: `UnreadableRun`, `DURATION_TOLERANCE` with
  `within_duration_tolerance`, and `job_named_in`/`step_named_in` with
  `RecordLookupFault` moved to their own modules. `accuracy.py` keeps its
  job-id lookup and wraps a fault as `Unmeasured`; `measure.py` and
  `test_accuracy.py` import `UnreadableRun` from its new home rather than
  through `accuracy.py`. The 2934 accuracy and measure tests stayed green.
- Red: with the error class absent the file failed to collect; against a
  stub whose two functions raised `NotImplementedError`, all 39 of the
  file's tests then written failed. Green: all 39 pass.
- Refusal tests beyond the plan's list, added after the first green and
  each seen passing against code already written: an unknown key in the
  file and in a citation, a `tasks` that is not a list of task names, a
  citation run that is not a run reference, a missing citation key, and a
  value of the wrong kind (the allowances not tables, a non-string, an
  evidence key that is not a table). 46 tests in all.
- Mutating the check to take 5% of the allowance failed only
  `test_the_tolerance_is_taken_of_the_measurement`; dropping the
  stored-measurement comparison failed only
  `test_cited_evidence_needs_the_stored_measurement_to_match_the_record`.
- Seconds in a citation check's message are written with
  `calibration_file.decimal_text`, so a fractional measurement reads as a
  decimal, not a ratio.
- The refactor is its own commit, green under the existing tests, before
  the allowances commit.
- End of phase: `mise run build-system:check` exited 0; the targeted tests
  (3417) passed; the corpus check `this_repositorys_own_corpus_is_clean`
  passed; the bare `mise run` exited 0 on its first attempt, its
  `test:unit:tasks` lane at 11667 passed, 1 skipped. It covers Phases 3
  and 4.

---

## Phase 5: The Release Estimate and Its Report

### Overview

Compose the path, the prerelease times and the allowances into a
`ReleaseEstimate`, and render it. This phase carries criteria 1 and 2 of the
work item.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_release_estimate.py` (new)

One fixture workflow, one set of records with known step times, and one
allowances tuple cover every case of criterion 1. Each is asserted on the
domain object with exact `Fraction`s:

- the expected total, and `RELEASE_AIM` of 10–15 min;
- a step matched by task;
- a no-task step matched by action, with different inputs and version;
- a release step running two tasks, one of which matches: release-only;
- a release step running two tasks that both match: the sum of their
  medians;
- a step matched by command;
- a step whose task appears twice in the prerelease job: pooled;
- a release step repeated twice: counted twice;
- a release-only step with a cited allowance that holds;
- a release-only step with an unevidenced, accepted allowance;
- a release-only step with no allowance: incomplete, named;
- a matched step skipped in every record with no condition of its own:
  incomplete, named;
- a step its own condition skips on every `main` run: zero, named with the
  condition;
- the runner-speed probe: excluded, named;
- a matched step missing from one of several records: the median of the
  rest;
- an even number of records;
- an unused allowance: reported;
- a cited allowance that does not hold: incomplete, named.

Criterion 2's job-graph case uses Phase 2's fixture shape, with steps whose
times make `left` the longer branch:

- `test_the_total_follows_the_longer_branch_through_both_jobs` — the total
  is `stage + left + release`, and excludes `approve-release`, `assemble`
  and `docs`.
- `test_the_estimate_lists_the_runs_read_with_their_qualification` — run id,
  attempt, qualifying or not, provisional or not, and its prerelease job's
  standing.
- `test_an_incomplete_step_on_an_uncounted_branch_marks_the_estimate_incomplete`
- `test_a_cited_allowance_whose_run_is_unavailable_is_incomplete_and_says_why`
- `test_a_workflow_without_a_prerelease_job_has_no_estimate` — raises
  `NoPrereleaseJobError`, rather than treating every step as release-only.
- `test_the_aim_holds_at_or_under_its_longest` — 1 s, 599 s, 600 s and
  900 s meet `RELEASE_AIM`; 901 s does not (D33).

**File**: `tests/unit/tasks/shared/ci_timing/test_release_estimate_report.py`
(new)

- `test_the_report_opens_with_the_total_beside_the_aim`
- `test_an_incomplete_estimate_says_so_in_its_opening_line` — `INCOMPLETE`,
  the total as "at least", and the count of steps without a time.
- `test_a_complete_estimate_says_so`
- `test_every_step_is_listed_with_its_source` — the matched prerelease steps
  and their median, the sum's parts, the allowance with its citation and
  check, or its acceptance with who and why.
- `test_each_step_shows_seconds_beside_minutes` — 13 s reads `0.2 min
  (13 s)`; 4326 s reads `72.1 min (4326 s)`.
- `test_the_report_lists_each_run_with_its_qualification_and_standing`
- `test_the_report_marks_a_job_off_the_counted_chain`
- `test_a_condition_skipped_step_is_named_with_its_condition`
- `test_the_probe_is_named_as_excluded`
- `test_a_missing_allowance_is_listed_with_a_stanza_to_paste` — the
  `[[allowance]]` table with its step key and exact value, `seconds = ""`,
  and empty `[allowance.citation]` keys, which `load_release_step_allowances`
  reads back to the same identity once filled.
- `test_unused_allowances_are_listed`
- `test_an_unavailable_cited_run_is_listed_with_its_remedy`
- `test_the_report_names_what_the_estimate_leaves_out` — job setup, post
  steps, the runner queue and the `accelerator-release` lock wait.

#### 2. Production code

**File**: `tasks/shared/ci_timing/release_estimate.py` (new)

```python
@dataclass(frozen=True, slots=True)
class ReleaseAim:
    shortest: Fraction
    longest: Fraction

    def holds(self, seconds: Fraction) -> bool: ...


RELEASE_AIM: Final = ReleaseAim(Fraction(600), Fraction(900))
LEFT_OUT_OF_THE_ESTIMATE: Final = (
    "job setup (Set up job)",
    "post steps and Complete job",
    "the runner queue",
    "the wait for the accelerator-release lock",
)


@dataclass(frozen=True, slots=True)
class CitedAllowance:
    identity: StepIdentity
    allowance_seconds: Fraction
    citation: MeasurementCitation
    check: CitationCheck

    @property
    def seconds(self) -> Fraction | None: ...


@dataclass(frozen=True, slots=True)
class AcceptedAllowance:
    identity: StepIdentity
    allowance_seconds: Fraction
    acceptance: RecordedAcceptance

    @property
    def seconds(self) -> Fraction: ...


def resolved_allowance(
    allowance: ReleaseStepAllowance,
    cited_runs: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> CitedAllowance | AcceptedAllowance: ...


@dataclass(frozen=True, slots=True)
class MissingAllowance:
    identity: StepIdentity

    @property
    def seconds(self) -> None: ...


type StepSource = (
    TimedFromPrerelease | CitedAllowance | AcceptedAllowance | MissingAllowance
)


@dataclass(frozen=True, slots=True)
class EstimatedStep:
    job: str
    step: str
    source: StepSource

    @property
    def seconds(self) -> Fraction | None: ...

    @property
    def incomplete(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class EstimatedFromRun:
    reference: RunReference
    qualifying: bool
    provisional: bool
    prerelease_job: PrereleaseJobStanding


@dataclass(frozen=True, slots=True)
class ReleaseEstimate:
    workflow: str
    runs: tuple[EstimatedFromRun, ...]
    path_jobs: tuple[str, ...]
    counted_chain: tuple[str, ...]
    steps: tuple[EstimatedStep, ...]
    unused_allowances: tuple[ReleaseStepAllowance, ...]

    @property
    def total_seconds(self) -> Fraction: ...

    @property
    def incomplete_steps(self) -> tuple[EstimatedStep, ...]: ...

    @property
    def complete(self) -> bool: ...


def estimate_release(
    workflow_name: str,
    workflow: Workflow,
    records: Sequence[CiRunRecord],
    allowances: Sequence[ReleaseStepAllowance],
    cited_runs: Mapping[RunReference, CiRunRecord | UnreadableRun],
) -> ReleaseEstimate: ...
```

Rules:

- An incomplete step contributes nothing to its job's total, and the
  estimate is incomplete.
- Every path job's steps are listed. The report marks the jobs off the
  counted chain.
- An allowance whose identity is the identity of no release-only step on the
  path is unused.
- `estimate_release` raises `NoPrereleaseJobError`, a new
  `CiTimingRefusedError` in `errors.py`, when `workflow.prerelease()` is
  `None`.
- `ReleaseOnly` never reaches an `EstimatedStep`: `estimate_release`
  resolves each to a `CitedAllowance` or an `AcceptedAllowance` through
  `resolved_allowance`, which matches on the allowance's evidence, or to a
  `MissingAllowance`, and `StepSource` admits only those and the timed
  prerelease sources.
- Each source carries its own `seconds`. `EstimatedStep.seconds` delegates,
  and `incomplete` is `seconds is None`, so a new source cannot be counted
  without saying its time. `seconds` is `None` only for `NoRecordedTime`,
  `MissingAllowance`, and a `CitedAllowance` whose check is not
  `EvidenceHolds`.

**File**: `tasks/shared/ci_timing/release_estimate_report.py` (new) —
`release_estimate_report(estimate) -> str`. Totals and the aim are in
minutes to one decimal; each step and allowance shows whole seconds beside
its minutes. It follows `comparison_report.py`'s plain-text style, with
`heading: none` sections. Its layout, with illustrative figures:

```text
Release estimate for .github/workflows/main.yml: 180.7 min (10842 s);
aim 10–15 min: not met
  (or) INCOMPLETE: at least 168.3 min over 18 of 21 steps; aim 10–15 min;
  3 steps have no time, listed below

Steps
  release (counted)
    Prepare stable release   84.2 min (5051 s)   allowance, cited:
      51522550007/2 "Create prerelease" / "Prepare prerelease", 5051 s;
      re-read 5051 s, holds
    Withdraw mise's copy …   0.0 min (0 s)       skipped by its condition:
      <if:>
    Probe the runner's speed                     excluded: the probe
    …
Incomplete: none
Unused allowances: none
Runs read
  51498542558/4  qualifying, provisional; prerelease job succeeded
Left out: job setup (Set up job); post steps and Complete job; …
```

A missing allowance is listed under "Incomplete" with the `[[allowance]]`
stanza to paste into the allowances file.

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_estimate`
- [x] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [x] The report reads clearly for a fixture estimate printed in a test
      failure message.

#### Implementation Notes

- Red: with `NoPrereleaseJobError` absent the estimate file failed to
  collect; against a stub whose properties and `estimate_release` raised
  `NotImplementedError`, all 31 of its tests failed. With the report module
  absent its file failed to collect; against a stub raising
  `NotImplementedError`, all 25 of its tests failed. Green: all 56 pass.
- Two of the plan's test names overrun the 80-column line and are renamed:
  `test_a_cited_allowance_whose_run_is_unavailable_is_incomplete_and_says_why`
  is `test_an_unavailable_cited_run_leaves_its_step_incomplete`, and
  `test_an_incomplete_step_on_an_uncounted_branch_marks_the_estimate_incomplete`
  is `test_an_incomplete_step_off_the_counted_chain_is_incomplete`. D13 and
  D18 now point at the new names.
- Tests beyond the plan's list: the estimate's workflow, path and counted
  chain; the order its steps are listed in; a complete estimate with no
  incomplete step; a total outside the aim reading "not met"; the singular
  "1 step has no time"; a cited allowance that does not hold showing its
  figure and why; a step without a recorded time, whole or by a part; "none"
  for no unused allowance; and the whole report of a complete estimate, line
  by line.
- The aim reads "aim 10-15 min", with a hyphen rather than the plan's en
  dash, which ruff refuses as an ambiguous character (D26).
- The stanza for a missing allowance is written for each identity kind,
  filled in, and read back by `load_release_step_allowances` to the same
  identity. Its step key comes from a new `allowance_step_key` beside the
  loader, so the file format is written and read in one module (D28).
- The fixture estimate's report, printed while checking the manual item,
  reads as the plan's layout with one step per line and the incomplete steps
  repeated with their reasons under "Incomplete:".
- End of phase: `mise run build-system:check` exited 0 and the whole
  `test:unit:tasks` lane passed (11729 passed, 1 skipped). The bare `mise run` was run
  once, at the end of Phase 6, over both phases.

---

## Phase 6: The `measure:estimate-release` Command and Its Guards

### Overview

Expose the estimate as an offline operator command, fenced out of `check`,
`default` and every workflow. This phase carries criterion 4 and decision 6.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/test_measure.py`

- `TestEstimateReleaseTask`, named like its siblings `TestCiRunTask` and
  `TestCheckCiAccuracyTask`, run over committed fixture copies under
  `tests/unit/tasks/fixtures/ci-timing/copies/` with a fixture workflow and
  allowances file:
  - offline, the command prints the report;
  - it makes no request (`API requests: 0`);
  - it reads cited runs from the same copies root;
  - no `--run` refuses with exit 1 and `NoRunsNamedError`'s message, as
    `measure:check-coverage` does;
  - an unreadable estimate run refuses with exit 1;
  - an unreadable cited run lists the allowance as unavailable, with the
    copy's remedy;
  - a malformed allowances file refuses with exit 1 and names the entry;
  - a workflow with no release path, or with no prerelease job, refuses with
    exit 1;
  - a missing or unreadable workflow file, one whose YAML does not parse,
    and one that is empty or not a mapping each refuse with exit 1 through
    `UnreadableWorkflowFileError`;
  - an incomplete estimate prints and exits 0;
  - `--workflow` and `--allowances` default to `.github/workflows/main.yml`
    and `RELEASE_STEP_ALLOWANCES_FILE`. The test captures the paths handed
    to the workflow reader and the allowances loader rather than reading
    them, since the committed allowances file arrives only in Phase 7.
- `TestMeasureNamespaceDocs.test_the_release_estimate_is_documented` —
  `measure:estimate-release`, `--run`, `--workflow`, `--allowances`,
  `release_step_allowances.toml`, "release-only step", "skipped by its
  condition", "left out".

**File**: `tests/unit/tasks/test_mise.py` — add `measure:estimate-release` to
`test_the_measure_module_is_reached_by_at_least_one_task`. The existing
`check`/`default` fence then covers it.

**File**: `tests/unit/tasks/test_workflows.py`

- Add `measure.estimate_release.body` to `CI_TIMING_TASK_BODIES`.
- Build the fence on an injectable `_measure_task_offences(workflow,
  reached)`, as `_ci_timing_offences` is built. `reached` maps one task name
  to its `depends` closure: `task_graph().closure` for the real graph,
  `graph.closure` in the synthetic helper. It is never the job-level
  `tasks_reached_by`, which finds a job's tasks with `tasks_run_by`. A step
  offends when any task `tasks_named_by_step` finds in its `run`, or any
  task `reached` from one of those, starts with `measure:`.
- `test_no_workflow_runs_a_measure_task` — parametrised over
  `workflow_paths`, against the real task graph.
- `test_the_measure_fence_catches_a_measure_task_run_by_a_step` — a
  synthetic step running `mise run measure:estimate-release` is caught.
- `test_the_measure_fence_catches_a_measure_task_in_a_multi_task_step` —
  `mise run lint ::: measure:x`, and `mise run -q measure:x`.
- `test_the_measure_fence_catches_a_measure_task_reached_through_a_dependent`
  — a step running a non-measure task whose `depends` holds `measure:x`,
  and `mise run lint ::: foo` where `foo`'s `depends` holds `measure:x`.
- `test_the_measure_fence_leaves_the_harness_smoke_check_alone` — a step
  running `mise run test:integration:measure` is not caught.

**File**: `tests/unit/tasks/test_mise_task_graph.py` — a
`TestTasksNamedByStep` class, written first: a single task, `a ::: b`,
`-q a`, two invocations joined by `&&`, by `;` and by `|`, a task followed by
arguments (`mise run test:integration:measure -- --engine=git` names only
the task), and a `run` with no `mise run`.

**File**: `tests/unit/tasks/mise_task_graph.py` — add
`tasks_named_by_step(run)`. It splits a `run` into invocations on new lines,
`&&`, `;` and `|`; in each `mise run` invocation it drops leading `-` options
and splits the rest on ` ::: `, taking each group's first word as a task.
`tasks_run_by` and `tasks_run_by_step` stay as they are, so the existing
fences and their users are unchanged.

Run the new tests and see each fail before the command exists. The
parametrised real-workflow fence is a guard that starts green, since no
workflow runs a `measure:*` task today; its synthetic catch tests are the
ones that fail first.

#### 2. Production code

**File**: `tasks/measure.py` — add `@task(name="estimate-release",
iterable=["run"], help={…})` with `run`, `workflow`, `allowances`, `offline`,
`copies`, `signatures` and `repository`. The help strings:

- `run`: "A Main run to estimate from, as <run-id>/<attempt>. Required;
  repeat once per run";
- `workflow`: "The workflow file to estimate (default
  .github/workflows/main.yml)";
- `allowances`: "The release step allowances file (default
  tasks/shared/ci_timing/release_step_allowances.toml)";
- `copies`: `_COPIES_HELP`, followed by "Cited runs are re-read from this
  root too";
- `signatures`: `_SIGNATURES_HELP`; `offline` and `repository` as in
  `measure:compare-ci`.

The body:

- runs inside `counted_refusals()`;
- refuses with `NoRunsNamedError` when no `--run` is given;
- reads the workflow file, raising `UnreadableWorkflowFileError` (a new
  `CiTimingRefusedError` in `errors.py`) for a missing or unreadable file,
  YAML that does not parse, or a document that is not a mapping;
- reads each `--run` with `record_for` over `_copy_source(copies)`;
- reads each cited run through `_records_by_reference(references, …)`,
  extracted from `check_ci_accuracy`'s read loop, which then uses it too.
  It differs from `_records_and_unread`, which `check-coverage` uses, in
  returning a mapping keyed by reference that keeps each refusal in place,
  which both the accuracy check and the cited-run check look up by
  reference;
- calls `estimate_release` and prints `release_estimate_report`;
- exits 0 whenever an estimate is produced, complete or not.

**File**: `mise.toml` — add `[tasks."measure:estimate-release"]` with
`description = "Estimate the release time from approval to publication from
saved Main runs and the release step allowances (network unless --offline,
gh auth)"`, `depends = ["deps:install:python"]` and `run = "invoke
measure.estimate-release"`. Use the existing "Deliberately NOT in the
aggregate `check`, the bare `default` task, or any workflow" preamble.

**File**: `tasks/README.md`

- In "#### CI timing", add `measure:estimate-release` to the command list,
  change "All six" to "All seven", and say the guard in `test_workflows.py`
  also keeps every `measure:*` task out of every workflow by its name.
- Add a `##### Release estimate` subsection after "Coverage against the
  baseline inventory", with an invocation block and its refusals. It covers
  the release path, the matching rules, condition-skipped and probe steps,
  allowances and their evidence, that a cited run's saved copy must sit in
  the `--copies` root given, the incomplete opening line, and what is left
  out.

**File**: `tests/unit/tasks/fixtures/ci-timing/copies/` — add the minimal
copy or copies the command test needs. Use the `main/` layout already there,
trimmed to the jobs, steps and log lines the estimate reads.

### Success Criteria

#### Automated Verification

- [x] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter "EstimateReleaseTask or release_estimate_is_documented or measure_fence or measure_task or measure_module_is_reached or TasksNamedByStep"`
- [x] `mise run check` exits 0
- [x] `mise run` exits 0

#### Manual Verification

- [x] `mise run measure:estimate-release -- --help` names every option.

#### Implementation Notes

- Refactor first: `check_ci_accuracy`'s read loop became
  `_records_by_reference`, its own commit, with the 57 accuracy tests green.
- Red: with the task absent, `test_measure.py` and `test_workflows.py`
  failed to collect. Against a stub task raising `NotImplementedError`, 18
  tests failed: every `TestEstimateReleaseTask` behaviour test, the
  documentation test and the mise reach test. With `tasks_named_by_step`
  absent its test file failed to collect; against a stub, its 10 cases
  failed. Green: all pass.
- The fence is test code, so its synthetic catch tests could not fail
  before it existed. Each was instead seen to bite: ignoring the `depends`
  closure failed both dependent cases, and finding tasks with
  `tasks_run_by_step` instead of `tasks_named_by_step` failed both
  multi-task cases and the `::: foo` dependent case. The fence over the real
  workflows starts green, as the plan expected.
- No new fixture copy is added. The existing `main` copy (run
  48501144593/1) already holds a green "Create prerelease" job, and its own
  workflow file has the `approve-release` and `release` jobs, so the command
  tests estimate over it with the fixture workflow and an allowances file
  citing its prerelease steps (5607 s, 12 s and 520 s). The estimate is
  complete over it (D29).
- The `UnreadableWorkflowFileError` refusals live in a new
  `read_workflow_file` beside `Workflow`, so the task stays a thin reader.
  The task imports the domain `estimate_release` as `estimate_release_time`,
  since the task itself is `estimate_release`.
- Tests beyond the plan's list: each argument has help, and the run's
  qualification line appears in the printed report.
- `test_runner_speed_calibration_is_documented` pinned the README's "All
  six"; it now pins "All seven", as the plan's README change requires.
- With no committed allowances file yet, an offline run against an empty
  copies root refuses with exit 1, naming the missing
  `release_step_allowances.toml`, until Phase 7 writes it.
- End of phase: `mise run build-system:check` and `mise run check` exited 0;
  the targeted tests (375) passed; the corpus check
  `this_repositorys_own_corpus_is_clean` passed; the bare `mise run` exited
  0 on its first attempt, its `test:unit:tasks` lane at 11765 passed, 1
  skipped. It covers Phases 5 and 6.

---

## Phase 7: Save the Runs, Write the Allowances, Estimate the Real Release

### Overview

Save copies of the runs the estimate uses, commit allowances for the three
release-only steps, and check criterion 3 against `main.yml` as it merges.

### Changes Required

#### 1. Save the runs' copies

Read each run once over the network into the default writable root:

```bash
mise run measure:ci-run -- 51498542558/4
mise run measure:ci-run -- 51522550007/2
```

Then look for later candidates: `main` push runs after 51498542558 whose
`Create prerelease` job succeeded.

```bash
gh run list --workflow main.yml --branch main --event push \
  --limit 20 --json databaseId,attempt,headSha,conclusion,createdAt
```

Read each candidate with `measure:ci-run`. Keep it only if its record
qualifies and its workflow holds every timed release-path step. Vet it once
the allowances file is written (§3): an estimate over it alone
(`measure:estimate-release -- --run <it> --offline`) lists under
"Incomplete" nothing, or only "Withdraw mise's copy of the job token" for a
run that lacks that step. Add each kept run to `RUNS` below and save its
copy as for the others.

Two terms are used from here on: the **saved root** is `$SAVED`, and the
**copies root** is `$SAVED/copies`, the directory `--copies` takes. Copy
only each kept attempt's directory, so no other attempt comes with it, and
record the checksums:

```bash
SAVED=~/.local/share/accelerator/pp-1046-release-estimate
RUNS="51498542558/4 51522550007/2"
for run in $RUNS; do
  id=${run%/*}; attempt=${run#*/}
  mkdir -p "$SAVED/copies/$id"
  cp -R ".accelerator-measure/ci/$id/attempt-$attempt" "$SAVED/copies/$id/"
done
(cd "$SAVED" && find copies -type f -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
```

Every later read is offline from the copies root.

#### 2. Tests first for the committed file

**File**: `tests/unit/tasks/shared/ci_timing/test_release_step_allowances.py`

- `test_the_committed_allowances_file_is_readable` — it loads
  `RELEASE_STEP_ALLOWANCES_FILE`. It fails until the file exists.
- `test_each_committed_citation_states_its_allowance_as_measured` — each
  cited allowance's `seconds` equals its `measured_seconds`.

Neither test names the release-only steps. Which steps need an allowance is
the estimate's to report (D14), and is checked in this phase's manual
verification, so an item that restructures the release changes the file
without a unit test to update.

#### 3. The allowances file

**File**: `tasks/shared/ci_timing/release_step_allowances.toml` (new)

There are three cited allowances. Each cites run 51522550007/2, job "Create
prerelease", and its matching prerelease step:

| Release-only step | Cited step | Seconds by API timestamps |
|---|---|---|
| `release:prepare` | "Prepare prerelease" | 5051 |
| `release:sign` | "Sign prerelease" | 13 |
| `release:finalise` | "Finalise prerelease" | 683 |

- Take the seconds from the re-read record, not this table.
- Set each `seconds` equal to its `measured_seconds`.
- Each `why` says plainly: "No release has run on the current pipeline; the
  matching prerelease step does the same work under the same depends and
  stands in as its measurement."

### Success Criteria

#### Automated Verification

- [x] The two committed-file tests fail before the file exists, then pass:
      `mise run test:unit:tasks --filter committed`
- [x] `sha256sum -c SHA256SUMS` (or `shasum -a 256 -c`) passes in `$SAVED`
- [x] `mise run` exits 0

#### Manual Verification

Run the estimate offline:

```bash
mise run measure:estimate-release -- $(for run in $RUNS; do printf -- '--run %s ' "$run"; done) \
  --offline --copies "$SAVED/copies"
```

Check the output for criterion 3:

- [x] The estimate is not marked incomplete, and no allowance is unused
- [x] Every run reads as qualifying, provisional while it awaits approval,
      with its prerelease job succeeded
- [x] "Prepare post-stable prerelease", "Sign post-stable prerelease" and
      "Finalise post-stable prerelease" are sourced from the `prerelease`
      job. "Prepare post-stable prerelease"'s median is the median of
      "Prepare prerelease" over the saved runs by the API timestamps,
      within 5%. Over the two named runs alone (3590 s, 5051 s) that is
      72.0 min
- [x] "Withdraw mise's copy of the job token" counts 0 and is named as
      skipped by its condition
- [x] "Probe the runner's speed" is named as excluded
- [x] `release:prepare`, `release:sign` and `release:finalise` are
      release-only, each with a cited allowance that holds within 5%
- [x] The left-out list names job setup, post steps, the runner queue and
      the lock wait
- [x] The total sits beside the 10–15 minute aim. Over the two named runs
      alone it is near 3 hours (about 10,840 s by the API timestamps)
- [x] `API requests: 0`

#### Implementation Notes

- Both runs were read with `measure:ci-run`; each copy is provisional, taken
  while the release approval was pending, with its `Create prerelease` job
  succeeded. The first read of 51498542558/4 failed on an HTTP 502 after 3
  requests and was retried once. The tool counted 66 API requests in all:
  1 for the run list, 3 for the failed read, 32 and 30 for the two reads.
  Two later status checks of the run list and PR #336 added 3 more.
- No later run was kept. The three `main` push runs after 51581491839
  (51609594601, 51610587217 and 51611409753, the merges of PRs #335, #315
  and #337) were still queued when checked, so none had a
  prerelease job to time; 51581491839 failed. `RUNS` stays the two named
  runs. PR #336 had not merged, and `main.yml` here matches `main` at
  b2efb670.
- The saved root holds only the two attempts' directories, 66 files, with
  `SHA256SUMS` beside them; `shasum -a 256 -c SHA256SUMS` passes.
- Red: with no committed file both new tests failed, naming the missing
  `release_step_allowances.toml`. Green: both pass. The seconds come from
  the re-read record of 51522550007/2: 5051 s, 13 s and 683 s.
- The offline estimate, with the proxies pointed at `http://127.0.0.1:9`
  and a dummy `GH_TOKEN`: 180.7 min (10844 s), aim 10-15 min not met;
  "Incomplete: none"; "Unused allowances: none"; both runs qualifying,
  provisional, their prerelease jobs succeeded; "Prepare post-stable
  prerelease" 72.0 min (4321 s), the half-up median of 3590 s and 5051 s;
  the `Withdraw` step 0 s, skipped by its condition; the probe excluded; the
  three `release:*` allowances hold, each re-read at its stated seconds; the
  left-out list names job setup, post steps, the runner queue and the lock
  wait; `API requests: 0`. Against an empty copies root it refuses with
  exit 1, naming the missing copy.
- End of phase: `mise run build-system:check` exited 0; the targeted tests
  (398) passed; the corpus check `this_repositorys_own_corpus_is_clean`
  passed; the bare `mise run` exited 0 on its first attempt, its
  `test:unit:tasks` lane at 11767 passed, 1 skipped.

---

## Testing Strategy

### Unit Tests

- Step identity: every split form, task order, local and docker actions,
  action version stripping, the probe identity, and the classification of
  every `main.yml` step.
- Release path: membership, the branch choice, ties in workflow order, and
  each way a workflow has no path.
- Prerelease step times: the rule order, pooling, even counts, missing
  records, a prerelease job that did not succeed, the condition skip and its
  negative and mixed cases, exact-task matching, the probe, and multi-task
  sums.
- Allowances: strict parsing with its messages, the tolerance base and both
  sides, and evidence checks, an unavailable cited run among them.
- The estimate: every case of criteria 1 and 2, and the aim's bounds.
- The report: the text, the incomplete opening line, seconds beside
  minutes, runs and their standing, the off-chain marker, and the stanza
  for a missing allowance.

### Integration Tests

- The `measure:estimate-release` command offline over committed fixture
  copies, with no request made, and each of its refusals.
- The fences: `check`/`default` and every workflow, through a step's own
  tasks, a multi-task step, and a dependent task.

### Manual Testing Steps

1. Save the copies and checksums (Phase 7).
2. Run the real estimate offline and check criterion 3's items.
3. Run once more with `--copies` pointing at an empty directory. It refuses
   with a clear message and exit 1.

## Performance Considerations

The estimate rebuilds each record from its copy, as every CI timing command
does. Two to a few runs read in seconds. It makes no request when offline.

## Migration Notes

There are none: there is no record format change, no new workflow step, and
no data migration. Copies saved by `measure:ci-run` under
`.accelerator-measure/ci/` stay where they are; the saved root is a copy.

## References

- Work item: `meta/work/PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Review: `meta/reviews/work/PP-1046-estimate-the-release-time-from-prerelease-runs-review-1.md`
- Research: `meta/research/codebase/2026-12-24-PP-1046-release-time-estimate.md`
- CI timing tool plan: `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`
- Saved-root precedent: `meta/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory.md`
- Similar strict file: `tasks/shared/ci_timing/calibration_file.py`
- Existing workflow fence: `tests/unit/tasks/test_workflows.py:894-1010`

## Decision Log

Kept by implement-plan as this plan is implemented: each choice a reasonable
engineer could have made differently. Not a phase. Entries are append-only;
a changed decision is a new entry that supersedes the old.

### D1: A step its own condition skips on every `main` run counts as zero, named

- **Decided in**: coordinator decision 1
- **Status**: active
- **Alternatives**:
  - mark it incomplete;
  - allow an allowance for a matched step;
  - evaluate the `if:` expression statically.
- **Why**: the step is defined on the path but never runs on `main`, so zero
  is its true time. Naming it with its condition keeps the zero visible.
  Detection needs three things:
  - the release step has its own `if:`;
  - its prerelease match carries the same `if:`;
  - every recorded occurrence did not run, with at least one present.

  This holds without an expression evaluator.
- **Cost**: a conditioned step absent from every record stays incomplete
  until a record holds it.
- **Enforced at**: `tasks/shared/ci_timing/prerelease_step_times.py` —
  `class SkippedByCondition:`
- **Pinned by**: `test_prerelease_step_times.py::test_a_step_its_condition_skips_on_every_main_run_counts_zero`,
  `::test_a_condition_skip_needs_at_least_one_recorded_skip`,
  `::test_a_condition_skip_needs_the_same_condition_on_the_match`

### D2: The estimate reads recent qualifying `main` runs that hold every current release-path step

- **Decided in**: coordinator decision 2
- **Status**: active
- **Alternatives**: the 8 December reference runs; reading the workflow at a
  December commit.
- **Why**: the December runs predate six release-path steps, so the estimate
  over them is always incomplete. The runs read are:
  - 51498542558/4 (PR #334's merge);
  - 51522550007/2 (PR #333's merge);
  - any later qualifying merge read before this item merges.

  Their copies are saved under
  `~/.local/share/accelerator/pp-1046-release-estimate/` and read offline.
  A step added after a run read still marks the estimate incomplete.
  Run 51356904161/5 has the same prerelease definition as 51498542558. It is
  left out to keep to the coordinator's set. Adding it needs no code change.
- **Cost**: two runs give a thin median, and `prerelease:prepare` reads
  72.0 min rather than the December 90.4.
- **Enforced at**: Phase 7's saved root and invocation.
- **Pinned by**: Phase 7's manual verification.

### D3: Allowances are `ReleaseStepAllowance`s citing the matching prerelease steps

- **Decided in**: coordinator decision 3
- **Status**: active
- **Alternatives**: unevidenced acceptance; allowances named `Allowance`.
- **Why**: no release has run on the current pipeline, and each `why` says
  so. The matching prerelease step does the same work under the same
  `depends`. The name keeps clear of `accuracy.Allowance`.
- **Cost**: each allowance cites one run, not a median.
- **Enforced at**: `tasks/shared/ci_timing/release_step_allowances.py` —
  `class ReleaseStepAllowance:`; `release_step_allowances.toml`
- **Pinned by**: `test_release_step_allowances.py::test_each_committed_citation_states_its_allowance_as_measured`;
  the release-only steps it covers by Phase 7's manual verification

### D4: The runner-speed probe step is excluded

- **Decided in**: coordinator decision 4
- **Status**: active
- **Alternatives**: count it.
- **Why**: job execution elsewhere in the tool leaves it out.
- **Cost**: none.
- **Enforced at**: `step_identity.py` — `PROBE_IDENTITY`;
  `prerelease_step_times.py` — `class ExcludedProbe:`
- **Pinned by**: `test_prerelease_step_times.py::test_the_runner_speed_probe_is_excluded`

### D5: The report names what the estimate leaves out

- **Decided in**: coordinator decision 5
- **Status**: active
- **Alternatives**: estimate job setup and the queues.
- **Why**: job setup, post steps, the runner queue and the release lock wait
  have no workflow definition to match. Naming them keeps the total honest.
- **Cost**: the estimate is a lower bound on wall time.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate.py` —
  `LEFT_OUT_OF_THE_ESTIMATE: Final = (`
- **Pinned by**: `test_release_estimate_report.py::test_the_report_names_what_the_estimate_leaves_out`

### D6: No workflow runs a `measure:*` task

- **Decided in**: coordinator decision 6
- **Status**: active
- **Alternatives**: rely on the existing per-body fence alone.
- **Why**: the per-body fence covers only the CI timing tasks it lists. A
  prefix fence covers every `measure:*` task. `test:integration:measure`,
  which `check-measure-harness` runs on purpose, is outside it.
- **Cost**: none.
- **Enforced at**: `tests/unit/tasks/test_workflows.py` —
  `def _measure_task_offences(workflow, reached):`
- **Pinned by**: `test_workflows.py::test_no_workflow_runs_a_measure_task`,
  `::test_the_measure_fence_leaves_the_harness_smoke_check_alone`

### D7: Steps join across commits by task, versionless action, or command text

- **Decided in**: coordinator decision 7
- **Status**: active
- **Alternatives**: join by display name.
- **Why**: the record keeps the step's command, and display names change
  between commits. The rules:
  - a `run` of only `mise run` segments is known by its tasks, arguments
    included;
  - a `uses` step is known by its action without `@ref`;
  - any other step is known by its stripped command text.
- **Cost**: a re-folded `run:` text becomes a new identity.
- **Enforced at**: `tasks/shared/ci_timing/step_identity.py` —
  `def identity_of_command(command: str) -> StepIdentity:`
- **Pinned by**: `test_step_identity.py::test_every_main_yml_step_is_classified_by_its_kind`

### D8: No measured job's work changes, and only work items in `meta/work/` are referenced

- **Decided in**: coordinator decision 8
- **Status**: active
- **Alternatives**: none considered.
- **Why**: the estimate measures the pipeline and must not alter it.
- **Cost**: none.
- **Enforced at**: the plan's scope.
- **Pinned by**: review.

### D9: Strict TDD, domain names, and no references in comments

- **Decided in**: coordinator decision 9
- **Status**: active
- **Alternatives**: none.
- **Why**: the repository's rules.
- **Cost**: none.
- **Enforced at**: every phase's "Tests first" step.
- **Pinned by**: review.

### D10: Cited evidence holds only when the stored measurement matches the re-read record and the allowance lies within 5% of it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check only the 5% band; trust the stored value.
- **Why**: the stored value lets a reader see what was claimed without
  re-reading the run, and matching it to the re-read record shows it was
  copied right. It does not stand in for the re-read: a cited allowance is
  checked only while its run's saved copy sits in the copies root given.
- **Cost**: an allowance rounded away from the measurement fails if beyond
  5%, and a cited allowance lives as long as its run's saved copy.
- **Enforced at**: `release_step_allowances.py` — `def check_citation(`
- **Pinned by**: `test_release_step_allowances.py::test_cited_evidence_needs_the_stored_measurement_to_match_the_record`

### D11: The command reads a workflow file, not a commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read the workflow at a commit through VCS.
- **Why**: the tool stays offline and VCS-free. "The commit where this item
  merges" is the checked-out file at that commit.
- **Cost**: estimating another commit means checking out its file.
- **Enforced at**: `tasks/measure.py` —
  `workflow_name = workflow or DEFAULT_RELEASE_WORKFLOW`
- **Pinned by**: `test_measure.py::TestEstimateReleaseTask`, the test of the
  `--workflow` and `--allowances` defaults

### D12: Runs are not filtered by qualification; each is reported with it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse non-qualifying runs.
- **Why**: the work item takes "a given set" of records, and picking the
  runs belongs to the caller.
- **Cost**: a caller can pass a non-qualifying run; the report shows it.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate.py` —
  `class EstimatedFromRun:`
- **Pinned by**: `test_release_estimate.py::test_the_estimate_lists_the_runs_read_with_their_qualification`,
  `::test_a_non_qualifying_green_run_feeds_the_medians`

### D13: An incomplete step anywhere on the path marks the estimate incomplete

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge only the counted chain.
- **Why**: an incomplete branch might be the longer one, so the counted
  chain cannot be trusted while any path step lacks a time.
- **Cost**: none on today's single-job path.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate.py` —
  `return tuple(step for step in self.steps if step.incomplete)`
- **Pinned by**: `test_release_estimate.py::test_an_incomplete_step_off_the_counted_chain_is_incomplete`

### D14: No test fails when the release path gains an unallowed release-only step

- **Decided in**: work item (Drafting Notes), kept
- **Status**: active
- **Alternatives**: a `mise run` check over the committed file and
  `main.yml`.
- **Why**: the estimate already names a missing allowance, and a new
  guardrail would block the items that restructure the release.
- **Cost**: drift shows only when the estimate is run.
- **Enforced at**: the absence of such a test.
- **Pinned by**: review.

### D15: A step running parallel tasks is known by its tasks in order, and a sum is sequential

- **Decided in**: plan, within D7
- **Status**: active
- **Alternatives**: keep ` ::: ` groups apart in the identity; treat a
  parallel multi-task release step as release-only.
- **Why**: the work item names ` ::: ` among the separators of one task
  list, and sums the medians of a release step's tasks. No step on the
  release path runs tasks in parallel today.
- **Cost**: a release step that runs matched tasks in parallel is
  overstated: its sum exceeds its wall time, which is nearer the longest
  part.
- **Enforced at**: `step_identity.py` — `identity_of_definition`;
  `prerelease_step_times.py` — `class SumOfTaskMedians:`
- **Pinned by**: `test_step_identity.py::test_a_step_running_several_tasks_lists_each_in_order`

### D16: The release path keeps its own longest-chain walk, with `JobGraph`'s tie rule

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a shared longest-chain helper for both.
- **Why**: `JobGraph` walks API jobs with float measured seconds and their
  queue splits; the estimate walks workflow definitions with exact estimated
  totals. A shared helper would join two models that change for different
  reasons. Both break a tie by workflow job order.
- **Cost**: the tie rule is kept in step by a test, not by shared code.
- **Enforced at**: `tasks/shared/ci_timing/release_path.py` —
  `if chain.total > longest.total or not longest.keys:`
- **Pinned by**: `test_release_path.py::test_equal_branches_count_the_first_in_workflow_order`

### D17: Step times come only from a prerelease job that succeeded

- **Decided in**: plan
- **Status**: active
- **Alternatives**: pool every recorded step time.
- **Why**: a failed or cancelled job's step times are partial, and the
  steps after its failure look like condition skips. Runs are still not
  filtered (D12): each run's prerelease job standing is reported.
- **Cost**: a run whose prerelease job failed adds nothing to the medians.
- **Enforced at**: `prerelease_step_times.py` — `class PrereleaseJobStanding(Enum):`
- **Pinned by**: `test_prerelease_step_times.py::test_a_record_whose_prerelease_job_did_not_succeed_contributes_nothing`

### D18: An unavailable cited run leaves its step incomplete, named apart from a failed check

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count the stored measurement unverified.
- **Why**: the work item has the tool re-read the cited run and check it;
  a check that cannot run has not passed. Naming it apart, with the copy
  source's remedy, says the copy is missing rather than the allowance wrong.
- **Cost**: a contributor without the saved copies gets an incomplete
  estimate until they have them.
- **Enforced at**: `release_step_allowances.py` — `class CitedRunUnavailable:`
- **Pinned by**: `test_release_estimate.py::test_an_unavailable_cited_run_leaves_its_step_incomplete`

### D19: A pooled prerelease step's condition is the one all its matches share

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - take the first matching prerelease step's condition;
  - keep every match's condition and require the release step's among them.
- **Why**: the times of every prerelease step of one identity pool, so a
  skip on every recorded occurrence says the shared condition skips them all
  only when every match carries it. A match without the condition could have
  been skipped for another reason.
- **Cost**: an identity whose matches carry different conditions is never
  counted as a condition skip; it stays incomplete until a record holds a
  time for it.
- **Enforced at**: `tasks/shared/ci_timing/prerelease_step_times.py` —
  `return conditions.pop() if len(conditions) == 1 else None`
- **Pinned by**: `test_prerelease_step_times.py::test_a_condition_skip_needs_every_match_to_carry_the_condition`

### D20: A missing allowances file is refused, never read as empty

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read a missing file as no allowances, as
  `calibration_file.py` does.
- **Why**: a mistyped `--allowances` path would otherwise pass for an
  estimate with every allowance missing.
- **Cost**: none; the committed file always exists.
- **Enforced at**: `tasks/shared/ci_timing/release_step_allowances.py` —
  `except FileNotFoundError:`
- **Pinned by**: `test_release_step_allowances.py::test_a_missing_file_is_refused_rather_than_read_as_empty`

### D21: The citation check and the accuracy check share one tolerance and one record lookup

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a tolerance and name lookups private to each check.
- **Why**: both judge a re-read measurement against a stated figure, so a
  missing or ambiguous job or step should read the same in both, and the
  5% band should not drift between them. The band is taken of the keyword
  `of`: the reference figure for accuracy, the re-read measurement for a
  citation.
- **Cost**: a change to the band moves both checks at once.
- **Enforced at**:
  - `tasks/shared/ci_timing/duration_tolerance.py` —
    `def within_duration_tolerance(value: Fraction, *, of: Fraction) -> bool:`
  - `tasks/shared/ci_timing/record_lookup.py` — `class RecordLookupFault:`
- **Pinned by**: `test_release_step_allowances.py::test_the_tolerance_is_taken_of_the_measurement`;
  the accuracy tests

### D22: An allowance's `action` is taken as written

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: strip an `@ref` from it, as a recorded action is
  stripped; classify it through `identity_of_command`.
- **Why**: the file names the step the estimate reports, and the report
  gives an action without its version, so an allowance is written the way
  the estimate names it. A `command` goes through `identity_of_command`, so
  a `mise run` command and a `tasks` list for the same tasks are one
  identity and cannot both be allowed.
- **Cost**: an `action` written with its `@ref` matches no step and shows
  as an unused allowance.
- **Enforced at**: `tasks/shared/ci_timing/release_step_allowances.py` —
  `return ActionUse(table.text(key))`
- **Pinned by**: `test_release_step_allowances.py::test_an_allowance_keyed_by_action_or_command_is_read_as_that_identity`,
  `::test_two_allowances_for_one_identity_are_refused`

### D23: A step is incomplete exactly when its source gives no time

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a list of incomplete source kinds kept beside the step.
- **Why**: each source says its own time, so a new source cannot be counted
  without saying it. An incomplete step adds nothing to its job's total.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate.py` —
  `return self.source.seconds`
- **Pinned by**: `test_release_estimate.py::test_a_release_only_step_with_no_allowance_is_incomplete`,
  `::test_a_cited_allowance_that_does_not_hold_is_incomplete`

### D24: A workflow without a prerelease job is refused

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every release step as release-only.
- **Why**: without the prerelease job no step can be timed, and an estimate
  of allowances alone would pass for a measured one.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate.py` —
  `if (prerelease := workflow.prerelease()) is None:`
- **Pinned by**: `test_release_estimate.py::test_a_workflow_without_a_prerelease_job_has_no_estimate`

### D25: The report rounds seconds and tenths of a minute half up

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: Python's `round`, which rounds a half to even.
- **Why**: an even-count median is often a half second, and half up is what
  a reader expects: 4320.5 s reads as 4321 s.
- **Cost**: none; the domain keeps exact fractions.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate_report.py` —
  `def _nearest(value: Fraction) -> int:`
- **Pinned by**: `test_release_estimate_report.py::test_each_step_shows_seconds_beside_minutes`

### D26: The aim reads with an ASCII hyphen

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's en dash, with ruff's ambiguous-character rule
  suppressed.
- **Why**: ruff refuses an en dash in a string, and the report is plain
  terminal text.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate_report.py` —
  `def _aim() -> str:`
- **Pinned by**: `test_release_estimate_report.py::test_the_report_opens_with_the_total_beside_the_aim`

### D27: The incomplete opening line counts timed steps on the counted chain, and steps without a time on the whole path

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count both over the whole path, or both over the counted
  chain.
- **Why**: "at least N min over T of S steps" describes the total, which
  sums the counted chain; "K steps have no time, listed below" matches the
  "Incomplete" list, which covers the whole path (D13).
- **Cost**: on a branching path the two counts are over different steps.
- **Enforced at**: `tasks/shared/ci_timing/release_estimate_report.py` —
  `f"{opening}INCOMPLETE: at least {_duration(total)} over {len(timed)} "`
- **Pinned by**: `test_release_estimate_report.py::test_an_incomplete_estimate_says_so_in_its_opening_line`

### D28: A missing allowance's stanza is written by the allowances module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: write the step key in the report module.
- **Why**: the module that reads the file's step keys also writes them, so a
  pasted stanza reads back to the step that asked for it.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/release_step_allowances.py` —
  `def allowance_step_key(identity: StepIdentity) -> str:`
- **Pinned by**: `test_release_estimate_report.py::test_a_missing_allowance_is_listed_with_a_stanza_to_paste`

### D29: The command is tested over the existing `main` fixture copy

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add a trimmed copy under
  `tests/unit/tasks/fixtures/ci-timing/copies/`, as the plan suggested.
- **Why**: the `main` copy already holds a green "Create prerelease" job,
  and its own workflow file has the release path, so a new copy would repeat
  it.
- **Cost**: the command tests depend on that copy's step times, and a change
  to the copy changes their figures.
- **Enforced at**: `tests/unit/tasks/test_measure.py` —
  `MAIN_FIXTURE_RUN = "48501144593/1"`
- **Pinned by**: `test_measure.py::TestEstimateReleaseTask::test_offline_it_prints_the_estimate`

### D30: A workflow file that cannot be read as a workflow is refused before any run is read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let a YAML or attribute error escape.
- **Why**: a missing, unreadable, non-YAML, empty or non-mapping file is an
  operator's mistake, and a one-line refusal with exit 1 names it.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/workflow.py` —
  `def read_workflow_file(path: Path) -> Workflow:`
- **Pinned by**: `test_measure.py::TestEstimateReleaseTask::test_a_workflow_file_that_is_not_a_workflow_refuses`,
  `::test_a_workflow_file_that_cannot_be_read_refuses`

### D31: Cited evidence holds only when the cited job succeeded

- **Decided in**: PR #340 review
- **Status**: active
- **Alternatives**: accept any job's step time, as before.
- **Why**: a failed or cancelled job's step times can be cut short, which is
  why the prerelease medians already read only green jobs (D17). A citation
  of such a step would read complete and short.
- **Cost**: a citation of a run whose cited job failed needs a new run.
- **Enforced at**: `release_step_allowances.py` — `if not job.green:`
- **Pinned by**: `test_release_step_allowances.py::test_cited_evidence_from_a_job_that_did_not_succeed_does_not_hold`

### D32: A condition skip counts as zero only when each run skipped it under the same `if:`

- **Decided in**: PR #340 review
- **Status**: active; narrows D1
- **Alternatives**: trust the checked-out `if:` for every recorded skip, as
  before; record each step's condition in the run record.
- **Why**: each run's skips were produced by the workflow at that run's
  commit. If the condition has changed since, the recorded skips say nothing
  about the condition now quoted, so the step has no time. Each run is read
  with the workflow it ran under, taken from its saved copy, so the record's
  schema does not change.
- **Cost**: after a condition changes, the step stays incomplete until a run
  under the new condition is read.
- **Enforced at**: `prerelease_step_times.py` —
  `all(under == condition for under in self.skipped_under)`;
  `run_under_its_workflow.py` — `class RunUnderItsWorkflow:`
- **Pinned by**: `test_prerelease_step_times.py::test_a_condition_skip_needs_the_skip_recorded_under_the_same_condition`,
  `::test_a_condition_skip_needs_every_skip_recorded_under_the_condition`;
  `test_release_estimate.py::test_a_condition_skip_recorded_under_another_condition_is_incomplete`;
  `test_read_path.py::test_a_run_is_read_with_the_workflow_it_ran_under`

### D33: The aim is met by any estimate of 15 minutes or under

- **Decided in**: PR #340 review
- **Status**: active
- **Alternatives**: a two-sided 10-15 minute band, as before, in which a
  release under 10 minutes reads "not met"; a third "below the aim" verdict.
- **Why**: the epic's aim is a ceiling on release time. A release faster
  than 10 minutes beats it, and reporting that as a miss would misjudge the
  work items judged on this figure. The 10 minutes stays in the printed aim
  because it is how the epic states it.
- **Cost**: none.
- **Enforced at**: `release_estimate.py` — `return seconds <= self.longest`
- **Pinned by**: `test_release_estimate.py::test_the_aim_holds_at_or_under_its_longest`;
  `test_release_estimate_report.py::test_a_total_under_the_aim_meets_it`

### D34: The incomplete opening line counts over the counted chain, and names untimed steps off it apart

- **Decided in**: PR #340 review
- **Status**: active; supersedes D27
- **Alternatives**: D27's mix, counting timed steps on the counted chain and
  untimed steps over the whole path.
- **Why**: on a branching path D27 could read "over 3 of 3 steps; 1 step has
  no time". Every count in the line is now over the counted chain, with the
  probe left out as it is of the total. An untimed step off the chain is
  counted in its own clause, saying it may change the chain, because D13
  still marks the estimate incomplete for it.
- **Cost**: the line is longer on a branching path.
- **Enforced at**: `release_estimate_report.py` —
  `def _without_a_time(estimate: ReleaseEstimate) -> str:`
- **Pinned by**: `test_release_estimate_report.py::test_a_step_without_a_time_off_the_counted_chain_is_named_apart`,
  `::test_steps_without_a_time_on_and_off_the_chain_are_counted_apart`,
  `::test_the_probe_is_not_counted_among_the_steps`

### D35: An allowance prints its `why`, and the opening line says how much of the total is from allowances

- **Decided in**: PR #340 review
- **Status**: active
- **Alternatives**: print a cited allowance's run, job and step alone, as
  before.
- **Why**: the `why` is the only place that says no release has run and the
  prerelease step stands in. Without it a cited allowance read like a
  re-read release measurement, and half the total rested on such stand-ins
  with nothing in the report to say so. Every allowance-sourced step now
  opens `allowance: <why>`, and the opening line gives the share of the
  total that comes from allowances on the counted chain.
- **Cost**: the cited lines are longer.
- **Enforced at**: `release_estimate.py` —
  `def seconds_from_allowances(self) -> Fraction:`;
  `release_estimate_report.py` — `def _cited(source: CitedAllowance) -> str:`
- **Pinned by**: `test_release_estimate_report.py::test_every_step_is_listed_with_its_source`,
  `::test_the_opening_line_says_how_much_of_the_total_is_from_allowances`,
  `::test_an_incomplete_opening_line_says_how_much_is_from_allowances`;
  `test_release_estimate.py::test_the_estimate_says_how_much_of_its_total_comes_from_allowances`,
  `::test_allowances_off_the_counted_chain_are_not_part_of_the_total`

### D36: Each allowance cites one measured run, the slower of the two first read, on purpose

- **Decided in**: PR #340 review
- **Status**: active; qualifies D3
- **Alternatives**: cite the run nearest the median; an evidence form that
  takes the median of a prerelease step over the runs read.
- **Why**: a citation is a measurement that can be re-read and checked, and
  the median of two runs is not one run's measurement. Of the two runs
  first read, 51522550007/2 is the slower on all three steps, and an
  overestimate is the safer error for a figure the epic is judged on. Each
  allowance's `why` says so and gives the size of its effect:
  - `release:prepare`: 5051 s against a 4321 s median, 730 s over;
  - `release:sign`: 13 s against 11 s, 2 s over;
  - `release:finalise`: 683 s against 655 s, 28 s over.

  Together they put 760 s (12.7 min) more into the total than the median
  rule would, so the same work is estimated by two rules in the release job:
  `release:prepare` by the slower run, the post-stable `prerelease:prepare`
  by the median.
- **Cost**: the total leans high by about 7%; the stand-ins do not move with
  the medians as more runs are read.
- **Enforced at**: `tasks/shared/ci_timing/release_step_allowances.toml`
- **Pinned by**: `test_release_step_allowances.py::test_each_committed_citation_states_its_allowance_as_measured`

### D37: The `approve-release` job after its approval is named among what the estimate leaves out

- **Decided in**: PR #340 review
- **Status**: active; extends D5
- **Alternatives**: put its steps on the release path so each needs a
  source.
- **Why**: its two steps (the CPU-count echo and the no-op gate) run after
  approval on their own Ubuntu runner, and `release` waits for them. Every
  run read is still awaiting approval, so no run read has measured them,
  and the matching prerelease step runs on macOS, so its median would time
  the echo on the wrong runner. The job costs seconds plus a runner's setup;
  naming it keeps the "from approval" claim honest without an untrue time.
- **Cost**: a step added to the gate later is named only through this line,
  not timed.
- **Enforced at**: `release_estimate.py` — `LEFT_OUT_OF_THE_ESTIMATE: Final = (`
- **Pinned by**: `test_release_estimate_report.py::test_the_report_names_what_the_estimate_leaves_out`

### D38: The report states that a step repeated after related release work is timed as a first run

- **Decided in**: PR #340 review
- **Status**: active
- **Alternatives**: leave the assumption unstated; discount the second
  compile by a guessed factor.
- **Why**: the post-stable `prerelease:prepare` runs in the same job and
  `target/` straight after `release:prepare`'s four-target cross-compile,
  yet takes the median of the prerelease job's first compile. 72.0 of the
  180.7 min rests on that, and no release has measured it. A guessed
  discount would be a figure without evidence; stating the assumption lets
  a reader weigh it until a release measures the step.
- **Cost**: the estimate may overstate the release by up to that step's
  time.
- **Enforced at**: `release_estimate.py` — `ASSUMED_BY_THE_ESTIMATE: Final = (`
- **Pinned by**: `test_release_estimate_report.py::test_the_report_states_what_the_estimate_assumes`

### D39: An incomplete estimate still exits 0

- **Decided in**: PR #340 review
- **Status**: active
- **Alternatives**: exit non-zero when incomplete; an opt-in
  `--require-complete`.
- **Why**: across the `measure:*` family a command that reports a
  measurement exits 0 whatever it measures (`measure:ci-run` with an
  unmeasured runner speed, `measure:compare-ci` on every verdict,
  `measure:calibrate-speed` on every result). Only checks exit 1 on
  what they find: `measure:check-ci-accuracy`,
  `measure:check-coverage` and `measure:baseline-inventory --check`.
  An estimate is a measurement, not a check, and an incomplete one is still
  a true lower bound. A caller that must refuse it reads `INCOMPLETE` in the
  first line. A `--require-complete` flag has no caller yet; PP-1036's loop
  can add one when it needs it.
- **Cost**: a script that checks only `$?` cannot tell an "at least" figure
  from a complete one.
- **Enforced at**: `tasks/measure.py` — `def estimate_release(`
- **Pinned by**: `test_measure.py::TestEstimateReleaseTask::test_an_incomplete_estimate_prints_and_exits_zero`
