---
type: "plan"
id: "2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
title: "Build the Baseline Inventory Model and Generator Implementation Plan"
date: "2026-12-21T10:28:12+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1051"
parent: "work-item:PP-1051"
derived_from: ["codebase-research:2026-12-21-PP-1051-baseline-inventory-model-and-generator"]
relates_to: ["work-item:PP-1027", "work-item:PP-1049", "work-item:PP-1020"]
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
revision: "622faf08e70cba80d98d0c53def1177d16d21bf3"
repository: "accelerator"
last_updated: "2026-12-22T10:28:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build the Baseline Inventory Model and Generator Implementation Plan

## Overview

PP-1051 builds three things on top of PP-1020's CI timing tool:

1. **The shared inventory module**,
   `tasks/shared/ci_timing/baseline_inventory.py`. It defines the
   baseline inventory, its test references and baseline check keys with
   their one-line text forms, and the rules that derive a job's check
   keys and a run's lane references from its record. It enforces the inventory's invariants, and it
   writes and reads `PP-1014-baseline-inventory.json`. PP-1049 reads the
   file, and derives later runs' check keys and lane references, only
   through this module.
2. **An offline generator**, the package `tasks/shared/baseline_inventory/`. It
   derives the inventory, and the index document
   `PP-1014-baseline-inventory.md`, from saved run copies plus the
   operator's recorded choices.
3. **A new operator-run task, `measure:baseline-inventory`.** It writes
   both files byte for byte, makes no API request, and is proved on a
   committed fixture of synthetic saved copies.

PP-1051 records no real baseline. PP-1027 does that with this task.

## Current State Analysis

The CI timing tool (`tasks/shared/ci_timing/`) already provides:

- a strict, versioned record model;
- a pure offline read path from a saved copy to a record;
- exact spreads;
- a pattern for fencing `measure:` tasks out of `check`, `default` and
  the workflows.

It lacks five things the inventory needs (research, Summary):

1. **Single-set figures.** `compare_arms` needs two arms.
2. **Wall, runner-queue and release-lock figures.** The comparison never
   reads them.
3. **The reason and OS of a job that never ran.** The workflow model does
   not read `if:`, `runs-on:` or `environment:`.
4. **Step-to-task attribution.** Nothing parses `mise run` out of a step's
   command.
5. **Copy digests, a regeneration mode, and a table from format version
   to digest.**

The existing fixtures hold one real `main` copy, one real pull-request
copy and one synthetic re-run. None of them has a 5-CPU macOS job, a
`runtime-pin-guard.yml` run, several `main` runs or a pull-request-only
lane.

## Desired End State

### Shared inventory module

`tasks/shared/ci_timing/baseline_inventory.py` exposes the API in
"Shared module API" below. PP-1049 can build against it as soon as
Phase 1 merges.

### The new task

`mise run measure:baseline-inventory` reads:

- a copies root, always read-only and offline;
- the recorded choices file;
- git, read-only, for the ancestry check.

It writes `PP-1014-baseline-inventory.json` (through the shared module)
and `PP-1014-baseline-inventory.md`. It prints `API requests: 0` to
stderr. With `--check`, it compares what it would write against the
files that are there, and fails with a named error if they differ.

### The fixture

A committed fixture lives under
`tests/unit/tasks/fixtures/baseline-inventory/`. It holds synthetic
saved copies, recorded choices, the expected output files, and a table
from format version to digest.

### Verifying the end state

- `mise run` exits 0.
- `mise run test:unit:tasks --filter "baseline_inventory or set_figures or compare_ci_golden"`
  passes.
- `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
  exits 0 and prints `API requests: 0`.

### Key Discoveries

**The record model**

- `CiRunRecord`, `JobRecord`, `StepRecord`, `TaskRecord`, `LaneRecord`
  and `ExecutedTest` are at `tasks/shared/ci_timing/record.py:152-326`.
  A lane's OS is its job's `os`. A step's command is the whole stripped
  `run:` text, or the `uses:` string (`workflow.py:53-59`).
- A step that GitHub supplies, or that matches no workflow step, has a
  not-reported command (`workflow.py:62-72`).
- `TaskRecord` comes from mise's prefixed log lines only
  (`task_records.py:43-60`), and its `step` names the step whose log
  held them. Tasks that mise ran as dependencies therefore appear in a
  job's `tasks`. Aggregates that only list `depends` (`test:unit`,
  `test:integration`, `cli:check` and the like) print no prefixed line,
  so they never appear there: the saved pull-request log of
  `mise run test:unit` holds leaf lines only.
- `lanes.py:111-145` keeps a leg's count, runner count and identity
  count equal whenever all three are reported. Any disagreement turns
  the identities into `PER_TEST_LINES_NOT_RECOGNISED` or
  `REPORTER_NAMES_NO_PASSING_TESTS`. A runner with no summary gives
  `NO_RUNNER_SUMMARY` on the runner count only, and a lane cut short by
  a failed task gives `LANE_DID_NOT_FINISH` on the count and runner
  count. A qualifying run therefore always reports its counts.
- A single-check leaf has the one identity `ExecutedTest(None, leaf)`
  and a count of 1 on both readings (`lanes.py:192-198`).
- `ubuntu-24.04-arm` is read as `ubuntu`, and `macos-*-intel` as
  `macos-intel`, at `reading.py:50-60`. `Stratum(os=UBUNTU, cpus=None)`
  therefore already holds arm jobs. The rule is the private
  `_operating_system`, and matrix instance expansion is the private
  `_combinations` and `_rendered` in `workflow.py:81-124`.

**Reading copies offline**

- `record_for(..., source=CopySource(root, writable=False), offline=True)`
  never fetches (`read_path.py:30-44`).
- An explicit `<id>/<attempt>` reference avoids the attempt GET
  (`run_reference.py:57-78`).
- The property `RunCopy.open(address, source).workflow_text` gives the
  workflow file at the run's workflow commit (`run_copy.py:568-572`).
- `record_for` also takes the failure `signatures`
  (`read_path.py:30-38`), loaded as `tasks/measure.py:_signatures` does.
- A job in a concurrency group needs its holder lookups saved in the copy
  (`run_copy.py:293-299, 590-605`).
- The record's `attempt_started_at` is the attempt's `run_started_at`
  (`reading.py:262-263`).

**The comparison code**

- `comparison.py`: `_Comparing`, `_FiguresSeen.across` and `_gather`
  each work on one run list. Only `LeftOut.arm` ties a left-out entry to
  an arm (`comparison.py:150-156, 335-530`).

**Conventions to follow**

- Named errors subclass `CiTimingRefusedError`, and their messages end
  with `; <remedy>` (`errors.py`). `counted_refusals()` maps them to
  exit 1 and prints `API requests: <n>` (`tasks/measure.py:3920-3929`).
- Versioned documents follow one recipe (`record.py:329-347`): a frozen
  strict `RecordModel` with `Literal[N]`, then
  `model_dump_json(indent=2) + "\n"`, an atomic write, and a parse that
  raises a named error.
- `ci_timing/` may import only from `tasks.shared` and from the
  `timeline` and `record_model` modules of `build_measurement`. Only
  `wiring` imports the adapters (`test_imports.py`). The generator
  therefore lives beside `ci_timing/`, in
  `tasks/shared/baseline_inventory/`, as `build_measurement/` does, with
  its own adapters, its own `wiring` and its own `test_imports.py`.
- `build_measurement/wiring.py:history_of` picks a jj or git adapter by
  `repository_kind`, because workspaces are often non-colocated jj
  checkouts with no `.git`. `history.checked_run` raises on any non-zero
  exit.
- Domain classes named `Test…` set `__test__ = False`
  (`build_measurement/test_durations.py:33-34`), and every `StrEnum` in
  `ci_timing` is `@unique`.

**Fences and documentation**

- `tests/unit/tasks/test_mise.py:281` lists every measure task.
  `tests/unit/tasks/test_workflows.py:899` lists every CI timing task
  body. `TestMeasureNamespaceDocs` (`test_measure.py:1356`) asserts the
  README phrases.

## What We're NOT Doing

- Choosing or fetching the real baseline runs, writing the real recorded
  choices, or committing anything under `meta/measurements/`. PP-1027
  does those.
- Coverage checking, or applying gate-change mappings. PP-1049 does
  those.
- Changing how the tool qualifies a run (PP-1050), or changing how a
  record is built.
- Changing the behaviour of `workflow.py`, `reading.py`, `lanes.py` or
  any other part of the record-building code. Phase 4 only makes two of
  their private rules public, unchanged. The generator reads the raw
  workflow YAML itself for `if:`, `needs:`, `runs-on:` and
  `environment:`.
- Any change to `compare_arms`' results or output. Phase 2 only exposes
  single-set gathering, behind a golden.
- A digest added to a reference's text form.
- A flag or environment variable that rewrites the expected fixture
  files. The task itself, pointed at the fixture, is the regenerator.

## Implementation Approach

### Phase order

The shared module lands first and alone (Phase 1), so PP-1049 can plan
and build against it. The comparison refactor follows (Phase 2), behind
a `compare-ci` golden captured before any change. Then come the pure
generator parts, each with its own tests (Phases 3–7). Last come the
task, the committed fixture, the fences and the README (Phase 8).

Each phase adds code that nothing yet calls, or changes no behaviour, so
each one merges on its own with `mise run` green.

### Testing seams

The task's only entry point takes a copies root. It reads every record
through `record_for` with a read-only `CopySource` and `offline=True`
(PP-1020's D12), and it has no seam that accepts records.

Invariants that the read path makes unreachable from copies (a lane's
references disagreeing with its count, duplicate references) are
enforced by the shared model and tested by constructing models, not by
fixture copies.

Some generator functions are pure: they take `CiRunRecord`s and
workflow text. Their unit tests build records with the existing
builders in `doubles.py`, as PP-1020's comparison tests do.

Every acceptance criterion the work item says "the new task's tests
show" is shown by a task-level test over synthetic saved copies. Those
copies are written into a temporary root by
`tests/unit/tasks/shared/baseline_inventory/saved_runs.py`, through
`fetch_run_copy` and a `RecordedTransport`, and then read back
read-only. The same builder writes the committed fixture copies.

## Coordinator Decisions Adopted

**D1 Steps with no recorded command**

Steps whose command is not reported are listed as "not reported" with
the record's reason, and are never a check key. These are the
GitHub-supplied `Set up job`, `Complete job` and `Post …` steps, and
steps that match no workflow step.

**D2 Tasks mise ran as dependencies**

Mise ran some tasks only as dependencies, so no step names them. Each
such task that is not a `test` task is a baseline check, keyed by OS
and task. It is listed under the step whose log held it (D12), marked
as run as a dependency.

**D3 macOS Intel and arm runners**

- `macos-intel` jobs get their own listed section in each pipeline's
  figures. That section is computed with `Stratum(os=MACOS_INTEL,
  cpus=None)`. These jobs are never pooled into the ubuntu or macOS
  3-CPU strata and are never dropped.
- `ubuntu-24.04-arm` jobs join the ubuntu stratum. The tool's `Stratum`
  already does this, because `reading.py:50-60` reads any `ubuntu-*`
  label as `ubuntu`. The index states this beside the ubuntu stratum
  heading.

**D4 Several jobs on one OS running the same leaf**

- A lane is `(leaf, OS)`. Each test entry is one per
  `(leaf, OS, identity)` reference.
- Each job (leg) that ran the leaf on that OS has its count, runner
  count and identity count recorded per leg. Equality with the runner's
  count holds per leg, and the record already guarantees it whenever
  all three are reported.
- The lane's baseline count is the number of distinct identities across
  its legs in the lane source run. It equals the number of references
  the lane holds, so nothing is double-counted. That is the only
  lane-level count invariant.
- The index lists each leg's count, and any identities found in only
  some legs. A lane's count in each run of the set is listed per leg,
  and a contract bug keyed by `(run, lane)` is shown beside each of that
  lane's legs in that run.

**D5 The comparison refactor**

The `compare-ci` golden is captured before any change to
`comparison.py`.

**D6 Fixtures**

Fixtures are synthetic saved copies, read through the real offline read
path.

**D7 Strictly offline**

The task never fetches: the source is always read-only and offline.

**D8 Strict TDD, DDD naming, no explanatory comments**

## Further Design Decisions

**D9 The reference text form**

The text form is `leaf|os|name`, or `leaf|os|pass_label|name` when the
pass label is present.

- The number of `|` separators tells the two shapes apart.
- In every field, these characters are percent-encoded as uppercase
  `%XX` over their UTF-8 bytes:
  - `%`;
  - `|`;
  - every whitespace character, as `str.isspace` defines it (category
    `Zs`, or bidirectional class `WS`, `B` or `S`), read from the same
    frozen database;
  - every character in a `C*` category of the frozen
    `unicodedata.ucd_3_2_0` database, so the form does not change when
    Python's Unicode version does.

  Everything else stays literal: `/`, `>`, `›`, quotes, backslashes,
  `:`, `[` and `]`. The form therefore holds no whitespace or line
  break, and a nextest identity reads as `binary%20path::test`.
- Parsing is strict. It accepts only the canonical encoding (uppercase
  hex, valid UTF-8, and no character escaped that need not be), and
  anything else raises `UnreadableTestReferenceError`. So exactly one
  text form exists for each reference.

**D10 The check key text form**

The check key text form is `os|task|<task>` or `os|step|<command>`, with
the same field encoding as D9.

**D11 Which tasks are `test` tasks**

A task is a `test` task when its name is `test` or starts with `test:`.
That covers leaves and aggregates. No `test` task is ever a check key.

**D12 Attributing a step to mise tasks**

- A step is attributed to the tasks its job's `tasks` record as run in
  it (`TaskRecord.step`), the tasks it names and those mise ran as their
  dependencies. A step that names an aggregate (`mise run test:unit`) is
  therefore attributed to the leaves mise ran for it.
- The command is read like this:
  - backslash-newline continuations are joined;
  - it is split into lines, and each line is tokenised with
    `shlex.shlex(line, posix=True, punctuation_chars=True)` with
    `whitespace_split = True`, so `test:unit:tasks` and `:::` stay whole;
  - it is split into simple commands at line ends and at `&&`, `||`,
    `;` and `|` tokens;
  - in a simple command `mise run <names…> [-- args…]`, names are
    separated by `:::`, and mise flags before the first name are
    skipped.
- A step's command also keys a check when it does anything other than
  run mise tasks. That means any of:
  - a simple command that is not `mise run`;
  - any other punctuation token, such as a redirection or `&`;
  - a line `shlex` cannot tokenise;
  - a `mise run` step whose log recorded no task;
  - a `uses:` step.
- Arguments after `--` belong to the `mise run` invocation and are not
  "anything other".
- So every executed step whose command is reported appears either as a
  command-keyed check or with the tasks attributed to it, or both.
- A job that did not run has no attributions and no keys. A job that
  ran but whose `tasks` reading is not reported raises
  `JobTasksNotReportedError` with the reason, rather than keying its
  `mise run` steps by command.

**D13 Jobs that did not run**

- A job of `main.yml` at the baseline commit that a pipeline's check
  source run did not run is listed as not run in that pipeline, with a
  `NotRun`. The same applies to a job or step of `runtime-pin-guard.yml`
  that its run did not execute.
- A job is matched to GitHub's listing by its listed names
  (`Workflow.job_named`), because GitHub lists a matrix job skipped at
  job level once, under its bare display name.
- The reason is the first of these that holds, in this order:
  - `AWAITED_APPROVAL`: the record shows the job `AWAITING_APPROVAL`.
    Since PP-1050, a `main` run whose release approval is still waiting
    qualifies, because the release job lies outside the prerelease's
    `needs:` closure, so this arises in the set. Phase 4 shows it on
    records.
  - `CANCELLED`: GitHub listed it cancelled;
  - `NOT_LISTED`: GitHub listed no such job;
  - `NEEDED_JOB_DID_NOT_SUCCEED`: GitHub listed it skipped, a job in its
    `needs:` did not conclude `success` in that run, and its `if:` holds
    no status function (`always()`, `failure()`, `cancelled()`). It
    carries those jobs' keys;
  - `CONDITION_NOT_MET`: GitHub listed it skipped and it has an `if:`,
    carrying the raw text;
  - `SKIPPED`: GitHub listed it skipped.

  A step of `runtime-pin-guard.yml` that did not execute takes
  `CONDITION_NOT_MET` with its `if:` when it has one, and `SKIPPED`
  otherwise.
- The OS of a job that never ran is read from `runs-on:`, only when it
  is asked for:
  - a literal label, through `reading.operating_system_of`;
  - `${{ matrix.os }}`, through each instance's matrix combination from
    `workflow.job_instances`.

  Any other expression raises `UnreadableRunnerOsError`, naming the job.
  Every job that can go unrun in today's `main.yml` has a literal label
  or `matrix.os`. `test-e2e`'s conditional `runs-on` is never asked for,
  because that job always runs.
- For a job that never ran, its checks come from its workflow steps
  through the shared `workflow_step_checks(command)`:
  - the tasks each step's `mise run` names, other than `test` tasks;
  - the command of each step that does anything else.

  Each such check is marked not run. With no log, a named `depends`-only
  aggregate cannot be resolved to its leaves offline, so such a step
  keys the aggregate by name. No job that can go unrun in today's
  `main.yml` names one.

**D14 Which runs must qualify**

Every run in the set must be recorded as qualifying, or the task
refuses with `UnqualifiedRunInSetError`. Runs left out and the
`runtime-pin-guard.yml` run are read without that requirement.

**D15 Attempt time**

An attempt's time is `created_at` for attempt 1, and
`attempt_started_at` otherwise.

**D16 Copy digests**

A copy's digest is `sha256:<hex>` over the files of its attempt
directory, excluding `record.json`, taken in sorted POSIX relative-path
order. For each file the digest reads the UTF-8 path, a NUL byte, the
decimal byte length, a NUL byte, and the content.

**D17 The recorded choices file**

- It is `PP-1014-baseline-inventory-choices.json`, a strict, frozen,
  versioned pydantic document (`format_version: 1`).
- It is parsed with `UnreadableRecordedChoicesError`.
- It is cross-checked with `IncompleteRecordedChoicesError`. Every run it
  names must be in the set, among the runs left out, or the
  `runtime-pin-guard.yml` run. Every pull-request run in the set needs
  evidence. Every run in the set needs ancestry. Every run in the set
  must be a `pull_request` or `push` run.

**D18 The ancestry check**

*Superseded during Phase 3 by Decision Log D17: one shared ancestry
adapter, the existing `JjHistory` and `GitHistory`, which PP-1049 also
needs. The bullets below are kept as planned; the first is replaced by
D17.*

- The check goes through a `CommitAncestry` port, with two read-only
  adapters chosen by `repository_kind`, as `history_of` chooses:
  - `GitAncestry` uses `git rev-parse --verify --quiet <sha>^{commit}`,
    where exit 1 means absent, and `git merge-base --is-ancestor`, where
    exit 1 means not an ancestor;
  - `JjAncestry` uses `jj --ignore-working-copy log --no-graph -T
    commit_id` over the revsets `present(<sha>)` and
    `<ancestor> & ::<descendant>`, and answers by whether stdout is
    empty.

  Each adapter has its own runner, which returns the exit status and
  stdout. Any other exit status raises `UnreadableAncestryError`, as
  does a root that is not a repository.
- When both the run's commit and the marker commit are present, a
  recorded value that disagrees with git raises
  `AncestryContradictionError`. Otherwise the recorded value is used.
- The index shows only the recorded value, so the output never depends
  on which commits are present.

**D19 Not-reported values in the index**

Every value the index displays that the record holds as not reported is
shown inline as `not reported (<reason>)`.

**D20 The macOS sections off 3 CPUs**

Each run left out that holds a macOS job whose recorded CPU count is not
3 goes in a section titled `macOS on <n> CPUs`, one section per count.
In practice that is one section, `macOS on 5 CPUs`. These jobs appear in
no 3-CPU spread, because the set holds only qualifying runs and those
runs are not in the set.
Superseded in part by D66: the sections now draw on every run of the
inventory, in the set or left out.

**D21 Figure formatting**

- Figures are computed exactly, as `Fraction`s.
- They are rendered by one formatter, `figure_text(Fraction) -> str`:
  - an integer value is printed as an integer;
  - any other value is printed as a decimal rounded half-even to three
    places, with trailing zeros removed.

**D22 A format version per file**

- `INVENTORY_FORMAT_VERSION`, in the shared module, versions only the
  JSON. It is the only value `BaselineInventory.format_version` admits,
  so a change to the index alone never makes the committed JSON
  unreadable.
- `INDEX_FORMAT_VERSION`, in the generator, versions the index. The
  index prints both in its header.

**D23 Lanes a record cannot vouch for**

- A leg of a lane in its lane source run whose identities are not
  reported, for any reason, raises `LaneIdentitiesNotReportedError` with
  that reason.
- A leg there whose count or runner count is not reported
  (`NO_RUNNER_SUMMARY`, `LANE_DID_NOT_FINISH`) raises
  `LaneCountMismatchError`, because its count cannot be shown equal to
  the runner's.
- A leg there whose identities repeat raises `LaneCountMismatchError`,
  because its runner-equal count exceeds its distinct identities.
- A job that ran (`job.ran`), in any run of the set, whose `lanes`
  reading is not reported makes the shared `lane_references_of` raise
  `JobLanesNotReportedError` naming the job, because the lane source
  runs cannot then be decided. A job that did not run has
  `JOB_DID_NOT_RUN` lanes and is passed over.

## Shared Module API

This is the contract PP-1049 builds against. All of it lives in
`tasks/shared/ci_timing/baseline_inventory.py`, and the errors live in
`tasks/shared/ci_timing/errors.py`.

```python
INVENTORY_FORMAT_VERSION: Final = 1
INVENTORY_FILE_NAME: Final = "PP-1014-baseline-inventory.json"

