import ast
import dataclasses
import itertools
import re
import shlex
from collections.abc import Iterator, Mapping, Sequence

from tests.unit.tasks.module_syntax import per_source, syntax_nodes, syntax_tree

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
    return list(_environment_assignments(source))


@per_source
def _environment_assignments(
    source: str,
) -> tuple[EnvironmentAssignment, ...]:
    nodes = syntax_nodes(source)
    constants = _module_string_constants(syntax_tree(source))
    return tuple(
        EnvironmentAssignment(variable, node.lineno)
        for node, name in _assigned_names(nodes)
        if (variable := _string_value(name, constants)) is not None
    )


def build_environment_merges(source: str) -> list[int]:
    return list(_build_environment_merges(source))


@per_source
def _build_environment_merges(source: str) -> tuple[int, ...]:
    return tuple(
        sorted(
            node.lineno
            for node in syntax_nodes(source)
            if isinstance(node, ast.Call)
            and _called_name(node) == _BUILD_ENVIRONMENT_PARSER
        )
    )


@dataclasses.dataclass(frozen=True)
class CargoInvocation:
    text: str
    line: int


def cargo_invocations(source: str) -> list[CargoInvocation]:
    return list(_cargo_invocations(source))


@per_source
def _cargo_invocations(source: str) -> tuple[CargoInvocation, ...]:
    nodes = syntax_nodes(source)
    not_invocations = _docstrings(nodes) | _f_string_parts(nodes)
    return tuple(
        sorted(
            (
                CargoInvocation(text, node.lineno)
                for node in nodes
                if node not in not_invocations
                and (text := _invocation_text(node)) is not None
                and _COMPILING_CARGO_CALL.match(text)
                and _VERSION_PROBE not in text.split()
            ),
            key=lambda invocation: invocation.line,
        )
    )


def _docstrings(nodes: Sequence[ast.AST]) -> set[ast.AST]:
    return {
        body[0].value
        for node in nodes
        if isinstance(
            node,
            ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
        )
        and (body := node.body)
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
    }


