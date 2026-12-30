"""How each set-up step talks to the person who runs it."""

import json
import os
import shlex
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any, Protocol

SUDO = "/usr/bin/sudo"
MAINTAINER = "the maintainer's account"


class StepStoppedError(Exception):
    pass


class Mac(Protocol):
    def run(self, words: Sequence[str], given: str | None = None) -> bool: ...

    def output(self, words: Sequence[str]) -> str: ...

    def exists(self, path: str) -> bool: ...

    def read(self, path: str) -> str | None: ...

    def boot_time(self) -> str: ...


class Console(Protocol):
    @property
    def is_a_person(self) -> bool: ...

    def say(self, text: str = "") -> None: ...

    def confirm(self, question: str) -> bool: ...

    def wait(self, text: str) -> None: ...

    def choose(self, question: str, options: Sequence[str]) -> str: ...


class Work(Protocol):
    """The parts of a step that are more than one command."""

    def fetch(self) -> str: ...

    def forget_the_downloads(self) -> None: ...

    def accept_an_existing_base(self) -> bool: ...

    def make_the_base(self) -> None: ...

    def delete_the_images(self) -> None: ...

    def build_the_image(self) -> None: ...

    def install_the_keeper(self) -> None: ...

    def remove_the_keeper(self) -> None: ...

    def keeper_is_installed(self) -> bool: ...

    def version(self) -> dict[str, str] | None: ...

    def bootstrap(self) -> tuple[str, str]: ...

    def try_the_walls(
        self,
        console: Console,
        device: str,
        commands: Sequence[Command],
    ) -> tuple[bool, str]: ...

    def hold_a_vm_until_the_restart(self) -> None: ...

    def try_after_the_restart(self) -> tuple[bool, str]: ...


