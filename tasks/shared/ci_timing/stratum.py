from typing import Self, override

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.errors import InvalidStratumError
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.qualification import QUALIFYING_MACOS_CPUS
from tasks.shared.ci_timing.record import JobRecord, OperatingSystem, Reported
from tasks.shared.ci_timing.runner_os import operating_system_of


class Stratum(RecordModel):
    os: OperatingSystem
    cpus: int | None

    @classmethod
    def parse(cls, os: str | None, cpus: str | None) -> Self:
        systems = ", ".join(OperatingSystem)
        if os is None:
            raise InvalidStratumError(
                f"name the stratum's OS with --os: one of {systems}"
            )
        try:
            system = OperatingSystem(os)
        except ValueError:
            raise InvalidStratumError(
                f"{os!r} is no runner OS: give --os as one of {systems}"
            ) from None
        if system is OperatingSystem.MACOS and cpus is None:
            raise InvalidStratumError(
                "a macos stratum is one runner CPU count: give --cpus"
            )
        if system is not OperatingSystem.MACOS and cpus is not None:
            raise InvalidStratumError(
                f"only a macos stratum takes --cpus; {system} runners are "
                f"not split by CPU count"
            )
        if cpus is None:
            return cls(os=system, cpus=None)
        if not cpus.isdecimal() or int(cpus) == 0:
            raise InvalidStratumError(f"--cpus {cpus!r} is not a CPU count")
        return cls(os=system, cpus=int(cpus))

    @classmethod
    def of_runner_os(cls, label: str) -> Self:
        os = operating_system_of((label,))
        if not isinstance(os, Reported):
            raise InvalidStratumError(
                f"{label!r} names no runner OS a stratum is drawn from"
            )
        return cls.of_os(os.value)

    @classmethod
    def of_os(cls, os: OperatingSystem) -> Self:
        if os is OperatingSystem.MACOS:
            return cls(os=os, cpus=QUALIFYING_MACOS_CPUS)
        return cls(os=os, cpus=None)

    def cpu_count_reason_to_leave_out(
        self, job: JobRecord
    ) -> LeftOutReason | None:
        if self.cpus is None or job.cpu_count == Reported(value=self.cpus):
            return None
        if isinstance(job.cpu_count, Reported):
            return LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT
        return LeftOutReason.CPU_COUNT_NOT_REPORTED

    def reason_to_leave_out(self, job: JobRecord) -> LeftOutReason | None:
        if not job.completed:
            return LeftOutReason.DID_NOT_COMPLETE
        return self.cpu_count_reason_to_leave_out(job)

    def holds(self, job: JobRecord) -> bool:
        return job.os == Reported(value=self.os)

    @override
    def __str__(self) -> str:
        if self.cpus is None:
            return str(self.os)
        return f"{self.os} on {self.cpus} CPUs"
