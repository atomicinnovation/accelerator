---
type: "codebase-research"
id: "2026-12-20-PP-1045-ci-cpu-count-and-test-identities"
title: "Where every CI job could report its CPU count and how every test lane names its tests"
date: "2026-12-20T17:34:43+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1045"
parent: "work-item:PP-1045"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
topic: "Where every CI job could report its CPU count and how every test lane names its tests"
tags: ["research", "codebase", "build-system", "ci", "workflows", "test-lanes", "playwright", "vitest", "nextest", "pytest"]
revision: "a0bd87367328dbc34016874af2a1b5d0eb36cd35"
repository: "accelerator"
last_updated: "2026-12-20T17:34:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Where every CI job could report its CPU count and how every test lane names its tests

**Date**: 2026-12-20T17:34:43+00:00
**Author**: Toby Clemson
**Git Commit**: a0bd87367328dbc34016874af2a1b5d0eb36cd35
**Branch**: jj workspace `pp-1045` (no bookmark; parent `lqsrvlxp`)
**Repository**: accelerator

## Research Question

For PP-1045 (make every CI job report its CPU count, enforce it with a
workflow invariant over `main.yml` and `ci-experiment/**` workflows, and make
every test lane name each test it runs), find out:

- where `host:cpu-counts` is defined and which jobs run it today;
- how jobs that do not install the toolchain could print the same line;
- how `tests/**/test_workflows.py` asserts workflow invariants;
- how each `mise run test:*` leaf and its runner reports test names on CI
  today;
- how reporter flags are configured under `tasks/`;
- which tests guard those tasks.

## Summary

- **The CPU-count task.**
  - `host:cpu-counts` is declared at `mise.toml:887-890` and implemented in
    `tasks/host.py:15-30`. It prints `logical CPUs (psutil): <n>` among four
    lines.
  - The task `depends` on `deps:install:python`. It also shells out to
    `node`.
  - Only `test-unit` (`main.yml:89-90`) and `test-integration`
    (`main.yml:186-187`) run it.
- **Jobs without the toolchain.**
  - Exactly three jobs do not set up mise: `ci-passed`, `approve-release` and
    `deploy-docs`. This matches the work item.
  - `release` and `build-docs` do set up mise, so they take the
    `mise run host:cpu-counts` form.
  - All three toolchain-less jobs run on `ubuntu-latest` with bash as the
    default shell. `getconf _NPROCESSORS_ONLN` is available there.
  - `deploy-docs` has no `run:` steps today. A test pins its joined run text
    as empty (`test_workflows.py:611-615`), so that test must change.
- **No workflow triggers on `ci-experiment/**` today.** The only other
  workflow, `runtime-pin-guard.yml`, is schedule/dispatch only and has no
  CPU-count step. The invariant must parse `wf[True]["push"]["branches"]`,
  because PyYAML reads `on` as `True`.
- **Existing workflow guards.**
  - `test_workflows.py` already guards the CPU-count step, but only by step
    *name* in two jobs (`:747-776`).
  - Its negative tests mutate a `deepcopy` of the parsed workflow and expect
    a plain invariant function to raise (`:414-467`, `:633-651`).
  - `tests/unit/tasks/mise_task_graph.py:11,58-63` already provides
    `tasks_run_by(job)`, which parses `mise run <task>` from steps. It is the
    natural building block for the "before any other `mise run`" rule.
- **Test lanes.**
  - pytest lanes (all hard-coded `-v`), libtest lanes (`cargo test`), nextest
    lanes and node `--test` lanes (`--test-reporter=tap`) all name passing
    tests on CI.
  - Playwright (`test:e2e:visualiser*`) has no reporter configured, so under
    `CI` it falls back to `dot`. The docker lane forces `CI=1`, so it prints
    `dot` locally too.
  - Vitest (`test:unit:frontend`) uses the `default` reporter.
- **The task tests pin exact commands.**
  - The Vitest and Playwright command lines are pinned exactly in
    `tests/unit/tasks/test_cargo_and_node_lanes.py` and
    `tests/unit/tasks/test_e2e_docker.py`.
  - The `--filter` selection must remain the trailing tokens.
  - Zero-tests detection parses Vitest's `Tests` summary line and
    Playwright's "No tests found" text (`tasks/test/filters.py`). The new
    reporters must keep both.
