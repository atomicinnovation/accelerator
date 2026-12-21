import pytest

from tasks.shared.ci_timing.experiment_jobs import (
    is_experiment_gate,
    repetition_figure,
)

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
