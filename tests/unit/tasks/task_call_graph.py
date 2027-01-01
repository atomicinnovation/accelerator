import ast
import dataclasses
import functools
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Self

from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.mise_task_graph import invoke_body
from tests.unit.tasks.module_syntax import (
    forgotten_with_per_source_memos,
    per_source,
    syntax_nodes,
    syntax_tree,
)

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
        modules = _modules(root)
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


@dataclasses.dataclass(frozen=True, order=True)
class Function:
    module: str
    name: str


RUN_CARGO = Function("tasks.shared.cargo", "run_cargo")
ANNOTATE = Function("tasks.shared.workflow_annotations", "annotate")


@dataclasses.dataclass(frozen=True)
class CallGraph:
    """The module-level functions each `tasks` function references.

    A reference is followed when it names a function of the same module, a
    name imported from a `tasks` module or an attribute of an imported
    `tasks` module, whether it is called or passed as a value. A reference
    through any other object, such as a dict of callables, is not.
    """

    references: Mapping[Function, frozenset[Function]]

    @classmethod
    def of(cls, root: Path) -> Self:
        namespaces = {
            module: _Namespace.of(module, path)
            for module, path in _modules(root).items()
        }
        resolver = _Resolver(namespaces)
        return cls(
            {
                Function(module, name): frozenset(
                    resolver.references_in(module, definition)
                )
                for module, namespace in namespaces.items()
                for name, definition in namespace.functions.items()
            }
        )

    def reaches(self, start: Function, target: Function) -> bool:
        seen = {start}
        pending = [start]
        while pending:
            function = pending.pop()
            if function == target:
                return True
            for referenced in self.references.get(function, frozenset()):
                if referenced not in seen:
                    seen.add(referenced)
                    pending.append(referenced)
        return False


@forgotten_with_per_source_memos
@functools.cache
def call_graph(root: Path) -> CallGraph:
    return CallGraph.of(root)


def reaches_run_cargo(task: str) -> bool:
    return _task_reaches(task, RUN_CARGO)


def reaches_annotate(task: str) -> bool:
    return _task_reaches(task, ANNOTATE)


def _task_reaches(task: str, target: Function) -> bool:
    body = invoke_body(task)
    return body is not None and call_graph(REPO_ROOT).reaches(
        Function(body.__module__, body.__name__), target
    )


type _Definition = ast.FunctionDef | ast.AsyncFunctionDef


@dataclasses.dataclass(frozen=True)
class _Namespace:
    functions: Mapping[str, _Definition]
    bindings: Mapping[str, str]

    @classmethod
    def of(cls, module: str, path: Path) -> Self:
        tree = syntax_tree(path.read_text())
        package = _package_of(module, path)
        return cls(
            functions={
                node.name: node
                for node in tree.body
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            },
            bindings=dict(_bindings(tree, package)),
        )


def _bindings(tree: ast.Module, package: str) -> Iterator[tuple[str, str]]:
    for node in tree.body:
        match node:
            case ast.Import(names=names):
                for alias in names:
                    if alias.asname is not None:
                        yield alias.asname, alias.name
                    else:
                        head = alias.name.partition(".")[0]
                        yield head, head
            case ast.ImportFrom(module=named, names=names, level=level):
                base = _absolute(named, level, package)
                if base.partition(".")[0] == _PACKAGE:
                    for alias in names:
                        yield alias.asname or alias.name, f"{base}.{alias.name}"


@dataclasses.dataclass(frozen=True)
class _Resolver:
    namespaces: Mapping[str, _Namespace]

    def references_in(
        self, module: str, definition: _Definition
    ) -> Iterator[Function]:
        for node in ast.walk(definition):
            dotted = _dotted(node)
            if dotted is None:
                continue
            head, _, rest = dotted.partition(".")
            namespace = self.namespaces[module]
            if head in namespace.functions and not rest:
                yield Function(module, head)
            elif head in namespace.bindings:
                bound = namespace.bindings[head]
                function = self._function(f"{bound}.{rest}" if rest else bound)
                if function is not None:
                    yield function

    def _function(
        self, dotted: str, seen: frozenset[str] = frozenset()
    ) -> Function | None:
        module, _, name = dotted.rpartition(".")
        namespace = self.namespaces.get(module)
        if namespace is None or dotted in seen:
            return None
        if name in namespace.functions:
            return Function(module, name)
        if name in namespace.bindings:
            return self._function(namespace.bindings[name], seen | {dotted})
        return None


def _dotted(node: ast.AST) -> str | None:
    match node:
        case ast.Name(id=name):
            return name
        case ast.Attribute(value=value, attr=attribute):
            base = _dotted(value)
            return None if base is None else f"{base}.{attribute}"
    return None


def _modules(root: Path) -> dict[str, Path]:
    return {
        _module_name(path.relative_to(root)): path
        for path in sorted((root / _PACKAGE).rglob("*.py"))
    }


def _module_name(relative: Path) -> str:
    parts = relative.with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


@dataclasses.dataclass(frozen=True)
class _ModuleImport:
    names: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class _FromImport:
    module: str | None
    level: int
    names: tuple[str, ...]


type _ImportStatement = _ModuleImport | _FromImport


@per_source
def _import_statements(source: str) -> tuple[_ImportStatement, ...]:
    statements: list[_ImportStatement] = []
    for node in syntax_nodes(source):
        match node:
            case ast.Import(names=names):
                statements.append(
                    _ModuleImport(tuple(alias.name for alias in names))
                )
            case ast.ImportFrom(module=named, names=names, level=level):
                statements.append(
                    _FromImport(
                        named, level, tuple(alias.name for alias in names)
                    )
                )
    return tuple(statements)


def _imported(
    module: str, path: Path, modules: Mapping[str, Path]
) -> Iterator[str]:
    package = _package_of(module, path)
    for statement in _import_statements(path.read_text()):
        match statement:
            case _ModuleImport(names=names):
                for name in names:
                    yield from _with_packages(name, modules)
            case _FromImport(module=named, level=level, names=names):
                base = _absolute(named, level, package)
                yield from _with_packages(base, modules)
                for name in names:
                    yield from _with_packages(f"{base}.{name}", modules)


def _package_of(module: str, path: Path) -> str:
    return module if path.name == "__init__.py" else module.rpartition(".")[0]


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
