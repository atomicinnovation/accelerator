---
type: "plan"
id: "2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
title: "Build the Baseline Inventory Model and Generator Implementation Plan"
date: "2026-12-21T10:28:12+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1051"
parent: "work-item:PP-1051"
derived_from: ["codebase-research:2026-12-21-PP-1051-baseline-inventory-model-and-generator"]
relates_to: ["work-item:PP-1027", "work-item:PP-1049", "work-item:PP-1020"]
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
revision: "622faf08e70cba80d98d0c53def1177d16d21bf3"
repository: "accelerator"
last_updated: "2026-12-21T10:28:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build the Baseline Inventory Model and Generator Implementation Plan

## Overview

PP-1051 builds three things on top of PP-1020's CI timing tool:

1. **The shared inventory module**,
   `tasks/shared/ci_timing/baseline_inventory.py`. It defines the
   baseline inventory, its test references and baseline check keys with
   their one-line text forms, and it writes and reads
   `PP-1014-baseline-inventory.json`. PP-1049 reads the file only through
   this module.
2. **An offline generator**, the package `tasks/baseline_inventory/`. It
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
- `TaskRecord` comes from the log only (`task_records.py:43-60`). Tasks
  that mise ran as dependencies therefore appear in a job's `tasks`.
- A lane's identities are not reported when they disagree with the
  runner's summary (`lanes.py:111-145`). That case is exactly the
  "identities not reported" refusal.
- A single-check leaf has the one identity `ExecutedTest(None, leaf)`
  and a count of 1 on both readings (`lanes.py:192-198`).
- `ubuntu-24.04-arm` is read as `ubuntu`, and `macos-*-intel` as
  `macos-intel`, at `reading.py:50-60`. `Stratum(os=UBUNTU, cpus=None)`
  therefore already holds arm jobs.

**Reading copies offline**

- `record_for(..., source=CopySource(root, writable=False), offline=True)`
  never fetches (`read_path.py:30-44`).
- An explicit `<id>/<attempt>` reference avoids the attempt GET
  (`run_reference.py:57-78`).
- `RunCopy.open(address, source).workflow_text()` gives the workflow file
  at the run's workflow commit (`run_copy.py:538-575`).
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
  therefore lives outside `ci_timing/`, in `tasks/baseline_inventory/`,
  as `tasks/ci_experiment/` does, with its own git adapter and wiring.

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
- Changing `workflow.py`, `reading.py`, `lanes.py` or any other part of
  the record-building code. The generator reads the raw workflow YAML
  itself for `if:`, `runs-on:` and `environment:`.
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
(D12), and it has no seam that accepts records.

Some generator functions are pure: they take `CiRunRecord`s and
workflow text. Their unit tests build records with the existing
builders in `doubles.py`, as PP-1020's comparison tests do.

Every acceptance criterion the work item says "the new task's tests
show" is shown by a task-level test over synthetic saved copies. Those
copies are written into a temporary root by
`tests/unit/tasks/baseline_inventory/saved_runs.py`, through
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
and task. It is listed under its job as attributed to no step.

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
  count and identity count recorded per leg.
- The lane's baseline count is the number of distinct identities across
  its legs in the lane source run. It equals the number of references
  the lane holds, so nothing is double-counted.
- The index lists each leg's count, and any identities found in only
  some legs.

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
  - every whitespace character;
  - every character in a Unicode `C*` category.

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

- A step is attributed to task T when its recorded command holds a
  `mise run` invocation naming T, and T is in its job's `tasks`.
- The command is read like this:
  - backslash-newline continuations are joined;
  - the command is tokenised with `shlex` (`punctuation_chars=True`);
  - it is split into simple commands at `&&`, `||`, `;`, `|` and
    newlines;
  - in a simple command `mise run <names…> [-- args…]`, names are
    separated by `:::`, and mise flags before the first name are
    skipped.
- A step's command also keys a check when it does anything other than
  run tasks in its job's `tasks`. That means any of:
  - a simple command that is not `mise run`;
  - a redirection;
  - a named task that is not in the job's `tasks`;
  - a `uses:` step.
- Arguments after `--` belong to the `mise run` invocation and are not
  "anything other".

**D13 Jobs that did not run**

- A job of `main.yml` at the baseline commit that a pipeline's runs did
  not run is listed as not run, with a `NotRun(reason, condition)`.
- The reason is one of:
  - `CONDITION_NOT_MET`, carrying the job's raw `if:` text;
  - `AWAITED_APPROVAL`: the job had an `environment:`, and the record
    shows `AWAITING_APPROVAL`;
  - `SKIPPED`;
  - `CANCELLED`;
  - `NOT_LISTED`: GitHub listed no such job and the job has no `if:`.
- The OS of a job that never ran is read from `runs-on:`:
  - a literal label, by the same label rule as `reading.py:50-60`;
  - `${{ matrix.os }}`, through the job's matrix `os` values (axis and
    `include`).

  Any other expression raises `UnreadableRunnerOsError`, naming the job.
  Every job that never ran in today's `main.yml` has a literal label or
  `matrix.os`.