type AttemptId = Annotated[
    str, StringConstraints(pattern=r"^[1-9]\d*/[1-9]\d*$")
]

def attempt_id(run_id: int, attempt: int) -> AttemptId: ...
def attempt_id_of(record: CiRunRecord) -> AttemptId: ...

@unique
class Pipeline(StrEnum):
    PULL_REQUEST = "pull request"
    MAIN = "push to main"

    @classmethod
    def of(cls, event: RunEvent) -> Self: ...

class TestReference(RecordModel):
    __test__: ClassVar[bool] = False

    leaf: str
    os: OperatingSystem
    test: ExecutedTest

    @property
    def text(self) -> str: ...
    @classmethod
    def parse(cls, text: str) -> Self: ...

class SourcedReference(RecordModel):
    reference: TestReference
    run: AttemptId

class BaselineTest(RecordModel):
    leaf: str
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]
    references: tuple[SourcedReference, ...]

class InventoryRun(RecordModel):
    run: AttemptId
    event: RunEvent
    commit: str

class LaneKey(RecordModel):
    leaf: str
    os: OperatingSystem

class BaselineLane(RecordModel):
    lane: LaneKey
    baseline_count: int
    source: AttemptId

class PipelineLane(RecordModel):
    lane: LaneKey
    ran_only_in: tuple[AttemptId, ...]

class PipelineInventory(RecordModel):
    pipeline: Pipeline
    check_source: AttemptId
    lanes: tuple[PipelineLane, ...]

class LaneSource(RecordModel):
    run: AttemptId
    lanes: tuple[LaneKey, ...]

class MiseTaskCheck(RecordModel):
    kind: Literal["mise task"] = "mise task"
    task: str

class StepCommandCheck(RecordModel):
    kind: Literal["step command"] = "step command"
    command: str

type CheckSubject = Annotated[
    MiseTaskCheck | StepCommandCheck, Field(discriminator="kind")
]

class CheckKey(RecordModel):
    os: OperatingSystem
    subject: CheckSubject

    @property
    def text(self) -> str: ...
    @classmethod
    def parse(cls, text: str) -> Self: ...

def escaped_field(field: str) -> str: ...

@dataclass(frozen=True, slots=True)
class StepAttribution:
    step: StepRecord
    named_tasks: tuple[str, ...]
    tasks: tuple[str, ...]
    command_check: StepCommandCheck | None

def step_attributions(job: JobRecord) -> tuple[StepAttribution, ...]: ...
def check_keys_of(job: JobRecord) -> tuple[CheckKey, ...]: ...
def workflow_step_checks(command: str) -> tuple[CheckSubject, ...]: ...

def lane_references_of(
    record: CiRunRecord,
) -> Mapping[LaneKey, Reading[frozenset[TestReference]]]: ...

@unique
class NotRunReason(StrEnum):
    AWAITED_APPROVAL = "it awaited an environment approval"
    NEEDED_JOB_DID_NOT_SUCCEED = "a job it needs did not succeed"
    CONDITION_NOT_MET = "its if: condition was not met"
    CANCELLED = "GitHub cancelled it"
    SKIPPED = "GitHub skipped it"
    NOT_LISTED = "no run listed it"

class NotRun(RecordModel):
    pipeline: Pipeline | None
    scheduled_workflow: str | None
    job: str
    step: str | None
    reason: NotRunReason
    condition: str | None
    needs: tuple[str, ...]

class BaselineCheck(RecordModel):
    key: CheckKey
    pipelines: tuple[Pipeline, ...]
    scheduled_workflows: tuple[str, ...]
    jobs: tuple[str, ...]
    not_run: tuple[NotRun, ...]

class BaselineInventory(RecordModel):
    format_version: Literal[1] = INVENTORY_FORMAT_VERSION
    baseline_commit: str
    baseline_main_run: AttemptId
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    tests: tuple[BaselineTest, ...]
    lanes: tuple[BaselineLane, ...]
    pipelines: tuple[PipelineInventory, ...]
    checks: tuple[BaselineCheck, ...]

    def references(self) -> tuple[SourcedReference, ...]: ...
    def tests_of(self, lane: LaneKey) -> tuple[BaselineTest, ...]: ...
    def pipeline(self, pipeline: Pipeline) -> PipelineInventory: ...
    def lane_sources_beyond_baseline(self) -> tuple[LaneSource, ...]: ...

def inventory_text(inventory: BaselineInventory) -> str: ...
def parse_inventory(text: str, *, source: Path) -> BaselineInventory: ...
def write_inventory(inventory: BaselineInventory, path: Path) -> None: ...
def read_inventory(path: Path) -> BaselineInventory: ...
```

**Errors** (in `errors.py`, each subclassing `CiTimingRefusedError`):

- `UnreadableTestReferenceError`
- `UnreadableCheckKeyError`
- `UnreadableBaselineInventoryError`, also for a missing file
- `UnreadableRunnerOsError`, from `check_keys_of` for a job that ran
  and whose OS is not reported
- `JobTasksNotReportedError`, from `step_attributions` and
  `check_keys_of` for a job that ran and whose `tasks` are not reported
- `JobLanesNotReportedError`, from `lane_references_of` for a job that
  ran and whose `lanes` are not reported
- `DuplicateReferenceError` and `ReferencesDoNotSumError`, from
  `BaselineInventory`'s validator

**Invariants the model enforces**

An `after` model validator on `BaselineInventory` raises the named
errors directly (pydantic re-raises them unwrapped), so a document
that breaks an invariant can be neither built nor read:

- references are unique (`DuplicateReferenceError`);
- lane keys in `lanes` are unique, and every reference's lane key is in
  `lanes` (`ReferencesDoNotSumError`);
- each `BaselineLane`'s count equals the number of references with its
  lane key, and each of those references names its `source`
  (`ReferencesDoNotSumError`);
- each test's references carry its leaf and identity, and its `oses`
  are its references' OSes (`ReferencesDoNotSumError`);
- `pipelines` holds each `Pipeline` exactly once, every `PipelineLane`
  names a lane in `lanes`, check keys are unique, each `NotRun` names
  exactly one of a pipeline and a scheduled workflow, and every run
  named anywhere is in `runs` or is the `runtime-pin-guard.yml` run
  (`UnreadableBaselineInventoryError`).

**Field meanings**

- A lane's baseline count and source belong to the lane, once, in
  `lanes`. `PipelineLane` says only that a pipeline runs it.
- `PipelineLane.ran_only_in` is empty when every run of the pipeline in
  the set ran the lane. Otherwise it names the runs that did.
- `lane_sources_beyond_baseline()` gives the lane source runs other than
  the baseline `main` run, each with the lanes it supplies.
- `StepAttribution.tasks` are the job's tasks whose `TaskRecord.step` is
  the step (D12), and `named_tasks` those its `mise run` names; the rest
  ran as dependencies. `command_check` is set when the step does
  anything else. A step whose command is not reported, or that did not
  run, has none of them.
- `check_keys_of(job)` gives each non-`test` task in the job's `tasks`
  and each step command check, keyed by the job's OS, unique and sorted
  by key text. A job that did not run gives `()` before its OS is
  read.
- `workflow_step_checks(command)` gives the checks a workflow step of a
  job that never ran holds (D13).
- `lane_references_of(record)` gives, for each lane `(leaf, job OS)` of
  the record's jobs that ran, the distinct references across its legs
  (D4). The lane's count in that run is the size of the set. A lane any
  of whose legs has identities not reported is not reported, with the
  first such leg's reason. Jobs that did not run are passed over.
- D12's command reading and the `test` task rule (D11) are private.
  They reach callers only through `step_attributions`, `check_keys_of`
  and `workflow_step_checks`.
- `NotRun` names either its pipeline or its scheduled workflow, and
  `step` for a step that did not execute. `condition` is set for
  `CONDITION_NOT_MET`, and `needs` for `NEEDED_JOB_DID_NOT_SUCCEED`.
- `Pipeline.of` raises `ValueError` for any other event. The generator
  refuses such a run first (D17).

**Ordering, so output is byte-stable**

| Collection | Sorted by |
|---|---|
| `tests` | `(leaf, pass_label is not None, pass_label or "", name)` |
| `oses`, `references` | `OperatingSystem` declaration order |
| `lanes`, `PipelineInventory.lanes`, `LaneSource.lanes` | `(leaf, os)` |
| `pipelines`, `BaselineCheck.pipelines` | `Pipeline` declaration order |
| `runs` | attempt time (D15), then run id |
| `ran_only_in`, `lane_sources_beyond_baseline()` | position in `runs` |
| `checks` | key text |
| `jobs`, `scheduled_workflows` | name |
| `not_run` | pipeline (scheduled workflows last, by file), then job, then step |

---

## Phase 1: The shared inventory module

### Overview

This phase adds the model and its invariants, the two text forms, the
derivation of a job's check keys, and reading and writing, together
with a committed example document. It changes nothing that exists.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py`
(new)

**Changes**: write each of these tests and watch it fail before adding
the code it needs.

**Reference round trips**

- A table of `ExecutedTest`s, each parametrised over every
  `OperatingSystem`, with and without a pass label, round-trips:
  `TestReference.parse(reference.text) == reference`. The names hold:
  - a space;
  - `>`, `›` and `/`;
  - single and double quotes;
  - a backslash;
  - a tab;
  - a newline and an interior `\r`;
  - `|` and `%`, and the literal text `%7C`;
  - leading and trailing spaces;
  - the empty string;
  - a `C*`-category character (U+200B);
  - U+00A0, U+2028 and U+0085;
  - U+180E, whitespace in Unicode 3.2 but not in later versions, which
    is escaped.
- Every reference's `text` holds no character for which `str.isspace()`
  is true, and `len(text.splitlines()) == 1`.

**Literal pins**, so a change to the encoding fails:

```python
assert TestReference(
    leaf="test:unit:tasks",
    os=OperatingSystem.UBUNTU,
    test=ExecutedTest(pass_label=None, name="tests/x.py::test_a[b c]"),
).text == "test:unit:tasks|ubuntu|tests/x.py::test_a[b%20c]"
assert TestReference(
    leaf="test:unit:visualiser",
    os=OperatingSystem.MACOS,
    test=ExecutedTest(pass_label="embed-dist", name="src/a.rs tests::b"),
).text == "test:unit:visualiser|macos|embed-dist|src/a.rs%20tests::b"
assert TestReference(
    leaf="test:unit:frontend",
    os=OperatingSystem.UBUNTU,
    test=ExecutedTest(pass_label=None, name="a.test.ts > renders\n    twice"),
).text == "test:unit:frontend|ubuntu|a.test.ts%20>%20renders%0A%20%20%20%20twice"
assert TestReference(
    leaf="test:unit:frontend",
    os=OperatingSystem.UBUNTU,
    test=ExecutedTest(pass_label=None, name="a \U0001F600"),
).text == "test:unit:frontend|ubuntu|a%20%F0%9F%98%80"
```

The last pin holds a character unassigned in Unicode 3.2, so it fails if
the encoder reads the interpreter's own Unicode database.

**Text that does not parse**

Each of these raises `UnreadableTestReferenceError`:

- too few fields;
- too many fields;
- an unknown OS;
- lowercase hex;
- an unnecessary escape, such as `%41`;
- invalid UTF-8, such as `%FF`;
- a truncated or non-hex escape: `%`, `%4`, `%G1`;
- a raw space.

**The subprocess round trip**

A test runs this through `subprocess.run`, with `cwd=REPO_ROOT` and no
shell:

```
[sys.executable, "-c", "import sys; from tasks.shared.ci_timing.baseline_inventory import TestReference; sys.stdout.write(TestReference.parse(sys.argv[1]).model_dump_json())", reference.text]
```

