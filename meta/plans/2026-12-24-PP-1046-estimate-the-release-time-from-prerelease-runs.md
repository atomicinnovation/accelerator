---
type: "plan"
id: "2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs"
title: "Estimate the Release Time from Prerelease Runs Implementation Plan"
date: "2026-12-24T14:03:00+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1046"
parent: "work-item:PP-1046"
derived_from: ["codebase-research:2026-12-24-PP-1046-release-time-estimate"]
relates_to: ["work-item:PP-1020", "work-item:PP-1029", "work-item:PP-1036", "work-item:PP-1042", "work-item:PP-1014", "plan:2026-12-20-PP-1020-build-the-ci-timing-tool", "plan:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease", "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "measurement", "release", "ci-timing"]
revision: "8f194778266cd9a674f5d7f99234c75ff855eccc"
repository: "accelerator"
last_updated: "2026-12-24T14:03:00+00:00"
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

- `mise run measure:estimate-release -- --run 51498542558/4 --run
  51522550007/2 --offline --copies <saved root>` prints:
  - an estimate that is not incomplete and has no unused allowance;
  - the release job's three `prerelease:*` steps sourced from the
    `prerelease` job, with `prerelease:prepare`'s median 72.0 min within 5%;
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
  mise run b`, a two-line `run`, and `mise run a ::: b` each give
  `TaskRun(("a", "b"))`.
- `test_a_run_mixing_a_task_and_a_command_is_a_command` — `cd x && mise run
  a` gives `ShellCommand`.
- `test_an_action_is_known_without_its_version` — `uses:
  actions/checkout@9c09…` gives `ActionUse("actions/checkout")`, equal to
  the same action at another ref.
- `test_any_other_step_is_known_by_its_command_text` — a `run` with no task
  gives `ShellCommand(run.strip())`.
- `test_a_recorded_command_names_the_identity_of_its_definition` — over every
  step of every job in `.github/workflows/main.yml`,
  `StepIdentity.of_recorded(step.command) == StepIdentity.of_definition(step)`.
- `test_a_github_supplied_step_has_no_identity` — `of_recording(StepRecord)`
  is `None` when `command` is `NotReported`.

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


def identity_of_definition(step: WorkflowStep) -> StepIdentity: ...
def identity_of_recorded(command: str) -> StepIdentity: ...
def identity_of_recording(step: StepRecord) -> StepIdentity | None: ...
```

The rules:

- A `run` is split into segments on new lines, `&&` and mise's ` ::: `
  separator. When every segment is `mise run <task…>`, the step is a
  `TaskRun` of those task texts, arguments included. Otherwise it is a
  `ShellCommand` of the stripped text.
- A recorded command with no whitespace, shaped `owner/name[/path]@ref`, is
  an `ActionUse` of the part before `@`.
- Each identity has a `__str__` for the report: the tasks joined by `, `,
  the action name, or the command's first line.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter step_identity`
- [ ] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] The round-trip test covers every step of `main.yml`, so a new step
      shape that breaks the join fails it.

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
- `test_equal_branches_count_the_first_need` — the tie keeps `needs` order,
  as `JobGraph._chain_to` does.
- `test_a_workflow_without_the_approval_or_release_job_has_no_path` — raises
  `NoReleasePathError`.
- `test_main_yml_has_release_alone_on_its_path` — today's `main.yml` gives
  `("release",)`.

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
  order.
- `counted_chain` walks back from `release` to the need on the path with
  the largest chain total.

**File**: `tasks/shared/ci_timing/errors.py` — add `NoReleasePathError`.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_path`
- [ ] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [ ] None beyond review.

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
- `test_a_conditioned_step_that_ran_takes_its_median`
- `test_the_runner_speed_probe_is_excluded`
- `test_a_step_running_two_matched_tasks_sums_their_medians`
- `test_a_step_running_two_tasks_matches_a_step_running_both_first` — a
  prerelease step running exactly `a ::: b` gives that step's median.
- `test_a_step_running_a_matched_and_an_unmatched_task_is_release_only`
- `test_a_step_matching_nothing_is_release_only`
- `test_a_record_without_the_prerelease_job_contributes_nothing`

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


@dataclass(frozen=True, slots=True)
class SkippedByCondition:
    condition: str


@dataclass(frozen=True, slots=True)
class ExcludedProbe:
    pass


@dataclass(frozen=True, slots=True)
class NoRecordedTime:
    prerelease_steps: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReleaseOnly:
    identity: StepIdentity


type PrereleaseSource = (
    MedianOfPrereleaseSteps
    | SumOfTaskMedians
    | SkippedByCondition
    | ExcludedProbe
    | NoRecordedTime
    | ReleaseOnly
)


@dataclass(frozen=True, slots=True)
class PrereleaseStepTimes:
    @classmethod
    def of(
        cls, prerelease: WorkflowJob, records: Sequence[CiRunRecord]
    ) -> Self: ...

    def source_of(self, step: WorkflowStep) -> PrereleaseSource: ...
```

