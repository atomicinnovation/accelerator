from fractions import Fraction

import pytest

from tasks.shared.baseline_inventory.figures import (
    INVENTORY_STRATA,
    CriticalPathSection,
    JobQueueSpread,
    NotReportedWall,
    OffThreeCpuRun,
    PipelineFigures,
    RunPath,
    StratumFigures,
    figure_text,
    off_three_cpu_sections,
    pipeline_figures,
)
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.comparison import (
    ExactSpread,
)
from tasks.shared.ci_timing.figure_gathering import SetLeftOut
from tasks.shared.ci_timing.figures import (
    CratesFigure,
    JobFigure,
    TaskFigure,
)
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    CriticalPath,
    JobConclusion,
    JobRecord,
    MainCriticalPath,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    PullRequestCriticalPath,
    Reading,
    Reported,
    RunEvent,
    WorkflowCriticalPath,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.baseline_inventory.set_records import (
    MACOS,
    UBUNTU,
    lane,
    run,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    mac_vm_job_record,
    task_record,
)

MACOS_INTEL = OperatingSystem.MACOS_INTEL
UBUNTU_STRATUM = Stratum(os=UBUNTU, cpus=None)
MACOS_ON_3 = Stratum(os=MACOS, cpus=3)
INTEL_STRATUM = Stratum(os=MACOS_INTEL, cpus=None)
CHECK_CLI = "Check cli"
UNIT_MACOS = "Unit (macos)"
INTEL = "Intel"
UNIT = "test:unit:tasks"
PATH_JOBS = (CHECK_CLI, UNIT_MACOS, "CI passed")


def _spread(median, minimum, maximum, values: int) -> ExactSpread:
    return ExactSpread(
        Fraction(median), Fraction(minimum), Fraction(maximum), values
    )


def _job(
    name: str,
    *,
    os: OperatingSystem,
    seconds: float,
    queue: float | NotReportedReason,
    cpus: int | None = 3,
    job_id: int = 1,
    **detail,
) -> JobRecord:
    return job_record(
        name, seconds=seconds, os=os, cpus=cpus, job_id=job_id, **detail
    ).model_copy(
        update={
            "queue_seconds": NotReported(reason=queue)
            if isinstance(queue, NotReportedReason)
            else Reported(value=queue)
        }
    )


def _reading(value: float | NotReportedReason) -> Reading[float]:
    if isinstance(value, NotReportedReason):
        return NotReported(reason=value)
    return Reported(value=value)


def _path(
    execution: float, runner_queue: float, lock_wait: float
) -> Reported[CriticalPath]:
    return Reported(
        value=CriticalPath(
            jobs=PATH_JOBS,
            execution_seconds=execution,
            runner_queue_seconds=runner_queue,
            lock_wait_seconds=lock_wait,
        )
    )


def _pull_request_path(
    execution: float,
    runner_queue: float,
    lock_wait: float,
    wall: float | NotReportedReason,
) -> PullRequestCriticalPath:
    return PullRequestCriticalPath(
        path=_path(execution, runner_queue, lock_wait),
        wall_to_ci_passed_seconds=_reading(wall),
    )


def _main_path(
    execution: float, *, gate: float, prerelease: float
) -> MainCriticalPath:
    return MainCriticalPath(
        path=_path(execution, 0.0, 0.0),
        wall_to_gate_seconds=_reading(gate),
        wall_to_prerelease_seconds=_reading(prerelease),
    )


def _pull_request_run(
    run_id: int,
    *,
    check_cpus: int,
    check_seconds: float,
    check_queue: float,
    unit_seconds: float,
    unit_queue: float,
    finished_in: float | None,
    intel_seconds: float,
    path: PullRequestCriticalPath,
) -> CiRunRecord:
    return run(
        run_id,
        _job(
            CHECK_CLI,
            os=UBUNTU,
            cpus=check_cpus,
            seconds=check_seconds,
            queue=check_queue,
            job_id=1,
            lanes=[lane("test:unit:cli", "a", "b")],
        ),
        _job(
            UNIT_MACOS,
            os=MACOS,
            seconds=unit_seconds,
            queue=unit_queue,
            job_id=2,
            tasks=[task_record(UNIT, seconds=finished_in, crates=5)],
        ),
        _job(INTEL, os=MACOS_INTEL, seconds=intel_seconds, queue=1.0, job_id=3),
        event=RunEvent.PULL_REQUEST,
        created=10 * run_id,
        critical_path=path,
    )


