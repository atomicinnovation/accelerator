from pathlib import Path

import pytest

from tasks.shared.ci_timing.accuracy import (
    AccuracyReport,
    FigureStatus,
    ReferenceFigure,
    evaluate,
    load_reference_figures,
)
from tasks.shared.ci_timing.accuracy_report import accuracy_report
from tasks.shared.ci_timing.record import (
    CargoBuild,
    CiRunRecord,
    CriticalPath,
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    MainCriticalPath,
    MatchedSignature,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    QueueSplit,
    Reported,
    RustCache,
    RustCacheRestore,
    StepRecord,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    run_record,
    task_record,
)

GATE = "CI passed"
INTEGRATION_MACOS = "Run integration tests (macos-latest)"
INTEGRATION_UBUNTU = "Run integration tests (ubuntu-latest)"
PRERELEASE = "Create prerelease"


def _figures(tmp_path: Path, entries: str) -> tuple[ReferenceFigure, ...]:
    path = tmp_path / "reference_figures.toml"
    path.write_text(entries)
    return load_reference_figures(path)


def _entry(
    figure_id: str,
    *,
    runs: tuple[str, ...] = ("101/1",),
    mapping: str,
    index: int | tuple[int, int] = 0,
) -> str:
    claimed = index if isinstance(index, int) else list(index)
    listed = ", ".join(f'"{run}"' for run in runs)
    return (
        f"[[figure]]\n"
        f'id = "{figure_id}"\n'
        f"runs = [{listed}]\n"
        f'appendix = "{figure_id}"\n'
        f'passage = "{figure_id}"\n'
        f"index = {claimed}\n"
        f"{mapping}\n"
    )


def _measured(output: str, expected: str, tolerance: str) -> str:
    return (
        f"output = {{ {output} }}\n"
        f"expected = {expected}\n"
        f'tolerance = "{tolerance}"\n'
    )


def _pull_request(run_id: int, wall_seconds: float, *jobs) -> CiRunRecord:
    return run_record(
        run_id,
        *jobs,
        critical_path=PullRequestCriticalPath(
            path=Reported(
                value=CriticalPath(
                    jobs=(GATE,),
                    execution_seconds=wall_seconds,
                    runner_queue_seconds=0.0,
                    lock_wait_seconds=0.0,
                )
            ),
            wall_to_ci_passed_seconds=Reported(value=wall_seconds),
        ),
    )


def _main(run_id: int, gate_seconds: float, total_seconds: float, *jobs):
    return run_record(
        run_id,
        *jobs,
        critical_path=MainCriticalPath(
            path=NotReported(reason=NotReportedReason.TARGET_DID_NOT_RUN),
            wall_to_gate_seconds=Reported(value=gate_seconds),
            wall_to_prerelease_seconds=Reported(value=total_seconds),
        ),
    )


def _records(*records: CiRunRecord):
    return {
        RunReference(record.run_id, record.attempt): record
        for record in records
    }


def _only(report: AccuracyReport):
    [result] = report.results
    return result


WALL = 'selector = "critical-path.wall-to-ci-passed.minutes"'