It does this for a reference whose name holds a quote, a backslash,
`›`, a tab and a newline. It asserts that `TestReference.model_validate_json`
of the output equals the reference.

**Check keys**

- `CheckKey.parse(key.text) == key` for:
  - mise tasks;
  - a multi-line `run:` command holding quotes, backslashes and tabs;
  - a `uses:` string.
- A literal pin:
  `CheckKey(os=UBUNTU, subject=MiseTaskCheck(task="lint:check")).text == "ubuntu|task|lint:check"`.
- A literal pin for a two-line command: `"ubuntu|step|cargo%20deny%0Acheck"`.
- Malformed key text raises `UnreadableCheckKeyError`.

**Step attribution and check keys**

Over `JobRecord`s built with `doubles.py`, whose `tasks` hold only what
mise prints (leaves and dependencies, never a `depends`-only aggregate),
`step_attributions(job)` gives:

| Step | Tasks recorded in its log | Attributed to | Command check |
|---|---|---|---|
| `uses: actions/checkout@sha` | none | none | the `uses:` string |
| `mise run lint:check` | `lint:check` | `lint:check` | none |
| `mise run test:unit` | `test:unit:tasks`, `test:unit:cli` | both | none |
| `mise run cli:check` | `format:cli:check`, `lint:cli:check` | both | none |
| `mise run build && cargo deny check` | `build` | `build` | the whole command |
| `mise run a ::: b` | `a`, `b` | `a`, `b` | none |
| `mise run x -- --flag "${Y}"` | `x` | `x` | none |
| `mise run x` | none | none | the command |
| `mise run x > out.txt` | `x` | `x` | the command |
| `mise run x` then, on the next line, `cargo deny check` | `x` | `x` | the whole command |
| `mise run a &&`, then `mise run b` on the next line | `a`, `b` | `a`, `b` | none |
| `\`-continued multi-line `mise run` | `x` | `x` | none |
| `echo "unclosed` | none | none | the command |
| command not reported (GitHub-supplied) | none | none | none |
| step not run | none | none | none |

`StepAttribution.named_tasks` is `test:unit` for the `mise run test:unit`
row, so its leaves show as run for it, and `("a:b", "c:d")` for a step
`mise run a:b ::: c:d`.

`check_keys_of(job)`:

- keys each non-`test` task in `tasks` by `(os, task)`, including a
  dependency task such as `deps:install:python` that no step names;
- keys each command check by `(os, command)`;
- never keys `test`, `test:unit` or `test:unit:tasks`;
- gives unique keys sorted by key text;
- gives `()` for a skipped job with empty labels and no steps;
- raises `UnreadableRunnerOsError` for a job that ran and whose OS is
  not reported;
- raises `JobTasksNotReportedError`, with the reason, for a job that ran
  and whose `tasks` are `NO_JOB_LOG`. So does `step_attributions`.

`workflow_step_checks` gives `lint:check` for `mise run lint:check`,
nothing for `mise run test:unit`, and the command for
`mise run x && cargo tree`.

`check_keys_of` never keys `test` or `test:e2e`, and keys `testing:x`,
`tests` and `lint:test`.

`lane_references_of(record)`:

- gives two ubuntu legs of one leaf, with overlapping identities, one
  lane whose references are their union;
- gives the same identity on ubuntu and macOS as two lanes;
- passes over a skipped job's `JOB_DID_NOT_RUN` lanes;
- gives a lane one of whose legs is `PER_TEST_LINES_NOT_RECOGNISED` as
  not reported with that reason;
- raises `JobLanesNotReportedError`, naming the job, for a job that ran
  and whose `lanes` are `NO_JOB_LOG`.

**The document**

- `parse_inventory(inventory_text(example)) == example`.
- `write_inventory` then `read_inventory` gives back an equal inventory.
- `inventory_text(example_inventory()) == EXAMPLE.read_text()`, where
  `EXAMPLE` is the new
  `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`.
- `format_version: 2`, an unknown field, a malformed `AttemptId` and a
  missing file each raise `UnreadableBaselineInventoryError`, with the
  path, and the field where there is one, in the message.
- The only value `BaselineInventory`'s `format_version` admits is
  `INVENTORY_FORMAT_VERSION`:
  `get_args(BaselineInventory.model_fields["format_version"].annotation) == (INVENTORY_FORMAT_VERSION,)`.
- Each invariant, built from the example with exactly one thing broken,
  raises its named error, both from the constructor and from
  `parse_inventory`:
  - a duplicated reference;
  - a lane count one more than its references;
  - a reference naming a run other than its lane's source;
  - a test whose `oses` disagree with its references;
  - a reference whose leaf, or whose identity, differs from its test's;
  - a run id missing from `runs`, in turn as a reference's run, a
    lane's source, a `check_source`, a `ran_only_in` entry and
    `baseline_main_run`;
  - a `PipelineLane` naming no lane in `lanes`;
  - a reference whose lane is not in `lanes`;
  - a lane key, or a check key, given twice;
  - a `NotRun` naming both a pipeline and a scheduled workflow, or
    neither;
  - a pipeline missing, or given twice.
- `references()` flattens every test's references in test order.
- `tests_of(LaneKey)` returns that lane's entries, and nothing for the
  ubuntu-only lane's key with `macos`.
- `pipeline(Pipeline.MAIN)` returns the main entry.
- `lane_sources_beyond_baseline()` gives the non-baseline source run
  with its lanes.
- `attempt_id(12, 2) == "12/2"`, and `attempt_id_of` of a record gives
  its run id and attempt.
- `Pipeline.of(RunEvent.PUSH) is Pipeline.MAIN`, and
  `Pipeline.of(RunEvent.SCHEDULE)` raises `ValueError`.

#### 2. The module (green)

**File**: `tasks/shared/ci_timing/baseline_inventory.py` (new)

**Changes**: implement the API above.

The field encoder is the public `escaped_field`, and the decoder is the
module-private `_unescaped(field: str, *, refuse: Callable[[str], Exception]) -> str`.
The decoder re-escapes what it decoded and refuses unless the result
equals its input.

```python
_SEPARATOR = "|"


_FROZEN_UNICODE = unicodedata.ucd_3_2_0
_WHITESPACE_BIDIRECTIONAL_CLASSES = frozenset({"WS", "B", "S"})


def _is_whitespace(character: str) -> bool:
    return (
        _FROZEN_UNICODE.category(character) == "Zs"
        or _FROZEN_UNICODE.bidirectional(character)
        in _WHITESPACE_BIDIRECTIONAL_CLASSES
    )


def _must_escape(character: str) -> bool:
    return (
        character in "%|"
        or _is_whitespace(character)
        or _FROZEN_UNICODE.category(character).startswith("C")
    )


def escaped_field(field: str) -> str:
    return "".join(
        "".join(f"%{byte:02X}" for byte in character.encode())
        if _must_escape(character)
        else character
        for character in field
    )
```

**File**: `tasks/shared/ci_timing/errors.py`

**Changes**: add the errors listed under "Shared Module API".

**File**: `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`
(new)

**Changes**: written from `example_inventory()` in the test module. The
example holds:

- two lanes on both OSes, and one lane on ubuntu only;
- a lane source run other than the baseline `main` run;
- a `ran_only_in` lane;
- a check of each subject kind;
- a not-run check, not run in one pipeline.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "test_baseline_inventory"` passes,
      having failed before the module existed.
- [x] `mise run build-system:check` exits 0. That covers ruff, pyrefly
      and `test_imports.py`'s import rules for the new module.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] Running `uv run python -c "from tasks.shared.ci_timing.baseline_inventory import TestReference as T; print(T.parse('test:unit:tasks|ubuntu|tests/x.py::a%20b').test)"`
      prints the name with its space.
- [x] `baseline-inventory-example.json` reads clearly as a sample for
      PP-1049.

---

## Phase 2: Single-set figures from the comparison code

### Overview

This phase exposes one set's spreads and left-out entries from the
comparison code. `compare_arms` keeps every result and byte of output.
The golden is captured and committed **before** `comparison.py` is
touched.

### Changes Required

#### 1. Capture the golden (first, against unchanged code)

**File**: `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py`
(new)

**Changes**: two golden layers, committed and green against the current
code before any refactor.

**Task level**

- `saved_fixture_copy("main", root)` and
  `saved_fixture_copy("pull-request", root)` are written into
  `tmp_path`.
- `compare_ci_task` is run with:
  - `copies=str(root)`, `offline=True`;
  - `baseline=["48501144593/1"]`, `candidate=["49881498629/1"]`;
  - `os="ubuntu"`, `figure="job:CI passed"`, a job both copies hold;
  - once as text and once with `json=True`.
- The test also asserts that the text output ends with its `Verdict:`
  line, so a refusal can never become the golden.
- The output (`capsys.readouterr().out`) must equal
  `tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/copies-ubuntu.txt`
  and `copies-ubuntu.json`.

**Record level**

`comparison_text(compare_arms(...))` and `arm_comparison_report(...)`
over `golden_records()` must equal `records-macos.json`,
`records-macos.txt`, `records-ubuntu.json` and `records-ubuntu.txt`.

`golden_records()` is built with `doubles.py` builders and exercises
every `_gather` branch:

- five baseline and five candidate runs;
- a macOS 3-CPU stratum with a 5-CPU job left out;
- a job whose CPU count is not reported;
- a critical path that is not reported;
- a task run in two steps (`#step` naming);
- a task with no `Finished in` line;
- a lane in a repetition job;
- a lane cut short by a failed task;
- a job whose `tasks`, and one whose `lanes`, are not reported;
- an admitted job whose execution time is not reported;
- a lane job left out of `lane_count`;
- a non-qualifying run with `qualifying_only=True`.

Both arms hold an admission left-out and a gather left-out (the
candidate a 5-CPU job, the baseline a not-reported execution time, and
the reverse), so the golden pins how `compare_arms` interleaves them.

The expected files are written once from the current code, inspected,
and committed in this step.

#### 2. Single-set tests (red)

**File**: `tests/unit/tasks/shared/ci_timing/test_set_figures.py` (new)

**Changes**: tests for `set_figures(records, stratum)`.

**Values**

- For each figure that `compare_arms` reports, the spreads equal the
  baseline arm's spreads when the same records are given as the
  baseline and an empty candidate is given. The figures covered are job
  execution, task `Finished in`, crates, lane count and critical path in
  macOS.
- The median of an even number of runs is the mean of the middle two.
- A not-reported value is absent from the spread, and appears in
  `left_out` with its `NotReportedReason`.
- A 5-CPU macOS job is left out of a `macos`/3 set with
  `OFF_THE_STRATUMS_CPU_COUNT`.
- Ubuntu jobs of 2 and 4 CPUs pool in one `ubuntu` set.
- A `macos-intel` set holds only `macos-intel` jobs.

**Refusals**

- A run given twice raises `RepeatedRunError`.
- Mixed critical-path kinds in macOS raise
  `IncomparableCriticalPathsError`.

#### 3. The refactor (green)

**File**: `tasks/shared/ci_timing/comparison.py`

**Changes**

- `_Comparing` and its helpers collect `SetLeftOut`s with no arm.
- `compare_arms` attaches each entry's arm by its run, which belongs to
  exactly one arm (`_refuse_repeated_runs`), giving `LeftOut`s in the
  same order as today.
- Add:

```python
class SetLeftOut(RecordModel):
    run: str
    figure: str | None
    job: str | None
    reason: LeftOutReason
    not_reported: NotReportedReason | None = None


@dataclass(frozen=True, slots=True)
class SetFigures:
    stratum: Stratum
    runs: tuple[str, ...]
    spreads: tuple[tuple[Figure, ExactSpread], ...]
    left_out: tuple[SetLeftOut, ...]

    def spread_of(self, figure: Figure) -> ExactSpread | None: ...


def set_figures(
    records: Sequence[CiRunRecord], stratum: Stratum
) -> SetFigures: ...
```

`set_figures` behaves as follows:

- it refuses repeated runs and, in macOS, mixed critical paths;
- it admits every run (no qualifying filter);
- it names figures with `_FiguresSeen.across` over its own runs only;
- it gathers with `_gather`;
- it sorts its spreads by `str(figure)`.

### Success Criteria

#### Automated Verification

- [x] The golden tests pass on the commit before `comparison.py`
      changes, and still pass after it, with the expected files
      byte-equal.
- [x] `git diff`, or `jj diff`, shows no edit to an assertion in
      `test_comparison.py`, `test_comparison_report.py` or
      `test_measure.py`'s `TestCompareCiTask`.
- [x] `mise run test:unit:tasks --filter "comparison or compare_ci or set_figures"`
      passes.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] Reviewers confirm that the golden expected files were committed
      ahead of the refactor. Either they are in an earlier commit, or
      the PR description shows them generated from unchanged code.
      Confirmed at validation: "Capture a compare-ci golden before
      refactoring the comparison" adds only the golden test and its six
      expected files; the next commit, "Expose single-set figures from
      the comparison code", changes `comparison.py` and touches none of
      them, and none has changed since.

---

## Phase 3: Recorded choices, copy digests and the ancestry check

### Overview

This phase creates the generator package `tasks/shared/baseline_inventory/`
with:

- its errors;
- the recorded choices document;
- copy digests;
- the `CommitAncestry` port and its wiring onto the shared history
  adapters, which gain `has_commit` and `is_ancestor` (Decision Log
  D17).

It also adds the test-side saved-run builder.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py`

- A full choices document round-trips. It holds:
  - two runs in the set, and two runs left out;
  - a `runtime-pin-guard.yml` run;
  - the cut-off;
  - a first improvement merge, and a variant with none merged;
  - the children checked, with when;
  - API reads, one of them failed;
  - pull-request evidence;
  - contract fixes, and contract bugs;
  - overlaps;
  - ancestry markers and per-run ancestry.
- `format_version: 2` raises `UnreadableRecordedChoicesError`, and
  `get_args` of `format_version`'s annotation is
  `(CHOICES_FORMAT_VERSION,)`.
- Each of these raises `IncompleteRecordedChoicesError`, naming the run:
  - a run that is both in the set and left out;
  - evidence for a run in no list;
  - a run in the set with no ancestry;
  - ancestry naming an unknown marker.
- A commit field that is not a full SHA (`COMMIT_SHA_PATTERN`), such as
  `main`, raises `UnreadableRecordedChoicesError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_copy_digest.py`

- Equal trees give equal digests.
- A changed byte, a renamed file, or an added file changes the digest.
- `record.json` is ignored.
- A literal digest pin of a nested tree holding both `a.txt` and `a/z`,
  which sorted POSIX order puts in that order.

**File**: `tests/unit/tasks/shared/build_measurement/test_history.py`

Over the existing jj and git `repository` fixture, for each of
`JjHistory` and `GitHistory`:

- `has_commit` is true for a held commit, and false for a well-formed
  absent SHA;
- `is_ancestor` is true for an ancestor, for the commit itself and for
  a merge's second parent, and false for a sibling branch;
- each, over a root that is not a repository, raises `HistoryError`;
- `test_the_adapters_only_issue_read_only_commands` also calls both,
  with its allowed subcommand set unchanged.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_wiring.py`

Over real jj and git repositories built in `tmp_path`
(`build_measurement/repositories.py`):

- `live_ancestry(root)` answers `has_commit` and `is_ancestor` as a jj
  checkout and as a git one say;
- a root that is not a repository raises `UnreadableAncestryError`;
- a failing history command (`is_ancestor` of an absent commit) raises
  `UnreadableAncestryError`, naming the command.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_ancestry.py`

- `confirm_ancestry(choices, run_commits, lookup)`, where `run_commits`
  maps each run to its record's `head_sha`, returns when every recorded
  value agrees with the repository.
- It raises `AncestryContradictionError`, naming the run, the marker and
  both values, when a value disagrees for present commits.
- It uses the recorded value without consulting `is_ancestor` when
  either commit is absent. A recording fake port asserts that.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_saved_runs.py`

A `SavedRun` built with:

- the event, head SHA, `created_at` and `run_started_at`;
- jobs with labels and steps;
- per-job logs built from `runner-reports/*.txt` lines and mise-prefixed
  task lines;
- a workflow text;
- for a job in a concurrency group, the holder lookups;

is saved into a root, and `record_for(..., CopySource(root, writable=False), offline=True)`
reads it into a record with the expected jobs, lanes and CPU counts,
and a `prerelease` job whose `QueueSplit` has the expected non-zero
`lock_wait_seconds`. It does this through a transport that fails on any
request.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_imports.py`

On the pattern of `tests/unit/tasks/shared/ci_timing/test_imports.py`,
only `wiring` imports `tasks.shared.build_measurement.history`.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/__init__.py` (empty)

**File**: `tasks/shared/baseline_inventory/errors.py`

