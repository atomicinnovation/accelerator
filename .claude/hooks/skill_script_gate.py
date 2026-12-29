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
CLAUDE_CODE_PROJECT_FILES = ("CLAUDE.md", "CLAUDE.local.md", ".mcp.json")
CLAUDE_CODE_USER_STATE = ".claude.json"
CLAUDE_CODE_NAMES = frozenset(
    name.casefold()
    for name in (
        CLAUDE_DIRECTORY,
        *CLAUDE_CODE_PROJECT_FILES,
        CLAUDE_CODE_USER_STATE,
    )
)
SYSTEM_GIT_CONFIGS = (
    Path("/etc/gitconfig"),
    Path("/opt/homebrew/etc/gitconfig"),
)
JJ_MACOS_CONFIG = Path("Library", "Application Support", "jj")
JJ_DIRECTORY = ".jj"
MOST_LINKS_FOLLOWED = 40
LIST_SEPARATORS = frozenset(":,")
GIT_DIRECTORY = ".git"
SITE_CUSTOMIZATIONS = frozenset({"sitecustomize.py", "usercustomize.py"})


@dataclass(frozen=True)
class Project:
    directory: Path
    claude_directory: Path
    skills_root: Path

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> Project | None:
        directory = Path(environment.get("CLAUDE_PROJECT_DIR", ""))
        if not directory.is_absolute() or not directory.is_dir():
            return None
        claude_directory = directory / CLAUDE_DIRECTORY
        return cls(
            directory=Path(os.path.realpath(directory)),
            claude_directory=Path(os.path.realpath(claude_directory)),
            skills_root=Path(os.path.realpath(claude_directory / "skills")),
        )

    def vouches_for(self, run: SkillScriptRun) -> bool:
        script = SkillScript.located(run.script, self.skills_root)
        return script is not None and script.runs_as(run.form)


@dataclass(frozen=True)
class User:
    home: Path
    config_homes: tuple[Path, ...]

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> User | None:
        home = absolute_or_none(environment.get("HOME"))
        if home is None:
            return None
        configured = absolute_or_none(environment.get("XDG_CONFIG_HOME"))
        return cls(
            home=home,
            config_homes=tuple(filter(None, (home / ".config", configured))),
        )


def absolute_or_none(value: str | None) -> Path | None:
    if not value or not Path(value).is_absolute():
        return None
    return Path(value)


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

    def has_a_hazardous_argument(
        self, places: ProtectedPlaces, cwd: Path
    ) -> bool:
        for value in self.argument_values():
            if passes_a_link_named_like_claude(cwd / value):
                return True
            resolved = Path(os.path.realpath(cwd / value))
            joined = Path(os.path.normpath(cwd / value))
            if places.reached_by(resolved) or places.spelt_in(joined):
                return True
            for reading in (resolved, joined):
                if ClaudeCodeFile.is_named_in(value, reading):
                    return True
                if SelfRunningFile.is_named_in(value, reading):
                    return True
        return False

    def argument_values(self) -> tuple[str, ...]:
        return tuple(
            value
            for argument in self.arguments
            for value in judged_values(argument)
        )


def judged_values(word: str) -> set[str]:
    judged: set[str] = set()
    pending = [word]
    while pending:
        value = pending.pop()
        if value not in judged:
            judged.add(value)
            pending.extend(readings_of(value))
    return judged


def readings_of(value: str) -> list[str]:
    return [
        *value_after_equals(value),
        *attached_short_option_values(value),
        *path_from_first_separator(value),
        *list_pieces(value),
    ]


def value_after_equals(value: str) -> list[str]:
    _, equals, rest = value.partition("=")
    return [rest] if equals else []


def attached_short_option_values(value: str) -> list[str]:
    if not is_short_option(value):
        return []
    return [value[start:] for start in range(2, len(value) + 1)]


def path_from_first_separator(value: str) -> list[str]:
    if "/" not in value or value.startswith("/"):
        return []
    return [value[value.index("/") :]]


def list_pieces(value: str) -> list[str]:
    if not LIST_SEPARATORS.intersection(value):
        return []
    return value.replace(",", ":").split(":")


def is_short_option(word: str) -> bool:
    return len(word) >= 2 and word[0] == "-" and word[1] != "-"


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


FileIdentity = tuple[int, int]


def identity_of(path: Path) -> FileIdentity:
    status = path.stat()
    return (status.st_dev, status.st_ino)


@dataclass(frozen=True)
class ProtectedPlace:
    path: Path
    with_everything_below: bool
    existing_ancestor: FileIdentity | None
    names_below_it: tuple[str, ...]

    @classmethod
    def at(cls, path: Path, *, with_everything_below: bool) -> ProtectedPlace:
        real_path = Path(os.path.realpath(path))
        for ancestor in (real_path, *real_path.parents):
            identity = existing_identity_of(ancestor)
            if identity is not None:
                break
        return cls(
            path=real_path,
            with_everything_below=with_everything_below,
            existing_ancestor=identity,
            names_below_it=casefolded_parts(real_path.relative_to(ancestor)),
        )

    def holds(self, resolved: Path) -> bool:
        place = casefolded_parts(self.path)
        spelling = casefolded_parts(resolved)
        if self.with_everything_below:
            return spelling[: len(place)] == place
        return spelling == place

    def holds_below(
        self, identity: FileIdentity, names: tuple[str, ...]
    ) -> bool:
        if identity != self.existing_ancestor:
            return False
        if self.with_everything_below:
            return names[: len(self.names_below_it)] == self.names_below_it
        return names == self.names_below_it


