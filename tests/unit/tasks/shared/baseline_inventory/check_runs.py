"""Saved pull-request, `main` and `runtime-pin-guard.yml` runs of a small
`main.yml`, read back offline as the check sources of both pipelines.

Pull-request runs skip the push-only jobs. A `main` run awaits the
approval of `Approve release`, so GitHub has not yet listed `Create
release`.
"""

from collections.abc import Sequence
from pathlib import Path

from tasks.shared.baseline_inventory.checks import CheckSources
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedRun,
    SavedStep,
    SavedTask,
    recorded,
)

PUSH_ONLY = "github.event_name == 'push'"
CHECKOUT = "actions/checkout@v4"
LICENCES = "mise run deny:check && cargo tree"
MAIN_WORKFLOW = f"""\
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
        run: mise run test:unit
  check-measure-harness:
    name: Check measurement harness
    if: {PUSH_ONLY}
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - name: Check the harness
        run: mise run measure:check
  prerelease:
    name: Create prerelease
    if: {PUSH_ONLY}
    needs: check-cli
    environment: publish
    runs-on: macos-latest
    steps:
      - name: Prepare prerelease
        run: mise run prerelease:prepare
  approve-release:
    name: Approve release
    if: {PUSH_ONLY}
    needs: prerelease
    environment: release
    runs-on: ubuntu-latest
    steps:
      - run: echo approved
  release:
    name: Create release
    if: {PUSH_ONLY}
    needs: approve-release
    runs-on: macos-latest
    steps:
      - name: Publish release
        run: mise run release:publish
"""

GUARD_FILE = "runtime-pin-guard.yml"
OPEN_ISSUES_CONDITION = "steps.guard.outputs.findings != '0'"
GUARD_WORKFLOW = f"""\
name: Runtime pin guard
on:
  schedule:
    - cron: '17 6 * * *'
jobs:
  guard-pins:
    name: Guard vendored runtime pins
    runs-on: ubuntu-latest
    steps:
      - name: Guard pins
        run: mise run vendor:guard-pins
      - name: Open finding issues
        if: {OPEN_ISSUES_CONDITION}
        run: mise run vendor:open-issues
  report:
    name: Report
    needs: guard-pins
    if: failure()
    runs-on: ubuntu-latest
    steps:
      - run: mise run vendor:report
"""

SET_UP = SavedStep("Set up job")


def check_cli(
    job_id: int,
    *,
    cpus: int = 4,
    cli_tasks: Sequence[str] = ("format:cli", "lint:cli"),
    cache_log: Sequence[str] = (),
) -> SavedJob:
    return SavedJob(
        job_id,
        "Check cli",
        cpus=cpus,
        steps=(
            SET_UP,
            SavedStep("Checkout code", command=CHECKOUT, log=cache_log),
            SavedStep(
                "Run cli checks",
                command="mise run cli:check",
                tasks=tuple(SavedTask(task) for task in cli_tasks),
            ),
            SavedStep(
                "Check licences",
                command=LICENCES,
                tasks=(SavedTask("deny:check"),),
            ),
        ),
    )


def unit_tests(job_id: int, os: str) -> SavedJob:
    return SavedJob(
        job_id,
        f"Run unit tests ({os})",
        labels=(os,),
        cpus=3,
        steps=(
            SavedStep(
                "Run unit tests",
                command="mise run test:unit",
                tasks=(SavedTask("build:cli"), SavedTask("test:unit:tasks")),
            ),
        ),
    )


def harness(job_id: int, os: str) -> SavedJob:
    return SavedJob(
        job_id,
        f"Check measurement harness ({os})",
        labels=(os,),
        cpus=3,
        steps=(
            SavedStep(
                "Check the harness",
                command="mise run measure:check",
                tasks=(SavedTask("measure:check"),),
            ),
        ),
    )


def prerelease(job_id: int) -> SavedJob:
    return SavedJob(
        job_id,
        "Create prerelease",
        labels=("macos-latest",),
        cpus=3,
        steps=(
            SavedStep(
                "Prepare prerelease",
                command="mise run prerelease:prepare",
                tasks=(SavedTask("prerelease:prepare"),),
            ),
        ),
    )


def skipped(job_id: int, name: str) -> SavedJob:
    return SavedJob(job_id, name, ran=False)


def pull_request_run(
    run_id: int = 21,
    *,
    jobs: Sequence[SavedJob] | None = None,
    workflow: str = MAIN_WORKFLOW,
) -> SavedRun:
    return SavedRun(
        run_id=run_id,
        event="pull_request",
        workflow=workflow,
        created_at="2026-12-18T11:00:00Z",
        jobs=(
            check_cli(1),
            unit_tests(2, "ubuntu-latest"),
            unit_tests(3, "macos-latest"),
            skipped(4, "Check measurement harness"),
            skipped(5, "Create prerelease"),
            skipped(6, "Approve release"),
            skipped(7, "Create release"),
        )
        if jobs is None
        else tuple(jobs),
    )


def main_run(
    run_id: int = 11, *, jobs: Sequence[SavedJob] | None = None
) -> SavedRun:
    return SavedRun(
        run_id=run_id,
        event="push",
        workflow=MAIN_WORKFLOW,
        created_at="2026-12-18T10:00:00Z",
        jobs=(
            check_cli(1),
            unit_tests(2, "ubuntu-latest"),
            unit_tests(3, "macos-latest"),
            harness(4, "ubuntu-latest"),
            harness(5, "macos-latest"),
            prerelease(6),
            SavedJob(7, "Approve release", ran=False, awaiting_approval=True),
        )
        if jobs is None
        else tuple(jobs),
    )


def guard_run() -> SavedRun:
    return SavedRun(
        run_id=31,
        event="schedule",
        workflow=GUARD_WORKFLOW,
        workflow_path=f".github/workflows/{GUARD_FILE}",
        created_at="2026-12-18T06:17:00Z",
        jobs=(
            SavedJob(
                1,
                "Guard vendored runtime pins",
                cpus=4,
                steps=(
                    SET_UP,
                    SavedStep(
                        "Guard pins",
                        command="mise run vendor:guard-pins",
                        tasks=(SavedTask("vendor:guard-pins"),),
                    ),
                    SavedStep(
                        "Open finding issues",
                        command="mise run vendor:open-issues",
                        ran=False,
                    ),
                    SavedStep("Post Guard pins", ran=False),
                ),
            ),
            skipped(2, "Report"),
        ),
    )


def check_sources(
    root: Path,
    *,
    pull_request: SavedRun | None = None,
    main: SavedRun | None = None,
    other_runs: Sequence[SavedRun] = (),
    main_workflow: str = MAIN_WORKFLOW,
) -> CheckSources:
    return CheckSources(
        check_sources={
            Pipeline.PULL_REQUEST: recorded(
                pull_request or pull_request_run(), root
            ),
            Pipeline.MAIN: recorded(main or main_run(), root),
        },
        other_runs=tuple(recorded(run, root) for run in other_runs),
        main_workflow=main_workflow,
        runtime_pin_guard=recorded(guard_run(), root),
        runtime_pin_guard_workflow=GUARD_WORKFLOW,
    )
