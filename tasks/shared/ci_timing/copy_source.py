import re
from dataclasses import dataclass
from pathlib import Path

MANIFEST_NAME = "copy.json"
_ATTEMPT_DIRECTORY = re.compile(r"attempt-(?P<attempt>[1-9]\d*)")


def attempt_directory_name(attempt: int) -> str:
    return f"attempt-{attempt}"


@dataclass(frozen=True, slots=True)
class CopySource:
    root: Path
    writable: bool
    filled_by_ci_run: bool = False

    def run_directory(self, run_id: int) -> Path:
        return self.root / str(run_id)

    def attempt_directory(self, run_id: int, attempt: int) -> Path:
        return self.run_directory(run_id) / attempt_directory_name(attempt)

    def saved_attempts(self, run_id: int) -> tuple[int, ...]:
        directory = self.run_directory(run_id)
        if not directory.is_dir():
            return ()
        return tuple(
            sorted(
                int(match["attempt"])
                for entry in directory.iterdir()
                if (match := _ATTEMPT_DIRECTORY.fullmatch(entry.name))
                and (entry / MANIFEST_NAME).is_file()
            )
        )

    def remedy(self, run: str) -> str:
        if self.writable:
            return "run measure:ci-run without --offline to fetch it"
        if self.filled_by_ci_run:
            return f"fetch it first with mise run measure:ci-run {run}"
        return f"preserve the copy under {self.root} again"
