---
type: "plan"
id: "2026-12-20-PP-1045-ci-cpu-count-and-test-identities"
title: "CI CPU-Count Reporting and Test-Lane Identities Implementation Plan"
date: "2026-12-20T17:41:32+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1045"
parent: "work-item:PP-1045"
derived_from: ["codebase-research:2026-12-20-PP-1045-ci-cpu-count-and-test-identities"]
tags: ["build-system", "ci", "measurement"]
revision: "11514179a664e91be324ae0a5f083603e03b5f79"
repository: "accelerator"
last_updated: "2026-12-21T00:57:51+00:00"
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

The whole work item lands as one pull request, each phase a separate commit.
Phase 5 verifies that pull request's CI run against its parent commit's run,
then the first `main` run after merge.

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
  whose `run` is either `mise run host:cpu-counts` (jobs that set up mise:
  after the mise-action step and before any step running another mise task;
  newly added steps go straight after mise-action) or
  `echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"` with
  `shell: bash` (jobs that do not, as their first step). `shell: bash` is the
  only explicit `shell:` in the workflows and is defensive: it stops the form
  being run by a non-bash default shell. The shell form is supported only on
  the Linux and macOS GitHub-hosted runners; a Windows experiment job must set
  up mise and use the host form. The step keeps one name in both forms: it
  names the contract step, not the number of lines. A report step is
  unconditional: no `if:` and no `continue-on-error`. This puts a diagnostic
  step on the release and deploy path deliberately: a job failing is
  preferred to a silently missing contract line, and the shared
  dependencies (`invoke`, `psutil`, `node`) are exercised by every PR run.
- `host:cpu-counts` no longer depends on `deps:install:python`: it needs only
  `psutil` and `invoke`, both in the `build` group that mise's postinstall
  hook installs (`vendor:smoke-runtime` already relies on this on the same
  runners), so the report adds no `uv sync --all-groups` to any job. Every
  pull-request run backstops this: each of its mise jobs, `test-unit`
  included, runs the report before any task that syncs the other groups.
- `tests/unit/tasks/test_workflows.py` fails if any job of `main.yml` or of a
  workflow whose push trigger names a `ci-experiment/` branch pattern lacks
  such a step ahead of every step running another mise task, or uses the
  wrong form or name for it.
- A unit test proves both forms print a line matching
  `logical CPUs \(psutil\): (\d+)` with the same count as `psutil.cpu_count()`
  on whichever OS runs it (ubuntu and macOS in CI).
- `test:unit:frontend` runs `vitest run --reporter=verbose`; both Playwright
  lanes run with `--reporter=list`; the filter selection stays the trailing
  tokens; zero-tests detection is pinned against captured real output of the
  new reporters.
- Each libtest lane prints `libtest pass: <feature-set>` before each
  `cargo test` pass (including the single-test
  `test:integration:visualiser-os-watcher`), so (pass, test path) is unique
  within the lane.
- The log-line contract — the logical-CPUs label and line pattern, and the
  libtest-pass label and heading pattern — lives in one production module,
  `tasks/shared/ci_log_contract.py`. `tasks/host.py`, `LibtestPass`, the
  test-support invariant and, later, PP-1020's reader in
  `tasks/shared/build_measurement/` all import it, keeping `tasks/shared`
  free of imports from task modules.
- The identity rule is recorded: a test is identified once per test, attempts
  collapsed; libtest tests are identified by pass and test path.

### Key Discoveries:

- `tests/unit/tasks/mise_task_graph.py:58-63` — `tasks_run_by(job)` already
  parses `mise run <task>` from steps; reuse it for "runs another task".
- `tests/unit/tasks/workflow_model.py` — the house place for workflow helpers
  (`steps_of`, `index_of_step_using`, `MISE_ACTION`); trigger parsing joins
  them.
- `mise.toml`'s `[hooks] postinstall` runs `uv sync --only-group build
  --frozen`, which holds `psutil` and `invoke`; `vendor:smoke-runtime` and
  `vendor:assemble-*` already run `invoke` on the release legs without
  `deps:install:python`.
- `tests/unit/tasks/rust_cache_rules.py` + `workflow_model.py` show the split
  of rule logic into a test-support module with the tests in a `test_*.py`.
- `tasks/test/filters.py:142-147` — `command_line` and `npm_script_options`
  compose npm-script arguments; the reporter flag joins the selection inside
  `npm_script_options(...)`; `filters.py` is the lane-command composition
  home (lane runners, selection, zero-tests detection), so the reporter
  constants and `LibtestPass` go there deliberately.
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
- Not making the count quota- or affinity-aware: the contract assumes
  GitHub-hosted runners, which give each job its own VM, so the online
  logical count is the job's count. A move to container or shared runners
  would need a different count (recorded in the work item's contract).
- Not supporting `container:` jobs or reusable-workflow (`uses:`) jobs in the
  invariant: experiment workflows declare their jobs' steps inline. The shell
  form's agreement with psutil is proven on the ubuntu and macOS GitHub-hosted
  runners `test:unit:tasks` runs on, and only those.
- Not building PP-1020's reader. Any lane other than Playwright, Vitest and
  `test:unit:visualiser` found non-compliant in verification is split into a
  follow-up work item, not fixed here.

## Implementation Approach

The log-line contract is defined once in `tasks/shared/ci_log_contract.py`;
the workflow rules (step name, the two run forms, which workflows are held)
are modelled in a test-support module beside `workflow_model.py`, and both the
invariant and the line tests use them. Workflow edits follow from the
failing invariant. The reporter work starts with an empirical phase that
captures real output of the new reporters into fixtures and pins zero-tests
detection against them, so the switch in Phase 3 is made under that safety
net.

---

## Phase 1: Every job reports its CPU count

### Overview

Introduce the CPU-count contract and the workflow invariant (red), add the
step to every job (green), narrow `host:cpu-counts` to what mise installs,
and adapt the two tests that assumed the old shape
of `ci-passed` and `deploy-docs` without weakening them. One commit; `mise
run` is green at its end.

### Changes Required:

#### 1. The CPU-count contract

**File**: `tasks/shared/ci_log_contract.py` (new)

```python
import re

LOGICAL_CPUS = "logical CPUs (psutil)"
LOGICAL_CPUS_LINE = re.compile(
    rf"{re.escape(LOGICAL_CPUS)}: (?P<count>\d+)"
)
```

Phase 4 adds the libtest-pass label and pattern to this module.

Driven by `tests/unit/tasks/shared/test_ci_log_contract.py`:
`test_a_logical_cpus_line_reads_its_count` (`"logical CPUs (psutil): 4"`
inside a GitHub-timestamped, mise-prefixed log line yields `4`).

**File**: `tasks/host.py` — the `counts` mapping uses `LOGICAL_CPUS` as its
key (a refactor under the existing `test_host_cpu_counts.py` tests).

**File**: `mise.toml` — `[tasks."host:cpu-counts"]` loses
`depends = ["deps:install:python"]`.

**File**: `tests/unit/tasks/mise_task_graph.py`

Extract the step-level parse so a step need not be wrapped in a fake job:

```python
def tasks_run_by_step(step: Mapping) -> tuple[str, ...]:
    return tuple(
        run["task"] for run in _MISE_RUN.finditer(step.get("run", ""))
    )


