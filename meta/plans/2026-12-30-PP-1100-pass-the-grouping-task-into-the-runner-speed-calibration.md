---
type: "plan"
id: "2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration"
title: "Pass the Grouping Task into the Runner Speed Calibration Implementation Plan"
date: "2026-12-30T06:34:32+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1100"
parent: "work-item:PP-1100"
derived_from: ["codebase-research:2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration"]
tags: ["build-system", "ci", "measurement"]
revision: "e1c35400590f201b96613bb72ed149f3d37f6820"
repository: "accelerator"
last_updated: "2026-12-30T07:22:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Pass the Grouping Task into the Runner Speed Calibration Implementation Plan

## Overview

PP-1100 closes on the record: no figure can replace release-guard's, so the
grouping task and the committed `ubuntu` classes stay. Three things remain.
The calibration takes its grouping task as an argument, a test protects
today's `ubuntu` entry, and the ledger records the search.

## Current State Analysis

`SPEED_GROUPING_TASK` (`tasks/shared/ci_timing/speed_calibration.py:44`) is
read in six places, so no test can calibrate on another task:

| Place | What it does with the constant |
| --- | --- |
| `speed_calibration.py:54` | builds the missing-figure reason, at import |
| `speed_calibration.py:156` | finds the grouping figure of a job |
| `speed_calibration.py:639` | writes the entry's `grouping_task` |
| `calibration_report.py:119` | names the task on each usable repetition |
| `calibration_report.py:197` | names it where a part's order differs |
| `calibration_report.py:236` | names it in a `fails` result |

- The only production caller is `calibrate_speed` (`tasks/measure.py:4380`).
- The tests' `repetition_job` gives a job at most one task, release-guard's
  (`calibration_doubles.py:83`), so no test has two tasks to choose from.
- No test places the committed entry's figures. The existing fixture
  `runner-speed-calibration.toml` is an all-core stand-in.
- Placement reads only the probe
  (`tasks/shared/ci_timing/speed_classes.py:155`), so today's entry already
  works whatever the grouping task is.

## Desired End State

- `calibration_repetitions(records, stratum, grouping_task)` takes the
  task. `CalibrationRepetitions` and `CalibrationSelection` carry it, and
  the reason, the entry and the report read it from there.
- `SPEED_GROUPING_TASK` keeps its value. Only `calibrate_speed` reads it in
  production code, and the five calibration report goldens are unchanged.
- A byte-for-byte copy of today's calibration file is a fixture, and tests
  place runs by it.
- The ledger holds the search's entry, and the design note cites it.
- `runner_speed_calibration.toml` is unchanged, and `mise run` exits 0.

### Key Discoveries

- The code and test changes below were tried in a throwaway copy of the
  repository: the calibration and `calibrate-speed` tests passed with the
  goldens unchanged, and ruff and pyrefly were clean. The ledger text
  passed `test_experiment_ledger.py`.
- `ProbeDidNotMeasure` (`record.py:273`) is already an unusable reason that
  is a value with a `__str__`, and the report prints reasons with `str()`.
  The missing-figure reason takes the same shape.
- `test_experiment_ledger.py` holds each classifying measure search to its
  template's fields, and a heading that ends `: no candidate qualifies` to
  a `fails` value in every row. It keys entries by heading, so this one
  needs a heading of its own beside PP-1075's.
- The probe's pinned checksum guards placement. A later change to the probe
  makes the entry tests fail, as it does the comparison goldens, and
  whoever changes the probe updates both.

## What We're NOT Doing

- No change to `SPEED_GROUPING_TASK`'s value, the 10% rule, the committed
  calibration file or any golden.
- No command-line option for the grouping task.
- No change to `tasks/README.md`, the `calibrate_speed` docstring or the
  ledger's calibration template: they say release-guard, which stays true.
- No rename of the tests' `release_guard` parameter, and no rename or
  removal of an existing test, so no baseline reference changes.
