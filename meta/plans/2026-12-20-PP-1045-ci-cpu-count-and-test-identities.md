---
type: "plan"
id: "2026-12-20-PP-1045-ci-cpu-count-and-test-identities"
title: "CI CPU-Count Reporting and Test-Lane Identities Implementation Plan"
date: "2026-12-20T17:41:32+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1045"
parent: "work-item:PP-1045"
derived_from: ["codebase-research:2026-12-20-PP-1045-ci-cpu-count-and-test-identities"]
tags: ["build-system", "ci", "measurement"]
revision: "11514179a664e91be324ae0a5f083603e03b5f79"
repository: "accelerator"
last_updated: "2026-12-20T17:41:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# CI CPU-Count Reporting and Test-Lane Identities Implementation Plan

## Overview

Make every job in `main.yml` (and every future `ci-experiment/**` workflow)
print the contract line `logical CPUs (psutil): <n>` before it runs any other
mise task, pinned by a workflow invariant; and make every `test:*` lane name
each test it executes, by switching the Vitest lane to the `verbose` reporter,
the two Playwright lanes to the `list` reporter, and making each of
`test:unit:visualiser`'s two `cargo test` passes identifiable in its output.
Nothing is removed, skipped or retried differently: every lane runs exactly the
tests it runs today.

Two pull requests are expected: the CPU-count change (Phase 1) and the
test-identity changes (Phases 2–4). Phase 5 is the post-merge CI verification
that closes the work item.

## Current State Analysis

- `host:cpu-counts` (`tasks/host.py:15-30`, `mise.toml:887-890`, depends on
  `deps:install:python`) prints four lines, one of them
  `logical CPUs (psutil): <n>`. Only `test-unit` (`main.yml:89-90`) and
  `test-integration` (`main.yml:186-187`) run it; the guard is by step *name*
  in those two jobs only (`tests/unit/tasks/test_workflows.py:747-776`).
- Three jobs set up no toolchain: `ci-passed`, `approve-release`,
  `deploy-docs` — all on `ubuntu-latest`, bash default shell.
- No workflow has a `ci-experiment/**` push trigger yet; PyYAML parses `on`
  as `True`.
- Two existing tests assume the toolchain-less jobs' current shape:
  `_run_gate` unpacks `ci-passed`'s single step (`test_workflows.py:864-872`)
  and `test_deploy_docs_runs_no_build_commands` asserts the job's joined
  `run:` text is empty (`test_workflows.py:611-617`).
- `check-architecture` runs `mise run deps:install:nightly` before rust-cache
  (`main.yml:563-565`). The rust-cache rule set
  (`tests/unit/tasks/rust_cache_rules.py`) inspects tasks reached before
  rust-cache only for the nightly install (`TOOLCHAIN_INSTALLED_LATE`), and
  `_unscanned_module_findings` only for reach into `tasks.measure`;
  `host:cpu-counts` → `tasks.host` touches neither. `PINS_NEEDED_BY_TASK`
  (`tests/unit/tasks/shared/test_cache_pins.py:35-42`) has no entry for
  `host:cpu-counts` or `deps:install:python`.
- Test lanes: pytest (`-v`), nextest, `cargo test` and node `--test` TAP lanes
  already name passing tests. Vitest (`tasks/test/unit.py:62-73`) uses the
  `default` reporter, which does not; Playwright (`tasks/test/e2e.py`) has no
  reporter configured, so it prints `dot` under `CI` (and always in the docker
  lane, which forces `CI=1`).
- `test:unit:visualiser` runs the lib tests twice under two feature sets
  (`tasks/test/unit.py:28-57`); tests compiled in both are named twice with
  nothing in the log distinguishing the passes but a binary hash.
- Retries: nextest retries four `fetch_doi` tests (`cli/.config/nextest.toml`),
  the docker Playwright config has `retries: 1`. Each attempt is printed.
- Zero-tests detection (`tasks/test/filters.py`): Vitest parses the
  `Tests …` summary line (`vitest_tests_run`), Playwright looks for the
  substring `No tests found` in the failed run's stdout+stderr.
- Commands are pinned exactly in `tests/unit/tasks/test_cargo_and_node_lanes.py`
  and `tests/unit/tasks/test_e2e_docker.py`.