def tasks_run_by(job: Mapping) -> tuple[str, ...]:
    return tuple(
        task for step in job.get("steps", []) for task in tasks_run_by_step(step)
    )
```

**File**: `tests/unit/tasks/workflow_model.py`

GitHub's trigger schema, including PyYAML reading the bare key `on` as
`True`, is parsed here once:

```python
def push_branches_of(workflow: Mapping | None) -> tuple[str, ...]:
    workflow = workflow or {}
    triggers = workflow.get(True, workflow.get("on"))
    if not isinstance(triggers, Mapping):
        return ()
    push = triggers.get("push")
    if not isinstance(push, Mapping):
        return ()
    branches = push.get("branches") or ()
    return (branches,) if isinstance(branches, str) else tuple(branches)


def workflow_paths(directory: Path) -> list[Path]:
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])
```

`test_workflows.py`'s two existing inline workflow globs
(`test_every_mise_action_installs_the_mise_floor`,
`test_every_action_is_pinned_to_a_commit`) switch to `workflow_paths`, its
local `_MISE_ACTION` is replaced by the imported `MISE_ACTION`, and
`test_main_push_trigger_covers_only_main` asserts
`push_branches_of(wf) == ("main",)`.

**File**: `tests/unit/tasks/cpu_count_report.py` (new)

```python
import re
from collections.abc import Mapping
from pathlib import Path

import yaml

from tasks.shared.ci_log_contract import LOGICAL_CPUS
from tests.unit.tasks.mise_task_graph import tasks_run_by_step
from tests.unit.tasks.workflow_model import (
    MISE_ACTION,
    index_of_step_using,
    push_branches_of,
    steps_of,
    workflow_paths,
)

REPORT_STEP_NAME = "Report the runner's CPU counts"
HOST_TASK = "host:cpu-counts"
HOST_TASK_FORM = f"mise run {HOST_TASK}"
SHELL_FORM = f'echo "{LOGICAL_CPUS}: $(getconf _NPROCESSORS_ONLN)"'
CI_EXPERIMENT_BRANCH_PREFIX = "ci-experiment/"
MAIN_WORKFLOW = "main.yml"


def reports_cpu_counts(step: Mapping) -> bool:
    return (
        step.get("run", "").strip() in {HOST_TASK_FORM, SHELL_FORM}
        and "if" not in step
        and not step.get("continue-on-error")
    )


def runs_another_task(step: Mapping) -> bool:
    return any(task != HOST_TASK for task in tasks_run_by_step(step))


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


def sets_up_mise_before(job: Mapping, step_index: int) -> bool:
    mise = index_of_step_using(job, MISE_ACTION)
    return mise is not None and mise < step_index


def has_the_right_form(job: Mapping, step_index: int) -> bool:
    step = steps_of(job)[step_index]
    if sets_up_mise_before(job, step_index):
        return step["run"] == HOST_TASK_FORM
    return step["run"] == SHELL_FORM and step.get("shell") == "bash"


def jobs_with_the_wrong_cpu_count_form(workflow: Mapping) -> list[str]:
    return sorted(
        name
        for name, job in workflow["jobs"].items()
        if not any(
            has_the_right_form(job, index)
            for index, step in enumerate(steps_of(job))
            if reports_cpu_counts(step)
        )
    )


def is_ci_experiment_workflow(workflow: Mapping | None) -> bool:
    return any(
        branch.startswith(CI_EXPERIMENT_BRANCH_PREFIX)
        for branch in push_branches_of(workflow)
    )


def workflows_held_to_the_cpu_count_report(directory: Path) -> list[Path]:
    experiments = [
        path
        for path in workflow_paths(directory)
        if is_ci_experiment_workflow(yaml.safe_load(path.read_text()))
    ]
    return [directory / MAIN_WORKFLOW, *experiments]