- Times come from `Reported` execution seconds via `exactly`. They are pooled
  across every record and every prerelease step of the same identity.
- The probe is recognised as `TaskRun((RUNNER_SPEED_TASK,))`.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter prerelease_step_times`
- [ ] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [ ] None beyond review.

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
- Refusals, each raising `UnreadableReleaseStepAllowancesError` with the
  entry's position:
  - an unknown key;
  - no or two step keys (`tasks`/`action`/`command`);
  - both or neither of `citation` and `acceptance`;
  - a non-decimal or non-positive `seconds`;
  - a wrong `format_version`;
  - two allowances for one identity.
- `test_cited_evidence_holds_within_five_percent` — 5051 s cited, re-read
  5051 s, allowance 5300 s: holds. Allowance 5400 s: does not hold, naming
  the difference.
- `test_cited_evidence_needs_the_stored_measurement_to_match_the_record`
- `test_cited_evidence_from_an_unreadable_run_does_not_hold`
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


def load_release_step_allowances(
    path: Path,
) -> tuple[ReleaseStepAllowance, ...]: ...


def check_citation(
    citation: MeasurementCitation,
    allowance_seconds: Fraction,
    cited: CiRunRecord | UnreadableRun,
) -> EvidenceHolds | EvidenceDoesNotHold: ...
```

- The tolerance is `accuracy.DURATION_TOLERANCE`. The allowance must lie
  within 5% of the re-read measurement, and the stored `measured_seconds`
  must equal it.
- `UnreadableRun` comes from `accuracy.py`.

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
`why` instead.

**File**: `tasks/shared/ci_timing/errors.py` — add
`UnreadableReleaseStepAllowancesError`.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_step_allowances`
- [ ] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [ ] None beyond review.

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
  attempt, qualifying or not, and provisional or not.
- `test_an_incomplete_step_on_an_uncounted_branch_marks_the_estimate_incomplete`

**File**: `tests/unit/tasks/shared/ci_timing/test_release_estimate_report.py`
(new)

- `test_the_report_opens_with_the_total_beside_the_aim`
- `test_every_step_is_listed_with_its_source` — the matched prerelease steps
  and their median, the sum's parts, the allowance with its citation and
  check, or its acceptance with who and why.
- `test_a_condition_skipped_step_is_named_with_its_condition`
- `test_the_probe_is_named_as_excluded`
- `test_incomplete_steps_and_unused_allowances_are_listed`
- `test_the_report_names_what_the_estimate_leaves_out` — job setup, post
  steps, the runner queue and the `accelerator-release` lock wait.
- `test_a_complete_estimate_says_so`

#### 2. Production code

**File**: `tasks/shared/ci_timing/release_estimate.py` (new)

```python
RELEASE_AIM: Final = MinutesRange(Fraction(10), Fraction(15))
LEFT_OUT_OF_THE_ESTIMATE: Final = (
    "job setup (Set up job)",
    "post steps and Complete job",
    "the runner queue",
    "the wait for the accelerator-release lock",
)


@dataclass(frozen=True, slots=True)
class AllowanceSource:
    allowance: ReleaseStepAllowance
    evidence: EvidenceHolds | EvidenceDoesNotHold | RecordedAcceptance


@dataclass(frozen=True, slots=True)
class MissingAllowance:
    identity: StepIdentity


type StepSource = PrereleaseSource | AllowanceSource | MissingAllowance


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
class RunRead:
    reference: RunReference
    qualifying: bool
    provisional: bool


@dataclass(frozen=True, slots=True)
class ReleaseEstimate:
    workflow: str
    runs: tuple[RunRead, ...]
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
- `seconds` is `None` only for an incomplete step.

**File**: `tasks/shared/ci_timing/release_estimate_report.py` (new) —
`release_estimate_report(estimate) -> str`, in minutes to one decimal. It
follows `comparison_report.py`'s plain-text style.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter release_estimate`
- [ ] `mise run build-system:check` and `mise run` exit 0

#### Manual Verification

- [ ] The report reads clearly for a fixture estimate printed in a test
      failure message.

---

## Phase 6: The `measure:estimate-release` Command and Its Guards

### Overview

