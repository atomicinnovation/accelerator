"""The baseline set of `assembly_runs`, saved and assembled into an
inventory over a real git history, and the runs that ran after it.

`main` run 11 ran at the baseline commit, and pull-request run 21 at a
commit after it. The `runtime-pin-guard.yml` run 31 and run 41, left out
of the set, ran at commits the history does not hold. The later runs,
`main` run 51, pull-request run 61 and `runtime-pin-guard.yml` run 71, ran
at the history's latest commit.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from tasks.shared.baseline_inventory.assembly import assemble
from tasks.shared.ci_timing.baseline_inventory import TestReference
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.log_archive import sanitised_job_name
from tasks.shared.ci_timing.record import ExecutedTest, OperatingSystem
from tasks.shared.ci_timing.run_copy import fetch_run_copy
from tests.unit.tasks.shared.baseline_coverage.histories import (
    workspace_files,
)
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    inventory_inputs,
    left_out_pull_request_run,
    left_out_run,
    main_run,
    pull_request_run,
    scenario_choices,
)
from tests.unit.tasks.shared.baseline_inventory.check_runs import guard_run
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedRun,
    SavedTask,
    fixture_run,
    saved_run,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    runner_output,
    write_inventory,
)

BASELINE_MAIN_RUN = "11/1"
PULL_REQUEST_RUN = "21/1"
GUARD_RUN = "31/1"
LEFT_OUT_RUN = "41/1"
LATER_MAIN_RUN = "51/1"
LATER_PULL_REQUEST_RUN = "61/1"
LATER_GUARD_RUN = "71/1"
BASELINE_SET = (BASELINE_MAIN_RUN, PULL_REQUEST_RUN, GUARD_RUN)

UBUNTU_LEG = "Run unit tests (ubuntu-latest)"
MACOS_LEG = "Run unit tests (macos-latest)"
CHECK_CLI = "Check cli"
HARNESS = "Check measurement harness"
UNIT_TESTS = "test:unit:tasks"
CLI_UNIT_TESTS = "test:unit:cli"

FAILING = "test_lane.py::test_a_failing_test"
FIRST_PASSING = "test_lane.py::test_a_passing_test[1]"
SECOND_PASSING = "test_lane.py::test_a_passing_test[2]"
RENAMED = "test_lane.py::test_a_renamed_test"
REPLACEMENT = "test_lane.py::test_a_replacing_test"

HARNESS_CHECK = "ubuntu|task|measure:check"
LINT_CHECK = "ubuntu|task|lint:cli"
NOT_RUN_CHECK = "ubuntu|step|echo%20approved"
GUARD_WORKFLOW = "runtime-pin-guard.yml"

_GUARD_JOB = "Guard vendored runtime pins"
_GUARD_STEP = "Guard pins"
_LATER = "2026-12-19T10:00:00Z"


def reference(name: str, os: OperatingSystem, *, leaf: str = UNIT_TESTS) -> str:
    return TestReference(
        leaf=leaf, os=os, test=ExecutedTest(pass_label=None, name=name)
    ).text


def _test_function(name: str) -> str:
    return name.partition("::")[2]


def unit_tests_output(
    *, renamed: Mapping[str, str] | None = None, dropped: str | None = None
) -> list[str]:
    lines = runner_output("pytest-verbose.txt")
    if dropped is not None:
        lines = [
            line.replace("1 failed, 2 passed", "1 failed, 1 passed")
            for line in lines
            if _test_function(dropped) not in line
        ]
    for was, now in (renamed or {}).items():
        lines = [
            line.replace(_test_function(was), _test_function(now))
            for line in lines
        ]
    return lines


def cli_unit_tests(*names: str) -> SavedTask:
    count = len(names)
    return SavedTask(
        CLI_UNIT_TESTS,
        output=[
            *(
                f"        PASS [   0.028s] ({n}/{count}) {name}"
                for n, name in enumerate(names, start=1)
            ),
            f"     Summary [   0.034s] {count} tests run: {count} passed, "
            "0 skipped",
        ],
    )


def _job(run: SavedRun, name: str) -> SavedJob:
    [job] = [job for job in run.jobs if job.name == name]
    return job


def _with_job(run: SavedRun, job: SavedJob) -> SavedRun:
    return replace(
        run,
        jobs=tuple(job if each.name == job.name else each for each in run.jobs),
    )


def with_unit_tests_output(
    run: SavedRun, leg: str, output: Sequence[str]
) -> SavedRun:
    job = _job(run, leg)
    [step] = job.steps
    tasks = tuple(
        replace(task, output=output) if task.name == UNIT_TESTS else task
        for task in step.tasks
    )
    return _with_job(run, replace(job, steps=(replace(step, tasks=tasks),)))


def without_job(run: SavedRun, name: str) -> SavedRun:
    return _with_job(run, SavedJob(_job(run, name).job_id, name, ran=False))


@dataclass(frozen=True)
class History:
    checkout: Path
    baseline: str
    pull_request: str
    renaming: str
    removing: str
    removing_from_the_launcher: str
    ci_change: str
    later: str


def _history(checkout: Path) -> History:
    repository = GitRepository(checkout)
    return History(
        checkout=checkout,
        baseline=repository.commit(
            {
                "README.md": "baseline\n",
                **workspace_files({"accelerator": "launcher"}),
                "cli/launcher/src/lib.rs": "fn a_dropped_test() {}\n",
            },
            "baseline",
        ),
        pull_request=repository.commit({"src/a.txt": "a\n"}, "pull request"),
        renaming=repository.commit(
            {"tests/test_lane.py": "renamed\n"}, "rename the failing test"
        ),
        removing=repository.commit(
            {"test_lane.py": "removed\n"}, "remove a passing test"
        ),
        removing_from_the_launcher=repository.commit(
            {"cli/launcher/src/lib.rs": "removed\n"}, "remove a launcher test"
        ),
        ci_change=repository.commit(
            {"tasks/lanes.py": "changed\n"}, "change how the lanes run"
        ),
        later=repository.commit({"src/b.txt": "b\n"}, "later"),
    )


def ledger_text(*entries: str, records: Sequence[str] = ()) -> str:
    return (
        "# PP-1014 experiment ledger\n\n"
        "## Gate changes\n\n"
        + "\n".join(entries)
        + "\n## Ordinary removals and renames\n\n"
        + "\n".join(records)
        + "\n## Closures\n"
    )


@dataclass(frozen=True)
class SavedSet:
    copies: Path
    inventory: Path
    ledger: Path
    history: History

    def later_main_run(self, *, also_ran: Sequence[SavedTask] = ()) -> SavedRun:
        return main_run(
            51,
            head_sha=self.history.later,
            created_at=_LATER,
            check_cli_also_ran=also_ran,
        )

    def later_pull_request_run(self) -> SavedRun:
        return replace(
            pull_request_run(61, created_at=_LATER),
            head_sha=self.history.later,
        )

    def later_guard_run(self, *, also_runs: Sequence[str] = ()) -> SavedRun:
        run = replace(
            guard_run(),
            run_id=71,
            head_sha=self.history.later,
            created_at=_LATER,
        )
        job = _job(run, _GUARD_JOB)
        steps = tuple(
            replace(
                step,
                tasks=(*step.tasks, *(SavedTask(task) for task in also_runs)),
            )
            if step.name == _GUARD_STEP
            else step
            for step in job.steps
        )
        return _with_job(run, replace(job, steps=steps))

    def save(self, *runs: SavedRun) -> None:
        for run in runs:
            saved_run(run, self.copies)

    def save_without_the_log_of(self, run: SavedRun, job: str) -> None:
        fixture = fixture_run(run)
        logs = {
            attempt: {
                name: log
                for name, log in archive.items()
                if not name.endswith(f"_{sanitised_job_name(job)}.txt")
            }
            for attempt, archive in fixture.archives.items()
        }
        fetch_run_copy(
            run.address,
            replace(fixture, archives=logs).transport(),
            CopySource(self.copies, writable=True).attempt_directory(
                run.run_id, run.attempt
            ),
        )

    def write_ledger(self, *entries: str, records: Sequence[str] = ()) -> None:
        self.ledger.write_text(ledger_text(*entries, records=records))


def saved_set(
    root: Path,
    *,
    copies: Path | None = None,
    main_also_ran: Sequence[SavedTask] = (),
) -> SavedSet:
    history = _history(root / "checkout")
    baseline_runs = (
        main_run(head_sha=history.baseline, check_cli_also_ran=main_also_ran),
        replace(pull_request_run(), head_sha=history.pull_request),
        guard_run(),
        left_out_run(),
        left_out_pull_request_run(),
    )
    copies = copies or root / "copies"
    assembled = assemble(
        inventory_inputs(copies, scenario_choices(), baseline_runs)
    )
    inventory = root / "inventory.json"
    write_inventory(assembled.inventory, inventory)
    saved = SavedSet(
        copies=copies,
        inventory=inventory,
        ledger=root / "ledger.md",
        history=history,
    )
    saved.write_ledger()
    return saved