- **Lanes that may not meet the "named once, unique" rule.** These are
  flagged for verification:
  - `test:unit:visualiser` runs the same lib tests in two `cargo test`
    passes with different features.
  - nextest retries four `fetch_doi` tests (`retries = 2`).
  - The docker Playwright config has `retries: 1`.

## Detailed Findings

### `host:cpu-counts` today

- **What it prints.** `tasks/host.py:15-30` prints four `label: value` lines:
  - `physical cores (psutil)`
  - `logical CPUs (psutil)`, which is `psutil.cpu_count()`
  - `usable CPUs (os.process_cpu_count)`
  - `available parallelism (Node)`, which comes from
    `context.run("node -p \"require('node:os').availableParallelism()\"", hide=True)`

  A `None` count prints as `unknown`.
- **Declaration and registration.**
  - `mise.toml:887-890` declares it with `depends = ["deps:install:python"]`
    and `run = "invoke host.cpu-counts"`.
  - The task is registered in `tasks/__init__.py:12,68`.
- **Cost and requirements.**
  - Each new CPU-count step runs `deps:install:python` (a `uv sync`) first.
    Every mise job installs the full toolchain (`install: true`), so Node is
    present.
  - The 2026-12-16 research read real logs and used the `logical CPUs
    (psutil)` line from these runs to split macOS jobs into 3- and 5-CPU
    strata.
- **Its tests.**
  - `tests/unit/tasks/test_host_cpu_counts.py` stubs `Context` with
    `mocker.MagicMock(spec=Context)` and captures stdout with `capsys`.
  - It extracts each line with `^{label}: (\S+)$` (multiline). A test for the
    contract pattern `logical CPUs \(psutil\): (\d+)` fits that pattern.
- **psutil vs the shell form.**
  - On Linux, `psutil.cpu_count()` uses `sysconf(SC_NPROCESSORS_ONLN)`, the
    same source as `getconf _NPROCESSORS_ONLN`.
  - On macOS, psutil reads `hw.logicalcpu` and getconf reads the online
    count. These agree on GitHub-hosted VMs.
  - Every toolchain-less job is Linux, so the macOS comparison in the
    acceptance criteria is a one-off manual check.

### Jobs in `main.yml` and where a CPU-count step would go

**Triggers.**
- `push` on `main` only (`:3-6`).
- `pull_request` opened/reopened/synchronize (`:7-11`).
- There is no `defaults:`, no `shell:` override and no Windows runner.
- There are no composite actions (`.github/actions/` does not exist). Every
  toolchain job calls `jdx/mise-action@e6a8b39…` directly.

| Job (line) | OS | mise setup | First other `mise run` | Notes for placement |
|---|---|---|---|---|
| test-unit (20) | ubuntu, macos | l.43 | `test:unit` l.97 | already has CPU-count step l.89-90 |
| test-integration (105) | ubuntu, macos | l.128 | `test:integration` l.194 | already has CPU-count step l.186-187 |
| test-e2e (202) | ubuntu-24.04, macos | l.221 | `test:e2e` l.261 | |
| test-visual-regression (269) | ubuntu | l.282 | `test:e2e:visualiser:docker` l.322 | |
| check-build-system (330) | ubuntu | l.338 | `build-system:check` l.350 | |
| check-visualiser-server (355) | ubuntu | l.377 | `server:check` l.423 | |
| check-cli (431) | ubuntu | l.452 | `cli:check` l.495 | |
| check-supply-chain (503) | ubuntu | l.516 | `deny:check` l.532 | |
| check-architecture (534) | ubuntu | l.550 | **`deps:install:nightly` l.565 (step 4, before cache-pins and rust-cache)** | CPU-count step must sit before rust-cache here |
| check-attribution (624) | ubuntu | l.644 | `notices:check` l.686 | |
| check-visualiser-frontend (688) | ubuntu | l.696 | `frontend:check` l.708 | |
| check-measure-harness (710) | ubuntu, macos | l.741 | `test:integration:measure` l.757 | push-only, `continue-on-error`, not in `ci-passed` |
| check-docs (759) | ubuntu | l.772 | `docs:check` l.784 | |
| ci-passed (786) | ubuntu | none | none (one `jq` step l.806-809) | shell form; `permissions: {}`; `if: always()` |
| assemble-runtime (817) | ubuntu | l.826 | `vendor:check-trust-anchors` l.841 | push-only |
| smoke-runtime (884) | macos-latest, macos-15-intel, ubuntu-latest, ubuntu-24.04-arm | l.902 | `vendor:smoke-runtime` l.922 | push-only |
| prerelease (924) | macos | l.987 | `prerelease:prepare` l.1042 | push-only |
| approve-release (1084) | ubuntu | none | none (`echo` l.1111-1112) | shell form; behind `release` environment approval |
| release (1114) | macos | l.1163 | `release:prepare` l.1224 | after approval |
| build-docs (1304) | ubuntu | l.1320 | `docs:build` l.1332 | after release |
| deploy-docs (1339) | ubuntu | none | none (only `configure-pages`, `deploy-pages`) | shell form; first `run:` step in this job |