Each error subclasses `CiTimingRefusedError`, and each message ends with
`; <remedy>`:

- `UnreadableRecordedChoicesError`
- `IncompleteRecordedChoicesError`
- `AncestryContradictionError`
- `UnreadableAncestryError`
- `UnqualifiedRunInSetError`
- `NoBaselineMainRunError`
- `NoPullRequestRunError`
- `LaneCountMismatchError`
- `LaneIdentitiesNotReportedError`
- `StaleBaselineInventoryError`

**File**: `tasks/shared/baseline_inventory/choices.py`

```python
CHOICES_FORMAT_VERSION: Final = 1
CHOICES_FILE_NAME: Final = "PP-1014-baseline-inventory-choices.json"

class LeftOutRun(RecordModel):
    run: AttemptId
    window_rule: str

class ImprovementMerge(RecordModel):
    item: str
    commit: str
    merged_at: datetime

class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    checked_at: datetime

@unique
class ApiReadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"

class ApiRead(RecordModel):
    at: datetime
    request: str
    outcome: ApiReadOutcome
    detail: str | None

class PullRequestEvidence(RecordModel):
    run: AttemptId
    evidence: str

class ContractFix(RecordModel):
    commit: str
    caused_by: AttemptId
    summary: str

class ContractBug(RecordModel):
    bug: str
    run: AttemptId
    lane: LaneKey
    summary: str

@unique
class OverlapKind(StrEnum):
    EXPERIMENT = "experiment"
    PROBE = "probe"
    HARNESS = "harness"

class OverlappingRun(RecordModel):
    run_id: int
    kind: OverlapKind

class Overlap(RecordModel):
    run: AttemptId
    overlapped_by: tuple[OverlappingRun, ...]

class AncestryMarker(RecordModel):
    name: str
    commit: str

class MarkerContainment(RecordModel):
    marker: str
    contained: bool

class RunAncestry(RecordModel):
    run: AttemptId
    recorded_at: datetime
    contains: tuple[MarkerContainment, ...]

class RecordedChoices(RecordModel):
    format_version: Literal[1] = CHOICES_FORMAT_VERSION
    repository: str
    the_set: tuple[AttemptId, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: AttemptId
    cut_off: datetime
    first_improvement_merge: ImprovementMerge | None
    children_checked: ChildrenChecked
    api_reads: tuple[ApiRead, ...]
    pull_request_evidence: tuple[PullRequestEvidence, ...]
    contract_fixes: tuple[ContractFix, ...]
    contract_bugs: tuple[ContractBug, ...]
    overlaps: tuple[Overlap, ...]
    ancestry_markers: tuple[AncestryMarker, ...]
    ancestry: tuple[RunAncestry, ...]

def parse_choices(text: str, *, source: Path) -> RecordedChoices: ...
def read_choices(path: Path) -> RecordedChoices: ...
```

Every `commit` field above is a `CommitSha`, a `str` constrained to
`api_resources.COMMIT_SHA_PATTERN`, so no symbolic revision reaches git
or jj. `read_choices` applies the D17 cross-checks that need no copy. The
checks that each pull-request run in the set has evidence, and that
each run in the set is a `pull_request` or `push` run, need the runs'
events, so `assembly.py` runs them in Phase 7, raising the same error.

**File**: `tasks/shared/baseline_inventory/copy_digest.py`

`copy_digest(attempt_directory: Path) -> str`, as specified in D16.

**File**: `tasks/shared/baseline_inventory/ancestry.py`

- The `CommitAncestry` Protocol, with `has_commit(sha) -> bool` and
  `is_ancestor(ancestor, descendant) -> bool`.
- `confirm_ancestry(choices: RecordedChoices, run_commits: Mapping[AttemptId, str], lookup: CommitAncestry) -> None`.
  A run's commit is its record's `head_sha`, never a recorded value.

**File**: `tasks/shared/build_measurement/history.py`

`JjHistory` and `GitHistory` gain `has_commit(commit: str) -> bool` and
`is_ancestor(ancestor: str, descendant: str) -> bool` (Decision Log
D17). Both take full SHAs, run through the adapter's `run`
(`checked_run`), and answer by whether stdout is empty, using only
subcommands the adapters already issue:

- jj: `jj --ignore-working-copy log --no-graph -T commit_id -r
  'present(<sha>)'` and `-r '<ancestor> & ::<descendant>'`;
- git: `git rev-list --no-walk --ignore-missing <sha>^{commit}` and
  `git rev-list -n 1 <ancestor> ^<descendant>`.

Any failing command, including over a root that is not a repository,
raises `HistoryError`.

**File**: `tasks/shared/baseline_inventory/wiring.py`

`live_ancestry(root: Path) -> CommitAncestry`, choosing `JjHistory` or
`GitHistory` by `repository_kind(root)` as
`build_measurement/wiring.py:history_of` does. It turns
`NotARepositoryError`, and any `HistoryError` the history raises, into
`UnreadableAncestryError`. It is the only module of the package that
imports `tasks.shared.build_measurement.history`.

**File**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`

`SavedRun` and `saved_run(run: SavedRun, root: Path) -> RunAddress`. It
writes through `fetch_run_copy` with a `RecordedTransport`, composing
`doubles.py`'s `FixtureRun`, which gains the attempt fields below and
holder lookups. Logs hold only the prefixed lines mise prints: leaves
and dependencies, never a `depends`-only aggregate.

**File**: `tests/unit/tasks/shared/ci_timing/doubles.py`

`attempt_document` gains keyword-only `head_sha`, `created_at`,
`run_started_at` and `path` parameters. Their defaults leave every
existing caller's bytes unchanged.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_inventory"` passes.
- [x] Every existing `ci_timing` test still passes:
      `mise run test:unit:tasks --filter ci_timing`.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] A hand-written choices JSON is pleasant to edit, and the messages
      for a missing evidence entry and for a contradicted ancestry name
      the run and say what to do.

---

## Phase 4: Jobs and baseline checks

### Overview

This phase covers:

- reading the jobs of a workflow file, including those that never ran;
- keying baseline checks across the pipelines and the scheduled
  workflow, through the shared `step_attributions` and `check_keys_of`.

It also makes two private rules of the record-building code public,
unchanged. `reading._operating_system` becomes
`reading.operating_system_of`. `workflow.job_instances(job)` gives each
instance's rendered name with its matrix combination, and
`WorkflowJob.from_yaml` then uses it. The existing record tests cover
both, and no record changes.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/ci_timing/test_workflow.py`

- `job_instances` gives each instance's name, as `instance_names`
  renders it, with its combination, across an axis, `exclude` and
  `include`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py`

`workflow_jobs(text) -> tuple[WorkflowJobSpec, ...]` gives:

- each job's key and instance names, as `Workflow.parse` renders them;
- its `if:` text, `needs:` and `environment:`;
- each step's `if:` and command;
- `spec.os_of(instance)`, read when asked for, from:
  - a literal `ubuntu-latest`;
  - `macos-latest`;
  - `macos-15-intel`;
  - `${{ matrix.os }}`, with axis and `include`.

An unsupported expression raises `UnreadableRunnerOsError` when the OS
is asked for. Reading the workflow does not raise it.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_job_listings.py`

`pipeline_jobs(sources)` lists one job that ran in two runs, with
different CPU counts and different Rust-cache restore and save states,
with exactly each run's values. It lists a `NotRun` for each job the
check source run did not run.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_checks.py`

Over records and the workflow text, `baseline_checks(sources)`:

- lists each key that `check_keys_of` gives once, with every job, the
  pipelines and the scheduled workflows;
- marks a check held only by a job the check source run did not run as
  not run in that pipeline. There is one case per reason, each asserting
  the exact `NotRun`:
  - `AWAITED_APPROVAL`, for a job the record shows awaiting approval,
    even if a later copy would show it approved;
  - `CANCELLED` and `NOT_LISTED`, each for a job that has an `if:`;
  - `NEEDED_JOB_DID_NOT_SUCCEED`, for a skipped job with an `if:` whose
    needed job awaited approval, naming that job;
  - not `NEEDED_JOB_DID_NOT_SUCCEED` but `CONDITION_NOT_MET` for a
    skipped job whose `if:` holds `always()`;
  - `CONDITION_NOT_MET`, carrying the `if:` text, for a skipped job;
  - `SKIPPED`, for a skipped job with no `if:`;
  - `SKIPPED`, not `NOT_LISTED`, for a matrix job GitHub listed once
    under its bare name;
- gives a check held by a job that one pipeline ran and the other did
  not a `not_run` entry for the second pipeline only;
- keys a never-run job's steps through `workflow_step_checks`;
- lists the jobs of `main.yml` at the baseline commit that the
  pull-request check source run did not run, as not run with the reason;
- lists a job that the pull-request check source run ran, but that the
  file at the baseline commit lacks, with that run;
- lists a check that another run in the set ran, but that the check
  source run did not, with those runs;
- for the `runtime-pin-guard.yml` run, lists:
  - every job with its OS, steps and mise tasks;
  - its checks under scheduled workflow `runtime-pin-guard.yml`;
  - a step it did not execute as not run, with the step's `if:`.

#### 2. Code (green)

**File**: `tasks/shared/ci_timing/reading.py` and `workflow.py`

The rename and the extraction described in the Overview.

**File**: `tasks/shared/baseline_inventory/workflow_jobs.py`

- `WorkflowJobSpec(key, instance_names, condition, needs, environment, steps)`,
  with `os_of(instance: str) -> OperatingSystem`.
- `WorkflowStepSpec(display_name, condition, command)`.
- `workflow_jobs(text: str) -> tuple[WorkflowJobSpec, ...]`.

This module reuses `Workflow.parse` for keys, instance names and step
display names, and `job_instances` and `operating_system_of` for OSes.
It reads `if:`, `needs:`, `runs-on:`, `environment:` and step `if:` from
`yaml.safe_load` of the same text.

**File**: `tasks/shared/baseline_inventory/job_listings.py`

- `JobListing`: name, OS, per-run CPU count, per-run Rust-cache state
  and `StepAttribution`s.
- `PipelineJobs`: per pipeline, the `JobListing`s of its check source
  run, and the jobs not run with their `NotRun`.
- `pipeline_jobs(sources: CheckSources) -> Mapping[Pipeline, PipelineJobs]`.

**File**: `tasks/shared/baseline_inventory/checks.py`

```python
@dataclass(frozen=True, slots=True)
class CheckSources:
    check_sources: Mapping[Pipeline, CiRunRecord]
    other_runs: Sequence[CiRunRecord]
    main_workflow: str
    runtime_pin_guard: CiRunRecord
    runtime_pin_guard_workflow: str

def baseline_checks(sources: CheckSources) -> tuple[BaselineCheck, ...]: ...
```

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "workflow_jobs or job_listings or test_checks or test_workflow"`
      passes, and every existing `ci_timing` test still passes.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] Run `workflow_jobs` over today's `.github/workflows/main.yml` in a
      REPL and check that:
  - every job that can go unrun resolves an OS for each instance;
  - `test-e2e`'s `os_of` raises `UnreadableRunnerOsError`;
  - `approve-release`, `release`, `build-docs` and `deploy-docs` carry
    their `if:`, `needs:` or environment.

---

## Phase 5: Derived runs, tests, references, lanes and invariants

### Overview

This phase derives:

- the baseline `main` run;
- the check source runs;
- the lane source runs;
- test entries with references;
- lanes with baseline counts, and the lanes each pipeline runs;
- per-run, per-leg lane counts.

It also refuses lanes a record cannot vouch for (D23). The reference
invariants are the shared model's (Phase 1).

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_derived_runs.py`

- Given a set where:
  - the latest `main` attempt's `Check measurement harness` jobs failed;
  - run 1's attempt 2 started after run 2 was created, although run 1
    was created first;
  - run 1/2's harness jobs succeeded;

  then the baseline `main` run is run 1/2, the `main` check source run
  is run 1/2, and the pull-request check source run is the latest
  pull-request attempt by D15.
- An attempt 1 whose `attempt_started_at` differs from its
  `created_at` is timed by `created_at`.
- No `main` run whose harness succeeded raises `NoBaselineMainRunError`,
  and so does a `main` run that lists no harness job at all.
- No pull-request run raises `NoPullRequestRunError`.
- A run in the set that does not qualify raises
  `UnqualifiedRunInSetError`.
- Lane source runs:
  - a lane the baseline run ran comes from it;
  - a lane only an older `main` run ran comes from the latest such
    `main` run, even when a later pull-request run also ran it;
  - a pull-request-only lane comes from the latest pull-request run
    that ran it;
  - with no lane of either kind, `lane_sources` is empty, and the index
    says none (Phase 7).

**File**: `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py`

- A test on both OSes is one entry, with two references.
- A ubuntu-only `test:e2e:visualiser:docker` lane gives single-OS
  entries.
- Every reference records its run.
- Identities found on only one OS are listed per leaf.
- Two ubuntu legs, the same leaf, and overlapping identities:
  - the count is recorded per leg;
  - the baseline count is the size of the union, which equals the
    references;
  - identities found in only some legs are listed (D4).
- The baseline count equals the number of references per lane. Each
  leg's count equals its runner's count.
- `ran_only_in` names the runs of a pipeline that ran a lane only some
  of them ran. Lanes that differ between pull-request and `main` runs
  are listed.
- Each lane's count in every run of the set is listed per leg with the
  run's commit. A leg whose identities or runner count are not reported
  shows that reason and the contract bug the choices name for
  `(run, lane)`.

**Refusals (D23)**, each built so exactly one thing breaks, and each
asserting the reason or job in the message:

| Error | Lane source run's record |
|---|---|
| `LaneIdentitiesNotReportedError` | a leg's identities `PER_TEST_LINES_NOT_RECOGNISED` |
| `LaneIdentitiesNotReportedError` | a leg's identities `REPORTER_NAMES_NO_PASSING_TESTS` |
| `LaneCountMismatchError` | a leg's runner count `NO_RUNNER_SUMMARY` |
| `LaneCountMismatchError` | a leg's count and runner count `LANE_DID_NOT_FINISH` |
| `LaneCountMismatchError` | a leg whose identities repeat |
| `JobLanesNotReportedError` | a job that ran, of a run in the set, whose `lanes` are `NO_JOB_LOG` |

A skipped job whose `lanes` are `JOB_DID_NOT_RUN` refuses nothing.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/derived_runs.py`

```python
def attempt_time(record: CiRunRecord) -> datetime: ...

@dataclass(frozen=True, slots=True)
class DerivedRuns:
    baseline_main: CiRunRecord
    check_sources: Mapping[Pipeline, CiRunRecord]
    lane_sources: Mapping[LaneKey, CiRunRecord]

def derive_runs(the_set: Sequence[CiRunRecord]) -> DerivedRuns: ...
```

The `main` run's harness job is found by the `Check measurement harness`
name prefix that `main.yml` gives `check-measure-harness`. A run
qualifies as the baseline only when it lists at least one instance of
that job and every instance concluded `success`.

**File**: `tasks/shared/baseline_inventory/tests_and_lanes.py`

- `baseline_tests(...)`, `baseline_lanes(...)`, `pipeline_lanes(...)`,
  `lane_counts_by_run(...)` and `one_os_identities(...)`.
- `refuse_unvouched_lanes(the_set, lane_sources)`, which raises the D23
  errors.

Lanes, references and counts per run come from the shared
`lane_references_of`; this module adds only the per-leg detail and the
D23 refusals.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "derived_runs or tests_and_lanes"`
      passes.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] Each refusal message names the lane by leaf and OS, and the run as
      `<id>/<attempt>`, and ends with a remedy.

---

## Phase 6: Figures

### Overview

This phase computes, per pipeline, the stratum spreads, the critical-path
section and the macOS sections off 3 CPUs. Every figure comes from
`set_figures` or straight from records.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_figures.py`

These tests use records whose every expected figure is computed by
hand, with round numbers.

**Spreads**

- Job execution, job queue, task `Finished in` and crates spreads are
  grouped by pipeline and stratum. The strata are `ubuntu`,
  `macos on 3 CPUs`, and `macos-intel` in its own section.
- Ubuntu jobs of 2 and 4 CPUs are in one ubuntu stratum.
- The median of an even number of runs is the mean of the middle two.
- A task with no `Finished in` line is left out, with its reason.
- A stratum section holds only job, task and crates figures, and queue.
  No `lane:` or critical-path spread appears in it, although
  `set_figures` computes them.

**`figure_text`**

`3`, `0.333`, `0.5`, `0`, `0.002` and `2.001` for `Fraction(3)`,
`Fraction(1, 3)`, `Fraction(1, 2)`, `Fraction(5, 10000)`,
`Fraction(15, 10000)` and `Fraction(2001, 1000)`.

**The critical-path section**, under the macOS 3-CPU heading:

- each run's path by job;
- median, minimum and maximum of:
  - path execution;
  - runner queue;
  - release-lock wait, as a figure separate from runner queue;
  - wall time to `CI passed` for pull-request runs;
  - wall time to the published prerelease for `main` runs.
- A not-reported wall is listed with its reason, and is kept out of the
  spread.
- Ubuntu path jobs still count in the ubuntu stratum's job spreads.

**The 5-CPU section**

A run left out with a macOS job on 5 CPUs has its macOS jobs' execution
and queue, its critical path and its wall time listed, each equal to
its record. It appears in no 3-CPU spread.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/figures.py`

