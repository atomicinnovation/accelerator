"""The saved runs of the committed baseline inventory fixture.

`main` run 101, the earliest attempt in the set, opens the window and ran
the Docker end-to-end lane, and its image build, that the baseline did
not. `main` run 103 was retried, and its second attempt is the baseline;
its first, on 5 CPUs, is left out.
Run 103/2's `ubuntu-latest` frontend leg reports one identity damaged,
which the recorded choices correct.
`main` run 107, the latest, failed its macOS measurement harness.
Pull-request runs 102 and 106 also run the cli unit tests, which no `main`
run does. Run 105, left out, ran its macOS unit tests on 5 CPUs, and run
104, left out, ran before PP-1045 merged. Run 100 is the
`runtime-pin-guard.yml` run. Probe run 900 contends with run 106.
PP-1015's pull request merged after the cut-off.

Beside the copies sit the listing slices, the saved pull requests and
the read log, as the operator script saves them.

The committed copies are these runs as `saved_run` writes them. Refresh
them with
`uv run --frozen python -m
tests.unit.tasks.shared.baseline_inventory.inventory_fixture`.
"""

import shutil
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    CHECKOUT,
    LICENCES,
    guard_run,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedCommit,
    SavedHolder,
    SavedJob,
    SavedPullRequest,
    SavedRun,
    SavedStep,
    SavedTask,
    listed_run,
    saved_contending_jobs,
    saved_listing,
    saved_pull_request,
    saved_read_log,
    saved_run,
)
from tests.unit.tasks.shared.ci_timing.doubles import api_job, runner_output

FIXTURE: Final = REPO_ROOT / "tests/unit/tasks/fixtures/baseline-inventory"
COPIES: Final = FIXTURE / "copies"
CHOICES: Final = FIXTURE / "choices.json"
EXPECTED: Final = FIXTURE / "expected"
FORMAT_DIGESTS: Final = FIXTURE / "format-digests.toml"

REPOSITORY: Final = "atomicinnovation/accelerator"
BASELINE_MAIN_RUN: Final = "103/2"
FIRST_BASELINE_ATTEMPT: Final = "103/1"
OLDER_MAIN_RUN: Final = "101/1"
LATEST_MAIN_RUN: Final = "107/1"
EARLIER_PULL_REQUEST_RUN: Final = "102/1"
LATER_PULL_REQUEST_RUN: Final = "106/1"
LEFT_OUT_ON_5_CPUS: Final = "105/1"
LEFT_OUT_BEFORE_THE_WINDOW: Final = "104/1"
RUNTIME_PIN_GUARD_RUN: Final = "100/1"
CONTENDING_RUN: Final = "900/1"

