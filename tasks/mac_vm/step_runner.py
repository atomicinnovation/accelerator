"""How each set-up step talks to the person who runs it."""

import contextlib
import json
import os
import pwd
import shlex
import signal
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum, auto
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple, Protocol

SUDO = "/usr/bin/sudo"
MAINTAINER = "the maintainer's account"


class StepStoppedError(Exception):
    pass


class NotOursError(StepStoppedError):
    """Something has our name, and these steps did not make it."""


class ClosedFromOutside(KeyboardInterrupt):
    """The terminal went away, or the Mac shuts down."""


class Answered(NamedTuple):
    worked: bool
    text: str


class Mac(Protocol):
    @property
    def home(self) -> str: ...

    def run(self, words: Sequence[str], given: str | None = None) -> bool: ...

    def output(self, words: Sequence[str]) -> str: ...

    def ask(self, words: Sequence[str]) -> Answered: ...

    def exists(self, path: str) -> bool: ...

    def read(self, path: str) -> str | None: ...

    def boot_session(self) -> str: ...


class Console(Protocol):
    @property
    def is_a_person(self) -> bool: ...

    def say(self, text: str = "") -> None: ...

    def confirm(self, question: str) -> bool: ...

    def wait(self, text: str, then: str) -> None: ...

    def type_in(self, question: str) -> str: ...

    def choose(self, question: str, options: Sequence[str]) -> str: ...


class Work(Protocol):
    """The parts of a step that are more than one command."""

    def fetch(self) -> str: ...

    def commit_to_install(self) -> str: ...

    def forget_the_downloads(self) -> None: ...

    def forget_the_registrar(self) -> None: ...

    def accept_an_existing_base(self) -> bool: ...

    def base_is_begun(self) -> bool: ...

    def make_the_base(self) -> None: ...

    def delete_the_images(self) -> None: ...

    def build_the_image(self) -> None: ...

    def install_the_keeper(self) -> None: ...

    def remove_the_keeper(self) -> None: ...

    def keeper_is_installed(self) -> bool: ...

    def keeper_answers(self) -> bool: ...

    def version(self) -> dict[str, str] | None: ...

    def bootstrap(self) -> tuple[str, str]: ...

    def try_the_walls(
        self,
        console: Console,
        device: str,
        commands: Sequence[Command],
    ) -> tuple[bool, str]: ...

    def hold_a_vm_until_the_restart(
        self, note: Callable[[str], None]
    ) -> None: ...

    def try_after_the_restart(self, held: str) -> tuple[bool, str]: ...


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
        fresh = self.path.with_name(f"{self.path.name}.new")
        with fresh.open("w") as file:
            file.write(json.dumps(notes, indent=2) + "\n")
            file.flush()
            os.fsync(file.fileno())
        fresh.replace(self.path)


@dataclass
class Desk:
    mac: Mac
    console: Console
    notes: Notes
    work: Work
    found: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Later:
    """A word of a command that is known only when the step runs."""

    label: str
    look_up: Callable[[Desk], str]


type Fact = Callable[[Desk], bool]