```

`SHELL_FORM` is derived from the contract's label, so the label is written
once in code; `main.yml` necessarily spells the
shell form out, and the invariant pins it to `SHELL_FORM`. "Runs another
task" is recognised by the house spelling `mise run <task>`; held workflows
use that spelling (as every workflow does today).

#### 2. Tests (written first, red)

Each helper in §1 is driven by the tests below, one at a time: a test is
written and seen failing on its assertion (with the helper stubbed to the
opposite answer, not on an import error), then the helper is written.

**File**: `tests/unit/tasks/test_host_cpu_counts.py`

- `test_the_cpu_count_report_needs_only_what_mise_installs`:
  `"deps:install:python"` is not in `task_graph().closure("host:cpu-counts")`.
  That `invoke` loads with only the `build` group is backstopped by every PR
  run (see Desired End State), not by a local test: locally every group is
  installed.

- `test_the_logical_cpus_line_meets_the_contract`: with
  `tasks.host.psutil.cpu_count` patched to return 7 for logical and 3 for
  physical, and `os.process_cpu_count` patched to 5 (stubbed Node), the host
  task's report contains a line matching `LOGICAL_CPUS_LINE` whose count is
  7, so a mislabelled count cannot pass.
- `test_the_shell_form_meets_the_contract_with_the_same_count`: run
  `["bash", "-c", SHELL_FORM]` via `subprocess.run`, assert the output matches
  `LOGICAL_CPUS_LINE` and the count equals `psutil.cpu_count()`. This runs in
  `test:unit:tasks` on both the ubuntu and the macOS `test-unit` legs, so CI
  checks the two forms agree on each OS's GitHub-hosted runner.

**File**: `tests/unit/tasks/test_workflow_model.py`

- `test_push_branches_are_read_from_every_trigger_shape`, parametrised over
  YAML texts and expected branches: `on: {push: {branches: [a]}}` → `("a",)`;
  `"on": {push: {branches: [a]}}` → `("a",)`; `on: {push: {branches: a}}` →
  `("a",)`; `on: push` → `()`; `on: [push, pull_request]` → `()`;
  `on: {push: }` → `()`; `on: {schedule: [...]}` → `()`; an empty document →
  `()`.
- `test_workflow_paths_include_both_extensions` over a `tmp_path` holding
  `a.yml`, `b.yaml` and `c.txt`.

**File**: `tests/unit/tasks/test_cpu_count_report_workflow.py` (new, beside
`cpu_count_report.py`, as `test_rust_cache_workflow.py` sits beside
`rust_cache_rules.py`)

- `test_a_workflow_is_held_when_its_push_names_a_ci_experiment_branch`,
  parametrised over push branches: `["ci-experiment/**"]`,
  `["ci-experiment/*"]`, `["ci-experiment/pp-1015"]` → held; `["main"]`,
  `["experiment/**"]` → not held.
- Parametrised over `workflows_held_to_the_cpu_count_report(REPO_ROOT /
  ".github/workflows")` (never empty: it always holds `main.yml`), ids by
  file name: `test_every_job_reports_its_cpu_count_before_any_other_task`
  asserts `jobs_without_an_early_cpu_count_report(workflow) == []`.
- `test_a_cpu_count_report_uses_the_host_task_exactly_when_mise_is_set_up`,
  parametrised over the same held workflows: asserts
  `jobs_with_the_wrong_cpu_count_form(workflow) == []`. A job without a
  report step is named (it fails, never skips); a report uses
  `HOST_TASK_FORM` exactly when mise-action precedes it, and otherwise
  `SHELL_FORM` with `shell: bash`.
- `test_every_cpu_count_report_is_named_as_such`, parametrised over the same
  held workflows: every step of every job for which `reports_cpu_counts` holds is named
  `REPORT_STEP_NAME`.
- Breakages follow the file's `_BAD_*_MUTATIONS` pattern: mutators taking
  `jobs`, collected with the job each breaks in
  `_BAD_CPU_COUNT_REPORT_MUTATIONS`, applied to `copy.deepcopy(wf)` by the
  parametrised `test_the_cpu_count_report_rejects_known_bad_shapes`, which
  asserts `jobs_without_an_early_cpu_count_report(bad) == [broken_job]`:
  - `_drop_the_cpu_count_report`: remove the step from `check-cli`.
  - `_report_after_another_task`: move `check-cli`'s step to just after its
    first step that `runs_another_task`.
  - `_drop_the_gate_cpu_count_report`: remove the step from `ci-passed`, a job
    running no mise task (exercises the end-of-steps path).
  - `_make_the_cpu_count_report_conditional`: add
    `if: runner.os == 'Linux'` to `check-cli`'s step.
  - `_let_the_cpu_count_report_fail`: add `continue-on-error: true` to
    `check-cli`'s step.
- `_BAD_CPU_COUNT_FORM_MUTATIONS`, applied by the parametrised
  `test_the_cpu_count_form_rejects_known_bad_shapes`, which asserts
  `jobs_with_the_wrong_cpu_count_form(bad) == [broken_job]`:
  - `_report_with_the_host_task_without_mise`: `ci-passed`'s step runs
    `HOST_TASK_FORM`.
  - `_report_with_the_shell_form_under_mise`: `check-cli`'s step runs
    `SHELL_FORM`.
  - `_drop_the_bash_shell`: remove `shell: bash` from `deploy-docs`'s step.
  - `_report_before_mise_is_set_up`: move `check-cli`'s step before its
    mise-action step.
- In the red state (before `main.yml` gains the steps), mutators that act on
  a `check-cli`, `ci-passed` or `deploy-docs` report step have no step to
  act on and raise; each mutation case is seen failing on its assertion
  after green by reverting that job's step locally, then restored.
- `test_a_ci_experiment_workflow_is_held_to_the_cpu_count_report(tmp_path)`:
  write `main.yml` (copied) and `experiment.yml` with
  `on: {push: {branches: ["ci-experiment/**"]}}` and one job running
  `mise run test:unit` with no CPU-count step into `tmp_path`; assert
  `experiment.yml` is among `workflows_held_to_the_cpu_count_report(tmp_path)`
  and `jobs_without_an_early_cpu_count_report` names its job.
- `test_a_workflow_without_the_experiment_trigger_is_not_held`: the real
  `runtime-pin-guard.yml` is not selected.

**File**: `tests/unit/tasks/test_workflows.py`

- Remove `test_the_job_reports_its_cpu_counts_before_the_tests` and
  `test_the_cpu_count_report_is_the_host_task` (`:762-776`) once the tests
  above are green. Each removed assertion is covered at least as strictly:

  | Removed assertion (for `test-unit`, `test-integration`) | Covered by | Why at least as strict |
  |---|---|---|
  | A step named `Report the runner's CPU counts` exists | `test_every_job_reports_its_cpu_count_before_any_other_task` + `test_every_cpu_count_report_is_named_as_such` | A CPU-count step must exist in every job, and every such step carries that name |
  | It precedes the step named `Run unit tests` / `Run integration tests` | `test_every_job_reports_its_cpu_count_before_any_other_task` | Those steps run `mise run test:unit` / `mise run test:integration`; the invariant requires the report before *any* step running another mise task, not just the test step |
  | Its `run` equals `mise run host:cpu-counts` | `test_a_cpu_count_report_uses_the_host_task_exactly_when_mise_is_set_up` | Both jobs set up mise first, so their report must equal `HOST_TASK_FORM` exactly, as before, and the same now holds for every job |

  `_TEST_RUN_BY_JOB` goes with them; `_CPU_COUNT_REPORT` is replaced by the
  imported `REPORT_STEP_NAME`; `_step_index` stays.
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
    # The npm/Astro build must stay out of the job holding the Pages/OIDC
    # permissions — a compromised dependency must not run with them in scope.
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
        shell: bash
        run: 'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'
```

No job, `needs`, `if`, permission or required check changes.

### Success Criteria:

#### Automated Verification:

- [x] Before the `main.yml` edit, exactly these fail on their assertions:
  `test_every_job_reports_its_cpu_count_before_any_other_task[main.yml]`,
  `test_a_cpu_count_report_uses_the_host_task_exactly_when_mise_is_set_up[main.yml]`
  and `test_deploy_docs_runs_no_build_commands` (the mutation cases raise
  in this state; see above);
  `test_every_cpu_count_report_is_named_as_such` already passes (the two
  existing steps carry the name) and is a characterisation. Before the
  `mise.toml` edit, `test_the_cpu_count_report_needs_only_what_mise_installs`
  fails: `mise run test:unit:tasks --filter "cpu_count or deploy_docs"`
- [x] Workflow invariants pass after it: `mise run test:unit:tasks --filter "test_workflows or cpu_count or test_host_cpu_counts"`
- [x] Trigger parsing and existing workflow-model users pass: `mise run test:unit:tasks --filter "push_branches or workflow_model"`
- [x] Rust-cache rules still hold with the new step before rust-cache in `check-architecture`: `mise run test:unit:tasks --filter "rust_cache or cache_pins"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror: `mise run`

#### Manual Verification:

- [x] `mise run host:cpu-counts` and `bash -c 'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'` print the same count locally.
- [x] The PR's run does not start the push-only jobs (`check-measure-harness`, `assemble-runtime`, `smoke-runtime`, `prerelease`) or the approval-gated ones (`approve-release`, `release`, `build-docs`, `deploy-docs`); Phase 5 checks those the first post-merge `main` run starts and records the rest as covered by the invariant, as the work item's third acceptance criterion allows.
- [x] Reading the diff: every `main.yml` change is an added `Report the runner's CPU counts` step; the set of jobs and `ci-passed`'s `needs` are unchanged.
- [x] On the PR's CI run, each started job's log shows `logical CPUs (psutil): <n>`.
  Checked in Phase 5: all 16 started jobs of run `50676436259`.