```python
INVENTORY_STRATA: Final = (
    Stratum(os=OperatingSystem.UBUNTU, cpus=None),
    Stratum(os=OperatingSystem.MACOS, cpus=3),
    Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None),
)

@dataclass(frozen=True, slots=True)
class JobQueueSpread:
    job: str
    spread: ExactSpread

@dataclass(frozen=True, slots=True)
class StratumFigures:
    stratum: Stratum
    figures: SetFigures
    queue: tuple[JobQueueSpread, ...]
    queue_left_out: tuple[SetLeftOut, ...]

@dataclass(frozen=True, slots=True)
class RunPath:
    run: AttemptId
    path: Reading[CriticalPath]

@dataclass(frozen=True, slots=True)
class NotReportedWall:
    run: AttemptId
    reason: NotReportedReason

@dataclass(frozen=True, slots=True)
class CriticalPathSection:
    paths: tuple[RunPath, ...]
    execution: ExactSpread | None
    runner_queue: ExactSpread | None
    lock_wait: ExactSpread | None
    wall: ExactSpread | None
    walls_not_reported: tuple[NotReportedWall, ...]

@dataclass(frozen=True, slots=True)
class PipelineFigures:
    pipeline: Pipeline
    strata: tuple[StratumFigures, ...]
    critical_path: CriticalPathSection

@dataclass(frozen=True, slots=True)
class OffThreeCpuRun:
    run: AttemptId
    jobs: tuple[JobRecord, ...]
    critical_path: RunCriticalPath

def pipeline_figures(pipeline: Pipeline, runs: Sequence[CiRunRecord]) -> PipelineFigures: ...
def off_three_cpu_sections(runs: Sequence[CiRunRecord]) -> Mapping[int, tuple[OffThreeCpuRun, ...]]: ...
def figure_text(value: Fraction) -> str: ...
```

Queue admission reuses `Stratum.holds` and `Stratum.reason_to_leave_out`.
A test asserts that each stratum's queue spreads cover exactly the jobs
its execution spreads cover.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "test_figures"` passes.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] The hand computation of each expected figure is written into the
      test as literal values that a reader can check.

---

## Phase 7: Assembly and the index document

### Overview

This phase assembles the `BaselineInventory` and the index document from
`InventoryInputs`, and renders the Markdown index deterministically.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py`

- `assemble(inputs)` over saved runs, built with `saved_runs.py` and
  read with `record_for` offline from a read-only root, gives an
  inventory whose runs, baseline commit, baseline `main` run, check
  source runs, lane sources, lane counts and check keys equal literal
  values written into the test from the scenario (`AttemptId` strings,
  `CheckKey.text` forms, `NotRun` values). Its lane test entries equal
  the identities in each lane source run's record.
- A pull-request run in the set with no evidence, and a run in the set
  that is neither `pull_request` nor `push`, each raise
  `IncompleteRecordedChoicesError` naming the run.
- Every run, baseline commit, lane with its baseline count, lane source
  run, check source run and baseline check in the JSON appears with the
  same values in the rendered index. The test asserts on the rendered
  rows, taking each from `inventory`.
- The index shows each recorded-choices fact as given, including:
  - a failed API read;
  - a `main` run without PP-1033's merge;
  - "no improvement merged", with the children checked and when.
- The index records a copy digest for every run named: in the set, left
  out, and the `runtime-pin-guard.yml` run.
- The index summarises tests per lane, and holds no references.
- The index says "no lane source run other than the baseline `main`
  run" when that is so.
- Rendering the same inputs twice gives identical bytes, and so does
  rendering them with the choices' lists and the records mapping
  permuted.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/assembly.py`

```python
@dataclass(frozen=True, slots=True)
class InventoryInputs:
    choices: RecordedChoices
    records: Mapping[AttemptId, CiRunRecord]
    workflow_texts: Mapping[AttemptId, str]
    copy_digests: Mapping[AttemptId, str]

@dataclass(frozen=True, slots=True)
class InventoryIndex:
    choices: RecordedChoices
    copy_digests: Mapping[AttemptId, str]
    jobs: Mapping[Pipeline, PipelineJobs]
    lane_counts: LaneCountsByRun
    one_os_identities: OneOsIdentities
    figures: tuple[PipelineFigures, ...]
    off_three_cpus: Mapping[int, tuple[OffThreeCpuRun, ...]]

@dataclass(frozen=True, slots=True)
class AssembledInventory:
    inventory: BaselineInventory
    index: InventoryIndex

def assemble(inputs: InventoryInputs) -> AssembledInventory: ...
```

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION: Final = 1`, `INDEX_FILE_NAME: Final =
"PP-1014-baseline-inventory.md"`, and
`index_document(assembled: AssembledInventory) -> str`. It renders
these sections, in this order:

1. The header, with `INVENTORY_FORMAT_VERSION` and
   `INDEX_FORMAT_VERSION`.
2. Runs:
   - the set, with pipeline, commit and attempt time;
   - the runs left out, with the window rule each breaks;
   - the `runtime-pin-guard.yml` run;
   - the cut-off;
   - the first improvement merge, and the children checked;
   - the overlaps;
   - pull-request evidence;
   - ancestry;
   - contract fixes;
   - the API reads log;
   - copy digests.
3. Lanes:
   - per pipeline and OS, with baseline count, source run, ran-only-in
     and the differences between pull-request and `main` runs;
   - lane source runs;
   - counts per run of the set, with commit, not-reported reason and
     the contract bug;
   - one-OS identities;
   - per-leg counts.
4. Jobs and checks per pipeline:
   - jobs with OS, per-run CPU count and Rust-cache state;
   - step attributions, with the tasks each step ran as dependencies
     marked, and jobs not run;
   - checks from other runs;
   - baseline checks by key text.
5. The scheduled workflow `runtime-pin-guard.yml`.
6. Figures per pipeline and stratum, and the critical path under the
   macOS 3-CPU heading.
7. The `macOS on <n> CPUs` sections.

Tables are Markdown pipe tables. Any cell text containing `|` or a line
break is shown through the shared `escaped_field`, the D9 field
encoding, so every row stays on one line.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "test_assembly"` passes.
- [x] `mise run build-system:check` and `mise run` exit 0. Every
      dependency of `default` but `docs:audit:check` passed with Phase 8;
      that one fails only on the unrelated parse5 advisory
      GHSA-wp8c-jm64-5g84 in `docs-site`.

#### Manual Verification

- [x] A rendered index from the test inputs reads well in a Markdown
      preview. Its headings match the work item's terms: baseline
      `main` run, check source run, lane source run, stratum, release-lock
      wait.

---

## Phase 8: The task, the committed fixture, fences and the README

### Overview

This phase wires `measure:baseline-inventory`, commits the regeneration
fixture and its digest table, extends the fences, and documents the
task.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

- **Regeneration.** Run with:
  - `--copies tests/unit/tasks/fixtures/baseline-inventory/copies`;
  - `--choices …/choices.json`;
  - `--output tmp_path`.

  `live_ancestry` is monkeypatched to a fake `CommitAncestry` that
  reports every commit absent, so the result does not depend on the
  checkout. Then:
  - both files equal `…/expected/` byte for byte;
  - stderr is `API requests: 0\n`;
  - the monkeypatched `live_transport` records no request.

  This runs in `test:unit:tasks`, which `default` reaches.
- **The shared module.** `read_inventory` of the written JSON equals
  the assembled inventory. When `meta/measurements/PP-1014-baseline-inventory.json`
  exists, `read_inventory` reads it, so a JSON format bump fails in the
  same change unless the committed inventory is regenerated.
- **The format-digest table.** `format-digests.toml` has an
  `[inventory]` and an `[index]` table, each mapping a version to a
  `sha256:` digest:
  - the `[inventory]` entry for `INVENTORY_FORMAT_VERSION` is the digest
    of `BaselineInventory.model_json_schema()`, dumped with sorted keys.
    So a change to the JSON's shape fails the test until the version is
    bumped, while a change to what the fixture's JSON contains does not
    make the committed inventory unreadable;
  - the `[index]` entry for `INDEX_FORMAT_VERSION` is the expected
    index's digest, so any change to the index needs an index version.

  Beside it, the test pins both versions to literals, so editing an
  entry in place, instead of bumping the version, also shows up as a
  test change.
- **The committed copies.** They are byte-equal to what
  `saved_runs.py`'s `inventory_fixture_runs()` saves, so they stay
  reproducible.
- **`--check`.** With the expected files as `--output`, it exits 0 and
  leaves both files' bytes unchanged. In a `tmp_path` copy of
  `expected/`:
  - one changed byte in the JSON, and separately in the index, each
    exit 1 with `StaleBaselineInventoryError` naming that file, and
    neither file is rewritten;
  - a missing index exits 1 with the same error.
- **Ancestry against present commits.** `live_ancestry` is
  monkeypatched to one over a temporary git repository in which
  the marker commit and a run's commit exist.
  - A recorded `contained: false` that git contradicts fails, with exit
    1 and `AncestryContradictionError`.
  - The same choices with the run's commit absent succeed, using the
    recorded value.
- **One case per refusal a copy can produce.** Each is built with
  `saved_runs.py` in `tmp_path` and fails with exit 1 and its named
  error:
  - a lane source leg whose runner's summary disagrees with its per-test
    lines (`LaneIdentitiesNotReportedError`);
  - a lane source leg whose runner printed no summary
    (`LaneCountMismatchError`);
  - a run in the set that does not qualify (`UnqualifiedRunInSetError`);
  - a pull-request run in the set with no evidence
    (`IncompleteRecordedChoicesError`).

  Once D23 has refused a leg with repeated identities, duplicate
  references and references that do not sum to the baseline counts
  cannot come from a record. The shared model's validator refuses them,
  and Phase 1 tests it.
- **The fixture's derived facts**, asserted as literal values from the
  scenario below:
  - the baseline `main` run is M1/2, and the check source runs are M1/2
    and P2/1;
  - M2's lane is sourced from M2/1, and the pull-request-only lane from
    P2/1;
  - `check-cli`'s step attributions and check keys, including
    `ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree`, and no
    key for `mise run test:unit` or `mise run cli:check`;
  - `deps:install:python` keyed, and shown as run as a dependency;
  - the arm leg's CPU count and Rust-cache state in each run;
  - `approve-release` and `release` not run, with their exact `NotRun`;
  - R/1's skipped step not run, with its `if:`;
  - each copy digest equal to `copy_digest` of its directory.
- **Hand-computed figures.** The fixture index holds the hand-computed
  figures, asserted line by line in the test:
  - both `test:unit:frontend` legs' execution spreads under the ubuntu
    stratum heading, the arm leg's across runs on 2 and 4 CPUs;
  - one task spread with an even run count;
  - one macOS 3-CPU critical-path spread;
  - runner queue and release-lock wait;
  - one wall spread;
  - the 5-CPU section's run.
- **Invoke's `Parser`.** It accepts `--copies`, `--choices`, `--output`
  and `--check`.

**The fixture scenario**

`saved_runs.inventory_fixture_runs()` builds the committed fixture,
`tests/unit/tasks/fixtures/baseline-inventory/`. It holds:

- **`main` runs in the set**:
  - M1/2, a retry, which is the baseline;
  - M2/1, which supplies a lane M1/2 did not run;
  - M3/1, the latest, whose harness failed.
- **Pull-request runs in the set**:
  - P1/1;
  - P2/1, later than M2 and also running M2's lane;
  - both run a pull-request-only lane.
- **Runs left out**:
  - L1/1, a `main` run whose macOS job ran on 5 CPUs;
  - L2/1, whose window rule is broken.
- **The scheduled run**: R/1, a `runtime-pin-guard.yml` run on
  `schedule`, with one step skipped by its `if:`.

**Jobs**

- `test-unit` on ubuntu and macOS, with `test:unit:tasks` (pytest),
  from `runner-reports/pytest-verbose.txt`. The macOS leg has one extra
  test.
- `test-e2e-docker` on ubuntu only, with `test:e2e:visualiser:docker`,
  from `playwright-list.txt`.
- An ubuntu matrix of `ubuntu-latest` and `ubuntu-24.04-arm` legs, both
  running `test:unit:frontend`, from `vitest-verbose.txt`.
- `smoke-runtime` with a `macos-15-intel` leg.
- `check-measure-harness` on ubuntu and macOS, push-only, single check.
- `prerelease` in the `accelerator-release` concurrency group, with its
  holder lookups saved, so the release-lock wait is not zero.
- `CI passed`.
- A `check-cli` job whose steps are:
  - `uses:` only;
  - `mise run cli:check`, whose log holds only its leaves'
    prefixed lines;
  - `mise run test:unit`, whose log holds only test leaves' lines;
  - `mise run deny:check && cargo tree`.
- A dependency-only `deps:install:python` task line in a step's log.

**Other conditions the fixture holds**

- One non-source run whose lane identities are
  `PER_TEST_LINES_NOT_RECOGNISED`, and another whose runner printed no
  summary (`NO_RUNNER_SUMMARY`), each with a contract bug in the
  choices. A run of the set always qualifies, so its lane count is
  reported (`lanes.py`). These are the not-reported values the index
  shows beside a lane's count in a run.
- One task with no `Finished in` line.
- `approve-release` and `release` in `main.yml`, never run.
- Recorded choices with every kind of fact, including a failed API read
  and a `main` run recorded without PP-1033's merge.

**The expected files**

They are generated by running the task on the fixture with `--output`
pointing at `expected/`. They are inspected by hand against the
scenario, then committed. Their digest is entered in
`format-digests.toml`.

**Fences**

- `tests/unit/tasks/test_mise.py`: add `"measure:baseline-inventory"`
  to the non-vacuity set.
- `tests/unit/tasks/test_workflows.py`: add
  `measure.baseline_inventory.body` to `CI_TIMING_TASK_BODIES`.
- `tests/unit/tasks/test_measure.py`, `TestMeasureNamespaceDocs`: a new
  `test_baseline_inventory_is_documented` asserts that `_measure_prose()`
  holds:
  - `measure:baseline-inventory`;
  - `PP-1014-baseline-inventory-choices.json`;
  - `--check`;
  - `runs offline`;
  - `API requests: 0`;
  - `after a change to \`tasks/shared/ci_timing/\``.

#### 2. Code (green)

**File**: `tasks/measure.py`

```python
@task(
    name="baseline-inventory",
    help={
        "copies": (
            "The saved copies root to read, read-only "
            "(default .accelerator-measure/ci/)."
        ),
        "choices": (
            "The operator's recorded choices (default "
            "meta/measurements/PP-1014-baseline-inventory-choices.json)."
        ),
        "output": (
            "The directory holding both inventory files "
            "(default meta/measurements/)."
        ),
        "check": (
            "Write nothing; fail if the files in --output differ from "
            "what would be written."
        ),
    },
)
def baseline_inventory(
    context: Context,
    copies: str | None = None,
    choices: str | None = None,
    output: str | None = None,
    check: bool = False,
) -> None:
    """Regenerate the PP-1014 baseline inventory from saved copies."""
    del context
    with counted_refusals() as transport:
        files = inventory_files(
            _inventory_sources(copies, choices),
            transport,
            baseline_inventory_wiring.live_ancestry(REPO_ROOT),
        )
        directory = (
            Path(output) if output else REPO_ROOT / MEASUREMENTS_RELATIVE
        )
        if check:
            check_inventory_files(files, directory)
        else:
            write_inventory_files(files, directory)
```

`_inventory_sources` builds `InventorySources` from the flags' defaults,
with `signatures=_signatures(None)`. It always builds
`CopySource(..., writable=False)`, and does not reuse `_copy_source`,
which makes the default root writable. A test runs the task with the
default `--copies` and asserts the source is read-only.

**File**: `tasks/shared/baseline_inventory/regeneration.py`

- `InventorySources(copies: CopySource, choices: Path, signatures: Signatures)`.
- `inventory_files(sources, transport, ancestry) -> InventoryFiles`. It:
  1. reads the choices;
  2. reads each named run with `record_for(..., offline=True,
     signatures=…)` from the read-only source, and its workflow text
     with `RunCopy.open(...).workflow_text`;
  3. computes the copy digests;
  4. confirms the ancestry;
  5. assembles, and renders both files' text.
