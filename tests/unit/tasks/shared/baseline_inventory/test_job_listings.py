import pytest

from tasks.shared.baseline_inventory.job_listings import (
    JobRunFigures,
    OtherRunCheck,
    PipelineJobs,
    pipeline_jobs,
    scheduled_workflow_jobs,
)
from tasks.shared.ci_timing.baseline_inventory import (
    CheckKey,
    MiseTaskCheck,
    NotRun,
    NotRunReason,
    Pipeline,
)
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RustCache,
    RustCacheRestore,
)
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    GUARD_FILE,
    OPEN_ISSUES_CONDITION,
    PUSH_ONLY,
    check_cli,
    check_sources,
    main_run,
    pull_request_run,
    skipped,
    unit_tests,
)

UBUNTU_CLI_KEY = "v0-rust-cli-Linux"
MISSED_KEY = "v0-rust-cli-Linux-new"


def _cache_log(*, restored: bool, saved: bool) -> tuple[str, ...]:
    return (
        "Cache Key:",
        f"  {MISSED_KEY if not restored else UBUNTU_CLI_KEY}",
        f'Restored from cache key "{UBUNTU_CLI_KEY}" full match: true.'
        if restored
        else "No cache found.",
        *(["... Saving cache ..."] if saved else []),
    )


@pytest.fixture(scope="module")
def jobs(tmp_path_factory) -> dict[Pipeline, PipelineJobs]:
    older_main = main_run(
        12,
        jobs=(
            check_cli(
                1,
                cpus=2,
                cli_tasks=("format:cli", "lint:cli", "lint:extra"),
                cache_log=_cache_log(restored=False, saved=True),
            ),
            unit_tests(2, "ubuntu-latest"),
        ),
    )
    pull_request_skipping_ubuntu_unit_tests = pull_request_run(
        22,
        jobs=[
            skipped(job.job_id, job.name)
            if job.name == "Run unit tests (ubuntu-latest)"
            else job
            for job in pull_request_run().jobs
        ],
    )
    main = main_run(
        jobs=(
            check_cli(1, cache_log=_cache_log(restored=True, saved=False)),
            *main_run().jobs[1:],
        )
    )
    return pipeline_jobs(
        check_sources(
            tmp_path_factory.mktemp("copies"),
            main=main,
            other_runs=(older_main, pull_request_skipping_ubuntu_unit_tests),
        )
    )


def test_a_pipeline_lists_the_jobs_its_check_source_ran(jobs):
    assert [
        listing.name for listing in jobs[Pipeline.PULL_REQUEST].listings
    ] == [
        "Check cli",
        "Run unit tests (ubuntu-latest)",
        "Run unit tests (macos-latest)",
    ]


def test_a_job_is_listed_with_its_os_and_steps(jobs):
    [listing] = [
        listing
        for listing in jobs[Pipeline.MAIN].listings
        if listing.name == "Run unit tests (macos-latest)"
    ]

    assert listing.os == Reported(value=OperatingSystem.MACOS)
    assert [
        (attribution.step.name, attribution.tasks)
        for attribution in listing.steps
    ] == [("Run unit tests", ("build:cli", "test:unit:tasks"))]


def test_a_job_two_runs_ran_has_exactly_each_runs_cpus_and_cache(jobs):
    [listing] = [
        listing
        for listing in jobs[Pipeline.MAIN].listings
        if listing.name == "Check cli"
    ]

    assert listing.runs == (
        JobRunFigures(
            run="11/1",
            cpu_count=Reported(value=4),
            rust_cache=Reported(
                value=RustCache(
                    restores=(
                        RustCacheRestore(
                            key=UBUNTU_CLI_KEY,
                            restored_from=UBUNTU_CLI_KEY,
                            full_match=True,
                        ),
                    ),
                    saved=False,
                )
            ),
        ),
        JobRunFigures(
            run="12/1",
            cpu_count=Reported(value=2),
            rust_cache=Reported(
                value=RustCache(
                    restores=(
                        RustCacheRestore(
                            key=MISSED_KEY, restored_from=None, full_match=False
                        ),
                    ),
                    saved=True,
                )
            ),
        ),
    )


