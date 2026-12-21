import ast
import dataclasses
import posixpath
from collections.abc import Iterator, Mapping
from pathlib import Path

from tasks.shared.dev_builds import DEV_BUILD_NAMES
from tasks.shared.sources import walk_files

_REPOSITORY = "."

_ROOTED_NAMES: Mapping[str, str] = {
    "REPO_ROOT": _REPOSITORY,
    "_REPO_ROOT": _REPOSITORY,
    "REPO": _REPOSITORY,
    "_REPO": _REPOSITORY,
    "CLI_DIR": "cli",
    "CLI_TARGET_DIR": "cli/target",
}
_ROOT_FINDERS: Mapping[str, str] = {"repo_root": _REPOSITORY}
_THIS_MODULE = "__file__"
_PATH_TYPES = frozenset({"Path", "PurePath", "PosixPath", "PurePosixPath"})
_SAME_PATH_METHODS = frozenset({"resolve", "absolute"})
_STRING_CONVERSIONS = frozenset({"str", "fspath"})

_RUNTIME_VALUE = "\0"

_CARGO_OUTPUT_DIRECTORY = ["target", "debug"]
_OUTPUT_PATH_MAPPING = "cargo_output_path"

_CLAIM_HELPERS = frozenset(
    {"tests/support/artefacts.py", "tests/support/claimed_copies.py"}
)
_GUARD_FIXTURES = "tests/unit/tasks/fixtures/"

_SCANNED_TREES = ("tests", "tasks/test")
_MINIMUM_SCANNED = 200

_NEW_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)

type Aliases = Mapping[str, str]
type Function = ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda


class TooFewSourcesScannedError(Exception):
    def __init__(self, scanned: int) -> None:
        super().__init__(
            f"only {scanned} Python sources found under "
            f"{' and '.join(_SCANNED_TREES)} (expected at least "
            f"{_MINIMUM_SCANNED}): scope discovery is broken"
        )


@dataclasses.dataclass(frozen=True, order=True)
class CargoOutputReader:
    path: str
    line: int


def cargo_output_readers(
    source: str,
    path: str,
    dev_build_names: frozenset[str] = DEV_BUILD_NAMES,
) -> list[CargoOutputReader]:
    if path in _CLAIM_HELPERS or path.startswith(_GUARD_FIXTURES):
        return []
    module = ast.parse(source)
    scan = _ReaderScan(dev_build_names)
    scan.visit_scope(
        module.body, _aliases_in(module.body, {_THIS_MODULE: path})
    )
    return sorted(CargoOutputReader(path, line) for line in scan.lines)


def cargo_output_readers_in(repo: Path) -> list[CargoOutputReader]:
    sources = [
        relative
        for tree in _SCANNED_TREES
        for relative in walk_files(repo, tree)
        if relative.endswith(".py")
    ]
    if len(sources) < _MINIMUM_SCANNED:
        raise TooFewSourcesScannedError(len(sources))
    return sorted(
        reader
        for relative in sources
        for reader in cargo_output_readers(
            (repo / relative).read_text(), relative
        )
    )


