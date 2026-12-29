import json
import os
import shlex
import stat
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

SHELL_SYNTAX = frozenset(";|&$`><(){}\\\n\r\0*?[]~#^")
GATED_FOLDERS = frozenset({"scripts", "bin", "tools"})
CLAUDE_DIRECTORY = ".claude"


@dataclass(frozen=True)
class Project:
    skills_root: Path

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> Project | None:
        directory = Path(environment.get("CLAUDE_PROJECT_DIR", ""))
        if not directory.is_absolute() or not directory.is_dir():
            return None
        return cls(
            skills_root=Path(os.path.realpath(directory / ".claude" / "skills"))
        )

    def vouches_for(self, run: SkillScriptRun) -> bool:
        script = SkillScript.located(run.script, self.skills_root)
        return script is not None and script.runs_as(run.form)


@dataclass(frozen=True)
class HookPayload:
    tool_name: str
    command: str
    cwd: Path

    @classmethod
    def parse(cls, text: str) -> HookPayload | None:
        try:
            document = json.loads(text)
        except json.JSONDecodeError:
            return None
        if not isinstance(document, dict):
            return None
        tool_name = document.get("tool_name")
        tool_input = document.get("tool_input")
        cwd = document.get("cwd")
        if not isinstance(tool_name, str) or not isinstance(tool_input, dict):
            return None
        if not isinstance(cwd, str) or not Path(cwd).is_absolute():
            return None
        command = tool_input.get("command")
        if not isinstance(command, str):
            return None
        return cls(tool_name=tool_name, command=command, cwd=Path(cwd))

    @property
    def is_bash_command(self) -> bool:
        return self.tool_name == "Bash"


@dataclass(frozen=True)
class PlainCommand:
    words: tuple[str, ...]

    @classmethod
    def parse(cls, command: str) -> PlainCommand | None:
        if not SHELL_SYNTAX.isdisjoint(command):
            return None
        try:
            words = shlex.split(command, posix=True)
        except ValueError:
            return None
        if not words or not words[0] or is_assignment(words[0]):
            return None
        if any(word.startswith("=") for word in words):
            return None
        return cls(words=tuple(words))


def is_assignment(word: str) -> bool:
    name, equals, _ = word.partition("=")
    return bool(equals) and name.isidentifier()


class RunForm(Enum):
    DIRECT = "direct"
    PYTHON3 = "python3"
    NODE = "node"

    @classmethod
    def chosen_by(cls, program: str) -> RunForm:
        interpreters = {form.value: form for form in (cls.PYTHON3, cls.NODE)}
        return interpreters.get(program, cls.DIRECT)

    @property
    def requires_executable_bit(self) -> bool:
        return self is RunForm.DIRECT


@dataclass(frozen=True)
class SkillScriptRun:
    form: RunForm
    script: str
    arguments: tuple[str, ...]

    @classmethod
    def from_words(cls, words: tuple[str, ...]) -> SkillScriptRun | None:
        program, *rest = words
        form = RunForm.chosen_by(program)
        if form is RunForm.DIRECT:
            return cls(form=form, script=program, arguments=tuple(rest))
        if not rest:
            return None
        script, *arguments = rest
        return cls(form=form, script=script, arguments=tuple(arguments))

    def reaches_protected_tree(self, cwd: Path) -> bool:
        return any(
            ProtectedTree.is_named_in(argument, resolved_against(cwd, argument))
            for argument in self.arguments
        )


def resolved_against(cwd: Path, value: str) -> str:
    return os.path.realpath(cwd / value)


@dataclass(frozen=True)
class SkillScript:
    real_path: Path

    @classmethod
    def located(cls, word: str, skills_root: Path) -> SkillScript | None:
        if not Path(word).is_absolute():
            return None
        real_path = Path(os.path.realpath(word))
        if not real_path.is_relative_to(skills_root):
            return None
        match real_path.relative_to(skills_root).parts:
            case (_skill, folder, _file) if folder in GATED_FOLDERS:
                return cls(real_path)
            case _:
                return None

    def runs_as(self, form: RunForm) -> bool:
        if not self.is_regular_file:
            return False
        return not form.requires_executable_bit or os.access(
            self.real_path, os.X_OK
        )

    @property
    def is_regular_file(self) -> bool:
        try:
            mode = self.real_path.stat().st_mode
        except OSError:
            return False
        return stat.S_ISREG(mode)


class ProtectedTree:
    @staticmethod
    def is_named_in(value: str, resolved: str) -> bool:
        return any(
            part.casefold() == CLAUDE_DIRECTORY
            for path in (value, resolved)
            for part in path.split("/")
        )


def allow_decision(run: SkillScriptRun) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "permissionDecisionReason": (
                    f"{run.script} is a local skill's own script, run plainly"
                ),
            }
        }
    )


def decision_for(payload_text: str, environment: dict[str, str]) -> str | None:
    payload = HookPayload.parse(payload_text)
    project = Project.from_environment(environment)
    if payload is None or project is None or not payload.is_bash_command:
        return None
    command = PlainCommand.parse(payload.command)
    if command is None:
        return None
    run = SkillScriptRun.from_words(command.words)
    if run is None or not project.vouches_for(run):
        return None
    if run.reaches_protected_tree(payload.cwd):
        return None
    return allow_decision(run)


def main() -> int:
    decision = decision_for(sys.stdin.read(), dict(os.environ))
    if decision is not None:
        sys.stdout.write(decision)
    return 0


if __name__ == "__main__":
    sys.exit(main())