- For a job that never ran, its checks come from its workflow steps:
  - the tasks parsed from each step's `mise run`, other than `test`
    tasks;
  - the command key of each step that does anything else.

  Each such check is marked not run.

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
  evidence. Every run in the set needs ancestry.

**D18 The ancestry check**

- The check goes through a `CommitAncestry` port. Its adapter,
  `GitAncestry`, uses `git cat-file -e <sha>^{commit}` and
  `git merge-base --is-ancestor`, and is read-only.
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

**D21 Figure formatting**

- Figures are computed exactly, as `Fraction`s.
- They are rendered by one formatter, `figure_text(Fraction) -> str`:
  - an integer value is printed as an integer;
  - any other value is printed as a decimal rounded half-even to three
    places, with trailing zeros removed.

**D22 One format version for both files**

`INVENTORY_FORMAT_VERSION` versions both output files. The index prints
it in its header.

## Shared Module API

This is the contract PP-1049 builds against. All of it lives in
`tasks/shared/ci_timing/baseline_inventory.py`, and the errors live in
`tasks/shared/ci_timing/errors.py`.

```python
INVENTORY_FORMAT_VERSION: Final = 1
INVENTORY_FILE_NAME: Final = "PP-1014-baseline-inventory.json"
INDEX_FILE_NAME: Final = "PP-1014-baseline-inventory.md"

type RunAttempt = Annotated[str, StringConstraints(pattern=r"^[1-9]\d*/[1-9]\d*$")]

def run_attempt(run_id: int, attempt: int) -> RunAttempt: ...
def run_attempt_of(record: CiRunRecord) -> RunAttempt: ...

class Pipeline(StrEnum):
    PULL_REQUEST = "pull request"
    MAIN = "push to main"

    @classmethod
    def of(cls, event: RunEvent) -> Self: ...

class TestReference(RecordModel):
    leaf: str
    os: OperatingSystem
    test: ExecutedTest

    @property
    def text(self) -> str: ...
    @classmethod
    def parse(cls, text: str) -> Self: ...

class SourcedReference(RecordModel):
    reference: TestReference
    run: RunAttempt

class BaselineTest(RecordModel):
    leaf: str
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]
    references: tuple[SourcedReference, ...]

class InventoryRun(RecordModel):
    run: RunAttempt
    event: RunEvent
    commit: str

class LaneKey(RecordModel):
    leaf: str
    os: OperatingSystem

class PipelineLane(RecordModel):
    lane: LaneKey
    baseline_count: int
    count_source: RunAttempt
    ran_only_in: tuple[RunAttempt, ...]

class PipelineInventory(RecordModel):
    pipeline: Pipeline
    check_source: RunAttempt
    lanes: tuple[PipelineLane, ...]

class LaneSource(RecordModel):
    run: RunAttempt
    lanes: tuple[LaneKey, ...]

class MiseTaskCheck(RecordModel):
    kind: Literal["mise task"] = "mise task"
    task: str

class StepCommandCheck(RecordModel):
    kind: Literal["step command"] = "step command"
    command: str

type CheckSubject = Annotated[MiseTaskCheck | StepCommandCheck, Field(discriminator="kind")]

class CheckKey(RecordModel):
    os: OperatingSystem
    subject: CheckSubject

    @property
    def text(self) -> str: ...
    @classmethod
    def parse(cls, text: str) -> Self: ...

class NotRunReason(StrEnum):
    CONDITION_NOT_MET = "its if: condition was not met"
    AWAITED_APPROVAL = "it awaited an environment approval"
    SKIPPED = "GitHub skipped it"
    CANCELLED = "GitHub cancelled it"
    NOT_LISTED = "no run listed it"

class NotRun(RecordModel):
    reason: NotRunReason
    condition: str | None

class BaselineCheck(RecordModel):
    key: CheckKey
    pipelines: tuple[Pipeline, ...]
    scheduled_workflows: tuple[str, ...]
    jobs: tuple[str, ...]
    not_run: NotRun | None

class BaselineInventory(RecordModel):
    format_version: Literal[1] = 1
    baseline_commit: str
    baseline_main_run: RunAttempt
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    tests: tuple[BaselineTest, ...]
    pipelines: tuple[PipelineInventory, ...]
    lane_sources: tuple[LaneSource, ...]
    checks: tuple[BaselineCheck, ...]

    def references(self) -> tuple[SourcedReference, ...]: ...
    def tests_of(self, lane: LaneKey) -> tuple[BaselineTest, ...]: ...
    def pipeline(self, pipeline: Pipeline) -> PipelineInventory: ...

def inventory_text(inventory: BaselineInventory) -> str: ...
def parse_inventory(text: str, *, source: Path) -> BaselineInventory: ...
def write_inventory(inventory: BaselineInventory, path: Path) -> None: ...
def read_inventory(path: Path) -> BaselineInventory: ...
```

**Errors** (in `errors.py`, each subclassing `CiTimingRefusedError`):

