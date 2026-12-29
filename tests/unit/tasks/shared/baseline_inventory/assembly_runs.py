"""A saved baseline set of a `main.yml` with a required-checks gate,
with its runs left out and its `runtime-pin-guard.yml` run, read back
offline as the inputs of an assembly.

`main` run 11 is the baseline and pull-request run 21 follows it. Run 41,
left out, ran its macOS unit tests on 5 CPUs; run 105, left out, is a
pull-request run created after the cut-off. Experiment run 901 and probe
run 900 contend with run 21, and harness run 899 with run 11. Variants
add `test:unit:frontend`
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
    RequestCountSource,
    RunAncestry,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.saved_evidence import read_saved_evidence
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import AttemptId
from tasks.shared.ci_timing.copy_source import CopySource
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    CHECKOUT,
    LICENCES,
    SET_UP,
    guard_run,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    api_read,
    choices_document,
    ci_run_read,
    merged_marker,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedPullRequest,
    SavedRun,
    SavedStep,
    SavedTask,
    saved_contending_jobs,
    saved_listing,
    saved_pull_request,
    saved_run,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    REPOSITORY,
    SIGNATURES,
    RecordedTransport,
    api_job,
    runner_output,
)

MAIN_RUN = "11/1"
PULL_REQUEST_RUN = "21/1"
GUARD_RUN = "31/1"
LEFT_OUT_RUN = "41/1"
LEFT_OUT_PULL_REQUEST_RUN = "105/1"
OLDER_MAIN_RUN = "9/1"
HARNESS_RUN = "899/1"
PROBE_RUN = "900/1"
EXPERIMENT_RUN = "901/1"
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
MISREAD_TEST = "test_a_passing_test[2]"
MISREAD_TEST_AS_READ = "test_a_passing_test[\ufffd]"
SECOND_MISREAD_TEST = "test_a_failing_test"
SECOND_MISREAD_TEST_AS_READ = "test_a_failing_tes\ufffd"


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
    *,
    macos_cpus: int,
    frontend: bool,
    legs_differ: bool,
    misread_on_ubuntu: bool = False,
    also_misread_on_ubuntu: Mapping[str, str] | None = None,
) -> tuple[SavedJob, ...]:
    misread = {MISREAD_TEST: MISREAD_TEST_AS_READ} if misread_on_ubuntu else {}
    ubuntu = _unit_tests(
        2,
        "ubuntu-latest",
        frontend=frontend,
        renamed={**misread, **(also_misread_on_ubuntu or {})} or None,
    )
    if not legs_differ:
        return (ubuntu, _unit_tests(3, "macos-latest", cpus=macos_cpus))
    return (
        ubuntu,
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
    misread_on_ubuntu: bool = False,
    also_misread_on_ubuntu: Mapping[str, str] | None = None,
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
                misread_on_ubuntu=misread_on_ubuntu,
                also_misread_on_ubuntu=also_misread_on_ubuntu,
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
        repository=REPOSITORY,
        window_opening={"opening_run": MAIN_RUN, "opening_marker": "PP-1045"},
        the_set=[MAIN_RUN, PULL_REQUEST_RUN],
        runs_left_out=[
            {"run": LEFT_OUT_PULL_REQUEST_RUN, "reason": "after-the-cut-off"},
            {"run": LEFT_OUT_RUN, "reason": "does-not-qualify"},
        ],
        runtime_pin_guard_run=GUARD_RUN,
        cut_off="2026-12-18T11:00:00Z",
        listing={
            "taken_at": "2026-12-21T09:31:30Z",
            "files": ["main-runs-1", "all-runs-1"],
            "contending_workflows": ["ci-experiment.yml"],
        },
        children_checked={
            "items": ["PP-1029", "PP-1015"],
            "improvements": [
                {"item": "PP-1015", "number": 3, "pull_request": 260},
                {"item": "PP-1029", "number": 4, "pull_request": None},
            ],
            "checked_at": "2026-12-21T09:30:00Z",
        },
        api_reads=[
            ci_run_read(
                "103/1",
                started_at="2026-12-21T09:32:00Z",
                ended_at="2026-12-21T09:32:05Z",
                outcome="failed",
                requests_made=2,
                detail="HTTP 410: the logs have expired",
            ),
            api_read(
                "listing main-runs-1 repos/atomic/accelerator/actions/"
                "workflows/main.yml/runs?created=2026-12-01..2026-12-21"
                "&per_page=100",
                requests_made=2,
                counted_by="pages",
            ),
            api_read(
                "listing all-runs-1 repos/atomic/accelerator/actions/runs"
                "?created=2026-11-18..2026-12-21&per_page=100",
                started_at="2026-12-21T09:30:00Z",
                ended_at="2026-12-21T09:30:20Z",
                requests_made=3,
                counted_by="pages",
            ),
            ci_run_read(
                MAIN_RUN,
                started_at="2026-12-21T09:32:00Z",
                ended_at="2026-12-21T09:33:00Z",
            ),
        ],
        pull_request_evidence=[
            {
                "run": LEFT_OUT_PULL_REQUEST_RUN,
                "pull_request": 251,
                "evidence": "PR #251 merged after this run",
            },
            {
                "run": PULL_REQUEST_RUN,
                "pull_request": 250,
                "evidence": "PR #250 merged after this run passed",
            },
        ],
        contract_fixes=[
            {
                "commit": SECOND_MARKER_COMMIT,
                "caused_by": LEFT_OUT_PULL_REQUEST_RUN,
                "summary": "print the CPU count | before the first task",
            },
            {
                "commit": MARKER_COMMIT,
                "caused_by": LEFT_OUT_RUN,
                "summary": "name the runner",
            },
            {
                "commit": SECOND_MARKER_COMMIT,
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
        contending_runs=[
            {"run": EXPERIMENT_RUN, "kind": "experiment"},
            {"run": PROBE_RUN, "kind": "probe"},
            {"run": HARNESS_RUN, "kind": "harness"},
        ],
        ancestry_markers=[
            merged_marker("PP-1045", SECOND_MARKER_COMMIT),
            merged_marker("PP-1033", MARKER_COMMIT, "2026-12-18T10:30:00Z"),
        ],
        ancestry=[
            _ancestry(
                PULL_REQUEST_RUN, "2026-12-21T09:41:00Z", has_pp_1033=True
            ),
            _ancestry(MAIN_RUN, "2026-12-21T09:40:00Z", has_pp_1033=False),
        ],
    )
    return RecordedChoices.model_validate_json(json.dumps(document | overrides))


def misread_on_ubuntu(**changes: Any) -> dict[str, Any]:
    return {
        "run": MAIN_RUN,
        "lane": {"leaf": "test:unit:tasks", "os": "ubuntu"},
        "as_read": f"test_lane.py::{MISREAD_TEST_AS_READ}",
        "as_ran": f"test_lane.py::{MISREAD_TEST}",
        "cause": "the log split a character across two decoded chunks",
    } | changes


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


def _contending_job(created_at: str, completed_at: str) -> dict:
    return api_job(
        1, "Contend", created_at=created_at, completed_at=completed_at
    )


def save_contending_runs(root: Path) -> None:
    for run, created_at, completed_at in (
        (HARNESS_RUN, "2026-12-18T10:00:10Z", "2026-12-18T10:00:20Z"),
        (PROBE_RUN, "2026-12-18T11:00:00Z", "2026-12-18T11:05:00Z"),
        (EXPERIMENT_RUN, "2026-12-18T10:59:00Z", "2026-12-18T11:00:05Z"),
    ):
        saved_contending_jobs(
            root, run, [[_contending_job(created_at, completed_at)]]
        )


def digest_of(run: AttemptId) -> str:
    return f"sha256:{run.replace('/', '0').rjust(64, 'a')}"


class _NoCommits:
    def has_commit(self, commit: str) -> bool:
        return False

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        raise AssertionError("no commit is present to compare")


class _RefusingTransport(RecordedTransport):
    def get(self, endpoint, accept):
        raise AssertionError(f"an offline read requested {endpoint}")


def copied_runs(
    root: Path, choices: RecordedChoices, runs: Sequence[SavedRun]
) -> CopiedRuns:
    for run in runs:
        saved_run(run, root)
    return read_copied_runs(root, choices)


def read_copied_runs(root: Path, choices: RecordedChoices) -> CopiedRuns:
    return CopiedRuns.read(
        choices,
        CopySource(root, writable=False),
        SIGNATURES,
        _RefusingTransport(),
        _NoCommits(),
    )


def save_evidence_of(root: Path, choices: RecordedChoices) -> None:
    for name in choices.listing.files:
        saved_listing(root, name, [])
    numbers = {
        *(evidence.pull_request for evidence in choices.pull_request_evidence),
        *(
            improvement.pull_request
            for improvement in choices.children_checked.improvements
            if improvement.pull_request is not None
        ),
    }
    for number in numbers:
        saved_pull_request(
            root,
            SavedPullRequest(number=number, head_branch="feature", commits=()),
        )
    log = root / "reads" / "api-reads.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(
        "".join(
            f"{read.model_dump_json()}\n"
            for read in choices.api_reads
            if read.counted_by is not RequestCountSource.COPY_MANIFEST
        )
    )


def inventory_inputs(
    root: Path,
    choices: RecordedChoices,
    runs: Sequence[SavedRun],
) -> InventoryInputs:
    copied = copied_runs(root, choices, runs)
    save_contending_runs(root)
    save_evidence_of(root, choices)
    return InventoryInputs(
        choices=choices,
        copied_runs=copied,
        evidence=read_saved_evidence(root, choices),
        window=BaselineWindow.of(choices, copied),
        copy_digests={run: digest_of(run) for run in copied.records},
    )


def scenario_runs(
    *,
    frontend: bool = False,
    legs_differ: bool = False,
    harness_macos_cpus: int | None = None,
    misread_on_ubuntu: bool = False,
    also_misread_on_ubuntu: Mapping[str, str] | None = None,
) -> tuple[SavedRun, ...]:
    return (
        main_run(
            legs_differ=legs_differ,
            harness_macos_cpus=harness_macos_cpus,
            misread_on_ubuntu=misread_on_ubuntu,
            also_misread_on_ubuntu=also_misread_on_ubuntu,
        ),
        pull_request_run(frontend=frontend, legs_differ=legs_differ),
        guard_run(),
        left_out_run(),
        left_out_pull_request_run(),
    )