**Other details that matter for placement.**
- **Steps before the first task.** Many jobs run shell steps between mise
  setup and their first task: the `cache_pins` `uv run … python -m
  tasks.shared.cache_pins` step, rust-cache, and the "Hand the cache state"
  step (for example l.57-62). None of them is a `mise run`, so the rule
  allows the CPU-count step to sit just before each job's first task.
- **check-architecture is the exception.** There, `mise run
  deps:install:nightly` comes before rust-cache. The rust-cache rule set
  (`tests/unit/tasks/rust_cache_rules.py`, for example
  `TOOLCHAIN_INSTALLED_LATE` and `tasks_reached_before_rust_cache`) looks at
  the tasks reached before rust-cache. A new `host:cpu-counts` step there
  adds `deps:install:python` to that set. Run `test_rust_cache_workflow.py`
  after placing it.
- **The `release` job parses oddly.** It ends with a job-level comment block
  (l.1293-1297) followed by a step-indented "Raise the job's annotations"
  step (l.1299-1303), which parses as `release`'s last step.
- **`ci-passed` needs** (`:791-803`): test-unit, test-integration, test-e2e,
  test-visual-regression, check-build-system, check-visualiser-server,
  check-cli, check-supply-chain, check-architecture, check-attribution,
  check-visualiser-frontend, check-docs.
  `test_the_gate_waits_on_every_blocking_pull_request_check`
  (`test_workflows.py:852-856`) derives this set. Adding steps does not
  change it.
- **The `ci-passed` gate step is executed by a test.**
  `test_the_gate_passes_only_when_every_check_succeeded`
  (`test_workflows.py:864-885`) assumes the job has a **single** step.
  `_run_gate` unpacks it and runs `bash -c step["run"]`. Adding a CPU-count
  step as the first step of `ci-passed` breaks that helper, which must then
  select the gate step by name.
- **`deploy-docs` has a test that its run text is empty.**
  `test_deploy_docs_runs_no_build_commands` (`test_workflows.py:611-615`)
  asserts the joined `run:` text is empty. An `echo`/`getconf` step breaks
  it, so it must allow the CPU-count step.

### `ci-experiment/**` workflows

- No workflow in `.github/workflows/` references `ci-experiment`, and no
  test does either. PP-1015 will add these workflows.
- The invariant must select workflows by `wf[True].get("push", {})
  .get("branches", [])` containing `ci-experiment/**`, or by a glob match
  against it.
- The existing all-workflows parametrisation is
  `sorted((REPO_ROOT / ".github/workflows").glob("*.yml"))` with
  `ids=lambda path: path.name` (`test_workflows.py:717-738`). Selecting the
  experiment workflows can reuse it.

### How `test_workflows.py` asserts invariants

`tests/unit/tasks/test_workflows.py` (900 lines) runs in the
`test:unit:tasks` lane (`mise.toml:306-312`, `tasks/test/unit.py:76-86`).

