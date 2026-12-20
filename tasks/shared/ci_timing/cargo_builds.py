import re
from collections.abc import Iterable, Iterator

from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine
from tasks.shared.ci_timing.record import CargoBuild
from tasks.shared.ci_timing.third_party_crates import (
    COMPILING,
    in_a_checkouts_cli_workspace,
)

_FINISHED = re.compile(
    r"(?:^|\s)Finished `(?P<profile>[^`]+)` profile .* in "
    r"(?:(?P<minutes>\d+)m (?P<whole_seconds>\d+)s|(?P<seconds>\d+\.\d+)s)$"
)


def _segments(lines: Iterable[StampedLine]) -> Iterator[str]:
    for line in lines:
        yield from ANSI_CSI.sub("", line.text).split("\r")


def _seconds(finished: re.Match[str]) -> float:
    if finished["seconds"] is not None:
        return float(finished["seconds"])
    return float(int(finished["minutes"]) * 60 + int(finished["whole_seconds"]))


def cargo_builds(lines: Iterable[StampedLine]) -> tuple[CargoBuild, ...]:
    builds: list[CargoBuild] = []
    compiled: list[str] = []
    for segment in _segments(lines):
        if (finished := _FINISHED.search(segment)) is not None:
            builds.append(
                CargoBuild(
                    profile=finished["profile"],
                    seconds=_seconds(finished),
                    workspace_crates=tuple(compiled),
                )
            )
            compiled = []
        elif (
            compiling := COMPILING.search(segment)
        ) is not None and in_a_checkouts_cli_workspace(compiling["source"]):
            compiled.append(compiling["name"])
    return tuple(builds)