- No restructuring that belongs to PP-1065, no CI run and no experiment.

## Implementation Approach

Three phases, each mergeable alone and in any order. Phase 1 is
red-green-refactor, one behaviour at a time. Phase 2 describes behaviour
that already exists, so its tests pass at once and a mutation shows that
they can fail. Phase 3 is text, held to its shape by existing tests.

Commit with jj, one commit per phase or smaller, with no trailer lines.

---

## Phase 1: Pass the Grouping Task In

### Overview

The code that invokes a calibration chooses the grouping task.

### Changes Required

#### 1. Test doubles

**File**: `tests/unit/tasks/shared/ci_timing/calibration_doubles.py`

Add the stand-in task, a `stand_in: float | None = None` keyword on
`repetition_job` after `release_guard`, and one draw that the two tasks
order oppositely:

```python
STAND_IN_TASK = "build:stand-in"
```

```python
        tasks=[
            task_record(name, seconds=seconds)
            for name, seconds in (
                (SPEED_GROUPING_TASK, release_guard),
                (STAND_IN_TASK, stand_in),
            )
            if seconds is not None
        ],
```

```python
def oppositely_ordered_draw(
    *, fast_all_core: float = 1.0, slow_all_core: float = 1.5
) -> list[JobRecord]:
    """Ten repetitions fast by the stand-in, then ten slow by it.

    Release-guard's figures order the same repetitions the other way.
    """
    return [
        repetition_job(
            number,
            release_guard=1000.0,
            stand_in=100.0,
            all_core=fast_all_core,
            spread=0.1,
        )
        for number in range(1, 11)
    ] + [
        repetition_job(
            number,
            release_guard=800.0,
            stand_in=200.0,
            all_core=slow_all_core,
            spread=0.1,
        )
        for number in range(11, 21)
    ]
```

#### 2. The groups follow the chosen task

**Red**, in `test_speed_calibration.py`. `_repetitions` gains
`grouping_task=SPEED_GROUPING_TASK` and passes it on, as does the direct
call in `test_jobs_of_another_stratum_or_no_repetition_are_not_read`. In
`test_calibration_file.py`, `_result` gains the same keyword. The new test
fails because `calibration_repetitions` takes no third argument:

```python
class TestTheGroupingTask:
    def test_the_groups_follow_the_chosen_tasks_figures(self):
        repetitions = _repetitions(
            oppositely_ordered_draw(), grouping_task=STAND_IN_TASK
        )

        result = calibrate(repetitions, None)

        assert isinstance(result, Holds)
        assert {
            each.name: [member.repetition for member in each.group.members]
            for each in result.classes
        } == {"fast": list(range(1, 11)), "slow": list(range(11, 21))}
```

**Green**, in `speed_calibration.py`: `calibration_repetitions` takes a
required `grouping_task: str` and passes it through `_considered` to
`_grouping_seconds`, which compares task names with it. In
`tasks/measure.py`, `calibrate_speed` imports `SPEED_GROUPING_TASK` and
passes it:

```python
            calibration_repetitions(records, stratum, SPEED_GROUPING_TASK),
```

#### 3. The missing-figure reason names the chosen task

**Red**, in `TestCalibrationRepetitions`. It fails because the reason names
release-guard:

```python
    def test_the_reason_names_the_chosen_grouping_task(self):
        [unusable] = _repetitions(
            [repetition_job(1)], grouping_task=STAND_IN_TASK
        ).considered

        assert isinstance(unusable, UnusableRepetition)
        assert [str(reason) for reason in unusable.reasons] == [
            "the job reports no Finished in figure for build:stand-in"
        ]
```

**Green**, in `speed_calibration.py`. This replaces the enum and
`NO_GROUPING_FIGURE`; `_considered` appends
`GroupingFigureMissing(grouping_task)`, and the two tests that compare with
the constant compare with `GroupingFigureMissing(SPEED_GROUPING_TASK)`:

```python
@dataclass(frozen=True, slots=True)
class GroupingFigureMissing:
    grouping_task: str

    @override
    def __str__(self) -> str:
        return f"the job reports no Finished in figure for {self.grouping_task}"
```

#### 4. The entry records the chosen task

**Red**, in `test_calibration_file.py`'s `TestEntryOf`. It fails because
the entry says release-guard:

```python
    def test_the_entry_names_the_chosen_grouping_task(self):
        result = _result(oppositely_ordered_draw(), grouping_task=STAND_IN_TASK)

        entry = entry_of(result, UBUNTU, SLUG)

        assert entry is not None
        assert entry.grouping_task == "build:stand-in"
```

**Green**, in `speed_calibration.py`: `CalibrationRepetitions` and
`CalibrationSelection` gain `grouping_task: str` as their first field.
`calibration_repetitions` sets the first, `_selection` copies it to the
second, and `entry_of` writes `result.selection.grouping_task`.

#### 5. The report names the chosen task

**Red**, in a new `tests/unit/tasks/shared/ci_timing/test_calibration_report.py`.
Both tests fail because the report names release-guard:

```python
UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)


def _grouped_on_the_stand_in(jobs):
    return calibrate(
        calibration_repetitions(runs_holding(jobs), UBUNTU, STAND_IN_TASK),
        None,
    )


def test_a_holding_report_names_only_the_chosen_grouping_task():
    result = _grouped_on_the_stand_in(oppositely_ordered_draw())
    assert isinstance(result, Holds)

    report = calibration_report(SLUG, UBUNTU, [], result)

    assert report.count("; build:stand-in ") == 20
    assert "release-guard" not in report


def test_a_failing_report_names_the_chosen_grouping_tasks_order():
    result = _grouped_on_the_stand_in(
        oppositely_ordered_draw(fast_all_core=1.5, slow_all_core=1.0)
    )
    assert isinstance(result, Fails)

    report = calibration_report(SLUG, UBUNTU, [], result)

    assert (
        "its figures order the groups group 2, group 1, not as "
        "build:stand-in orders them: group 1, group 2"
    ) in report
    assert (
        "no part separates the groups by more than 2 guard bands in "
        "build:stand-in order"
    ) in report
    assert "release-guard" not in report
```

**Green**, in `calibration_report.py`: `_usable` and `_separation` take the
grouping task, given from `selection.grouping_task` and
`result.selection.grouping_task`. The `Fails` case of `_outcome` binds its
selection and reads the task from it. The import of `SPEED_GROUPING_TASK`
goes.

### Success Criteria

#### Automated Verification

- [x] Each new test was seen to fail for the reason given, then pass
- [x] `mise run test:unit:tasks --filter "calibration or calibrate_speed"`
      passes
- [x] `calibration-report-golden/` has no change in `jj diff --stat`
- [x] `grep -rn SPEED_GROUPING_TASK tasks --include='*.py'` shows only the
      definition and `tasks/measure.py`
- [x] `mise run build-system:check` exits 0

#### Manual Verification

- [x] None

---

## Phase 2: Protect Today's Ubuntu Entry

### Overview

A copy of the entry grouped on release-guard keeps loading and placing runs
as it does today.

### Changes Required

#### 1. The fixture

Copy `tasks/shared/ci_timing/runner_speed_calibration.toml` with `cp` to
`tests/unit/tasks/fixtures/ci-timing/ubuntu-calibration-grouped-on-release-guard.toml`.

#### 2. The tests

**File**: `tests/unit/tasks/shared/ci_timing/test_speed_classes.py`
(import `REPO_ROOT` from `tasks.shared.paths`). Put the helper beside
`_job`, and the class at the end:

```python
def _single_core_job(seconds: float):
    return _job().model_copy(
        update={"runner_speed": runner_speed(single_core_seconds=seconds)}
    )
```