PUSH_ONLY: Final = "github.event_name == 'push'"
PULL_REQUEST_ONLY: Final = "github.event_name == 'pull_request'"
E2E_CONDITION: Final = (
    "github.event_name == 'pull_request' || vars.E2E_ON_MAIN == 'true'"
)
RELEASE_CONDITION: Final = (
    "github.event_name == 'push' && vars.RELEASE_READY == 'true'"
)
WORKFLOW: Final = f"""\
name: Main
on:
  push:
  pull_request:
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: {CHECKOUT}
      - name: Run cli checks
        run: mise run cli:check
      - name: Run cli unit tests
        if: {PULL_REQUEST_ONLY}
        run: mise run test:unit
      - name: Check licences
        run: {LICENCES}
  test-unit:
    name: Run unit tests
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - name: Run unit tests
        run: mise run test:unit:tasks
  test-frontend:
    name: Test frontend
    strategy:
      matrix:
        os: [ubuntu-latest, ubuntu-24.04-arm]
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - name: Restore the Rust cache
        uses: Swatinem/rust-cache@v2
      - name: Run frontend tests
        run: mise run test:unit:frontend
  test-e2e-docker:
    name: Test visualiser in Docker
    if: {E2E_CONDITION}
    runs-on: ubuntu-latest
    steps:
      - name: Run end-to-end tests
        run: mise run test:e2e:visualiser:docker
  smoke-runtime:
    name: Smoke runtime
    strategy:
      matrix:
        os: [ubuntu-latest, macos-15-intel]
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - name: Smoke the runtime
        run: mise run smoke:runtime
  check-measure-harness:
    name: Check measurement harness
    if: {PUSH_ONLY}
    continue-on-error: true
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - name: Check the harness
        run: mise run test:integration:measure
  ci-passed:
    name: CI passed
    needs: [check-cli, test-unit, test-frontend, smoke-runtime]
    runs-on: ubuntu-latest
    steps:
      - run: echo passed
  prerelease:
    name: Create prerelease
    if: {PUSH_ONLY}
    needs: ci-passed
    runs-on: macos-latest
    concurrency:
      group: accelerator-release
    steps:
      - name: Prepare prerelease
        run: mise run prerelease:prepare
  approve-release:
    name: Approve release
    if: {RELEASE_CONDITION}
    needs: prerelease
    environment: release
    runs-on: ubuntu-latest
    steps:
      - run: echo approved
  release:
    name: Create release
    needs: approve-release
    runs-on: macos-latest
    steps:
      - name: Publish release
        run: mise run release:publish
"""

_PASSING_TEST_2 = "test_lane.py::test_a_passing_test[2] PASSED"
_RUST_CACHE: Final = "Swatinem/rust-cache@v2"
_GATE_CREATED: Final = 200
_GATE_STARTED: Final = 205
_PRERELEASE_CREATED: Final = 300
_PRERELEASE_STARTED: Final = 900
_LOCK_RELEASED: Final = 600


def unit_tests_output() -> list[str]:
    return runner_output("pytest-verbose.txt")


def unit_tests_output_with_a_macos_only_test() -> list[str]:
    lines = []
    for line in unit_tests_output():
        lines.append(
            line.replace("collected 4 items", "collected 5 items").replace(
                "1 failed, 2 passed, 1 skipped in 0.42s ===",
                "1 failed, 3 passed, 1 skipped in 0.42s ===",
            )
        )
        if line.startswith(_PASSING_TEST_2):
            lines.append(
                "test_lane.py::test_a_macos_only_test PASSED"
                "                         [ 60%]"
            )
    return lines


def unit_tests_output_missing_a_test_line(lines: Sequence[str]) -> list[str]:
    return [line for line in lines if not line.startswith(_PASSING_TEST_2)]


def unit_tests_output_with_no_summary(lines: Sequence[str]) -> list[str]:
    return [line for line in lines if " skipped in 0.42s =" not in line]


@dataclass(frozen=True)
class _Timing:
    start: datetime

    def at(self, seconds: int) -> str:
        return f"{self.start + timedelta(seconds=seconds):%Y-%m-%dT%H:%M:%SZ}"


@dataclass(frozen=True)
class _FrontendLeg:
    cpus: int
    step_seconds: int
    cache: Sequence[str]


def _cache_log(key: str, *, restored_from: str | None, saved: bool) -> tuple:
    restore = (
        "No cache found."
        if restored_from is None
        else f'Restored from cache key "{restored_from}" full match: '
        f"{str(restored_from == key).lower()}."
    )
    return (
        "Cache Key:",
        f"  {key}",
        restore,
        *(["... Saving cache ..."] if saved else []),
    )


def _arm_cache(run_id: int, *, restored_from: str | None, saved: bool):
    return _cache_log(
        f"v0-rust-frontend-Linux-arm64-{run_id}",
        restored_from=restored_from,
        saved=saved,
    )


_LATEST_CACHE_KEY: Final = "v0-rust-frontend-Linux-x64"
_LATEST_CACHE: Final = _cache_log(
    _LATEST_CACHE_KEY, restored_from=_LATEST_CACHE_KEY, saved=False
)