- `UnreadableTestReferenceError`
- `UnreadableCheckKeyError`
- `UnreadableBaselineInventoryError`

**Field meanings**

- `PipelineLane.ran_only_in` is empty when every run of the pipeline in
  the set ran the lane. Otherwise it names the runs that did.
- `LaneSource` entries are the lane source runs other than the baseline
  `main` run.
- `BaselineTest.oses` and `references` are in `OperatingSystem`
  declaration order.

**Ordering, so output is byte-stable**

| Collection | Sorted by |
|---|---|
| tests | `(leaf, pass_label or "", name)` |
| lanes | `(leaf, os)` |
| checks | key text |
| runs | attempt time, then run id |

---

## Phase 1: The shared inventory module

### Overview

This phase adds the model, the two text forms, and reading and writing,
together with a committed example document. It changes nothing that
exists.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py`
(new)

**Changes**: write each of these tests and watch it fail before adding
the code it needs.

**Reference round trips**

- A table of `ExecutedTest`s, each parametrised over both OSes, with and
  without a pass label, round-trips:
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
  - a `C*`-category character (U+200B).
- Every reference's `text` holds no character for which `str.isspace()`
  is true.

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
```

**Text that does not parse**

Each of these raises `UnreadableTestReferenceError`:

- too few fields;
- too many fields;
- an unknown OS;
- lowercase hex;
- an unnecessary escape, such as `%41`;
- invalid UTF-8, such as `%FF`;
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

**The document**

- `parse_inventory(inventory_text(example)) == example`.
- `write_inventory` then `read_inventory` gives back an equal inventory.
- `inventory_text(example_inventory()) == EXAMPLE.read_text()`, where
  `EXAMPLE` is the new
  `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`.
- `format_version: 2`, an unknown field, and a malformed `RunAttempt`
  each raise `UnreadableBaselineInventoryError`, with the path and field
  in the message.
- `references()` flattens every test's references in test order.
- `tests_of(LaneKey)` returns that lane's entries.
- `pipeline(Pipeline.MAIN)` returns the main entry.
- `Pipeline.of(RunEvent.PUSH) is Pipeline.MAIN`, and
  `Pipeline.of(RunEvent.SCHEDULE)` raises `ValueError`.

#### 2. The module (green)

**File**: `tasks/shared/ci_timing/baseline_inventory.py` (new)

**Changes**: implement the API above.

The field encoder and decoder are module-private functions,
`_escaped(field: str) -> str` and `_unescaped(field: str, *, refuse: Callable[[str], Exception]) -> str`.
The decoder re-escapes what it decoded and refuses unless the result
equals its input.

```python
_SEPARATOR = "|"


def _must_escape(character: str) -> bool:
    return (
        character in "%|"
        or character.isspace()
        or unicodedata.category(character).startswith("C")
    )


def _escaped(field: str) -> str:
    return "".join(
        "".join(f"%{byte:02X}" for byte in character.encode())
        if _must_escape(character)
        else character
        for character in field
    )
```

**File**: `tasks/shared/ci_timing/errors.py`

**Changes**: add the three `Unreadable…Error` classes.

**File**: `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`
(new)

**Changes**: written from `example_inventory()` in the test module. The
example holds:

- two lanes on both OSes, and one lane on ubuntu only;
- a lane source run other than the baseline `main` run;
- a `ran_only_in` lane;
- a check of each subject kind;
- a not-run check.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter test_baseline_inventory` passes,
      having failed before the module existed.
- [ ] `mise run build-system:check` exits 0. That covers ruff, pyrefly
      and `test_imports.py`'s import rules for the new module.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] Running `uv run python -c "from tasks.shared.ci_timing.baseline_inventory import TestReference as T; print(T.parse('test:unit:tasks|ubuntu|tests/x.py::a%20b').test)"`
      prints the name with its space.
- [ ] `baseline-inventory-example.json` reads clearly as a sample for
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
  - `os="ubuntu"`, `figure="job:Check cli"`;
  - once as text and once with `json=True`.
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
- a non-qualifying run with `qualifying_only=True`.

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

- `_Comparing` collects `(Arm | None, SetLeftOut)` pairs.
- `compare_arms` converts its pairs to `LeftOut(arm=…, **entry)`, in the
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

- [ ] The golden tests pass on the commit before `comparison.py`
      changes, and still pass after it, with the expected files
      byte-equal.
- [ ] `git diff`, or `jj diff`, shows no edit to an assertion in
      `test_comparison.py`, `test_comparison_report.py` or
      `test_measure.py`'s `TestCompareCiTask`.
- [ ] `mise run test:unit:tasks --filter "comparison or compare_ci or set_figures"`
      passes.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] Reviewers confirm that the golden expected files were committed
      ahead of the refactor. Either they are in an earlier commit, or
      the PR description shows them generated from unchanged code.

---

## Phase 3: Recorded choices, copy digests and the ancestry check

### Overview

This phase creates the generator package `tasks/baseline_inventory/`
with:

- its errors;
- the recorded choices document;
- copy digests;
- the `CommitAncestry` port and its git adapter.

It also adds the test-side saved-run builder.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/baseline_inventory/test_choices.py`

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
- `format_version: 2` raises `UnreadableRecordedChoicesError`.
- Each of these raises `IncompleteRecordedChoicesError`, naming the run:
  - a run that is both in the set and left out;
  - evidence for a run in no list;
  - a pull-request run in the set with no evidence;
  - a run in the set with no ancestry;
  - ancestry naming an unknown marker.