class _ReaderScan:
    def __init__(self, dev_build_names: frozenset[str]) -> None:
        self._dev_build_names = dev_build_names
        self.lines: list[int] = []

    def visit_scope(self, body: list[ast.stmt], aliases: Aliases) -> None:
        for statement in body:
            aliases = _aliases_in([statement], aliases)
            self._visit(statement, aliases)
            aliases = _rebound_by(statement, aliases)

    def _visit(self, node: ast.AST, aliases: Aliases) -> None:
        match node:
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                self._visit_function(node, aliases)
            case ast.Lambda():
                self._visit(node.body, _without_parameters(node, aliases))
            case ast.ClassDef():
                self._visit_class(node, aliases)
            case ast.expr() if self._is_reader(node, aliases):
                self.lines.append(node.lineno)
            case _:
                self._visit_children(node, aliases)

    def _visit_children(self, node: ast.AST, aliases: Aliases) -> None:
        for _, value in ast.iter_fields(node):
            if _is_a_block(value):
                self.visit_scope(value, aliases)
            elif isinstance(value, list):
                for child in value:
                    if isinstance(child, ast.AST):
                        self._visit(child, aliases)
            elif isinstance(value, ast.AST):
                self._visit(value, aliases)

    def _visit_function(
        self, function: ast.FunctionDef | ast.AsyncFunctionDef, aliases: Aliases
    ) -> None:
        for header in (*function.decorator_list, function.args):
            self._visit(header, aliases)
        self.visit_scope(
            function.body,
            _aliases_in(function.body, _without_parameters(function, aliases)),
        )

    def _visit_class(self, cls: ast.ClassDef, aliases: Aliases) -> None:
        for header in (*cls.decorator_list, *cls.bases, *cls.keywords):
            self._visit(header, aliases)
        class_aliases = _aliases_in(cls.body, aliases)
        for statement in cls.body:
            self._visit(
                statement,
                aliases
                if isinstance(statement, _NEW_SCOPES)
                else class_aliases,
            )

    def _is_reader(self, node: ast.expr, aliases: Aliases) -> bool:
        return (
            _names_the_output_path_mapping(node)
            or _builds_a_toolchain_at_the_repository(node, aliases)
            or self._may_be_a_dev_build_binary(_constructed_path(node, aliases))
        )

    def _may_be_a_dev_build_binary(self, path: str | None) -> bool:
        if path is None:
            return False
        *directory, binary = posixpath.normpath(path).split("/")
        return (
            directory[-2:] == _CARGO_OUTPUT_DIRECTORY
            and not any(_RUNTIME_VALUE in segment for segment in directory)
            and (binary in self._dev_build_names or _RUNTIME_VALUE in binary)
        )


def _names_the_output_path_mapping(node: ast.expr) -> bool:
    match node:
        case ast.Name(id=name) | ast.Attribute(attr=name):
            return name == _OUTPUT_PATH_MAPPING
    return False


def _builds_a_toolchain_at_the_repository(
    node: ast.expr, aliases: Aliases
) -> bool:
    match node:
        case ast.Call(
            func=ast.Attribute(
                value=ast.Name(id="Toolchain")
                | ast.Attribute(attr="Toolchain"),
                attr="debug",
            ),
            args=arguments,
            keywords=keywords,
        ):
            return any(
                _is_the_repository(_rooted_path(argument, aliases))
                for argument in (*arguments, *(k.value for k in keywords))
            )
    return False


def _is_the_repository(path: str | None) -> bool:
    return path is not None and posixpath.normpath(path) == _REPOSITORY


def _rooted_path(node: ast.expr, aliases: Aliases) -> str | None:
    match node:
        case ast.Name(id=name) if name in aliases:
            return aliases[name]
        case ast.Name(id=name) | ast.Attribute(attr=name) if (
            name in _ROOTED_NAMES
        ):
            return _ROOTED_NAMES[name]
        case ast.Call(
            func=ast.Name(id=name) | ast.Attribute(attr=name),
            args=[],
            keywords=[],
        ) if name in _ROOT_FINDERS:
            return _ROOT_FINDERS[name]
    return _constructed_path(node, aliases)


def _constructed_path(node: ast.expr, aliases: Aliases) -> str | None:
    match node:
        case ast.BinOp(left=base, op=ast.Div(), right=rest):
            return _joined(_rooted_path(base, aliases), [rest])
        case ast.BinOp(left=base, op=ast.Add(), right=rest):
            return _concatenated(_rooted_path(base, aliases), [rest])
        case ast.Call(
            func=ast.Attribute(
                value=ast.Attribute(value=ast.Name(id="os"), attr="path"),
                attr="join",
            ),
            args=[base, _, *_],
            keywords=[],
        ):
            return _joined(_rooted_path(base, aliases), node.args[1:])
        case ast.Call(
            func=ast.Attribute(value=base, attr="joinpath"),
            args=rest,
            keywords=[],
        ):
            return _joined(_rooted_path(base, aliases), rest)
        case ast.Call(
            func=ast.Name(id=name) | ast.Attribute(attr=name),
            args=[base, *rest],
            keywords=[],
        ) if name in _PATH_TYPES:
            return _joined(_rooted_path(base, aliases), rest)
        case ast.JoinedStr(values=[ast.FormattedValue(value=base), _, *_]):
            return _concatenated(_rooted_path(base, aliases), node.values[1:])
    return _converted_or_ascended_path(node, aliases)