def _job(
    timing: _Timing,
    job_id: int,
    name: str,
    *,
    os: str = "ubuntu-latest",
    cpus: int = 4,
    steps: Sequence[SavedStep],
    created: int = 0,
    started: int = 0,
    step_seconds: int = 10,
    conclusion: str | None = None,
    holders: Sequence[SavedHolder] = (),
) -> SavedJob:
    return SavedJob(
        job_id,
        name,
        labels=(os,),
        cpus=cpus,
        steps=tuple(steps),
        created_at=timing.at(created),
        started_at=timing.at(started),
        step_seconds=step_seconds,
        conclusion=conclusion,
        holders=tuple(holders),
    )


def _check_cli(
    timing: _Timing,
    *,
    pull_request: bool,
    format_seconds: str,
    lint_finished: bool = True,
) -> SavedJob:
    return _job(
        timing,
        1,
        "Check cli",
        steps=(
            SavedStep("Set up job"),
            SavedStep("Checkout code", command=CHECKOUT),
            SavedStep(
                "Run cli checks",
                command="mise run cli:check",
                tasks=(
                    SavedTask("format:cli", seconds=format_seconds),
                    SavedTask("lint:cli", finished=lint_finished),
                ),
            ),
            SavedStep(
                "Run cli unit tests",
                command="mise run test:unit",
                tasks=(
                    SavedTask(
                        "test:unit:cli", output=runner_output("nextest.txt")
                    ),
                ),
                ran=pull_request,
            ),
            SavedStep(
                "Check licences",
                command=LICENCES,
                tasks=(SavedTask("deny:check"),),
            ),
        ),
    )


def _unit_tests(
    timing: _Timing, job_id: int, os: str, *, cpus: int, output: Sequence[str]
) -> SavedJob:
    return _job(
        timing,
        job_id,
        f"Run unit tests ({os})",
        os=os,
        cpus=cpus,
        steps=(
            SavedStep(
                "Run unit tests",
                command="mise run test:unit:tasks",
                tasks=(
                    SavedTask("deps:install:python"),
                    SavedTask("test:unit:tasks", output=output),
                ),
            ),
        ),
    )


FRONTEND_TEST_AS_RAN: Final = "src/lane.test.ts > a lane > passes"
FRONTEND_TEST_AS_READ: Final = "src/lane.test.ts > a lane \ufffd passes"


def frontend_output_misread_on_the_runner() -> list[str]:
    return [
        line.replace(FRONTEND_TEST_AS_RAN, FRONTEND_TEST_AS_READ)
        for line in runner_output("vitest-verbose.txt")
    ]


def _frontend(
    timing: _Timing,
    job_id: int,
    os: str,
    leg: _FrontendLeg,
    output: Sequence[str] = (),
) -> SavedJob:
    return _job(
        timing,
        job_id,
        f"Test frontend ({os})",
        os=os,
        cpus=leg.cpus,
        step_seconds=leg.step_seconds,
        steps=(
            SavedStep(
                "Restore the Rust cache", command=_RUST_CACHE, log=leg.cache
            ),
            SavedStep(
                "Run frontend tests",
                command="mise run test:unit:frontend",
                tasks=(
                    SavedTask(
                        "test:unit:frontend",
                        output=output or runner_output("vitest-verbose.txt"),
                    ),
                ),
            ),
        ),
    )


def _end_to_end(timing: _Timing, job_id: int) -> SavedJob:
    return _job(
        timing,
        job_id,
        "Test visualiser in Docker",
        steps=(
            SavedStep(
                "Run end-to-end tests",
                command="mise run test:e2e:visualiser:docker",
                tasks=(
                    SavedTask("build:visualiser:docker"),
                    SavedTask(
                        "test:e2e:visualiser:docker",
                        output=runner_output("playwright-list.txt"),
                    ),
                ),
            ),
        ),
    )