---

## Phase 2: Verify the reporters empirically and pin zero-tests detection

### Overview

Before changing any lane, install the frontend dependencies through the repo's
own tasks, run the lanes with the candidate reporters, confirm each names every
test once with a summary count, and capture trimmed real output as fixtures.
Pin `vitest_tests_run` and Playwright's "No tests found" detection against
those fixtures. Record the identity rules. Mergeable alone (tests, fixtures
and PP-1045 work-item text only; one commit).

### Changes Required:

#### 1. Empirical runs (no repository change)

Run from the workspace root, capturing to the scratchpad:

1. `mise run deps:install:node` then `mise run test:unit:frontend` (baseline
   count from the `Tests` summary).
2. `CI=1 npm --prefix cli/visualiser/frontend run test -- --reporter=verbose > <scratch>/vitest.stdout 2> <scratch>/vitest.stderr`
   (piped and with `CI` set, as on GitHub Actions; stdout kept apart,
   since the lane reads only `result.stdout`). Confirm: one line per executed test showing file and
   describe/title path; no test named twice; a `Tests  N passed` summary
   whose N equals both the baseline and the number of named tests (skipped
   tests excluded from both).
3. Same with `-t zzz-no-such-test`: confirm the summary is the
   all-skipped form and `vitest_tests_run` returns 0 on it.
4. `mise run build:server:dev` and `mise run build:frontend` (two calls:
   mise passes a second task name to the first as an argument), then the
   host Playwright run
   with the lane's environment and `CI=1`, piped:
   `CI=1 ACCELERATOR_VISUALISER_BIN="$PWD/cli/target/debug/accelerator-visualiser" E2E_HEALTH_PORT=<free port> npm --prefix cli/visualiser/frontend run test:e2e -- --reporter=list | cat`.
   Confirm one line per test result with project, file and title path, no
   in-place progress redraws, and a summary whose run count equals the
   number of named tests and the `dot` run's count. Run count, for every
   runner, means tests that ran to an outcome: Playwright passed + flaky +
   failed (+ timed out, interrupted), nextest passed + flaky + failed, Vitest
   passed + failed; skipped, ignored, todo and did-not-run are excluded.
5. Same with `--grep zzz-no-such-test`: confirm a non-zero exit and that
   `No tests found` is in stdout or stderr.
6. If Docker is available, `mise run test:e2e:visualiser:docker` for the
   baseline count (the list-reporter docker run is verified in Phase 3).
7. `mise run test:integration:visualiser`: confirm no test path appears
   under two `Running tests/<file>.rs` binaries (the lane is one pass over
   several binaries). If one does, stop and report to the coordinator: the
   pass + test path identity rule would need the binary too.
8. Node TAP lanes: run `mise run test:unit:design-automation` and
   `mise run test:integration:design-automation`; confirm the top-level
   `ok N - <name>` points are unique within each lane. A non-unique lane is
   captured as a follow-up work item (`accelerator:create-work-item`), not
   fixed here.

If any expectation in steps 2–5 or 7 fails, stop and report: the reporter choice
must be revisited before Phase 3.

#### 2. Fixtures

**Directory**: `tests/unit/tasks/fixtures/test-reporters/` (new)

- `vitest-verbose-some-ran.txt` (stdout only, like the next): a trimmed
  verbose run (a few test lines, at
  least one nested suite heading exactly as captured, plus the real
  `Test Files`/`Tests` summary).
- `vitest-verbose-nothing-ran.txt`: the real summary of a run whose `-t`
  matched nothing.
- `playwright-list-no-tests.stdout.txt` / `.stderr.txt`: the real output of
  a `--grep` that matched nothing.

Keep ANSI codes exactly as captured (piped runs may or may not colour).
Each capture has a sidecar naming the tool version that produced it, named
by replacing the extension as `shared-fixtures/nextest-list.version` does:
`vitest-verbose-some-ran.version`, `vitest-verbose-nothing-ran.version`, and
one `playwright-list-no-tests.version` for the stdout/stderr pair.

#### 3. Tests

**File**: `tests/unit/tasks/test_cargo_and_node_lanes.py`

- Extend the existing parametrisations: add the verbose fixtures to
  `test_a_filtered_frontend_run_with_no_test_names_the_lane` and
  `test_a_filtered_frontend_run_with_some_test_passes`.
- `test_a_filtered_playwright_run_that_finds_no_tests_names_the_lane`: add a
  case built from the captured list-reporter stdout/stderr alongside
  `_playwright_found_no_tests()`.

- `test_the_vitest_captures_were_taken_with_the_locked_vitest` and
  `test_the_playwright_captures_were_taken_with_the_pinned_playwright`: each
  `.version` sidecar equals the locked version (Vitest from
  `cli/visualiser/frontend/package-lock.json`'s `node_modules/vitest` entry;
  Playwright from `resolved_playwright_version()`), so a bump forces a
  recapture.

These pass against today's code (characterisation); they guard Phase 3.

#### 4. Identity rules recorded

**File**: `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`

- Requirements, "Test identities": replace "A retried test is named once"
  with "Names are unique per test, attempts collapsed: every attempt of a
  retried test carries the same name and counts as one test." Add "In a
  libtest lane, a test is identified by its pass (the `libtest pass:
  <feature-set>` line before it) and its test path."
- The CPU-count contract: add that it assumes GitHub-hosted runners, one VM
  per job.
- Matching wording in the fourth acceptance criterion, defining "run" as
  above.

PP-1020's work item already records these rules and is not edited here. If
the empirical runs contradict either rule, stop and report to the
coordinator, who updates PP-1020.

#### 5. Deviation: four Vitest tables named each case apart

The verbose run named all 2697 tests, matching the summary, but four
`it.each` tables had titles with no case placeholder, so 20 tests printed
only 4 names (2681 distinct). The coordinator chose to keep the identity
rule and fix the titles, so Phase 2 touches frontend test source:

- `cli/visualiser/frontend/src/api/result-variant.test.ts`,
  `src/components/ResultBadge/ResultBadge.test.tsx`,
  `src/components/StatusBadge/StatusBadge.test.tsx` and
  `src/components/VerdictBadge/VerdictBadge.test.tsx` add `%s` to the title,
  as the sibling table in `src/api/verdict-variant.test.ts` already does.
  Every case prints distinctly; the same 2697 tests run.
