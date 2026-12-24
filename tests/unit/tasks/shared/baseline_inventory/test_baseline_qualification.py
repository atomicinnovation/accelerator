import json

import pytest

from tasks.shared.baseline_inventory.baseline_qualification import (
    MACOS_CPU_KINDS,
    MacosJobOffThreeCpus,
    baseline_qualification,
    refuse_qualifying_runs_left_out,
    refuse_unqualified_runs_in_the_set,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    QualifyingRunLeftOutError,
    UnqualifiedRunInSetError,
)
from tasks.shared.ci_timing.qualification import macos_cpu_reason
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    NonQualifyingKind,
    NonQualifyingReason,
    OperatingSystem,
    Qualification,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD_RUN,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.set_records import (
    copied_runs_of,
    run,
)
from tests.unit.tasks.shared.ci_timing.doubles import job_record

UNJUDGED_HARNESS = "Check measurement harness (macos-latest)"
PRERELEASE = "Create prerelease"
RED = NonQualifyingReason(kind=NonQualifyingKind.RED_RESULT, job=None)


def _macos(name: str, cpus: int | None = 3, **fields):
    return job_record(name, os=OperatingSystem.MACOS, cpus=cpus, **fields)


def _record(*jobs, run_id: int = 101, reasons=(), attempt: int = 1):
    return run(run_id, *jobs, attempt=attempt).model_copy(
        update={
            "qualification": Qualification(
                qualifying=not reasons, reasons=tuple(reasons)
            )
        }
    )


def _off_three(job: str) -> NonQualifyingReason:
    return NonQualifyingReason(
        kind=NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS, job=job
    )


def _without_count(job: str) -> NonQualifyingReason:
    return NonQualifyingReason(
        kind=NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED, job=job
    )


class TestBaselineQualification:
    def test_a_run_on_three_cpus_throughout_qualifies(self):
        qualification = baseline_qualification(
            _record(_macos(PRERELEASE), _macos(UNJUDGED_HARNESS))
        )

        assert qualification.qualifies

    @pytest.mark.parametrize("cpus", [2, 4, 5])
    def test_an_unjudged_macos_job_off_three_cpus_stops_it_qualifying(
        self, cpus
    ):
        qualification = baseline_qualification(
            _record(_macos(PRERELEASE), _macos(UNJUDGED_HARNESS, cpus))
        )

        assert not qualification.qualifies
        assert qualification.macos_jobs_off_three_cpus == (
            MacosJobOffThreeCpus(job=UNJUDGED_HARNESS, cpu_count=cpus),
        )

    def test_a_macos_job_with_no_cpu_count_stops_it_qualifying(self):
        qualification = baseline_qualification(
            _record(_macos(UNJUDGED_HARNESS, None))
        )

        assert not qualification.qualifies
        assert qualification.macos_jobs_without_cpu_count == (UNJUDGED_HARNESS,)

    def test_an_intel_job_on_four_cpus_leaves_it_qualifying(self):
        intel = job_record(
            "Smoke runtime (macos-15-intel)",
            os=OperatingSystem.MACOS_INTEL,
            cpus=4,
        )

        assert baseline_qualification(_record(intel)).qualifies

    def test_a_macos_job_that_did_not_run_is_passed_over(self):
        skipped = _macos(UNJUDGED_HARNESS, conclusion=JobConclusion.SKIPPED)

        assert baseline_qualification(_record(skipped)).qualifies

    def test_a_run_the_tool_refuses_for_another_reason_keeps_it(self):
        qualification = baseline_qualification(_record(reasons=(RED,)))

        assert not qualification.qualifies
        assert qualification.tool_reasons == (RED,)

    def test_a_judged_macos_job_off_three_cpus_is_held_once(self):
        qualification = baseline_qualification(
            _record(_macos(PRERELEASE, 5), reasons=(_off_three(PRERELEASE),))
        )

        assert qualification.tool_reasons == ()
        assert qualification.macos_jobs_off_three_cpus == (
            MacosJobOffThreeCpus(job=PRERELEASE, cpu_count=5),
        )

    def test_a_judged_macos_job_with_no_cpu_count_is_held_once(self):
        qualification = baseline_qualification(
            _record(
                _macos(PRERELEASE, None),
                reasons=(_without_count(PRERELEASE),),
            )
        )

        assert qualification.tool_reasons == ()
        assert qualification.macos_jobs_without_cpu_count == (PRERELEASE,)


