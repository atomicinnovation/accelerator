---
type: "codebase-research"
id: "2026-12-29-PP-1108-running-the-build-system-unit-tests-under-xdist"
title: "What running test:unit:tasks under pytest-xdist touches"
date: "2026-12-29T17:52:24+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1108"
parent: "work-item:PP-1108"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory"]
topic: "What running test:unit:tasks under pytest-xdist touches"
tags: ["research", "codebase", "build-system", "ci", "pytest-xdist", "test-unit", "ci-experiment", "ci-timing"]
revision: "437f0e584fc6196a8cf49531faf3aae5e8f68e91"
repository: "accelerator"
last_updated: "2026-12-29T17:52:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What running test:unit:tasks under pytest-xdist touches

**Date**: 2026-12-29 17:52 UTC
**Author**: Toby Clemson
**Git Commit**: 437f0e58 (working copy on main `c5a37b17`)
**Branch**: none (jj workspace `opt-xdist` at main@origin)
**Repository**: accelerator

## Research Question

For PP-1108: what does running `test:unit:tasks` under pytest-xdist touch —
the lane and its pin, shared state in `tests/unit/tasks`, every reader of the
lane's output, and the experiment and ledger workflow the change must follow?

## Summary

- The change is one string: `tasks/test/unit.py:87`'s
  `"uv run pytest tests/unit/tasks -v"` gains `-n <count>` before `-v`, as
  `test:integration:dev` already does (`tasks/test/integration.py:116`). The
  `-k` filter stays last (`tasks/test/filters.py:146-147`), and the "nothing
  selected" rule reads pytest's exit code 5, which xdist keeps.
  `tests/unit/tasks/test_pytest_lanes.py:42-45` pins the command and is the
  only test that fails on the change.
- `pytest-xdist` 3.8.0 is already on main (`pyproject.toml:42`,
  `uv.lock:561-568`). The change must not touch `pyproject.toml` or
  `uv.lock`: `ci-experiment:push` refuses an attempt whose protected files
  differ from the base (`tasks/ci_experiment/admission.py:19`). So the
  worker count lives in the lane command, not in `addopts`.
- Every reader of the lane's output already reads xdist's form, through one
  reader (`tasks/shared/ci_timing/runner_reports.py:48-95`), pinned by a real
  xdist 3.8.0 fixture. No consumer uses line order, timestamps or position.
  No figure changes. Only the "first failing test" may differ between runs
  when several fail, because xdist's short summary follows completion order.
- No test writes into the repository, `$HOME` or a fixed `/tmp` path; all
  copies, VCS repos, locks and ledgers live under `tmp_path`. There are no
  session-scoped fixtures. The risks are CPU contention, not shared state:
  three elapsed-time bounds in `test_host_runner_speed.py`, a 0.2 s tick in
  `test_samplers.py`, 5 s handshakes in a few process tests, two
  module-scoped cargo builds repeated per worker, and one `free_port()`
  race.
- Locally (16-core Mac, base `c5a37b17`, nothing else in `test:unit`
  running), `-n 3` took 334 s against 732 s serially (−54%). Both runs
  reported the same 13,080 node IDs with identical outcomes: 13,077 passed,
  1 skipped, and the same 2 failures, which are environmental to this
  workspace (mise refusing an untrusted `mise.toml` in a parent directory,
  in `ci_experiment/test_generator.py::test_actionlint_reports_nothing_on_any_generated_workflow`
  and `baseline_coverage/test_named_commit_judgement.py::test_a_commit_changing_ci_is_rejected_naming_the_paths[jj-mise.toml]`).
  The idle 16-core figure says nothing about the 3- and 4-CPU runners
  beside `test:unit:cli`.
- The framework requires an Iteration entry per experiment slug, written
  before the push; `ci-experiment:push --job test-unit --measured-lane
  test:unit:tasks` per OS; `measure:compare-ci` per speed class (ubuntu
  calibrated fast/slow, macOS one uncalibrated class); `measure:check-coverage`
  over the PR's runs; and a post-merge comparison of 8 qualifying runs each
  side. By PP-1014's definition a change that removes, moves, skips or
  weakens nothing is not a gate change, so no Gate change entry is required
  unless a test is renamed or removed in the same CI-change commit.

