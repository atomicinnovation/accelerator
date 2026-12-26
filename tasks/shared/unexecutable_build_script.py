"""A build script cargo could not execute because it was not an executable.

The kernel refuses such a file with ``ENOEXEC``; macOS's ``posix_spawnp``
then hands it to ``/bin/sh``, which prints the path twice and exits 126.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

_EXIT_126 = re.compile(
    r"process didn't exit successfully: "
    r"`(?P<path>[^`]*/build/(?P<package>[^/`]+)-[0-9a-f]+/build-script-build)` "
    r"\(exit status: 126\)"
)


@dataclasses.dataclass(frozen=True)
class UnexecutableBuildScript:
    package: str
    path: Path

    @classmethod
    def reported_in(cls, cargo_stderr: str) -> UnexecutableBuildScript | None:
        if "failed to run custom build command for `" not in cargo_stderr:
            return None
        return next(
            (
                cls(package=exited["package"], path=Path(exited["path"]))
                for exited in _EXIT_126.finditer(cargo_stderr)
                if _the_shell_could_not_execute(exited["path"], cargo_stderr)
            ),
            None,
        )


def _the_shell_could_not_execute(path: str, cargo_stderr: str) -> bool:
    return f"{path}: {path}: cannot execute binary file" in cargo_stderr