def _pull_request_runs() -> list[CiRunRecord]:
    return [
        _pull_request_run(
            1,
            check_cpus=2,
            check_seconds=10.0,
            check_queue=1.0,
            unit_seconds=100.0,
            unit_queue=10.0,
            finished_in=60.0,
            intel_seconds=50.0,
            path=_pull_request_path(300.0, 20.0, 0.0, 400.0),
        ),
        _pull_request_run(
            2,
            check_cpus=2,
            check_seconds=20.0,
            check_queue=2.0,
            unit_seconds=200.0,
            unit_queue=20.0,
            finished_in=80.0,
            intel_seconds=50.0,
            path=_pull_request_path(500.0, 40.0, 0.0, 600.0),
        ),
        _pull_request_run(
            3,
            check_cpus=4,
            check_seconds=30.0,
            check_queue=3.0,
            unit_seconds=300.0,
            unit_queue=30.0,
            finished_in=70.0,
            intel_seconds=70.0,
            path=_pull_request_path(
                400.0, 30.0, 10.0, NotReportedReason.TARGET_DID_NOT_RUN
            ),
        ),
        _pull_request_run(
            4,
            check_cpus=4,
            check_seconds=40.0,
            check_queue=4.0,
            unit_seconds=400.0,
            unit_queue=40.0,
            finished_in=None,
            intel_seconds=70.0,
            path=_pull_request_path(600.0, 50.0, 30.0, 800.0),
        ),
    ]


def _main_run() -> CiRunRecord:
    return run(
        5,
        _job(CHECK_CLI, os=UBUNTU, cpus=2, seconds=90.0, queue=9.0),
        created=100,
        critical_path=_main_path(700.0, gate=650.0, prerelease=900.0),
    )


def _the_set() -> list[CiRunRecord]:
    return [_main_run(), *_pull_request_runs()]


def _stratum(figures: PipelineFigures, stratum: Stratum) -> StratumFigures:
    return next(each for each in figures.strata if each.stratum == stratum)


@pytest.fixture
def pull_request_figures() -> PipelineFigures:
    return pipeline_figures(Pipeline.PULL_REQUEST, _the_set())


