"""Each mise task a job's steps ran, from the lines mise prefixes with it.

The prefixes are as mise colours them in run 49881498629's logs, and the
failure lines as job 137252798247 of run 45032281846 printed them.
"""

from tasks.shared.build_measurement.timeline import StampedLine, TaskOutcome
from tasks.shared.ci_timing.job_log import LoggedStep, StepLines
from tasks.shared.ci_timing.record import (
    CargoBuild,
    NotReported,
    NotReportedReason,
    Reported,
    TaskRecord,
)
from tasks.shared.ci_timing.task_records import task_records

CLI = "\x1b[38;5;12m[test:unit:cli]\x1b[0m"
VISUALISER = "\x1b[32m\x1b[2m[test:unit:visualiser]\x1b[0m"
FINALISE = "\x1b[38;5;13m[prerelease:finalise]\x1b[0m"
PYTHON = "\x1b[35m\x1b[2m[deps:install:python]\x1b[0m"


def _step(name: str, *texts: str) -> StepLines:
    return StepLines(
        LoggedStep(
            name=name,
            ran=True,
            started_at=0,
            completed_at=100,
            opened_by=f"##[group]Run {name}",
        ),
        tuple(
            StampedLine(at=float(at), text=text)
            for at, text in enumerate(texts)
        ),
    )


def _by_name(records: tuple[TaskRecord, ...]) -> dict[str, TaskRecord]:
    return {record.name: record for record in records}


def test_interleaved_tasks_each_read_their_own_finished_in_line():
    records = _by_name(
        task_records(
            [
                _step(
                    "Run unit tests",
                    f"{CLI} \x1b[1m$ invoke test.cli.run\x1b[0m",
                    f"{VISUALISER} \x1b[1m$ invoke test.unit.visualiser\x1b[0m",
                    f"{VISUALISER} Finished in 162.31s",
                    f"{CLI} \x1b[2mFinished in 850ms\x1b[0m",
                )
            ]
        )
    )

    assert records["test:unit:visualiser"].finished_in_seconds == Reported(
        value=162.31
    )
    assert records["test:unit:cli"].finished_in_seconds == Reported(value=0.85)
    assert records["test:unit:cli"].step == "Run unit tests"


def test_a_task_that_exited_with_a_status_failed():
    [record] = task_records(
        [_step("Run", f"{CLI} $ invoke", f"{CLI} exited with status 101")]
    )

    assert record.outcome is TaskOutcome.FAILED
    assert record.finished_in_seconds == NotReported(
        reason=NotReportedReason.NO_FINISHED_IN_LINE
    )


def test_a_task_mise_reports_as_failed_failed():
    [record] = task_records(
        [
            _step(
                "Finalise prerelease",
                f"{FINALISE} \x1b[1m$ invoke prerelease.finalise\x1b[0m",
                f"{FINALISE} \x1b[31mERROR\x1b[0m task failed",
            )
        ]
    )

    assert record.outcome is TaskOutcome.FAILED


def test_a_task_whose_sources_are_up_to_date_was_skipped():
    [record] = task_records(
        [_step("Build", f"{CLI} sources up-to-date, skipping")]
    )

    assert record.outcome is TaskOutcome.SKIPPED


def test_a_task_with_no_finished_in_line_succeeded_without_a_duration():
    [record] = task_records(
        [
            _step(
                "Report", f"{PYTHON} \x1b[1m$ invoke deps.install-python\x1b[0m"
            )
        ]
    )

    assert record == TaskRecord(
        name="deps:install:python",
        step="Report",
        finished_in_seconds=NotReported(
            reason=NotReportedReason.NO_FINISHED_IN_LINE
        ),
        outcome=TaskOutcome.SUCCEEDED,
        third_party_crates=0,
        cargo_builds=(),
    )


def test_each_task_counts_its_own_distinct_third_party_crates():
    records = _by_name(
        task_records(
            [
                _step(
                    "Run unit tests",
                    f"{CLI}    Compiling serde v1.0.219",
                    f"{VISUALISER}    Compiling serde v1.0.219",
                    f"{CLI}    Compiling serde v1.0.219",
                    f"{CLI}    Compiling libc v0.2.177",
                    f"{CLI}    Compiling corpus v1.24.0 "
                    "(/home/runner/work/accelerator/accelerator/cli/corpus)",
                )
            ]
        )
    )

    assert records["test:unit:cli"].third_party_crates == 2
    assert records["test:unit:visualiser"].third_party_crates == 1


def test_each_task_records_its_own_cargo_builds():
    records = _by_name(
        task_records(
            [
                _step(
                    "Run unit tests",
                    f"{CLI}    Finished `test` profile [unoptimized] "
                    "target(s) in 1m 02s",
                    f"{VISUALISER}    Finished `test` profile [unoptimized] "
                    "target(s) in 3.50s",
                )
            ]
        )
    )

    assert records["test:unit:cli"].cargo_builds == (
        CargoBuild(profile="test", seconds=62.0, workspace_crates=()),
    )
    assert [
        build.seconds for build in records["test:unit:visualiser"].cargo_builds
    ] == [3.5]


def test_a_task_run_in_two_steps_has_a_record_for_each():
    records = task_records(
        [
            _step("Report the runner's CPU counts", f"{PYTHON} $ invoke"),
            _step(
                "Run integration tests",
                f"{PYTHON} $ invoke",
                f"{PYTHON} Finished in 2.03s",
            ),
        ]
    )

    assert [(record.name, record.step) for record in records] == [
        ("deps:install:python", "Report the runner's CPU counts"),
        ("deps:install:python", "Run integration tests"),
    ]
    assert records[1].finished_in_seconds == Reported(value=2.03)


def test_a_bracketed_line_mise_did_not_colour_is_not_a_task():
    records = task_records(
        [
            _step(
                "Checkout code",
                "[command]/usr/bin/git log -1 --format=%H",
                "\x1b[2mFinished in 454.84s\x1b[0m",
            )
        ]
    )

    assert records == ()