@pytest.mark.parametrize("cpus", [2, 4, 5, None], ids=str)
def test_the_macos_cpu_kinds_are_every_kind_the_cpu_rule_gives(cpus):
    reason = macos_cpu_reason(_macos(PRERELEASE, cpus))

    assert reason is not None
    assert reason.kind in MACOS_CPU_KINDS


def test_the_macos_cpu_kinds_are_exactly_the_two_cpu_kinds():
    assert {
        NonQualifyingKind.MACOS_JOB_OFF_THREE_CPUS,
        NonQualifyingKind.MACOS_CPU_COUNT_NOT_REPORTED,
    } == MACOS_CPU_KINDS


def _choices(**overrides) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(choices_document(**overrides))
    )


def _runs(*records: CiRunRecord):
    defaults = {
        MAIN_RUN: _record(_macos(PRERELEASE)),
        PULL_REQUEST_RUN: _record(run_id=102, attempt=2),
        LEFT_OUT_MACOS_5_CPUS: _record(_macos(PRERELEASE, 5), run_id=103),
        LEFT_OUT_RED: _record(run_id=104, reasons=(RED,)),
        RUNTIME_PIN_GUARD_RUN: _record(run_id=105),
    }
    for record in records:
        defaults[f"{record.run_id}/{record.attempt}"] = record
    return copied_runs_of(defaults)


def _refuse_unqualified(choices, copied_runs) -> None:
    refuse_unqualified_runs_in_the_set(choices, None, copied_runs, None)


def _refuse_qualifying_left_out(choices, copied_runs) -> None:
    refuse_qualifying_runs_left_out(choices, None, copied_runs, None)


class TestUnqualifiedRunsInTheSet:
    def test_a_set_of_qualifying_runs_passes(self):
        _refuse_unqualified(_choices(), _runs())

    def test_a_set_run_the_tool_refuses_is_refused_naming_its_reason(self):
        with pytest.raises(UnqualifiedRunInSetError) as refusal:
            _refuse_unqualified(
                _choices(),
                _runs(_record(run_id=102, attempt=2, reasons=(RED,))),
            )

        message = str(refusal.value)
        assert f"run {PULL_REQUEST_RUN}" in message
        assert RED.kind in message

    def test_a_set_run_with_an_unjudged_macos_job_off_three_cpus_is_refused(
        self,
    ):
        with pytest.raises(UnqualifiedRunInSetError) as refusal:
            _refuse_unqualified(
                _choices(),
                _runs(_record(_macos(UNJUDGED_HARNESS, 5))),
            )

        message = str(refusal.value)
        assert f"run {MAIN_RUN}" in message
        assert f"{UNJUDGED_HARNESS} ran on 5 CPUs" in message
        assert message.endswith(
            "; move it to runs_left_out, with the window rule it breaks, or "
            "does-not-qualify if it breaks none (remedy: choices)"
        )

    def test_a_set_run_with_a_macos_job_with_no_cpu_count_is_refused(self):
        with pytest.raises(UnqualifiedRunInSetError) as refusal:
            _refuse_unqualified(
                _choices(),
                _runs(_record(_macos(UNJUDGED_HARNESS, None))),
            )

        assert f"{UNJUDGED_HARNESS} reported no CPU count" in str(refusal.value)


class TestQualifyingRunsLeftOut:
    def test_non_qualifying_runs_left_out_as_not_qualifying_pass(self):
        _refuse_qualifying_left_out(_choices(), _runs())

    def test_a_qualifying_run_left_out_as_not_qualifying_is_refused(self):
        with pytest.raises(QualifyingRunLeftOutError) as refusal:
            _refuse_qualifying_left_out(_choices(), _runs(_record(run_id=104)))

        assert f"run {LEFT_OUT_RED}" in str(refusal.value)

    def test_a_qualifying_run_left_out_for_a_window_rule_passes(self):
        choices = _choices(
            runs_left_out=[
                {"run": LEFT_OUT_MACOS_5_CPUS, "reason": "does-not-qualify"},
                {"run": LEFT_OUT_RED, "reason": "after-the-cut-off"},
            ]
        )

        _refuse_qualifying_left_out(choices, _runs(_record(run_id=104)))