- `write_inventory_files(files, directory)` writes the JSON through
  `write_inventory` and the index through `atomic_write_text`, and
  prints `Wrote <path>` for each.
- `check_inventory_files(files, directory)` compares both, writes
  nothing, and raises `StaleBaselineInventoryError` naming the first
  file that differs or is missing. It prints `Checked <path>` for
  each.

**File**: `mise.toml`

```toml
# Deliberately NOT in the aggregate `check`, the bare `default` task, or any
# workflow: an operator-run regeneration of the baseline inventory from the
# operator's saved copies, offline.
# See tasks/README.md#the-measure-namespace.
[tasks."measure:baseline-inventory"]
description = "Regenerate the PP-1014 baseline inventory from saved CI run copies and recorded choices (offline)"
depends = ["deps:install:python"]
run = "invoke measure.baseline-inventory"
```

**File**: `tasks/README.md`

Add a `##### Baseline inventory` subsection at the end of `#### CI timing`.
It gives:

- the command;
- its inputs: the copies root, the recorded choices file and its format
  version, and git for ancestry;
- that it runs offline and reports `API requests: 0`;
- `--check`;
- the regeneration fixture, and how to refresh it: rerun the task with
  `--output` set to the fixture's `expected/`. A change to the JSON's
  shape bumps `INVENTORY_FORMAT_VERSION`, and so also the index, whose
  header prints it. A change to the index alone bumps
  `INDEX_FORMAT_VERSION`. Each bump adds its `format-digests.toml`
  entry;
- that after a change to `tasks/shared/ci_timing/`, whoever holds the
  copies (the operator, or PP-1029) reruns it with `--check` to confirm
  the committed inventory still regenerates.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_inventory or test_mise or test_workflows or MeasureNamespaceDocs"`
      passes.
- [x] `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
      exits 0, and prints `API requests: 0`.
- [x] `mise run check` exits 0.
- [x] `mise run` exits 0, verified after the merge of `main` that
      brought PP-1053's fix for the parse5 advisory
      GHSA-wp8c-jm64-5g84.
- [x] `jj diff --name-only` against `main` shows only these, and
      nothing is under `meta/measurements/` (restated under D65 to the
      decided scope):
  - `tasks/measure.py`;
  - `tasks/shared/baseline_inventory/`;
  - `tasks/shared/ci_timing/baseline_inventory.py`;
  - `tasks/shared/ci_timing/comparison.py`;
  - `tasks/shared/ci_timing/errors.py`;
  - `tasks/shared/ci_timing/reading.py` and `workflow.py` (Phase 4's
    public rules);
  - `mise.toml`;
  - `tasks/README.md`;
  - `tasks/shared/build_measurement/history.py`, changed under D17;
  - tests and fixtures under `tests/unit/tasks/`;
  - this plan, its research and review, the work item and its review;
  - the related work items edited while planning and validating
    (PP-1014, PP-1018, PP-1020, PP-1022, PP-1024, PP-1027, PP-1031,
    PP-1034 and PP-1049) and PP-1027's review;
  - `.accelerator/state/integrations/linear/last-sync.json`, from
    syncing those work items.

#### Manual Verification

- [x] With the network off, for example in airplane mode, the fixture
      regeneration command above still succeeds.
- [x] Open `expected/PP-1014-baseline-inventory.md` and walk the
      work item's acceptance criteria against it. Each fixture
      condition listed in the scenario is visible where the criterion
      says.
- [x] `uv run invoke --help measure.baseline-inventory` lists the four flags.

---

## Testing Strategy

### Unit tests

- **Shared module.** Text-form round trips over adversarial identities,
  literal pins, the subprocess argv round trip, strict parsing, step
  attribution and check keys, the model's invariants, and the example
  golden.
- **Comparison.** The golden captured first, and `set_figures` parity
  with the baseline arm.
- **Generator parts.** Each part is tested on records or saved runs:
  choices, digests, ancestry (with real git and jj repositories),
  workflow jobs, checks, derived runs, tests and lanes, D23 refusals,
  figures, assembly and the index.

### Integration and task tests

- Regeneration of the committed fixture through the real offline read
  path, byte for byte, reporting `API requests: 0`.
- The format-digest table.
- `--check` staleness.
- Ancestry contradiction and absence.
- One fixture case per refusal a copy can produce, and literal
  assertions of the fixture's derived facts.

### Manual testing steps

1. Run the fixture regeneration with the network disabled.
2. Pass a reference text form from the fixture JSON to the parser on a
   shell command line, single-quoted, and see the same leaf, OS and
   identity come back.
3. Edit one byte of a fixture copy in a scratch clone, and see `--check`
   fail. The copy digest in the index also changes.

## Performance Considerations

The real inventory holds about 20,000 identities per OS. Building the
references is linear, and the text forms are computed once. Records are
built once per run. Rebuilding them from copies dominates the runtime,
as it does for `compare-ci`.

## Migration Notes

None. Apart from two private rules made public unchanged (Phase 4) and
the comparison refactor (Phase 2), there are new files only. PP-1049
must import from `tasks.shared.ci_timing.baseline_inventory`, derive
later runs' keys with `check_keys_of` and their lane references and
counts with `lane_references_of`, and drop its draft key of job,
OS and task in favour of `CheckKey` (OS plus task or command).

## References

- Work item: `meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`
- Codebase research: `meta/research/codebase/2026-12-21-PP-1051-baseline-inventory-model-and-generator.md`
- PP-1020 plan, Decision Log (D12, D25–D33, D55, D59, D81, D93, D94,
  D99): `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`
- Consumers: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`,
  `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Patterns:
  - `tasks/shared/ci_timing/record.py:329-347` (versioned document);
  - `tasks/shared/build_measurement/history.py` (git adapter);
  - `tests/unit/tasks/shared/ci_timing/doubles.py:280-408` (copies
    through `fetch_run_copy`).

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Percent-encode reference and check key fields against Unicode 3.2

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - JSON-quote each field
  - escape against the interpreter's own Unicode database
- **Why**: one line with no whitespace survives a shell argument and a
  Markdown cell, and a frozen database keeps the form stable across
  Python upgrades.
- **Cost**: names read as `%20` and `%0A` in the text form.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `_FROZEN_UNICODE = unicodedata.ucd_3_2_0`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheReferenceTextForm::test_a_character_unassigned_in_unicode_3_2_is_escaped`

### D2: Accept only the canonical encoding when parsing a text form

- **Decided in**: plan
- **Status**: active
- **Alternatives**: decode any well-formed escape, as URL decoders do
- **Why**: exactly one text form per reference or key, so text forms can
  be compared as strings.
- **Cost**: hand-written text with a lowercase or needless escape is
  refused.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `if escaped_field(text) != field:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheReferenceTextForm::test_text_out_of_the_canonical_form_is_refused`

### D3: Key a check by OS and either its mise task or its step command

- **Decided in**: plan
- **Status**: active
- **Alternatives**: key by job, OS and task
- **Why**: a check moved to another job is still the same check.
- **Cost**: two jobs on one OS running one task share a key.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `_TASK_KEY = "task"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheCheckKeyTextForm::test_a_task_key_names_the_os_and_the_task`

### D4: A test task is `test` or a task under `test:`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: any task whose name starts with `test`
- **Why**: test tasks are covered through lanes, and `testing:x` or
  `tests` are not test tasks.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `return task == "test" or task.startswith("test:")`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestCheckKeysOfAJob::test_only_test_tasks_are_never_keyed`

### D5: Attribute a step to the tasks its log holds, and key its command when it does anything else

- **Decided in**: plan
- **Status**: active
- **Alternatives**: attribute a step to the tasks its `mise run` names
- **Why**: aggregates print no task lines, so only the log says which
  leaves ran; a command doing more than run tasks would otherwise go
  unchecked.
- **Cost**: a `mise run` step whose log recorded no task is keyed by
  its command.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py`:
  - `lexer = shlex.shlex(line, posix=True, punctuation_chars=True)`
  - `keyed = reading.does_more_than_run_tasks or not ran`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestStepAttributions::test_a_step_is_attributed_to_the_tasks_its_log_holds`

### D6: A lane's references are the union of its legs' identities

- **Decided in**: plan
- **Status**: active
- **Alternatives**: one lane per job
- **Why**: several jobs on one OS running one leaf are one lane, and
  counting each leg would double-count.
- **Cost**: per-leg differences need separate reporting.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `lanes[lane] = _joined(lane, lanes.get(lane), leg)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestLaneReferencesOfARun::test_legs_of_one_leaf_on_one_os_are_one_lane_of_their_union`

### D7: Enforce the inventory's invariants in its model

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check them in the generator only
- **Why**: a document that breaks an invariant can be neither built nor
  read, by the generator or by PP-1049.
- **Cost**: invariant errors escape pydantic unwrapped, beside the
  `UnreadableBaselineInventoryError` parse errors.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def holds_its_invariants(self) -> Self:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants`

### D8: Check the runs an inventory names before its sums

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: check the sums first
- **Why**: a reference or lane naming an unlisted run also breaks its
  lane's source; naming the unlisted run is the clearer refusal.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `_refuse_unknown_runs(self)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants::test_a_run_missing_from_the_runs_is_refused`

### D9: Refuse a lane whose job's OS is not reported

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pass the lane over
- **Why**: a lane is keyed by its job's OS; the plan names
  `UnreadableRunnerOsError` only for `check_keys_of`, but
  `lane_references_of` meets the same gap.
- **Cost**: one more refusal from `lane_references_of`.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `lane = LaneKey(leaf=leg.leaf, os=_runner_os(job))`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestLaneReferencesOfARun::test_a_job_with_lanes_that_ran_with_no_os_is_refused`

### D10: Read `mise run` names as the first word of each `:::` group

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read every word before `--` as a task name
- **Why**: mise passes the words after a task's name to that task, so
  only the first word of each group names a task; leading flags are
  mise's own.
- **Cost**: a mise flag that takes a separate value would be read as a
  task name.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `elif expecting_a_name and not argument.startswith("-"):`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestStepAttributions::test_names_separated_by_three_colons_are_each_named`

### D11: A step ran unless the record says it did not run

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a step ran when its execution time is reported
- **Why**: `STEP_DID_NOT_RUN` is the record's own statement.
- **Cost**: none today; both readings agree.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `or step.execution_seconds == _STEP_DID_NOT_RUN`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestStepAttributions::test_a_step_with_no_command_or_no_run_is_attributed_nothing`

### D12: Order OSes by their declaration in `OperatingSystem`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: order by OS name
- **Why**: the plan orders `oses` and `references` by declaration; using
  the same order for lanes keeps one rule.
- **Cost**: ubuntu sorts before macos.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `return (lane.leaf, _OS_ORDER[lane.os])`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestLaneReferencesOfARun::test_lanes_are_ordered_by_leaf_then_os_declaration`

### D13: Attach each left-out entry's arm by its run after gathering

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep passing the arm through every gathering helper
- **Why**: a single set has no arm; each run belongs to exactly one arm,
  so the arm is recoverable afterwards and the order of entries is kept.
- **Cost**: one lookup per left-out entry in `compare_arms`.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  `def _attached_to_arms(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py::TestRecordLevelGolden::test_the_comparison_document_is_unchanged`

### D14: A set's figures admit every run, qualifying or not

- **Decided in**: plan
- **Status**: active
- **Alternatives**: honour a qualifying-only filter as `compare_arms` does
- **Why**: the inventory's runs are chosen by the operator; whether a run
  qualifies is reported elsewhere, not used to drop its figures.
- **Cost**: a set's caller must choose its runs itself.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  `runs = gathering.compared_runs(records, qualifying_only=False)`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_set_figures.py::test_every_run_is_admitted_whether_or_not_it_qualifies`

### D15: Rename `_Comparing` to `_Gathering`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the name `_Comparing`
- **Why**: it now gathers one set's figures and left-out entries, and no
  longer knows of arms; `set_figures` compares nothing.
- **Cost**: none; the class is private.
- **Enforced at**: `tasks/shared/ci_timing/comparison.py` —
  `class _Gathering:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_set_figures.py::TestTheSameFiguresAsABaselineArm::test_every_left_out_entry_equals_the_baseline_arms`

### D16: Give the golden baseline a sixth, non-qualifying run and judge a repetition figure in ubuntu

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: five runs per arm, one of them non-qualifying, and
  `job:Check cli` under test in ubuntu
- **Why**: with five qualifying runs per arm the figure under test keeps
  five values, so the golden pins `_judge` and the verdict rather than
  `too few runs`; a repetition figure under test frees the ubuntu jobs to
  vary, so one run admits no non-repetition lane job and `lane_count`'s
  empty-sample branch is reached.
- **Cost**: the golden records hold eleven runs, not ten.
- **Enforced at**:
  `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py` —
  - `_Variation(qualifying=False),`
  - `"job:golden / ubuntu",`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py::TestRecordLevelGolden::test_the_comparison_report_is_unchanged`

### D17: Answer ancestry through the shared `JjHistory` and `GitHistory`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `GitAncestry` and `JjAncestry` adapters in
  `baseline_inventory/ancestry_adapters.py`, with runners returning the
  exit status, as the plan's D18 chose
- **Why**: PP-1049 needs the same two questions of the same checkout;
  one read-only adapter per VCS, through `checked_run`, keeps the two
  items from drifting. Both answers come from exit 0 by whether stdout is
  empty, using only `log` and `rev-list`, which the adapters already
  issue.
- **Cost**: an absent commit cannot be told apart by exit status, so
  `has_commit` must be asked before `is_ancestor`, which fails on an
  absent commit.
- **Enforced at**: `tasks/shared/build_measurement/history.py`:
  - `return bool(self._commits_in(f"{ancestor} & ::{descendant}"))`
  - `"rev-list", "-n", "1", ancestor, f"^{descendant}"`
- **Pinned by**:
  `tests/unit/tasks/shared/build_measurement/test_history.py::test_a_merges_second_parent_is_its_ancestor_and_a_sibling_is_not`

### D18: Turn a history failure into `UnreadableAncestryError` in the wiring

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let `HistoryError` escape the generator
- **Why**: the task's refusals are `CiTimingRefusedError`s that
  `counted_refusals` maps to exit 1; `HistoryError` is a
  `measure:build` refusal, and the shared adapters stay free of either
  item's errors.
- **Cost**: a wrapper around the history in `wiring`.
- **Enforced at**: `tasks/shared/baseline_inventory/wiring.py` —
  `except HistoryError as error:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_wiring.py::test_a_failing_history_command_is_refused_naming_it`

### D19: Cross-check the recorded choices in their model

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: cross-check only in `read_choices`, as the plan
  worded it
- **Why**: recorded choices that name an unaccounted run, leave a run in
  the set without ancestry or name an unknown marker can then be neither
  built nor read, as D7 does for the inventory.
- **Cost**: `IncompleteRecordedChoicesError` escapes pydantic unwrapped,
  beside the `UnreadableRecordedChoicesError` parse errors.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `def accounts_for_every_run(self) -> Self:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnIncompleteDocument`

### D20: A recorded commit is a full SHA

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any revision git or jj resolves
- **Why**: no symbolic revision such as `main` reaches git or jj, so the
  check cannot change meaning as branches move.
- **Cost**: the operator copies full SHAs.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `str, StringConstraints(pattern=f"^{COMMIT_SHA_PATTERN}$")`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnUnreadableDocument::test_a_symbolic_revision_for_a_commit_is_refused`

### D21: Digest a copy over its files in sorted POSIX path order, without `record.json`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: digest the manifest only; order by `Path`
- **Why**: the digest changes with any byte, name or file the read path
  could see, and not with the record the tool writes beside the copy;
  string order is the same on every platform.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/copy_digest.py` —
  `_RECORD_READ_FROM_THE_COPY = "record.json"`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_copy_digest.py::test_the_digest_is_taken_in_sorted_posix_path_order`

### D22: Trust a recorded ancestry when either commit is absent

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse when a commit is absent
- **Why**: a pull-request merge commit is often gone from the checkout;
  the index shows only the recorded value, so output never depends on
  which commits are present.