class TestStratumSpreads:
    def test_the_strata_are_ubuntu_macos_on_3_cpus_and_macos_intel(self):
        assert INVENTORY_STRATA == (UBUNTU_STRATUM, MACOS_ON_3, INTEL_STRATUM)

    def test_each_pipeline_has_a_section_for_every_stratum(
        self, pull_request_figures
    ):
        assert pull_request_figures.pipeline is Pipeline.PULL_REQUEST
        assert [each.stratum for each in pull_request_figures.strata] == [
            UBUNTU_STRATUM,
            MACOS_ON_3,
            INTEL_STRATUM,
        ]

    def test_a_pipelines_figures_are_over_its_own_runs_only(
        self, pull_request_figures
    ):
        main = pipeline_figures(Pipeline.MAIN, _the_set())

        assert _stratum(main, UBUNTU_STRATUM).figures.runs == ("5/1",)
        assert _stratum(main, UBUNTU_STRATUM).figures.spread_of(
            JobFigure(CHECK_CLI)
        ) == _spread(90, 90, 90, 1)
        assert _stratum(pull_request_figures, UBUNTU_STRATUM).figures.runs == (
            "1/1",
            "2/1",
            "3/1",
            "4/1",
        )

    def test_ubuntu_jobs_of_2_and_4_cpus_are_one_spread_of_middle_mean(
        self, pull_request_figures
    ):
        ubuntu = _stratum(pull_request_figures, UBUNTU_STRATUM)

        assert ubuntu.figures.spread_of(JobFigure(CHECK_CLI)) == _spread(
            25, 10, 40, 4
        )

    def test_each_jobs_queue_is_spread_beside_its_execution(
        self, pull_request_figures
    ):
        ubuntu = _stratum(pull_request_figures, UBUNTU_STRATUM)
        macos = _stratum(pull_request_figures, MACOS_ON_3)

        assert ubuntu.queue == (
            JobQueueSpread(CHECK_CLI, _spread(Fraction(5, 2), 1, 4, 4)),
        )
        assert macos.queue == (
            JobQueueSpread(UNIT_MACOS, _spread(25, 10, 40, 4)),
        )
        assert macos.figures.spread_of(JobFigure(UNIT_MACOS)) == _spread(
            250, 100, 400, 4
        )

    def test_a_task_with_no_finished_in_line_is_left_out_with_its_reason(
        self, pull_request_figures
    ):
        macos = _stratum(pull_request_figures, MACOS_ON_3)
        task = TaskFigure(UNIT_MACOS, UNIT, None)

        assert macos.figures.spread_of(task) == _spread(70, 60, 80, 3)
        assert macos.figures.spread_of(
            CratesFigure(UNIT_MACOS, UNIT, None)
        ) == _spread(5, 5, 5, 4)
        assert macos.figures.left_out == (
            SetLeftOut(
                run="4/1",
                figure=task,
                job=UNIT_MACOS,
                reason=LeftOutReason.VALUE_NOT_REPORTED,
                not_reported=NotReportedReason.NO_FINISHED_IN_LINE,
            ),
        )

    def test_macos_intel_jobs_are_spread_in_their_own_stratum(
        self, pull_request_figures
    ):
        intel = _stratum(pull_request_figures, INTEL_STRATUM)

        assert intel.figures.spreads == (
            (JobFigure(INTEL), _spread(60, 50, 70, 4)),
        )
        assert intel.queue == (JobQueueSpread(INTEL, _spread(1, 1, 1, 4)),)

    def test_a_stratum_holds_no_lane_or_critical_path_spread(
        self, pull_request_figures
    ):
        kinds = {
            type(figure)
            for stratum in pull_request_figures.strata
            for figure, _ in stratum.figures.spreads
        }

        assert kinds == {JobFigure, TaskFigure, CratesFigure}

    def test_each_strata_queue_covers_exactly_the_jobs_of_its_execution(
        self, pull_request_figures
    ):
        for stratum in pull_request_figures.strata:
            assert {spread.job for spread in stratum.queue} == {
                figure.job
                for figure, _ in stratum.figures.spreads
                if isinstance(figure, JobFigure)
            }

    def test_a_stratum_keeps_its_figures_by_kind_however_they_are_spelled(
        self, monkeypatch
    ):
        monkeypatch.setattr(
            JobFigure, "__str__", lambda figure: f"execution:{figure.job}"
        )

        macos = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, _the_set()), MACOS_ON_3
        )

        assert macos.figures.spread_of(JobFigure(UNIT_MACOS)) == _spread(
            250, 100, 400, 4
        )

    def test_a_stratum_leaves_out_no_lane_or_critical_path_entry(self):
        off_three_without_a_path = run(
            1,
            _job(
                UNIT_MACOS,
                os=MACOS,
                cpus=5,
                seconds=100.0,
                queue=10.0,
                lanes=[lane("test:unit:tasks", "a")],
            ),
            event=RunEvent.PULL_REQUEST,
            critical_path=PullRequestCriticalPath(
                path=NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER),
                wall_to_ci_passed_seconds=NotReported(
                    reason=NotReportedReason.TARGET_CARRIED_OVER
                ),
            ),
        )

        macos = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [off_three_without_a_path]),
            MACOS_ON_3,
        )

        assert macos.figures.left_out == (
            SetLeftOut(
                run="1/1",
                figure=JobFigure(UNIT_MACOS),
                job=UNIT_MACOS,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
        )


class TestTheQueue:
    def test_queues_are_spread_in_job_name_order(self):
        lint_first = run(
            1,
            _job("Lint", os=UBUNTU, seconds=10.0, queue=7.0, job_id=1),
            _job(CHECK_CLI, os=UBUNTU, seconds=10.0, queue=2.0, job_id=2),
            event=RunEvent.PULL_REQUEST,
        )

        ubuntu = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [lint_first]),
            UBUNTU_STRATUM,
        )

        assert ubuntu.queue == (
            JobQueueSpread(CHECK_CLI, _spread(2, 2, 2, 1)),
            JobQueueSpread("Lint", _spread(7, 7, 7, 1)),
        )

    def test_an_experiment_gate_has_no_queue(self):
        gated = run(
            1,
            _job(CHECK_CLI, os=UBUNTU, seconds=10.0, queue=2.0, job_id=1),
            _job(
                "fast-cli / candidate / gate / attempt 1",
                os=UBUNTU,
                seconds=5.0,
                queue=1.0,
                job_id=2,
            ),
            event=RunEvent.PULL_REQUEST,
        )

        ubuntu = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [gated]), UBUNTU_STRATUM
        )

        assert ubuntu.queue == (JobQueueSpread(CHECK_CLI, _spread(2, 2, 2, 1)),)

    def test_a_repetitions_queue_is_named_as_its_execution_figure(self):
        repeated = run(
            1,
            _job(
                "fast-cli / candidate / ubuntu / rep 1",
                os=UBUNTU,
                seconds=10.0,
                queue=2.0,
                job_id=1,
            ),
            _job(
                "fast-cli / candidate / ubuntu / rep 2",
                os=UBUNTU,
                seconds=30.0,
                queue=4.0,
                job_id=2,
            ),
            event=RunEvent.PULL_REQUEST,
        )

        ubuntu = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [repeated]),
            UBUNTU_STRATUM,
        )

        assert ubuntu.figures.spread_of(
            JobFigure("fast-cli / ubuntu")
        ) == _spread(20, 10, 30, 2)
        assert ubuntu.queue == (
            JobQueueSpread("fast-cli / ubuntu", _spread(3, 2, 4, 2)),
        )


