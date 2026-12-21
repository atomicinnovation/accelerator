from tasks.shared.ci_timing.qualification import qualify, required_jobs
from tasks.shared.ci_timing.record import (
    JobConclusion,
    JobRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Qualification,
    Reading,
    Reported,
)
from tasks.shared.ci_timing.workflow import Workflow

NOT_RUN = NotReported(reason=NotReportedReason.JOB_DID_NOT_RUN)
NO_CPU_COUNT = NotReported(reason=NotReportedReason.NO_CPU_COUNT_LINE)
UBUNTU_CPUS = Reported(value=4)
THREE_CPUS = Reported(value=3)
UNIT = "Run unit tests (ubuntu-latest)"
INTEGRATION_MACOS = "Run integration tests (macos-latest)"
E2E_MACOS = "Run E2E tests (macos-latest)"
REQUIRED = frozenset({UNIT, INTEGRATION_MACOS, E2E_MACOS})


def _job(
    name: str,
    *,
    os: OperatingSystem = OperatingSystem.UBUNTU,
    cpus: Reading[int] = UBUNTU_CPUS,
    conclusion: JobConclusion = JobConclusion.SUCCESS,
    ran: bool = True,
) -> JobRecord:
    measured: Reading[float] = Reported(value=60.0) if ran else NOT_RUN
    return JobRecord(
        job_id=1,
        name=name,
        os=Reported(value=os),
        runner_labels=(),
        cpu_count=cpus if ran else NOT_RUN,
        queue_seconds=measured,
        queue_split=None,
        execution_seconds=measured,
        conclusion=Reported(value=conclusion),
        steps=(),
        tasks=Reported(value=()) if ran else NOT_RUN,
        lanes=Reported(value=()) if ran else NOT_RUN,
        rust_cache=NotReported(reason=NotReportedReason.NO_CACHE_STEP),
        failure=None,
    )


def _macos(name: str, cpus: Reading[int] = THREE_CPUS, **fields):
    return _job(name, os=OperatingSystem.MACOS, cpus=cpus, **fields)


def _green_run() -> list[JobRecord]:
    return [_job(UNIT), _macos(INTEGRATION_MACOS), _macos(E2E_MACOS)]


def _reason(kind: NonQualifyingKind, job: str | None) -> NonQualifyingReason:
    return NonQualifyingReason(kind=kind, job=job)


def _reasons(qualification: Qualification) -> tuple[NonQualifyingReason, ...]:
    assert not qualification.qualifying
    return qualification.reasons


def test_a_green_complete_run_on_three_cpus_qualifies():
    assert qualify(
        Reported(value=JobConclusion.SUCCESS), _green_run(), REQUIRED
    ) == (Qualification(qualifying=True, reasons=()))


def test_a_macos_job_on_five_cpus_does_not_qualify():
    jobs = [
        _job(UNIT),
        _macos(INTEGRATION_MACOS, Reported(value=5)),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED)
    ) == (
        _reason(NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS, INTEGRATION_MACOS),
    )


def test_a_macos_job_with_no_cpu_count_does_not_qualify():
    jobs = [
        _job(UNIT),
        _macos(INTEGRATION_MACOS, NO_CPU_COUNT),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED)
    ) == (
        _reason(
            NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED, INTEGRATION_MACOS
        ),
    )


def test_a_red_result_does_not_qualify():
    assert _reasons(
        qualify(Reported(value=JobConclusion.FAILURE), _green_run(), REQUIRED)
    ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


def test_a_cancelled_required_job_did_not_complete():
    jobs = [
        _job(UNIT, conclusion=JobConclusion.CANCELLED),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED)
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, UNIT),)


def test_a_skipped_required_job_did_not_complete():
    jobs = [
        _job(UNIT),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS, conclusion=JobConclusion.SKIPPED, ran=False),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED)
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, E2E_MACOS),)


def test_a_failed_required_job_completed():
    jobs = [
        _job(UNIT, conclusion=JobConclusion.FAILURE),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.FAILURE), jobs, REQUIRED)
    ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


def test_a_required_job_missing_from_the_run_did_not_complete():
    jobs = [_job(UNIT), _macos(INTEGRATION_MACOS)]

    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED)
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, E2E_MACOS),)