**File**: `tests/unit/tasks/baseline_inventory/test_copy_digest.py`

- Equal trees give equal digests.
- A changed byte, a renamed file, or an added file changes the digest.
- `record.json` is ignored.
- A literal digest pin of a two-file tree.

**File**: `tests/unit/tasks/baseline_inventory/test_ancestry.py`

These tests use real git repositories built in `tmp_path`, on the
pattern of
`tests/unit/tasks/shared/build_measurement/repositories.py`.

- `GitAncestry.has_commit` is true for a present commit, and false for a
  well-formed absent SHA.
- `is_ancestor` is true and false as git says.
- `confirmed_ancestry(choices, lookup)` returns the recorded values when
  every recorded value agrees with git.
- It raises `AncestryContradictionError`, naming the run, the marker and
  both values, when a value disagrees for present commits.
- It uses the recorded value without consulting `is_ancestor` when
  either commit is absent. A recording fake port asserts that.

**File**: `tests/unit/tasks/baseline_inventory/test_saved_runs.py`

A `SavedRun` built with:

- the event, head SHA, `created_at` and `run_started_at`;
- jobs with labels and steps;
- per-job logs built from `runner-reports/*.txt` lines and mise-prefixed
  task lines;
- a workflow text;

is saved into a root, and `record_for(..., CopySource(root, writable=False), offline=True)`
reads it into a record with the expected jobs, lanes and CPU counts. It
does this through a transport that fails on any request.

#### 2. Code (green)

**File**: `tasks/baseline_inventory/__init__.py` (empty)

**File**: `tasks/baseline_inventory/errors.py`

Each error subclasses `CiTimingRefusedError`, and each message ends with
`; <remedy>`:

- `UnreadableRecordedChoicesError`
- `IncompleteRecordedChoicesError`
- `AncestryContradictionError`
- `UnqualifiedRunInSetError`
- `NoBaselineMainRunError`
- `NoPullRequestRunError`
- `UnreadableRunnerOsError`
- `LaneCountMismatchError`
- `LaneIdentitiesNotReportedError`
- `DuplicateReferenceError`
- `ReferencesDoNotSumError`
- `StaleBaselineInventoryError`

**File**: `tasks/baseline_inventory/choices.py`

```python
CHOICES_FORMAT_VERSION: Final = 1
CHOICES_FILE_NAME: Final = "PP-1014-baseline-inventory-choices.json"

class LeftOutRun(RecordModel):
    run: RunAttempt
    window_rule: str

class ImprovementMerge(RecordModel):
    item: str
    commit: str
    merged_at: datetime

class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    checked_at: datetime

class ApiReadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"

class ApiRead(RecordModel):
    at: datetime
    request: str
    outcome: ApiReadOutcome
    detail: str | None

class PullRequestEvidence(RecordModel):
    run: RunAttempt
    evidence: str

class ContractFix(RecordModel):
    commit: str
    caused_by: RunAttempt
    summary: str

class ContractBug(RecordModel):
    bug: str
    run: RunAttempt
    lane: LaneKey
    summary: str

class OverlapKind(StrEnum):
    EXPERIMENT = "experiment"
    PROBE = "probe"
    HARNESS = "harness"

class OverlappingRun(RecordModel):
    run_id: int
    kind: OverlapKind

class Overlap(RecordModel):
    run: RunAttempt
    overlapped_by: tuple[OverlappingRun, ...]

class AncestryMarker(RecordModel):
    name: str
    commit: str

class MarkerContainment(RecordModel):
    marker: str
    contained: bool

class RunAncestry(RecordModel):
    run: RunAttempt
    commit: str
    recorded_at: datetime
    contains: tuple[MarkerContainment, ...]

class RecordedChoices(RecordModel):
    format_version: Literal[1] = 1
    repository: str
    the_set: tuple[RunAttempt, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: RunAttempt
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

`read_choices` applies the D17 cross-checks that need no copy. The
check that each pull-request run in the set has evidence needs the
runs' events, so `assembly.py` runs it in Phase 7, raising the same
error.

**File**: `tasks/baseline_inventory/copy_digest.py`

`copy_digest(attempt_directory: Path) -> str`, as specified in D16.

**File**: `tasks/baseline_inventory/ancestry.py`

- The `CommitAncestry` Protocol, with `has_commit(sha) -> bool` and
  `is_ancestor(ancestor, descendant) -> bool`.
- The `GitAncestry(root, run=checked_run)` adapter. It mirrors
  `build_measurement/history.py`'s runner injection and treats exit 1 of
  `merge-base --is-ancestor` as false.
- `confirmed_ancestry(choices: RecordedChoices, lookup: CommitAncestry) -> tuple[RunAncestry, ...]`.

**File**: `tasks/baseline_inventory/wiring.py`

`live_ancestry(root: Path) -> CommitAncestry`, returning
`GitAncestry(root)`. It is the only place the adapter is built.

**File**: `tests/unit/tasks/baseline_inventory/saved_runs.py`

`SavedRun` and `saved_run(run: SavedRun, root: Path) -> RunAddress`. It
writes through `fetch_run_copy` with a `RecordedTransport`, reusing
`api_job`, `api_step`, `logs_archive` and `jobs_page`.

**File**: `tests/unit/tasks/shared/ci_timing/doubles.py`

`attempt_document` gains keyword-only `head_sha`, `created_at`,
`run_started_at` and `path` parameters. Their defaults leave every
existing caller's bytes unchanged.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory"` passes.
- [ ] Every existing `ci_timing` test still passes:
      `mise run test:unit:tasks --filter ci_timing`.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] A hand-written choices JSON is pleasant to edit, and the messages
      for a missing evidence entry and for a contradicted ancestry name
      the run and say what to do.