```python
class TestTheUbuntuEntryGroupedOnReleaseGuard:
    @pytest.fixture
    def calibration_file(self):
        return load_calibration_file(
            REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing"
            "/ubuntu-calibration-grouped-on-release-guard.toml"
        )

    @pytest.fixture
    def classification(self, calibration_file):
        return classification_for(UBUNTU, calibration_file)

    def test_it_records_release_guard_as_its_grouping_task(
        self, calibration_file
    ):
        entry = calibration_file.entry_for(UBUNTU)

        assert entry is not None
        assert entry.grouping_task == "test:integration:release-guard"

    @pytest.mark.parametrize(
        ("single_core_seconds", "speed_class"),
        [
            (0.0519, "fast"),
            (0.0785, "fast"),
            (0.0926, "slow"),
            (0.1042, "slow"),
        ],
    )
    def test_a_figure_in_a_class_is_placed_there(
        self, classification, single_core_seconds, speed_class
    ):
        job = _single_core_job(single_core_seconds)

        assert classification.place(job) == Placed(speed_class)

    def test_a_figure_between_the_classes_is_placed_in_neither(
        self, classification
    ):
        placement = classification.place(_single_core_job(0.0855))

        assert isinstance(placement, LeftOutForSpeed)
        assert placement.speed.reason is SpeedLeftOutReason.UNCLASSIFIED
```

#### 3. Show that the tests can fail

Change the fixture's `classifying_part` to `all-core`. All five placement
tests fail. Copy the committed file over the fixture again.

### Success Criteria

#### Automated Verification

- [ ] The mutation failed the five placement tests, and was undone
- [ ] `mise run test:unit:tasks --filter "speed_classes"` passes
- [ ] `shasum -a 256` gives
      `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
      for both the fixture and the committed file. If the committed file
      has been recalibrated by then, take the copy from revision `85e81cad`
- [ ] `mise run build-system:check` exits 0

#### Manual Verification

- [ ] None

---

## Phase 3: Record the Search in the Ledger

### Overview

The ledger states what was measured, how, and what was decided.

### Changes Required

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

#### 1. The entry

Run the script in the appendix first and compare its output with the
expected output. Then add this at the end of "Classifying measure
searches", before "Runner speed probe checks":

````markdown
#### ubuntu grouping tasks against speed-calibration-ubuntu-2: no candidate qualifies

- **Work item**: PP-1100, Group runner speed calibration on a
  compile-heavy figure
- **Calibration in force**: `runner_speed_calibration.toml` with sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`;
  stratum ubuntu, classifying part single-core, guard band 0.0045 s,
  grouping task `test:integration:release-guard`
- **Source experiments and runs**: no experiment was pushed. The figures
  come from the `test-integration` jobs of 40 CI runs on `ubuntu-latest`,
  created from 12:28 on 2026-12-28 to 23:33 on 2026-12-29 (UTC), after
  PP-1022 merged. Every checkout includes its merge commit, `d66ee540`.
  They are not every run of that window: cancelled runs, runs not yet
  finished and some failed runs of other branches are left out. More jobs
  could only narrow the gaps, so they could not make a failing candidate
  qualify. Each run was read at its latest attempt and is given as run
  ID/attempt, under the class the calibration in force places its job in:
  - fast, 19 jobs, all warm: 52378081926/4, 52506185380/5,
    52395678104/2, 52608485948/1, 52367808740/1, 52524441079/1,
    52617357164/1, 52369219451/1, 52629585723/1, 52557103142/1,
    52582370841/3, 52628450609/1, 52607869967/1, 52616955738/2,
    52533816980/1, 52405734124/2, 52594654357/1, 52594299397/1 and
    52377726904/3
  - slow, 18 jobs, all warm: 52500706311/1, 52604937610/2,
    52541146360/1, 52624905378/1, 52631415021/1, 52395031255/1,
    52505697574/1, 52413245303/1, 52575643413/2, 52578315468/1,
    52402240065/1, 52601969402/1, 52352662113/1, 52357375576/4,
    52539274800/1, 52637549539/1, 52525692518/1 and 52616139647/2
  - left out, 3 jobs: 52295065038/3 (fast, but cold), 52356925128/2
    (single-core 0.0862 s, between the classes) and 52584867065/1
    (single-core 0.1091 s, beyond the slow class)