def _smoke(timing: _Timing, job_id: int, os: str) -> SavedJob:
    return _job(
        timing,
        job_id,
        f"Smoke runtime ({os})",
        os=os,
        steps=(
            SavedStep(
                "Smoke the runtime",
                command="mise run smoke:runtime",
                tasks=(SavedTask("smoke:runtime"),),
            ),
        ),
    )


def _harness(
    timing: _Timing, job_id: int, os: str, *, failed: bool = False
) -> SavedJob:
    return _job(
        timing,
        job_id,
        f"Check measurement harness ({os})",
        os=os,
        cpus=3 if os == "macos-latest" else 4,
        conclusion="failure" if failed else None,
        steps=(
            SavedStep(
                "Check the harness",
                command="mise run test:integration:measure",
                tasks=(
                    SavedTask("test:integration:measure", finished=not failed),
                ),
            ),
        ),
    )


def _gate(timing: _Timing, job_id: int) -> SavedJob:
    return _job(
        timing,
        job_id,
        "CI passed",
        created=_GATE_CREATED,
        started=_GATE_STARTED,
        steps=(SavedStep("Run echo passed", command="echo passed"),),
    )


def _prerelease(
    timing: _Timing, job_id: int, *, step_seconds: int, lock_held: bool
) -> SavedJob:
    holders = (
        SavedHolder(
            run_id=99,
            job_id=990,
            name="Create prerelease",
            started_at=timing.at(-300),
            completed_at=timing.at(_LOCK_RELEASED),
        ),
    )
    return _job(
        timing,
        job_id,
        "Create prerelease",
        os="macos-latest",
        cpus=3,
        step_seconds=step_seconds,
        created=_PRERELEASE_CREATED,
        started=_PRERELEASE_STARTED,
        holders=holders if lock_held else (),
        steps=(
            SavedStep(
                "Prepare prerelease",
                command="mise run prerelease:prepare",
                tasks=(SavedTask("prerelease:prepare"),),
            ),
        ),
    )


def _skipped(job_id: int, name: str) -> SavedJob:
    return SavedJob(job_id, name, ran=False)


@dataclass(frozen=True)
class _MainRun:
    run_id: int
    head_sha: str
    created_at: str
    arm: _FrontendLeg
    latest_step_seconds: int
    prerelease_step_seconds: int
    attempt: int = 1
    run_started_at: str | None = None
    macos_cpus: int = 3
    ubuntu_unit_tests: Sequence[str] = ()
    latest_frontend_output: Sequence[str] = ()
    end_to_end: bool = False
    harness_failed: bool = False
    lock_held: bool = False

    def saved(self) -> SavedRun:
        timing = _Timing(
            datetime.fromisoformat(self.run_started_at or self.created_at)
        )
        latest = _FrontendLeg(4, self.latest_step_seconds, _LATEST_CACHE)
        return SavedRun(
            run_id=self.run_id,
            attempt=self.attempt,
            event="push",
            repository=REPOSITORY,
            workflow=WORKFLOW,
            head_sha=self.head_sha,
            created_at=self.created_at,
            run_started_at=self.run_started_at,
            jobs=(
                _check_cli(timing, pull_request=False, format_seconds="12.00"),
                _unit_tests(
                    timing,
                    2,
                    "ubuntu-latest",
                    cpus=4,
                    output=self.ubuntu_unit_tests or unit_tests_output(),
                ),
                _unit_tests(
                    timing,
                    3,
                    "macos-latest",
                    cpus=self.macos_cpus,
                    output=unit_tests_output_with_a_macos_only_test(),
                ),
                _frontend(
                    timing,
                    4,
                    "ubuntu-latest",
                    latest,
                    output=self.latest_frontend_output,
                ),
                _frontend(timing, 5, "ubuntu-24.04-arm", self.arm),
                _end_to_end(timing, 6)
                if self.end_to_end
                else _skipped(6, "Test visualiser in Docker"),
                _smoke(timing, 7, "ubuntu-latest"),
                _smoke(timing, 8, "macos-15-intel"),
                _harness(timing, 9, "ubuntu-latest"),
                _harness(
                    timing, 10, "macos-latest", failed=self.harness_failed
                ),
                _gate(timing, 11),
                _prerelease(
                    timing,
                    12,
                    step_seconds=self.prerelease_step_seconds,
                    lock_held=self.lock_held,
                ),
                _skipped(13, "Approve release"),
                _skipped(14, "Create release"),
            ),
        )


