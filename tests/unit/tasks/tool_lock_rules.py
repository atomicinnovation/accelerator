import re
from collections.abc import Iterator, Mapping
from typing import Any

from tests.unit.tasks.mise_platforms import MisePlatform

TOOLS_LOCKED_WITHOUT_CHECKSUMS = frozenset({"rust", "ubi:sigstore/cosign"})

_SHA256_CHECKSUM = re.compile(r"sha256:[0-9a-f]{64}")


def unchecked_tool_findings(
    tools: Mapping[str, Any], lock: Mapping[str, Any]
) -> list[str]:
    pinned = {source_of(name) for name in tools}
    return [
        finding
        for source in sorted(pinned | lock["tools"].keys())
        if source not in TOOLS_LOCKED_WITHOUT_CHECKSUMS
        for finding in _tool_findings(source, lock["tools"].get(source, []))
    ]


def source_of(tool_name: str) -> str:
    return tool_name.partition("[")[0]


def has_sha256_checksum(
    entry: Mapping[str, Any], platform: MisePlatform
) -> bool:
    locked = entry.get(f"platforms.{platform}", {})
    return bool(_SHA256_CHECKSUM.fullmatch(locked.get("checksum", "")))


def _tool_findings(
    source: str, entries: list[Mapping[str, Any]]
) -> Iterator[str]:
    if not entries:
        yield f"{source}: no entry in mise.lock"
    for entry in entries:
        for platform in MisePlatform:
            if not has_sha256_checksum(entry, platform):
                yield f"{source} {platform}: no SHA-256 checksum in mise.lock"
