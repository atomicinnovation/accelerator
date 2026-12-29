---
type: "plan"
id: "2026-12-29-PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers"
title: "Run the Build-System Unit Tests Across pytest-xdist Workers Implementation Plan"
date: "2026-12-29T18:04:31+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1108"
parent: "work-item:PP-1108"
derived_from: ["codebase-research:2026-12-29-PP-1108-running-the-build-system-unit-tests-under-xdist"]
relates_to: ["work-item:PP-1041", "work-item:PP-1014", "work-item:PP-1049", "work-item:PP-1063", "work-item:PP-1083", "work-item:PP-1024"]
tags: ["build-system", "ci", "performance", "test-parallelism", "pytest-xdist"]
revision: "c0be0851e35185fa57de1e9b229d0b82f360f236"
repository: "accelerator"
last_updated: "2026-12-29T18:24:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Run the Build-System Unit Tests Across pytest-xdist Workers Implementation Plan

## Overview

`test:unit:tasks` is one serial pytest process of 13,080 tests and the
critical path of the `Run unit tests` job on both OSes (about 790 s on
fast-class ubuntu, 1,470 s on macOS). This plan runs it across a fixed number
of pytest-xdist workers, chooses that number by experiment on both runners,
and carries the change through PP-1014's improvement loop: Iteration entries
written before any push, `ci-experiment` slugs judged per speed class,
`measure:check-coverage` over the pull request's runs, and a post-merge
comparison.

## Current State Analysis

- The lane is one literal command, `"uv run pytest tests/unit/tasks -v"`
  (`tasks/test/unit.py:87`), run through `run_pytest_lane`
  (`tasks/test/filters.py:86-100`), which appends `-k '<expr>'` last and
  maps pytest's exit code 5 to "selected no tests" when filtered.
  `test:integration:dev` already runs `... -n auto -v`
  (`tasks/test/integration.py:116`).
- `tests/unit/tasks/test_pytest_lanes.py:42-45` pins the command exactly
  (`test_an_unfiltered_lane_runs_its_command_unchanged`, `:76-82`).
- pytest-xdist 3.8.0 is on main (`pyproject.toml:42`, `uv.lock:561-568`).
  `ci-experiment:push` refuses an attempt whose `pyproject.toml` or
  `uv.lock` differs from the base (`tasks/ci_experiment/admission.py:19`),
  so the worker count must live in the lane command, not in `addopts`.
- The one reader of the lane's output, `tasks/shared/ci_timing/runner_reports.py`,
  already reads `[gwN] [ N%] PASSED|FAILED <id>` lines and the short summary
  (`:48-95`, `:408-452`), pinned by a real xdist fixture
  (`tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-xdist.txt`)
  that has a parametrised id, a skip and a failure but no class-based id and
  no id with a space. Every consumer (lane records, the test-count guard,
  the baseline inventory, `measure:check-coverage`, failed repetitions) keys
  on the summary count and sets of node IDs, never on order.
- The coordinator's merge watch (`~/.local/share/accelerator/coordinator/merge-watch.sh`,
  outside the repository) has no failed-test reader. For a failed job it
  fetches the whole log and greps it for a fixed alternation of known flaky
  names (`$flaky`, line 9; the grep, line 31); a match makes the job
  re-runnable. It reads no per-test line form, so xdist's form changes
  nothing for it. PP-1108's criterion assumes a reader that names the
  failing node ID; that wording is passed back to the user.
- The job's other chain: `test:unit:frontend` waits for `test:unit:cli`
  and `test:unit:visualiser` (`mise.toml:316`). In the after-side runs of
  PP-1022's analysis, `test:unit:cli` then `test:unit:frontend` took 310 +
  54 s and 335 + 67 s on ubuntu (fast class), and 651–731 s plus 71–95 s on
  macOS, against `test:unit:tasks` at 791–904 s and 1,389–1,521 s. That
  chain is the job's floor once the lane is parallel.