def _converted_or_ascended_path(node: ast.expr, aliases: Aliases) -> str | None:
    match node:
        case ast.Call(
            func=ast.Name(id=name) | ast.Attribute(attr=name),
            args=[base],
            keywords=[],
        ) if name in _STRING_CONVERSIONS:
            return _rooted_path(base, aliases)
        case ast.Call(
            func=ast.Attribute(value=base, attr=name), args=[], keywords=[]
        ) if name in _SAME_PATH_METHODS:
            return _rooted_path(base, aliases)
        case ast.Attribute(value=base, attr="parent"):
            return _ascended(_rooted_path(base, aliases), 1)
        case ast.Subscript(
            value=ast.Attribute(value=base, attr="parents"),
            slice=ast.Constant(value=int() as level),
        ):
            return _ascended(_rooted_path(base, aliases), level + 1)
    return None


def _spelled(node: ast.expr) -> str:
    match node:
        case ast.Constant(value=str() as text):
            return text
    return _RUNTIME_VALUE


def _joined(base: str | None, rest: list[ast.expr]) -> str | None:
    if base is None:
        return None
    return posixpath.normpath("/".join((base, *map(_spelled, rest))))


def _concatenated(base: str | None, rest: list[ast.expr]) -> str | None:
    if base is None:
        return None
    return base + "".join(map(_spelled, rest))


def _ascended(base: str | None, levels: int) -> str | None:
    if base is None:
        return None
    return posixpath.normpath(posixpath.join(base, *[".."] * levels))


def _aliases_in(body: list[ast.stmt], inherited: Aliases) -> Aliases:
    aliases = dict(inherited)
    for name, value in _simple_assignments(body):
        if (path := _rooted_path(value, aliases)) is not None:
            aliases[name] = path
    return aliases


def _rebound_by(statement: ast.stmt, aliases: Aliases) -> Aliases:
    match statement:
        case ast.Assign() | ast.AnnAssign() if (
            name := _single_name(statement)
        ) is not None and statement.value is not None:
            rebound = {
                alias: path for alias, path in aliases.items() if alias != name
            }
            if (path := _rooted_path(statement.value, aliases)) is not None:
                rebound[name] = path
            return rebound
    return aliases


def _is_a_block(value: object) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, ast.stmt) for item in value)
    )


def _simple_assignments(
    body: list[ast.stmt],
) -> list[tuple[str, ast.expr]]:
    assignments = [
        assignment
        for statement in body
        for assignment in _assignments_outside_new_scopes(statement)
    ]
    return [
        (name, assignment.value)
        for assignment in sorted(assignments, key=lambda node: node.lineno)
        if isinstance(name := _single_name(assignment), str)
        and assignment.value is not None
    ]


def _single_name(assignment: ast.Assign | ast.AnnAssign) -> str | None:
    match assignment:
        case (
            ast.Assign(targets=[ast.Name(id=name)])
            | ast.AnnAssign(target=ast.Name(id=name))
        ):
            return name
    return None


def _assignments_outside_new_scopes(
    node: ast.AST,
) -> Iterator[ast.Assign | ast.AnnAssign]:
    if isinstance(node, _NEW_SCOPES):
        return
    if isinstance(node, ast.Assign | ast.AnnAssign):
        yield node
    for child in ast.iter_child_nodes(node):
        yield from _assignments_outside_new_scopes(child)


def _without_parameters(function: Function, aliases: Aliases) -> Aliases:
    signature = function.args
    parameters = {
        parameter.arg
        for parameter in (
            *signature.posonlyargs,
            *signature.args,
            *signature.kwonlyargs,
            *filter(None, (signature.vararg, signature.kwarg)),
        )
    }
    return {
        name: path for name, path in aliases.items() if name not in parameters
    }
