import threading
from collections.abc import Sequence
from datetime import datetime


class ApiRequestMemory:
    def __init__(self) -> None:
        self._requests: tuple[datetime, ...] = ()
        self._lock = threading.Lock()

    def held(self) -> threading.Lock:
        return self._lock

    def read(self) -> list[datetime]:
        return list(self._requests)

    def replace(self, requests: Sequence[datetime]) -> None:
        self._requests = tuple(requests)