@dataclass(frozen=True)
class _PullRequestRun:
    run_id: int
    head_sha: str
    merge_sha: str
    created_at: str
    arm: _FrontendLeg
    latest_step_seconds: int
    format_seconds: str
    macos_unit_tests: Sequence[str] = ()
    lint_finished: bool = True

    def saved(self) -> SavedRun:
        timing = _Timing(datetime.fromisoformat(self.created_at))
        latest = _FrontendLeg(4, self.latest_step_seconds, _LATEST_CACHE)
        return SavedRun(
            run_id=self.run_id,
            event="pull_request",
            repository=REPOSITORY,
            workflow=WORKFLOW,
            head_sha=self.head_sha,
            merge_sha=self.merge_sha,
            created_at=self.created_at,
            jobs=(
                _check_cli(
                    timing,
                    pull_request=True,
                    format_seconds=self.format_seconds,
                    lint_finished=self.lint_finished,
                ),
                _unit_tests(
                    timing,
                    2,
                    "ubuntu-latest",
                    cpus=4,
                    output=unit_tests_output(),
                ),
                _unit_tests(
                    timing,
                    3,
                    "macos-latest",
                    cpus=3,
                    output=self.macos_unit_tests
                    or unit_tests_output_with_a_macos_only_test(),
                ),
                _frontend(timing, 4, "ubuntu-latest", latest),
                _frontend(timing, 5, "ubuntu-24.04-arm", self.arm),
                _end_to_end(timing, 6),
                _smoke(timing, 7, "ubuntu-latest"),
                _smoke(timing, 8, "macos-15-intel"),
                _skipped(9, "Check measurement harness"),
                _gate(timing, 11),
                _skipped(12, "Create prerelease"),
                _skipped(13, "Approve release"),
                _skipped(14, "Create release"),
            ),
        )


def _commit(digit: str) -> str:
    return digit * 40


BASELINE_COMMIT: Final = _commit("1")
OLDER_MAIN_COMMIT: Final = _commit("3")
LATEST_MAIN_COMMIT: Final = _commit("7")


def baseline_main_run() -> SavedRun:
    return _MainRun(
        103,
        head_sha=BASELINE_COMMIT,
        created_at="2026-12-14T10:00:00Z",
        attempt=2,
        run_started_at="2026-12-14T12:00:00Z",
        arm=_FrontendLeg(
            2, 45, _arm_cache(103, restored_from=None, saved=True)
        ),
        latest_step_seconds=25,
        prerelease_step_seconds=60,
        latest_frontend_output=frontend_output_misread_on_the_runner(),
        lock_held=True,
    ).saved()


def older_main_run() -> SavedRun:
    return _MainRun(
        101,
        head_sha=OLDER_MAIN_COMMIT,
        created_at="2026-12-14T09:00:00Z",
        arm=_FrontendLeg(
            2,
            30,
            _arm_cache(101, restored_from="v0-rust-frontend", saved=True),
        ),
        latest_step_seconds=20,
        prerelease_step_seconds=30,
        end_to_end=True,
    ).saved()