- `test_vitest_s_verbose_reporter_names_each_parametrised_case_apart`
  characterises the captured verbose output (which includes those four
  tables' lines) as naming each test once.

#### 6. Findings

| Run | Result |
|---|---|
| Vitest baseline (`mise run test:unit:frontend`) | `Tests 2697 passed (2697)`, 126 files |
| Vitest `--reporter=verbose`, `CI=1`, piped | one ` ✓ <file> > <suite…> > <title> <n>ms` line per test, no ANSI; 2697 named = summary; after the title fix 2697 distinct |
| Vitest `-t zzz-no-such-test` | exits 0; 2697 ` ↓` lines and `Tests  2697 skipped (2697)`; `vitest_tests_run` reads 0 |
| Playwright host, `dot` | 356 tests: 355 passed, 1 skipped |
| Playwright host `--reporter=list`, `CI=1`, piped | one `  ✓  N [project] › file:line:col › suite › title (time)` line per result; 355 ✓ + 1 `-` skipped, all 356 distinct; no `\r` or ANSI redraws; summary as `dot` |
| Playwright `--grep zzz-no-such-test` | exits 1; `Error: No tests found` on stdout, stderr empty |
| Playwright docker baseline | 225 passed |
| `test:integration:visualiser` | 20 test binaries, 146 tests named, all distinct, summary 146; no path under two binaries |
| `test:unit:design-automation` | 118 top-level TAP points, all distinct |
| `test:integration:design-automation` | 39 top-level TAP points, all distinct |

No node TAP lane is non-compliant, so no follow-up work item was needed.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "frontend or playwright"` passes
- [x] `mise run build-system:check`
- [x] `mise run`

#### Manual Verification:

- [x] Steps 2–5 observations recorded in the PR description (counts and a sample line per reporter).
  Recorded in this phase's Findings and in PR #314's description (its
  reporter findings table and sample lines).
- [x] Any non-compliant node TAP lane has a follow-up work item (none was non-compliant).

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

**File**: `tasks/test/filters.py` (beside `command_line` and
`npm_script_options`, which compose these lane commands)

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
- Once green, refactor `npm_script_options` into
  `test_script_arguments(reporter, selection)` returning
  `command_line("--", reporter, selection)`, so for the npm-script lanes
  "reporter, then trailing selection" lives in one function and the
  now-unreachable empty-options branch goes. Both call sites change:
  `unit.frontend` to `test_script_arguments(VITEST_REPORTER_NAMING_EACH_TEST,
  selection.vitest())` and `e2e.visualiser` to
  `test_script_arguments(PLAYWRIGHT_REPORTER_NAMING_EACH_TEST,
  selection.playwright())`. The docker lane composes its own `npx`
  command and is pinned by its own test.
- `docker_visual_command`: `pw` becomes
  `f"npx playwright test --config playwright.docker.config.ts {PLAYWRIGHT_REPORTER_NAMING_EACH_TEST} --project visual-regression"`.

### Success Criteria:

#### Automated Verification:

- [x] Updated tests fail before the lane edits, pass after: `mise run test:unit:tasks --filter "frontend or e2e or playwright or docker"`
- [x] Filter registry/help parity unchanged: `mise run test:unit:tasks --filter test_mise`
- [x] `mise run build-system:check`
- [x] `mise run` (runs both lanes through `default`)

#### Manual Verification:

- [x] In the `mise run` log, `test:unit:frontend` and `test:e2e:visualiser` name each test once, and the named count equals the summary count.
- [x] `mise run test:unit:frontend --filter zzz-no-such-test` and `mise run test:e2e:visualiser --filter zzz-no-such-test` each exit 1 with the lane's nothing-selected message.
- [x] With Docker available, `mise run test:e2e:visualiser:docker | cat` (piped, as CI and PP-1020 see it; under a TTY the list reporter redraws) names each test, and its count equals the Phase 2 baseline.

#### 3. Deviation: the composer is `npm_test_script_arguments`

The plan's `test_script_arguments` would be collected by pytest as a test the
first time a test module imported it, so the function is named
`npm_test_script_arguments` (D9).

#### 4. Findings

| Check | Result |
|---|---|
| Red | the five updated pinned-command tests failed before the lane edits |
| `mise run` log, `test:unit:frontend` | 2697 named, 2697 distinct, summary `Tests 2697 passed (2697)` |
| `mise run` log, `test:e2e:visualiser` | 356 named (355 ✓, 1 skipped), all distinct; summary 355 passed, 1 skipped |
| `--filter zzz-no-such-test`, both lanes | exit 1 with the lane's "selected no tests" message |
| `test:e2e:visualiser:docker \| cat` | 225 named, all distinct, `225 passed`, equal to the Phase 2 baseline; no `\r` redraws |

In the aggregate `mise run` log one Vitest line's `✓` arrived as two U+FFFD:
mise's task-prefixing writer split the three-byte glyph across an output chunk
and decoded each half lossily. The test's name was intact. A reader of
prefixed mise output (PP-1020) should not rely on the status glyph alone to
find a test line.

The first `mise run` failed once in `test:integration:research`
(`test_no_string_the_guard_passes_smuggles_anything`: `FileNotFoundError` for
`cli/target/debug/accelerator-research`, which existed afterwards), a
concurrent-build race unrelated to this phase; the re-run was green.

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
  `capsys` and a `context.run` side effect that writes a marker per call to
  the `out_stream` it is given (so the real echo path is exercised),
  assert stdout reads `libtest pass: dev-frontend`, first run's output,
  `libtest pass: embed-dist`, second run's output, in that order.
- `test_the_integration_visualiser_lane_names_its_pass`: one
  `libtest pass: dev-frontend` line precedes its run.
- `test_the_os_watcher_lane_names_its_pass`: one `libtest pass: dev-frontend`
  line precedes its single run.
- `test_each_libtest_pass_is_named_for_the_features_it_builds`: the
  `context.run` side effect records each command with the stdout seen so
  far; the heading immediately before each command names the features it
  builds — the `dev-frontend` pass's command carries `--no-default-features --features
  dev-frontend`; the `embed-dist` pass's command carries no feature
  arguments and `CARGO_TOML`'s (`cli/visualiser/server/Cargo.toml`) `[features] default`
  is `["embed-dist"]`.
- Existing command-shape, filter-placement and counting tests stay unchanged
  and must still pass.

**File**: `tests/unit/tasks/shared/test_ci_log_contract.py`

- `test_a_libtest_pass_heading_reads_its_feature_set`.

#### 2. Lanes (green)

**File**: `tasks/shared/ci_log_contract.py` — add:

```python
LIBTEST_PASS = "libtest pass"
LIBTEST_PASS_LINE = re.compile(
    rf"{re.escape(LIBTEST_PASS)}: (?P<feature_set>\S+)"
)
```

**File**: `tasks/test/filters.py`

`filters.py` imports `LIBTEST_PASS` from `tasks.shared.ci_log_contract`.

```python
@dataclasses.dataclass(frozen=True)
class LibtestPass:
    feature_set: str
    command: CargoCommand

    @property
    def heading(self) -> str:
        return f"{LIBTEST_PASS}: {self.feature_set}"

    def selecting(self, selected: str) -> "LibtestPass":
        return dataclasses.replace(
            self, command=_with_selection(self.command, selected)
        )


def run_libtest_pass(
    context: Context,
    test_pass: LibtestPass,
    *,
    environment: Mapping[str, str] | None = None,
) -> Result:
    print(test_pass.heading)
    return run_cargo(context, test_pass.command, environment=environment)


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
        result = run_libtest_pass(
            context,
            test_pass.selecting(selection.libtest()),
            environment=env,
        )
        tests_run += libtest_tests_run(result.stdout)
    if selection.is_filtered and tests_run == 0:
        raise Exit(selection.nothing_selected(mise_task), code=1)
```

The heading and cargo's echoed test lines both go through `sys.stdout`
(`HumanReadableEcho(sys.stdout)`), so they stay in order; no flush is needed.

**File**: `tasks/test/unit.py` — `visualiser` passes
`LibtestPass("dev-frontend", …)` and `LibtestPass("embed-dist", …)` with the
existing commands; cut the docstring to what the code cannot say (why two
passes, and that `embed-dist` needs a real `build:frontend`), dropping the
enumerated flags the `LibtestPass` values now show.

**File**: `tasks/test/integration.py` — `visualiser` passes
`[LibtestPass("dev-frontend", …)]`; `visualiser_os_watcher` replaces its
`run_cargo` call with `run_libtest_pass(context, LibtestPass("dev-frontend",
<its existing command>))`, so announce-then-run lives in one function and the
lane stays a single-test lane outside `run_libtest_lane`.

### Success Criteria:

#### Automated Verification:

- [x] New tests fail first, then pass: `mise run test:unit:tasks --filter "visualiser or libtest"`
- [x] `mise run test:unit:visualiser` still passes; its log shows both pass lines
- [x] `mise run build-system:check`
- [x] `mise run`
  Twice red on the known relink race in `test:integration:research`
  (and, in the second run, `test:integration:conformance`); both pass alone.
  See Findings. Green at validation, on the re-run after one more race
  failure (`test:integration:eval-fixtures`).

#### Manual Verification:

- [x] In the `test:unit:visualiser` log, every `test <path> ... ok` line under one `libtest pass:` heading is unique, and the per-pass `test result:` counts equal those of the parent commit.

#### 3. Findings

| Check | Result |
|---|---|
| Red | the seven new lane/contract test cases failed on their assertions (`LIBTEST_PASS_LINE` stubbed to match nothing; no headings printed) |
| `test:unit:visualiser`, parent commit | `dev-frontend` 371 passed, 1 ignored; `embed-dist` 368 passed, 1 ignored |
| `test:unit:visualiser`, this phase | `libtest pass: dev-frontend` then 371 passed, 1 ignored; `libtest pass: embed-dist` then 368 passed, 1 ignored; 372 and 369 `test … ` lines, each unique within its pass; the per-pass sets of test paths equal the parent's |
| `mise run` log | both `test:unit:visualiser` headings and the `test:integration:visualiser` heading appear before their runs |
| `mise run`, twice | each run failed only on a debug binary missing mid-run: `test_no_string_the_guard_passes_smuggles_anything` (`cli/target/debug/accelerator-research`) both times, and in the second `test_review_adr_status_axis` (`cli/target/debug/accelerator-corpus`); `mise run test:integration:research` and `mise run test:integration:conformance` each pass alone |

`LIBTEST_PASS` carries `# noqa: S105`: ruff reads the `_PASS` name segment as
a password, as it does for `tasks/shared/measurement.py`'s `PASS`.

---

## Phase 5: Verify on CI and close

### Overview

Check the work item's CI-facing acceptance criteria against the pull
request's CI run, its parent commit's run, and the first `main` run after
merge.

### Steps

1. Take the pull request's final CI run and, as its baseline, the run of the
   `main` commit its merge ref was built from (the merge commit's first
   parent; rebase onto current `main` before the final run so this is the
   branch's parent), recording both SHAs (re-run the parent if it has no run):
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
   count as defined in Phase 2 (flaky included, skipped/ignored excluded).
   Record the extraction commands in the work item's findings.
4. Parent vs own commit: each lane's runner summary counts of tests run and
   skipped are identical, except `test:unit:tasks`, which this pull request
   changes: there, the parent's test IDs minus those the PR removes equal
   the head's test IDs minus those it adds, and the skipped count is
   unchanged; each single-check leaf still runs once; `main.yml`'s
   jobs and `ci-passed`'s `needs` differ only by the added steps.
5. Post-merge check (owned by the coordinator): repeat steps 2 and 3 on the
   first `main` run after the pull request merges, covering the push-only
   jobs it starts; approval-gated jobs it does not start are recorded as
   covered by the invariant.
6. Mark the work item's acceptance criteria and move it to done via
   `accelerator:update-work-item`.

### Findings (pull request run)

**Runs.** Head: PR #314's `Main` run `50676436259` on
`5198aa80376a02255c03a0cc22bafcf236cf9bf0` (`pull_request`, 16 jobs
started, all green; the 8 push-only and approval-gated jobs skipped).
Baseline: the branch's parent `19bf112b62c13e24fada8d9e49f6bfc9a0bb8173` is
a `[skip ci]` version bump with no `Main` run, so the baseline is its parent
`387bbee8c4a9b16cc11921063c8c45618fd87973`'s push run `50650976209` (all
jobs green, `approve-release` waiting). The bump touches only version
strings and `Cargo.lock`, so no lane's tests differ. Each job's log was
fetched with
`gh api --allow-escape-sequences repos/<repo>/actions/jobs/<id>/logs`
(`gh run view --log` refuses a run still waiting on approval), stripped of
ANSI codes and split into lanes by mise's `[test:…]` line prefix.

**CPU counts.** All 16 started jobs print exactly one line matching
`logical CPUs \(psutil\): (\d+)`: 15 by `mise run host:cpu-counts` (Linux
`4`, macOS `3`, physical `2`/`3`), and `ci-passed` by the shell form
(Linux, `4`, the same count the host form prints on every Linux job). The
macOS agreement of the two forms is pinned by
`test_the_shell_form_meets_the_contract_with_the_same_count`, which passed
on the macOS `test-unit` leg. No job failed, so the failed-job case did not
arise.

**Test identities.** Per runner: pytest node IDs from `<id> PASSED` lines,
xdist `[gwN] [ n%] PASSED <id>` lines, and an ID line whose outcome follows
the test's own printed output; libtest `(pass, path)` from `test <path> ...
ok` under the preceding `libtest pass:` heading; nextest the last
`PASS|FAIL|FLAKY [..] (i/n) <binary> <path>` per test; Vitest
` <mark> <file> > … > <title>` lines (` ↓` excluded); Playwright `✓`/`✘`
lines with attempts collapsed (`-` skipped excluded); TAP top-level
`ok N - <name>` without a directive. Run counts as defined in Phase 2.
Named = distinct = summary run count on all 44 lane instances:

| Lane (runner) | ubuntu | macOS |
|---|---|---|
| `test:unit:cli` (nextest) | 8847 (2 skipped) | 8848 (2 skipped) |
| `test:unit:tasks` (pytest) | 6880 (3 skipped) | 6880 (3 skipped) |
| `test:unit:frontend` (Vitest) | 2723 | 2723 |
| `test:unit:visualiser` (libtest, `dev-frontend` + `embed-dist`) | 741 (2 ignored) | 739 (2 ignored) |
| `test:unit:design-automation` (TAP) | 118 | 118 |
| `test:unit:frontend-licenses`, `:vcs` (pytest) | 4, 2 | 4, 2 |
| `test:integration:visualiser` (libtest, `dev-frontend`) | 146 | 146 |
| `test:integration:design-automation` (TAP) | 39 | 39 |
| `test:integration:` `conformance`, `deny`, `dev`, `entrypoint`, `eval-fixtures`, `evals`, `hooks`, `release-guard`, `research`, `skill-invocation`, `tasks` (pytest) | 32, 117, 26, 78 (1 skipped), 192, 7, 30, 16, 5, 158, 90 | 32, 117, 26, 79, 192, 7, 30, 16, 5, 158, 90 |
| `test:e2e:visualiser` (Playwright host) | 355 (1 skipped) | 355 (1 skipped) |
| `test:e2e:visualiser:docker` (Playwright, visual regression job) | 225 | — |
| `test:integration:pup` (pytest, `check-architecture`) | 152 | — |

Every libtest test line follows a `libtest pass:` heading. Two log-level
observations, neither losing a name: on the ubuntu `test-unit` leg, three
Vitest lines carry U+FFFD in place of a multi-byte character (two `✓`
marks, one `→` in a title), the bytes split in transport, so a reader must
not key on the `✓` glyph alone; and CI's Vitest and Playwright lines keep
ANSI colour codes, unlike the piped local captures, so a reader strips
them first.

**Parent vs own commit.** Every lane's summary run and skipped counts
equal the baseline's, except two lanes this pull request changes:
`test:unit:tasks` (6805 → 6880 run, 3 skipped both sides): the parent's
IDs minus the 9 the PR removes equal the head's minus the 84 it adds; every
removed ID is a test the PR deletes (`test_the_cpu_count_report_is_the_host_task`,
`test_the_job_reports_its_cpu_counts_before_the_tests`,
`test_the_frontend_lane_runs_its_command_unchanged`,
`test_the_host_e2e_lane_runs_its_command_unchanged`) or a renamed
parametrisation case, and every added ID's function is new in the PR or a
new case of a parametrisation it extends. `test:unit:frontend`
(2697 → 2723, 0 skipped both sides, 126 → 127 files): the 26 added are
exactly the tests of `scripts/parametrised-titles.test.ts`, which the PR
adds. Each lane runs once per job on both sides (one `$ invoke` per lane).
`main.yml` at the head and at the parent have the same 21 jobs in the same
order, the same `ci-passed` `needs` and top-level keys; with every
`Report the runner's CPU counts` step removed, every job is identical (2
such steps at the parent, 21 at the head).