- **Loading and helpers.**
  - The `wf` fixture (`:132-134`) is `yaml.safe_load(WORKFLOW.read_text())`,
    re-read for each test. `REPO_ROOT` is `Path(__file__).resolve().parents[3]`.
  - Helpers: `_all_steps`, `_needs`, `_step_action`, `_step_index(job,
    name)` (`:750-753`), `_job_run_text` (`:494-495`), `_workflow_uses(path)`
    (`:703-707`).
- **Step order.** Every order check compares list indices. The CPU-count
  test (`:762-768`) matches *step names* ("Report the runner's CPU counts"
  before "Run unit tests" / "Run integration tests"). `:771-776` asserts
  `run == "mise run host:cpu-counts"` exactly.
- **Run-text matching.** This file never applies a regex to `run:` text.
  The regex `_MISE_RUN = r"\bmise run (?P<task>[^\s;&|]+)"` and
  `tasks_run_by(job)` live in `tests/unit/tasks/mise_task_graph.py:11,58-63`,
  and are tested in `test_mise_task_graph.py:32-41`. That test already uses
  `{"run": "mise run host:cpu-counts"}` as example data.
- **Negative tests** follow one pattern. The invariant is a plain function
  that raises `AssertionError` (`_invariants` at `:70-113`,
  `_isolation_invariants` at `:506-533`). A parametrised test applies each
  mutation to `copy.deepcopy(wf)` and expects `pytest.raises(AssertionError)`
  (`:462-467`, `:651`).
- **The richer findings pattern** in `tests/unit/tasks/test_rust_cache_workflow.py`:
  - `rust_cache_findings(wf, repo)` returns a list of `Finding` values, each
    with a `Rule` enum.
  - `RULE_FIXTURES` (`:358-579`) are `pytest.param(breakage, Rule.X, id=…)`
    entries.
  - The test asserts that each breakage reports exactly its rule
    (`:582-596`).

  The acceptance criteria name three bad fixtures: a missing step, a step
  after another `mise run`, and an experiment workflow without the step.
  They map onto either pattern. The repo has no fixture YAML files; every
  negative test mutates the real workflow, or an inline dict built to look
  like it.
- **No negative tests yet.** The existing CPU-count, runtime-cache,
  `ci-passed`-needs and pinning tests have none.

### How each test leaf names its tests on CI today

Shared plumbing:
- **Selections.**
  - `tasks/shared/selection.py:22-45` renders `--filter` for each runner:
    nextest `-E`, pytest `-k`, libtest positional, Vitest `-t`, node
    `--test-name-pattern`, Playwright `--grep`.
  - `tasks/test/filters.py:142-147` has `command_line(*parts)` and
    `npm_script_options(opts)`, which prefixes `-- `.
- **Lane runners.**
  - `run_pytest_lane` is at `filters.py:82-96`; exit 5 means nothing
    selected.
  - `run_nextest_lane` is at `filters.py:99-114`; it uses `pty=True`, and
    exit 4 means nothing selected.
  - `run_libtest_lane` is at `filters.py:156-174`; it sums
    `test result: …` lines.
- **Cargo output.** `run_cargo` (`tasks/shared/cargo.py:85-148`) injects
  JSON message format and echoes the human lines. nextest status lines go to
  stderr and stream through untouched.
- **No CI-specific flags.** Nothing under `tasks/test/` checks `CI` or
  `GITHUB_ACTIONS`. No workflow step sets reporter or verbosity environment
  variables. pytest's `addopts` is only `--import-mode=importlib`
  (`pyproject.toml:64-67`).

