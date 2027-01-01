"""Starts and stops the service that lets this Mac run test jobs."""

import fcntl
import os
import pwd
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import allowed
from .answers import found_at, text
from .channel import Reason
from .github import GitHub, GitHubError
from .host_state import Host, ThisMac
from .layout import ACCOUNT, Layout
from .registrar import (
    KEEPER_FAULTS,
    Clocks,
    Decided,
    KeepersClient,
    Patience,
    Registrar,
    require_the_decided,
)
from .registrar_words import (
    MustStopError,
    NotServedError,
    Obstacle,
    RegistrarLog,
    Result,
)
from .runners import Runners
from .setup_steps import STOP
from .setup_work import REGISTRARS_FILES, live_desk
from .step_runner import (
    ClosedFromOutside,
    Desk,
    Notes,
    StepStoppedError,
    unwind_when_the_terminal_closes,
)
from .steps import decide, facts
from .switch import VARIABLE, serving_until
from .tart import JOB
from .waiting_jobs import WaitingJobs
from .wall_site import KeeperClient

STOP_NOW = f"{STOP} -- --now"
NOTES, LOCK, LOG = REGISTRARS_FILES
_ROOT = f"repos/{allowed.REPOSITORY}/actions"
_APPROVAL = f"{_ROOT}/permissions/fork-pr-contributor-approval"
_STRICT_APPROVAL = "all_external_contributors"
_MOST_HOURS = 12
_TRIES_AT_ONCE = 3
_SECONDS_TO_STOP_AT_ONCE = 150.0
_SECONDS_FOR_THE_SUMS = 15 * 60
FINISH = signal.SIGTERM
AT_ONCE = signal.SIGUSR1
_INSISTS = frozenset({signal.SIGINT, signal.SIGQUIT, AT_ONCE})
_USAGE = f"""\
This takes one of:
  start --hours <1 to {_MOST_HOURS}>
  stop [--now]"""
_BY_HAND = (
    f"delete the variable {VARIABLE} on GitHub: the repository's settings, "
    "Secrets and variables, Actions, Variables"
)


class Switch:
    """The repository variable that sends jobs to this Mac."""

    _PATH = f"{_ROOT}/variables/{VARIABLE}"

    def __init__(self, github: GitHub) -> None:
        self._github = github

    def value(self) -> str | None:
        found = self._github.find(self._PATH)
        return None if found is None else text(found_at(found, "value")) or ""

    def set(self, until: datetime) -> None:
        value = f"{until:%Y-%m-%dT%H:%M:%SZ}"
        body: dict[str, object] = {"name": VARIABLE, "value": value}
        reply = self._github.change("PATCH", self._PATH, body)
        if reply.status == 404:
            reply = self._github.change("POST", f"{_ROOT}/variables", body)
        if reply.status not in {201, 204} or self.value() != value:
            raise GitHubError("the switch was not set")

    def clear(self) -> None:
        reply = self._github.change("DELETE", self._PATH)
        if reply.status not in {204, 404} or self.value() is not None:
            raise GitHubError("the switch was not cleared")