def test_a_run_missing_every_required_job_names_each_one():
    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), [], REQUIRED)
    ) == tuple(
        _reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, job)
        for job in sorted(REQUIRED)
    )


def test_every_reason_is_listed_at_once():
    jobs = [
        _job(UNIT, conclusion=JobConclusion.CANCELLED),
        _macos(INTEGRATION_MACOS, Reported(value=5)),
        _macos(E2E_MACOS, NO_CPU_COUNT),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.FAILURE), jobs, REQUIRED)
    ) == (
        _reason(NonQualifyingKind.RED_RESULT, None),
        _reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, UNIT),
        _reason(NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS, INTEGRATION_MACOS),
        _reason(NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED, E2E_MACOS),
    )


def test_a_failing_job_that_is_not_required_gives_only_the_red_result():
    jobs = [
        *_green_run(),
        _job("Create prerelease", conclusion=JobConclusion.FAILURE),
    ]

    assert _reasons(
        qualify(Reported(value=JobConclusion.FAILURE), jobs, REQUIRED)
    ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


def test_macos_jobs_that_did_not_run_and_intel_jobs_have_no_cpu_rule():
    jobs = [
        *_green_run(),
        _macos(
            "Create prerelease", conclusion=JobConclusion.SKIPPED, ran=False
        ),
        _job(
            "Smoke the runtime (macos-15-intel)",
            os=OperatingSystem.MACOS_INTEL,
            cpus=Reported(value=4),
        ),
    ]

    assert qualify(
        Reported(value=JobConclusion.SUCCESS), jobs, REQUIRED
    ).qualifying


def test_a_run_awaiting_approval_does_not_qualify_naming_that():
    awaiting = NotReported(reason=NotReportedReason.AWAITING_APPROVAL)

    assert _reasons(qualify(awaiting, _green_run(), REQUIRED)) == (
        _reason(NonQualifyingKind.AWAITING_APPROVAL, None),
    )


def test_a_workflow_without_a_required_checks_gate_does_not_qualify():
    assert _reasons(
        qualify(Reported(value=JobConclusion.SUCCESS), _green_run(), None)
    ) == (_reason(NonQualifyingKind.NO_REQUIRED_CHECKS_GATE, None),)


class TestRequiredJobs:
    WORKFLOW = Workflow.parse("""\
on: pull_request
jobs:
  test-unit:
    name: Run unit tests (${{ matrix.os }})
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
  check-cli:
    name: Check cli
  smoke:
    name: Smoke
  ci-passed:
    name: CI passed
    needs: [test-unit, check-cli]
""")

    def test_the_gates_needs_are_required_in_every_matrix_instance(self):
        assert required_jobs(
            self.WORKFLOW,
            [
                "Run unit tests (ubuntu-latest)",
                "Run unit tests (macos-latest)",
                "Check cli",
                "Smoke",
                "CI passed",
            ],
        ) == frozenset(
            {
                "Run unit tests (ubuntu-latest)",
                "Run unit tests (macos-latest)",
                "Check cli",
            }
        )

    def test_a_needed_job_absent_from_the_run_is_still_required(self):
        assert required_jobs(
            self.WORKFLOW,
            [
                "Run unit tests (ubuntu-latest)",
                "Run unit tests (macos-latest)",
                "CI passed",
            ],
        ) == frozenset(
            {
                "Run unit tests (ubuntu-latest)",
                "Run unit tests (macos-latest)",
                "Check cli",
            }
        )

    def test_a_needed_matrix_job_absent_from_the_run_requires_each_instance(
        self,
    ):
        assert required_jobs(self.WORKFLOW, ["Check cli"]) == frozenset(
            {
                "Run unit tests (ubuntu-latest)",
                "Run unit tests (macos-latest)",
                "Check cli",
            }
        )

    def test_a_workflow_without_the_gate_requires_nothing_it_can_name(self):
        workflow = Workflow.parse(
            "on: workflow_dispatch\njobs:\n  build: {runs-on: ubuntu-latest}\n"
        )

        assert required_jobs(workflow, ["build"]) is None