class TestOutputs:
    def test_a_record_value_is_converted_to_the_appendixs_unit(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry("wall", mapping=_measured(WALL, "88.8", "duration")),
        )

        result = _only(evaluate(figures, _records(_pull_request(101, 5330))))

        assert result.status is FigureStatus.OK
        assert result.measured == "88.83"

    def test_a_median_of_record_values(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "median",
                runs=("101/1", "102/1", "103/1", "104/1"),
                mapping=_measured(
                    f'{WALL}, combination = "median"', "45", "duration"
                ),
            ),
        )
        records = _records(
            *(
                _pull_request(run_id, minutes * 60)
                for run_id, minutes in zip(
                    (101, 102, 103, 104), (20, 40, 50, 90), strict=True
                )
            )
        )

        assert _only(evaluate(figures, records)).measured == "45"

    def test_a_sum_of_record_values(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "sum",
                runs=("101/1", "102/1"),
                mapping=_measured(
                    'selector = "job.execution.minutes", '
                    f'job = "{INTEGRATION_MACOS}", combination = "sum"',
                    "3",
                    "duration",
                ),
            ),
        )
        records = _records(
            _pull_request(101, 0, job_record(INTEGRATION_MACOS, seconds=60)),
            _pull_request(102, 0, job_record(INTEGRATION_MACOS, seconds=120)),
        )

        result = _only(evaluate(figures, records))

        assert (result.status, result.measured) == (FigureStatus.OK, "3")

    def test_a_range_is_its_minimum_and_maximum(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "range",
                runs=("101/1", "102/1", "103/1"),
                index=(0, 1),
                mapping=_measured(
                    'selector = "task.finished-in.seconds", '
                    f'job = "{INTEGRATION_UBUNTU}", '
                    'task = "test:integration:release-guard", '
                    'combination = "range"',
                    "[885, 1244]",
                    "duration",
                ),
            ),
        )
        records = _records(
            *(
                _pull_request(
                    run_id,
                    0,
                    job_record(
                        INTEGRATION_UBUNTU,
                        tasks=[
                            task_record(
                                "test:integration:release-guard",
                                seconds=seconds,
                            )
                        ],
                    ),
                )
                for run_id, seconds in (
                    (101, 885.12),
                    (102, 1000.0),
                    (103, 1243.73),
                )
            )
        )

        result = _only(evaluate(figures, records))

        assert (result.status, result.measured) == (
            FigureStatus.OK,
            "885.12 to 1243.73",
        )

    def test_each_run_must_give_the_figure(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "cpus",
                runs=("101/1", "102/1"),
                mapping=_measured(
                    'selector = "job.cpu-count", '
                    f'job = "{INTEGRATION_MACOS}", combination = "each"',
                    "3",
                    "exact",
                ),
            ),
        )
        records = _records(
            _pull_request(101, 0, job_record(INTEGRATION_MACOS, cpus=3)),
            _pull_request(102, 0, job_record(INTEGRATION_MACOS, cpus=5)),
        )

        result = _only(evaluate(figures, records))

        assert (result.status, result.measured) == (FigureStatus.MISS, "3, 5")

    def test_a_count_of_runs_giving_a_value(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "rejected",
                runs=("101/1", "102/1"),
                mapping=_measured(
                    'selector = "job.failure.signature", '
                    f'job = "{PRERELEASE}", combination = "count", '
                    'counting = "rejected-push"',
                    "2",
                    "exact",
                ),
            ),
        )
        rejected = Reported(
            value=FailureAttribution(
                step=Reported(value="Finalise prerelease"),
                task="prerelease:finalise",
                test=None,
                failing_tasks=(
                    FailingTask(task="prerelease:finalise", test=None),
                ),
                cause=MatchedSignature(signature="rejected-push"),
            )
        )
        records = _records(
            *(
                _main(run_id, 0, 0, job_record(PRERELEASE, failure=rejected))
                for run_id in (101, 102)
            )
        )

        assert _only(evaluate(figures, records)).status is FigureStatus.OK

    @pytest.mark.parametrize(
        ("expected", "status"),
        [("1", FigureStatus.OK), ("2", FigureStatus.MISS)],
    )
    def test_a_count_counts_only_the_runs_giving_its_value(
        self, tmp_path, expected, status
    ):
        figures = _figures(
            tmp_path,
            _entry(
                "rejected",
                runs=("101/1", "102/1"),
                mapping=_measured(
                    'selector = "job.failure.signature", '
                    f'job = "{PRERELEASE}", combination = "count", '
                    'counting = "rejected-push"',
                    expected,
                    "exact",
                ),
            ),
        )

        def failed_with(signature: str) -> CiRunRecord:
            return _main(
                101 if signature == "rejected-push" else 102,
                0,
                0,
                job_record(
                    PRERELEASE,
                    failure=Reported(
                        value=FailureAttribution(
                            step=Reported(value="Finalise prerelease"),
                            task="prerelease:finalise",
                            test=None,
                            failing_tasks=(
                                FailingTask(
                                    task="prerelease:finalise", test=None
                                ),
                            ),
                            cause=MatchedSignature(signature=signature),
                        )
                    ),
                ),
            )

        records = _records(
            failed_with("rejected-push"), failed_with("release-upload")
        )

        result = _only(evaluate(figures, records))

        assert (result.status, result.measured) == (status, "1")

    def test_a_job_is_named_by_its_id(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "minutes",
                mapping=_measured(
                    'selector = "job.execution.minutes", job = 152522601823',
                    "30.8",
                    "duration",
                ),
            ),
        )
        records = _records(
            _pull_request(
                101,
                0,
                job_record(
                    INTEGRATION_MACOS, seconds=1849, job_id=152522601823
                ),
            )
        )

        assert _only(evaluate(figures, records)).measured == "30.82"

    def test_the_jobs_before_ci_passed_are_those_that_ran(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "jobs",
                mapping=_measured(
                    'selector = "jobs-before-ci-passed.macos.count"',
                    "1",
                    "exact",
                ),
            ),
        )
        records = _records(
            _pull_request(
                101,
                0,
                job_record(INTEGRATION_MACOS),
                job_record(INTEGRATION_UBUNTU, os=OperatingSystem.UBUNTU),
                job_record(
                    "Run unit tests (macos-latest)",
                    conclusion=JobConclusion.SKIPPED,
                ),
                job_record(GATE, os=OperatingSystem.UBUNTU),
            )
        )

        assert _only(evaluate(figures, records)).measured == "1"

    def test_the_jobs_before_ci_passed_leave_out_the_gate(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "jobs",
                mapping=_measured(
                    'selector = "jobs-before-ci-passed.count"', "2", "exact"
                ),
            ),
        )
        records = _records(
            _pull_request(
                101,
                0,
                job_record(INTEGRATION_MACOS),
                job_record(INTEGRATION_UBUNTU, os=OperatingSystem.UBUNTU),
                job_record(GATE, os=OperatingSystem.UBUNTU),
            )
        )

        assert _only(evaluate(figures, records)).status is FigureStatus.OK

    def test_a_main_runs_walls_steps_and_concurrency_wait(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "gate",
                mapping=_measured(
                    'selector = "critical-path.wall-to-gate.minutes"',
                    "35.2",
                    "duration",
                ),
            )
            + _entry(
                "total",
                mapping=_measured(
                    'selector = "critical-path.wall-to-prerelease.minutes"',
                    "231.1",
                    "duration",
                ),
            )
            + _entry(
                "prepare",
                mapping=_measured(
                    'selector = "step.execution.minutes", '
                    f'job = "{PRERELEASE}", step = "Prepare prerelease"',
                    "93.5",
                    "duration",
                ),
            )
            + _entry(
                "wait",
                mapping=_measured(
                    'selector = "job.concurrency-wait.minutes", '
                    f'job = "{PRERELEASE}"',
                    "91.5",
                    "duration",
                ),
            ),
        )
        prerelease = job_record(
            PRERELEASE,
            steps=[
                StepRecord(
                    name="Prepare prerelease",
                    command=Reported(value="mise run prerelease:prepare"),
                    execution_seconds=Reported(value=5607.0),
                )
            ],
            queue_split=QueueSplit(
                holder_job_id=149009682350,
                lock_wait_seconds=5184.0,
                runner_queue_seconds=303.0,
            ),
        )
        records = _records(_main(101, 2115, 13867, prerelease))

        assert [
            (result.status, result.measured)
            for result in evaluate(figures, records).results
        ] == [
            (FigureStatus.OK, "35.25"),
            (FigureStatus.OK, "231.12"),
            (FigureStatus.OK, "93.45"),
            (FigureStatus.OK, "91.45"),
        ]

    def test_a_tasks_crates_and_the_cargo_builds_compiling_a_crate(
        self, tmp_path
    ):
        figures = _figures(
            tmp_path,
            _entry(
                "crates",
                mapping=_measured(
                    'selector = "task.third-party-crates", '
                    f'job = "{INTEGRATION_MACOS}", task = "build:cli:dev"',
                    "268",
                    "exact",
                ),
            )
            + _entry(
                "cross-compile",
                mapping=_measured(
                    'selector = "task.cargo-builds.minutes", '
                    f'job = "{PRERELEASE}", task = "prerelease:prepare", '
                    'compiling = "accelerator"',
                    "92.2",
                    "duration",
                ),
            ),
        )

        def build(seconds: float, *crates: str) -> CargoBuild:
            return CargoBuild(
                profile="release", seconds=seconds, workspace_crates=crates
            )

        records = _records(
            _pull_request(
                101,
                0,
                job_record(
                    INTEGRATION_MACOS,
                    tasks=[task_record("build:cli:dev", crates=268)],
                ),
                job_record(
                    PRERELEASE,
                    tasks=[
                        task_record(
                            "prerelease:prepare",
                            cargo_builds=[
                                build(84, "process"),
                                build(1240, "kernel", "accelerator"),
                                build(1356, "accelerator"),
                                build(1422, "accelerator"),
                                build(1511, "accelerator"),
                            ],
                        )
                    ],
                ),
            )
        )

        assert [
            (result.status, result.measured)
            for result in evaluate(figures, records).results
        ] == [(FigureStatus.OK, "268"), (FigureStatus.OK, "92.15")]

    def test_a_task_of_a_job_whose_log_was_not_read_misses_saying_why(
        self, tmp_path
    ):
        figures = _figures(
            tmp_path,
            _entry(
                "crates",
                mapping=_measured(
                    'selector = "task.third-party-crates", '
                    f'job = "{INTEGRATION_MACOS}", task = "build:cli:dev"',
                    "268",
                    "exact",
                ),
            ),
        )
        records = _records(
            _pull_request(
                101,
                0,
                job_record(
                    INTEGRATION_MACOS,
                    unread_log=NotReportedReason.NO_JOB_LOG,
                ),
            )
        )

        result = _only(evaluate(figures, records))

        assert result.status is FigureStatus.MISS
        assert NotReportedReason.NO_JOB_LOG in result.measured

    def test_a_restored_cache_key_and_its_full_match(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "key",
                mapping=_measured(
                    'selector = "rust-cache.restored-key-fragment", '
                    f'job = "{INTEGRATION_UBUNTU}"',
                    '"b9c20090"',
                    "exact",
                ),
            )
            + _entry(
                "full-match",
                mapping=_measured(
                    'selector = "rust-cache.every-restore-full-match"',
                    "true",
                    "exact",
                ),
            ),
        )
        key = "v0-rust-test-integration-Linux-x64-b1c81373-b9c20090"
        cache = Reported(
            value=RustCache(
                restores=(
                    RustCacheRestore(
                        key=key, restored_from=key, full_match=True
                    ),
                ),
                saved=False,
            )
        )
        records = _records(
            _pull_request(
                101, 0, job_record(INTEGRATION_UBUNTU, rust_cache=cache)
            )
        )

        assert [
            (result.status, result.measured)
            for result in evaluate(figures, records).results
        ] == [(FigureStatus.OK, "b9c20090"), (FigureStatus.OK, "true")]


