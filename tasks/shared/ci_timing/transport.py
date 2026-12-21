from enum import StrEnum, unique
from typing import Protocol


@unique
class MediaType(StrEnum):
    JSON = "application/vnd.github+json"
    RAW = "application/vnd.github.raw"


class ApiTransport(Protocol):
    def get(self, endpoint: str, accept: MediaType) -> bytes: ...


class CountingTransport:
    def __init__(self, transport: ApiTransport) -> None:
        self._transport = transport
        self.request_count = 0

    def get(self, endpoint: str, accept: MediaType) -> bytes:
        self.request_count += 1
        return self._transport.get(endpoint, accept)
