"""The ``cli/`` workspace members as ``cargo metadata`` declares them."""

import dataclasses
import functools
import json
import subprocess
from collections.abc import Iterable, Mapping
from typing import Any

from tasks.shared.paths import CLI_DIR

Package = dict[str, Any]


def workspace_packages() -> list[Package]:
    """Read the workspace members, without resolving third-party crates."""
    return _metadata("--no-deps")["packages"]


@dataclasses.dataclass(frozen=True)
class DependencyGraph:
    dependencies: Mapping[str, frozenset[str]]

    @classmethod
    def from_metadata(cls, metadata: Mapping[str, Any]) -> DependencyGraph:
        return cls(
            {
                node["id"]: frozenset(node["dependencies"])
                for node in metadata["resolve"]["nodes"]
            }
        )

    def dependents_of(self, package_ids: Iterable[str]) -> frozenset[str]:
        dependents = {package: set[str]() for package in self.dependencies}
        for package, dependencies in self.dependencies.items():
            for dependency in dependencies:
                dependents.setdefault(dependency, set()).add(package)
        reached = set(package_ids)
        frontier = list(reached)
        while frontier:
            for dependent in dependents.get(frontier.pop(), ()):
                if dependent not in reached:
                    reached.add(dependent)
                    frontier.append(dependent)
        return frozenset(reached)


@functools.cache
def resolved_dependencies() -> DependencyGraph:
    """Resolve the whole workspace graph, third-party crates included."""
    return DependencyGraph.from_metadata(_metadata())


def _metadata(*flags: str) -> dict[str, Any]:
    completed = subprocess.run(
        [
            "cargo",
            "metadata",
            "--format-version",
            "1",
            *flags,
            "--locked",
            "--manifest-path",
            str(CLI_DIR / "Cargo.toml"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)