| Leaf | Runner (implementation) | Names each executed test on CI? | Retries / duplicates |
|---|---|---|---|
| test:unit:visualiser | libtest, **two passes** (`tasks/test/unit.py:28-57`) | yes, `test x ... ok` | **lib tests that compile in both feature sets (e.g. `path_normalisation_tests`) are named in both passes** |
| test:unit:frontend | Vitest via `npm --prefix … run test` → `vitest run` (`unit.py:62-73`; `package.json` `^5`, lockfile 5.1.0) | **no** — `default` reporter, no `reporters` in `vite.config.ts:66-88` | none |
| test:unit:tasks / frontend-licenses / vcs | pytest `-v` (`unit.py:76-110`) | yes | none |
| test:unit:cli | `cargo llvm-cov nextest` (or `nextest run` when `ACCELERATOR_COVERAGE=off`) (`tasks/test/cli.py:96-201`) | yes, `PASS [..]` (default status-level) | **`retries = 2` for four `fetch_doi` tests** (`cli/.config/nextest.toml:21-28`) |
| test:unit:design-automation | `node --test --test-reporter=tap` (`unit.py:126-157`) | yes, TAP `ok N - name` | none |
| test:integration:design-automation | `node --test --test-reporter=tap` (`tasks/test/integration.py:398-438`) | yes | none |
| test:integration:visualiser | libtest (`integration.py:37`) | yes | none |
| test:integration:visualiser-os-watcher | libtest, single test (`integration.py:72`) | yes | not run by CI |
| test:integration:dev | pytest `-n auto -v` (`integration.py:102`) | yes, `[gwN] … PASSED <nodeid>` | none |
| test:integration:tasks | pytest `-v` (`integration.py:127-133`) | yes | none |
| test:integration:{entrypoint, skill-invocation, evals, conformance, eval-fixtures, deny, pup, hooks, research, release-guard} | pytest `-v` | yes | none |
| test:integration:research-exhaustive | pytest `-v` | yes | not run by CI |
| test:integration:tracker-contract, arxiv-queue-stress | nextest | yes | not run by CI |
| test:integration:measure | smoke report (`tasks/measure.py:1151-1162`) | single check | main-push only |
| test:integration:fixture-size | size guard via `build:cli:fixture-size` (`tasks/build.py:396-433`) | single check | none |
| test:e2e:visualiser | Playwright `npm … run test:e2e` → `playwright test` (`tasks/test/e2e.py:31-62`) | **no** — no reporter configured, Playwright defaults to `dot` under `CI` (local: `list`) | `retries: 0` (`playwright.config.ts:12`); two projects (`resolved-styles`, `chromium`) with disjoint `testDir`s |
| test:e2e:visualiser:docker | Playwright in Docker, `bash -c "npm ci && npx playwright test --config playwright.docker.config.ts --project visual-regression [--grep …]"` with `-e CI=1` (`e2e.py:68-121,125-186`) | **no** — `dot` on CI *and locally* (forced `CI=1`) | **`retries: 1`** (`playwright.docker.config.ts:26`) |
| test:e2e:visualiser:docker:update | same + `--update-snapshots` | no | not run by CI |

CI runs these leaves:
- `test:unit` (all of its leaves) and `test:integration` (all of its
  leaves), each on ubuntu and macOS;
- `test:e2e`, which is `test:e2e:visualiser` only, on ubuntu-24.04 and
  macOS;
- `test:e2e:visualiser:docker` on ubuntu;
- `test:integration:pup` in `check-architecture`;
- `test:integration:measure` in `check-measure-harness`, on main pushes.

The `test:integration` roll-up (`mise.toml:552-569`) excludes
visualiser-os-watcher, measure, pup, tracker-contract, research-exhaustive
and arxiv-queue-stress.

### Where the reporter flags would go, and the tests that pin them

**What exists today.**
- No reporter is configured in either Playwright config or in
  `package.json`. `"test": "vitest run"` and `"test:e2e": "playwright test"`
  carry no flags.
- The only explicit reporter flags in `tasks/` are the node TAP ones
  (`tasks/test/unit.py:153`, `tasks/test/integration.py:433`). They are
  pinned in `test_cargo_and_node_lanes.py:443-472`.

**Commands pinned exactly.** A reporter flag changes each of these:
- `test_cargo_and_node_lanes.py:301-304`: frontend `==
  [f"npm --prefix {FRONTEND} run test"]`.
- `test_cargo_and_node_lanes.py:307-320`: the filtered frontend argv ends
  with `"--", "-t", "copy text"`.
- `test_cargo_and_node_lanes.py:578-581`: host e2e `==
  [f"npm --prefix {FRONTEND} run test:e2e"]`.
