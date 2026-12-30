import re
from collections.abc import Iterator, Mapping
from typing import Any

from tests.unit.tasks.mise_platforms import MisePlatform

MINISIGN_REPOSITORY = "jedisct1/minisign"

_SHA256_CHECKSUM = re.compile(r"sha256:[0-9a-f]{64}")


def minisign_lock_findings(
    tools: Mapping[str, Any], lock: Mapping[str, Any]
) -> list[str]:
    pins = _minisign_entries(tools)
    entries = _minisign_entries(lock["tools"])
    if len(pins) != 1:
        return [f"minisign: mise.toml pins it {len(pins)} times, not once"]
    if not entries:
        return [f"minisign {', '.join(MisePlatform)}: no entry in mise.lock"]
    [(source, pin)] = pins.items()
    if list(entries) != [source] or len(entries[source]) != 1:
        return [
            f"minisign: mise.toml takes it from {source}, but mise.lock has "
            f"{', '.join(entries)}"
        ]
    version = pin["version"] if isinstance(pin, Mapping) else pin
    return list(_entry_findings(version, entries[source][0]))


def _minisign_entries(tools: Mapping[str, Any]) -> dict[str, Any]:
    return {
        name.partition("[")[0]: tool
        for name, tool in tools.items()
        if MINISIGN_REPOSITORY in name
    }


def _entry_findings(version: str, entry: Mapping[str, Any]) -> Iterator[str]:
    if entry["version"] != version:
        yield (
            f"minisign: mise.lock has version {entry['version']}, but "
            f"mise.toml has {version}"
        )
    for platform in MisePlatform:
        locked = entry.get(f"platforms.{platform}", {})
        if not _SHA256_CHECKSUM.fullmatch(locked.get("checksum", "")):
            yield f"minisign {platform}: no SHA-256 checksum in mise.lock"
        if f"/{version}/" not in locked.get("url", ""):
            yield f"minisign {platform}: mise.lock's url is not for {version}"
