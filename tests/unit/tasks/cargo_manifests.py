from collections.abc import Iterator
from pathlib import Path

from tasks.shared.paths import cli_member_manifests, load_toml

_DEPENDENCY_TABLES = ("dependencies", "dev-dependencies", "build-dependencies")


def members(workspace_manifest: Path) -> dict[str, Path]:
    return {
        load_toml(manifest)["package"]["name"]: manifest.parent
        for manifest in cli_member_manifests(workspace_manifest)
    }


def workspace_dependencies(workspace_manifest: Path) -> dict:
    workspace = load_toml(workspace_manifest)["workspace"]
    return workspace.get("dependencies", {})


def dependencies(manifest: dict) -> Iterator[tuple[str, object]]:
    targets = manifest.get("target", {}).values()
    for table in (manifest, *targets):
        for name in _DEPENDENCY_TABLES:
            yield from table.get(name, {}).items()


def resolved_package(name: str, spec: object, inherited: dict) -> str:
    if not isinstance(spec, dict):
        return name
    if spec.get("workspace") is True:
        return resolved_package(name, inherited.get(name), {})
    return spec.get("package", name)