---

## Phase 4: Jobs, steps and baseline checks

### Overview

This phase covers:

- reading the jobs of a workflow file, including those that never ran;
- attributing steps to mise tasks;
- keying baseline checks across the pipelines and the scheduled
  workflow.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/baseline_inventory/test_step_attribution.py`

Steps from `mise_run_invocations(command)` and
`attribute_step(step, job_tasks)`:

| Step | Attributed to | Command key |
|---|---|---|
| `uses: actions/checkout@sha` | none | the `uses:` string |
| `mise run lint:check` | `lint:check` | none |
| `mise run test:unit` | `test:unit` | none, and no check |
| `mise run build && cargo deny check` | `build` | the whole command |
| `mise run a ::: b`, both in `tasks` | `a`, `b` | none |
| `mise run x -- --flag "${Y}"` | `x` | none |
| `mise run x` where `x` is not in `tasks` | none | the command |
| `mise run x > out.txt` | `x` | the command |
| multi-line, with `\`-continuations | as joined | as joined |
| folded `>-` text | as recorded | as recorded |
| command not reported (GitHub-supplied) | none | none, listed "not reported (<reason>)" |
| step not run | none | none, listed as not run |

**File**: `tests/unit/tasks/baseline_inventory/test_workflow_jobs.py`

`workflow_jobs(text) -> tuple[WorkflowJobSpec, ...]` gives:

- each job's key and instance names, as `Workflow.parse` renders them;
- `if:` text;
- `environment:`;
- each step's `if:`;
- the OS per instance, read from:
  - a literal `ubuntu-latest`;
  - `macos-latest`;
  - `macos-15-intel`;
  - `${{ matrix.os }}`, with axis and `include`.

An unsupported expression raises `UnreadableRunnerOsError` when the OS
is requested.

**File**: `tests/unit/tasks/baseline_inventory/test_checks.py`

Over records and the workflow text, `baseline_checks(...)`:

- keys each non-`test` task in a job's `tasks` by `(os, task)`,
  including a dependency task that no step names (D2);
- keys each step that does anything else by `(os, command)`;
- lists a check several jobs ran once, with every job, the pipelines and
  the scheduled workflows;
- never lists a `test` or `test:*` task;
- marks a check held only by a job no run ran as not run, with the
  job's `if:` condition;
- marks a job that awaited approval as `AWAITED_APPROVAL`, even if a
  later copy would show it approved;
- for the pull-request pipeline, lists the jobs of `main.yml` at the
  baseline commit that its check source run did not run, as not run with
  the reason;
- lists a job that the pull-request check source run ran, but that the
  file at the baseline commit lacks, with that run;
- lists a check that another run in the set ran, but that the check
  source run did not, with those runs;
- for the `runtime-pin-guard.yml` run, lists every job with its OS,
  steps and mise tasks, its checks under scheduled workflow
  `runtime-pin-guard.yml`, and a step it did not execute as not run with
  the step's `if:`.

#### 2. Code (green)

**File**: `tasks/baseline_inventory/step_attribution.py`

```python
@dataclass(frozen=True, slots=True)
class MiseRunInvocations:
    tasks: tuple[str, ...]
    runs_only_mise_tasks: bool

def mise_run_invocations(command: str) -> MiseRunInvocations: ...

def is_test_task(task: str) -> bool: ...

@dataclass(frozen=True, slots=True)
class StepAttribution:
    step: str
    command: Reading[str]
    executed: bool
    tasks: tuple[str, ...]
    command_key: str | None

