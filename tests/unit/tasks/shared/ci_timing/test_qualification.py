import pytest

from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.qualification import (
    MergeTarget,
    WholeRun,
    judgement_of,
    macos_cpu_reason,
    qualify,
    required_jobs,
)
from tasks.shared.ci_timing.reading import read_run
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    JobRecord,
    NonQualifyingKind,
    NonQualifyingReason,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
    Qualification,
    Reading,
    Reported,
    RunEvent,
)
from tasks.shared.ci_timing.run_copy import RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    HEAD_SHA,
    REPOSITORY,
    RUN_ID,
    SIGNATURES,
    FixtureRun,
    api_job,
    checkout_log,
    mac_vm_job_record,
)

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
        runner_speed=NotReported(reason=NotReportedReason.NO_RUNNER_SPEED_LINE)
        if ran
        else NOT_RUN,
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
        _green_run(),
        REQUIRED,
        judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
    ) == (Qualification(qualifying=True, reasons=()))


def test_a_macos_job_on_five_cpus_does_not_qualify():
    jobs = [
        _job(UNIT),
        _macos(INTEGRATION_MACOS, Reported(value=5)),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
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
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
    ) == (
        _reason(
            NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED, INTEGRATION_MACOS
        ),
    )


def test_a_red_result_does_not_qualify():
    assert _reasons(
        qualify(
            _green_run(),
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.FAILURE)),
        )
    ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


def test_a_cancelled_required_job_did_not_complete():
    jobs = [
        _job(UNIT, conclusion=JobConclusion.CANCELLED),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, UNIT),)


def test_a_skipped_required_job_did_not_complete():
    jobs = [
        _job(UNIT),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS, conclusion=JobConclusion.SKIPPED, ran=False),
    ]

    assert _reasons(
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, E2E_MACOS),)


def test_a_failed_required_job_completed():
    jobs = [
        _job(UNIT, conclusion=JobConclusion.FAILURE),
        _macos(INTEGRATION_MACOS),
        _macos(E2E_MACOS),
    ]

    assert _reasons(
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.FAILURE)),
        )
    ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


def test_a_required_job_missing_from_the_run_did_not_complete():
    jobs = [_job(UNIT), _macos(INTEGRATION_MACOS)]

    assert _reasons(
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
    ) == (_reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, E2E_MACOS),)


def test_a_run_missing_every_required_job_names_each_one():
    assert _reasons(
        qualify(
            [],
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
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
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.FAILURE)),
        )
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
        qualify(
            jobs,
            REQUIRED,
            judgement=WholeRun(Reported(value=JobConclusion.FAILURE)),
        )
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
        jobs,
        REQUIRED,
        judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
    ).qualifying


def test_a_run_awaiting_approval_does_not_qualify_naming_that():
    awaiting = NotReported(reason=NotReportedReason.AWAITING_APPROVAL)

    assert _reasons(
        qualify(_green_run(), REQUIRED, judgement=WholeRun(awaiting))
    ) == (_reason(NonQualifyingKind.AWAITING_APPROVAL, None),)