class OnePlace:
    """Lets one registrar serve, and tells another command who it is."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def taken(self) -> Iterator[None]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a+") as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise StepStoppedError(
                    f"this Mac serves already. To stop it, run: {STOP}"
                ) from None
            file.truncate(0)
            file.write(f"{os.getpid()}\n")
            file.flush()
            yield
            file.truncate(0)

    def holder(self) -> int | None:
        try:
            with self._path.open("r+") as file:
                try:
                    fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    file.seek(0)
                    number = file.read(20).strip()
                    return int(number) if number.isdigit() else None
        except OSError:
            return None
        return None


@dataclass
class Asked:
    """What the signals of a person or of the Mac ask for."""

    to_stop: bool = False
    at_once: bool = False
    times_insisted: int = 0
    _serves: bool = False

    def _hear(self, name: int, _: object) -> None:
        self.to_stop = True
        self.at_once = self.at_once or name == AT_ONCE
        self.times_insisted += name in _INSISTS
        if not self._serves:
            raise ClosedFromOutside

    def listen(self) -> None:
        """Let a signal end the start at once, until it may serve."""
        for name in (
            *(signal.SIGINT, signal.SIGHUP, signal.SIGQUIT),
            *(FINISH, AT_ONCE),
        ):
            signal.signal(name, self._hear)
        # A frozen registrar would leave the switch on and hear no stop.
        signal.signal(signal.SIGTSTP, signal.SIG_IGN)

    def may_serve(self) -> None:
        self._serves = True


@dataclass
class Service:
    """Serves until its end. Its switch is set last and cleared first."""

    switch: Switch
    asked: Asked
    until: datetime
    clocks: Clocks
    log: RegistrarLog
    sleep: Callable[[float], None] = time.sleep
    patience: Patience = field(default_factory=Patience)
    _cause: Obstacle | None = None
    _may_be_set: bool = False
    _next_try: float = 0
    fault: str = ""

    @property
    def ends_at_once(self) -> bool:
        return self.asked.at_once

    def reason_to_end(self) -> Obstacle | None:
        if self._cause is None and self.asked.to_stop:
            self._cause = Obstacle.STOP_WAS_ASKED
        if self._cause is None and self.clocks.now() >= self.until:
            self._cause = Obstacle.TIME_IS_OVER
        return self._cause

    def pulse(self) -> None:
        """Clear the switch as soon as there is a reason to end."""
        is_due = self.clocks.seconds() >= self._next_try
        if self.reason_to_end() and self._may_be_set and is_due:
            self._try_to_clear()

    def _try_to_clear(self) -> None:
        self._next_try = self.clocks.seconds() + self.patience.between_looks
        with suppress(GitHubError):
            self.switch.clear()
            self._may_be_set = False

    def require_the_switch(self) -> None:
        if serving_until(self.switch.value(), self.clocks.now()) is None:
            self._cause = self._cause or Obstacle.SWITCH_IS_OFF
            raise NotServedError(Obstacle.SWITCH_IS_OFF)

    def pause(self, seconds: float) -> None:
        self.sleep(seconds)

    def _wait_for_the_next_look(self) -> None:
        deadline = self.clocks.seconds() + self.patience.between_looks
        while self.clocks.seconds() < deadline and not self.reason_to_end():
            self.pause(self.patience.tick)

    def serve(self, registrar: Registrar) -> Obstacle:
        try:
            if self.reason_to_end() is None:
                self._may_be_set = True
                self.switch.set(self.until)
                self.log.record(None, Result.SERVES)
            self._look_again_and_again(registrar)
        except MustStopError as error:
            self._cause = error.cause
        except GitHubError:
            self._cause = Obstacle.GITHUB_GAVE_NO_ANSWER
        except Exception as error:  # noqa: BLE001
            self.fault = type(error).__name__
            self._cause = Obstacle.FAULT
        finally:
            cause = self._cause or Obstacle.FAULT
            self.log.record(None, Result.STOPS, cause)
            self._clear_for_sure()
            self.log.record(
                None,
                Result.SWITCH_STAYED_ON
                if self._may_be_set
                else Result.SWITCH_IS_OFF,
            )
        registrar.take_leave()
        return cause

    def _look_again_and_again(self, registrar: Registrar) -> None:
        silent_since: float | None = None
        while not self.reason_to_end():
            try:
                self.require_the_switch()
                registrar.look()
                silent_since = None
            except NotServedError:
                silent_since = None
            except GitHubError:
                now = self.clocks.seconds()
                # A Mac that slept has heard nothing either, so the time
                # counts from the first question without an answer.
                if silent_since is None:
                    silent_since = now
                if now - silent_since > self.patience.silence:
                    raise MustStopError(Obstacle.GITHUB_IS_SILENT) from None
            self._wait_for_the_next_look()

    def _clear_for_sure(self) -> None:
        """Try until it is clear, or off by its own end time."""
        heard = self.asked.times_insisted
        tries = 0
        while self._may_be_set:
            self._try_to_clear()
            tries += 1
            if not self._may_be_set:
                return
            self.log.record(None, Result.WARNING, Obstacle.SWITCH_STAYS)
            if self.clocks.now() >= self.until:
                self._may_be_set = False
            elif self.asked.times_insisted > heard or (
                self.asked.at_once and tries >= _TRIES_AT_ONCE
            ):
                return
            else:
                self.pause(self.patience.answer)

    @property
    def switch_may_be_set(self) -> bool:
        return self._may_be_set


@dataclass
class Post:
    """All that the start and the stop command work with."""

    desk: Desk
    github: GitHub
    keeper: KeepersClient
    host: Host
    notes: Notes
    place: OnePlace
    log: RegistrarLog
    label_prefix: str
    clocks: Clocks
    asked: Asked = field(default_factory=Asked)
    sleep: Callable[[float], None] = time.sleep
    patience: Patience = field(default_factory=Patience)

    @property
    def runners(self) -> Runners:
        return Runners(self.github, self.notes, self.clocks.now)


def _require_a_yes(post: Post) -> Decided:
    desk = post.desk
    if not desk.console.is_a_person:
        raise StepStoppedError("only a person at a terminal can start this")
    if not decide.said_yes(desk):
        raise StepStoppedError(
            "you have not said yes to the walls of this program and image. "
            "Look at: mise run mac-vm:setup"
        )
    if not facts.only_root_can_change_the_programs(desk):
        raise StepStoppedError("others than root can change the programs")
    version = desk.work.version() or {}
    return Decided(version.get("commit", ""), version.get("image", ""))


def _require_a_ready_mac(post: Post, decided: Decided) -> None:
    try:
        if not post.host.on_mains_power():
            raise StepStoppedError(Reason.ON_BATTERY.value)
        if post.host.network().vpn_is_up:
            raise StepStoppedError(Reason.VPN_IS_UP.value)
    except OSError, ValueError, subprocess.SubprocessError:
        raise StepStoppedError(Obstacle.MAC_IS_UNCLEAR.value) from None
    post.desk.console.say(
        "This computes the sum of the image, which takes some minutes."
    )
    try:
        report = post.keeper.report(_SECONDS_FOR_THE_SUMS, sums=True)
    except KEEPER_FAULTS:
        raise StepStoppedError(
            f"{Obstacle.KEEPER_IS_AWAY.value}. Sign in to the account ci-vm "
            "once since the last restart, and come back"
        ) from None
    require_the_decided(report, decided)
    if found_at(report, "sums", "now") != decided.image:
        raise MustStopError(Obstacle.ANOTHER_IMAGE)


def _require_the_strict_approval(github: GitHub) -> None:
    approval = github.read(_APPROVAL)
    if found_at(approval, "approval_policy") != _STRICT_APPROVAL:
        raise StepStoppedError(
            "GitHub does not ask for an approval of each outside "
            "contributor's run. Set that first: the repository's settings, "
            "Actions, General"
        )


def _introduce(post: Post, hours: int) -> None:
    say = post.desk.console.say
    say(f"This lets test jobs of your pull requests run here for {hours} h.")
    say("It sets one variable on GitHub, and registers one runner at a time,")
    say("only while an allowed job waits. Pull requests of these hours give no")
    say("sample for the CI timing tools, so do not start while an experiment")
    say("collects samples. Keep the Mac on power, open and off any VPN.")
    say(f"Ctrl-C or {STOP} lets a job finish. {STOP_NOW}")
    say("deletes its machine at once. Leave this window open.")


def start(post: Post, hours: int) -> int:
    decided = _require_a_yes(post)
    _introduce(post, hours)
    if not post.desk.console.confirm("Shall this start?"):
        post.desk.console.say("Nothing was changed.")
        return 1
    with post.place.taken():
        post.asked.listen()
        _require_a_ready_mac(post, decided)
        _require_the_strict_approval(post.github)
        post.runners.remove_own()
        post.runners.require_none()
        post.asked.may_serve()
        return _serve(post, hours, decided)


def _serve(post: Post, hours: int, decided: Decided) -> int:
    until = post.clocks.now().replace(microsecond=0) + timedelta(hours=hours)
    service = Service(
        Switch(post.github),
        post.asked,
        until,
        post.clocks,
        post.log,
        post.sleep,
        post.patience,
    )
    registrar = Registrar(
        github=post.github,
        jobs=WaitingJobs(post.github, post.label_prefix, post.clocks.now),
        runners=post.runners,
        keeper=post.keeper,
        host=post.host,
        log=post.log,
        guard=service,
        decided=decided,
        clocks=post.clocks,
        patience=post.patience,
    )
    cause = service.serve(registrar)
    if service.fault:
        post.desk.console.say(f"The fault is a {service.fault}.")
    if service.switch_may_be_set:
        post.desk.console.say(f"The switch may still be on: {_BY_HAND}")
        return 1
    post.desk.console.say("The switch is off, and nothing serves.")
    is_planned = cause in {Obstacle.STOP_WAS_ASKED, Obstacle.TIME_IS_OVER}
    return 0 if is_planned else 1


def stop(post: Post, *, at_once: bool) -> int:
    say = post.desk.console.say
    try:
        Switch(post.github).clear()
        is_off = True
        say("The switch is off. No new job comes to this Mac.")
    except GitHubError:
        is_off = False
        say(f"The switch may still be on: {_BY_HAND}")
    holder = post.place.holder()
    if holder is None:
        say("Nothing serves on this Mac.")
        return 0 if _nothing_is_left(post) and is_off else 1
    with suppress(ProcessLookupError):
        os.kill(holder, AT_ONCE if at_once else FINISH)
        os.kill(holder, signal.SIGCONT)
    if not at_once:
        say("A job that runs may finish. The other window says when it ends.")
        return 0 if is_off else 1
    deadline = post.clocks.seconds() + _SECONDS_TO_STOP_AT_ONCE
    while post.place.holder() is not None:
        if post.clocks.seconds() > deadline:
            say("The service did not end in time. Look at the other window.")
            return 1
        post.sleep(0.5)
    say("Nothing serves any more.")
    return 0 if _nothing_is_left(post) and is_off else 1


def _nothing_is_left(post: Post) -> bool:
    say = post.desk.console.say
    try:
        has_no_runner = post.runners.remove_own()
    except GitHubError, NotServedError, OSError:
        has_no_runner = False
    if not has_no_runner:
        say(f"Look at GitHub: perhaps {Obstacle.RUNNER_STAYS.value}.")
    try:
        listed = post.keeper.report(post.patience.report).get("vms")
        has_no_machine = isinstance(listed, list) and not any(
            str(found_at(vm, "name")).startswith(JOB) for vm in listed
        )
    except KEEPER_FAULTS:
        has_no_machine = False
    if not has_no_machine:
        say(
            "A machine may still be there. The keeper deletes it when it has "
            "started, or at the next sign-in to ci-vm."
        )
    return has_no_runner and has_no_machine


def _hours_in(given: str) -> int:
    hours = int(given) if given.isascii() and given.isdigit() else 0
    if not 1 <= hours <= _MOST_HOURS:
        raise StepStoppedError(
            f"it serves for 1 to {_MOST_HOURS} whole hours, not more"
        )
    return hours


def _seconds_with_sleep() -> float:
    return time.clock_gettime(time.CLOCK_MONOTONIC)


def live_post(label_prefix: str) -> Post:
    desk, layout = live_desk(), Layout()
    settings = desk.notes.path.parent
    clocks = Clocks(lambda: datetime.now(UTC), _seconds_with_sleep)
    try:
        account = pwd.getpwnam(ACCOUNT).pw_uid
    except KeyError:
        raise StepStoppedError(f"there is no account {ACCOUNT}") from None
    return Post(
        desk=desk,
        github=GitHub(),
        keeper=KeeperClient(layout.socket, account),
        host=ThisMac(),
        notes=Notes(settings / NOTES),
        place=OnePlace(settings / LOCK),
        log=RegistrarLog(settings / LOG, clocks.now, desk.console.say),
        label_prefix=label_prefix,
        clocks=clocks,
    )


def main(
    label_prefix: str,
    arguments: Sequence[str] | None = None,
    post_for: Callable[[str], Post] = live_post,
) -> int:
    given = sys.argv[1:] if arguments is None else list(arguments)
    is_a_start = given[:1] == ["start"]
    unwind_when_the_terminal_closes()
    try:
        match given:
            case ["start", "--hours", given_hours]:
                hours = _hours_in(given_hours)
                return start(post_for(label_prefix), hours)
            case ["stop"]:
                return stop(post_for(label_prefix), at_once=False)
            case ["stop", "--now"]:
                return stop(post_for(label_prefix), at_once=True)
    except (StepStoppedError, MustStopError, NotServedError) as error:
        print(f"It failed: {error}", file=sys.stderr)
        return 1
    except GitHubError:
        print(
            "It failed: GitHub gave no clear answer. Look at: gh auth status",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        print(
            "You stopped it. Nothing serves."
            if is_a_start
            else "The stop was interrupted. A service may still run, and the "
            f"switch may still be on: {_BY_HAND}",
            file=sys.stderr,
        )
        return 1
    print(_USAGE, file=sys.stderr)
    return 2
