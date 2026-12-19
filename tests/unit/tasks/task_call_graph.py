import ast
import dataclasses
import functools
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Self

_PACKAGE = "tasks"


@dataclasses.dataclass(frozen=True)
class ImportGraph:
    """Static imports between the `tasks` modules.

    The `tasks` package itself is never an edge's end: it imports every
    module to build the invoke collection, so following it would make
    every module reach every other.
    """

    imports: Mapping[str, frozenset[str]]

    @classmethod
    def of(cls, root: Path) -> Self:
        modules = {
            _module_name(path.relative_to(root)): path
            for path in sorted((root / _PACKAGE).rglob("*.py"))
        }
        return cls(
            {
                module: frozenset(_imported(module, path, modules))
                for module, path in modules.items()
            }
        )

    def modules_imported_by(self, module: str) -> frozenset[str]:
        reached: set[str] = set()
        pending = [module]
        while pending:
            for imported in self.imports.get(pending.pop(), frozenset()):
                if imported not in reached:
                    reached.add(imported)
                    pending.append(imported)
        return frozenset(reached)


@functools.cache
def import_graph(root: Path) -> ImportGraph:
    return ImportGraph.of(root)


def _module_name(relative: Path) -> str:
    parts = relative.with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imported(
    module: str, path: Path, modules: Mapping[str, Path]
) -> Iterator[str]:
    package = (
        module if path.name == "__init__.py" else module.rpartition(".")[0]
    )
    for node in ast.walk(ast.parse(path.read_text())):
        match node:
            case ast.Import(names=names):
                for alias in names:
                    yield from _with_packages(alias.name, modules)
            case ast.ImportFrom(module=named, names=names, level=level):
                base = _absolute(named, level, package)
                yield from _with_packages(base, modules)
                for alias in names:
                    yield from _with_packages(f"{base}.{alias.name}", modules)


def _absolute(named: str | None, level: int, package: str) -> str:
    if level == 0:
        return named or ""
    parts = package.split(".")
    anchor = ".".join(parts[: len(parts) - (level - 1)])
    return f"{anchor}.{named}" if named else anchor


def _with_packages(name: str, modules: Mapping[str, Path]) -> Iterator[str]:
    parts = name.split(".")
    for end in range(2, len(parts) + 1):
        candidate = ".".join(parts[:end])
        if candidate in modules:
            yield candidate