### Success Criteria:

#### Automated Verification:

- [x] `mise run` exits 0 on the final commit.
  On `5198aa80376a` (code as at `c63b6ae3890e`): exit 0, `Finished in 523.02s`.

#### Manual Verification:

- [x] Steps 2–4 hold for the pull request's run; findings recorded on the work item.
  Steps 2–4 hold; the findings are recorded in this phase's Findings above.
  They were copied onto the work item's Findings when it was closed
  (step 6).
- [x] Post-merge check: step 5 holds on the first `main` run after merge.
  Run `50686327383` (push of merge commit `2022045a`): all 24 completed
  jobs green, `Approve release` waiting. Each completed job prints exactly
  one `logical CPUs (psutil): <n>` line, the push-only jobs included:
  `check-measure-harness` (ubuntu `4`, macOS `3`), `assemble-runtime`
  (`4`), the four `smoke-runtime` legs (linux-x64 `4`, linux-arm64 `4`,
  darwin-x64 `4`, darwin-arm64 `3`) and `Create prerelease` (macOS `3`),
  all by the host form; `ci-passed` by the shell form (`4`). With the
  same extraction rules, named = distinct = summary run count on all 44
  lane instances, and every lane's run and skipped counts equal those of
  PR run `50676436259` in the table above. The two
  `test:integration:measure` legs are a guard that names no tests.
  `approve-release`, `release`, `build-docs` and `deploy-docs` had not
  started and are covered by the invariant.