def latest_main_run() -> SavedRun:
    return _MainRun(
        107,
        head_sha=LATEST_MAIN_COMMIT,
        created_at="2026-12-14T14:00:00Z",
        arm=_FrontendLeg(
            4,
            40,
            _arm_cache(
                107,
                restored_from="v0-rust-frontend-Linux-arm64-107",
                saved=False,
            ),
        ),
        latest_step_seconds=20,
        prerelease_step_seconds=40,
        ubuntu_unit_tests=unit_tests_output_missing_a_test_line(
            unit_tests_output()
        ),
        harness_failed=True,
    ).saved()


def earlier_pull_request_run() -> SavedRun:
    return _PullRequestRun(
        102,
        head_sha=_commit("2"),
        merge_sha=_commit("8"),
        created_at="2026-12-14T09:30:00Z",
        arm=_FrontendLeg(
            4,
            50,
            _arm_cache(
                102,
                restored_from="v0-rust-frontend-Linux-arm64-102",
                saved=False,
            ),
        ),
        latest_step_seconds=20,
        format_seconds="12.50",
        macos_unit_tests=unit_tests_output_with_no_summary(
            unit_tests_output_with_a_macos_only_test()
        ),
        lint_finished=False,
    ).saved()


def later_pull_request_run() -> SavedRun:
    return _PullRequestRun(
        106,
        head_sha=_commit("6"),
        merge_sha=_commit("9"),
        created_at="2026-12-14T13:00:00Z",
        arm=_FrontendLeg(
            2, 35, _arm_cache(106, restored_from=None, saved=True)
        ),
        latest_step_seconds=25,
        format_seconds="13.25",
    ).saved()


def first_baseline_attempt() -> SavedRun:
    return _MainRun(
        103,
        head_sha=BASELINE_COMMIT,
        created_at="2026-12-14T10:00:00Z",
        arm=_FrontendLeg(
            2, 45, _arm_cache(103, restored_from=None, saved=True)
        ),
        latest_step_seconds=25,
        prerelease_step_seconds=60,
        macos_cpus=5,
    ).saved()


def left_out_on_5_cpus() -> SavedRun:
    return _MainRun(
        105,
        head_sha=_commit("5"),
        created_at="2026-12-14T11:00:00Z",
        arm=_FrontendLeg(
            2, 30, _arm_cache(105, restored_from=None, saved=True)
        ),
        latest_step_seconds=20,
        prerelease_step_seconds=30,
        macos_cpus=5,
    ).saved()


def left_out_before_the_window() -> SavedRun:
    return _PullRequestRun(
        104,
        head_sha=_commit("4"),
        merge_sha=_commit("a"),
        created_at="2026-12-14T10:30:00Z",
        arm=_FrontendLeg(
            4, 30, _arm_cache(104, restored_from=None, saved=True)
        ),
        latest_step_seconds=20,
        format_seconds="12.00",
    ).saved()


def runtime_pin_guard_run() -> SavedRun:
    return replace(
        guard_run(),
        run_id=100,
        repository=REPOSITORY,
        head_sha=_commit("b"),
        created_at="2026-12-14T06:17:00Z",
    )


def inventory_fixture_runs() -> tuple[SavedRun, ...]:
    return (
        runtime_pin_guard_run(),
        first_baseline_attempt(),
        baseline_main_run(),
        earlier_pull_request_run(),
        older_main_run(),
        left_out_before_the_window(),
        left_out_on_5_cpus(),
        later_pull_request_run(),
        latest_main_run(),
    )


_PROBE_WORKFLOW: Final = ".github/workflows/ci-experiment.yml"
_HEAD_BRANCHES: Final = {
    102: "pp-1061-count-the-lanes",
    104: "pp-1059-print-the-cpus",
    106: "pp-1062-name-the-summary",
}
_LISTED_PULL_REQUESTS: Final = {106: (253,)}
_GUARD_PATH: Final = ".github/workflows/runtime-pin-guard.yml"