## Detailed Findings

### The lane, its filter and its pin

- `tasks/test/unit.py:80-90`: `build_system` (`@task(name="tasks")`) calls
  `run_pytest_lane(context, "uv run pytest tests/unit/tasks -v",
  mise_task="test:unit:tasks", filter_=filter_)` with no env.
- `tasks/test/filters.py:86-100`: `run_pytest_lane` appends
  `selection.pytest()` (`-k '<expr>'`, `tasks/shared/selection.py:42-45`)
  through `command_line` (`:146-147`), inside `nothing_selected_on_exit`
  (`:121-130`), which turns exit code 5 (`_PYTEST_NO_TESTS_COLLECTED`, `:61`)
  into the "selected no tests" message only when filtered.
- Under xdist a `-k` expression that deselects everything still ends with
  "no tests ran" and exit code 5 (checked during PP-1108's stress test with
  `-n 2`).
- `tests/unit/tasks/test_pytest_lanes.py:9-54` maps each lane to its exact
  command; `test_an_unfiltered_lane_runs_its_command_unchanged` (`:76-82`)
  compares the string exactly. The filtered and exit-code tests (`:85-137`)
  check only the `-k` suffix and mocked exit codes. The `dev` lane's entry
  (`:10-13`) and `test_dev_integration_task.py:6-11` pin `-n auto`.
- `mise.toml:322-328`: `test:unit:tasks` depends on `deps:install:python`,
  has no `sources` or `env`. `mise.toml:369-371`: `test:unit` runs seven
  lanes in parallel; `[settings]` (`:43-53`) sets no `jobs`, so mise's
  default concurrency applies.
- `.github/workflows/main.yml:20-111`: job `test-unit`, name `Run unit tests`,
  matrix `ubuntu-latest` and `macos-latest`, runs `host:cpu-counts` and
  `host:runner-speed` (`:61-66`), then `mise run test:unit` (`:100-105`). No
  `MISE_JOBS` or `PYTEST_ADDOPTS` anywhere.
- `tasks/host.py:28-43`: `-n auto` takes psutil's physical core count, so it
  would give 16 locally and 3–4 on runners. `tasks/README.md` never mentions
  xdist.

### Shared state in `tests/unit/tasks`

No test writes outside `tmp_path`. Autouse isolation is per test:

- `tests/unit/tasks/conftest.py:35-51` (`outside_a_ci_cache_job`): clears the
  rust-cache env and `GH_TOKEN`, points `RUNNER_TEMP` and
  `GITHUB_STEP_SUMMARY` at tmp, and clears `cargo_metadata` and
  `cargo.default_guard` caches. `:54-67` stubs the overlay binaries; `:70-80`
  moves `frontend_dist` and its locks into tmp.
- `tests/unit/tasks/ci_experiment/conftest.py:4-8`: `XDG_STATE_HOME` in tmp,
  so the flock-guarded API-request ledger is per test.
- The real shared-fixtures root (`tasks/shared/shared_fixtures/runs.py:53-56`,
  `/tmp/accelerator-shared-fixtures-<uid>`) is replaced by the
  `shared_fixture_roots` fixture for every `test_cli.run` call
  (`test_rust.py:205` on `TestTestUnitCli`, `test_cli_permission_skip.py:16`).
- Every jj and git repository is built under `tmp_path`
  (`ci_experiment/jj_experiment.py:117-129`,
  `build_measurement/repositories.py:54-104`).
- Module-scoped fixtures (about 20, no session or package scope) are rebuilt
  in each worker that receives a test of the module. All are read-only
  parses except the venv in `ci_experiment/test_gate.py:247` and the cargo
  builds in `test_manifest.py:46-48` and `test_signing.py:39-41`
  (`tests/support/artefacts.py:69-83`, per-process cache `_CLAIMED` at
  `:31`), which queue on cargo's lock in the shared `cli/target`.
