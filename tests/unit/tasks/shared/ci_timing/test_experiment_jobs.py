import re

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.gate_job import GATE_JOB_ID
from tasks.ci_experiment.generator import (
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.run_plan import (
    OS_AXIS,
    REPETITION_AXIS,
    RepetitionRange,
)
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.ci_timing.experiment_jobs import (
    is_experiment_gate,
    repetition_arm,
    repetition_figure,
    repetition_number,
)
from tasks.shared.paths import REPO_ROOT

GENERATED_REPETITION_NAME = (
    "probe / candidate / ${{ matrix.os }} / rep ${{ matrix.rep }}"
)
GENERATED_GATE_NAME = "probe / baseline / gate / attempt 2"


def _rendered(name: str, os: str, rep: int) -> str:
    return name.replace("${{ matrix.os }}", os).replace(
        "${{ matrix.rep }}", str(rep)
    )


class TestRepetitionFigure:
    def test_a_generated_repetition_is_a_value_of_its_slug_on_its_os(self):
        name = _rendered(GENERATED_REPETITION_NAME, "ubuntu-latest", 3)

        assert repetition_figure(name) == "probe / ubuntu-latest"

    @pytest.mark.parametrize("arm", ["baseline", "candidate"])
    def test_both_arms_share_the_figure(self, arm):
        name = f"release-guard / {arm} / macos-latest / rep 12"

        assert repetition_figure(name) == "release-guard / macos-latest"

    @pytest.mark.parametrize(
        "name",
        [
            "Run unit tests (macos-latest)",
            "probe / control / ubuntu-latest / rep 1",
            "Probe / baseline / ubuntu-latest / rep 1",
            "probe / baseline / ubuntu-latest / rep x",
            "probe / baseline / ubuntu-latest / rep 1 (retry)",
            GENERATED_GATE_NAME,
        ],
    )
    def test_any_other_job_is_no_repetition(self, name):
        assert repetition_figure(name) is None


class TestRepetitionArm:
    @pytest.mark.parametrize("arm", ["baseline", "candidate"])
    def test_a_repetition_names_its_arm(self, arm):
        name = f"release-guard / {arm} / macos-latest / rep 2"

        assert repetition_arm(name) == arm

    @pytest.mark.parametrize(
        "name", ["Run unit tests (macos-latest)", GENERATED_GATE_NAME]
    )
    def test_any_other_job_names_no_arm(self, name):
        assert repetition_arm(name) is None


class TestRepetitionNumber:
    def test_a_repetition_names_its_number(self):
        name = "release-guard / baseline / ubuntu-latest / rep 12"

        assert repetition_number(name) == 12

    @pytest.mark.parametrize(
        "name", ["Run unit tests (macos-latest)", GENERATED_GATE_NAME]
    )
    def test_any_other_job_has_no_number(self, name):
        assert repetition_number(name) is None


class TestExperimentGate:
    def test_a_generated_gate_job_is_an_experiment_gate(self):
        assert is_experiment_gate(GENERATED_GATE_NAME)

    @pytest.mark.parametrize(
        "name",
        [
            "Run unit tests (macos-latest)",
            _rendered(GENERATED_REPETITION_NAME, "ubuntu-latest", 1),
            "probe / control / gate / attempt 1",
        ],
    )
    def test_any_other_job_is_no_gate(self, name):
        assert not is_experiment_gate(name)


MAIN = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())
HARNESS_SLUG = "cold-cache-2"
REPETITIONS = (1, 7, 12)
ATTEMPTS = (1, 3)
_MATRIX_VALUE = re.compile(r"\$\{\{ matrix\.(?P<axis>[a-z]+) \}\}")


def _harness_cases() -> list[tuple[str, str, Arm]]:
    return [
        (job_id, os, arm)
        for job_id in supported_job_ids(MAIN)
        for os in oses_of(MAIN.jobs[job_id])
        for arm in Arm
    ]


def _generated_jobs(
    job_id: str, os: str, arm: Arm, attempt: int
) -> dict[str, dict]:
    design = ExperimentDesign(
        branch=ExperimentBranch(HARNESS_SLUG, arm, attempt),
        job_id=job_id,
        oses=(os,),
        repetitions=RepetitionRange(1, max(REPETITIONS)),
        max_parallel=1,
        timeout_minutes=None,
        cache_policy=CachePolicy.RESTORE_ONLY,
    )
    return experiment_workflow(MAIN, design).document["jobs"]


def _as_github_renders(name: str, os: str, repetition: int) -> str:
    values = {OS_AXIS: os, REPETITION_AXIS: str(repetition)}
    return _MATRIX_VALUE.sub(lambda value: values[value["axis"]], name)


class TestTheHarnessesJobNames:
    def test_the_harness_supports_jobs_on_both_oses(self):
        oses = {os for _, os, _ in _harness_cases()}

        assert {"ubuntu-latest", "macos-latest"} <= oses

    @pytest.mark.parametrize(("job_id", "os", "arm"), _harness_cases())
    def test_every_generated_repetition_is_a_value_of_its_slug_on_its_os(
        self, job_id, os, arm
    ):
        name = _generated_jobs(job_id, os, arm, 1)[job_id]["name"]

        for repetition in REPETITIONS:
            rendered = _as_github_renders(name, os, repetition)
            assert repetition_figure(rendered) == f"{HARNESS_SLUG} / {os}"
            assert repetition_arm(rendered) == arm
            assert not is_experiment_gate(rendered)

    @pytest.mark.parametrize("attempt", ATTEMPTS)
    @pytest.mark.parametrize("arm", list(Arm))
    def test_every_generated_gate_job_is_an_experiment_gate(self, arm, attempt):
        job_id, os, _ = _harness_cases()[0]
        gate = _generated_jobs(job_id, os, arm, attempt)[GATE_JOB_ID]["name"]

        assert is_experiment_gate(gate)
        assert repetition_figure(gate) is None
