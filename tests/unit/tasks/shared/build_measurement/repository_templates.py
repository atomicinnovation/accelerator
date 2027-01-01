"""Repositories whose history is built once and copied for each test.

A test states its history on a TemplatedRepository as it would on a real one.
Each history is built in the templates' own folder the first time it is asked
for; a test that reads its repository gets a private copy.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
)

type Repository = JjRepository | GitRepository
type RepositoryKind = type[JjRepository | GitRepository]


class Change(Protocol):
    def make_in(self, repository: Repository) -> str: ...


@dataclass(frozen=True)
class Commit:
    files: frozenset[tuple[str, str]]
    message: str

    def make_in(self, repository: Repository) -> str:
        return repository.commit(dict(self.files), self.message)


@dataclass(frozen=True)
class Checkout:
    revision: str

    def make_in(self, repository: Repository) -> str:
        repository.checkout(self.revision)
        return self.revision


@dataclass(frozen=True)
class Move:
    source: str
    target: str
    message: str

    def make_in(self, repository: Repository) -> str:
        return repository.move(self.source, self.target, self.message)


@dataclass(frozen=True)
class Merge:
    left: str
    right: str

    def make_in(self, repository: Repository) -> str:
        return repository.merge(self.left, self.right)


type Changes = tuple[Change, ...]


@dataclass(frozen=True)
class _Template:
    repository: Repository
    latest_commit: str


@dataclass
class RepositoryTemplates:
    new_folder: Callable[[str], Path]
    _templates: dict[tuple[RepositoryKind, Changes], _Template] = field(
        default_factory=dict
    )

    def latest_commit(self, kind: RepositoryKind, changes: Changes) -> str:
        return self._template(kind, changes).latest_commit

    def copied_to(
        self, root: Path, kind: RepositoryKind, changes: Changes
    ) -> Repository:
        return self._template(kind, changes).repository.copied_to(root)

    def _template(self, kind: RepositoryKind, changes: Changes) -> _Template:
        if (kind, changes) not in self._templates:
            self._templates[kind, changes] = self._built(kind, changes)
        return self._templates[kind, changes]

    def _built(self, kind: RepositoryKind, changes: Changes) -> _Template:
        root = self.new_folder("repository-template") / "repo"
        if not changes:
            return _Template(kind(root), "")
        *earlier, change = changes
        repository = self.copied_to(root, kind, tuple(earlier))
        return _Template(repository, change.make_in(repository))


class TemplatedRepository:
    def __init__(
        self, root: Path, kind: RepositoryKind, templates: RepositoryTemplates
    ) -> None:
        self._root = root
        self._kind = kind
        self._templates = templates
        self._changes: Changes = ()
        self._copy: Repository | None = None

    @property
    def root(self) -> Path:
        if self._copy is None:
            self._copy = self._templates.copied_to(
                self._root, self._kind, self._changes
            )
        return self._copy.root

    def commit(self, files: Mapping[str, str], message: str) -> str:
        return self._make(Commit(frozenset(files.items()), message))

    def checkout(self, revision: str) -> None:
        self._make(Checkout(revision))

    def move(self, source: str, target: str, message: str) -> str:
        return self._make(Move(source, target, message))

    def merge(self, left: str, right: str) -> str:
        return self._make(Merge(left, right))

    def _make(self, change: Change) -> str:
        if self._copy is not None:
            return change.make_in(self._copy)
        self._changes = (*self._changes, change)
        return self._templates.latest_commit(self._kind, self._changes)
