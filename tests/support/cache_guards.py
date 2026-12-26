"""Cache guards a test hands to ``run_cargo`` in place of the real one."""

from tasks.shared.cargo_cache_guard import GuardedBuild


class RecordingGuard:
    def __init__(self, fault: Exception | None = None):
        self.builds: list[GuardedBuild] = []
        self.fault = fault

    def inspect(self, build: GuardedBuild) -> None:
        self.builds.append(build)
        if self.fault:
            raise self.fault
