"""The licences of the packages an npm project installs for production."""

import dataclasses
import json
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

_LICENCE_FILE = re.compile(
    r"([\w.-]+[-_])?((UN)?LICEN[CS]ES?|COPYING)([-._][\w.-]+)?", re.IGNORECASE
)
_NOTICE_FILE = re.compile(
    r"([\w.-]+[-_])?(NOTICES?|COPYRIGHT)([-._][\w.-]+)?", re.IGNORECASE
)
_CODE_SUFFIXES = frozenset({".js", ".cjs", ".mjs", ".ts", ".json", ".map"})
_TEXT_FILE = re.compile(r"[^.]+(\.\d[\w.-]*)?(\.(txt|md))?", re.IGNORECASE)

_PACKAGE_NAME = re.compile(r"(@[^/\\]+/)?[^@./\\][^/\\]*")
_DEPENDENCY_FIELDS = (
    "dependencies",
    "optionalDependencies",
    "peerDependencies",
    "peerDependenciesMeta",
)

_COPYRIGHT_STATEMENT = re.compile(
    r"[Cc]opyright(?! notice| and related rights)"
)

_SPDX_TOKEN = re.compile(r"[()]|[^\s()]+")
_SPDX_IDENTIFIER = re.compile(r"[A-Za-z0-9.:-]+\+?")
_SPDX_OPERATORS = frozenset({"AND", "OR", "WITH"})

_REPOSITORY_SHORTHAND = re.compile(
    r"(?:(github|gitlab|bitbucket):)?([\w.-]+/[\w.-]+)"
)
_REPOSITORY_HOSTS = {
    "github": "github.com",
    "gitlab": "gitlab.com",
    "bitbucket": "bitbucket.org",
}
_GITHUB_ADDRESS = re.compile(
    r"(?:git\+ssh://git@|git\+https://|git://|git@)github\.com[/:]"
)
_GITHUB_FOLDER = re.compile(
    r"(https://github\.com/[^/]+/[^/]+)/tree/([^/]+)(?:/.*)?"
)


class UnattributableClosureError(Exception): ...


class _UnattributablePackageError(Exception): ...


@dataclasses.dataclass(frozen=True)
class Attribution:
    name: str
    version: str
    licence: str
    repository: str | None
    copyright_line: str | None
    text: str


@dataclasses.dataclass(frozen=True)
class _InstalledPackage:
    directory: Path
    manifest: Mapping[str, Any]

    @classmethod
    def at(cls, directory: Path) -> _InstalledPackage:
        try:
            manifest = json.loads((directory / "package.json").read_bytes())
        except ValueError as error:
            raise _malformed_manifest(directory) from error
        if not isinstance(manifest, dict) or not all(
            isinstance(manifest.get(field, {}), dict)
            for field in _DEPENDENCY_FIELDS
        ):
            raise _malformed_manifest(directory)
        package = cls(directory, manifest)
        if not all(
            isinstance(name, str) for name in package._bundled_dependencies()
        ):
            raise _malformed_manifest(directory)
        return package

    @property
    def label(self) -> str:
        return f"{self.manifest.get('name')}@{self.manifest.get('version')}"

    @property
    def is_our_own(self) -> bool:
        return bool(self.manifest.get("private")) and (
            self.directory.is_symlink()
        )

    def optional_dependencies(self) -> set[str]:
        peers = self.manifest.get("peerDependenciesMeta", {})
        return {
            *self.manifest.get("optionalDependencies", {}),
            *(name for name, meta in peers.items() if meta.get("optional")),
        }

    def dependencies(self) -> set[str]:
        return {
            *self.manifest.get("dependencies", {}),
            *self.manifest.get("optionalDependencies", {}),
            *self.manifest.get("peerDependencies", {}),
            *self._bundled_dependencies(),
        }

    def _bundled_dependencies(self) -> list[str]:
        bundled = self.manifest.get(
            "bundleDependencies", self.manifest.get("bundledDependencies")
        )
        return bundled if isinstance(bundled, list) else []