class Notes:
    """What the person said and which walls were tried. It holds no secret."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _all(self) -> dict[str, dict[str, Any]]:
        try:
            return dict(json.loads(self.path.read_text()))
        except OSError, ValueError:
            return {}

    def read(self, key: str) -> dict[str, Any]:
        return self._all().get(key, {})

    def write(self, key: str, note: dict[str, Any]) -> None:
        self._save({**self._all(), key: note})

    def forget(self, key: str) -> None:
        self._save({k: v for k, v in self._all().items() if k != key})

    def _save(self, notes: dict[str, dict[str, Any]]) -> None:
        if not notes:
            self.path.unlink(missing_ok=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(notes, indent=2) + "\n")


@dataclass
class Context:
    mac: Mac
    console: Console
    notes: Notes
    work: Work
    found: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Later:
    """A word of a command that is known only when the step runs."""

    label: str
    look_up: Callable[[Context], str]


type Fact = Callable[[Context], bool]


@dataclass(frozen=True)
class Command:
    words: tuple[str | Later, ...]
    unless: Fact | None = None
    given: Later | None = None
    may_fail: bool = False

    def resolved(self, context: Context) -> list[str]:
        return [
            word if isinstance(word, str) else word.look_up(context)
            for word in self.words
        ]

    @property
    def text(self) -> str:
        shown = " ".join(
            shlex.quote(word) if isinstance(word, str) else f"<{word.label}>"
            for word in self.words
        )
        return f"echo <{self.given.label}> | {shown}" if self.given else shown


@dataclass(frozen=True)
class Explain:
    text: str
    until: Fact | None = None
    otherwise: str = ""
    unless: Fact | None = None


@dataclass(frozen=True)
class Question:
    text: str
    if_no: str


@dataclass(frozen=True)
class Do:
    text: str
    does: Callable[[Context], None]
    commands: tuple[Command, ...] = ()
    unless: Fact | None = None


type Part = Command | Explain | Question | Do


@dataclass(frozen=True)
class Check:
    text: str
    holds: Fact


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    command: str
    changes: tuple[str, ...]
    minutes: str
    undo_text: str
    parts: Callable[[Context], tuple[Part, ...]]
    undo: Callable[[Context], tuple[Part, ...]]
    checks: tuple[Check, ...]
    account: str = MAINTAINER
    asks_for_the_password: bool = False
    before: Step | None = None
    always_at_the_end: tuple[Command, ...] = ()
    ending: Callable[[Context], str] = lambda _: ""
    repeats: bool = False

    def is_complete(self, context: Context) -> bool:
        return all(check.holds(context) for check in self.checks)


class Mode(Enum):
    RUN = auto()
    CHECK = auto()
    PRINT = auto()
    UNDO = auto()
    PRINT_UNDO = auto()


def sudo(
    *words: str | Later, unless: Fact | None = None, may_fail: bool = False
) -> Command:
    return Command((SUDO, *words), unless=unless, may_fail=may_fail)


def _run_command(command: Command, context: Context) -> None:
    if command.unless and command.unless(context):
        return
    context.console.say(f"  $ {command.text}")
    given = command.given.look_up(context) if command.given else None
    worked = context.mac.run(command.resolved(context), given)
    if not worked and not command.may_fail:
        raise StepStoppedError(f"this command failed: {command.text}")


def _run_part(part: Part, context: Context) -> None:
    match part:
        case Command():
            _run_command(part, context)
        case Explain():
            if part.unless and part.unless(context):
                return
            context.console.wait(part.text)
            if part.until and not part.until(context):
                raise StepStoppedError(part.otherwise)
        case Question():
            if not context.console.confirm(part.text):
                raise StepStoppedError(part.if_no)
        case Do():
            if part.unless and part.unless(context):
                return
            context.console.say(f"  {part.text}")
            part.does(context)


def _lines_of(part: Part) -> list[str]:
    match part:
        case Command():
            return [f"  $ {part.text}"]
        case Explain() | Question():
            return [f"  You: {part.text}"]
        case Do():
            shown = [f"      $ {command.text}" for command in part.commands]
            return [f"  This program: {part.text}", *shown]


def _is_in_the_right_account(step: Step, context: Context) -> bool:
    account = context.mac.output(["/usr/bin/id", "-un"]).strip()
    is_the_vm_account = account == "ci-vm"
    return is_the_vm_account == (step.account == "ci-vm")


def _introduce(step: Step, context: Context) -> None:
    say = context.console.say
    say(f"{step.key.upper()}: {step.title}")
    say("It changes:")
    for change in step.changes:
        say(f"  - {change}")
    say(f"It takes {step.minutes}.")
    asks = "asks" if step.asks_for_the_password else "does not ask"
    say(f"It {asks} for the Mac's password.")
    say(f"To undo it: {step.undo_text}")


def _print(step: Step, context: Context) -> int:
    _introduce(step, context)
    say = context.console.say
    say("The step does this:")
    for part in (*step.parts(context), *step.always_at_the_end):
        for line in _lines_of(part):
            say(line)
    return _print_undo(step, context)


def _print_undo(step: Step, context: Context) -> int:
    context.console.say(f"{step.command} --undo does this:")
    for part in step.undo(context):
        for line in _lines_of(part):
            context.console.say(line)
    return 0


def _check(step: Step, context: Context) -> int:
    results = [(check, check.holds(context)) for check in step.checks]
    for check, holds in results:
        context.console.say(f"  {'yes' if holds else 'NO '}  {check.text}")
    is_done = all(holds for _, holds in results)
    state = "is done" if is_done else "is not done"
    context.console.say(f"{step.key.upper()} {state}.")
    return 0 if is_done else 1


def _carry_out(
    step: Step,
    parts: Sequence[Part],
    context: Context,
    at_the_end: Sequence[Command] = (),
) -> bool:
    say = context.console.say
    failure = ""
    try:
        for part in parts:
            _run_part(part, context)
    except StepStoppedError as error:
        failure = str(error)
    except KeyboardInterrupt:
        failure = "you stopped it"
    for command in at_the_end:
        try:
            _run_command(command, context)
        except StepStoppedError as error:
            failure = failure or str(error)
    if step.asks_for_the_password:
        context.mac.run([SUDO, "-k"])
    if failure:
        say(f"It failed: {failure}")
        say(
            f"Nothing more was done. Run {step.command} again, or take it "
            f"back with {step.command} --undo"
        )
    return not failure


def _refusal(step: Step, context: Context) -> str:
    if not _is_in_the_right_account(step, context):
        return (
            f"This step runs in {_place_of(step)}. There, run: {step.command}"
        )
    if not context.console.is_a_person:
        return "Only a person at a terminal can start this step."
    return ""


def _place_of(step: Step) -> str:
    if step.account == MAINTAINER:
        return "your own account"
    return "the account ci-vm (choose it in the user menu)"


def _run(step: Step, context: Context) -> int:
    say = context.console.say
    if step.is_complete(context) and not step.repeats:
        say(f"{step.key.upper()} is done already. Nothing was changed.")
        return 0
    if step.before and not step.before.is_complete(context):
        earlier = step.before
        say(
            f"{earlier.key.upper()} is not complete. First run: "
            f"{earlier.command}"
        )
        return 1
    _introduce(step, context)
    if not context.console.confirm("Shall this start?"):
        say("Nothing was changed.")
        return 1
    parts = step.parts(context)
    if not _carry_out(step, parts, context, step.always_at_the_end):
        return 1
    ending = step.ending(context)
    if ending:
        say(ending)
        return 0
    missing = [c.text for c in step.checks if not c.holds(context)]
    if missing:
        say(f"It failed: this is not so: {'; '.join(missing)}")
        say(f"Take it back with {step.command} --undo")
        return 1
    say(f"Done: {step.title}.")
    return 0


def _undo(step: Step, context: Context) -> int:
    say = context.console.say
    say(f"This takes back {step.key.upper()}: {step.undo_text}")
    if not context.console.confirm("Shall this start?"):
        say("Nothing was changed.")
        return 1
    if not _carry_out(step, step.undo(context), context):
        return 1
    say(f"Done: {step.key.upper()} was taken back.")
    return 0


def run_step(step: Step, context: Context, mode: Mode) -> int:
    match mode:
        case Mode.CHECK:
            return _check(step, context)
        case Mode.PRINT:
            return _print(step, context)
        case Mode.PRINT_UNDO:
            return _print_undo(step, context)
        case Mode.RUN | Mode.UNDO:
            if refusal := _refusal(step, context):
                context.console.say(refusal)
                return 1
            return (_run if mode == Mode.RUN else _undo)(step, context)


class ThisMachine:
    def run(self, words: Sequence[str], given: str | None = None) -> bool:
        done = subprocess.run(
            words,
            check=False,
            text=True,
            input=given,
            stdout=subprocess.DEVNULL if given else None,
        )
        return done.returncode == 0

    def output(self, words: Sequence[str]) -> str:
        done = subprocess.run(
            words,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=None if words[0] == SUDO else subprocess.STDOUT,
        )
        return done.stdout if done.returncode == 0 else ""

    def exists(self, path: str) -> bool:
        return os.path.lexists(path)

    def read(self, path: str) -> str | None:
        try:
            return Path(path).read_text()
        except OSError:
            return None

    def boot_time(self) -> str:
        return self.output(["/usr/sbin/sysctl", "-n", "kern.boottime"]).strip()


class Terminal:
    @property
    def is_a_person(self) -> bool:
        return sys.stdin.isatty() and sys.stdout.isatty()

    def say(self, text: str = "") -> None:
        print(text, flush=True)

    def confirm(self, question: str) -> bool:
        while True:
            answer = input(f"{question} Type yes or no: ").strip().lower()
            if answer in {"yes", "no"}:
                return answer == "yes"

    def wait(self, text: str) -> None:
        input(f"{text}\nPress Return when this is done: ")

    def choose(self, question: str, options: Sequence[str]) -> str:
        for number, option in enumerate(options, start=1):
            self.say(f"  {number}. {option}")
        while True:
            answer = input(f"{question} Type the number: ").strip()
            if answer.isdigit() and 0 < int(answer) <= len(options):
                return options[int(answer) - 1]