- Signal tests install and restore their handlers on the worker's main
  thread (`tasks/shared/signals.py:23-35`), which xdist 3.x keeps.

Contention risks, by likelihood:

| Risk | Where | Tests |
|---|---|---|
| Elapsed-time upper bounds (< 1.5 s, < 2.0 s, < 5.0 s) | `test_host_runner_speed.py:427-436`, `:456-465`, `:479-490` | 3 |
| Real spawn pools sized by `psutil.cpu_count()` | `test_host_runner_speed.py:158`, `:203`, `:222`, `:241`, `:478` | 6 |
| 0.2 s sampler tick before a 10 s wait | `test_samplers.py:186-201` | 1 |
| 5 s child-process handshakes | `shared_fixtures/test_runs.py:35`, `test_frontend_dist.py:48`, `test_locking.py:17`, `shared_fixtures/test_session.py:38` | several |
| 10 s deadlines with real subprocesses | `build_measurement/test_build_runner.py` | about 5 |
| Pytest collect subprocess per lane in the repo | `test_mise.py:610-633` | 12 |
| `free_port()` then bind | `shared/test_ports.py:7-12` | 1 |
| PID reuse after reaping | `test_processes.py:347-359` | 2 |

### Readers of the lane's output

- One reader: `tasks/shared/ci_timing/runner_reports.py`. Serial lines
  (`:49-51`), xdist lines `[gwN] [ N%] PASSED|FAILED <id>` (`:52-54`), split
  serial lines (`:55-56`), the summary (`:57-59`, passed plus failed), and the
  short summary `FAILED <id> - msg` for the failing test (`:408-410`,
  `:450-452`). xdist headers match nothing and are ignored.
- Pinned by `test_runner_reports.py:72-82` and `:453-457` against
  `tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-xdist.txt`,
  a real `-n 2` log with a parametrised id, a skip and a failure. It has no
  class-based id.
- `tasks/shared/ci_timing/lanes.py:50` maps `test:unit:tasks` to the reader;
  `_identified` (`:112-145`) marks identities `PER_TEST_LINES_NOT_RECOGNISED`
  when distinct names differ from the summary count. Under xdist they match,
  as serially.
- `measure:compare-ci`'s test-count guard
  (`tasks/shared/ci_timing/comparison.py:773-806`) reads summary counts only.
  The baseline inventory (`tasks/shared/ci_timing/baseline_inventory.py:548-562`,
  `tasks/shared/baseline_inventory/tests_and_lanes.py`) and
  `measure:check-coverage` (`tasks/shared/baseline_coverage/observations.py`)
  use sets of `leaf|os|node-id` identities. None depends on order.
- `tasks/ci_experiment/failed_repetitions.py:81-145` reads failing tasks from
  the saved record, built by `tasks/shared/ci_timing/failures.py:198-232`
  from mise's `ERROR task failed` lines and the short summary.
- Per-test durations from line data exist only for nextest
  (`tasks/shared/build_measurement/test_durations.py:23-26`). No workflow
  greps the unit job's log.

### The experiment and ledger workflow

- Push, per OS (`tasks/README.md:2173-2192`,
  `tasks/ci_experiment/commands.py:322-412`):
  `mise run ci-experiment:push -- --slug <slug> --base <main> --candidate
  <rev> --job test-unit --os <ubuntu-latest|macos-latest> --measured-lane
  test:unit:tasks`. The first push fixes base, candidate, job, OSes and
  measured lanes; later pushes top up.
- The experiment workflow copies the job, drops its `if:`, and rewrites
  `mise run test:unit` to `mise run --continue-on-error test:unit`
  (`tasks/ci_experiment/generator.py:299-345`).
- Budget (`tasks/README.md:2378-2416`, PP-1014): 1 macOS experiment job at a
  time (2 off-peak), 5 concurrent, 60 runs a day, 2 in flight; pause while
  real runs queue. A 5-per-arm macOS experiment needs at least 10 runs.