def _malformed_manifest(directory: Path) -> _UnattributablePackageError:
    return _UnattributablePackageError(
        f"{directory}: its package.json is malformed"
    )


def production_attributions(
    project: Path, accepted_licences: frozenset[str]
) -> list[Attribution]:
    """Attribute every third-party package `project` installs for production.

    A package that cannot be attributed in full fails the whole closure: its
    licence is missing, unreadable or not accepted, its licence text is
    missing, or it is required but not installed.
    """
    problems: list[str] = []
    attributions: dict[str, Attribution] = {}
    for package in _production_closure(project, problems):
        if package.is_our_own:
            continue
        try:
            attribution = _attribute(package, accepted_licences)
        except _UnattributablePackageError as problem:
            problems.append(str(problem))
            continue
        attributions.setdefault(package.label, attribution)
    if problems:
        raise UnattributableClosureError("\n".join(sorted(set(problems))))
    return [attributions[label] for label in sorted(attributions)]


def _production_closure(
    project: Path, problems: list[str]
) -> Iterator[_InstalledPackage]:
    try:
        root = _InstalledPackage.at(project)
    except _UnattributablePackageError as problem:
        problems.append(str(problem))
        return
    visited = {project.resolve()}
    waiting = [root]
    while waiting:
        dependent = waiting.pop()
        for name in sorted(dependent.dependencies()):
            if not _PACKAGE_NAME.fullmatch(name):
                problems.append(
                    f"{name}: needed by {dependent.label} but is no package "
                    "name"
                )
                continue
            directory = _resolve(name, dependent.directory, project)
            if directory is None:
                if name not in dependent.optional_dependencies():
                    problems.append(
                        f"{name}: needed by {dependent.label} but not installed"
                    )
                continue
            if directory.resolve() in visited:
                continue
            visited.add(directory.resolve())
            try:
                package = _InstalledPackage.at(directory)
            except _UnattributablePackageError as problem:
                problems.append(str(problem))
                continue
            waiting.append(package)
            yield package


def _resolve(name: str, dependent: Path, project: Path) -> Path | None:
    for folder in (dependent, *dependent.parents):
        candidate = folder / "node_modules" / name
        if (candidate / "package.json").is_file():
            return candidate
        if folder == project:
            break
    return None


def _attribute(
    package: _InstalledPackage, accepted_licences: frozenset[str]
) -> Attribution:
    for field in ("name", "version"):
        if not package.manifest.get(field):
            raise _UnattributablePackageError(
                f"{package.directory}: has no {field}"
            )
    declared = _declared_licences(package)
    for expression in declared:
        _require_accepted(package, expression, accepted_licences)
    texts = _licence_texts(package)
    return Attribution(
        name=package.manifest["name"],
        version=package.manifest["version"],
        licence=", ".join(declared),
        repository=_repository(package.manifest.get("repository")),
        copyright_line=_copyright_line(texts),
        text="\n\n".join(texts),
    )


def _declared_licences(package: _InstalledPackage) -> list[str]:
    field = package.manifest.get("license") or package.manifest.get("licenses")
    entries = field if isinstance(field, list) else [field]
    declared = [
        entry.get("type") if isinstance(entry, dict) else entry
        for entry in entries
    ]
    expressions = [
        entry for entry in declared if isinstance(entry, str) and entry.strip()
    ]
    if not expressions or len(expressions) != len(entries):
        raise _UnattributablePackageError(
            f"{package.label}: declares no licence that can be read"
        )
    return expressions


def _require_accepted(
    package: _InstalledPackage,
    expression: str,
    accepted_licences: frozenset[str],
) -> None:
    try:
        accepted = _SpdxExpression(expression).allows(accepted_licences)
    except ValueError as error:
        raise _UnattributablePackageError(
            f"{package.label}: licence {expression!r} is not an SPDX expression"
        ) from error
    if not accepted:
        raise _UnattributablePackageError(
            f"{package.label}: licence {expression!r} is not accepted"
        )