class TestQueueLeftOut:
    def test_a_queue_not_reported_is_left_out_with_its_reason(self):
        carried = run(
            1,
            _job(
                CHECK_CLI,
                os=UBUNTU,
                seconds=10.0,
                queue=NotReportedReason.NO_CARRIED_OVER_ORIGIN,
            ),
            event=RunEvent.PULL_REQUEST,
        )
        timed = run(
            2,
            _job(CHECK_CLI, os=UBUNTU, seconds=10.0, queue=6.0),
            event=RunEvent.PULL_REQUEST,
            created=10,
        )

        ubuntu = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [carried, timed]),
            UBUNTU_STRATUM,
        )

        assert ubuntu.queue == (JobQueueSpread(CHECK_CLI, _spread(6, 6, 6, 1)),)
        assert ubuntu.queue_left_out == (
            SetLeftOut(
                run="1/1",
                figure=None,
                job=CHECK_CLI,
                reason=LeftOutReason.VALUE_NOT_REPORTED,
                not_reported=NotReportedReason.NO_CARRIED_OVER_ORIGIN,
            ),
        )

    def test_a_macos_job_off_3_cpus_is_left_out_of_the_queue(self):
        off = run(
            1,
            _job(UNIT_MACOS, os=MACOS, cpus=5, seconds=10.0, queue=6.0),
            event=RunEvent.PULL_REQUEST,
        )

        macos = _stratum(
            pipeline_figures(Pipeline.PULL_REQUEST, [off]), MACOS_ON_3
        )

        assert macos.queue == ()
        assert macos.queue_left_out == (
            SetLeftOut(
                run="1/1",
                figure=None,
                job=UNIT_MACOS,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            ),
        )