## Desired End State

- Every job in `main.yml` has a step named `Report the runner's CPU counts`
  whose `run` is either `mise run host:cpu-counts` (jobs that set up mise,
  placed straight after the mise-action step) or
  `echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"` (jobs that do
  not, as their first step).
- `tests/unit/tasks/test_workflows.py` fails if any job of `main.yml` or of a
  workflow with a `ci-experiment/**` push trigger lacks such a step ahead of
  every step running another mise task.
- A unit test proves both forms print a line matching
  `logical CPUs \(psutil\): (\d+)` with the same count as `psutil.cpu_count()`
  on whichever OS runs it (ubuntu and macOS in CI).
- `test:unit:frontend` runs `vitest run --reporter=verbose`; both Playwright
  lanes run with `--reporter=list`; the filter selection stays the trailing
  tokens; zero-tests detection is pinned against captured real output of the
  new reporters.
- Each libtest lane prints `libtest pass: <feature-set>` before each
  `cargo test` pass, so (pass, test path) is unique within the lane.
- The identity rule is recorded: a test is identified once per test, attempts
  collapsed; libtest tests are identified by pass and test path.

### Key Discoveries:

- `tests/unit/tasks/mise_task_graph.py:58-63` — `tasks_run_by(job)` already
  parses `mise run <task>` from steps; reuse it for "runs another task".
- `tests/unit/tasks/workflow_model.py` — the house place for workflow helpers
  (`steps_of`, `index_of_step_using`, `MISE_ACTION`).
- `tests/unit/tasks/rust_cache_rules.py` + `workflow_model.py` show the split
  of rule logic into a test-support module with the tests in a `test_*.py`.
- `tasks/test/filters.py:142-147` — `command_line` and `npm_script_options`
  compose npm-script arguments; the reporter flag joins the selection inside
  `npm_script_options(...)`.
- The shell form contains `: ` and must be single-quoted in YAML.

## What We're NOT Doing

- Not changing any retry setting (nextest `retries = 2`, Playwright
  `retries: 1`): that would alter the tests. Attempts are collapsed by
  identity instead, and PP-1020's reader de-duplicates them.
- Not merging or removing either `test:unit:visualiser` pass, and not changing
  which tests either runs.
- Not configuring reporters in `vite.config.ts`, `playwright*.config.ts`,
  `package.json` or the workflow; the reporter is chosen in the tasks.