@pytest.mark.parametrize(
    ("conclusion", "why"),
    [
        (JobConclusion.SUCCESS, "in no concurrency group"),
        (JobConclusion.SKIPPED, "did not run"),
    ],
)
def test_a_job_without_a_queue_split_says_why(tmp_path, conclusion, why):
    figures = _figures(
        tmp_path,
        _entry(
            "wait",
            mapping=_measured(
                'selector = "job.concurrency-wait.minutes", '
                f'job = "{PRERELEASE}"',
                "91.5",
                "duration",
            ),
        ),
    )
    records = _records(
        _main(101, 0, 0, job_record(PRERELEASE, conclusion=conclusion))
    )

    result = _only(evaluate(figures, records))

    assert result.status is FigureStatus.MISS
    assert why in result.measured


FULL_MATCH = _measured(
    'selector = "rust-cache.every-restore-full-match"', "true", "exact"
)


class TestEveryRestoreFullMatch:
    @staticmethod
    def _restored(job: str, *, full_match: bool = True) -> JobRecord:
        key = "v0-rust-test-integration-Linux-x64-b1c81373-b9c20090"
        return job_record(
            job,
            os=OperatingSystem.UBUNTU,
            rust_cache=Reported(
                value=RustCache(
                    restores=(
                        RustCacheRestore(
                            key=key, restored_from=key, full_match=full_match
                        ),
                    ),
                    saved=False,
                )
            ),
        )

    def _judged(self, tmp_path, *jobs: JobRecord):
        figures = _figures(tmp_path, _entry("full-match", mapping=FULL_MATCH))
        return _only(evaluate(figures, _records(_pull_request(101, 0, *jobs))))

    def test_a_restore_that_was_no_full_match_misses(self, tmp_path):
        result = self._judged(
            tmp_path,
            self._restored(INTEGRATION_UBUNTU),
            self._restored(GATE, full_match=False),
        )

        assert (result.status, result.measured) == (FigureStatus.MISS, "false")

    def test_a_run_restoring_no_cache_is_not_measured(self, tmp_path):
        result = self._judged(tmp_path, job_record(INTEGRATION_UBUNTU))

        assert result.status is FigureStatus.MISS
        assert "no cache was restored" in result.measured

    def test_a_job_whose_cache_is_unknown_leaves_it_unmeasured(self, tmp_path):
        result = self._judged(
            tmp_path,
            self._restored(INTEGRATION_UBUNTU),
            job_record(
                INTEGRATION_MACOS,
                rust_cache=NotReported(reason=NotReportedReason.NO_JOB_LOG),
            ),
        )

        assert result.status is FigureStatus.MISS
        assert NotReportedReason.NO_JOB_LOG in result.measured

    @pytest.mark.parametrize(
        "conclusion", [JobConclusion.SKIPPED, JobConclusion.SUCCESS]
    )
    def test_a_job_with_no_cache_to_restore_does_not_count(
        self, tmp_path, conclusion
    ):
        result = self._judged(
            tmp_path,
            self._restored(INTEGRATION_UBUNTU),
            job_record(
                INTEGRATION_MACOS,
                conclusion=conclusion,
                rust_cache=NotReported(
                    reason=NotReportedReason.JOB_DID_NOT_RUN
                    if conclusion is JobConclusion.SKIPPED
                    else NotReportedReason.NO_CACHE_STEP
                ),
            ),
        )

        assert (result.status, result.measured) == (FigureStatus.OK, "true")