- **Selection criteria**: the candidates are the job's five tasks that run
  a cargo build. A candidate qualifies when its `Finished in` figures for
  all 37 warm, placed jobs, sorted and split wherever the next figure is
  more than 10% above the one before, give exactly the fast and the slow
  jobs, every fast figure below every slow one. The user decided on
  2026-12-30 that every such job must separate, not 4 fast and 4 slow ones
  chosen from them. Every candidate could be judged
- **Candidates**: only the grouping task varies. The placing figure is
  single-core and the guard band 0.0045 s, the widest spread, for every
  candidate, as in the calibration in force. Figures are in seconds. The
  class gap is how far the lowest slow figure lies above the highest fast
  one, and a negative one means the classes overlap. Groups are listed
  fastest first, as fast + slow jobs:

  | candidate | fast | slow | class gap | groups | fails |
  | --- | --- | --- | --- | --- | --- |
  | `build:cli:fixture-size` | 26.7–38.14 | 39.47–49.51 | +3.5% | 1 + 0, 18 + 18 | one group holds both classes |
  | `test:integration:release-guard` (in force) | 27.44–37.64 | 37.08–46.08 | −1.5% | 19 + 18 | classes overlap; one group |
  | `build:cli:dev` | 46.3–76.68 | 70.12–98.63 | −8.6% | 19 + 18 | classes overlap; one group |
  | `test:integration:visualiser` | 73.3–105.0 | 85.92–128.16 | −18.2% | 19 + 15, 0 + 3 | classes overlap; a group holds both |
  | `build:server:dev` | 31.74–76.87 | 44.99–106.97 | −41.5% | 15 + 15, 4 + 0, 0 + 3 | classes overlap; a group holds both |

- **Outcome**: no candidate qualifies. The two causes found:
  - `build:cli:dev` and `build:server:dev` share cargo's debug build lock,
    and whichever starts first wins it: server in 30 of the 37 jobs, cli
    in 7. A slow runner whose `build:cli:dev` wins the lock beats a fast
    one whose build loses it, and the 7 jobs are the two groups of 4 and 3
    that split off for `build:server:dev`. Taking the later of the two
    builds removes the race, but its class gap is still only 3.3%
  - the other three are short compiles beside other work, so contention moves
    them by about as much as runner speed does. PP-1022 removed the long
    compile in release-guard, and no long compile is left in the job

  No other task of the job qualifies either. `test:integration:deny`,
  which builds nothing, orders the classes with a gap of 4.2%. A smaller
  percentage in the rule does not help: for `build:cli:fixture-size` and
  `test:integration:deny`, the two figures that order the classes, the
  widest gap inside a class (10.6% and 6.8%) exceeds the class gap.

  The user decided on 2026-12-30 to close the search on this record: the
  committed classes stay and release-guard stays the grouping task. They
  still fit: every slow `build:cli:fixture-size` figure is above every
  fast one. The user also decided that no calibration experiment runs,
  because its result would almost certainly not hold, and a result that
  does not hold is not written. In 2,000 random draws of 20 of the 39 warm
  jobs for each candidate, run through the shipped `calibrate`,
  `build:cli:fixture-size` and release-guard held 17 times each,
  `build:cli:dev` once and the others never. The draws overlap, so they
  are a guide and not a probability. They also come from many commits,
  where an experiment uses one, which may narrow the spread a little. No
  script for the draws is kept. Until the follow-up lands, ubuntu has no
  working way to recalibrate