Expose the estimate as an offline operator command, fenced out of `check`,
`default` and every workflow. This phase carries criterion 4 and decision 6.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/test_measure.py`

- `TestEstimateRelease`, run over committed fixture copies under
  `tests/unit/tasks/fixtures/ci-timing/copies/` with a fixture workflow and
  allowances file:
  - offline, the command prints the report;
  - it makes no request (`API requests: 0`);
  - it reads cited runs from the same copies root;
  - an unreadable estimate run refuses with exit 1;
  - an unreadable cited run marks the allowance's evidence as not holding;
  - `--workflow` and `--allowances` default to `.github/workflows/main.yml`
    and `RELEASE_STEP_ALLOWANCES_FILE`.
- `TestMeasureNamespaceDocs.test_the_release_estimate_is_documented` —
  `measure:estimate-release`, `--run`, `--workflow`, `--allowances`,
  `release_step_allowances.toml`, "release-only step", "skipped by its
  condition", "left out".

**File**: `tests/unit/tasks/test_mise.py` — add `measure:estimate-release` to
`test_the_measure_module_is_reached_by_at_least_one_task`. The existing
`check`/`default` fence then covers it.

**File**: `tests/unit/tasks/test_workflows.py`

- Add `measure.estimate_release.body` to `CI_TIMING_TASK_BODIES`.
- `test_no_workflow_runs_a_measure_task` — parametrised over
  `workflow_paths`. No task in `tasks_reached_by(job)` starts with
  `measure:`, and no step's `run` holds `mise run measure:`.
- `test_the_measure_fence_catches_a_measure_task_run_by_a_step` — a
  synthetic workflow running `mise run measure:estimate-release` is caught.
- `test_the_measure_fence_leaves_the_harness_smoke_check_alone` — a step
  running `mise run test:integration:measure` is not caught.

Run the new tests and see each fail before the command exists.

#### 2. Production code

**File**: `tasks/measure.py` — add `@task(name="estimate-release",
iterable=["run"], help={…})` with `run`, `workflow`, `allowances`, `offline`,
`copies`, `signatures` and `repository`. The body:

- runs inside `counted_refusals()`;
- reads each `--run` with `record_for` over `_copy_source(copies)`;
- reads each cited run, collecting a refusal as `UnreadableRun`;
- calls `estimate_release` and prints `release_estimate_report`;
- exits 0 whenever an estimate is produced.

**File**: `mise.toml` — add `[tasks."measure:estimate-release"]` with
`depends = ["deps:install:python"]` and `run = "invoke
measure.estimate-release"`. Use the existing "Deliberately NOT in the
aggregate `check`, the bare `default` task, or any workflow" preamble, worded
for an offline estimate.

**File**: `tasks/README.md`

- In "The measure namespace", add `measure:estimate-release` to the CI timing
  tool's command list.
- Add a "**The release estimate.**" paragraph after the accuracy check. It
  covers the release path, the matching rules, condition-skipped and probe
  steps, allowances and their evidence, what is left out, and the invocation.

**File**: `tests/unit/tasks/fixtures/ci-timing/copies/` — add the minimal
copy or copies the command test needs. Use the `main/` layout already there,
trimmed to the jobs, steps and log lines the estimate reads.

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter "estimate_release or measure_task or ReleaseEstimate"`
- [ ] `mise run check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `mise run measure:estimate-release -- --help` names every option.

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

Then check for any later `main` merge whose prerelease job succeeded and whose
workflow holds every timed release-path step. Read each one the same way,
and keep it only if its record qualifies.

Copy each attempt directory to the saved root and record its checksums:

```bash
SAVED=~/.local/share/accelerator/pp-1046-release-estimate
mkdir -p "$SAVED/copies"
cp -R .accelerator-measure/ci/51498542558 .accelerator-measure/ci/51522550007 "$SAVED/copies/"
(cd "$SAVED" && find copies -type f -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
```

Every later read is offline from `$SAVED/copies`.

#### 2. Tests first for the committed file

**File**: `tests/unit/tasks/shared/ci_timing/test_release_step_allowances.py`

- `test_the_committed_allowances_file_is_readable` — it loads
  `RELEASE_STEP_ALLOWANCES_FILE`. It fails until the file exists.
- `test_the_committed_allowances_cover_the_release_tasks` — the identities
  are `release:prepare`, `release:sign` and `release:finalise`, each cited.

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

- [ ] The two committed-file tests fail before the file exists, then pass
- [ ] `sha256sum -c SHA256SUMS` (or `shasum -a 256 -c`) passes in `$SAVED`
- [ ] `mise run` exits 0

#### Manual Verification

Run the estimate offline:

```bash
mise run measure:estimate-release -- --run 51498542558/4 \
  --run 51522550007/2 --offline --copies "$SAVED/copies"
```

Check the output for criterion 3:

- [ ] The estimate is not marked incomplete, and no allowance is unused
- [ ] Both runs read as qualifying (provisional)
- [ ] "Prepare post-stable prerelease", "Sign post-stable prerelease" and
      "Finalise post-stable prerelease" are sourced from the `prerelease`
      job. "Prepare post-stable prerelease"'s median is 72.0 min within 5%,
      by the API timestamps (3590 s, 5051 s)