def casefolded_parts(path: Path) -> tuple[str, ...]:
    return tuple(part.casefold() for part in path.parts)


def existing_identity_of(path: Path) -> FileIdentity | None:
    try:
        return identity_of(path)
    except OSError:
        return None


@dataclass(frozen=True)
class ProtectedPlaces:
    places: tuple[ProtectedPlace, ...]

    @classmethod
    def of(cls, project: Project, user: User) -> ProtectedPlaces:
        return cls(
            (
                *claude_code_configuration(project, user),
                *self_running_configuration(user),
            )
        )

    def reached_by(self, resolved: Path) -> bool:
        return self.spelt_in(resolved) or self.reached_by_identity(resolved)

    def spelt_in(self, path: Path) -> bool:
        return any(place.holds(path) for place in self.places)

    def reached_by_identity(self, resolved: Path) -> bool:
        for ancestor in (resolved, *resolved.parents):
            try:
                identity = identity_of(ancestor)
            except FileNotFoundError, NotADirectoryError:
                continue
            except OSError:
                return True
            names = casefolded_parts(resolved.relative_to(ancestor))
            if any(place.holds_below(identity, names) for place in self.places):
                return True
        return False


def protected_folder(path: Path) -> ProtectedPlace:
    return ProtectedPlace.at(path, with_everything_below=True)


def protected_file(path: Path) -> ProtectedPlace:
    return ProtectedPlace.at(path, with_everything_below=False)


def claude_code_configuration(
    project: Project, user: User
) -> tuple[ProtectedPlace, ...]:
    return (
        protected_folder(project.claude_directory),
        protected_folder(project.skills_root),
        *(
            protected_file(project.directory / name)
            for name in CLAUDE_CODE_PROJECT_FILES
        ),
        protected_folder(user.home / CLAUDE_DIRECTORY),
        protected_file(user.home / CLAUDE_CODE_USER_STATE),
    )


def self_running_configuration(user: User) -> tuple[ProtectedPlace, ...]:
    return (
        protected_file(user.home / ".gitconfig"),
        *(
            protected_file(home / "git" / "config")
            for home in user.config_homes
        ),
        *(protected_file(config) for config in SYSTEM_GIT_CONFIGS),
        *(protected_folder(home / "jj") for home in user.config_homes),
        protected_folder(user.home / JJ_MACOS_CONFIG),
    )


class ClaudeCodeFile:
    @staticmethod
    def is_named_in(value: str, resolved: Path) -> bool:
        return any(
            part.casefold() in CLAUDE_CODE_NAMES
            for part in (*value.split("/"), *resolved.parts)
        )


def passes_a_link_named_like_claude(path: Path) -> bool:
    pending = list(reversed(path.parts))
    reached = Path(pending.pop())
    links_followed = 0
    while pending:
        part = pending.pop()
        if part == "..":
            reached = reached.parent
            continue
        candidate = reached / part
        try:
            mode = candidate.lstat().st_mode
        except FileNotFoundError, NotADirectoryError:
            reached = candidate
            continue
        except OSError:
            return True
        if not stat.S_ISLNK(mode):
            reached = candidate
            continue
        if part.casefold() == CLAUDE_DIRECTORY:
            return True
        links_followed += 1
        if links_followed > MOST_LINKS_FOLLOWED:
            return True
        target = candidate.readlink()
        if target.is_absolute():
            reached = Path(target.anchor)
        pending.extend(reversed(target.relative_to(target.anchor).parts))
    return False


class SelfRunningFile:
    @staticmethod
    def is_named_in(value: str, resolved: Path) -> bool:
        return any(
            names_self_running_file(path) for path in (Path(value), resolved)
        )


def names_self_running_file(path: Path) -> bool:
    name = path.name.casefold()
    if name.endswith(".pth") or name in SITE_CUSTOMIZATIONS:
        return True
    ancestors = {part.casefold() for part in path.parent.parts}
    if name == "config" and GIT_DIRECTORY in ancestors:
        return True
    return name == "config.toml" and JJ_DIRECTORY in ancestors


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
    user = User.from_environment(environment)
    if payload is None or project is None or user is None:
        return None
    if not payload.is_bash_command:
        return None
    command = PlainCommand.parse(payload.command)
    if command is None:
        return None
    run = SkillScriptRun.from_words(command.words)
    if run is None or not project.vouches_for(run):
        return None
    places = ProtectedPlaces.of(project, user)
    if run.has_a_hazardous_argument(places, payload.cwd):
        return None
    return allow_decision(run)


def main() -> int:
    try:
        decision = decision_for(sys.stdin.read(), dict(os.environ))
    except Exception:
        if "SKILL_SCRIPT_GATE_RAISE" in os.environ:
            raise
        return 0
    if decision is not None:
        sys.stdout.write(decision)
    return 0


if __name__ == "__main__":
    sys.exit(main())
