"""A saved baseline set of a `main.yml` with a required-checks gate,
with its runs left out and its `runtime-pin-guard.yml` run, read back
offline as the inputs of an assembly.

`main` run 11 is the baseline and pull-request run 21 follows it. Run 41,
left out, ran its macOS unit tests on 5 CPUs; run 105, left out, is a
pull-request run that did not qualify. Variants add `test:unit:frontend`
to run 21, put an older `main` run 9 that ran more into the set, give
the unit tests an arm leg whose tests differ by leg and by OS, or run
run 11's measurement harness, which no qualification judges, on macOS.
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tasks.shared.baseline_inventory.assembly import InventoryInputs
from tasks.shared.baseline_inventory.choices import (
    RecordedChoices,
    RunAncestry,
)
from tasks.shared.ci_timing.baseline_inventory import AttemptId, attempt_id
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    CHECKOUT,
    LICENCES,
    SET_UP,
    guard_run,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedRun,
    SavedStep,
    SavedTask,
    recorded,
)
from tests.unit.tasks.shared.ci_timing.doubles import runner_output

MAIN_RUN = "11/1"
PULL_REQUEST_RUN = "21/1"
GUARD_RUN = "31/1"
LEFT_OUT_RUN = "41/1"
LEFT_OUT_PULL_REQUEST_RUN = "105/1"
OLDER_MAIN_RUN = "9/1"
MAIN_HEAD = "1" * 40
PULL_REQUEST_HEAD = "2" * 40
PULL_REQUEST_MERGE = "3" * 40
LEFT_OUT_HEAD = "4" * 40
OLDER_MAIN_HEAD = "9" * 40
SECOND_MARKER_COMMIT = "e" * 40
PUSH_ONLY = "github.event_name == 'push'"
WORKFLOW = f"""\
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
    runs-on: ubuntu-latest
    steps:
      - name: Check the harness
        run: mise run measure:check
  ci-passed:
    name: CI passed
    needs: [check-cli, test-unit]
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
    if: {PUSH_ONLY}
    needs: prerelease
    environment: release
    runs-on: ubuntu-latest
    steps:
      - run: echo approved
