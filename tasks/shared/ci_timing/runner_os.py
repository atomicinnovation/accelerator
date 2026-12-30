from collections.abc import Sequence

from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
)
from tasks.shared.mac_vm_label import asks_for_a_mac_vm


def operating_system_of(labels: Sequence[str]) -> Reading[OperatingSystem]:
    if asks_for_a_mac_vm(labels):
        return NotReported(reason=NotReportedReason.RUNS_IN_A_MAC_VM)
    for label in labels:
        if label.startswith("ubuntu-"):
            return Reported(value=OperatingSystem.UBUNTU)
        if label.startswith("macos-"):
            return Reported(
                value=OperatingSystem.MACOS_INTEL
                if label.endswith("-intel")
                else OperatingSystem.MACOS
            )
    return NotReported(reason=NotReportedReason.NO_OS_LABEL)
