import hashlib
import json
import tomllib
from collections.abc import Mapping
from pathlib import Path

HASHED_MANIFEST_SECTIONS = (
    ("profile",),
    ("patch",),
    ("workspace", "dependencies"),
)


def _table_at(
    document: Mapping[str, object], path: tuple[str, ...]
) -> object | None:
    table: object = document
    for key in path:
        if not isinstance(table, Mapping) or key not in table:
            return None
        table = table[key]
    return table


def manifest_hash(manifest: Path) -> str:
    parsed = tomllib.loads(manifest.read_text())
    sections = {
        ".".join(path): table
        for path in HASHED_MANIFEST_SECTIONS
        if (table := _table_at(parsed, path)) is not None
    }
    canonical = json.dumps(sections, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
