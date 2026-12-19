"""A cargo invocation, as the cargo helper runs it and its guard reads it."""

import dataclasses
import json
import re
import tomllib
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any

from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML

JOB_TOKEN_VARIABLES = frozenset(
    {"GH_TOKEN", "GITHUB_TOKEN", "MISE_GITHUB_TOKEN"}
)
_ARGUMENT_SEPARATOR = "--"
_TARGET_DIR = "--target-dir"
_LEADING_TERMINAL_CONTROL = re.compile(
    r"^(?:\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07)*"
)


class MessageFormat(StrEnum):
    CARGO = "--message-format=json-render-diagnostics"
    FORWARDED = "--cargo-message-format=json-render-diagnostics"


@dataclasses.dataclass(frozen=True)
class CargoCommand:
    subcommand: tuple[str, ...]
    arguments: tuple[str, ...] = ()
    toolchain: str | None = None
    builds_into: Path | None = None
    manifest: Path | None = CLI_WORKSPACE_CARGO_TOML

    def __post_init__(self) -> None:
        if self.builds_into is not None and self._target_dir_argument():
            raise ValueError(
                "a command that builds into a tool's own directory cannot "
                f"also pass {_TARGET_DIR}"
            )

    def argv(self) -> tuple[str, ...]:
        return (
            "cargo",
            *((f"+{self.toolchain}",) if self.toolchain else ()),
            *self.subcommand,
            *(("--manifest-path", str(self.manifest)) if self.manifest else ()),
            *self.arguments,
        )

    def with_message_format(
        self, message_format: MessageFormat
    ) -> CargoCommand:
        cargos, separated = self._split_arguments()
        return dataclasses.replace(
            self, arguments=(*cargos, message_format, *separated)
        )

    def target_directory(
        self, environment: Mapping[str, str], cwd: Path
    ) -> Path:
        chosen = (
            self.builds_into
            or self._target_dir_argument()
            or environment.get("CARGO_TARGET_DIR")
        )
        if chosen:
            return cwd / chosen
        start = (cwd / self.manifest).parent if self.manifest else cwd
        return _enclosing_workspace(start) / "target"

    def _split_arguments(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        if _ARGUMENT_SEPARATOR not in self.arguments:
            return self.arguments, ()
        at = self.arguments.index(_ARGUMENT_SEPARATOR)
        return self.arguments[:at], self.arguments[at:]

    def _target_dir_argument(self) -> str | None:
        cargos, _ = self._split_arguments()
        for at, argument in enumerate(cargos):
            if argument == _TARGET_DIR and at + 1 < len(cargos):
                return cargos[at + 1]
            if argument.startswith(f"{_TARGET_DIR}="):
                return argument.partition("=")[2]
        return None


def _enclosing_workspace(start: Path) -> Path:
    for directory in (start, *start.parents):
        manifest = directory / "Cargo.toml"
        if manifest.is_file() and "workspace" in tomllib.loads(
            manifest.read_text()
        ):
            return directory
    return start


def cargo_environment(
    base: Mapping[str, str], environment: Mapping[str, str]
) -> dict[str, str]:
    return {
        name: value
        for name, value in {**base, **environment}.items()
        if name not in JOB_TOKEN_VARIABLES
    }


def cargo_message(line: str) -> dict[str, Any] | None:
    drawn_last = line.rstrip("\r").rpartition("\r")[2]
    text = _LEADING_TERMINAL_CONTROL.sub("", drawn_last)
    if not text.startswith("{"):
        return None
    try:
        message = json.loads(text)
    except json.JSONDecodeError:
        return None
    return message if isinstance(message, dict) else None