- `test_cargo_and_node_lanes.py:584-589`: `[-3:] == ["--", "--grep",
  "kanban renders"]`.
- `test_cargo_and_node_lanes.py:659-665`: the docker payload ends with
  `--grep …`.
- `tests/unit/tasks/test_e2e_docker.py:104-112`: the exact docker bash
  payload. Lines `114-134` cover where `--update-snapshots` and `--grep`
  go.

**Where the flag fits.**
- The `--filter` selection must stay the trailing tokens.
- For the npm-script lanes, a flag must follow npm's `--`. It therefore
  joins the argument to `npm_script_options(...)`, and the lane always
  passes `--`.
- In the docker lane, the flag goes inside the `bash -c` payload, before
  `--grep`.
- In `test_mise.py:589-648`, `_CARGO_AND_NODE_LANES` pins each lane's
  mise `run` line and its help. These need no change if the flag is added
  in Python.

**Zero-tests detection must keep working** (`tasks/test/filters.py`).
- **Vitest.**
  - `_VITEST_TESTS_SUMMARY = r"^\s*Tests\s+(?P<counts>.*)$"` (`:66-67`) and
    `vitest_tests_run` (`:190-197`) strip ANSI and sum
    `(\d+) (?:passed|failed)`. If there is no summary line, they raise
    `Exit`.
  - This runs only for filtered runs (`unit.py:72`).
  - The `verbose` reporter keeps the default summary. A `json`, `junit` or
    `dot`-only reporter would break it.
- **Playwright.**
  - The check is a substring, `"No tests found"`, over the `UnexpectedExit`
    stdout and stderr (`:59`, `:129-139`).
  - Playwright prints that error itself, not through the reporter, so
    `list` should keep it. Verify it on a real run.
- **Tests that cover the detection.**
  - Vitest fixtures: `test_cargo_and_node_lanes.py:280-368`.
  - Playwright `UnexpectedExit` fixtures: `test_cargo_and_node_lanes.py:568-681`.
  - pytest lanes: `tests/unit/tasks/test_pytest_lanes.py`.
  - The filter registry and help parity:
    `tests/unit/tasks/test_mise.py:436-711`.
- **The measurement harness parses nextest output**
  (`tasks/shared/build_measurement/test_durations.py:23-26`, `timeline.py`),
  which this item does not change.

## Code References

- `tasks/host.py:15-30`: the `host:cpu-counts` body and the line labels
- `mise.toml:887-890`: the `host:cpu-counts` declaration (depends on
  `deps:install:python`)
- `.github/workflows/main.yml:89-90,186-187`: the two existing CPU-count
  steps
- `.github/workflows/main.yml:565`: `check-architecture` runs
  `deps:install:nightly` before rust-cache
- `.github/workflows/main.yml:786-809,1084-1112,1339-1360`: the jobs with no
  toolchain
- `tests/unit/tasks/test_workflows.py:747-776`: the current CPU-count guards,
  by step name
- `tests/unit/tasks/test_workflows.py:611-615,864-885`: tests that a new
  step in `deploy-docs` or `ci-passed` would break
- `tests/unit/tasks/test_workflows.py:414-467,633-651`: the
  mutate-a-deepcopy negative-test pattern
- `tests/unit/tasks/test_workflows.py:717-738`: parametrisation over every
  workflow file
- `tests/unit/tasks/mise_task_graph.py:11,58-69`: `tasks_run_by` and
  `tasks_reached_by`
- `tests/unit/tasks/test_rust_cache_workflow.py:358-596`,
  `tests/unit/tasks/rust_cache_rules.py:79-200`: the Rule/Finding pattern
  and the rust-cache ordering rules
- `tests/unit/tasks/test_host_cpu_counts.py`: the CPU-count line tests
- `tasks/test/unit.py:28-57`: the two-pass `test:unit:visualiser` lane
- `tasks/test/unit.py:62-73`: the Vitest lane
- `tasks/test/e2e.py:31-62,68-121,125-186`: the Playwright host and docker
  lanes
- `tasks/test/filters.py:57-71,117-147,183-212`: runner-output parsing and
  command building