def test_a_job_has_no_figures_for_a_run_that_listed_it_unrun(jobs):
    [listing] = [
        listing
        for listing in jobs[Pipeline.PULL_REQUEST].listings
        if listing.name == "Run unit tests (ubuntu-latest)"
    ]

    assert [(figures.run, figures.rust_cache) for figures in listing.runs] == [
        ("21/1", NotReported(reason=NotReportedReason.NO_CACHE_STEP)),
    ]


def test_each_job_the_check_source_did_not_run_is_listed_not_run(jobs):
    assert jobs[Pipeline.MAIN].not_run == (
        NotRun(
            pipeline=Pipeline.MAIN,
            scheduled_workflow=None,
            job="Approve release",
            step=None,
            reason=NotRunReason.AWAITED_APPROVAL,
            condition=None,
            needs=(),
        ),
        NotRun(
            pipeline=Pipeline.MAIN,
            scheduled_workflow=None,
            job="Create release",
            step=None,
            reason=NotRunReason.NOT_LISTED,
            condition=None,
            needs=(),
        ),
    )


def test_each_instance_of_a_matrix_job_not_run_is_listed(jobs):
    assert [
        (not_run.job, not_run.reason, not_run.condition)
        for not_run in jobs[Pipeline.PULL_REQUEST].not_run[:2]
    ] == [
        (
            "Check measurement harness (ubuntu-latest)",
            NotRunReason.CONDITION_NOT_MET,
            PUSH_ONLY,
        ),
        (
            "Check measurement harness (macos-latest)",
            NotRunReason.CONDITION_NOT_MET,
            PUSH_ONLY,
        ),
    ]


def test_a_check_only_another_run_ran_is_listed_with_that_run(jobs):
    assert jobs[Pipeline.MAIN].checks_from_other_runs == (
        OtherRunCheck(
            key=CheckKey(
                os=OperatingSystem.UBUNTU,
                subject=MiseTaskCheck(task="lint:extra"),
            ),
            runs=("12/1",),
            jobs=("Check cli",),
        ),
    )
    assert jobs[Pipeline.PULL_REQUEST].checks_from_other_runs == ()


class TestTheScheduledWorkflow:
    @pytest.fixture(scope="class")
    def guard(self, tmp_path_factory):
        return scheduled_workflow_jobs(
            check_sources(tmp_path_factory.mktemp("copies"))
        )

    def test_it_is_named_by_its_file(self, guard):
        assert guard.workflow == GUARD_FILE

    def test_every_job_it_ran_is_listed_with_its_os_steps_and_tasks(
        self, guard
    ):
        [listing] = guard.listings

        assert listing.name == "Guard vendored runtime pins"
        assert listing.os == Reported(value=OperatingSystem.UBUNTU)
        assert [
            (attribution.step.name, attribution.tasks)
            for attribution in listing.steps
        ] == [
            ("Set up job", ()),
            ("Guard pins", ("vendor:guard-pins",)),
            ("Open finding issues", ()),
            ("Post Guard pins", ()),
        ]

    def test_every_job_and_step_it_did_not_execute_is_listed_not_run(
        self, guard
    ):
        assert guard.not_run == (
            NotRun(
                pipeline=None,
                scheduled_workflow=GUARD_FILE,
                job="Report",
                step=None,
                reason=NotRunReason.CONDITION_NOT_MET,
                condition="failure()",
                needs=(),
            ),
            NotRun(
                pipeline=None,
                scheduled_workflow=GUARD_FILE,
                job="Guard vendored runtime pins",
                step="Open finding issues",
                reason=NotRunReason.CONDITION_NOT_MET,
                condition=OPEN_ISSUES_CONDITION,
                needs=(),
            ),
        )