- **Reproduction**: each job's figures are in the "Appendix: the figures"
  of `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`.
  The script that recomputes the table above from them, and its expected
  output, are the "Appendix: recomputing the five figures" of
  `meta/plans/2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration.md`.
  It uses only the standard library and no code of this repository, so it
  runs at any revision that holds both documents. The research document
  read has sha256
  `0b2690a3d2f533fb5a585614b29665d88a74c2f82350241aceba126b23d2561c`.
  From the repository root, with the script extracted to `<script.py>`:
  `python3 <script.py> <research document>`. To read a run again, use `mise run measure:ci-run --
  <run-id>/<attempt>`; GitHub keeps the logs until about 2027-03-28
- **Follow-up**: PP-1076, Make the runner-speed probe separate
  multi-core speed differences of a few percent, which takes over the
  search for a grouping figure
````

#### 2. The design note

In the `release-guard-canary-ubuntu` iteration, add this to the end of the
bullet that begins "Calibration: the lane keeps its name", after "decision
7 below).":

````markdown
  On 2026-12-30 PP-1100 recorded that no figure in the job qualifies, and
  the user decided to keep the committed classes and the grouping task.
  PP-1076 takes over the search, and no new calibration is attempted until
  it lands. See the entry `ubuntu grouping tasks against
  speed-calibration-ubuntu-2` under "Classifying measure searches".
````

Decision 7 itself stays as it is.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "experiment_ledger"` passes
- [ ] The script's output matches the expected output, and the entry's
      table agrees with it
- [ ] `shasum -a 256` of the research document gives the value in the
      entry, checked last. If the document has changed since, run the
      script again and update the value
- [ ] The bare `mise run` exits 0
- [ ] `jj diff --stat` over all three phases shows no change to
      `runner_speed_calibration.toml` or to any golden

#### Manual Verification

- [ ] None

---

## Testing Strategy

- Unit tests cover each place that used the constant, always with a second
  task whose figures order the repetitions the other way, so a use of the
  constant that was missed shows up.
- The five goldens are the check that `measure:calibrate-speed` still
  groups on release-guard: they compare the task's own output, and their
  jobs report no other task.
- No integration or end-to-end test changes.

## Migration Notes

None. The calibration file's format does not change.

## After Implementation

Tick PP-1100's criteria and set its status through
`/accelerator:update-work-item`. PP-1076 already links to PP-1100 and its
research, so nothing changes there.

## References

- Work item: `meta/work/PP-1100-group-runner-speed-calibration-on-a-compile-heavy-figure.md`
- Research: `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`
- Precedent for the entry: PP-1075's, `ubuntu against
  speed-calibration-ubuntu-2`, in the ledger

## Appendix: recomputing the five figures

The script reads the table in the research's "Appendix: the figures" and
applies the 10% rule to the 37 warm, placed jobs. Its only argument is the
research document. Groups are listed fastest first, as fast (`f`) and slow
(`s`) jobs.

```python
import re
import sys
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

CANDIDATES = {
    "build:cli:dev": 5,
    "build:server:dev": 6,
    "build:cli:fixture-size": 7,
    "test:integration:release-guard": 8,
    "test:integration:visualiser": 9,
}
rows = [
    [cell.strip() for cell in line.strip("|\n ").split("|")]
    for line in Path(sys.argv[1]).read_text().splitlines()
    if re.match(r"\| \d{11}/\d+ \|", line)
]
placed = [r for r in rows if r[1] in ("fast", "slow") and r[4] == "warm"]
for name, column in CANDIDATES.items():
    figures = sorted((Fraction(r[column]), r[1]) for r in placed)
    fast = [f for f, c in figures if c == "fast"]
    slow = [f for f, c in figures if c == "slow"]
    groups = [[figures[0]]]
    for before, after in pairwise(figures):
        if after[0] - before[0] > before[0] / 10:
            groups.append([])
        groups[-1].append(after)
    shape = [
        f"{sum(c == 'fast' for _, c in g)}f+{sum(c == 'slow' for _, c in g)}s"
        for g in groups
    ]
    gap = float((min(slow) / max(fast) - 1) * 100)
    print(
        f"{name}: fast {len(fast)} {float(min(fast))}-{float(max(fast))}; "
        f"slow {len(slow)} {float(min(slow))}-{float(max(slow))}; "
        f"class gap {gap:+.1f}%; groups {', '.join(shape)}"
    )