def attribute_step(step: StepRecord, job_tasks: frozenset[str]) -> StepAttribution: ...
```

**File**: `tasks/baseline_inventory/workflow_jobs.py`

- `WorkflowJobSpec(key, instance_names, condition, environment, steps, oses_by_instance)`.
- `WorkflowStepSpec(display_name, condition, command)`.
- `workflow_jobs(text: str) -> tuple[WorkflowJobSpec, ...]`.

This module reuses `Workflow.parse` for keys, instance names and step
display names, and reads `if:`, `runs-on:`, `environment:` and step
`if:` from `yaml.safe_load` of the same text.

**File**: `tasks/baseline_inventory/checks.py`

- `PipelineJobs`: per pipeline, the jobs run in each run, and the jobs
  not run with `NotRun`.
- `JobListing`: name, OS, per-run CPU count, per-run Rust-cache state,
  `StepAttribution`s, tasks, and tasks attributed to no step.
- `baseline_checks(...) -> tuple[BaselineCheck, ...]`, built from the
  check source runs, the other runs in the set, `main.yml` at the
  baseline commit, and the `runtime-pin-guard.yml` run with its file.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "step_attribution or workflow_jobs or test_checks"`
      passes.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] Run `workflow_jobs` over today's `.github/workflows/main.yml` in a
      REPL. Every job resolves an OS for each instance, and
      `approve-release`, `release`, `build-docs` and `deploy-docs` carry
      their `if:` or environment.

---

## Phase 5: Derived runs, tests, references, lanes and invariants

### Overview

This phase derives:

- the baseline `main` run;
- the check source runs;
- the lane source runs;
- test entries with references;
- per-pipeline lanes with baseline counts;
- per-run lane counts.

It also enforces the invariants with named errors.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/baseline_inventory/test_derived_runs.py`

- Given a set where:
  - the latest `main` attempt's `Check measurement harness` jobs failed;
  - run 1's attempt 2 started after run 2 was created, although run 1
    was created first;
  - run 1/2's harness jobs succeeded;

  then the baseline `main` run is run 1/2, the `main` check source run
  is run 1/2, and the pull-request check source run is the latest
  pull-request attempt by D15.
- No `main` run whose harness succeeded raises `NoBaselineMainRunError`.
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

**File**: `tests/unit/tasks/baseline_inventory/test_tests_and_lanes.py`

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
- The baseline count equals the number of references, and the runner's
  count, per lane.
- `ran_only_in` names the runs of a pipeline that ran a lane only some
  of them ran. Lanes that differ between pull-request and `main` runs
  are listed.
- Each lane's count in every run of the set is listed with the run's
  commit. A not-reported count carries its reason and the contract bug
  the choices name for `(run, lane)`.

**Refusals**, each built so exactly one invariant breaks:

| Error | Raised when |
|---|---|
| `LaneCountMismatchError` | a leg's count differs from its runner's count, or from its identity count |
| `LaneIdentitiesNotReportedError` | the lane source run's record holds `PER_TEST_LINES_NOT_RECOGNISED` |
| `DuplicateReferenceError` | two references are equal, for example from a hand-built duplicate leg mapping |
| `ReferencesDoNotSumError` | the references do not sum to the baseline counts, checked by a test on the invariant function with a doctored inventory |

#### 2. Code (green)

**File**: `tasks/baseline_inventory/derived_runs.py`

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
qualifies as the baseline only when every instance of that job
concluded `success`.

**File**: `tasks/baseline_inventory/tests_and_lanes.py`

- `baseline_tests(...)`, `pipeline_lanes(...)`, `lane_counts_by_run(...)`
  and `one_os_identities(...)`.
- `refuse_broken_invariants(inventory, lane_legs)`, which raises the
  four errors.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "derived_runs or tests_and_lanes"`
      passes.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] Each refusal message names the lane by leaf and OS, and the run as
      `<id>/<attempt>`, and ends with a remedy.

---

## Phase 6: Figures

### Overview

This phase computes, per pipeline, the stratum spreads, the critical-path
section and the macOS sections off 3 CPUs. Every figure comes from
`set_figures` or straight from records.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/baseline_inventory/test_figures.py`

These tests use records whose every expected figure is computed by
hand, with round numbers.

**Spreads**

- Job execution, job queue, task `Finished in` and crates spreads are
  grouped by pipeline and stratum. The strata are `ubuntu`,
  `macos on 3 CPUs`, and `macos-intel` in its own section.
- Ubuntu jobs of 2 and 4 CPUs are in one ubuntu stratum.
- The median of an even number of runs is the mean of the middle two.
- A task with no `Finished in` line is left out, with its reason.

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

**File**: `tasks/baseline_inventory/figures.py`

```python
INVENTORY_STRATA: Final = (
    Stratum(os=OperatingSystem.UBUNTU, cpus=None),
    Stratum(os=OperatingSystem.MACOS, cpus=3),
    Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None),
)

@dataclass(frozen=True, slots=True)
class StratumFigures:
    figures: SetFigures
    queue: tuple[tuple[str, ExactSpread], ...]
    queue_left_out: tuple[SetLeftOut, ...]

@dataclass(frozen=True, slots=True)
class CriticalPathSection:
    paths: tuple[tuple[RunAttempt, Reading[CriticalPath]], ...]
    execution: SetFigures
    runner_queue: ExactSpread | None
    lock_wait: ExactSpread | None
    wall: ExactSpread | None
    not_reported: tuple[tuple[RunAttempt, str, NotReportedReason], ...]