- Test isolation is per test through autouse fixtures
  (`tests/unit/tasks/conftest.py:35-80`,
  `tests/unit/tasks/ci_experiment/conftest.py:4-8`); nothing writes outside
  `tmp_path`, and there are no session-scoped fixtures. The risks are CPU
  contention: three elapsed-time bounds in `test_host_runner_speed.py:427-490`,
  a 0.2 s tick in `test_samplers.py:186-201`, 5 s child-process handshakes,
  10 s deadlines in `build_measurement/test_build_runner.py`, and one
  `free_port()`-then-bind race with other workers
  (`shared/test_ports.py:7-12`).
- Local evidence at base `c5a37b17` (16-core Mac, nothing else running):
  serial 732 s, `-n 3` 334 s, identical 13,080 node IDs and outcomes (two
  failures in both, environmental to the local workspace).

## Desired End State

- `mise run test:unit:tasks` runs `uv run pytest tests/unit/tasks -n <N> -v`
  under xdist's default `--dist load`, with `<N>` chosen from the
  experiments, pinned by `test_pytest_lanes.py`.
- The ledger holds one Iteration entry per slug with its hypothesis,
  predicted saving and falsifier written before its first push, and its
  runs, decision, speed classes and measured saving after.
- `tasks/README.md` says the lane runs under xdist and what that asks of a
  new test.
- The pull request states the measured effect; `mise run` is green locally;
  `measure:check-coverage` over the PR's runs lists nothing missing.
- After merge, the post-merge comparison is recorded and the item closes.

### Key Discoveries:

- `-n` belongs in the base string before `-v`, as in
  `tasks/test/integration.py:116`; `-k` stays last through `command_line`
  (`tasks/test/filters.py:146-147`).
- `-n auto` takes psutil's physical cores (`tasks/host.py:32-33`), 16
  locally against 3–4 on runners, so a fixed count is used.
- `measure:compare-ci` judges ubuntu in calibrated fast and slow classes
  (`tasks/shared/ci_timing/runner_speed_calibration.toml:2-26`) and macOS as
  one uncalibrated class (`tasks/README.md:1312-1320`); it rejects a slug on
  any failed candidate task (`tasks/README.md:1388-1389`).
- A test renamed or removed in a commit touching `tasks/` needs a Gate
  change entry (`tasks/README.md:1872-1876`); this plan renames and removes
  none.

## What We're NOT Doing

- Not changing `pyproject.toml`, `uv.lock`, `addopts`, the workflow or
  `mise.toml`.
- Not using `-n auto`, `--dist loadfile`, `--dist loadgroup` or
  `xdist_group`.
- Not widening, removing or faking any wall-clock bound, and not adding
  skips, deselections, retries, rerun markers or flaky markers. A test that
  fails only under contention stops the plan for the user's decision.
- Not parallelising any other lane (the other PP-1041 slices).
- Not fixing the known serial flakes PP-1024 owns.
- Not adding `--durations` or junit output.
- Not adding a Gate change entry unless the user rules this change a gate
  change.
- Not changing the merge watch; it is outside the repository.

## Implementation Approach

The code change is one string, so the plan's weight is in evidence: a
characterisation pin that the reader keeps class-based and spaced ids under
xdist, the hypotheses in the ledger before any push, two candidate worker
counts judged by the decision rule on both runners, and the stop rules for
anything that would weaken a test. Phases 1 and 2 touch only `tests/` and
`meta/` and can merge on their own; Phase 3 is the change's pull request;
Phase 4 records the post-merge comparison.

Slugs, one per count per OS, as the canary iterations did:
`unit-tasks-xdist-2-ubuntu`, `unit-tasks-xdist-2-macos`,
`unit-tasks-xdist-3-ubuntu`, `unit-tasks-xdist-3-macos`. A slug re-run
after a fix takes a suffix (`unit-tasks-xdist-2-ubuntu-2`) and its own
entry, as the `e1-release-guard-macos-*` slugs did.

All four slugs share one base: the main@origin commit fixed before the
first push, containing PP-1083's merge, recorded in all four entries and
passed as `--base` to every push.