---

## Testing Strategy

### Unit Tests:

- CPU-count contract: both forms match the pattern and agree with psutil, on
  every OS that runs `test:unit:tasks`.
- Workflow invariant: passes on `main.yml` and every workflow whose push
  names a `ci-experiment/` branch; fails naming the job for a missing step,
  a step after another task, a conditional or may-fail step, and an
  experiment workflow job without the step; does not select a workflow
  without the trigger. Trigger parsing handles every `on:` shape.
- Form rule: the host form exactly where mise-action precedes the report,
  otherwise the shell form under `shell: bash`; each wrong form is named.
- Toolchain-less jobs use the shell form; the gate script still executes and
  passes only when every check succeeded; `deploy-docs` runs nothing but the
  shell form.
- Reporter commands are pinned exactly, with the selection still trailing.
- Zero-tests detection pinned against real verbose/list output.
- Libtest pass headings precede each pass, in order, and name the features
  the following command builds; the log-line contract patterns read the
  printed lines.

### Integration Tests:

- `mise run` runs every lane through `default` with the new reporters and pass
  headings.

### Manual Testing Steps:

1. Phase 2 empirical runs.
2. Filtered no-match runs of the frontend and host e2e lanes.
3. Phase 5 CI log checks.

## Performance Considerations

Each newly instrumented mise job runs one `invoke` call and one `node -p`
against the `build` group mise's postinstall already installed; under a
second per job. No job gains a `uv sync`. The shell form costs nothing. Verbose and list reporters add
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

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Define the log-line contract once, in a production module

- **Decided in**: plan
- **Status**: active
- **Alternatives**: spell the label in `tasks/host.py`, the workflow
  invariant and the later reader separately
- **Why**: the producer, the invariant and PP-1020's reader must agree on
  one spelling, and `tasks/shared` must not import from task modules.