@dataclass(frozen=True, slots=True)
class OffThreeCpuRun:
    run: RunAttempt
    jobs: tuple[JobRecord, ...]
    critical_path: RunCriticalPath

def pipeline_figures(pipeline: Pipeline, runs: Sequence[CiRunRecord]) -> PipelineFigures: ...
def off_three_cpu_sections(left_out: Sequence[CiRunRecord]) -> Mapping[int, tuple[OffThreeCpuRun, ...]]: ...
def figure_text(value: Fraction) -> str: ...
```

Queue admission reuses `Stratum.holds` and `Stratum.reason_to_leave_out`.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter test_figures` passes.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] The hand computation of each expected figure is written into the
      test as literal values that a reader can check.

---

## Phase 7: Assembly and the index document

### Overview

This phase assembles the `BaselineInventory` and the index document from
`InventoryInputs`, and renders the Markdown index deterministically.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/baseline_inventory/test_assembly.py`

- `assemble(inputs)` over saved runs, built with `saved_runs.py` and
  read with `record_for` offline from a read-only root, gives an
  inventory whose:
  - runs, baseline commit, `main` run, pipelines, lane sources and
    checks equal the derivations of Phases 4 and 5;
  - lane test entries equal the identities in each lane source run's
    record.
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
- Rendering the same inputs twice gives identical bytes.

#### 2. Code (green)

**File**: `tasks/baseline_inventory/assembly.py`

```python
@dataclass(frozen=True, slots=True)
class InventoryInputs:
    choices: RecordedChoices
    records: Mapping[RunAttempt, CiRunRecord]
    workflow_texts: Mapping[RunAttempt, str]
    copy_digests: Mapping[RunAttempt, str]
    ancestry: tuple[RunAncestry, ...]

@dataclass(frozen=True, slots=True)
class AssembledInventory:
    inventory: BaselineInventory
    index: InventoryIndex

def assemble(inputs: InventoryInputs) -> AssembledInventory: ...
```

**File**: `tasks/baseline_inventory/index_document.py`

`index_document(assembled: AssembledInventory) -> str`. It renders
these sections, in this order:

1. The header, with the format version.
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
   - step attributions, mise tasks, unattributed tasks and jobs not
     run;
   - checks from other runs;
   - baseline checks by key text.
5. The scheduled workflow `runtime-pin-guard.yml`.
6. Figures per pipeline and stratum, and the critical path under the
   macOS 3-CPU heading.
7. The `macOS on <n> CPUs` sections.

Tables are Markdown pipe tables. Any cell text containing `|` or a line
break is shown as its D9-escaped field, so every row stays on one line.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "test_assembly"` passes.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] A rendered index from the test inputs reads well in a Markdown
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

**File**: `tests/unit/tasks/baseline_inventory/test_baseline_inventory_task.py`

- **Regeneration.** Run with:
  - `--copies tests/unit/tasks/fixtures/baseline-inventory/copies`;
  - `--choices …/choices.json`;
  - `--output tmp_path`.

  Then:
  - both files equal `…/expected/` byte for byte;
  - stderr is `API requests: 0\n`;
  - the monkeypatched `live_transport` records no request.

  This runs in `test:unit:tasks`, which `default` reaches.
- **The shared module.** `read_inventory` of the written JSON equals
  the assembled inventory.
- **The format-digest table.** `format-digests.toml` maps `"1"` to the
  `sha256:` of the two expected files, using D16's file framing. A test
  asserts that the table's entry for `INVENTORY_FORMAT_VERSION` equals
  the expected files' digest. Changing an expected file without a
  version bump fails it. Bumping the version and adding an entry passes
  it.
- **The committed copies.** They are byte-equal to what
  `saved_runs.py`'s `inventory_fixture_runs()` saves, so they stay
  reproducible.
- **`--check`.** With the expected files as `--output`, it exits 0.
  After one byte of `expected/` is changed in a `tmp_path` copy, it
  exits 1 with `StaleBaselineInventoryError` naming the file.
- **Ancestry against present commits.** `baseline_inventory_wiring.live_ancestry`
  is monkeypatched to a `GitAncestry` over a temporary repository in
  which the marker commit and a run's commit exist.
  - A recorded `contained: false` that git contradicts fails, with exit
    1 and `AncestryContradictionError`.
  - The same choices with the run's commit absent succeed, using the
    recorded value.
- **One case per refusal.** Each refusal has a fixture case, built with
  `saved_runs.py` in `tmp_path`, that fails with its named error:
  - a lane count that differs from its references;
  - a lane count that differs from its runner's count;
  - lane identities not reported in the lane source run;
  - non-unique references;
  - references that do not sum to the baseline counts;
  - a run in the set that does not qualify.
- **Hand-computed figures.** The fixture index holds the hand-computed
  figures, asserted line by line in the test:
  - one ubuntu job's execution spread, across ubuntu-latest and arm
    legs of different CPU counts;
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
- `prerelease` with an `accelerator-release` concurrency lookup, so the
  release-lock wait is not zero.