class TestTolerances:
    @pytest.mark.parametrize(
        ("seconds", "status"),
        [
            (6294.0, FigureStatus.OK),
            (6300.0, FigureStatus.OK),
            (6306.0, FigureStatus.MISS),
            (5706.0, FigureStatus.OK),
            (5700.0, FigureStatus.OK),
            (5694.0, FigureStatus.MISS),
        ],
        ids=[
            "4.9% above",
            "5.0% above",
            "5.1% above",
            "4.9% below",
            "5.0% below",
            "5.1% below",
        ],
    )
    def test_a_duration_is_within_5_percent_of_the_expected_value(
        self, tmp_path, seconds, status
    ):
        figures = _figures(
            tmp_path, _entry("wall", mapping=_measured(WALL, "100", "duration"))
        )

        result = _only(evaluate(figures, _records(_pull_request(101, seconds))))

        assert result.status is status

    def test_a_tolerance_is_judged_in_exact_arithmetic(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry("wall", mapping=_measured(WALL, "10.2", "duration")),
        )

        result = _only(evaluate(figures, _records(_pull_request(101, 642.6))))

        assert result.status is FigureStatus.OK

    @pytest.mark.parametrize(
        ("lowest", "highest"), [(540, 1200), (600, 1320)], ids=["min", "max"]
    )
    def test_a_range_fails_when_either_end_does(
        self, tmp_path, lowest, highest
    ):
        figures = _figures(
            tmp_path,
            _entry(
                "range",
                runs=("101/1", "102/1"),
                index=(0, 1),
                mapping=_measured(
                    f'{WALL}, combination = "range"', "[10, 20]", "duration"
                ),
            ),
        )
        records = _records(
            _pull_request(101, lowest), _pull_request(102, highest)
        )

        assert _only(evaluate(figures, records)).status is FigureStatus.MISS

    @pytest.mark.parametrize(
        ("output", "expected", "job"),
        [
            (
                'selector = "task.third-party-crates", '
                f'job = "{INTEGRATION_MACOS}", task = "build:cli:dev"',
                "269",
                job_record(
                    INTEGRATION_MACOS,
                    tasks=[task_record("build:cli:dev", crates=268)],
                ),
            ),
            (
                f'selector = "job.cpu-count", job = "{INTEGRATION_MACOS}"',
                "5",
                job_record(INTEGRATION_MACOS, cpus=3),
            ),
        ],
        ids=["a count", "a cpu count"],
    )
    def test_a_count_must_match_exactly(self, tmp_path, output, expected, job):
        figures = _figures(
            tmp_path,
            _entry("count", mapping=_measured(output, expected, "exact")),
        )

        result = _only(evaluate(figures, _records(_pull_request(101, 0, job))))

        assert result.status is FigureStatus.MISS

    def test_a_cache_key_differing_in_one_character_misses(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "key",
                mapping=_measured(
                    'selector = "rust-cache.restored-key-fragment", '
                    f'job = "{INTEGRATION_UBUNTU}"',
                    '"b9c20091"',
                    "exact",
                ),
            ),
        )
        key = "v0-rust-test-integration-b9c20090"
        cache = Reported(
            value=RustCache(
                restores=(
                    RustCacheRestore(
                        key=key, restored_from=key, full_match=True
                    ),
                ),
                saved=False,
            )
        )
        records = _records(
            _pull_request(
                101, 0, job_record(INTEGRATION_UBUNTU, rust_cache=cache)
            )
        )

        assert _only(evaluate(figures, records)).status is FigureStatus.MISS

    def test_a_partial_match_misses_an_expected_full_match(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "full-match",
                mapping=_measured(
                    'selector = "rust-cache.every-restore-full-match"',
                    "true",
                    "exact",
                ),
            ),
        )
        cache = Reported(
            value=RustCache(
                restores=(
                    RustCacheRestore(
                        key="v0-a-1", restored_from="v0-a-0", full_match=False
                    ),
                ),
                saved=False,
            )
        )
        records = _records(
            _pull_request(
                101, 0, job_record(INTEGRATION_UBUNTU, rust_cache=cache)
            )
        )

        result = _only(evaluate(figures, records))

        assert (result.status, result.measured) == (FigureStatus.MISS, "false")