- **Cost**: an absent commit's recorded value goes unchecked.
- **Enforced at**: `tasks/shared/baseline_inventory/ancestry.py` —
  `if not (lookup.has_commit(commit) and lookup.has_commit(marker.commit)):`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_ancestry.py::test_an_absent_commit_leaves_the_recorded_value_unchecked`

### D23: Answer holder lookups for every saved job that ran

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: answer them only for jobs the caller marks as in a
  concurrency group
- **Why**: the fetch asks only for the lookups of jobs its workflow puts
  in a group, and unasked answers are never requested, so a saved run
  needs no second statement of its workflow's groups.
- **Cost**: a job in a group with no holders is saved with an empty
  runs page, which is what GitHub would answer.
- **Enforced at**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`
  — `for endpoint, lookup in _holder_lookups(run, job).items()`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_saved_runs.py::test_a_release_lock_wait_is_read_from_the_holder_lookups`

### D24: Read a never-run job's OS from `runs-on:` only when it is asked for

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read every job's OS while reading the workflow
- **Why**: `test-e2e`'s conditional `runs-on:` cannot be read, but that
  job always runs, so reading the workflow must not refuse it.
- **Cost**: an unreadable `runs-on:` surfaces only when its job goes
  unrun.
- **Enforced at**: `tasks/shared/baseline_inventory/workflow_jobs.py` —
  `def os_of(self, instance: str) -> OperatingSystem:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py::test_an_instances_os_is_read_from_its_runs_on`

### D25: Refuse any `runs-on:` expression other than `${{ matrix.os }}`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: evaluate GitHub expressions; guess ubuntu
- **Why**: a named error is the honest answer to an OS the file cannot
  state; a guess would key a never-run job's checks on the wrong OS.
- **Cost**: a conditional `runs-on:` on a job that can go unrun must be
  rewritten before the inventory can be generated.
- **Enforced at**: `tasks/shared/baseline_inventory/workflow_jobs.py` —
  `if _MATRIX_OS.match(self.runs_on) and "os" in combination:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py::test_a_runs_on_naming_no_os_is_refused_naming_the_job`

### D26: Give a job that did not run the first reason that holds, in the plan's order

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report the job's `if:` alone
- **Why**: a needed job's failure, an approval or a cancellation says
  more than the condition; a status function in `if:` makes the needed
  job's outcome irrelevant.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/jobs_not_run.py` —
  `if unmet and not _STATUS_FUNCTION.search(spec.condition or ""):`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_checks.py::test_a_job_whose_if_holds_always_did_not_meet_its_condition`

### D27: List a job that did not run once per matrix instance, matched through its bare listing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one `NotRun` per workflow job, named by its bare
  display name
- **Why**: a check key carries the OS, which only an instance has; GitHub
  lists a matrix job skipped at job level once, under its bare name, and
  that listing speaks for every instance.
- **Cost**: a skipped matrix job is listed as many times as it has
  instances.
- **Enforced at**: `tasks/shared/baseline_inventory/jobs_not_run.py` —
  `bare_names = sorted(spec.listed_names - set(spec.instance_names))`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_checks.py::test_a_matrix_job_listed_once_under_its_bare_name_was_skipped`

### D28: A check ran in a pipeline when any run of it in the set ran it, and is not run there only otherwise

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - judge "not run" by the check source run alone
  - list a not-run entry beside a pipeline that also ran the check
- **Why**: the work item marks as not run a check held only by a job no
  run ran; a check another run ran is listed with those runs instead, so
  a check's pipelines and its not-run pipelines never overlap.
- **Cost**: a not-run job that shares a key with a job that ran is not
  named among the check's jobs.
