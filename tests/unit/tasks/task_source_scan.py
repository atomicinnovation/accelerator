import ast
import dataclasses
import re
from collections.abc import Iterator, Mapping

_BUILD_ENVIRONMENT_PARSER = "parse_build_environment"
_COMPILING_SUBCOMMAND = (
    r"(?:build|check|clippy|test|zigbuild|pup|public-api"
    r"|nextest\s+(?:run|list)|llvm-cov\s+(?:nextest|test|run))"
)
_COMPILING_CARGO_CALL = re.compile(
    rf"^cargo(?:\s+\+\S+)?\s+{_COMPILING_SUBCOMMAND}(?=\s|$)"
)
_VERSION_PROBE = "--version"
_INTERPOLATION = "{}"


@dataclasses.dataclass(frozen=True)
class EnvironmentAssignment:
    variable: str
    line: int


def environment_assignments(source: str) -> list[EnvironmentAssignment]:
    tree = ast.parse(source)
    constants = _module_string_constants(tree)
    return [
        EnvironmentAssignment(variable, node.lineno)
        for node, name in _assigned_names(tree)
        if (variable := _string_value(name, constants)) is not None
    ]


def build_environment_merges(source: str) -> list[int]:
    return sorted(
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and _called_name(node) == _BUILD_ENVIRONMENT_PARSER
    )


@dataclasses.dataclass(frozen=True)
class CargoInvocation:
    text: str
    line: int


def cargo_invocations(source: str) -> list[CargoInvocation]:
    tree = ast.parse(source)
    not_invocations = _docstrings(tree) | _f_string_parts(tree)
    return sorted(
        (
            CargoInvocation(text, node.lineno)
            for node in ast.walk(tree)
            if node not in not_invocations
            and (text := _invocation_text(node)) is not None
            and _COMPILING_CARGO_CALL.match(text)
            and _VERSION_PROBE not in text.split()
        ),
        key=lambda invocation: invocation.line,
    )


def _docstrings(tree: ast.Module) -> set[ast.AST]:
    return {
        body[0].value
        for node in ast.walk(tree)
        if isinstance(
            node,
            ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
        )
        and (body := node.body)
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
    }


def _f_string_parts(tree: ast.Module) -> set[ast.AST]:
    return {
        part
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        for part in node.values
    }


def _invocation_text(node: ast.AST) -> str | None:
    match node:
        case ast.Constant(value=str() as value):
            return value
        case ast.JoinedStr(values=values):
            return "".join(
                part.value if isinstance(part, ast.Constant) else _INTERPOLATION
                for part in values
            )
        case ast.Tuple(elts=elements) | ast.List(elts=elements):
            words = [
                element.value
                for element in elements
                if isinstance(element, ast.Constant)
                and isinstance(element.value, str)
            ]
            if words[:1] == ["cargo"]:
                return " ".join(words)
    return None


def _assigned_names(tree: ast.Module) -> Iterator[tuple[ast.AST, ast.AST]]:
    for node in ast.walk(tree):
        match node:
            case ast.Dict(keys=keys):
                yield from ((node, key) for key in keys if key is not None)
            case ast.Call(func=ast.Name(id="dict"), keywords=keywords):
                yield from (
                    (node, ast.Constant(keyword.arg))
                    for keyword in keywords
                    if keyword.arg is not None
                )
            case ast.Call(
                func=ast.Attribute(attr="setdefault"), args=[name, *_]
            ):
                yield node, name
            case ast.Assign(targets=targets):
                yield from (
                    (node, target.slice)
                    for target in targets
                    if isinstance(target, ast.Subscript)
                    and _is_environ(target.value)
                )


def _is_environ(node: ast.expr) -> bool:
    match node:
        case ast.Attribute(value=ast.Name(id="os"), attr="environ"):
            return True
        case ast.Name(id="environ"):
            return True
    return False


def _called_name(call: ast.Call) -> str | None:
    match call.func:
        case ast.Name(id=name) | ast.Attribute(attr=name):
            return name
    return None


def _module_string_constants(tree: ast.Module) -> Mapping[str, str]:
    return {
        target.id: statement.value.value
        for statement in tree.body
        if isinstance(statement, ast.Assign)
        and isinstance(statement.value, ast.Constant)
        and isinstance(statement.value.value, str)
        for target in statement.targets
        if isinstance(target, ast.Name)
    }


def _string_value(node: ast.AST, constants: Mapping[str, str]) -> str | None:
    match node:
        case ast.Constant(value=str() as value):
            return value
        case ast.Name(id=name):
            return constants.get(name)
    return None