class TestFailingFigures:
    def test_a_missed_figure_is_named_with_its_expected_and_measured_values(
        self, tmp_path
    ):
        figures = _figures(
            tmp_path,
            _entry("wall", mapping=_measured(WALL, "88.8", "duration")),
        )

        report = evaluate(figures, _records(_pull_request(101, 600)))

        assert not report.passed
        assert "MISS        wall: expected 88.8, measured 10\n" in (
            accuracy_report(report)
        )

    def test_a_value_the_record_lacks_is_missed_saying_why(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry(
                "minutes",
                mapping=_measured(
                    f'selector = "job.execution.minutes", job = "{PRERELEASE}"',
                    "104.4",
                    "duration",
                ),
            ),
        )

        result = _only(evaluate(figures, _records(_pull_request(101, 0))))

        assert result.status is FigureStatus.MISS
        assert result.measured == f"no job named {PRERELEASE!r}"

    def test_an_unmapped_figure_fails(self, tmp_path):
        figures = _figures(tmp_path, _entry("unmapped", mapping=""))

        report = evaluate(figures, _records(_pull_request(101, 0)))

        assert _only(report).status is FigureStatus.UNMAPPED
        assert not report.passed
        assert "UNMAPPED    unmapped: neither an output nor an allowance\n" in (
            accuracy_report(report)
        )

    def test_a_figure_left_out_for_an_allowed_reason_passes(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry("batched", mapping='left_out = "batched-column"'),
        )

        report = evaluate(figures, {})

        assert _only(report).status is FigureStatus.OK
        assert report.passed
        assert "ok          batched: left out (batched-column)\n" in (
            accuracy_report(report)
        )

    def test_a_figure_left_out_for_an_unknown_reason_fails(self, tmp_path):
        figures = _figures(
            tmp_path, _entry("guess", mapping='left_out = "too-hard"')
        )

        report = evaluate(figures, {})

        assert _only(report).status is FigureStatus.UNALLOWED
        assert (
            "UNALLOWED   guess: left out as 'too-hard', no allowed reason\n"
            in (accuracy_report(report))
        )

    def test_a_figure_of_an_unreadable_run_fails(self, tmp_path):
        figures = _figures(
            tmp_path,
            _entry("wall", mapping=_measured(WALL, "88.8", "duration")),
        )
        records = {
            RunReference(101, 1): UnreadableRun(
                "run 101/1 is waiting, not completed"
            )
        }

        report = evaluate(figures, records)

        assert _only(report).status is FigureStatus.UNREADABLE
        assert (
            "UNREADABLE  wall: run 101/1 is waiting, not completed\n"
            in accuracy_report(report)
        )


class TestTheReport:
    def test_it_tallies_the_figures_then_repeats_the_failing_ones(
        self, tmp_path
    ):
        figures = _figures(
            tmp_path,
            _entry("near", mapping=_measured(WALL, "10", "duration"))
            + _entry("far", mapping=_measured(WALL, "20", "duration"))
            + _entry("batched", mapping='left_out = "batched-column"'),
        )

        text = accuracy_report(
            evaluate(figures, _records(_pull_request(101, 600)))
        )

        assert text == (
            "ok          near: expected 10, measured 10\n"
            "MISS        far: expected 20, measured 10\n"
            "ok          batched: left out (batched-column)\n"
            "\n"
            "Figures: 3; ok 2, MISS 1, UNMAPPED 0, UNALLOWED 0, "
            "UNREADABLE 0\n"
            "\n"
            "Failing:\n"
            "MISS        far: expected 20, measured 10\n"
        )

    def test_a_passing_check_lists_nothing_failing(self, tmp_path):
        figures = _figures(
            tmp_path, _entry("near", mapping=_measured(WALL, "10", "duration"))
        )

        text = accuracy_report(
            evaluate(figures, _records(_pull_request(101, 600)))
        )

        assert text.endswith("UNREADABLE 0\n")