- **Enforced at**: `tasks/shared/baseline_inventory/checks.py` —
  `if holding.not_run is None or holding.venue not in ran`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_checks.py::test_a_check_one_pipeline_ran_is_not_run_in_the_other_only`
  - `tests/unit/tasks/shared/baseline_inventory/test_checks.py::test_a_check_only_another_run_ran_is_listed_in_its_pipeline`

### D29: Carry the runs of a check the check source run did not run in the pipeline's jobs, not in the check

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add a runs field to the shared `BaselineCheck`
- **Why**: the shared model is PP-1049's contract and names no runs; which
  run ran a check is an index fact, so `PipelineJobs` holds it beside the
  pipeline's job list.
- **Cost**: the JSON says only that the pipeline ran the check; the runs
  appear in the index.
- **Enforced at**: `tasks/shared/baseline_inventory/job_listings.py` —
  `class OtherRunCheck:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_job_listings.py::test_a_check_only_another_run_ran_is_listed_with_that_run`

### D30: List steps that did not execute as not run only for the scheduled workflow

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list them for both pipelines too
- **Why**: the pipelines' skipped steps are OS guards such as `runner.os
  == 'Linux'`, whose checks belong to the other OS's job that ran them.
- **Cost**: a pipeline step skipped for another reason is not listed.
- **Enforced at**: `tasks/shared/baseline_inventory/checks.py` —
  `yield from _unrun_steps(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_checks.py::TestTheScheduledWorkflow::test_a_step_it_did_not_execute_is_not_run_with_its_if`

### D31: Key a step that did not execute on the OS its workflow job names

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the OS of the job's record
- **Why**: one rule, `os_of`, gives the OS of every check that did not
  run; the record's OS of a job that ran is already refused by
  `check_keys_of` when it is not reported.
- **Cost**: a job whose `runs-on:` is an expression other than
  `${{ matrix.os }}` cannot have a step that did not execute.
- **Enforced at**: `tasks/shared/baseline_inventory/checks.py` —
  `os = unrun.spec.os_of(unrun.job.name)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_checks.py::TestTheScheduledWorkflow::test_a_step_it_did_not_execute_is_not_run_with_its_if`

### D32: Extract `job_instances(key, job)` and `WorkflowStep.command` from the workflow model

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `job_instances(job)` as the plan named it; repeat the
  command rule in the generator
- **Why**: a job's display name falls back to its key, so the key is
  needed; a never-run step's command must be the one a record's step
  carries, so both read one property.
- **Cost**: none; `WorkflowJob.from_yaml` and `mapped` behave as before.
- **Enforced at**: `tasks/shared/ci_timing/workflow.py`:
  - `def job_instances(`
  - `def command(self) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_each_instance_of_a_job_is_named_with_its_combination`
  - `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py::test_each_step_is_read_with_its_name_condition_and_command`

### D33: List the scheduled workflow's jobs in their own `ScheduledWorkflowJobs`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `PipelineJobs` keyed by the workflow's file
- **Why**: the scheduled workflow has one run, no check source, and steps
  as well as jobs not run; a pipeline's checks from other runs mean
  nothing there.
- **Cost**: Phase 7 renders two shapes of job list.
- **Enforced at**: `tasks/shared/baseline_inventory/job_listings.py` —
  `def scheduled_workflow_jobs(sources: CheckSources) -> ScheduledWorkflowJobs:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_job_listings.py::TestTheScheduledWorkflow::test_every_job_and_step_it_did_not_execute_is_listed_not_run`

### D34: Give a listed job's figures for each run of its pipeline that ran a job of its name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the check source run's figures alone
- **Why**: the work item lists each job's CPU count and Rust-cache state
  per run; a job is the same job across runs by its name.
- **Cost**: the runs are in check-source-then-given order; Phase 7 orders
  them for the index.
- **Enforced at**: `tasks/shared/baseline_inventory/job_listings.py` —
  `if ran.name == job.name and ran.ran`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_job_listings.py::test_a_job_two_runs_ran_has_exactly_each_runs_cpus_and_cache`

### D35: Save a run with a job awaiting approval as a waiting run with per-job logs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: build such records with the `doubles.py` builders
- **Why**: fixtures go through the real fetch and offline read path, and
  GitHub serves no logs archive for a run still waiting.
- **Cost**: none.
- **Enforced at**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`
  — `status="waiting" if run.awaiting_approval else "completed",`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_saved_runs.py::test_a_job_awaiting_approval_is_read_as_awaiting_it`

### D36: The `main` check source run is the baseline `main` run

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the latest `main` attempt, whatever its harness did
- **Why**: the baseline is the run whose harness succeeded; keying the
  pipeline's checks on another run would describe a different commit.
- **Cost**: a later `main` run's extra checks appear only as checks from
  other runs.
- **Enforced at**: `tasks/shared/baseline_inventory/derived_runs.py` —
  `Pipeline.MAIN: baseline_main,`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_derived_runs.py::TestTheBaselineAndCheckSourceRuns::test_the_baseline_is_the_latest_main_attempt_whose_harness_succeeded`

### D37: A run is the baseline only when it lists a harness job and every instance succeeded

- **Decided in**: plan
- **Status**: active
- **Alternatives**: any `main` run with no failed harness job
- **Why**: a run that lists no harness job has not shown the harness
  passes at its commit.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/derived_runs.py` —
  `return bool(harness) and all(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_derived_runs.py::TestTheBaselineAndCheckSourceRuns::test_a_main_run_listing_no_harness_job_is_no_baseline`

### D38: Source a lane from the baseline, else the latest `main` run of it, else the latest pull-request run of it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the latest run of the lane in either pipeline
- **Why**: `main` runs are what the baseline describes; a pull-request
  run supplies only the lanes no `main` run ran.
- **Cost**: a lane's source can be older than a pull-request run that
  also ran it.
- **Enforced at**: `tasks/shared/baseline_inventory/derived_runs.py` —
  `for run in (*pull_requests, *main_runs, baseline_main):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_derived_runs.py::TestLaneSourceRuns::test_a_lane_only_older_main_runs_ran_comes_from_the_latest_of_them`
  - `tests/unit/tasks/shared/baseline_inventory/test_derived_runs.py::TestLaneSourceRuns::test_a_pull_request_only_lane_comes_from_the_latest_run_of_it`

### D39: Make the shared lane order public as `lane_order`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: repeat the `(leaf, OS declaration)` order in the
  generator
- **Why**: lanes merged from several runs must sort as
  `lane_references_of` sorts one run's lanes; one rule keeps the JSON
  and the index in the same order.
- **Cost**: one more public name in PP-1049's contract module.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def lane_order(lane: LaneKey) -> tuple[str, int]:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestTheLanesEachPipelineRuns::test_a_lane_only_some_runs_of_a_pipeline_ran_names_them`

### D40: List one-OS identities only for leaves run on more than one OS

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list every test of a single-OS leaf, such as
  `test:e2e:visualiser:docker`
- **Why**: a one-OS identity is a difference between a leaf's OSes; a leaf
  run on one OS has no such difference, and listing all its tests would
  bury the real ones.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/tests_and_lanes.py` —
  `if len(entry.oses) == 1 and len(oses_of_leaf[entry.leaf]) > 1:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestTheIdentitiesOfSomeLegsOrOses::test_identities_found_on_one_os_are_listed_per_leaf`

### D41: A leg's identity count is its distinct identities

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the number of identities as the runner listed them
- **Why**: references are distinct, so a repeat shows as an identity
  count below the leg's count, beside the runner's count.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/tests_and_lanes.py` —
  `return Reported(value=len(set(leg.identities.value)))`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestLaneCountsByRun::test_a_legs_identity_count_is_its_distinct_tests`

### D42: Vouch for a lane's source legs wherever its references are read

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on callers to run `refuse_unvouched_lanes` first
- **Why**: `baseline_tests` and `baseline_lanes` would otherwise count a
  lane whose references are not reported as empty; each leg's count must
  equal its runner's count and its distinct identities.
- **Cost**: the source legs are checked once per derivation.
- **Enforced at**: `tasks/shared/baseline_inventory/tests_and_lanes.py` —
  `def _vouched_references(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestLanesARecordCannotVouchFor::test_the_baseline_of_a_lane_it_cannot_vouch_for_is_refused`
  - `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestLanesARecordCannotVouchFor::test_a_source_leg_whose_identities_repeat_is_refused`

### D43: Attach a contract bug to its lane in its run, not to a leg

- **Decided in**: plan
- **Status**: active
- **Alternatives**: attach it to each not-reported leg
- **Why**: the choices key a contract bug by `(run, lane)`; the index
  shows it beside each of that lane's legs in that run.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/tests_and_lanes.py` —
  `if (bug.run, bug.lane) == (run_id, lane)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py::TestLaneCountsByRun::test_a_leg_not_reported_shows_why_and_the_contract_bug_named`

### D44: Keep only job, task and crates figures in a stratum's section

- **Decided in**: plan
- **Status**: active
- **Alternatives**: show every spread `set_figures` gives, lanes and the
  critical path included
- **Why**: lanes are reported per lane and leg, and the critical path
  crosses OSes, so it has its own section read straight from the records;
  a stratum's spreads are its jobs' and tasks' alone.
- **Cost**: `set_figures` computes lane and critical-path spreads the
  inventory drops.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `_STRATUM_FIGURE_KINDS: Final = frozenset({"job", "task", "crates"})`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_a_stratum_holds_no_lane_or_critical_path_spread`
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_a_stratum_leaves_out_no_lane_or_critical_path_entry`

### D45: Name a job's queue as its execution figure names it, and leave a queue out with no figure

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - name queues by the job's own name
  - add a queue figure to the comparison's figures
- **Why**: each stratum's queue spreads must cover exactly the jobs its
  execution spreads cover, and the comparison names a repetition job by
  its figure; queue left-out entries sit in their own `queue_left_out`,
  so the figure is implied and the comparison's figures stay untouched.
- **Cost**: a queue left-out entry names its job, not a figure.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py`:
  - `repetition_figure(queued.name) or queued.name, []`
  - `figure=None,`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_each_strata_queue_covers_exactly_the_jobs_of_its_execution`
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestQueueLeftOut::test_a_queue_not_reported_is_left_out_with_its_reason`

### D46: Choose a pipeline's runs inside `pipeline_figures`, in attempt order

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: trust the caller to pass only the pipeline's runs
- **Why**: assembly holds the whole set; selecting by `Pipeline.of` and
  ordering by attempt time in one place keeps every pipeline's runs and
  paths in the order the inventory lists runs.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `its_runs = runs_of(pipeline, runs)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_a_pipelines_figures_are_over_its_own_runs_only`

### D47: Give a path to no gate or prerelease no wall, neither reported nor not

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse such a run; list its wall as not reported
- **Why**: the record holds no wall figure for a workflow-kind path, so
  there is no reason to show; `set_figures` already refuses a pipeline
  whose paths are of mixed kinds.
- **Cost**: a pipeline of such runs has no wall spread at all.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `case WorkflowCriticalPath():`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestTheCriticalPathSection::test_a_path_to_no_gate_or_prerelease_has_no_wall`

### D48: List all of a left-out run's macOS jobs in each section off 3 CPUs it falls in

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list only the jobs on the section's CPU count
- **Why**: the run's critical path and wall time cross all its jobs, so
  its macOS jobs are shown together, each with its recorded CPU count; a
  run with macOS jobs on two counts off 3 is in both sections.
- **Cost**: such a run is listed twice.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py`:
  - `return tuple(job for job in run.jobs if _MACOS_ON_3_CPUS.holds(job))`
  - `for cpus in _cpu_counts_off_three(jobs):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestTheSectionsOffThreeCpus::test_a_run_left_out_on_5_cpus_lists_its_macos_jobs_and_path`
  - `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestTheSectionsOffThreeCpus::test_one_section_is_given_per_cpu_count_in_attempt_order`

### D49: Show a figure as an integer, or rounded half-even to three places

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `float` formatting; round half-up
- **Why**: figures are exact `Fraction`s; one formatter, rounding as
  `round` does, keeps the index byte-stable across platforms.
- **Cost**: a value of at most half a thousandth shows as `0`.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `rounded = round(value, _FIGURE_DECIMAL_PLACES)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::test_a_figure_is_an_integer_or_rounded_half_even_to_three_places`

### D50: Leave an experiment gate out of the queue spreads

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: spread a gate's queue as any other job's
- **Why**: `set_figures` leaves gate jobs out of the execution spreads, and
  a stratum's queue spreads must cover exactly the jobs its execution
  spreads cover.
- **Cost**: a gate's queue time appears nowhere in the figures.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `if is_experiment_gate(job.name) or not stratum.holds(job):`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestTheQueue::test_an_experiment_gate_has_no_queue`

### D51: Read a stratum's left-out figure as text, with no case for an entry without one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - keep a `figure is None` case and reach it from a test
  - keep only entries whose figure is not lane or critical-path
- **Why**: `set_figures` admits every run, so each entry it leaves out
  names a figure; only `RUN_DOES_NOT_QUALIFY` entries lack one, and
  assembly cannot produce them. One predicate over text serves spreads
  and left-out entries alike.
- **Cost**: an entry with no figure would be dropped from a stratum's
  section, were `set_figures` ever to give one.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `def _is_stratum_figure(figure: str) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_a_stratum_leaves_out_no_lane_or_critical_path_entry`

### D52: Carry in the index what its sections show beyond the plan's fields

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's `InventoryIndex` fields alone, recomputing
  the rest while rendering
- **Why**: the index shows each run's attempt time, the scheduled
  workflow's jobs, the lanes only one pipeline runs and the identities
  found in only some legs; assembly holds the records, so it derives them
  and rendering only formats.
- **Cost**: `InventoryIndex` has four more fields: `attempt_times`,
  `scheduled_workflow`, `pipeline_only_lanes` and
  `identities_in_some_legs`.
- **Enforced at**: `tasks/shared/baseline_inventory/assembly.py` —
  `class InventoryIndex:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheAssembledInventory::test_identities_found_in_only_some_legs_name_those_legs`
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexShowsTheInventory::test_a_lane_one_pipeline_alone_runs_is_named`

### D53: Order every recorded list in the index by its own key, never as recorded

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the order of the recorded choices file
- **Why**: rendering permuted choices must give the same bytes; runs sort
  by run id then attempt as numbers, so `41/1` precedes `105/1`, and ties
  break on the next field each list has (commit, lane in `lane_order`, bug,
  request, marker).
- **Cost**: the index may list choices in another order than the file.
- **Enforced at**: `tasks/shared/baseline_inventory/index_document.py` —
  `def _attempt_order(run: AttemptId) -> tuple[int, int]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexIsByteStable::test_permuted_choices_and_records_give_the_same_bytes`
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexShowsTheRecordedChoices::test_the_contract_bugs_are_shown`

### D54: Fence code with a backtick run longer than any inside it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: single backticks always; escape backticks in the text
- **Why**: commands and API requests are shown as given, and a backtick
  inside them would end a single-backtick span early.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/index_document.py` —
  `` fence = "`" * (longest + 1) ``
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexShowsTheRecordedChoices::test_code_holding_backticks_is_fenced_by_a_longer_run`

### D55: Show what saved runs cannot hold by replacing fields of an assembled index

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: extend `saved_runs.py` to write rust-cache logs, pass
  labels and unreported paths
- **Why**: `index_document` renders any `AssembledInventory`; the saved-run
  builders cannot produce a rust-cache state, a pass label, an unreported
  path or leg count, a workflow run off 3 CPUs or a left-out entry naming
  no job, and only their rendering is in question.
- **Cost**: those tests assemble the scenario, then replace the facts they
  show.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/test_assembly.py` —
  `def _with_index(assembled: AssembledInventory, **changes) -> str:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexShowsTheJobs::test_a_jobs_rust_cache_shows_each_restore_and_the_save`

### D56: Build the fixture scenario in its own `inventory_fixture.py`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `inventory_fixture_runs()` in `saved_runs.py`, as the
  plan named it
- **Why**: `saved_runs.py` holds the generic builders that write a run as
  a fetch would; the committed scenario is one use of them, beside
  `check_runs.py` and `assembly_runs.py`, and it also names the fixture's
  paths and runs for its tests.
- **Cost**: none.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/inventory_fixture.py` —
  `def inventory_fixture_runs() -> tuple[SavedRun, ...]:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_committed_copies_are_what_the_fixture_runs_save`

### D57: Let a saved run set its tasks' `Finished in` time and its steps' length

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fixed one-second tasks and ten-second steps, with
  figures varied only by the number of steps
- **Why**: the hand-computed figures need execution times, task times and
  walls that differ between runs, including a task median over two runs
  that is not an integer.
- **Cost**: none; both default to the values the builders used before.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`:
  - `seconds: str = "1.00"`
  - `step_seconds: int = _STEP_SECONDS`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheHandComputedFigures::test_both_frontend_legs_execution_under_the_ubuntu_stratum`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheHandComputedFigures::test_a_task_over_an_even_number_of_runs_takes_the_mean_of_the_two`

### D58: Keep the fixture's recorded choices by hand, beside the copies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: build `choices.json` from the scenario module, as the
  copies are
- **Why**: the choices are the operator's input, written by hand in the
  real inventory too; the committed file is the form PP-1027 copies, and a
  test holds it to name exactly the saved runs.
- **Cost**: a run added to the scenario needs its entry added by hand.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/inventory_fixture.py` —
  `CHOICES: Final = FIXTURE / "choices.json"`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::test_recorded_choices_name_every_saved_run`

### D59: Always read the copies root read-only, the default root included

- **Decided in**: plan
- **Status**: active
- **Alternatives**: reuse `_copy_source`, which makes the default root
  writable
- **Why**: the task never fetches, so nothing it reads may be written; a
  read-only source refuses an absent or incomplete copy instead.
- **Cost**: an operator fetches missing copies with `measure:ci-run` first.
- **Enforced at**: `tasks/measure.py` — `def _inventory_sources(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_default_copies_root_is_read_only`

### D60: Confirm each run's recorded ancestry against its head commit

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a pull-request run's merge commit, its workflow commit
- **Why**: the inventory records each run's `head_sha` as its commit, and
  the recorded ancestry says whether that commit contains each marker.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/regeneration.py` —
  `{run: record.head_sha for run, record in records.items()},`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestAncestryAgainstPresentCommits::test_a_recorded_containment_the_repository_contradicts_fails`

### D61: Digest the inventory format over its schema and the index format over the expected index

- **Decided in**: plan
- **Status**: active
- **Alternatives**: digest both expected files
- **Why**: a change to the JSON's shape must bump its version, while a
  change to what the fixture's JSON holds must not make the committed
  inventory unreadable; any change to the index is a change of its
  format.
- **Cost**: a change to the index that the fixture does not reach goes
  unseen by the table.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`
  — `BaselineInventory.model_json_schema(), sort_keys=True`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_inventory_format_is_its_schemas_digest`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_the_expected_indexs_digest`

### D62: Say whether a checked file is missing or stale

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one message for both
- **Why**: a missing file points at the wrong `--output`; a stale one at a
  change in the copies, the choices or the code.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/regeneration.py` —
  `state = "is missing" if written is None else "is stale"`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestCheck::test_a_missing_index_is_stale`

### D63: Save a fixture run with a failed job as a failed run

- **Decided in**: validation
- **Status**: active
- **Alternatives**: keep saving every fixture run with a `success`
  conclusion
- **Why**: before PP-1050, a run with a failed job could qualify only if
  its copy claimed success. Since PP-1050, a `main` run that fails only
  outside its prerelease's `needs:` closure qualifies, so run 107, whose
  macOS measurement harness failed, is saved as GitHub would give it and
  still enters the set. The fixture now exercises the tool's merged
  qualification rather than working around it.
- **Cost**: run 107's copy digest, and so the expected index, changed.
- **Enforced at**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`
  — `if any(job.conclusion == "failure" for job in self.jobs):`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_saved_runs.py::test_a_run_with_a_failed_job_is_read_as_failed`

### D64: Re-pin index format 1 in place while it is unreleased

- **Decided in**: validation
- **Status**: active
- **Alternatives**: bump `INDEX_FORMAT_VERSION` to 2, as D61 asks of any
  change to the index
- **Why**: D63 changed only the fixture's data, not the index's format,
  and format 1 has never left this branch, so no committed inventory is
  written in it. A version bump would mark a format change that did not
  happen.
- **Cost**: the version-1 digest is edited in place once, before merge;
  after merge, D61 holds without exception.
- **Enforced at**:
  `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_the_expected_indexs_digest`

### D65: State Phase 8's change-set criterion as the decided scope

- **Decided in**: validation
- **Status**: active
- **Alternatives**: leave the criterion as written, unticked, with its
  exceptions in a parenthesis
- **Why**: the criterion listed the code the plan changes, but the branch
  also carries `history.py`, changed under D17, and the planning
  documents and sync state committed before Phase 1. Those are decided
  scope, not drift, so the criterion names them and is judged against
  `main`.
- **Cost**: none.
- **Enforced at**: Phase 8's Success Criteria
- **Pinned by**: `jj diff --name-only --from main@origin --to @`

### D66: Give every run of the inventory a section off 3 CPUs, in the set or left out

- **Decided in**: validation
- **Status**: active; supersedes D20's reading that only runs left out
  hold `macos-latest` jobs off 3 CPUs
- **Alternatives**:
  - keep building the sections from the runs left out, and rely on
    PP-1027's check refusing a run in the set that holds such a job
  - amend the work item's criterion to the runs left out
- **Why**: since PP-1050 the CI timing tool checks CPU counts only on the
  jobs it judges, so a qualifying `main` run in the set can hold an
  unjudged `macos-latest` job, such as the measurement harness, that ran
  off 3 CPUs. The 3-CPU stratum already leaves that job out of its
  spreads; drawing the sections from every run lists it in the section
  for its CPU count, so the work item's criterion holds in PP-1051
  itself, whatever PP-1027 later refuses.
- **Cost**: a run in the set with such a job is listed in its section
  with all its `macos-latest` jobs and its critical path, as D48 lists a
  run left out, so its 3-CPU jobs and path appear there as well as in the
  3-CPU figures. The committed fixture holds no such run, so its expected
  files and both format digests are unchanged.
- **Enforced at**: `tasks/shared/baseline_inventory/assembly.py` —
  `(*runs.the_set, *runs.left_out)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheAssembledInventory::test_an_unjudged_macos_job_of_the_set_on_5_cpus_is_in_its_section`
  - `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheAssembledInventory::test_an_unjudged_macos_job_of_the_set_on_5_cpus_is_in_no_3_cpu_spread`

### D67: Remedy a missing copy by its root, not by whether the root is written

- **Decided in**: review
- **Status**: active; keeps D59's read-only read
- **Alternatives**:
  - make the default root writable, as `_copy_source` does, and rely on
    `offline=True` to stop a fetch
  - keep the "preserve the copy again" remedy for every read-only root
- **Why**: a run missing from the default root has most likely never been
  fetched, so telling the operator to preserve it again gives no next
  step. `CopySource` now records whether `measure:ci-run` fills its root,
  separately from whether this read may write it, and a read-only source
  over that root says `fetch it first with mise run measure:ci-run <run>`.
  `--copies` naming the default root is treated as the default, as
  `_copy_source` treats it.
- **Cost**: `CopySource.remedy` takes the run it names.
- **Enforced at**: `tasks/measure.py` — `def _read_only_copy_source(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_a_run_missing_from_the_default_root_is_fetched_with_ci_run`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_default_root_named_explicitly_is_fetched_with_ci_run`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_a_run_missing_from_a_preserved_root_is_preserved_again`

### D68: Record where a check did not run as one venue of a single kind

- **Decided in**: review
- **Status**: active; supersedes the Shared Module API's
  `pipeline: Pipeline | None` and `scheduled_workflow: str | None` on
  `NotRun`
- **Alternatives**: keep the two nullable fields and the run-time check
  that exactly one is set
- **Why**: PP-1049 reads `NotRun`, and every reader had to know the
  either/or rule. `NotRun.venue` is now
  `PipelineVenue | ScheduledWorkflowVenue`, discriminated by `kind` as
  `CheckSubject` is, and prints as its pipeline or workflow; the model
  rejects any other shape when it is read, and the generator's own
  `Venue` dataclass is gone. Format 1 has never left this branch, so its
  inventory digest is re-pinned in place, as D64 did for the index.
- **Cost**: the committed fixture's JSON and the model tests' example
  inventory were regenerated; the index is unchanged.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `PipelineVenue | ScheduledWorkflowVenue, Field(discriminator="kind")`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants::test_a_not_run_names_its_venue_by_kind`
  - `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants::test_a_not_run_venue_of_no_single_kind_is_unreadable`

### D69: Digest the index format over a probe the fixture's data cannot reach

- **Decided in**: review
- **Status**: active; supersedes D61's index digest and ends D64's need
- **Alternatives**:
  - keep digesting the expected index and document re-pinning on a data
    refresh
  - digest the rendering code's source
- **Why**: the expected index changes with every refresh of the fixture's
  copies or choices, so its digest tripped on data, as D63 and D64 showed,
  and left the next maintainer to choose between a needless bump and a
  quiet re-pin. The digest is now the SHA-256 of the index
  `index_format_probe.py` renders from the assembly tests' synthetic runs,
  which change only with the rendering. Format 1 is unreleased, so its
  index digest is re-pinned in place. The README states each digest's
  input and the rule: a digest test failing means a format change, so
  bump the version and add the new digest; a merged version's digest is
  never edited.
- **Cost**: a change to the assembly tests' synthetic runs that changes
  the probe's index re-pins the current digest; a change to the index
  that the probe does not reach goes unseen, as D61's cost said of the
  fixture.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/index_format_probe.py` —
  `def index_format_probe(root: Path) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_its_probes_digest`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_a_fixture_data_change_leaves_the_index_format_as_it_was`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_a_change_to_how_the_index_renders_changes_its_format`

### D70: Hold the inventory's commits to full SHAs

- **Decided in**: review
- **Status**: active
- **Alternatives**: keep `baseline_commit` and `InventoryRun.commit` as
  plain strings
- **Why**: the recorded choices already refuse anything but a full SHA
  (D20); the inventory now does too, with `CommitSha` moved beside
  `AttemptId` in the shared model. Format 1 is unreleased, so its
  inventory digest is re-pinned in place again.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `baseline_commit: CommitSha`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventoryDocument::test_an_unreadable_document_is_refused_naming_path_and_field`

### D71: Refuse an inventory that lists one test in more than one entry

- **Decided in**: review
- **Status**: active
- **Alternatives**: rely on the generator never splitting a test
- **Why**: a reader answering which platforms a test runs on from
  `BaselineTest.oses` would get part of the answer from a split test, and
  `read_inventory` exists to refuse such a file.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def _refuse_split_tests(`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants::test_a_test_split_across_entries_is_refused`

### D72: Refuse recorded choices that name a run more than once

- **Decided in**: review
- **Status**: active; widens D19's check of a run both in and out of the
  set
- **Alternatives**: leave a repeat in `the_set` to `set_figures`, whose
  message speaks of arms
- **Why**: a run repeated in `the_set` was refused late with the wrong
  words, and one repeated in `runs_left_out`, or a `runtime_pin_guard_run`
  also in another list, was never refused.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `def _refuse_runs_named_twice(self) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnIncompleteDocument::test_a_run_named_twice_is_refused_naming_it`

### D73: Choose a stratum's figures by their kind, and keep a left-out figure typed

- **Decided in**: review
- **Status**: active; supersedes D51 and moves D44's enforcement
- **Alternatives**: keep reading each figure's kind from its display text
- **Why**: the index depended on `__str__` spellings in
  `ci_timing/figures.py`, a display concern. `SetLeftOut` now holds its
  `Figure` rather than its text, and is a dataclass; compare-ci's
  `LeftOut` still spells the figure, now built field by field.
- **Cost**: none; compare-ci's goldens and the fixture are unchanged.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `return isinstance(figure, JobFigure | TaskFigure | CratesFigure)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestStratumSpreads::test_a_stratum_keeps_its_figures_by_kind_however_they_are_spelled`

### D74: Leave a run whose critical path crosses a macOS job off 3 CPUs out of the 3-CPU critical path

- **Decided in**: review
- **Status**: active
- **Alternatives**: build the critical-path section from every run of the
  pipeline
- **Why**: the section sits under the macOS 3-CPU stratum, and compare-ci
  admits a path only when every macOS job on it ran on the stratum's CPU
  count. Such a run is still shown, with its path, in its CPU count's
  section (D66).
- **Cost**: a path crossing a macOS job whose CPU count is not reported
  stays in the section; qualification already refuses such a judged job.
- **Enforced at**: `tasks/shared/baseline_inventory/figures.py` —
  `def _crosses_a_macos_job_off_3_cpus(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_figures.py::TestTheCriticalPathSection::test_a_path_crossing_a_macos_job_off_3_cpus_is_in_its_own_section`

### D75: Read a workflow's jobs for the inventory from its one parse

- **Decided in**: review
- **Status**: active; extends D32
- **Alternatives**: keep parsing the YAML a second time and pairing the
  two parses by position
- **Why**: pairing by position relied on an unstated invariant of
  `Workflow.parse`. `WorkflowJob` now carries its instances, `runs-on`,
  `if:` condition and environment, and `WorkflowStep` its condition, so
  `workflow_jobs` builds each spec from one parse.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/workflow_jobs.py` —
  `return tuple(_job_spec(job) for job in Workflow.parse(text).jobs)`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_a_job_keeps_its_condition_runner_environment_and_instances`
  - `tests/unit/tasks/shared/ci_timing/test_workflow.py::test_a_step_keeps_its_condition`

### D76: Name the command and paths to rerun in a regeneration remedy

- **Decided in**: review
- **Status**: active
- **Alternatives**: one fixed remedy naming the task alone
- **Why**: a `--check` run against the fixture, followed literally, would
  have rerun against the default paths. The stale-file remedy now names
  `--copies`, `--choices` and `--output` as the check used them, and an
  unreadable inventory's remedy names `mise run measure:baseline-inventory`.
  A later-format inventory is refused as newer than the checkout rather
  than told to regenerate, and a missing choices file is told to be
  recorded rather than corrected.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/regeneration.py` —
  `def _regeneration_command(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestCheck::test_the_stale_remedy_reruns_with_the_paths_it_checked`
  - `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventoryDocument::test_a_later_version_is_refused_as_newer_than_this_checkout`
  - `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnUnreadableDocument::test_a_missing_file_is_refused_naming_it`