- [ ] "Withdraw mise's copy of the job token" counts 0 and is named as
      skipped by its condition
- [ ] "Probe the runner's speed" is named as excluded
- [ ] `release:prepare`, `release:sign` and `release:finalise` are
      release-only, each with a cited allowance that holds within 5%
- [ ] The left-out list names job setup, post steps, the runner queue and
      the lock wait
- [ ] The total is near 3 hours (about 10,840 s by the API timestamps),
      beside the 10–15 minute aim
- [ ] `API requests: 0`

---

## Testing Strategy

### Unit Tests

- Step identity: every split form, action version stripping, and the
  round-trip over `main.yml`.
- Release path: membership, the branch choice and ties.
- Prerelease step times: pooling, even counts, missing records, the
  condition skip, the probe, and multi-task sums.
- Allowances: strict parsing and evidence checks.
- The estimate: every case of criteria 1 and 2.
- The report: the text.

### Integration Tests

- The `measure:estimate-release` command offline over committed fixture
  copies, with no request made.
- The fences: `check`/`default` and every workflow.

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
  `::test_a_condition_skip_needs_at_least_one_recorded_skip`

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
- **Pinned by**: `test_release_step_allowances.py::test_the_committed_allowances_cover_the_release_tasks`

### D4: The runner-speed probe step is excluded

- **Decided in**: coordinator decision 4
- **Status**: active
- **Alternatives**: count it.
- **Why**: job execution elsewhere in the tool leaves it out.
- **Cost**: none.
- **Enforced at**: `prerelease_step_times.py` — `class ExcludedProbe:`
- **Pinned by**: `test_prerelease_step_times.py::test_the_runner_speed_probe_is_excluded`

### D5: The report names what the estimate leaves out

- **Decided in**: coordinator decision 5
- **Status**: active
- **Alternatives**: estimate job setup and the queues.
- **Why**: job setup, post steps, the runner queue and the release lock wait
  have no workflow definition to match. Naming them keeps the total honest.
- **Cost**: the estimate is a lower bound on wall time.
- **Enforced at**: `release_estimate.py` — `LEFT_OUT_OF_THE_ESTIMATE`
- **Pinned by**: `test_release_estimate_report.py::test_the_report_names_what_the_estimate_leaves_out`

### D6: No workflow runs a `measure:*` task

- **Decided in**: coordinator decision 6
- **Status**: active
- **Alternatives**: rely on the existing per-body fence alone.
- **Why**: the per-body fence covers only the CI timing tasks it lists. A
  prefix fence covers every `measure:*` task. `test:integration:measure`,
  which `check-measure-harness` runs on purpose, is outside it.
- **Cost**: none.
- **Enforced at**: `tests/unit/tasks/test_workflows.py`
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
- **Enforced at**: `tasks/shared/ci_timing/step_identity.py`
- **Pinned by**: `test_step_identity.py::test_a_recorded_command_names_the_identity_of_its_definition`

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
- **Why**: the stored value keeps the citation meaningful after logs expire.
  Matching it to the re-read record shows it was copied right.
- **Cost**: an allowance rounded away from the measurement fails if beyond
  5%.
- **Enforced at**: `release_step_allowances.py` — `def check_citation(`
- **Pinned by**: `test_release_step_allowances.py::test_cited_evidence_needs_the_stored_measurement_to_match_the_record`

### D11: The command reads a workflow file, not a commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read the workflow at a commit through VCS.
- **Why**: the tool stays offline and VCS-free. "The commit where this item
  merges" is the checked-out file at that commit.
- **Cost**: estimating another commit means checking out its file.
- **Enforced at**: `tasks/measure.py` — the `--workflow` option.
- **Pinned by**: `test_measure.py::TestEstimateRelease`

### D12: Runs are not filtered by qualification; each is reported with it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse non-qualifying runs.
- **Why**: the work item takes "a given set" of records, and picking the
  runs belongs to the caller.
- **Cost**: a caller can pass a non-qualifying run; the report shows it.
- **Enforced at**: `release_estimate.py` — `class RunRead:`
- **Pinned by**: `test_release_estimate.py::test_the_estimate_lists_the_runs_read_with_their_qualification`

### D13: An incomplete step anywhere on the path marks the estimate incomplete

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge only the counted chain.
- **Why**: an incomplete branch might be the longer one, so the counted
  chain cannot be trusted while any path step lacks a time.
- **Cost**: none on today's single-job path.
- **Enforced at**: `release_estimate.py` — `ReleaseEstimate.complete`
- **Pinned by**: `test_release_estimate.py::test_an_incomplete_step_on_an_uncounted_branch_marks_the_estimate_incomplete`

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