```

Expected output:

```text
build:cli:dev: fast 19 46.3-76.68; slow 18 70.12-98.63; class gap -8.6%; groups 19f+18s
build:server:dev: fast 19 31.74-76.87; slow 18 44.99-106.97; class gap -41.5%; groups 15f+15s, 4f+0s, 0f+3s
build:cli:fixture-size: fast 19 26.7-38.14; slow 18 39.47-49.51; class gap +3.5%; groups 1f+0s, 18f+18s
test:integration:release-guard: fast 19 27.44-37.64; slow 18 37.08-46.08; class gap -1.5%; groups 19f+18s
test:integration:visualiser: fast 19 73.3-105.0; slow 18 85.92-128.16; class gap -18.2%; groups 19f+15s, 0f+3s
```

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Require the grouping task of every caller

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - default the argument to release-guard
  - add a command-line option to `measure:calibrate-speed`
- **Why**: a default would let a caller group on release-guard without
  choosing to, and nothing yet needs to choose from the command line.
- **Cost**: every caller names a task, though production has one choice.
- **Enforced at**:
  - `tasks/shared/ci_timing/speed_calibration.py` —
    `records: Sequence[CiRunRecord], stratum: Stratum, grouping_task: str`
  - `tasks/measure.py` —
    `calibration_repetitions(records, stratum, SPEED_GROUPING_TASK),`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestTheGroupingTask::test_the_groups_follow_the_chosen_tasks_figures`

### D2: Make the missing-figure reason a value that holds its task

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep an enum member and add the task's name when the
  report is printed
- **Why**: the reason is then complete wherever it is read, and takes the
  shape `ProbeDidNotMeasure` already has among the unusable reasons.
- **Cost**: the reasons are compared as values, not by enum identity.
- **Enforced at**: `tasks/shared/ci_timing/speed_calibration.py` —
  `class GroupingFigureMissing:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_speed_calibration.py::TestCalibrationRepetitions::test_the_reason_names_the_chosen_grouping_task`

### D3: Carry the grouping task on the repetitions and the selection

- **Decided in**: plan
- **Status**: active
- **Alternatives**: pass the task again to `entry_of` and to
  `calibration_report`
- **Why**: a task given twice could differ from the one the groups were
  made by, so the entry reads it from the result it records.
- **Cost**: two more fields, one copied from the other.
- **Enforced at**:
  - `tasks/shared/ci_timing/speed_calibration.py` —
    `grouping_task=repetitions.grouping_task,`
  - `tasks/shared/ci_timing/speed_calibration.py` —
    `grouping_task=result.selection.grouping_task,`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_calibration_file.py::TestEntryOf::test_the_entry_names_the_chosen_grouping_task`

### D4: Test today's ubuntu entry through a copy of its file

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - load the committed calibration file in the tests
  - build an equal entry from the test doubles
- **Why**: a recalibration may change the committed file, and must not
  change what an entry grouped on release-guard is held to.
- **Cost**: the tests do not notice a change to the committed file, and a
  new probe makes them fail until the copy is updated.
- **Enforced at**:
  `tests/unit/tasks/shared/ci_timing/test_speed_classes.py` —
  `"/ubuntu-calibration-grouped-on-release-guard.toml"`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_speed_classes.py::TestTheUbuntuEntryGroupedOnReleaseGuard`