class TestTheCriticalPathSection:
    def test_each_runs_path_is_listed_by_job(self, pull_request_figures):
        assert pull_request_figures.critical_path.paths == tuple(
            RunPath(attempt, record.critical_path.path)
            for attempt, record in zip(
                ("1/1", "2/1", "3/1", "4/1"), _pull_request_runs(), strict=True
            )
        )
        assert all(
            isinstance(each.path, Reported)
            and each.path.value.jobs == PATH_JOBS
            for each in pull_request_figures.critical_path.paths
        )

    def test_execution_runner_queue_and_release_lock_wait_are_separate_spreads(
        self, pull_request_figures
    ):
        section = pull_request_figures.critical_path

        assert section.execution == _spread(450, 300, 600, 4)
        assert section.runner_queue == _spread(35, 20, 50, 4)
        assert section.lock_wait == _spread(5, 0, 30, 4)

    def test_a_wall_runs_to_ci_passed_and_one_not_reported_is_apart(
        self, pull_request_figures
    ):
        section = pull_request_figures.critical_path

        assert section.wall == _spread(600, 400, 800, 3)
        assert section.walls_not_reported == (
            NotReportedWall("3/1", NotReportedReason.TARGET_DID_NOT_RUN),
        )

    def test_a_main_wall_runs_to_the_published_prerelease(self):
        section = pipeline_figures(Pipeline.MAIN, _the_set()).critical_path

        assert section == CriticalPathSection(
            paths=(RunPath("5/1", _main_run().critical_path.path),),
            execution=_spread(700, 700, 700, 1),
            runner_queue=_spread(0, 0, 0, 1),
            lock_wait=_spread(0, 0, 0, 1),
            wall=_spread(900, 900, 900, 1),
            walls_not_reported=(),
        )

    def test_a_path_not_reported_is_listed_and_kept_out_of_the_spreads(self):
        unreported = run(
            1,
            event=RunEvent.PULL_REQUEST,
            critical_path=PullRequestCriticalPath(
                path=NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER),
                wall_to_ci_passed_seconds=NotReported(
                    reason=NotReportedReason.TARGET_CARRIED_OVER
                ),
            ),
        )
        reported = run(
            2,
            event=RunEvent.PULL_REQUEST,
            created=10,
            critical_path=_pull_request_path(300.0, 20.0, 5.0, 400.0),
        )

        section = pipeline_figures(
            Pipeline.PULL_REQUEST, [unreported, reported]
        ).critical_path

        assert section.paths[0] == RunPath(
            "1/1", NotReported(reason=NotReportedReason.TARGET_CARRIED_OVER)
        )
        assert section.execution == _spread(300, 300, 300, 1)
        assert section.runner_queue == _spread(20, 20, 20, 1)
        assert section.lock_wait == _spread(5, 5, 5, 1)

    def test_a_path_to_no_gate_or_prerelease_has_no_wall(self):
        gateless = run(
            1,
            event=RunEvent.PULL_REQUEST,
            critical_path=WorkflowCriticalPath(path=_path(300.0, 20.0, 0.0)),
        )

        section = pipeline_figures(
            Pipeline.PULL_REQUEST, [gateless]
        ).critical_path

        assert section.execution == _spread(300, 300, 300, 1)
        assert section.wall is None
        assert section.walls_not_reported == ()

    def test_a_path_crossing_a_macos_job_off_3_cpus_is_in_its_own_section(
        self,
    ):
        on_3_cpus, *others = _pull_request_runs()
        off_3_cpus = on_3_cpus.model_copy(
            update={
                "jobs": tuple(
                    job.model_copy(update={"cpu_count": Reported(value=5)})
                    if job.name == UNIT_MACOS
                    else job
                    for job in on_3_cpus.jobs
                )
            }
        )

        section = pipeline_figures(
            Pipeline.PULL_REQUEST, [off_3_cpus, *others]
        ).critical_path

        assert [path.run for path in section.paths] == ["2/1", "3/1", "4/1"]
        assert section.execution == _spread(500, 400, 600, 3)
        assert section.wall == _spread(700, 600, 800, 2)
        assert [
            entry.run for entry in off_three_cpu_sections([off_3_cpus])[5]
        ] == ["1/1"]

    def test_ubuntu_path_jobs_still_count_in_the_ubuntu_stratum(
        self, pull_request_figures
    ):
        assert CHECK_CLI in PATH_JOBS
        assert (
            _stratum(pull_request_figures, UBUNTU_STRATUM).figures.spread_of(
                JobFigure(CHECK_CLI)
            )
            is not None
        )


