import functools
import hashlib
import multiprocessing
import site
import statistics
import time
from collections.abc import Callable, Hashable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from enum import StrEnum
from multiprocessing.pool import AsyncResult, Pool
from pathlib import Path
from typing import Final, Protocol, Self, assert_never

import psutil

from tasks.shared.ci_log_contract import (
    RUNNER_SPEED,
    ProbePart,
    runner_speed_not_measured_line,
)

SHIPPED_WORKLOAD: Final = (
    ProbePart.ALL_CORE,
    ProbePart.SINGLE_CORE,
    ProbePart.MEMORY,
)
REPEATS: Final = 5
WARM_UP_REPEATS: Final = 1
PROBE_DEADLINE_SECONDS: Final = 60
ALL_CORE_ROUNDS: Final = 1_800_000
SINGLE_CORE_ROUNDS: Final = 300_000
MEMORY_PASSES: Final = 24
MEMORY_BUFFER_MEBIBYTES: Final = 64

_UNIT_SEED: Final = b"accelerator runner speed probe"
_MEBIBYTE: Final = 2**20
_BLOCK_BYTES: Final = 64 * 2**10
_PAGE_BYTES: Final = 4096
_UNALIGNED_ROTATION_BYTES: Final = _PAGE_BYTES + 3

# invoke puts `tasks/` on sys.path, not the directory above it, so a spawned
# worker could not otherwise import this module to run the unit.
_IMPORT_ROOT: Final = str(Path(__file__).resolve().parents[2])


class ProbeFailedError(Exception):
    pass


class ProbeTimedOutError(ProbeFailedError):
    def __init__(self, deadline: float) -> None:
        super().__init__(f"timed out after {deadline:g} s")


class Unit(Hashable, Protocol):
    def __call__(self) -> bytes: ...


@dataclass(frozen=True)
class Sha256Chain:
    rounds: int

    def __call__(self) -> bytes:
        digest = _UNIT_SEED
        for _ in range(self.rounds):
            digest = hashlib.sha256(digest).digest()
        return digest


@dataclass(frozen=True)
class MemorySweep:
    passes: int = MEMORY_PASSES
    buffer_mebibytes: int = MEMORY_BUFFER_MEBIBYTES

    def __call__(self) -> bytes:
        return _sweep_buffers(self.buffer_mebibytes).sweep(self.passes)


class _SweepBuffers:
    def __init__(self, mebibytes: int) -> None:
        block = hashlib.shake_256(_UNIT_SEED).digest(_BLOCK_BYTES)
        self._source = bytearray(block) * (
            mebibytes * _MEBIBYTE // _BLOCK_BYTES
        )
        self._target = bytearray(self._source)
        self._rotated_by = 0

    def sweep(self, passes: int) -> bytes:
        rotated_before = self._rotated_by
        for _ in range(passes):
            _rotate(
                self._source, into=self._target, by=_UNALIGNED_ROTATION_BYTES
            )
            self._source, self._target = self._target, self._source
        self._rotated_by = (
            rotated_before + passes * _UNALIGNED_ROTATION_BYTES
        ) % len(self._source)
        return hashlib.sha256(self._pages_since(rotated_before)).digest()

    def _pages_since(self, rotated_before: int) -> bytes:
        first_byte = -rotated_before % len(self._source)
        pages = self._source[first_byte % _PAGE_BYTES :: _PAGE_BYTES]
        first_page = first_byte // _PAGE_BYTES
        return bytes(pages[first_page:] + pages[:first_page])


@functools.cache
def _sweep_buffers(mebibytes: int) -> _SweepBuffers:
    return _SweepBuffers(mebibytes)


def _rotate(source: bytearray, *, into: bytearray, by: int) -> None:
    source_view, into_view = memoryview(source), memoryview(into)
    into_view[: len(source) - by] = source_view[by:]
    into_view[len(source) - by :] = source_view[:by]


class Spread(StrEnum):
    EVERY_CPU = "every CPU"
    ONE_CPU = "one CPU"


@dataclass(frozen=True)
class PartProfile:
    unit: Unit
    spread: Spread


@dataclass(frozen=True)
class ProbeUnits:
    all_core: Unit = Sha256Chain(ALL_CORE_ROUNDS)
    single_core: Unit = Sha256Chain(SINGLE_CORE_ROUNDS)
    memory: Unit = MemorySweep()

    def profile_of(self, part: ProbePart) -> PartProfile:
        match part:
            case ProbePart.ALL_CORE:
                return PartProfile(self.all_core, Spread.EVERY_CPU)
            case ProbePart.SINGLE_CORE:
                return PartProfile(self.single_core, Spread.ONE_CPU)
            case ProbePart.MEMORY:
                return PartProfile(self.memory, Spread.ONE_CPU)
            case _:
                assert_never(part)


SHIPPED_UNITS: Final = ProbeUnits()


def workload_checksum(
    workload: Sequence[ProbePart], *, units: ProbeUnits = SHIPPED_UNITS
) -> str:
    checksummed_parts = []
    for part in workload:
        profile = units.profile_of(part)
        checksummed_parts.append(
            _checksummed_part(part, profile, profile.unit())
        )
    return _checksum_of(checksummed_parts)