- Judge: `mise run measure:compare-ci -- --baseline <runs> --candidate <runs>
  --os ubuntu --figure 'job:<slug> / ubuntu-latest'`, and on macOS
  `--os macos --cpus 3`. Ubuntu is calibrated in two classes
  (`tasks/shared/ci_timing/runner_speed_calibration.toml:2-26`); macOS is one
  uncalibrated class with the same rules (`tasks/README.md:1312-1320`).
- Decision rule (`tasks/README.md:1354-1396`): at least 5 counted runs per
  class per arm; accepted when the candidate median is below the baseline
  minimum; rejected on any regression, any failed candidate task, or a
  fallen lane count.
- Iteration entry (`meta/measurements/PP-1014-experiment-ledger.md:40-74`):
  hypothesis, predicted saving and falsifier before the push (PP-1014 loop
  step 2); runs per arm, re-runs, decision, speed classes, measured saving,
  PR, post-merge comparison, status. Worked examples:
  `release-guard-canary-ubuntu` and `release-guard-canary-macos-3`.
- Post-merge: `measure:compare-ci` over the 8 qualifying `main.yml` runs
  before and after the merge, `--figure 'job:Run unit tests (<os>)'`, per
  class; a regression is a post-merge shortfall and a revert is proposed.
- Gate change: PP-1014 (`meta/work/PP-1014-...md:180-186`) defines one as
  anything that removes, moves, skips or weakens a test or check. A rename
  or removal in a commit touching `tasks/` cannot be accounted for with
  `--removed`/`--renamed` (`tasks/README.md:1872-1876`) and would need one.

## Code References

- `tasks/test/unit.py:80-90` — the lane
- `tasks/test/filters.py:61`, `:86-100`, `:121-130`, `:146-147` — command, exit-5 rule
- `tasks/test/integration.py:111-119` — the existing xdist lane
- `tests/unit/tasks/test_pytest_lanes.py:42-45`, `:76-82` — the pin
- `tasks/shared/ci_timing/runner_reports.py:48-95`, `:408-452` — the reader
- `tests/unit/tasks/fixtures/ci-timing/runner-reports/pytest-verbose-xdist.txt` — xdist fixture
- `tasks/shared/ci_timing/lanes.py:50`, `:112-145` — lane records
- `tasks/ci_experiment/admission.py:19` — protected files
- `tasks/ci_experiment/generator.py:182-345` — experiment job copy
- `tests/unit/tasks/test_host_runner_speed.py:427-490` — elapsed-time bounds
- `tests/unit/tasks/test_samplers.py:186-201` — sampler tick
- `tests/support/artefacts.py:31`, `:69-83` — per-process cargo build cache

## Architecture Insights

- The CI timing tool was made run-mode independent by PP-1045, so lane
  identities do not depend on serial or parallel execution.
- Test isolation in this suite is per test through autouse fixtures, which
  is what makes xdist cheap here; contention, not state, is the risk.
- The harness's protected-file rule means a lane's parallelism must be
  expressed in `tasks/`, not in `pyproject.toml`.

## Historical Context

- `meta/work/PP-956-parallelise-the-serial-test-suites.md` — added
  pytest-xdist and `-n auto` for `test:integration:dev`; required 10 counted
  runs passing and no skips or retries added; found flakes fixed rather than
  masked.
- `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`
  — CPU counts in every job, xdist-aware reader.
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` — listed
  `test:unit:tasks` as serial and not critical at about 6,450 tests; the
  `test_build_runner` reap flake (about 16 ubuntu failures).
- `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
  — owns the reap flake.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory.md`

## Open Questions

- Whether `-n 2` or `-n 3` is faster under the job's real contention
  (`test:unit:cli` compiling and running nextest beside it) can only be
  measured on the runners.
- Whether the contention-sensitive tests above fail on 3-CPU macOS under
  xdist; a local 16-core run cannot show it.
- Whether the merge watch outside the repository reads the short-summary
  form (as the in-repo reader does) or the progress lines.
