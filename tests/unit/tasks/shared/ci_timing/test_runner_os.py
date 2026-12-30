import pytest

from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
)
from tasks.shared.ci_timing.runner_os import operating_system_of
from tests.unit.tasks.shared.ci_timing.doubles import (
    MAC_VM_LABEL,
    job_record,
    mac_vm_job_record,
)


@pytest.mark.parametrize(
    "labels",
    [
        (MAC_VM_LABEL,),
        ("macos-latest", MAC_VM_LABEL),
        (MAC_VM_LABEL, "ubuntu-latest"),
    ],
)
def test_the_mac_vm_label_gives_its_own_reason_before_any_system(labels):
    assert operating_system_of(labels) == NotReported(
        reason=NotReportedReason.RUNS_IN_A_MAC_VM
    )


def test_other_labels_are_read_as_before():
    assert operating_system_of(("macos-latest",)) == Reported(
        value=OperatingSystem.MACOS
    )
    assert operating_system_of(("self-hosted",)) == NotReported(
        reason=NotReportedReason.NO_OS_LABEL
    )


@pytest.mark.parametrize(
    "job",
    [
        mac_vm_job_record("Run unit tests (Mac VM)"),
        mac_vm_job_record("Run unit tests (macos-latest)"),
        mac_vm_job_record("Run unit tests (Mac VM)", cpus=4, seconds=5.0),
    ],
)
def test_the_label_alone_makes_a_mac_vm_job(job):
    assert job.asks_for_a_mac_vm


def test_a_job_named_like_a_mac_vm_job_on_macos_latest_is_none():
    job = job_record("Run unit tests (Mac VM)", labels=["macos-latest"])

    assert not job.asks_for_a_mac_vm