class _SpdxExpression:
    def __init__(self, expression: str) -> None:
        self._remaining = _SPDX_TOKEN.findall(expression)

    def allows(self, accepted_licences: frozenset[str]) -> bool:
        allowed = self._any_of(accepted_licences)
        if self._remaining:
            raise ValueError(f"unexpected {self._remaining[0]}")
        return allowed

    def _any_of(self, accepted: frozenset[str]) -> bool:
        allowed = self._all_of(accepted)
        while self._take("OR"):
            allowed = self._all_of(accepted) or allowed
        return allowed

    def _all_of(self, accepted: frozenset[str]) -> bool:
        allowed = self._licence(accepted)
        while self._take("AND"):
            allowed = self._licence(accepted) and allowed
        return allowed

    def _licence(self, accepted: frozenset[str]) -> bool:
        if self._take("("):
            allowed = self._any_of(accepted)
            if not self._take(")"):
                raise ValueError("unclosed parenthesis")
            return allowed
        licence = self._identifier()
        if self._take("WITH"):
            licence = f"{licence} WITH {self._identifier()}"
        return licence in accepted

    def _take(self, token: str) -> bool:
        if self._remaining[:1] != [token]:
            return False
        self._remaining.pop(0)
        return True

    def _identifier(self) -> str:
        token = self._remaining.pop(0) if self._remaining else ""
        if token in _SPDX_OPERATORS or not _SPDX_IDENTIFIER.fullmatch(token):
            raise ValueError(f"expected a licence, found {token!r}")
        return token


def _licence_texts(package: _InstalledPackage) -> list[str]:
    try:
        licences = _texts_of_files_named(_LICENCE_FILE, package.directory)
        notices = _texts_of_files_named(_NOTICE_FILE, package.directory)
    except UnicodeDecodeError as error:
        raise _UnattributablePackageError(
            f"{package.label}: has a licence text that is not UTF-8"
        ) from error
    if not licences:
        raise _UnattributablePackageError(
            f"{package.label}: ships no licence text"
        )
    return licences + notices


def _texts_of_files_named(
    pattern: re.Pattern[str], directory: Path
) -> list[str]:
    named = sorted(
        (path for path in directory.iterdir() if pattern.fullmatch(path.name)),
        key=lambda path: (path.name.casefold(), path.name),
    )
    texts = (
        file.read_text(encoding="utf-8-sig").strip()
        for path in named
        for file in _files_of(path)
    )
    return [text for text in texts if text]


def _files_of(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(
            file
            for file in path.rglob("*")
            if file.is_file() and _TEXT_FILE.fullmatch(file.name)
        )
    if path.is_file() and path.suffix.lower() not in _CODE_SUFFIXES:
        return [path]
    return []


def _copyright_line(texts: list[str]) -> str | None:
    statements = dict.fromkeys(
        paragraph.replace("\n", ". ").strip()
        for text in texts
        for paragraph in text.split("\n\n")
        if _COPYRIGHT_STATEMENT.match(paragraph)
    )
    return "; ".join(statements) or None


def _repository(field: object) -> str | None:
    declared = field.get("url") if isinstance(field, dict) else field
    if not isinstance(declared, str) or not declared:
        return None
    if shorthand := _REPOSITORY_SHORTHAND.fullmatch(declared):
        host = _REPOSITORY_HOSTS[shorthand[1] or "github"]
        return f"https://{host}/{shorthand[2]}"
    if folder := _GITHUB_FOLDER.fullmatch(declared):
        return f"{folder[1]}.git#{folder[2]}"
    address = _GITHUB_ADDRESS.sub("https://github.com/", declared)
    return address.removesuffix(".git")