- `tasks/shared/selection.py:22-58`: how each runner's filter is rendered
- `cli/visualiser/frontend/playwright.config.ts:12-37`,
  `playwright.docker.config.ts:26-36`: retries and projects, with no
  reporter
- `cli/visualiser/frontend/vite.config.ts:66-88`: the Vitest `test` block,
  with no reporters
- `cli/.config/nextest.toml:21-28`: the `fetch_doi` retries
- `tests/unit/tasks/test_cargo_and_node_lanes.py:280-368,443-472,568-681`:
  the tests that pin lane commands and zero-tests detection
- `tests/unit/tasks/test_e2e_docker.py:48-134`: the docker command builder
  tests
- `tests/unit/tasks/test_mise.py:436-711`: filter help parity and the lane
  registry

## Architecture Insights

- **The runner choice is pushed into tasks, not the workflow.** The
  workflow only says `mise run test:*`. Reporter changes in
  `tasks/test/*.py` therefore reach CI and `default` alike, as PP-961
  requires. Nothing in `tasks/test/` branches on `CI`. The one CI/local
  difference is Playwright's own default reporter, which switches on `CI`.
  An explicit `--reporter` flag removes that difference.
- **Two ways to write workflow invariants.** One is an assertion function
  plus deepcopy mutations (`test_workflows.py`). The other is a Rule/Finding
  catalogue with named breakages (`test_rust_cache_workflow.py`). The second
  gives precise failure reasons ("job X lacks the CPU-count step") and is
  the house style for multi-rule guards.
- **Workflow-to-task tracing already exists.** `tasks_run_by` and
  `tasks_reached_by` map steps to mise tasks. "Runs another `mise run`
  task" can therefore be expressed through `tasks_run_by(job)` rather than a
  new regex.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`:
  - It recorded `host:cpu-counts` in `test-unit` and `test-integration`
    only.
  - It showed macOS integration jobs split into 3-CPU (about 30.7 min
    median) and 5-CPU (about 12.1 min) strata, using the `logical CPUs
    (psutil)` line.
  - It recommended running `host:cpu-counts` in every job.
- `meta/work/PP-1020-build-the-ci-timing-tool.md`: its reader matches
  `logical CPUs \(psutil\): (\d+)` and records each lane's test identities
  and count. Its pre-PP-1045 run 49881498629 records the CPU counts of the
  other jobs as missing.
- `meta/reviews/work/PP-1045-…-review-1.md`: the work item review that
  preceded this research.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- **The two `cargo test` passes in `test:unit:visualiser`.** Tests compiled
  under both feature sets are printed twice, once in each pass. Under the
  requirement that a test is "named once, under a name unique within the
  leaf", the lane does not comply. The work item says such a lane becomes a
  follow-up item, unless PP-1020's reader treats the pass as part of the
  identity. Confirm against a CI log, then decide.
- **Retries.**
  - nextest prints a retried `fetch_doi` test once per attempt (`TRY n`
    lines). The docker Playwright lane (`retries: 1`) prints a retried test
    again under `list`.
  - Should "a retried test is named once" be met by the reader
    de-duplicating attempts, which needs no runner change, or by the
    runners? Only the first keeps "no test is skipped or changed" intact.
- **The Vitest 5 `verbose` reporter.** `node_modules` was not installed, so
  it was not confirmed that `verbose` in Vitest 5.1 names every test, once,
  with its file and describe path, and keeps the `Tests  N passed` summary
  that `vitest_tests_run` parses.
- **Playwright `list` output.** It was not confirmed that `list` prints one
  line per test with no TTY (no in-place updates), or that "No tests found"
  still reaches the captured stdout/stderr.
- **Uniqueness in the node `--test` TAP lanes.** Only top-level test points
  are counted (`filters.py:200-212`). It was not checked whether test titles
  are unique across files. Check during verification.
- **The `ci-passed` and `deploy-docs` tests.** Adding the shell-form step
  means changing `_run_gate` (`test_workflows.py:864-872`), which assumes
  one step, and the empty-run-text assertion for `deploy-docs` (`:611-615`).
  Neither change weakens a check, but each is a test edit to plan for.
