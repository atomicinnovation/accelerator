from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from tasks.shared.clock import utc_now


class Progress(Protocol):
    def report(self, line: str) -> None: ...


class PrintedProgress:
    def __init__(self, now: Callable[[], datetime] = utc_now) -> None:
        self._now = now

    def report(self, line: str) -> None:
        print(f"{self._now():%Y-%m-%dT%H:%M:%SZ} {line}", flush=True)