def _f_string_parts(nodes: Sequence[ast.AST]) -> set[ast.AST]:
    return {
        part
        for node in nodes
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


def _assigned_names(
    nodes: Sequence[ast.AST],
) -> Iterator[tuple[ast.AST, ast.AST]]:
    for node in nodes:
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


_CONFIG_FLAG = "--config"
_JOINED_CONFIG_FLAG = f"{_CONFIG_FLAG}="
_NO_VALUE = "no value follows --config"
_FLAG_LOOKUPS = frozenset({"count", "endswith", "index", "startswith"})


@dataclasses.dataclass(frozen=True)
class LiteralWord:
    text: str


@dataclasses.dataclass(frozen=True)
class InterpolatedWord:
    text: str


@dataclasses.dataclass(frozen=True)
class SourceWord:
    source: str


type Word = LiteralWord | InterpolatedWord | SourceWord


@dataclasses.dataclass(frozen=True)
class CommandWords:
    words: tuple[Word, ...]

    def passes(self, flag: str, word: Word) -> bool:
        return word in self.values_of(flag)

    def values_of(self, flag: str) -> tuple[Word, ...]:
        return tuple(
            following
            for word, following in itertools.pairwise(self.words)
            if word == LiteralWord(flag)
        )

    def contains(self, word: Word) -> bool:
        return word in self.words

    def words_starting(self, prefix: str) -> tuple[LiteralWord, ...]:
        return tuple(
            word
            for word in self.words
            if isinstance(word, LiteralWord) and word.text.startswith(prefix)
        )


@dataclasses.dataclass(frozen=True)
class TomlSetting:
    text: str
    key: tuple[str, ...]

    @property
    def table(self) -> str:
        return self.key[0]


@dataclasses.dataclass(frozen=True)
class ConfigFilePath:
    text: str


@dataclasses.dataclass(frozen=True)
class UnreadableValue:
    source: str


type ConfigValue = TomlSetting | ConfigFilePath | UnreadableValue


@dataclasses.dataclass(frozen=True)
class ConfigOverride:
    value: ConfigValue
    line: int
    command: CommandWords


def config_overrides(source: str) -> list[ConfigOverride]:
    return list(_config_overrides(source))


@per_source
def _config_overrides(source: str) -> tuple[ConfigOverride, ...]:
    nodes = syntax_nodes(source)
    constants = _module_string_constants(syntax_tree(source))
    read: set[ast.AST] = _docstrings(nodes) | _f_string_parts(nodes)
    overrides = [
        *_overrides_in_argument_sequences(nodes, constants, read),
        *_overrides_in_call_arguments(nodes, constants, read),
        *_overrides_in_command_strings(nodes, read),
    ]
    return tuple(sorted(overrides, key=lambda override: override.line))


@dataclasses.dataclass(frozen=True)
class _Item:
    word: Word
    node: ast.expr


def _overrides_in_argument_sequences(
    nodes: Sequence[ast.AST], constants: Mapping[str, str], read: set[ast.AST]
) -> Iterator[ConfigOverride]:
    for node in nodes:
        if not isinstance(node, ast.Tuple | ast.List):
            continue
        items = [
            item
            for element in node.elts
            for item in _items_of(element, constants)
        ]
        read.update(
            element
            for element in node.elts
            if isinstance(element, ast.Constant | ast.JoinedStr)
        )
        yield from _overrides_among(items, constants)


def _overrides_in_call_arguments(
    nodes: Sequence[ast.AST], constants: Mapping[str, str], read: set[ast.AST]
) -> Iterator[ConfigOverride]:
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        arguments = node.args
        flags = [
            index
            for index, argument in enumerate(arguments)
            if _is_flag_argument(argument, constants)
        ]
        if not flags:
            continue
        read.update(arguments[index] for index in flags)
        items = [
            item
            for argument in arguments
            for item in _items_of(argument, constants)
        ]
        yield from _overrides_among(
            items,
            constants,
            trailing=_called_name(node) not in _FLAG_LOOKUPS,
        )
        read.update(
            arguments[index + 1]
            for index in flags
            if index + 1 < len(arguments)
        )


def _is_flag_argument(argument: ast.expr, constants: Mapping[str, str]) -> bool:
    text = _string_value(argument, constants)
    return text is not None and _names_an_override(text)


def _overrides_in_command_strings(
    nodes: Sequence[ast.AST], read: set[ast.AST]
) -> Iterator[ConfigOverride]:
    for node in nodes:
        if node in read or not isinstance(node, ast.Constant | ast.JoinedStr):
            continue
        text = _invocation_text(node)
        if text is None or text in (_CONFIG_FLAG, _JOINED_CONFIG_FLAG):
            continue
        if not any(_names_an_override(word) for word in text.split()):
            continue
        items = [
            _Item(_word_of_text(token), node) for token in _shell_words(text)
        ]
        yield from _overrides_among(items, {})


def _names_an_override(word: str) -> bool:
    return word == _CONFIG_FLAG or word.startswith(_JOINED_CONFIG_FLAG)


def _shell_words(text: str) -> list[str]:
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def _items_of(node: ast.expr, constants: Mapping[str, str]) -> list[_Item]:
    match node:
        case ast.Constant(value=str() as value):
            return [_Item(LiteralWord(value), node)]
        case ast.JoinedStr():
            return [_Item(InterpolatedWord(_invocation_text(node) or ""), node)]
        case ast.Name(id=name) if name in constants:
            return [_Item(LiteralWord(constants[name]), node)]
    return [_Item(SourceWord(ast.unparse(node)), node)]


def _word_of_text(text: str) -> Word:
    return (
        InterpolatedWord(text)
        if _INTERPOLATION in text
        else (LiteralWord(text))
    )


def _overrides_among(
    items: list[_Item], constants: Mapping[str, str], *, trailing: bool = True
) -> Iterator[ConfigOverride]:
    command = CommandWords(tuple(item.word for item in items))
    for index, item in enumerate(items):
        text = _text_of(item.word)
        if text == _CONFIG_FLAG:
            if index + 1 < len(items):
                value = _value_of(items[index + 1])
            elif trailing:
                value = UnreadableValue(_NO_VALUE)
            else:
                continue
        elif text is not None and text.startswith(_JOINED_CONFIG_FLAG):
            joined = text.removeprefix(_JOINED_CONFIG_FLAG)
            if not joined:
                if not trailing:
                    continue
                value = UnreadableValue(_NO_VALUE)
            else:
                value = classified(joined)
        else:
            continue
        yield ConfigOverride(value, item.node.lineno, command)


def _text_of(word: Word) -> str | None:
    if isinstance(word, LiteralWord | InterpolatedWord):
        return word.text
    return None


def _value_of(item: _Item) -> ConfigValue:
    text = _text_of(item.word)
    if text is None:
        return UnreadableValue(ast.unparse(item.node))
    return classified(text)


def classified(value: str) -> ConfigValue:
    if "=" not in value:
        if _INTERPOLATION in value:
            return UnreadableValue(value)
        return ConfigFilePath(value)
    key = _toml_key(value)
    if key is None or _INTERPOLATION in key[0]:
        return UnreadableValue(value)
    return TomlSetting(value, key)


def _toml_key(value: str) -> tuple[str, ...] | None:
    segments: list[str] = []
    position = 0
    while True:
        while position < len(value) and value[position] in " \t":
            position += 1
        if position < len(value) and value[position] in "\"'":
            quote = value[position]
            closing = value.find(quote, position + 1)
            if closing < 0:
                return None
            segments.append(value[position + 1 : closing])
            position = closing + 1
        else:
            start = position
            while position < len(value) and value[position] not in ".= \t":
                position += 1
            segments.append(value[start:position])
        while position < len(value) and value[position] in " \t":
            position += 1
        if position < len(value) and value[position] == ".":
            position += 1
            continue
        return tuple(segments) if segments[0] else None


@dataclasses.dataclass(frozen=True)
class RunnerBypass:
    description: str
    line: int


_INVOKE_MODULES = ("invoke", "invoke.context")


def runner_bypasses(source: str) -> list[RunnerBypass]:
    return list(_runner_bypasses(source))


@per_source
def _runner_bypasses(source: str) -> tuple[RunnerBypass, ...]:
    nodes = syntax_nodes(source)
    invoke_names = _names_bound_to_the_invoke_module(nodes)
    context_names = {"Context"} | _names_imported_from_invoke(nodes, "Context")
    return tuple(
        sorted(
            (
                RunnerBypass(description, node.lineno)
                for node in nodes
                if (
                    description := _bypass_description(
                        node, invoke_names, context_names
                    )
                )
                is not None
            ),
            key=lambda bypass: bypass.line,
        )
    )


def _bypass_description(
    node: ast.AST, invoke_names: set[str], context_names: set[str]
) -> str | None:
    match node:
        case ast.Call(func=ast.Name(id=name)) if name in context_names:
            return "builds a Context"
        case ast.Call(func=ast.Attribute(attr="Context")):
            return "builds a Context"
        case ast.Call(
            func=ast.Attribute(value=ast.Name(id=name), attr="run")
        ) if name in invoke_names:
            return "calls invoke.run"
        case ast.ImportFrom(module=module, names=names) if (
            module in _INVOKE_MODULES
            and any(alias.name == "run" for alias in names)
        ):
            return "imports run from invoke"
    return None


def _names_bound_to_the_invoke_module(nodes: Sequence[ast.AST]) -> set[str]:
    return {
        alias.asname or alias.name
        for node in nodes
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == "invoke"
    }


def _names_imported_from_invoke(
    nodes: Sequence[ast.AST], name: str
) -> set[str]:
    return {
        alias.asname or alias.name
        for node in nodes
        if isinstance(node, ast.ImportFrom) and node.module in _INVOKE_MODULES
        for alias in node.names
        if alias.name == name
    }