def _listed(run: SavedRun) -> dict:
    started = datetime.fromisoformat(run.run_started_at or run.created_at)
    return listed_run(
        run.run_id,
        attempt=run.attempt,
        path=run.workflow_path,
        head_branch=_HEAD_BRANCHES.get(run.run_id, "main"),
        head_sha=run.head_sha,
        event=run.event,
        pull_requests=_LISTED_PULL_REQUESTS.get(run.run_id, ()),
        created_at=run.created_at,
        run_started_at=run.run_started_at,
        updated_at=f"{started + timedelta(hours=1):%Y-%m-%dT%H:%M:%SZ}",
    )


def _latest_attempts(runs: Sequence[SavedRun]) -> list[SavedRun]:
    latest: dict[int, SavedRun] = {}
    for run in runs:
        if run.attempt >= latest.get(run.run_id, run).attempt:
            latest[run.run_id] = run
    return [latest[run_id] for run_id in sorted(latest)]


PROBE_LISTED: Final = listed_run(
    900,
    path=_PROBE_WORKFLOW,
    head_branch="main",
    event="workflow_dispatch",
    created_at="2026-12-14T13:00:30Z",
    updated_at="2026-12-14T13:05:00Z",
)


def _save_listings(root: Path, runs: Sequence[SavedRun]) -> None:
    listed = [_listed(run) for run in _latest_attempts(runs)]
    saved_listing(
        root,
        "main-runs-1",
        [run for run in listed if run["path"] == ".github/workflows/main.yml"],
    )
    saved_listing(root, "all-runs-1", [*listed, PROBE_LISTED])
    saved_listing(
        root,
        "runtime-pin-guard-runs-1",
        [run for run in listed if run["path"] == _GUARD_PATH],
    )


IMPROVEMENT_MERGE: Final = _commit("c")
PULL_REQUESTS: Final = (
    SavedPullRequest(
        number=248,
        head_branch=_HEAD_BRANCHES[104],
        title="Print the CPU count before the first task",
        merged_at="2026-12-14T08:50:00Z",
        merge_commit=_commit("e"),
        commits=[[SavedCommit(_commit("4"), "Print the CPU count")]],
    ),
    SavedPullRequest(
        number=250,
        head_branch=_HEAD_BRANCHES[102],
        title="Count the lanes",
        body="Counts each lane's tests.",
        merged_at="2026-12-14T10:00:00Z",
        merge_commit=_commit("8"),
        commits=[
            [SavedCommit("0" * 39 + "1", "Count the lanes")],
            [SavedCommit(_commit("2"), "Answer the review")],
        ],
    ),
    SavedPullRequest(
        number=253,
        head_branch=_HEAD_BRANCHES[106],
        title="Name the summary line",
        body=None,
        commits=[[SavedCommit(_commit("6"), "Name the summary line")]],
    ),
    SavedPullRequest(
        number=260,
        head_branch="pp-1015-cache-the-rust-build",
        title="[PP-1015] Cache the Rust build",
        merged_at="2026-12-15T08:00:00Z",
        merge_commit=IMPROVEMENT_MERGE,
        commits=[[SavedCommit(_commit("f"), "Cache the Rust build")]],
    ),
)


def _read(
    request: str,
    started_at: str,
    ended_at: str,
    requests_made: int,
    counted_by: str,
    *,
    fetched: str | None = None,
    outcome: str = "succeeded",
    detail: str | None = None,
) -> dict:
    return {
        "span": {
            "started_at": f"2026-12-15T{started_at}Z",
            "ended_at": f"2026-12-15T{ended_at}Z",
        },
        "request": request,
        "outcome": outcome,
        "requests_made": requests_made,
        "counted_by": counted_by,
        "fetched": fetched,
        "detail": detail,
    }


def _fetch(run: str, started_at: str, ended_at: str, requests: int) -> dict:
    return _read(
        f"measure:ci-run {run}",
        started_at,
        ended_at,
        requests,
        "tool",
        fetched=run,
    )


