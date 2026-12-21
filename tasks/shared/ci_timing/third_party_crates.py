import re
from collections.abc import Iterable

from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine

COMPILING = re.compile(
    r"(?:^|\s)Compiling (?P<name>\S+) v(?P<version>\S+)"
    r"(?: \((?P<source>[^)]*)\))?"
)
_IN_A_CHECKOUTS_CLI_WORKSPACE = re.compile(
    r"/work/(?P<repository>[^/]+)/(?P=repository)/cli/"
)


def in_a_checkouts_cli_workspace(source: str | None) -> bool:
    return (
        source is not None
        and _IN_A_CHECKOUTS_CLI_WORKSPACE.search(source) is not None
    )


def third_party_crates(lines: Iterable[StampedLine]) -> int:
    return len(
        {
            (compiling["name"], compiling["version"])
            for line in lines
            for segment in ANSI_CSI.sub("", line.text).split("\r")
            if (compiling := COMPILING.search(segment)) is not None
            and not in_a_checkouts_cli_workspace(compiling["source"])
        }
    )
