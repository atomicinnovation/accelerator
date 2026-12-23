import hashlib
import multiprocessing
import site
import statistics
import time
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from multiprocessing.pool import AsyncResult
from pathlib import Path
from typing import Final, Protocol, Self

import psutil

from tasks.shared.ci_log_contract import (
    RUNNER_SPEED,
    ProbePart,
    runner_speed_not_measured_line,
)

SHIPPED_WORKLOAD: Final = (ProbePart.ALL_CORE,)
REPEATS: Final = 5
WARM_UP_REPEATS: Final = 1
PROBE_DEADLINE_SECONDS: Final = 60
UNIT_ROUNDS: Final = 1_800_000

_UNIT_SEED: Final = b"accelerator runner speed probe"

# invoke puts `tasks/` on sys.path, not the directory above it, so a spawned
# worker could not otherwise import this module to run the unit.
_IMPORT_ROOT: Final = str(Path(__file__).resolve().parents[2])


class ProbeFailedError(Exception):
    pass


class ProbeTimedOutError(ProbeFailedError):
    def __init__(self, deadline: float) -> None:
        super().__init__(f"timed out after {deadline:g} s")


def unit_digest(rounds: int = UNIT_ROUNDS) -> bytes:
    digest = _UNIT_SEED
    for _ in range(rounds):
        digest = hashlib.sha256(digest).digest()
    return digest


def workload_checksum(
    workload: Sequence[ProbePart], *, rounds: int = UNIT_ROUNDS
) -> str:
    return _checksum_of([unit_digest(rounds) for _ in workload])


def _checksum_of(part_digests: Sequence[bytes]) -> str:
    return hashlib.sha256(b"".join(part_digests)).hexdigest()[:16]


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
    def start_repeat(self, rounds: int) -> PendingDigests: ...


class WorkerPool:
    def __init__(self) -> None:
        workers = psutil.cpu_count()
        if workers is None:
            raise ProbeFailedError("the logical CPU count is unknown")
        self._workers = workers
        self._pool = multiprocessing.get_context("spawn").Pool(
            workers, initializer=site.addsitedir, initargs=(_IMPORT_ROOT,)
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._pool.terminate()
        self._pool.join()

    def start_repeat(self, rounds: int) -> AsyncResult[list[bytes]]:
        return self._pool.map_async(unit_digest, [rounds] * self._workers)


class _Deadline:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self._ends = time.monotonic() + seconds

    def remaining(self) -> float:
        return max(0.0, self._ends - time.monotonic())


class _AllCoreRepeats:
    def __init__(
        self, pool: RepeatPool, rounds: int, deadline: _Deadline
    ) -> None:
        self._pool = pool
        self._rounds = rounds
        self._deadline = deadline
        self._agreed_digest: bytes | None = None

    def timed_repeat(self) -> float:
        started = time.perf_counter()
        pending = self._pool.start_repeat(self._rounds)
        try:
            digests = pending.get(timeout=self._deadline.remaining())
        except multiprocessing.TimeoutError:
            raise ProbeTimedOutError(self._deadline.seconds) from None
        elapsed = time.perf_counter() - started
        self._check_agreement(digests)
        return elapsed

    def agreed_digest(self) -> bytes:
        if self._agreed_digest is None:
            raise ProbeFailedError("no repeat produced a digest")
        return self._agreed_digest

    def _check_agreement(self, digests: Sequence[bytes]) -> None:
        if self._agreed_digest is None:
            self._agreed_digest = unit_digest(self._rounds)
        if any(digest != self._agreed_digest for digest in digests):
            raise ProbeFailedError(
                "a worker's unit digest disagrees with the parent's"
            )


_REPEATS_OF_PART: Final = {ProbePart.ALL_CORE: _AllCoreRepeats}


def measure_workload(
    workload: Sequence[ProbePart],
    *,
    rounds: int = UNIT_ROUNDS,
    pool_factory: Callable[[], RepeatPool] = WorkerPool,
    deadline: float = PROBE_DEADLINE_SECONDS,
) -> ProbeMeasurement:
    budget = _Deadline(deadline)
    with pool_factory() as pool:
        measurements = []
        part_digests = []
        for part in workload:
            repeats = _REPEATS_OF_PART[part](pool, rounds, budget)
            measurements.append(
                measure_part(part, timed_repeat=repeats.timed_repeat)
            )
            part_digests.append(repeats.agreed_digest())
    return ProbeMeasurement(
        parts=tuple(measurements), checksum=_checksum_of(part_digests)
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