def _checksummed_part(
    part: ProbePart, profile: PartProfile, digest: bytes
) -> bytes:
    return f"{part} on {profile.spread}: ".encode() + digest


def _checksum_of(checksummed_parts: Sequence[bytes]) -> str:
    return hashlib.sha256(b"".join(checksummed_parts)).hexdigest()[:16]


@dataclass(frozen=True)
class PartMeasurement:
    part: ProbePart
    figure: float
    lowest: float
    highest: float


@dataclass(frozen=True)
class ProbeMeasurement:
    parts: tuple[PartMeasurement, ...]
    checksum: str


def measure_part(
    part: ProbePart,
    *,
    timed_repeat: Callable[[], float],
    repeats: int = REPEATS,
    warm_up: int = WARM_UP_REPEATS,
) -> PartMeasurement:
    for _ in range(warm_up):
        timed_repeat()
    timings = [timed_repeat() for _ in range(repeats)]
    return PartMeasurement(
        part=part,
        figure=statistics.median_low(timings),
        lowest=min(timings),
        highest=max(timings),
    )


class PendingDigests(Protocol):
    def get(self, timeout: float) -> Sequence[bytes]: ...


class RepeatPool(AbstractContextManager["RepeatPool"], Protocol):
    def run(self, profile: PartProfile) -> PendingDigests: ...


class WorkerPool:
    def __init__(self) -> None:
        workers = psutil.cpu_count()
        if workers is None:
            raise ProbeFailedError("the logical CPU count is unknown")
        self._workers = workers
        self._every_cpu = _spawned_pool(workers)
        self._lone_worker = _spawned_pool(1)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        for pool in (self._every_cpu, self._lone_worker):
            pool.terminate()
            pool.join()

    def run(self, profile: PartProfile) -> AsyncResult[list[bytes]]:
        match profile.spread:
            case Spread.EVERY_CPU:
                return self._every_cpu.map_async(
                    _run, [profile.unit] * self._workers
                )
            case Spread.ONE_CPU:
                return self._lone_worker.map_async(_run, [profile.unit])
            case _:
                assert_never(profile.spread)


def _spawned_pool(workers: int) -> Pool:
    return multiprocessing.get_context("spawn").Pool(
        workers, initializer=site.addsitedir, initargs=(_IMPORT_ROOT,)
    )


def _run(unit: Unit) -> bytes:
    return unit()


class _Deadline:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self._ends = time.monotonic() + seconds

    def remaining(self) -> float:
        return max(0.0, self._ends - time.monotonic())


class _ParentDigests:
    def __init__(self) -> None:
        self._digests: dict[Unit, bytes] = {}

    def of(self, unit: Unit) -> bytes:
        if unit not in self._digests:
            self._digests[unit] = unit()
        return self._digests[unit]


class _PartRepeats:
    def __init__(
        self,
        pool: RepeatPool,
        profile: PartProfile,
        *,
        deadline: _Deadline,
        parent_digests: _ParentDigests,
    ) -> None:
        self._pool = pool
        self._profile = profile
        self._deadline = deadline
        self._parent_digests = parent_digests

    def timed_repeat(self) -> float:
        started = time.perf_counter()
        pending = self._pool.run(self._profile)
        try:
            digests = pending.get(timeout=self._deadline.remaining())
        except multiprocessing.TimeoutError:
            raise ProbeTimedOutError(self._deadline.seconds) from None
        elapsed = time.perf_counter() - started
        self._check_agreement(digests)
        return elapsed

    def _check_agreement(self, digests: Sequence[bytes]) -> None:
        parent_digest = self._parent_digests.of(self._profile.unit)
        if any(digest != parent_digest for digest in digests):
            raise ProbeFailedError(
                "a worker's unit digest disagrees with the parent's"
            )


def measure_workload(
    workload: Sequence[ProbePart],
    *,
    units: ProbeUnits = SHIPPED_UNITS,
    pool_factory: Callable[[], RepeatPool] = WorkerPool,
    deadline: float = PROBE_DEADLINE_SECONDS,
) -> ProbeMeasurement:
    budget = _Deadline(deadline)
    parent_digests = _ParentDigests()
    with pool_factory() as pool:
        measurements = []
        checksummed_parts = []
        for part in workload:
            profile = units.profile_of(part)
            repeats = _PartRepeats(
                pool,
                profile,
                deadline=budget,
                parent_digests=parent_digests,
            )
            measurements.append(
                measure_part(part, timed_repeat=repeats.timed_repeat)
            )
            checksummed_parts.append(
                _checksummed_part(
                    part, profile, parent_digests.of(profile.unit)
                )
            )
    return ProbeMeasurement(
        parts=tuple(measurements), checksum=_checksum_of(checksummed_parts)
    )


def probe_line(measurement: ProbeMeasurement) -> str:
    parts = "; ".join(
        f"{part.part} {part.figure:.4f} s"
        f" (lowest {part.lowest:.4f} s, highest {part.highest:.4f} s)"
        for part in measurement.parts
    )
    return f"{RUNNER_SPEED}: {parts}; checksum {measurement.checksum}"


def not_measured_line(error: Exception) -> str:
    return runner_speed_not_measured_line(str(error) or type(error).__name__)