- **Cost**: one more module for a two-line contract.
- **Enforced at**: `tasks/shared/ci_log_contract.py` — `LOGICAL_CPUS = "logical CPUs (psutil)"`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_ci_log_contract.py::test_a_logical_cpus_line_reads_its_count`
  - `tests/unit/tasks/test_host_cpu_counts.py::test_the_logical_cpus_line_meets_the_contract`

### D2: Report with the host task under mise, and with `getconf` in bash otherwise

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - set up mise in the three toolchain-less jobs to run the host task
  - use the shell form everywhere
- **Why**: the release, approval and deploy jobs stay free of toolchain
  setup, while jobs that have mise print the fuller four-line report.
- **Cost**: two forms whose agreement is proven only on the Linux and macOS
  GitHub-hosted runners; a Windows job must set up mise.
- **Enforced at**: `tests/unit/tasks/cpu_count_report_rules.py` — `def has_the_right_form(job: Mapping, step_index: int) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/test_cpu_count_report_workflow.py::test_a_cpu_count_report_uses_the_host_task_straight_after_mise_is_set_up`
  - `tests/unit/tasks/test_host_cpu_counts.py::test_the_shell_form_meets_the_contract_with_the_same_count`

### D3: The CPU-count report needs only what mise's postinstall hook installs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `depends = ["deps:install:python"]`
- **Why**: the report runs in every mise job; a full `uv sync --all-groups`
  in each would add time to jobs that never needed it.
- **Cost**: that `invoke` and `psutil` load from the `build` group alone is
  backstopped only by CI runs, not by a local test.
- **Enforced at**: `mise.toml` — `run = "invoke host.cpu-counts"`
- **Pinned by**: `tests/unit/tasks/test_host_cpu_counts.py::test_the_cpu_count_report_needs_only_what_mise_installs`

### D4: A CPU-count report is unconditional and may fail its job

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `continue-on-error: true` or an `if:` on the step
- **Why**: a job failing is preferred to a silently missing contract line.
- **Cost**: a diagnostic step on the release and deploy path can fail it.
- **Enforced at**: `tests/unit/tasks/cpu_count_report_rules.py` — `and "if" not in step`
- **Pinned by**: `tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_report_rejects_known_bad_shapes`

### D5: Hold `main.yml` and every workflow pushed on a `ci-experiment/` branch

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold every workflow, `runtime-pin-guard.yml` included
- **Why**: measurement reads only `main` and experiment runs; the
  schedule-only guard would gain a step nobody reads.
- **Cost**: an experiment workflow triggered otherwise than by a push to a
  `ci-experiment/` branch escapes the invariant.
- **Enforced at**: `tests/unit/tasks/cpu_count_report_rules.py` — `CI_EXPERIMENT_BRANCH_PREFIX = "ci-experiment/"`
- **Pinned by**:
  - `tests/unit/tasks/test_cpu_count_report_workflow.py::test_a_workflow_a_ci_experiment_push_would_run_is_held`
  - `tests/unit/tasks/test_cpu_count_report_workflow.py::test_a_ci_experiment_workflow_is_held_to_the_cpu_count_report`

### D6: Name each case of a parametrised Vitest table by its value

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - identify a Vitest test by its name and its order within the file
  - let the reader collapse same-named tests as attempts
- **Why**: the identity rule holds only if every test prints its own name;
  order-based identity drifts as tests move, and collapsing undercounts.
- **Cost**: four test titles in the frontend suite change.
- **Enforced at**: `cli/visualiser/frontend/src/components/StatusBadge/StatusBadge.test.tsx` — `] as const)("non-string value %s → neutral", (value) => {`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_vitest_s_verbose_reporter_names_each_parametrised_case_apart`

### D7: Pin zero-tests detection against trimmed real reporter captures

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hand-written reporter output only
- **Why**: detection reads the reporters' real text; a capture shows what
  they print, and a version sidecar forces a recapture on a bump.
- **Cost**: the captures must be retaken when Vitest or Playwright is bumped.
- **Enforced at**: `tests/unit/tasks/test_cargo_and_node_lanes.py` — `_REPORTER_CAPTURES = Path(__file__).parent / "fixtures/test-reporters"`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_vitest_captures_were_taken_with_the_locked_vitest`
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_playwright_captures_were_taken_with_the_pinned_playwright`

### D8: The tasks choose the naming reporters, ahead of the trailing selection

- **Decided in**: plan
- **Status**: active
- **Alternatives**: configure reporters in `vite.config.ts`,
  `playwright*.config.ts`, `package.json` or the workflow
- **Why**: the lane commands are composed and pinned in the tasks; a reporter
  set there holds for every caller, and keeping the selection last keeps the
  filter-placement tests unchanged.
- **Cost**: a developer running `npm run test` directly sees the default
  reporter, not the lane's.
- **Enforced at**:
  - `tasks/test/filters.py` — `def npm_test_script_arguments(reporter: str, selection: str) -> str:`
  - `tasks/test/filters.py` — `VITEST_REPORTER_NAMING_EACH_TEST = "--reporter=verbose"`
  - `tasks/test/filters.py` — `PLAYWRIGHT_REPORTER_NAMING_EACH_TEST = "--reporter=list"`
  - `tasks/test/e2e.py` — `f"{PLAYWRIGHT_REPORTER_NAMING_EACH_TEST} --project visual-regression"`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_frontend_lane_names_each_test_it_runs`
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_host_e2e_lane_names_each_test_it_runs`
  - `tests/unit/tasks/test_e2e_docker.py::TestDockerVisualCommand::test_bash_payload_is_npm_ci_then_compare_without_locale_gen`

### D9: Name the npm-script argument composer `npm_test_script_arguments`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `test_script_arguments`, as the plan named it
- **Why**: pytest collects any `test_`-prefixed function a test module
  imports, so a production function with that prefix would be run as a test
  the first time a test imported it.
- **Cost**: none beyond departing from the plan's name.
- **Enforced at**: `tasks/test/filters.py` — `def npm_test_script_arguments(reporter: str, selection: str) -> str:`
- **Pinned by**: `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_frontend_lane_passes_the_filter_to_vitest_after_npm_s_separator`

### D10: Name each libtest pass by the feature set it builds, printed before it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - identify a pass by its test binary's hash
  - merge the two `test:unit:visualiser` passes into one
- **Why**: a test compiled under both feature sets is otherwise named twice
  with nothing but a binary hash to tell the passes apart; the heading makes
  (pass, test path) unique without changing which tests run.
- **Cost**: one extra log line per pass; the heading must keep naming the
  features its command builds.
- **Enforced at**:
  - `tasks/shared/ci_log_contract.py` — `LIBTEST_PASS = "libtest pass"`
  - `tasks/test/filters.py` — `class LibtestPass:`
  - `tasks/test/filters.py` — `print(test_pass.heading)`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_the_unit_visualiser_lane_names_each_pass_before_its_tests`
  - `tests/unit/tasks/test_cargo_and_node_lanes.py::test_each_libtest_pass_is_named_for_the_features_it_builds`
  - `tests/unit/tasks/shared/test_ci_log_contract.py::test_a_libtest_pass_heading_reads_its_feature_set`
