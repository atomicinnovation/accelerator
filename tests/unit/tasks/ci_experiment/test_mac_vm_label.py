import pytest

from tasks.ci_experiment import mac_vm_label
from tasks.shared import mac_vm_label as shared_mac_vm_label


@pytest.mark.parametrize(
    "labels",
    [
        ("accelerator-mac-vm-51554964779-unit",),
        ("self-hosted", "accelerator-mac-vm-51554964779-unit"),
        ("Accelerator-Mac-VM-51554964779-unit",),
    ],
)
def test_a_job_with_the_label_asks_for_a_mac_vm(labels):
    assert mac_vm_label.asks_for_a_mac_vm(labels)


@pytest.mark.parametrize(
    "labels",
    [
        (),
        ("macos-latest",),
        ("ubuntu-latest",),
        ("self-hosted", "macOS", "ARM64"),
        ("my-accelerator-mac-vm-7-unit",),
    ],
)
def test_a_job_without_the_label_does_not(labels):
    assert not mac_vm_label.asks_for_a_mac_vm(labels)


def test_the_shared_tools_read_the_same_label():
    assert (
        shared_mac_vm_label.asks_for_a_mac_vm is mac_vm_label.asks_for_a_mac_vm
    )
    assert shared_mac_vm_label.MAC_VM_LABEL_PREFIX == "accelerator-mac-vm-"