"""
WORKFLOW_WITH_A_MACOS_HARNESS = WORKFLOW.replace(
    "runs-on: ubuntu-latest\n    steps:\n      - name: Check the harness",
    "runs-on: macos-latest\n    steps:\n      - name: Check the harness",
)
WORKFLOW_WITH_AN_ARM_LEG = WORKFLOW.replace(
    "os: [ubuntu-latest, macos-latest]",
    "os: [ubuntu-latest, ubuntu-24.04-arm, macos-latest]",
)
UBUNTU_ONLY_TEST = "test_a_passing_test[2]"
LATEST_ONLY_TEST = "test_a_failing_test"
ARM_ONLY_TEST = "test_an_arm_only_test"
MACOS_ONLY_TEST = "test_a_macos_only_test"


def _check_cli(job_id: int, *, also_ran: Sequence[SavedTask] = ()) -> SavedJob:
    return SavedJob(
        job_id,
        "Check cli",
        cpus=4,
        steps=(
            SET_UP,
            SavedStep("Checkout code", command=CHECKOUT),
            SavedStep(
                "Run cli checks",
                command="mise run cli:check",
                tasks=(
                    SavedTask("deps:install:python"),
                    SavedTask("lint:cli"),
                    *also_ran,
                ),
            ),
            SavedStep(
                "Check licences",
                command=LICENCES,
                tasks=(SavedTask("deny:check"),),
            ),
        ),
    )


def _tasks_output(renamed: Mapping[str, str]) -> list[str]:
    lines = runner_output("pytest-verbose.txt")
    for was, now in renamed.items():
        lines = [line.replace(was, now) for line in lines]
    return lines


def _unit_tests(
    job_id: int,
    os: str,
    *,
    cpus: int = 3,
    frontend: bool = False,
    renamed: Mapping[str, str] | None = None,
) -> SavedJob:
    leaves = (
        SavedTask("test:unit:tasks", output=_tasks_output(renamed or {})),
        *(
            [
                SavedTask(
                    "test:unit:frontend",
                    output=runner_output("vitest-verbose.txt"),
                )
            ]
            if frontend
            else []
        ),
    )
    return SavedJob(
        job_id,
        f"Run unit tests ({os})",
        labels=(os,),
        cpus=cpus,
        steps=(
            SavedStep(
                "Run unit tests", command="mise run test:unit", tasks=leaves
            ),
        ),
    )


def _gate(job_id: int) -> SavedJob:
    return SavedJob(
        job_id,
        "CI passed",
        cpus=4,
        steps=(SavedStep("Run echo passed", command="echo passed"),),
    )


def _harness(job_id: int, *, macos_cpus: int | None) -> SavedJob:
    on_macos = macos_cpus is not None
    return SavedJob(
        job_id,
        "Check measurement harness",
        labels=("macos-latest",) if on_macos else ("ubuntu-latest",),
        cpus=macos_cpus if on_macos else 4,
        steps=(
            SavedStep(
                "Check the harness",
                command="mise run measure:check",
                tasks=(SavedTask("measure:check"),),
            ),
        ),
    )


def _prerelease(job_id: int) -> SavedJob:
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


def _skipped(job_id: int, name: str) -> SavedJob:
    return SavedJob(job_id, name, ran=False)


def _unit_test_jobs(
    *, macos_cpus: int, frontend: bool, legs_differ: bool
) -> tuple[SavedJob, ...]:
    if not legs_differ:
        return (
            _unit_tests(2, "ubuntu-latest", frontend=frontend),
            _unit_tests(3, "macos-latest", cpus=macos_cpus),
        )
    return (
        _unit_tests(2, "ubuntu-latest", frontend=frontend),
        _unit_tests(
            8,
            "ubuntu-24.04-arm",
            renamed={LATEST_ONLY_TEST: ARM_ONLY_TEST},
        ),
        _unit_tests(
            3,
            "macos-latest",
            cpus=macos_cpus,
            renamed={UBUNTU_ONLY_TEST: MACOS_ONLY_TEST},
        ),
    )


def main_run(
    run_id: int = 11,
    *,
    head_sha: str = MAIN_HEAD,
    created_at: str = "2026-12-18T10:00:00Z",
    macos_cpus: int = 3,
    frontend: bool = False,
    legs_differ: bool = False,
    check_cli_also_ran: Sequence[SavedTask] = (),
    harness_macos_cpus: int | None = None,
) -> SavedRun:
    workflow = WORKFLOW_WITH_AN_ARM_LEG if legs_differ else WORKFLOW
    if harness_macos_cpus is not None:
        workflow = WORKFLOW_WITH_A_MACOS_HARNESS
    return SavedRun(
        run_id=run_id,
        event="push",
        workflow=workflow,
        head_sha=head_sha,
        created_at=created_at,
        jobs=(
            _check_cli(1, also_ran=check_cli_also_ran),
            *_unit_test_jobs(
                macos_cpus=macos_cpus,
                frontend=frontend,
                legs_differ=legs_differ,
            ),
            _harness(4, macos_cpus=harness_macos_cpus),
            _gate(5),
            _prerelease(6),
            _skipped(7, "Approve release"),
        ),
    )


def pull_request_run(
    run_id: int = 21,
    *,
    created_at: str = "2026-12-18T11:00:00Z",
    frontend: bool = False,
    legs_differ: bool = False,
) -> SavedRun:
    return SavedRun(
        run_id=run_id,
        event="pull_request",
        workflow=WORKFLOW_WITH_AN_ARM_LEG if legs_differ else WORKFLOW,
        head_sha=PULL_REQUEST_HEAD,
        merge_sha=PULL_REQUEST_MERGE,
        created_at=created_at,
        jobs=(
            _check_cli(1),
            *_unit_test_jobs(
                macos_cpus=3, frontend=frontend, legs_differ=legs_differ
            ),
            _skipped(4, "Check measurement harness"),
            _gate(5),
            _skipped(6, "Create prerelease"),
            _skipped(7, "Approve release"),
        ),
    )


def left_out_run() -> SavedRun:
    return main_run(
        41,
        head_sha=LEFT_OUT_HEAD,
        created_at="2026-12-18T12:00:00Z",
        macos_cpus=5,
    )


def left_out_pull_request_run() -> SavedRun:
    return pull_request_run(105, created_at="2026-12-18T13:00:00Z")


def older_main_run() -> SavedRun:
    return main_run(
        9,
        head_sha=OLDER_MAIN_HEAD,
        created_at="2026-12-18T09:00:00Z",
        frontend=True,
        check_cli_also_ran=(SavedTask("lint:frontend", finished=False),),
    )


def _ancestry(
    run: AttemptId, recorded_at: str, *, has_pp_1033: bool
) -> dict[str, Any]:
    return {
        "run": run,
        "recorded_at": recorded_at,
        "contains": [
            {"marker": "PP-1045", "contained": True},
            {"marker": "PP-1033", "contained": has_pp_1033},
        ],
    }


def _contract_bug(bug: str, run: AttemptId, os: str) -> dict[str, Any]:
    return {
        "bug": bug,
        "run": run,
        "lane": {"leaf": "test:unit:tasks", "os": os},
        "summary": "the runner summary counts a rerun twice",
    }


def scenario_choices(**overrides: Any) -> RecordedChoices:
    document = choices_document(
        the_set=[MAIN_RUN, PULL_REQUEST_RUN],
        runs_left_out=[
            {
                "run": LEFT_OUT_PULL_REQUEST_RUN,
                "window_rule": "it did not qualify",
            },
            {"run": LEFT_OUT_RUN, "window_rule": "its macOS job ran on 5 CPUs"},
        ],
        runtime_pin_guard_run=GUARD_RUN,
        children_checked={
            "items": ["PP-1029", "PP-1015"],
            "checked_at": "2026-12-21T09:30:00Z",
        },
        api_reads=[
            {
                "at": "2026-12-21T09:32:00Z",
                "request": "repos/atomic/accelerator/actions/runs/103/logs",
                "outcome": "failed",
                "detail": "HTTP 410: the logs have expired",
            },
            {
                "at": "2026-12-21T09:31:00Z",
                "request": "repos/atomic/accelerator/actions/runs?branch=main",
                "outcome": "succeeded",
                "detail": None,
            },
            {
                "at": "2026-12-21T09:32:00Z",
                "request": "repos/atomic/accelerator/actions/runs/103",
                "outcome": "succeeded",
                "detail": None,
            },
        ],
        pull_request_evidence=[
            {
                "run": LEFT_OUT_PULL_REQUEST_RUN,
                "evidence": "PR #251 merged after this run",
            },
            {
                "run": PULL_REQUEST_RUN,
                "evidence": "PR #250 merged after this run passed",
            },
        ],
        contract_fixes=[
            {
                "commit": "c" * 40,
                "caused_by": LEFT_OUT_PULL_REQUEST_RUN,
                "summary": "print the CPU count | before the first task",
            },
            {
                "commit": "f" * 40,
                "caused_by": LEFT_OUT_RUN,
                "summary": "name the runner",
            },
            {
                "commit": "e" * 40,
                "caused_by": LEFT_OUT_RUN,
                "summary": "print the labels",
            },
        ],
        contract_bugs=[
            _contract_bug("PP-1050", PULL_REQUEST_RUN, "macos"),
            _contract_bug("PP-1062", MAIN_RUN, "ubuntu"),
            _contract_bug("PP-1061", PULL_REQUEST_RUN, "ubuntu"),
            _contract_bug("PP-1049", PULL_REQUEST_RUN, "macos"),
        ],
        overlaps=[
            {
                "run": PULL_REQUEST_RUN,
                "overlapped_by": [
                    {"run_id": 901, "kind": "experiment"},
                    {"run_id": 900, "kind": "probe"},
                ],
            },
            {
                "run": MAIN_RUN,
                "overlapped_by": [{"run_id": 899, "kind": "harness"}],
            },
        ],
        ancestry_markers=[
            {"name": "PP-1045", "commit": SECOND_MARKER_COMMIT},
            {"name": "PP-1033", "commit": MARKER_COMMIT},
        ],
        ancestry=[
            _ancestry(
                PULL_REQUEST_RUN, "2026-12-21T09:41:00Z", has_pp_1033=True
            ),
            _ancestry(MAIN_RUN, "2026-12-21T09:40:00Z", has_pp_1033=False),
        ],
    )
    return RecordedChoices.model_validate_json(json.dumps(document | overrides))


def with_the_older_main_run(choices: RecordedChoices) -> RecordedChoices:
    return choices.model_copy(
        update={
            "the_set": (OLDER_MAIN_RUN, *choices.the_set),
            "ancestry": (
                *choices.ancestry,
                RunAncestry.model_validate_json(
                    json.dumps(
                        _ancestry(
                            OLDER_MAIN_RUN,
                            "2026-12-21T09:39:00Z",
                            has_pp_1033=False,
                        )
                    )
                ),
            ),
        }
    )


def digest_of(run: AttemptId) -> str:
    return f"sha256:{run.replace('/', '0').rjust(64, 'a')}"


def inventory_inputs(
    root: Path,
    choices: RecordedChoices,
    runs: Sequence[SavedRun],
) -> InventoryInputs:
    records = {
        attempt_id(run.run_id, run.attempt): recorded(run, root) for run in runs
    }
    workflow_texts: Mapping[AttemptId, str] = {
        attempt_id(run.run_id, run.attempt): run.workflow for run in runs
    }
    return InventoryInputs(
        choices=choices,
        records=records,
        workflow_texts=workflow_texts,
        copy_digests={run: digest_of(run) for run in records},
    )


def scenario_runs(
    *,
    frontend: bool = False,
    legs_differ: bool = False,
    harness_macos_cpus: int | None = None,
) -> tuple[SavedRun, ...]:
    return (
        main_run(
            legs_differ=legs_differ, harness_macos_cpus=harness_macos_cpus
        ),
        pull_request_run(frontend=frontend, legs_differ=legs_differ),
        guard_run(),
        left_out_run(),
        left_out_pull_request_run(),
    )
