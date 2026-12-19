import ast
import dataclasses
from collections.abc import Iterator, Mapping

_BUILD_ENVIRONMENT_PARSER = "parse_build_environment"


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