_REPOSITORY_PATH: Final = f"repos/{REPOSITORY}/actions"
READ_LOG_LINES: Final = (
    _read(
        f"listing all-runs-1 {_REPOSITORY_PATH}/runs"
        "?created=2026-11-14..2026-12-15&per_page=100",
        "09:19:00",
        "09:19:03",
        1,
        "pages",
    ),
    _read(
        f"listing runtime-pin-guard-runs-1 {_REPOSITORY_PATH}/workflows/"
        "runtime-pin-guard.yml/runs?created=2026-12-12..2026-12-14"
        "&per_page=100",
        "09:19:30",
        "09:19:31",
        1,
        "pages",
    ),
    _read(
        f"listing main-runs-1 {_REPOSITORY_PATH}/workflows/main.yml/runs"
        "?created=2026-11-14..2026-12-14&per_page=100",
        "09:20:00",
        "09:20:04",
        1,
        "pages",
    ),
    _fetch(RUNTIME_PIN_GUARD_RUN, "09:20:30", "09:20:40", 4),
    _fetch(BASELINE_MAIN_RUN, "09:21:00", "09:21:40", 31),
    _read(
        f"measure:ci-run {LATER_PULL_REQUEST_RUN}",
        "09:22:00",
        "09:22:30",
        29,
        "rate-limit",
        fetched=LATER_PULL_REQUEST_RUN,
        detail="the tool printed no count; rate limit used 40 before and 69 "
        "after",
    ),
    _fetch(EARLIER_PULL_REQUEST_RUN, "09:22:40", "09:22:50", 5),
    _read("pull request 253", "09:23:00", "09:23:01", 1, "single-request"),
    _read("pull request 253 commits", "09:23:02", "09:23:03", 1, "pages"),
    _read("pull request 250", "09:23:10", "09:23:11", 1, "single-request"),
    _read("pull request 250 commits", "09:23:12", "09:23:13", 2, "pages"),
    _read("pull request 248", "09:23:20", "09:23:21", 1, "single-request"),
    _read("pull request 248 commits", "09:23:22", "09:23:23", 1, "pages"),
    _read("pull request 260", "09:23:30", "09:23:31", 1, "single-request"),
    _read("pull request 260 commits", "09:23:32", "09:23:33", 1, "pages"),
    _read(f"jobs of {CONTENDING_RUN}", "09:24:00", "09:24:02", 1, "pages"),
    _read(
        "measure:ci-run 99/1",
        "09:25:00",
        "09:25:03",
        3,
        "tool",
        fetched="99/1",
        outcome="failed",
        detail="HTTP 410: the logs have expired",
    ),
    _fetch(FIRST_BASELINE_ATTEMPT, "09:26:00", "09:26:30", 30),
    _fetch(LEFT_OUT_BEFORE_THE_WINDOW, "09:27:00", "09:27:10", 5),
    _fetch(LEFT_OUT_ON_5_CPUS, "09:28:00", "09:28:30", 30),
    _fetch(LATEST_MAIN_RUN, "09:29:00", "09:29:30", 30),
)


def save_inventory_fixture_runs(
    root: Path, runs: Sequence[SavedRun] | None = None
) -> Path:
    runs = inventory_fixture_runs() if runs is None else runs
    for run in runs:
        saved_run(run, root)
    saved_contending_jobs(
        root,
        CONTENDING_RUN,
        [
            [
                api_job(
                    1,
                    "Probe the runners",
                    created_at="2026-12-14T13:00:30Z",
                    completed_at="2026-12-14T13:05:00Z",
                )
            ]
        ],
    )
    _save_listings(root, runs)
    for pull_request in PULL_REQUESTS:
        saved_pull_request(root, pull_request)
    saved_read_log(root, READ_LOG_LINES)
    return root


if __name__ == "__main__":
    shutil.rmtree(COPIES, ignore_errors=True)
    save_inventory_fixture_runs(COPIES)
