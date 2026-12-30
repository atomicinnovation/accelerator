from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from tests.unit.tasks.shared.baseline_coverage.inventories import (
    BASELINE_COMMIT,
)

BEFORE_BASELINE = "a" * 40
LATER = "c" * 40
NOT_HELD = "d" * 40


@dataclass
class FakeTree:
    """The files of a commit's tree by path, recording the texts it gives."""

    files: Mapping[str, str] = field(default_factory=dict)
    texts_asked: list[str] = field(default_factory=list)

    def holds(self, path: str) -> bool:
        return path in self.files

    def text_of(self, path: str) -> str | None:
        self.texts_asked.append(path)
        return self.files.get(path)


def workspace_files(crates: Mapping[str, str]) -> dict[str, str]:
    """The cli/ workspace's manifests, given each package's member path."""
    members = ", ".join(f'"{member}"' for member in crates.values())
    return {
        "cli/Cargo.toml": f"[workspace]\nmembers = [{members}]\n",
        **{
            f"cli/{member}/Cargo.toml": f'[package]\nname = "{package}"\n'
            for package, member in crates.items()
        },
    }


@dataclass
class FakeHistory:
    """A commit graph by each commit's parents, recording what it is asked."""

    parents: Mapping[str, Sequence[str]]
    changed: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    trees: Mapping[str, FakeTree] = field(default_factory=dict)
    ancestry_asked: list[tuple[str, str]] = field(default_factory=list)
    trees_asked: list[str] = field(default_factory=list)

    def has_commit(self, commit: str) -> bool:
        return commit in self.parents

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        self.ancestry_asked.append((ancestor, descendant))
        for commit in (ancestor, descendant):
            if commit not in self.parents:
                raise AssertionError(f"asked about {commit}, which is not held")
        reached = {descendant}
        frontier = [descendant]
        while frontier:
            for parent in self.parents[frontier.pop()]:
                if parent not in reached:
                    reached.add(parent)
                    frontier.append(parent)
        return ancestor in reached

    def changed_paths(self, commit: str) -> tuple[str, ...]:
        return self.changed.get(commit, ())

    def tree_before(self, commit: str) -> FakeTree:
        self.trees_asked.append(commit)
        return self.trees.get(commit, FakeTree())

    def commits_asked_about(self) -> set[str]:
        return {commit for pair in self.ancestry_asked for commit in pair}


def baseline_history() -> FakeHistory:
    return FakeHistory(
        parents={
            BEFORE_BASELINE: (),
            BASELINE_COMMIT: (BEFORE_BASELINE,),
            LATER: (BASELINE_COMMIT,),
        }
    )
