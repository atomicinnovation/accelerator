"""Running independent checks a few at a time, losing no result."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass

CHECKS_AT_ONCE = 6


@dataclass(frozen=True, slots=True)
class Check:
    subject: str
    run: Callable[[], object]


def run_every_check(checks: Sequence[Check]) -> None:
    """Run every check, print each failure, then raise the first.

    An interrupt starts no further check.
    """
    print(f"running {len(checks)} checks", flush=True)
    executor = ThreadPoolExecutor(max_workers=CHECKS_AT_ONCE)
    try:
        results = [executor.submit(check.run) for check in checks]
        wait(results)
    finally:
        executor.shutdown(cancel_futures=True)
    failures = [
        (check.subject, failure)
        for check, result in zip(checks, results, strict=True)
        if (failure := result.exception()) is not None
    ]
    if not failures:
        return
    for subject, failure in failures:
        print(f"{subject}: {type(failure).__name__}: {failure}", flush=True)
    print(f"{len(failures)} of {len(checks)} checks failed", flush=True)
    subject, first = failures[0]
    if isinstance(first, Exception):
        raise first
    raise RuntimeError(f"{subject} ended its thread") from first