- Not adding CPU-count steps to `runtime-pin-guard.yml` (schedule/dispatch
  only, outside the invariant's scope).
- Not building PP-1020's reader. Any lane other than Playwright, Vitest and
  `test:unit:visualiser` found non-compliant in verification is split into a
  follow-up work item, not fixed here.

## Implementation Approach

The CPU-count contract is modelled once, in a test-support module beside
`workflow_model.py`, and used by both the workflow invariant and the line
tests, so the contract has a single definition. Workflow edits follow from the
failing invariant. The reporter work starts with an empirical phase that
captures real output of the new reporters into fixtures and pins zero-tests
detection against them, so the switch in Phase 3 is made under that safety
net.

---

## Phase 1: Every job reports its CPU count

### Overview

Introduce the CPU-count contract and the workflow invariant (red), add the
step to every job (green), and adapt the two tests that assumed the old shape
of `ci-passed` and `deploy-docs` without weakening them. Mergeable alone as
the CPU-count pull request.

### Changes Required:

#### 1. The CPU-count contract

**File**: `tests/unit/tasks/cpu_count_report.py` (new)

```python
import re
from collections.abc import Mapping
from pathlib import Path

import yaml

from tests.unit.tasks.mise_task_graph import tasks_run_by
from tests.unit.tasks.workflow_model import steps_of

LOGICAL_CPUS_LINE = re.compile(r"logical CPUs \(psutil\): (?P<count>\d+)")
HOST_TASK = "host:cpu-counts"
HOST_TASK_FORM = f"mise run {HOST_TASK}"
SHELL_FORM = 'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'
CI_EXPERIMENT_BRANCHES = "ci-experiment/**"
MAIN_WORKFLOW = "main.yml"


def reports_cpu_counts(step: Mapping) -> bool:
    return step.get("run", "").strip() in {HOST_TASK_FORM, SHELL_FORM}


def runs_another_task(step: Mapping) -> bool:
    return any(task != HOST_TASK for task in tasks_run_by({"steps": [step]}))


def reports_before_any_other_task(job: Mapping) -> bool:
    for step in steps_of(job):
        if reports_cpu_counts(step):
            return True
        if runs_another_task(step):
            return False
    return False


def jobs_without_an_early_cpu_count_report(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if not reports_before_any_other_task(job)
    )


def is_ci_experiment_workflow(workflow: Mapping) -> bool:
    push = (workflow.get(True) or {}).get("push") or {}
    return CI_EXPERIMENT_BRANCHES in (push.get("branches") or [])


def workflows_held_to_the_cpu_count_report(directory: Path) -> list[Path]:
    experiments = [
        path
        for path in sorted(directory.glob("*.y*ml"))
        if is_ci_experiment_workflow(yaml.safe_load(path.read_text()))
    ]
    return [directory / MAIN_WORKFLOW, *experiments]
```

#### 2. Tests (written first, red)

**File**: `tests/unit/tasks/test_host_cpu_counts.py`

- `test_the_logical_cpus_line_meets_the_contract`: the host task's report
  contains a line matching `LOGICAL_CPUS_LINE` whose count equals
  `psutil.cpu_count()` (real psutil, stubbed Node).
- `test_the_shell_form_meets_the_contract_with_the_same_count`: run
  `["bash", "-c", SHELL_FORM]` via `subprocess.run`, assert the output matches
  `LOGICAL_CPUS_LINE` and the count equals `psutil.cpu_count()`. This runs in
  `test:unit:tasks` on both the ubuntu and the macOS `test-unit` legs, so CI
  checks the two forms agree on each OS's GitHub-hosted runner.

**File**: `tests/unit/tasks/test_workflows.py`

- Parametrised over `workflows_held_to_the_cpu_count_report(REPO_ROOT /
  ".github/workflows")` (never empty: it always holds `main.yml`), ids by
  file name: `test_every_job_reports_its_cpu_count_before_any_other_task`
  asserts `jobs_without_an_early_cpu_count_report(workflow) == []`.
- `test_a_job_without_mise_reports_with_the_shell_form`: for every job in
  `main.yml`, the first CPU-count step is `HOST_TASK_FORM` only when a
  mise-action step precedes it, and `SHELL_FORM` otherwise (so the host form
  can never run where mise is absent).
- Breakages, each on `copy.deepcopy(wf)`, expecting exactly the broken job to
  be named:
  - `_drop_the_cpu_count_report(jobs)`: remove the CPU-count step from
    `check-cli`; expect `["check-cli"]`.
  - `_report_after_another_task(jobs)`: move `check-cli`'s CPU-count step to
    just after its first step that `runs_another_task`; expect
    `["check-cli"]`.
- `test_a_ci_experiment_workflow_is_held_to_the_cpu_count_report(tmp_path)`:
  write `main.yml` (copied) and `experiment.yml` with
  `on: {push: {branches: ["ci-experiment/**"]}}` and one job running
  `mise run test:unit` with no CPU-count step into `tmp_path`; assert
  `experiment.yml` is among `workflows_held_to_the_cpu_count_report(tmp_path)`
  and `jobs_without_an_early_cpu_count_report` names its job.
- `test_a_workflow_without_the_experiment_trigger_is_not_held`: the real
  `runtime-pin-guard.yml` is not selected.
- Replace `test_the_job_reports_its_cpu_counts_before_the_tests` and
  `test_the_cpu_count_report_is_the_host_task` (`:762-776`): the invariant
  and the shell-form test assert the same for `test-unit` and
  `test-integration` (the CPU-count step precedes `mise run test:unit` /
  `test:integration`, and is the host task because mise is set up), and for
  every other job. `_CPU_COUNT_REPORT` and `_TEST_RUN_BY_JOB` go with them if
  nothing else uses them; `_step_index` stays.
- `_run_gate`: select the gate step by name instead of unpacking a single
  step, keeping the test executing the real gate script:

```python
_GATE_STEP = "Require every check to have succeeded"


def _run_gate(wf, results):
    job = wf["jobs"][GATE_JOB]
    step = job["steps"][_step_index(job, _GATE_STEP)]
    ...
```

- `test_deploy_docs_runs_no_build_commands`: assert the job's only `run:`
  command is the CPU-count shell form — stricter than "only the shell form is
  allowed", and still forbidding any build command:

```python
def test_deploy_docs_runs_no_build_commands(wf):
    job = wf["jobs"][DOCS_DEPLOY_JOB]
    commands = [step["run"].strip() for step in job["steps"] if "run" in step]
    assert commands == [SHELL_FORM], (
        "deploy-docs must only report its CPU count and run "
        "configure-pages/deploy-pages on the uploaded artifact, never build "
        "commands"
    )
```

#### 3. Workflow (green)

**File**: `.github/workflows/main.yml`

- In every job that uses `jdx/mise-action` and lacks the step, insert
  directly after the mise-action step:

```yaml
      - name: Report the runner's CPU counts
        run: mise run host:cpu-counts
```

  Jobs: `test-e2e`, `test-visual-regression`, `check-build-system`,
  `check-visualiser-server`, `check-cli`, `check-supply-chain`,
  `check-architecture`, `check-attribution`, `check-visualiser-frontend`,
  `check-measure-harness`, `check-docs`, `assemble-runtime`, `smoke-runtime`,
  `prerelease`, `release`, `build-docs`. `test-unit` and `test-integration`
  keep their existing step.
- `check-architecture`: the step goes after mise-action and before the
  comment block and `Install the nightly toolchain` step, so the comment stays
  with the step it explains.
- `ci-passed`, `approve-release`, `deploy-docs`: insert as the first step:

```yaml
      - name: Report the runner's CPU counts
        run: 'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'
```

No job, `needs`, `if`, permission or required check changes.

### Success Criteria:

#### Automated Verification:

- [ ] New tests fail before the workflow edit: `mise run test:unit:tasks --filter "cpu_count or experiment or deploy_docs or gate"`
- [ ] Workflow invariants pass after it: `mise run test:unit:tasks --filter "test_workflows or test_host_cpu_counts"`
- [ ] Rust-cache rules still hold with the new step before rust-cache in `check-architecture`: `mise run test:unit:tasks --filter "rust_cache or cache_pins"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror: `mise run`

#### Manual Verification:

- [ ] `mise run host:cpu-counts` and `bash -c 'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'` print the same count locally.
- [ ] Reading the diff: every `main.yml` change is an added `Report the runner's CPU counts` step; the set of jobs and `ci-passed`'s `needs` are unchanged.
- [ ] On the PR's CI run, each started job's log shows `logical CPUs (psutil): <n>`.

---

## Phase 2: Verify the reporters empirically and pin zero-tests detection

### Overview

Before changing any lane, install the frontend dependencies through the repo's
own tasks, run the lanes with the candidate reporters, confirm each names every
test once with a summary count, and capture trimmed real output as fixtures.
Pin `vitest_tests_run` and Playwright's "No tests found" detection against
those fixtures. Record the identity rules. Mergeable alone (tests, fixtures
and work-item text only).

### Changes Required:

#### 1. Empirical runs (no repository change)

Run from the workspace root, capturing to the scratchpad:

1. `mise run deps:install:node` then `mise run test:unit:frontend` (baseline
   count from the `Tests` summary).
2. `npm --prefix cli/visualiser/frontend run test -- --reporter=verbose | cat`
   (piped, so no TTY). Confirm: one line per executed test showing file and
   describe/title path; no test named twice; a `Tests  N passed` summary
   whose N equals both the baseline and the number of named tests (skipped
   tests excluded from both).
3. Same with `-t zzz-no-such-test`: confirm the summary is the
   all-skipped form and `vitest_tests_run` returns 0 on it.
4. `mise run build:server:dev build:frontend`, then the host Playwright run
   with the lane's environment and `CI=1`, piped:
   `CI=1 ACCELERATOR_VISUALISER_BIN=cli/target/debug/accelerator-visualiser E2E_HEALTH_PORT=<free port> npm --prefix cli/visualiser/frontend run test:e2e -- --reporter=list | cat`.
   Confirm one line per test result with project, file and title path, no
   in-place progress redraws, and an `N passed` summary equal to the number
   of named tests and to the `dot` run's count.
5. Same with `--grep zzz-no-such-test`: confirm a non-zero exit and that
   `No tests found` is in stdout or stderr.
6. If Docker is available, `mise run test:e2e:visualiser:docker` for the
   baseline count (the list-reporter docker run is verified in Phase 3).
7. Node TAP lanes: run `mise run test:unit:design-automation` and
   `mise run test:integration:design-automation`; confirm the top-level
   `ok N - <name>` points are unique within each lane. A non-unique lane is
   captured as a follow-up work item (`accelerator:create-work-item`), not
   fixed here.

If any expectation in steps 2–5 fails, stop and report: the reporter choice
must be revisited before Phase 3.

#### 2. Fixtures

**Directory**: `tests/unit/tasks/fixtures/test-reporters/` (new)

- `vitest-verbose-some-ran.txt`: a trimmed verbose run (a few test lines plus
  the real `Test Files`/`Tests` summary).
- `vitest-verbose-nothing-ran.txt`: the real summary of a run whose `-t`
  matched nothing.
- `playwright-list-no-tests.stdout.txt` / `.stderr.txt`: the real output of
  a `--grep` that matched nothing.

Keep ANSI codes exactly as captured (piped runs may or may not colour).

#### 3. Tests

**File**: `tests/unit/tasks/test_cargo_and_node_lanes.py`

- Extend the existing parametrisations: add the verbose fixtures to
  `test_a_filtered_frontend_run_with_no_test_names_the_lane` and
  `test_a_filtered_frontend_run_with_some_test_passes`.
- `test_a_filtered_playwright_run_that_finds_no_tests_names_the_lane`: add a
  case built from the captured list-reporter stdout/stderr alongside
  `_playwright_found_no_tests()`.

These pass against today's code (characterisation); they guard Phase 3.

#### 4. Identity rules recorded

**File**: `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`

- Requirements, "Test identities": replace "A retried test is named once"
  with "Names are unique per test, attempts collapsed: every attempt of a
  retried test carries the same name and counts as one test." Add "In a
  libtest lane, a test is identified by its pass (the `libtest pass:
  <feature-set>` line before it) and its test path."
- Matching wording in the fourth acceptance criterion.

**File**: `meta/work/PP-1020-build-the-ci-timing-tool.md`

- Under "Per lane", record that the reader de-duplicates attempts (nextest
  `TRY n` lines, Playwright `retry #n` lines) into one identity, and that
  libtest identities are `<feature-set>::<test path>` taken from the
  preceding `libtest pass:` line.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "frontend or playwright"` passes
- [ ] `mise run build-system:check`
- [ ] `mise run`

#### Manual Verification:

- [ ] Steps 2–5 observations recorded in the PR description (counts and a sample line per reporter).
- [ ] Any non-compliant node TAP lane has a follow-up work item.

---

## Phase 3: Vitest and Playwright lanes name each test

### Overview

Switch the three task-built commands to the naming reporters. Tests first.

### Changes Required:

#### 1. Tests (red)

**File**: `tests/unit/tasks/test_cargo_and_node_lanes.py`

- Rename `test_the_frontend_lane_runs_its_command_unchanged` to
  `test_the_frontend_lane_names_each_test_it_runs`; expect
  `[f"npm --prefix {FRONTEND} run test -- --reporter=verbose"]`.
- Filtered frontend: expect `[..."run", "test", "--", "--reporter=verbose",
  "-t", "copy text"]`.
- Rename `test_the_host_e2e_lane_runs_its_command_unchanged` to
  `test_the_host_e2e_lane_names_each_test_it_runs`; expect
  `[f"npm --prefix {FRONTEND} run test:e2e -- --reporter=list"]`.
- Host grep: expect the full argv ending `["--", "--reporter=list", "--grep",
  "kanban renders"]`.

**File**: `tests/unit/tasks/test_e2e_docker.py`

- `test_bash_payload_is_npm_ci_then_compare_without_locale_gen`: payload
  becomes `"npm ci && npx playwright test --config playwright.docker.config.ts --reporter=list --project visual-regression"`.
- The `--update-snapshots` and `--grep` placement tests are unchanged and must
  still pass (selection stays trailing).

#### 2. Lanes (green)

**File**: `tasks/test/filters.py`

```python
VITEST_REPORTER_NAMING_EACH_TEST = "--reporter=verbose"
PLAYWRIGHT_REPORTER_NAMING_EACH_TEST = "--reporter=list"
```

**File**: `tasks/test/unit.py` (`frontend`)

```python
result = context.run(
    command_line(
        f"npm --prefix {FRONTEND} run test",
        npm_script_options(
            command_line(VITEST_REPORTER_NAMING_EACH_TEST, selection.vitest())
        ),
    )
)
```

**File**: `tasks/test/e2e.py`

- `visualiser`: `npm_script_options(command_line(PLAYWRIGHT_REPORTER_NAMING_EACH_TEST, selection.playwright()))`.
- `docker_visual_command`: `pw` becomes
  `f"npx playwright test --config playwright.docker.config.ts {PLAYWRIGHT_REPORTER_NAMING_EACH_TEST} --project visual-regression"`.

### Success Criteria:

#### Automated Verification:

- [ ] Updated tests fail before the lane edits, pass after: `mise run test:unit:tasks --filter "frontend or e2e or playwright or docker"`
- [ ] Filter registry/help parity unchanged: `mise run test:unit:tasks --filter test_mise`
- [ ] `mise run build-system:check`
- [ ] `mise run` (runs both lanes through `default`)

#### Manual Verification:

- [ ] In the `mise run` log, `test:unit:frontend` and `test:e2e:visualiser` name each test once, and the named count equals the summary count.
- [ ] `mise run test:unit:frontend --filter zzz-no-such-test` and `mise run test:e2e:visualiser --filter zzz-no-such-test` each exit 1 with the lane's nothing-selected message.
- [ ] With Docker available, `mise run test:e2e:visualiser:docker` names each test, and its count equals the Phase 2 baseline.

---

## Phase 4: Each `test:unit:visualiser` pass is identifiable

### Overview

Model each `cargo test` run of a libtest lane as a named pass and print
`libtest pass: <feature-set>` before it, so a test's pass plus its path is
unique within the lane. The tests run are unchanged.

### Changes Required:

#### 1. Tests (red)

**File**: `tests/unit/tasks/test_cargo_and_node_lanes.py`

- `test_the_unit_visualiser_lane_names_each_pass_before_its_tests`: with
  `capsys` and a `context.run` side effect that prints a marker per call,
  assert stdout reads `libtest pass: dev-frontend`, first run's output,
  `libtest pass: embed-dist`, second run's output, in that order.
- `test_the_integration_visualiser_lane_names_its_pass`: one
  `libtest pass: dev-frontend` line precedes its run.
- Existing command-shape, filter-placement and counting tests stay unchanged
  and must still pass.

#### 2. Lanes (green)

**File**: `tasks/test/filters.py`

```python
@dataclasses.dataclass(frozen=True)
class LibtestPass:
    feature_set: str
    command: CargoCommand


def run_libtest_lane(
    context: Context,
    passes: Sequence[LibtestPass],
    *,
    mise_task: str,
    filter_: str | None,
    env: Mapping[str, str] | None = None,
) -> None:
    selection = selection_from(filter_)
    tests_run = 0
    for test_pass in passes:
        print(f"libtest pass: {test_pass.feature_set}", flush=True)
        result = run_cargo(
            context,
            _with_selection(test_pass.command, selection.libtest()),
            environment=env,
        )
        tests_run += libtest_tests_run(result.stdout)
    if selection.is_filtered and tests_run == 0:
        raise Exit(selection.nothing_selected(mise_task), code=1)
```

`flush=True` is needed so the line precedes cargo's echoed output when
stdout is a pipe.

**File**: `tasks/test/unit.py` — `visualiser` passes
`LibtestPass("dev-frontend", …)` and `LibtestPass("embed-dist", …)` with the
existing commands; update the docstring's numbered list to use the pass
names.

**File**: `tasks/test/integration.py` — `visualiser` passes
`[LibtestPass("dev-frontend", …)]`.

### Success Criteria:

#### Automated Verification:

- [ ] New tests fail first, then pass: `mise run test:unit:tasks --filter "visualiser or libtest"`
- [ ] `mise run test:unit:visualiser` still passes; its log shows both pass lines
- [ ] `mise run build-system:check`
- [ ] `mise run`

#### Manual Verification:

- [ ] In the `test:unit:visualiser` log, every `test <path> ... ok` line under one `libtest pass:` heading is unique, and the per-pass `test result:` counts equal those of the parent commit.

---

## Phase 5: Verify on CI and close

### Overview

Check the work item's CI-facing acceptance criteria against real runs of each
pull request and of `main` after merge.

### Steps

1. For each PR (CPU-count; test identities), take the CI run of its own
   commit and of its parent commit (re-run the parent if it has no run):
   `gh run list --commit <sha>`, `gh run view <id> --log > <scratch>/<sha>.log`.
2. CPU counts: every job that started and reached its CPU-count step prints a
   line matching `logical CPUs \(psutil\): (\d+)`, including failed jobs;
   compare a Linux and a macOS job's host and shell forms (the shell form runs
   on Linux only in CI; the macOS agreement is pinned by the Phase 1 unit test
   on the macOS `test-unit` leg).
3. Test identities: for every `test:*` leaf in the run, extract names by
   runner (pytest node IDs, nextest/libtest paths with the `libtest pass:`
   prefix, Vitest file/title paths, Playwright file/title paths, TAP points),
   collapse attempts, and assert the named count equals the summary's run
   count with skipped/ignored excluded from both.
4. Parent vs own commit: each lane's runner summary counts of tests run and
   skipped are identical; each single-check leaf still runs once; `main.yml`'s
   jobs and `ci-passed`'s `needs` differ only by the added steps.
5. Repeat step 2 on the first `main` run after the CPU-count PR merges.
6. Mark the work item's acceptance criteria and move it to done via
   `accelerator:update-work-item`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run` exits 0 on the final commit.

#### Manual Verification:

- [ ] Steps 2–5 hold for both PRs and the `main` run; findings recorded on the work item.

---

## Testing Strategy

### Unit Tests:

- CPU-count contract: both forms match the pattern and agree with psutil, on
  every OS that runs `test:unit:tasks`.
- Workflow invariant: passes on `main.yml` and every `ci-experiment/**`
  workflow; fails naming the job for a missing step, a step after another
  task, and an experiment workflow job without the step; does not select a
  workflow without the trigger.
- Toolchain-less jobs use the shell form; the gate script still executes and
  passes only when every check succeeded; `deploy-docs` runs nothing but the
  shell form.
- Reporter commands are pinned exactly, with the selection still trailing.
- Zero-tests detection pinned against real verbose/list output.
- Libtest pass headings precede each pass, in order.

### Integration Tests:

- `mise run` runs every lane through `default` with the new reporters and pass
  headings.

### Manual Testing Steps:

1. Phase 2 empirical runs.
2. Filtered no-match runs of the frontend and host e2e lanes.
3. Phase 5 CI log checks.

## Performance Considerations

Each newly instrumented mise job runs `deps:install:python` (a `uv sync`,
usually a no-op after mise-action's cache restore) and one `node -p`; a few
seconds per job. The shell form costs nothing. Verbose and list reporters add
log lines but no test time.

## Migration Notes

- PP-1015's experiment workflows must include the CPU-count step to pass the
  invariant (or this plan adds it if they merge first).
- If PP-1039 or PP-1033 merge first, rebase and re-run the invariant; any job
  they add must carry the step.

## References

- Original work item: `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`
- Codebase research: `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- Related: `meta/work/PP-1020-build-the-ci-timing-tool.md`,
  `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Patterns: `tests/unit/tasks/rust_cache_rules.py`,
  `tests/unit/tasks/workflow_model.py`, `tests/unit/tasks/mise_task_graph.py:58-69`,
  `tests/unit/tasks/test_workflows.py:633-651`
