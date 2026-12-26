"""Cache guards a test hands to ``run_cargo`` in place of the real one."""

import pytest

from tasks.shared import cargo
from tasks.shared.cargo_cache_guard import GuardedBuild


class RecordingGuard:
    def __init__(
        self, fault: Exception | None = None, faulting_from_build: int = 1
    ):
        self.builds: list[GuardedBuild] = []
        self.fault = fault
        self.faulting_from_build = faulting_from_build

    def inspect(self, build: GuardedBuild) -> None:
        self.builds.append(build)
        if self.fault and len(self.builds) >= self.faulting_from_build:
            raise self.fault


def guarding_every_cargo_call(
    monkeypatch: pytest.MonkeyPatch, guard: RecordingGuard
) -> RecordingGuard:
    monkeypatch.setattr(cargo, "default_guard", lambda: guard)
    return guard