@dataclass(frozen=True)
class Command:
    words: tuple[str | Later, ...]
    unless: Fact | None = None
    given: Later | None = None
    may_fail: bool = False
    afterwards: Callable[[Desk], None] | None = None

    def resolved(self, desk: Desk) -> list[str]:
        return [
            word if isinstance(word, str) else word.look_up(desk)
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
    then: str = "Press Return when this is done"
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
    does: Callable[[Desk], None]
    commands: tuple[Command, ...] = ()
    unless: Fact | None = None


type Part = Command | Explain | Question | Do


@dataclass(frozen=True)
class Check:
    text: str
    holds: Fact

    def is_so(self, desk: Desk) -> bool:
        try:
            return self.holds(desk)
        except StepStoppedError:
            return False


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    command: str
    changes: tuple[str, ...]
    minutes: str
    undo_text: str
    parts: Callable[[Desk], tuple[Part, ...]]
    undo: Callable[[Desk], tuple[Part, ...]]
    checks: tuple[Check, ...]
    undone: tuple[Check, ...] = ()
    can_be_undone: bool = True
    account: str = MAINTAINER
    asks_for_the_password: bool = False
    before: Step | None = None
    always_at_the_end: tuple[Command, ...] = ()
    needs: tuple[str, ...] = ()
    answer: Callable[[Desk], str | None] = lambda _: None
    ending: Callable[[Desk], str] = lambda _: ""
    repeats: bool = False
    last_word: str = ""
    place: str = ""
    next_step: str = ""

    @property
    def heading(self) -> str:
        return f"{self.place}: {self.title}" if self.place else self.title

    @property
    def short_name(self) -> str:
        return self.place or "this step"

    def is_complete(self, desk: Desk) -> bool:
        return all(check.is_so(desk) for check in self.checks)

    def state(self, desk: Desk) -> str:
        return self.answer(desk) or (
            "done" if self.is_complete(desk) else "open"
        )


class Mode(Enum):
    RUN = auto()
    CHECK = auto()
    PRINT = auto()
    UNDO = auto()
    PRINT_UNDO = auto()


def sudo(
    *words: str | Later,
    unless: Fact | None = None,
    may_fail: bool = False,
    afterwards: Callable[[Desk], None] | None = None,
) -> Command:
    return Command(
        (SUDO, *words),
        unless=unless,
        may_fail=may_fail,
        afterwards=afterwards,
    )


def _run_command(command: Command, desk: Desk) -> None:
    if command.unless and command.unless(desk):
        return
    desk.console.say(f"  $ {command.text}")
    given = command.given.look_up(desk) if command.given else None
    try:
        worked = desk.mac.run(command.resolved(desk), given)
    finally:
        if command.afterwards:
            command.afterwards(desk)
    if worked:
        return
    if not command.may_fail:
        raise StepStoppedError(f"this command failed: {command.text}")
    desk.console.say("  That did not work, and the step goes on.")


def _run_part(part: Part, desk: Desk) -> None:
    match part:
        case Command():
            _run_command(part, desk)
        case Explain():
            if part.unless and part.unless(desk):
                return
            desk.console.wait(part.text, part.then)
            if part.until and not part.until(desk):
                raise StepStoppedError(part.otherwise)
        case Question():
            if not desk.console.confirm(part.text):
                raise StepStoppedError(part.if_no)
        case Do():
            if part.unless and part.unless(desk):
                return
            desk.console.say(f"  {part.text}")
            part.does(desk)


def _lines_of(part: Part) -> list[str]:
    match part:
        case Command():
            return [f"  $ {part.text}"]
        case Explain() | Question():
            return [f"  You: {part.text}"]
        case Do():
            shown = [f"      $ {command.text}" for command in part.commands]
            return [f"  This program: {part.text}", *shown]


def _is_in_the_right_account(step: Step, desk: Desk) -> bool:
    account = desk.mac.output(["/usr/bin/id", "-un"]).strip()
    is_the_vm_account = account == "ci-vm"
    return is_the_vm_account == (step.account == "ci-vm")


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


def _introduce(step: Step, desk: Desk) -> None:
    say = desk.console.say
    say(_sentence(step.heading))
    say("It changes:")
    for change in step.changes:
        say(f"  - {change}")
    if step.needs:
        say("It needs:")
    for need in step.needs:
        say(f"  - {need}")
    say(f"It takes {step.minutes}.")
    asks = "asks" if step.asks_for_the_password else "does not ask"
    say(f"It {asks} for the Mac's password.")
    say(f"To undo it: {step.undo_text}")


def _print(step: Step, desk: Desk) -> int:
    _introduce(step, desk)
    say = desk.console.say
    say("The step does this:")
    for part in (*step.parts(desk), *step.always_at_the_end):
        for line in _lines_of(part):
            say(line)
    return _print_undo(step, desk)


def _print_undo(step: Step, desk: Desk) -> int:
    desk.console.say(f"{step.command} --undo does this:")
    for part in step.undo(desk):
        for line in _lines_of(part):
            desk.console.say(line)
    return 0


def _check(step: Step, desk: Desk) -> int:
    results = [(check, check.is_so(desk)) for check in step.checks]
    for check, holds in results:
        desk.console.say(f"  {'yes' if holds else 'NO '}  {check.text}")
    is_done = all(holds for _, holds in results)
    state = "is done" if is_done else "is not done"
    desk.console.say(_sentence(f"{step.short_name} {state}."))
    return 0 if is_done else 1


def _failure_of(work: Callable[[], None]) -> str:
    try:
        work()
    except StepStoppedError as error:
        return str(error)
    except ClosedFromOutside:
        return "the terminal was closed"
    except KeyboardInterrupt:
        return "you stopped it"
    except Exception as error:  # noqa: BLE001
        return f"an unexpected error, {type(error).__name__}: {error}"
    return ""


def _advice(step: Step, *, undoing: bool) -> str:
    if undoing:
        return f"Run {step.command} --undo again"
    again = f"Run {step.command} again"
    if not step.can_be_undone:
        return again
    return f"{again}, or take it back with {step.command} --undo"


def _run_all(
    step: Step, parts: Sequence[Part], desk: Desk, *, undoing: bool
) -> None:
    advice = _advice(step, undoing=undoing)
    try:
        for part in parts:
            _run_part(part, desk)
    except NotOursError:
        advice = "Nothing of that name was changed or deleted"
        raise
    finally:
        desk.found["advice"] = advice


def _carry_out(
    step: Step,
    parts: Sequence[Part],
    desk: Desk,
    at_the_end: Sequence[Command] = (),
    *,
    undoing: bool = False,
) -> bool:
    say = desk.console.say
    failure = _failure_of(lambda: _run_all(step, parts, desk, undoing=undoing))
    for command in at_the_end:
        left = _failure_of(partial(_run_command, command, desk))
        failure = failure or left
    if step.asks_for_the_password:
        desk.mac.run([SUDO, "-k"])
    if failure:
        say(f"It failed: {failure}")
        say(f"Nothing more was done. {desk.found['advice']}.")
    if step.last_word:
        say(step.last_word)
    return not failure


def _all_are_so(
    step: Step, checks: Sequence[Check], desk: Desk, *, undoing: bool
) -> bool:
    missing = [check.text for check in checks if not check.is_so(desk)]
    if missing:
        desk.console.say(f"It failed: this is not so: {'; '.join(missing)}")
        desk.console.say(f"{_advice(step, undoing=undoing)}.")
    return not missing


def _refusal(step: Step, desk: Desk) -> str:
    if not _is_in_the_right_account(step, desk):
        return f"This step runs in {place_of(step)}. There, run: {step.command}"
    if not desk.console.is_a_person:
        return "Only a person at a terminal can start this step."
    return ""


def place_of(step: Step) -> str:
    if step.account == MAINTAINER:
        return "your own account"
    return "the account ci-vm (choose it in the user menu)"


def _run(step: Step, desk: Desk) -> int:
    say = desk.console.say
    if step.is_complete(desk) and not step.repeats:
        say(
            _sentence(
                f"{step.short_name} is done already. Nothing was changed."
            )
        )
        return 0
    if step.before and not step.before.is_complete(desk):
        earlier = step.before
        say(
            f"{_sentence(earlier.heading)} is not complete. First run: "
            f"{earlier.command} in {place_of(earlier)}"
        )
        return 1
    _introduce(step, desk)
    if not desk.console.confirm("Shall this start?"):
        say("Nothing was changed.")
        return 1
    parts = step.parts(desk)
    if not _carry_out(step, parts, desk, step.always_at_the_end):
        return 1
    try:
        ending = step.ending(desk)
    except StepStoppedError as error:
        say(f"It failed: {error}")
        say(f"{_advice(step, undoing=False)}.")
        return 1
    if ending:
        say(ending)
        return 0
    if not _all_are_so(step, step.checks, desk, undoing=False):
        return 1
    say(f"Done: {step.title}.")
    if step.next_step:
        say(step.next_step)
    return 0


def _undo(step: Step, desk: Desk) -> int:
    say = desk.console.say
    if not step.can_be_undone:
        return 0 if _carry_out(step, step.undo(desk), desk, undoing=True) else 1
    say(f"This takes back {step.heading}.")
    say(step.undo_text)
    if not desk.console.confirm("Shall this start?"):
        say("Nothing was changed.")
        return 1
    if not _carry_out(step, step.undo(desk), desk, undoing=True):
        return 1
    if not _all_are_so(step, step.undone, desk, undoing=True):
        return 1
    say(f"Done: {step.short_name} was taken back.")
    return 0


def run_step(step: Step, desk: Desk, mode: Mode) -> int:
    match mode:
        case Mode.CHECK:
            return _check(step, desk)
        case Mode.PRINT:
            return _print(step, desk)
        case Mode.PRINT_UNDO:
            return _print_undo(step, desk)
        case Mode.RUN | Mode.UNDO:
            if refusal := _refusal(step, desk):
                desk.console.say(refusal)
                return 1
            try:
                return (_run if mode == Mode.RUN else _undo)(step, desk)
            except StepStoppedError as error:
                desk.console.say(f"It failed: {error}")
                return 1


class ThisMachine:
    @property
    def home(self) -> str:
        return pwd.getpwuid(os.getuid()).pw_dir

    def run(self, words: Sequence[str], given: str | None = None) -> bool:
        done = subprocess.run(
            words,
            check=False,
            text=True,
            input=given,
            stdout=subprocess.DEVNULL if given else None,
        )
        return done.returncode == 0

    def ask(self, words: Sequence[str]) -> Answered:
        done = subprocess.run(
            words,
            check=False,
            text=True,
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=None if words[0] == SUDO else subprocess.STDOUT,
        )
        return Answered(done.returncode == 0, done.stdout)

    def output(self, words: Sequence[str]) -> str:
        answered = self.ask(words)
        return answered.text if answered.worked else ""

    def exists(self, path: str) -> bool:
        return os.path.lexists(path)

    def read(self, path: str) -> str | None:
        try:
            return Path(path).read_text()
        except OSError:
            return None

    def boot_session(self) -> str:
        return self.output(
            ["/usr/sbin/sysctl", "-n", "kern.bootsessionuuid"]
        ).strip()


def unwind_when_the_terminal_closes() -> None:
    """Let the closing work run on signals that would end Python at once."""

    def unwind(*_: object) -> None:
        raise ClosedFromOutside

    for name in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(name, unwind)


def printable(text: str) -> str:
    """Leave out what could steer a terminal."""
    return "".join(
        letter if letter.isprintable() or letter == "\n" else "?"
        for letter in text
    )


class Terminal:
    @property
    def is_a_person(self) -> bool:
        return sys.stdin.isatty() and sys.stdout.isatty()

    def say(self, text: str = "") -> None:
        with contextlib.suppress(OSError):
            print(printable(text), flush=True)

    def confirm(self, question: str) -> bool:
        while True:
            answer = input(f"{question} Type yes or no: ").strip().lower()
            if answer in {"yes", "no"}:
                return answer == "yes"

    def wait(self, text: str, then: str) -> None:
        input(f"{text}\n{then}: ")

    def type_in(self, question: str) -> str:
        return input(f"{question}: ").strip()

    def choose(self, question: str, options: Sequence[str]) -> str:
        for number, option in enumerate(options, start=1):
            self.say(f"  {number}. {option}")
        while True:
            answer = input(f"{question} Type the number: ").strip()
            if answer.isdigit() and 0 < int(answer) <= len(options):
                return options[int(answer) - 1]
