import pytest

from tasks.ci_experiment.generator import oses_of
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.ci_timing.errors import InvalidStratumError
from tasks.shared.ci_timing.qualification import QUALIFYING_MACOS_CPUS
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.paths import REPO_ROOT

MAIN = REPO_ROOT / ".github/workflows/main.yml"


@pytest.mark.parametrize(
    ("label", "stratum"),
    [
        ("ubuntu-latest", Stratum(os=OperatingSystem.UBUNTU, cpus=None)),
        ("ubuntu-24.04-arm", Stratum(os=OperatingSystem.UBUNTU, cpus=None)),
        (
            "macos-latest",
            Stratum(os=OperatingSystem.MACOS, cpus=QUALIFYING_MACOS_CPUS),
        ),
        (
            "macos-15-intel",
            Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None),
        ),
    ],
)
def test_a_runner_os_label_names_its_stratum(label, stratum):
    assert Stratum.of_runner_os(label) == stratum


def test_a_label_naming_no_known_os_is_refused():
    with pytest.raises(InvalidStratumError, match="windows-latest"):
        Stratum.of_runner_os("windows-latest")


def test_every_os_a_main_job_runs_on_names_a_stratum():
    pipeline = Workflow.load(MAIN.read_text())
    oses = {
        os
        for job in pipeline.jobs.values()
        for os in oses_of(job)
        if "${{" not in os
    }

    assert {"ubuntu-latest", "macos-latest"} <= oses
    for os in oses:
        Stratum.of_runner_os(os)