class TestTheSectionsOffThreeCpus:
    def _left_out_on_five(self) -> CiRunRecord:
        return run(
            7,
            _job(CHECK_CLI, os=UBUNTU, cpus=4, seconds=30.0, queue=3.0),
            _job(
                UNIT_MACOS,
                os=MACOS,
                cpus=5,
                seconds=250.0,
                queue=15.0,
                job_id=2,
            ),
            _job(
                "Lint (macos)",
                os=MACOS,
                cpus=3,
                seconds=40.0,
                queue=4.0,
                job_id=3,
            ),
            event=RunEvent.PULL_REQUEST,
            qualifying=False,
            critical_path=_pull_request_path(350.0, 25.0, 0.0, 450.0),
        )

    def test_a_run_left_out_on_5_cpus_lists_its_macos_jobs_and_path(self):
        left_out = self._left_out_on_five()

        sections = off_three_cpu_sections(
            [left_out, run(8, _job(UNIT_MACOS, os=MACOS, seconds=1, queue=1))]
        )

        assert list(sections) == [5]
        (entry,) = sections[5]
        assert entry == OffThreeCpuRun(
            run="7/1",
            jobs=left_out.jobs[1:],
            critical_path=left_out.critical_path,
        )

    def test_its_figures_are_each_equal_to_its_record(self):
        (entry,) = off_three_cpu_sections([self._left_out_on_five()])[5]

        unit = entry.jobs[0]
        assert unit.name == UNIT_MACOS
        assert unit.cpu_count == Reported(value=5)
        assert unit.execution_seconds == Reported(value=250.0)
        assert unit.queue_seconds == Reported(value=15.0)
        assert isinstance(entry.critical_path, PullRequestCriticalPath)
        assert entry.critical_path.path == _path(350.0, 25.0, 0.0)
        assert entry.critical_path.wall_to_ci_passed_seconds == Reported(
            value=450.0
        )

    def test_one_section_is_given_per_cpu_count_in_attempt_order(self):
        later = self._left_out_on_five().model_copy(update={"run_id": 9})
        on_four = run(
            6,
            _job(UNIT_MACOS, os=MACOS, cpus=4, seconds=1.0, queue=1.0),
            created=50,
        )

        sections = off_three_cpu_sections(
            [later, on_four, self._left_out_on_five()]
        )

        assert {
            cpus: [entry.run for entry in entries]
            for cpus, entries in sections.items()
        } == {4: ["6/1"], 5: ["7/1", "9/1"]}
        assert list(sections) == [4, 5]

    def test_a_macos_job_reporting_no_cpu_count_opens_no_section(self):
        uncounted = run(
            1,
            _job(UNIT_MACOS, os=MACOS, cpus=None, seconds=1.0, queue=1.0),
            qualifying=False,
        )

        assert off_three_cpu_sections([uncounted]) == {}

    def test_a_run_left_out_on_5_cpus_appears_in_no_3_cpu_spread(self):
        the_set = _pull_request_runs()
        left_out = self._left_out_on_five()

        figures = pipeline_figures(Pipeline.PULL_REQUEST, the_set)

        assert off_three_cpu_sections([left_out])[5][0].run == "7/1"
        assert "7/1" not in _stratum(figures, MACOS_ON_3).figures.runs
        assert _stratum(figures, MACOS_ON_3).figures.spread_of(
            JobFigure(UNIT_MACOS)
        ) == _spread(250, 100, 400, 4)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Fraction(3), "3"),
        (Fraction(1, 3), "0.333"),
        (Fraction(1, 2), "0.5"),
        (Fraction(5, 10000), "0"),
        (Fraction(15, 10000), "0.002"),
        (Fraction(2001, 1000), "2.001"),
    ],
)
def test_a_figure_is_an_integer_or_rounded_half_even_to_three_places(
    value, text
):
    assert figure_text(value) == text


class TestAMacVmJob:
    MAC_VM = "Run unit tests (Mac VM)"

    def _figures(self, *mac_vm_jobs: JobRecord) -> PipelineFigures:
        return pipeline_figures(
            Pipeline.PULL_REQUEST,
            [
                *_pull_request_runs(),
                run(
                    6,
                    _job(CHECK_CLI, os=UBUNTU, seconds=20.0, queue=2.0),
                    *mac_vm_jobs,
                    event=RunEvent.PULL_REQUEST,
                ),
            ],
        )

    @pytest.mark.parametrize("cpus", [None, 3, 4])
    def test_it_is_left_out_once_and_is_in_no_figure_or_queue(self, cpus):
        without = self._figures()
        with_it = self._figures(mac_vm_job_record(self.MAC_VM, cpus=cpus))

        assert without.mac_vm_jobs == ()
        assert with_it.mac_vm_jobs == (
            SetLeftOut(
                run="6/1",
                figure=None,
                job=self.MAC_VM,
                reason=LeftOutReason.RUNS_IN_A_MAC_VM,
            ),
        )
        assert with_it.strata == without.strata
        assert with_it.critical_path == without.critical_path

    def test_a_skipped_one_is_not_listed(self):
        skipped = mac_vm_job_record(
            self.MAC_VM, conclusion=JobConclusion.SKIPPED
        )

        assert self._figures(skipped).mac_vm_jobs == ()