def test_a_workflow_without_a_required_checks_gate_does_not_qualify():
    assert _reasons(
        qualify(
            _green_run(),
            None,
            judgement=WholeRun(Reported(value=JobConclusion.SUCCESS)),
        )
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


AWAITING_APPROVAL = NotReported(reason=NotReportedReason.AWAITING_APPROVAL)


def _awaiting_approval(name: str) -> JobRecord:
    return _job(name, ran=False).model_copy(
        update={"conclusion": AWAITING_APPROVAL}
    )


def _with_conclusion(
    job: JobRecord, conclusion: Reading[JobConclusion]
) -> JobRecord:
    return job.model_copy(update={"conclusion": conclusion})


class TestAMainRun:
    WORKFLOW_TEXT = """\
on:
  pull_request:
  push:
    branches: [main]
jobs:
  check:
    name: Check
    runs-on: ubuntu-latest
  test-integration:
    name: Run integration tests (${{ matrix.os }})
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
  assemble-runtime:
    name: Assemble vendored runtime
    runs-on: ubuntu-latest
  smoke-runtime:
    name: Smoke vendored runtime
    runs-on: macos-latest
    needs: assemble-runtime
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: [check, test-integration, assemble-runtime, smoke-runtime]
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: [check, test-integration]
  check-measure-harness:
    name: Check measurement harness (${{ matrix.os }})
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
  approve-release:
    name: Approve release
    runs-on: ubuntu-latest
    needs: prerelease
  release:
    name: Create release
    runs-on: macos-latest
    needs: approve-release
  build-docs:
    name: Build documentation site
    runs-on: ubuntu-latest
    needs: release
  deploy-docs:
    name: Deploy documentation site
    runs-on: ubuntu-latest
    needs: build-docs
"""
    WORKFLOW = Workflow.parse(WORKFLOW_TEXT)
    NEEDED_THROUGH_ANOTHER = Workflow.parse("""\
on: push
jobs:
  b:
    name: B
    runs-on: ubuntu-latest
  a:
    name: A
    runs-on: ubuntu-latest
    needs: b
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: a
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: a
""")
    NEEDED_ONLY_BY_THE_GATE = Workflow.parse("""\
on: push
jobs:
  check:
    name: Check
    runs-on: ubuntu-latest
  lint-workflows:
    name: Lint workflows
    runs-on: ubuntu-latest
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: check
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: [check, lint-workflows]
""")
    CHECK = "Check"
    INTEGRATION_UBUNTU = "Run integration tests (ubuntu-latest)"
    INTEGRATION_MACOS = "Run integration tests (macos-latest)"
    ASSEMBLE = "Assemble vendored runtime"
    SMOKE = "Smoke vendored runtime"
    PRERELEASE = "Create prerelease"
    HARNESS_UBUNTU = "Check measurement harness (ubuntu-latest)"
    HARNESS_MACOS = "Check measurement harness (macos-latest)"
    APPROVE = "Approve release"
    RELEASE = "Create release"
    BUILD_DOCS = "Build documentation site"
    DEPLOY_DOCS = "Deploy documentation site"
    GATE = "CI passed"
    JUDGED = frozenset(
        {
            CHECK,
            INTEGRATION_UBUNTU,
            INTEGRATION_MACOS,
            ASSEMBLE,
            SMOKE,
            PRERELEASE,
        }
    )

    @classmethod
    def _awaiting_its_approval(cls) -> list[JobRecord]:
        return [
            _job(cls.CHECK),
            _job(cls.INTEGRATION_UBUNTU),
            _macos(cls.INTEGRATION_MACOS),
            _job(cls.ASSEMBLE),
            _macos(cls.SMOKE),
            _macos(cls.PRERELEASE),
            _job(cls.GATE),
            _job(cls.HARNESS_UBUNTU),
            _macos(cls.HARNESS_MACOS),
            _awaiting_approval(cls.APPROVE),
        ]

    @classmethod
    def _replacing(cls, name: str, replacement: JobRecord | None):
        return [
            replacement if job.name == name else job
            for job in cls._awaiting_its_approval()
            if job.name != name or replacement is not None
        ]

    @staticmethod
    def _qualify(
        jobs: list[JobRecord],
        conclusion: Reading[JobConclusion] = AWAITING_APPROVAL,
        workflow: Workflow = WORKFLOW,
    ) -> Qualification:
        listed = [job.name for job in jobs]
        return qualify(
            jobs,
            required_jobs(workflow, listed),
            judgement=judgement_of(workflow, RunEvent.PUSH, conclusion, listed),
        )

    def test_a_main_run_judges_the_prerelease_and_every_job_it_needs(self):
        assert judgement_of(
            self.WORKFLOW,
            RunEvent.PUSH,
            AWAITING_APPROVAL,
            [job.name for job in self._awaiting_its_approval()],
        ) == MergeTarget(self.JUDGED)

    def test_the_main_workflow_judges_its_prerelease_but_not_its_release(
        self,
    ):
        workflow = Workflow.parse(
            (REPO_ROOT / ".github/workflows/main.yml").read_text()
        )

        merge_target = judgement_of(
            workflow, RunEvent.PUSH, AWAITING_APPROVAL, []
        )

        assert isinstance(merge_target, MergeTarget)
        assert self.PRERELEASE in merge_target.judged_names
        assert self.APPROVE not in merge_target.judged_names
        assert self.GATE not in merge_target.judged_names

    def test_the_main_workflow_gate_needs_only_jobs_the_prerelease_needs(
        self,
    ):
        workflow = Workflow.parse(
            (REPO_ROOT / ".github/workflows/main.yml").read_text()
        )
        gate = workflow.required_checks_gate()
        prerelease = workflow.prerelease()
        assert gate is not None
        assert prerelease is not None

        beside_the_merge_target = set(gate.needs) - workflow.needs_closure(
            prerelease
        )

        assert not beside_the_merge_target, (
            f"ci-passed needs {sorted(beside_the_merge_target)}, which the "
            "prerelease does not need. A main run is judged on every job "
            "either needs, so such a check decides whether a main run "
            "qualifies without being part of its merge target, and if it "
            "does not run green on main (a pull-request-only check, say) no "
            "main run qualifies. Add it to the prerelease's needs as well."
        )

    def test_a_job_needed_only_through_another_need_is_judged(self):
        assert judgement_of(
            self.NEEDED_THROUGH_ANOTHER,
            RunEvent.PUSH,
            AWAITING_APPROVAL,
            ["B", "A", "Create prerelease", "CI passed"],
        ) == MergeTarget(frozenset({"B", "A", "Create prerelease"}))

    def test_a_judged_job_missing_from_the_listing_is_judged_by_instance_name(
        self,
    ):
        listed = [
            job.name
            for job in self._awaiting_its_approval()
            if job.name not in {self.INTEGRATION_UBUNTU, self.INTEGRATION_MACOS}
        ]

        merge_target = judgement_of(
            self.WORKFLOW, RunEvent.PUSH, AWAITING_APPROVAL, listed
        )

        assert merge_target == MergeTarget(self.JUDGED)

    def test_a_pull_request_run_is_judged_as_a_whole(self):
        assert judgement_of(
            self.WORKFLOW,
            RunEvent.PULL_REQUEST,
            AWAITING_APPROVAL,
            [job.name for job in self._awaiting_its_approval()],
        ) == WholeRun(AWAITING_APPROVAL)

    def test_a_push_run_of_a_workflow_with_no_prerelease_is_judged_whole(
        self,
    ):
        assert judgement_of(
            TestRequiredJobs.WORKFLOW,
            RunEvent.PUSH,
            AWAITING_APPROVAL,
            ["Check cli"],
        ) == WholeRun(AWAITING_APPROVAL)

    def test_a_main_run_awaiting_approval_with_a_green_merge_target_qualifies(
        self,
    ):
        assert self._qualify(self._awaiting_its_approval()) == Qualification(
            qualifying=True, reasons=()
        )

    @pytest.mark.parametrize(
        "prerelease",
        [
            _macos(PRERELEASE, conclusion=JobConclusion.FAILURE),
            _macos(PRERELEASE, conclusion=JobConclusion.SKIPPED, ran=False),
            None,
        ],
        ids=["failed", "skipped", "missing"],
    )
    def test_a_red_skipped_or_missing_prerelease_gives_only_the_red_result(
        self, prerelease
    ):
        jobs = self._replacing(self.PRERELEASE, prerelease)

        assert _reasons(self._qualify(jobs)) == (
            _reason(NonQualifyingKind.RED_RESULT, None),
        )

    @pytest.mark.parametrize(
        "smoke",
        [
            _macos(SMOKE, conclusion=JobConclusion.FAILURE),
            _macos(SMOKE, conclusion=JobConclusion.CANCELLED),
            _macos(SMOKE, conclusion=JobConclusion.SKIPPED, ran=False),
            None,
        ],
        ids=["failed", "cancelled", "skipped", "missing"],
    )
    def test_a_judged_need_that_is_not_green_gives_the_red_result(self, smoke):
        jobs = self._replacing(self.SMOKE, smoke)

        assert _reasons(self._qualify(jobs)) == (
            _reason(NonQualifyingKind.RED_RESULT, None),
        )

    def test_a_failed_job_judged_only_through_another_need_gives_a_red_result(
        self,
    ):
        jobs = [
            _job("B", conclusion=JobConclusion.FAILURE),
            _job("A"),
            _macos(self.PRERELEASE),
            _job(self.GATE),
        ]

        assert _reasons(
            self._qualify(jobs, workflow=self.NEEDED_THROUGH_ANOTHER)
        ) == (_reason(NonQualifyingKind.RED_RESULT, None),)

    def test_a_failed_job_only_the_gate_needs_gives_a_red_result(self):
        jobs = [
            _job(self.CHECK),
            _job("Lint workflows", conclusion=JobConclusion.FAILURE),
            _macos(self.PRERELEASE),
            _job(self.GATE, conclusion=JobConclusion.FAILURE),
        ]

        assert _reasons(
            self._qualify(jobs, workflow=self.NEEDED_ONLY_BY_THE_GATE)
        ) == (_reason(NonQualifyingKind.RED_RESULT, None),)

    @pytest.mark.parametrize(
        ("name", "replacement", "conclusion"),
        [
            (
                APPROVE,
                _job(APPROVE, conclusion=JobConclusion.FAILURE),
                Reported(value=JobConclusion.FAILURE),
            ),
            (APPROVE, _awaiting_approval(APPROVE), AWAITING_APPROVAL),
            (
                RELEASE,
                _macos(RELEASE, conclusion=JobConclusion.FAILURE),
                Reported(value=JobConclusion.FAILURE),
            ),
            (
                BUILD_DOCS,
                _job(BUILD_DOCS, conclusion=JobConclusion.TIMED_OUT),
                Reported(value=JobConclusion.FAILURE),
            ),
            (
                DEPLOY_DOCS,
                _job(DEPLOY_DOCS, conclusion=JobConclusion.CANCELLED),
                Reported(value=JobConclusion.CANCELLED),
            ),
            (
                GATE,
                _job(GATE, conclusion=JobConclusion.FAILURE),
                Reported(value=JobConclusion.FAILURE),
            ),
            (
                HARNESS_MACOS,
                _macos(HARNESS_MACOS, Reported(value=5)),
                AWAITING_APPROVAL,
            ),
            (
                HARNESS_MACOS,
                _macos(HARNESS_MACOS, NO_CPU_COUNT),
                AWAITING_APPROVAL,
            ),
        ],
        ids=[
            "approval failed",
            "approval awaiting",
            "release failed",
            "build docs timed out",
            "deploy docs cancelled",
            "gate failed",
            "harness on five cpus",
            "harness with no cpu count",
        ],
    )
    def test_an_unjudged_job_gives_no_reason_whatever_its_outcome(
        self, name, replacement, conclusion
    ):
        jobs = [
            job for job in self._awaiting_its_approval() if job.name != name
        ] + [replacement]

        assert self._qualify(jobs, conclusion) == Qualification(
            qualifying=True, reasons=()
        )

    @pytest.mark.parametrize(
        ("cpus", "kind"),
        [
            (Reported(value=5), NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS),
            (NO_CPU_COUNT, NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED),
        ],
        ids=["five cpus", "no count"],
    )
    def test_a_judged_macos_job_off_three_cpus_gives_its_cpu_reason(
        self, cpus, kind
    ):
        jobs = self._replacing(self.PRERELEASE, _macos(self.PRERELEASE, cpus))

        assert _reasons(self._qualify(jobs)) == (
            _reason(kind, self.PRERELEASE),
        )

    @pytest.mark.parametrize(
        ("name", "replacement"),
        [
            (
                INTEGRATION_UBUNTU,
                _job(INTEGRATION_UBUNTU, conclusion=JobConclusion.CANCELLED),
            ),
            (CHECK, None),
        ],
        ids=["integration leg cancelled", "check missing"],
    )
    def test_an_incomplete_required_linux_job_gives_red_then_required_reason(
        self, name, replacement
    ):
        jobs = self._replacing(name, replacement)

        assert _reasons(self._qualify(jobs)) == (
            _reason(NonQualifyingKind.RED_RESULT, None),
            _reason(NonQualifyingKind.REQUIRED_JOB_DID_NOT_COMPLETE, name),
        )

    def test_a_main_run_with_no_gate_gives_only_the_gate_reason(self):
        workflow = Workflow.parse(
            self.WORKFLOW_TEXT.replace("name: CI passed", "name: Gate")
        )
        jobs = self._replacing(self.GATE, _job("Gate"))

        assert _reasons(self._qualify(jobs, workflow=workflow)) == (
            _reason(NonQualifyingKind.NO_REQUIRED_CHECKS_GATE, None),
        )

    def test_a_push_run_with_no_prerelease_that_is_not_green_gives_red_result(
        self,
    ):
        jobs = [
            _job("Run unit tests (ubuntu-latest)"),
            _macos("Run unit tests (macos-latest)"),
            _job("Check cli"),
            _job("Smoke", conclusion=JobConclusion.FAILURE),
            _job("CI passed"),
        ]

        assert _reasons(
            self._qualify(
                jobs,
                Reported(value=JobConclusion.FAILURE),
                TestRequiredJobs.WORKFLOW,
            )
        ) == (_reason(NonQualifyingKind.RED_RESULT, None),)


class TestAMainRunWhoseProbeDidNotMeasure:
    WORKFLOW = b"""\
on: push
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - run: mise run host:runner-speed
  ci-passed:
    name: CI passed
    runs-on: ubuntu-latest
    needs: check-cli
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: check-cli
    steps:
      - run: mise run host:runner-speed
"""
    NOT_MEASURED = (
        "2026-12-16T17:16:00.0000000Z logical CPUs (psutil): {cpus}\n"
        "2026-12-16T17:16:01.0000000Z \x1b[36m\x1b[2m[host:runner-speed]"
        "\x1b[0m runner speed: not measured (timed out after 60 s)\n"
    )

    @pytest.fixture
    def record(self, tmp_path) -> CiRunRecord:
        run = FixtureRun(
            event="push",
            pages=(
                (
                    api_job(1, "Check cli"),
                    api_job(2, "CI passed"),
                    api_job(3, "Create prerelease", labels=("macos-latest",)),
                ),
            ),
            archives={
                1: {
                    "0_Check cli.txt": self.NOT_MEASURED.format(cpus=4),
                    "1_CI passed.txt": checkout_log(),
                    "2_Create prerelease.txt": self.NOT_MEASURED.format(cpus=3),
                }
            },
            workflows={HEAD_SHA: self.WORKFLOW},
        )
        address = RunAddress(REPOSITORY, RUN_ID, 1)
        source = CopySource(tmp_path, writable=True)
        fetch_run_copy(
            address, run.transport(), source.attempt_directory(RUN_ID, 1)
        )
        return read_run(RunCopy.open(address, source), SIGNATURES)

    def test_the_run_qualifies(self, record):
        assert record.qualification == Qualification(
            qualifying=True, reasons=()
        )

    def test_the_probed_jobs_speed_is_not_reported_saying_why(self, record):
        speeds = {job.name: job.runner_speed for job in record.jobs}

        assert (
            speeds["Check cli"]
            == speeds["Create prerelease"]
            == ProbeDidNotMeasure(why="timed out after 60 s")
        )


class TestTheMacosCpuReason:
    @pytest.mark.parametrize(
        ("job", "reason"),
        [
            (_macos(E2E_MACOS), None),
            (
                _macos(E2E_MACOS, Reported(value=5)),
                _reason(NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS, E2E_MACOS),
            ),
            (
                _macos(E2E_MACOS, NO_CPU_COUNT),
                _reason(
                    NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED, E2E_MACOS
                ),
            ),
            (_macos(E2E_MACOS, Reported(value=5), ran=False), None),
            (
                _job(
                    "Smoke (macos-15-intel)",
                    os=OperatingSystem.MACOS_INTEL,
                    cpus=Reported(value=4),
                ),
                None,
            ),
            (_job(UNIT), None),
        ],
        ids=[
            "three cpus",
            "five cpus",
            "no count",
            "did not run",
            "intel",
            "ubuntu",
        ],
    )
    def test_it_judges_any_job_it_is_given(self, job, reason):
        assert macos_cpu_reason(job) == reason


class TestARunWithAMacVmJob:
    MAC_VM = "Run unit tests (Mac VM)"
    GREEN = WholeRun(Reported(value=JobConclusion.SUCCESS))

    @pytest.mark.parametrize(
        "judgement", [GREEN, MergeTarget(frozenset({UNIT}))]
    )
    def test_it_does_not_qualify_naming_the_job(self, judgement):
        jobs = [*_green_run(), mac_vm_job_record(self.MAC_VM)]

        assert _reasons(qualify(jobs, REQUIRED, judgement=judgement)) == (
            _reason(NonQualifyingKind.JOB_RAN_IN_A_MAC_VM, self.MAC_VM),
        )

    @pytest.mark.parametrize("cpus", [None, 3, 4])
    def test_the_label_decides_whatever_the_cpu_count(self, cpus):
        jobs = [*_green_run(), mac_vm_job_record(self.MAC_VM, cpus=cpus)]

        assert _reasons(qualify(jobs, REQUIRED, judgement=self.GREEN)) == (
            _reason(NonQualifyingKind.JOB_RAN_IN_A_MAC_VM, self.MAC_VM),
        )

    def test_a_skipped_one_does_not_count(self):
        skipped = mac_vm_job_record(
            self.MAC_VM, conclusion=JobConclusion.SKIPPED
        )

        assert qualify(
            [*_green_run(), skipped], REQUIRED, judgement=self.GREEN
        ).qualifying

    def test_a_job_only_named_like_one_does_not_count(self):
        assert qualify(
            [*_green_run(), _macos(self.MAC_VM)],
            REQUIRED,
            judgement=self.GREEN,
        ).qualifying
