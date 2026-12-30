import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePosixPath
from typing import Any, Final

from tasks.shared.baseline_coverage.commit_history import CommitTree

_WORKSPACE: Final = PurePosixPath("cli")


@dataclass(frozen=True, slots=True)
class CrateDirectory:
    path: str


@dataclass(frozen=True, slots=True)
class NotInTheWorkspace:
    package: str


@dataclass(frozen=True, slots=True)
class WorkspaceUnreadable:
    reason: str


type PackageLookup = CrateDirectory | NotInTheWorkspace | WorkspaceUnreadable


class _UnreadableManifestError(Exception):
    pass


@dataclass(frozen=True)
class TreeWorkspace:
    tree: CommitTree

    def directory_of(self, package: str) -> PackageLookup:
        match self._crates:
            case WorkspaceUnreadable() as unreadable:
                return unreadable
            case crates:
                return crates.get(package, NotInTheWorkspace(package))

    @cached_property
    def _crates(self) -> Mapping[str, CrateDirectory] | WorkspaceUnreadable:
        try:
            return {
                self._package_at(directory): CrateDirectory(str(directory))
                for directory in self._member_directories()
            }
        except _UnreadableManifestError as error:
            return WorkspaceUnreadable(str(error))

    def _member_directories(self) -> tuple[PurePosixPath, ...]:
        path = _WORKSPACE / "Cargo.toml"
        match self._manifest(path):
            case {"workspace": {"members": [*members]}}:
                return tuple(_WORKSPACE / str(member) for member in members)
            case _:
                raise _UnreadableManifestError(
                    f"{path} lists no workspace members"
                )

    def _package_at(self, directory: PurePosixPath) -> str:
        path = directory / "Cargo.toml"
        match self._manifest(path):
            case {"package": {"name": str(name)}}:
                return name
            case _:
                raise _UnreadableManifestError(f"{path} names no package")

    def _manifest(self, path: PurePosixPath) -> Mapping[str, Any]:
        text = self.tree.text_of(str(path))
        if text is None:
            raise _UnreadableManifestError(f"the parent tree holds no {path}")
        try:
            return tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise _UnreadableManifestError(
                f"{path} is not TOML: {error}"
            ) from error