Preconditions for the first push, each passed back if unmet: the user has
answered whether this is a gate change; main contains PP-1083's merge; and
the user has said how a slug rejected only by a sibling lane's task
regression is decided (see Phase 2's falsifier).

Each phase that is raised as its own pull request has `mise run` exit 0
locally first, and the user merges it. Phases 1 and 2 may instead travel in
Phase 3's pull request.

## Phase 1: Pin the reader on the lane's id shapes under xdist

### Overview

The lane has class-based tests (`test_build.py::TestCompilingBuilds::...`)
and parametrised ids with spaces; the xdist fixture covers neither, so the
reader's identical naming in both modes holds only by inspection. Pin it
from a real xdist run.

### Changes Required:

#### 1. A captured xdist log with class-based and spaced ids

**File**: `tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-xdist-class-and-spaced-ids.txt`
**Changes**: Capture, from a throwaway `test_ids.py` in a scratch
directory, the real output of `uv run pytest test_ids.py -n 2 -v` over a
passing class-based test (`TestGroup::test_passes`), a failing class-based
test parametrised with an id holding a space (`TestGroup::test_fails[a b]`)
and a passing plain test (`test_plain`). One failure keeps the first
failing test deterministic. Clean it as its
siblings are cleaned (stamps, mise prefix and colour removed, the header's
paths replaced as `pytest-verbose-xdist.txt` replaces them), then commit it.

**File**: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`
**Changes**: The module docstring's fixture list gains the fixture, its
command and its three tests.

#### 2. Tests over it

**File**: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`
**Changes**: A test in `TestPytestVerbose` beside
`test_an_xdist_run_names_its_tests_after_the_worker` (`:72-82`), and one
case in `TestTheFirstFailingTest`'s parametrisation (`:440-470`). They are characterisation tests and
pass on first run; before committing, each is seen to fail once against a
deliberately wrong expected value, and the commit says they characterise.

```python
    def test_an_xdist_run_names_class_based_and_spaced_ids_by_node_id(self):
        report = _report(
            RunnerFormat.PYTEST_VERBOSE, "pytest-verbose-xdist-class-and-spaced-ids.txt"
        )

        assert sorted(report.tests) == [
            "test_ids.py::TestGroup::test_fails[a b]",
            "test_ids.py::TestGroup::test_passes",
            "test_ids.py::test_plain",
        ]
        assert report.runner_reported_run == 3
```

```python
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-xdist-class-and-spaced-ids.txt",
                "test_ids.py::TestGroup::test_fails[a b]",
            ),
```

Ids holding ` - ` are left out on purpose: the short-summary pattern
(`runner_reports.py:450-452`) cuts them at the first ` - `, serially and
under xdist alike. Five of the lane's ids hold one. That is an existing
reader defect independent of this change, and a fix is a `tasks/` change,
so it is passed back rather than made here.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests pass:
      `mise run test:unit:tasks --filter 'xdist and test_runner_reports'`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification:

- [ ] The fixture log is real pytest-xdist 3.8.0 output, not hand-written:
      its header names `xdist-3.8.0` and `2 workers`.

---

## Phase 2: Record the hypotheses and the local before-and-after

### Overview

PP-1014's loop records each hypothesis, its predicted saving and its
falsifier before the experiment. Write the four Iteration entries, with the
local measurements as their first evidence, before any slug is pushed.

### Changes Required:

#### 1. Local measurements

Run at the base commit, on the implementer's machine, each once, and keep
the logs outside the repository:

- `uv run pytest tests/unit/tasks -v` (serial)
- `uv run pytest tests/unit/tasks -n 2 -v` and `-n 3 -v`
- `mise run test:unit` as it is, then with the lane command at `-n 2` and at
  `-n 3` in a scratch working copy, so the lane runs beside its six sibling
  lanes: record each `test:unit:tasks` `Finished in` line and the roll-up's
  wall time.

Also time `uv run pytest tests/unit/tasks --collect-only -q` (each
worker's collection cost), and read each xdist log's last line per worker
for the tail one worker runs alone. These local figures are plumbing and
correctness evidence only: a 16-core machine reproduces neither the
runners' CPU contention nor the floor, so the predictions below come from
the CI figures, not from them.

Compare outcomes, not only names, between the serial and each xdist log,
with a throwaway script kept outside the repository, since the CI timing
tool's reader names no skipped test and keeps no outcome:

```python
import re
import sys
from pathlib import Path

SERIAL = re.compile(
    r"(?P<id>\S.*?) (?P<outcome>PASSED|FAILED|SKIPPED|ERROR)"
    r"(?: \(.*\))?\s+\[ *\d+%\]"
)
PARALLEL = re.compile(
    r"\[gw\d+\] \[ *\d+%\] "
    r"(?P<outcome>PASSED|FAILED|SKIPPED|ERROR) (?P<id>\S.*)"
)


def outcomes(path):
    found = {}
    for line in Path(path).read_text().splitlines():
        text = re.sub(r"^\[(?!gw\d+\])[\w:-]+\] ", "", line.strip())
        match = SERIAL.fullmatch(text) or PARALLEL.fullmatch(text)
        if match:
            found[match["id"]] = match["outcome"]
    return found


serial, parallel = (outcomes(p) for p in sys.argv[1:])
print(len(serial), len(parallel))
print(sorted(set(serial.items()) ^ set(parallel.items())))
```

An empty difference means the same node IDs with the same outcomes.
Before relying on it, run it once over the committed
`pytest-verbose.txt` and `pytest-verbose-xdist.txt` fixtures, which hold
the same tests and must give an empty difference (at drafting it did,
and it gave an empty difference between the base's serial and `-n 3`
logs, 13,080 tests each). A serial test whose
line is split by output that escaped capture is not matched; any count
mismatch against the summary line is checked by hand.

#### 2. Iteration entries

**File**: `meta/measurements/PP-1014-experiment-ledger.md`
**Changes**: Four entries under `## Iterations`, from the Iteration template,
one per slug. Every field filled; fields not yet known say `pending`.

- **Loop or stage**: Stage 1, tuning what exists (PP-1041's
  `test:unit:tasks` slice, PP-1108).
- **Hypothesis**: Running `test:unit:tasks` across `<N>` xdist workers
  divides its serial time across the runner's CPUs, which it now leaves
  idle for most of the job once the shorter lanes finish, so the
  `Run unit tests` job, whose wall the lane sets, finishes sooner.
- **Predicted saving**, per stratum, for the `job:<slug> / <os>` figure.
  The job ends with the later of the lane and the `test:unit:cli` then
  `test:unit:frontend` chain; the chain itself rises under the workers'
  contention, predicted at up to 15% on ubuntu and 25% on macOS, which the
  decision rule judges as task regressions.
  - ubuntu fast class: the chain goes from about 365–400 s to about
    420–460 s. `-n 2` brings the lane to about 420–450 s, level with it, so
    the job ends at about 450–470 s: a saving of at least 150 s, at most
    about 340 s. `-n 3` brings the lane to about 290 s, below the chain, so
    the job is chain-bound and `-n 3` gains little over `-n 2`.
  - ubuntu slow class: the same proportions of its 1,060 s lane, the chain
    read from the base's slow-class runs before the entry is written.
  - macOS (one uncalibrated class, 3 CPUs): the chain goes from about
    740–825 s to about 925–1,030 s. `-n 2` brings the lane to about 735 s or
    more, below it, so the job is chain-bound at about 925–1,030 s: a
    saving of at least 300 s, at most about 545 s. `-n 3` is chain-bound
    too, and its extra contention may lengthen the chain.
- **Falsifier**: in any judged class, the candidate's job median is not
  below the baseline's minimum (within noise or rejected), or the measured
  job saving is below that stratum's predicted lower bound, or any task
  figure regresses under the decision rule (more than 5% and more than
  2 s), or any lane's test count falls, or any candidate task fails. A
  rejection by a sibling lane's task regression alone, with the job
  accepted, is decided by the user, as `release-guard-canary-macos-3`'s
  was; how is asked before the first push.
- **Experiment slug**, **Base commit**: the slug and main's commit at push.
- Notes: the base's per-lane task medians that set the floor, the local
  figures from step 1 labelled as plumbing evidence, the push command, the
  runs each slug is expected to need (ubuntu slugs first, at least 10 runs
  for each macOS slug, one macOS job at a time, against the 60-a-day cap),
  and that the count is judged against this job's lane mix at this base, so
  a later change to the job's lanes re-judges it.

If the user rules the change a gate change, a Gate change entry from the
ledger's template is written in the same commit.

The predictions are recorded before the push and not revised after it.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run build-system:check` passes (the ledger is not linted, so
      this only confirms nothing else moved).

#### Manual Verification:

- [ ] Serial and each xdist local run name the same node IDs with the same
      outcomes.
- [ ] Each of the four entries has every template field, its hypothesis,
      predicted saving and falsifier filled, and `pending` only in fields
      the experiment fills.
- [ ] The commit holding the entries is an ancestor of every slug's
      candidate.

---

## Phase 3: Run the lane under xdist, choose the count, raise the change

### Overview

Red-green the lane command at `-n 2`, add a sibling candidate at `-n 3`,
push the four slugs within the experiment budget, judge them, choose the
count, document the lane's new property, and raise the pull request.

### Changes Required:

#### 1. Red: pin the lane at two workers

**File**: `tests/unit/tasks/test_pytest_lanes.py`
**Changes**: The `test:unit:tasks` entry (`:42-45`) pins
`"uv run pytest tests/unit/tasks -n 2 -v"`.
`test_an_unfiltered_lane_runs_its_command_unchanged[test:unit:tasks]` fails.

#### 2. Green: run the lane at two workers

**File**: `tasks/test/unit.py`
**Changes**: `build_system` runs the pinned command.

```python
    run_pytest_lane(
        context,
        "uv run pytest tests/unit/tasks -n 2 -v",
        mise_task="test:unit:tasks",
        filter_=filter_,
    )
```

The filtered and exit-code tests in `test_pytest_lanes.py` (`:85-137`) pass
unchanged: `-k` is still last and exit code 5 still means nothing selected.

#### 3. The three-worker candidate

A sibling pair of revisions on top of step 2, red then green: the pin to
`-n 3`, seen failing, then the command. It is an experiment candidate
only; it merges only if `-n 3` is chosen, in place of step 2's pair.

#### 4. Check the filter contract under xdist

```bash
mise run test:unit:tasks --filter 'ci_experiment or build_measurement'
uv run pytest tests/unit/tasks -k 'ci_experiment or build_measurement' \
  --collect-only -q
mise run test:unit:tasks --filter 'no_test_is_named_like_this'
```

Save the first run's log and the second's output: the node IDs the first
names (passed, failed or skipped, read with Phase 2's script) equal the
IDs the second collects. The third exits non-zero with
`--filter 'no_test_is_named_like_this' selected no tests`.

#### 5. Push the slugs

For each count, from the commit holding its candidate and the ledger
entries, after checking the pause rule and budget (`tasks/README.md:2378-2416`),
with `<base>` the one commit fixed for all four slugs:

```bash
mise run ci-experiment:push -- --slug unit-tasks-xdist-2-ubuntu \
  --base <base> --candidate <n2-commit> --job test-unit \
  --os ubuntu-latest --measured-lane test:unit:tasks
nohup mise run ci-experiment:push -- --slug unit-tasks-xdist-2-macos \
  --base <base> --candidate <n2-commit> --job test-unit \
  --os macos-latest --measured-lane test:unit:tasks \
  > "$SCRATCH/unit-tasks-xdist-2-macos.log" 2>&1 &
```

`$SCRATCH` is a directory outside the repository, so jj never snapshots a
push log. A push that stops with exit 75 (runner shortage) is re-run once the queue
clears, never in a loop; a gate rejection is read before any re-run; the
README's **Emergency stop** (`tasks/README.md:2637`) halts every push and
experiment run.

and the same for `-n 3`. Top up with `ci-experiment:push -- --slug <slug>`
until every class to be judged has at least 5 counted repetitions per arm,
within the cap; ubuntu first, macOS one job at a time. List the counting
runs with `ci-experiment:runs`.

#### 6. Judge each slug

```bash
mise run measure:compare-ci -- --baseline <runs> --candidate <runs> \
  --os ubuntu --figure 'job:unit-tasks-xdist-2-ubuntu / ubuntu-latest'
mise run measure:compare-ci -- --baseline <runs> --candidate <runs> \
  --os macos --cpus 3 --figure 'job:unit-tasks-xdist-2-macos / macos-latest'
```

Record in each entry the runs per arm, any re-runs and `--set-aside` IDs,
the verdict, each class's runs per arm and the calibration sha256, and the
measured saving. Also record the `task:<slug> / <os>/test:unit:tasks`,
`/test:unit:cli` and `/test:unit:frontend` medians, so the entry says which
chain ended the job in each arm; these go in the entry's Notes, with the
gap between the first and last worker's final `[gwN]` line read from one
candidate log per OS, the tail as the runners see it.

Stop rules, each passed back rather than worked around:

- A candidate repetition fails a `test:unit:tasks` test. If the test is
  one of PP-1024's known serial flakes, ask whether its fix becomes a
  prerequisite. Otherwise reproduce it locally under `-n 2` beside
  `mise run test:unit`; fix it only if the fix isolates shared state
  without changing what the test asserts, as a separate red-green commit;
  the fixed candidate is pushed as a suffixed slug whose own Iteration
  entry is committed in an ancestor of it first, and the ruled-out slug's
  entry records why it closed. The fix goes under both counts'
  candidates, and an already-judged slug of the other count is re-pushed
  as a suffixed slug on the fixed tree, so both counts are judged on the
  same tree. If the failure needs any remedy
  Requirement 3 reserves, stop. `shared/test_ports.py`'s bind race falls
  under the same rule.
- A verdict is rejected for a reason other than a failure (a job or task
  regression, a fallen count), no count is accepted on both OSes, the
  classes or OSes disagree on the faster count, or a class is judged for
  one count's slug only: pass back with the figures.
- A slug ruled out for any other cause (a baseline failure in the
  measured lane, a candidate failure in a sibling lane such as a
  `test:unit:cli` timing test, a timeout): pass back with the failing task
  and test before any new slug is started, so no slug is re-pushed until
  it passes.
- Three consecutive slugs within noise: stop and report, as PP-1014's
  stopping rules require.
- A `test:unit:tasks` failure in the pull request's own runs is read and
  reported to the user before any re-run. The merge watch would re-run it
  as a flake whatever failed (see step 10), so this pull request is not
  left to it unattended; that is passed back.
- The budget or the pause rule leaves a class too thin: wait, never pool.

#### 7. Identity across the arms

For the chosen slugs, compare the lane identities (passed and failed node
IDs) of every baseline repetition with every candidate repetition's, from
the saved records, and each repetition's skipped count from its summary
line, and the skipped node IDs read from one saved log per arm with
Phase 2's script. The identities must be identical, apart from Phase 1's
tests if Phase 1 is not yet on main, and the skipped IDs the same; "no
failed candidate task" comes from the verdict.

#### 8. Choose the count

Apply PP-1108's Requirement 2: only a count accepted on both OSes is
eligible; one eligible count is chosen outright; between two, the one with
the lower candidate median in every class judged for both on ubuntu and in
macOS's one class, with each class's medians and spreads recorded beside
the choice. A class judged for one slug only is passed back. Keep that
count's strings; abandon the other revision.

#### 9. Document the lane's property

**File**: `tasks/README.md`
**Changes**: A short subsection under "Conventions (learn once)", after
"Running a subset of tests":

```markdown
### Parallel pytest lanes

`test:unit:tasks` runs its tests across <N> pytest-xdist workers (`-n <N>`,
set in its command in `tasks/test/unit.py` and pinned by
`tests/unit/tasks/test_pytest_lanes.py`), and
`test:integration:dev` across `-n auto`. A test in either lane runs in a
worker process beside others and in no fixed order, so it keeps its state
under `tmp_path` or behind `monkeypatch`, binds no fixed port, and reads no
other test's output. The unit lane's count is fixed, not `auto`, so a
developer's many-core machine runs the same distribution as the 3- and
4-CPU runners.
```

#### 10. Local green and the pull request

- `mise run` exits 0.
- Ten consecutive `mise run test:unit` runs pass the lane.
- An xdist and a serial run of the change's commit
  (`mise run test:unit:tasks` and `uv run pytest tests/unit/tasks -v`)
  give the same node IDs with the same outcomes, by Phase 2's script.
- The merge watch: take the serial and the xdist local logs, make a copy
  of each in which one test named in `$flaky` (for example
  `test_the_build_stamps_lines_in_arrival_order`) is shown failing, and run
  the watch's own `grep -Eq "$flaky"` over all four. All four match,
  unedited ones included, because `-v` prints a passing line for each
  flaky name in the lane. Quote that in the pull request description:
  serial and xdist logs give the same answer, the watch cannot tell a real
  unit-job failure from a flake either way, and it has no reader naming a
  failing node ID. Both are passed back to the user.
- Raise the pull request, whose description states each slug's verdict and
  measured saving per class, and links the Iteration entries.
- Once the pull request's own runs complete, fetch pull-request heads as
  `tasks/README.md:1896-1912` describes for a jj workspace, then run
  `mise run measure:check-coverage -- --run <pr-run>` over its last run and
  record the result in the chosen entries' Notes; it must list no missing
  reference, no missing check and no fallen lane count. Experiment runs are
  listed apart by the check, so the pull request's run carries the
  criterion, as the Notes say. The run given must qualify; if its macOS
  job drew a runner that does not, name a later qualifying run. While
  PP-1095 (draft) leaves about 155 baseline references per OS of this
  lane missing from earlier ordinary commits, the check lists them for
  this run too; the criterion is then judged, as PP-1022's was, by the
  missing set for `test:unit:tasks` being the same as over a base run and
  holding no reference this change touched. That reading is passed back.

### Success Criteria:

#### Automated Verification:

- [ ] Red then green: `mise run test:unit:tasks --filter 'test_pytest_lanes'`
      fails after step 1 and passes after step 2.
- [ ] `mise run check` passes.
- [ ] `mise run` exits 0.
- [ ] The filter commands in step 4 behave as stated.
- [ ] `measure:compare-ci` gives accepted for the chosen count on ubuntu (in
      every judged class) and macOS, with no fallen lane count and no
      failed candidate task; or the user's recorded decision on a rejection
      by sibling-lane task regression alone settles it.
- [ ] `measure:check-coverage` over the PR's last qualifying run lists
      nothing missing for `test:unit:tasks` on either OS beyond the base's
      own missing set, pending PP-1095.

#### Manual Verification:

- [ ] The diff touches only `tasks/test/unit.py`,
      `tests/unit/tasks/test_pytest_lanes.py`, `tasks/README.md` and the
      ledger, plus Phase 1's fixture and tests if they travel here, and any
      isolation fix recorded under the stop rules.
- [ ] The diff adds no skip, xfail, deselection, retry, rerun or flaky
      marker, no `xdist_group` or other `--dist`, no clock injection, no
      changed wall-clock threshold, and removes or renames no test.
- [ ] Ten consecutive `mise run test:unit` runs passed the lane.
- [ ] The identity comparison in step 7 shows no difference.
- [ ] The PR description states the measured effect and quotes the merge
      watch check.
- [ ] The local roll-up runs are not cited as evidence of runner
      behaviour; the CI repetitions are.
- [ ] The README's count matches the pinned command.

---

## Phase 4: The post-merge comparison

### Overview

After the user merges, compare the next 8 qualifying `main.yml` runs per OS
with the 8 before the merge, and close the iteration.

### Changes Required:

#### 1. Compare

```bash
mise run measure:compare-ci -- --baseline <8 runs before> \
  --candidate <8 runs after> --os ubuntu --qualifying-only \
  --figure 'job:Run unit tests (ubuntu-latest)'
mise run measure:compare-ci -- --baseline <8 runs before> \
  --candidate <8 runs after> --os macos --cpus 3 --qualifying-only \
  --figure 'job:Run unit tests (macos-latest)'
```

The runs on each side are qualifying `main` push runs, named by ID. A
class too thin after 8 runs a side is recorded as too few runs, never
pooled; extending the window by named runs is passed back. Name
in the comparison any merge inside the window that changes this lane's
slowest files (the source analysis's options 1 and 2, PP-1024).

#### 2. Watch for new failures

Across every `main.yml` run in the window, qualifying or not, and every
re-run attempt of `Run unit tests` on pull-request runs in the window,
count the jobs with a failed task, by task and failing test, against the
same span before the merge. A failure that is not one of PP-1024's
known serial flakes, in this lane or a sibling, is reported to the user at
once with a revert proposed, without waiting for the timing comparison.

#### 3. Record

**File**: `meta/measurements/PP-1014-experiment-ledger.md`
**Changes**: The chosen count's entries get the post-merge comparison with
each side's runs per speed class, each stratum's measured saving set
against its recorded prediction, the failure count from step 2, and status
`complete`. A regression is
recorded as a post-merge shortfall and a revert is proposed to the user.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] Both comparisons are recorded with their runs per class and against
      the predictions.
- [ ] No `test:unit:tasks` failure outside PP-1024's known flakes in the
      window, or one reported with a revert proposed.
- [ ] Any regression is recorded as a shortfall with a revert proposed.

---

## Testing Strategy

### Unit Tests:

- `test_pytest_lanes.py` pins the lane command, red before green.
- Phase 1's characterisation tests pin the reader on class-based and spaced
  ids under xdist.
- The existing filter, exit-code and reader tests stay green unchanged.

### Integration Tests:

- The whole lane under xdist is its own integration test: every CI
  repetition and the ten local roll-up runs.

### Manual Testing Steps:

1. Compare serial and xdist node IDs and outcomes locally (Phase 2, Phase 3
   step 10).
2. Run the three filter commands (Phase 3 step 4).
3. Compare identities across the experiment's arms (Phase 3 step 7).

## Performance Considerations

- Module-scoped fixtures, including two cargo shim builds
  (`test_manifest.py:46-48`, `test_signing.py:39-41`), rerun in each worker
  that receives their module; the cost is in the measured figures.
- On the 3-CPU macOS runner, three workers plus `test:unit:cli` exceed the
  CPUs; that is why `-n 2` is a candidate.
- Each worker collects all 13,080 tests; Phase 2 times collection.
- `--dist load` can leave one worker finishing a long test alone; Phase 2
  reads the tail locally. A large tail is noted for a later iteration, not
  changed here (`--dist worksteal` would be the user's decision).

## Migration Notes

Rollback is one revert of the lane command, its pin and the README
subsection (whose count is changed with the command on any retune), keeping any isolation fixes, which hold serially too. It is a
CI change, so it goes as a pull request for the user to merge, with the
shortfall recorded in the Iteration entry.

## References

- Work item: `meta/work/PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers.md`
- Research: `meta/research/codebase/2026-12-29-PP-1108-running-the-build-system-unit-tests-under-xdist.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md` (templates;
  `release-guard-canary-ubuntu`, `release-guard-canary-macos-3` as worked
  examples)
- Similar implementation: `tasks/test/integration.py:116`
- Experiment workflow: `tasks/README.md:2162-2600`; decision rule
  `tasks/README.md:1354-1396`; coverage `tasks/README.md:1811-1912`
