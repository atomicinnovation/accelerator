import re
from collections.abc import Iterable

from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine

_COMPILING = re.compile(
    r"(?:^|\s)Compiling (?P<name>\S+) v(?P<version>\S+)"
    r"(?: \((?P<source>[^)]*)\))?"
)
_IN_A_CHECKOUTS_CLI_WORKSPACE = re.compile(
    r"/work/(?P<repository>[^/]+)/(?P=repository)/cli/"
)


def _is_third_party(source: str | None) -> bool:
    return source is None or not _IN_A_CHECKOUTS_CLI_WORKSPACE.search(source)


def third_party_crates(lines: Iterable[StampedLine]) -> int:
    return len(
        {
            (compiling["name"], compiling["version"])
            for line in lines
            for segment in ANSI_CSI.sub("", line.text).split("\r")
            if (compiling := _COMPILING.search(segment)) is not None
            and _is_third_party(compiling["source"])
        }
    )