- `CI passed`.
- A `check-cli` job whose steps are:
  - `uses:` only;
  - `mise run cli:check`;
  - `mise run test:unit`;
  - `mise run deny:check && cargo tree`.
- A dependency-only `deps:install:python` task line in its log.

**Other conditions the fixture holds**

- One non-source run whose lane identities are
  `PER_TEST_LINES_NOT_RECOGNISED`, with a contract bug in the choices.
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
- `tests/unit/tasks/test_measure.py`, `TestMeasureNamespaceDocs`: assert
  that the CI timing slice holds:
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
        "copies": "The saved copies root to read, read-only (default .accelerator-measure/ci/).",
        "choices": "The operator's recorded choices (default meta/measurements/PP-1014-baseline-inventory-choices.json).",
        "output": "The directory to write both inventory files into (default meta/measurements/).",
        "check": "Write nothing; fail if the files in --output differ from what would be written.",
    },
)
def baseline_inventory(
    context: Context,
    copies: str | None = None,
    choices: str | None = None,
    output: str | None = None,
    check: bool = False,
) -> None:
    """Regenerate the PP-1014 baseline inventory from saved copies, offline."""
    del context
    with counted_refusals() as transport:
        written = regenerate_inventory(
            InventorySources(
                copies=CopySource(Path(copies) if copies else REPO_ROOT / CI_COPIES_ROOT, writable=False),
                choices=Path(choices) if choices else REPO_ROOT / MEASUREMENTS / CHOICES_FILE_NAME,
                output=Path(output) if output else REPO_ROOT / MEASUREMENTS,
            ),
            transport,
            baseline_inventory_wiring.live_ancestry(REPO_ROOT),
            check=check,
        )
        for path in written:
            print(f"{'Checked' if check else 'Wrote'} {path}")
```

**File**: `tasks/baseline_inventory/regeneration.py`

`InventorySources` and `regenerate_inventory(...)`. It:

1. reads the choices;
2. reads each named run with `record_for(..., offline=True)` from the
   read-only source, and its workflow text with `RunCopy.open`;
3. computes the copy digests;
4. confirms the ancestry;
5. assembles;
6. writes the JSON through `write_inventory`, and the index through
   `atomic_write_text`, or compares both when `check`.

**File**: `mise.toml`

```toml
# Deliberately absent from check, default and every workflow: see tasks/README.md "The measure namespace".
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
- the regeneration fixture, and how to refresh it after an intended
  format change: bump `INVENTORY_FORMAT_VERSION`, rerun the task with
  `--output` set to the fixture's `expected/`, and add the
  `format-digests.toml` entry;
- that after a change to `tasks/shared/ci_timing/`, whoever holds the
  copies (the operator, or PP-1029) reruns it with `--check` to confirm
  the committed inventory still regenerates.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or test_mise or test_workflows or MeasureNamespaceDocs"`
      passes.
- [ ] `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
      exits 0, and prints `API requests: 0`.
- [ ] `mise run check` exits 0.
- [ ] `mise run` exits 0.
- [ ] `jj diff --name-only` against the base shows only:
  - `tasks/measure.py`;
  - `tasks/baseline_inventory/`;
  - `tasks/shared/ci_timing/baseline_inventory.py`;
  - `tasks/shared/ci_timing/comparison.py`;
  - `tasks/shared/ci_timing/errors.py`;
  - `mise.toml`;
  - `tasks/README.md`;
  - tests and fixtures under `tests/unit/tasks/`;
  - this plan, the work item and its reviews.

  Nothing is under `meta/measurements/`.

#### Manual Verification

- [ ] With the network off, for example in airplane mode, the fixture
      regeneration command above still succeeds.
- [ ] Open `expected/PP-1014-baseline-inventory.md` and walk the
      work item's acceptance criteria against it. Each fixture
      condition listed in the scenario is visible where the criterion
      says.
- [ ] `uv run invoke --help measure.baseline-inventory` lists the four flags.

---

## Testing Strategy

### Unit tests

- **Shared module.** Text-form round trips over adversarial identities,
  literal pins, the subprocess argv round trip, strict parsing, and the
  example golden.
- **Comparison.** The golden captured first, and `set_figures` parity
  with the baseline arm.
- **Generator parts.** Each part is tested on records or saved runs:
  choices, digests, ancestry (with real git repositories), step
  attribution, workflow jobs, checks, derived runs, tests and lanes,
  invariants, figures, assembly and the index.

### Integration and task tests

- Regeneration of the committed fixture through the real offline read
  path, byte for byte, reporting `API requests: 0`.
- The format-digest table.
- `--check` staleness.
- Ancestry contradiction and absence.
- One fixture case per refusal.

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

None. There are new files only. PP-1049 must import from
`tasks.shared.ci_timing.baseline_inventory`, and its draft key of job,
OS and task is superseded by `CheckKey` (OS plus task or command).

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
