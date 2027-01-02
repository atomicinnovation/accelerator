"""Serves one waiting job at a time with one machine and one runner."""

import subprocess
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

from . import allowed
from .answers import found_at
from .channel import Answer, ChannelError, Reason, Word
from .github import GitHub, GitHubError
from .host_state import Host
from .keeper import DISK, LEAST_FREE_BYTES
from .registrar_words import (
    Cause,
    MustStopError,
    NotServedError,
    Obstacle,
    RegistrarLog,
    Result,
)
from .runners import Runners, new_name
from .tart import JOB
from .waiting_jobs import LONGEST_WAIT, WaitingJob, WaitingJobs
from .wall_site import SiteError

_LATEST_START = timedelta(minutes=11)
_TOO_MANY_REFUSALS = 3
_REFUSALS_COUNT_FOR = timedelta(hours=1)
_GITHUB_KNOWS_THE_RUNNER_AFTER = timedelta(minutes=1)
_STEPS_OF_THE_RUNNER_ITSELF = frozenset(
    {"Set up job", "Set up runner", "Complete runner", "Complete job"}
)
KEEPER_FAULTS = (
    ChannelError,
    RecursionError,
    SiteError,
    TypeError,
    ValueError,
)


class KeepersChannel(Protocol):
    def has_input(self, seconds: float) -> bool: ...

    def read_answer(self, seconds: float) -> Answer: ...

    def send_configuration(self, configuration: bytes) -> None: ...

    def close(self) -> None: ...


class KeepersClient(Protocol):
    def connect(self, request: dict[str, object]) -> KeepersChannel: ...

    def answers(self) -> bool: ...

    def report(
        self, seconds: float = ..., **given: object
    ) -> dict[str, object]: ...


class Guard(Protocol):
    """Says whether the service may go on."""

    @property
    def ends_at_once(self) -> bool: ...

    def reason_to_end(self) -> Obstacle | None: ...

    def pulse(self) -> None: ...

    def require_the_switch(self) -> None: ...

    def pause(self, seconds: float) -> None: ...


@dataclass(frozen=True)
class Decided:
    """The program and the image that the person said yes to."""

    commit: str
    image: str


@dataclass(frozen=True)
class Patience:
    tick: float = 0.5
    between_looks: float = 30
    ready: float = 7 * 60
    started: float = 60
    answer: float = 10
    report: float = 60
    last_look: float = 60
    silence: float = 10 * 60
    job: float = 65 * 60
    end_after_the_job: float = 2 * 60
    deletion: float = 2 * 60


@dataclass(frozen=True)
class Clocks:
    now: Callable[[], datetime]
    # This one must go on while the Mac sleeps.
    seconds: Callable[[], float]


@dataclass(frozen=True)
class _EndedMachine:
    job: int
    runner: str
    cause: Cause
    at: datetime

    @property
    def ended_by_itself(self) -> bool:
        return self.cause in {Reason.NONE, Reason.VM_FAILED}


@dataclass
class _FollowedJob:
    """What GitHub showed of a job, in seconds of the clock."""

    job: WaitingJob
    runner: str
    asked: float
    silent_since: float | None = None
    ended: float | None = None


def _job(number: int) -> str:
    return f"repos/{allowed.REPOSITORY}/actions/jobs/{number}"


def _a_step_ran(job: object) -> bool:
    steps = found_at(job, "steps")
    return any(
        found_at(step, "name") not in _STEPS_OF_THE_RUNNER_ITSELF
        and found_at(step, "conclusion") in {"success", "failure"}
        for step in (steps if isinstance(steps, list) else [])
    )


def require_the_decided(report: dict[str, object], decided: Decided) -> None:
    found = (report.get("commit"), report.get("image"))
    if found != (decided.commit, decided.image):
        raise MustStopError(Obstacle.ANOTHER_IMAGE)


def machines_of_jobs_in(report: dict[str, object]) -> set[str] | None:
    """Name also those that are still to be made. Give none in doubt."""
    made, places = report.get("vms"), report.get("places")
    if not isinstance(made, list) or not isinstance(places, list):
        return None
    names = [*(found_at(vm, "name") for vm in made), *places]
    return {name for name in map(str, names) if name.startswith(JOB)}


@dataclass
class Registrar:
    github: GitHub
    jobs: WaitingJobs
    runners: Runners
    keeper: KeepersClient
    host: Host
    log: RegistrarLog
    guard: Guard
    decided: Decided
    clocks: Clocks
    patience: Patience = field(default_factory=Patience)
    _tried: set[int] = field(default_factory=set)
    _unsettled: list[_EndedMachine] = field(default_factory=list)
    _refused_at: dict[int, datetime] = field(default_factory=dict)

    def look(self) -> None:
        """Serve one waiting job at most."""
        if not self.keeper.answers():
            raise MustStopError(Obstacle.KEEPER_IS_AWAY)
        self._settle()
        self.runners.remove_own()
        for run, job in self.jobs.found():
            if job in self._tried:
                continue
            self._consider(run, job)
            if job in self._tried:
                return

    def _consider(self, run: int, job: int) -> None:
        try:
            chosen = self.jobs.admitted_for_now(run, job)
            self._require_a_good_moment()
            self.runners.require_none()
            self._require_the_decided_keeper()
            # Each try costs a machine, and the watcher moves a job that waits.
            self._tried.add(job)
            self._serve(chosen)
        except NotServedError as error:
            if error.is_a_refusal:
                self._refuse(job, error.cause)
            else:
                self.log.record(job, Result.NOT_SERVED, error.cause)
        except GitHubError:
            self.log.record(
                job, Result.NOT_SERVED, Obstacle.GITHUB_GAVE_NO_ANSWER
            )
            raise

    def _refuse(self, job: int, cause: Cause) -> None:
        self.log.record(job, Result.REFUSED, cause)
        now = self.clocks.now()
        self._refused_at.setdefault(job, now)
        recent = [
            at
            for at in self._refused_at.values()
            if now - at < _REFUSALS_COUNT_FOR
        ]
        if len(recent) >= _TOO_MANY_REFUSALS:
            raise MustStopError(Obstacle.THREE_REFUSALS)

    def _require_that_it_may_go_on(self) -> None:
        if cause := self.guard.reason_to_end():
            raise NotServedError(cause)

    def _require_a_good_moment(self) -> None:
        self._require_that_it_may_go_on()
        try:
            has_mains_power = self.host.on_mains_power()
            vpn_is_up = self.host.network().vpn_is_up
            free = self.host.free_bytes(DISK)
        except OSError, ValueError, subprocess.SubprocessError:
            raise NotServedError(Obstacle.MAC_IS_UNCLEAR) from None
        if not has_mains_power:
            raise NotServedError(Reason.ON_BATTERY)
        if vpn_is_up:
            raise NotServedError(Reason.VPN_IS_UP)
        if free < LEAST_FREE_BYTES:
            raise NotServedError(Reason.DISK_IS_LOW)

    def _require_the_decided_keeper(self) -> None:
        try:
            report = self.keeper.report(self.patience.report)
        except KEEPER_FAULTS:
            raise MustStopError(Obstacle.KEEPER_IS_AWAY) from None
        require_the_decided(report, self.decided)

    def _serve(self, job: WaitingJob) -> None:
        self.log.record(job.number, Result.BEGINS)
        try:
            keeper = self.keeper.connect(job.request)
        except ChannelError, SiteError:
            raise MustStopError(Obstacle.KEEPER_IS_AWAY) from None
        runner = new_name(job.run)
        try:
            warning = self._await_the_machine(keeper)
            if warning is not Reason.NONE:
                self.log.record(job.number, Result.WARNING, warning)
            keeper.send_configuration(self._register(job, runner))
            self._await(keeper, Word.STARTED, self.patience.started)
            ended = self._accompany(job, runner, keeper)
        except ChannelError:
            raise NotServedError(Obstacle.KEEPER_IS_AWAY) from None
        finally:
            keeper.close()
            with suppress(GitHubError, NotServedError, OSError):
                self.runners.remove_own()
            self._wait_until_deleted(job.number)
        self.log.record(job.number, Result.ENDED, ended)
        self._unsettled.append(
            _EndedMachine(job.number, runner, ended, self.clocks.now())
        )

    def _await_the_machine(self, keeper: KeepersChannel) -> Reason:
        return self._await(
            keeper, Word.READY, self.patience.ready, has_a_runner=False
        )

    def _await(
        self,
        keeper: KeepersChannel,
        word: Word,
        seconds: float,
        *,
        has_a_runner: bool = True,
    ) -> Reason:
        deadline = self.clocks.seconds() + seconds
        while not keeper.has_input(self.patience.tick):
            if self.guard.ends_at_once or not has_a_runner:
                self._require_that_it_may_go_on()
            self.guard.pulse()
            if self.clocks.seconds() > deadline:
                raise NotServedError(Obstacle.KEEPER_IS_SLOW)
        answer = keeper.read_answer(self.patience.answer)
        if answer.word is word:
            return answer.reason
        if answer.word in {Word.REFUSED, Word.ENDED}:
            raise NotServedError(answer.reason)
        raise NotServedError(Obstacle.KEEPER_IS_AWAY)

    def _register(self, job: WaitingJob, runner: str) -> bytes:
        began = self.clocks.seconds()
        self._require_a_good_moment()
        self.runners.require_none()
        if self.jobs.admitted_by_new_answers(job.run, job.number) != job:
            raise NotServedError(Obstacle.MOVED_ON)
        self.guard.require_the_switch()
        self._require_that_it_may_go_on()
        if self.clocks.seconds() - began > self.patience.last_look:
            raise NotServedError(Obstacle.TOO_SLOW)
        self.jobs.require_an_age_of_at_most(LONGEST_WAIT, job.queued)
        configuration = self.runners.register(runner, job.label)
        self.jobs.require_an_age_of_at_most(_LATEST_START, job.queued)
        self._require_that_it_may_go_on()
        return configuration

    def _accompany(
        self, job: WaitingJob, runner: str, keeper: KeepersChannel
    ) -> Cause:
        began = self.clocks.seconds()
        followed = _FollowedJob(job, runner, asked=began)
        while not keeper.has_input(self.patience.tick):
            if self.guard.ends_at_once:
                return Obstacle.STOP_WAS_ASKED
            self.guard.pulse()
            if self.clocks.seconds() - began > self.patience.job:
                return Reason.TOO_LONG
            if cause := self._end_on_github(followed):
                return cause
        return keeper.read_answer(self.patience.answer).reason

    def _end_on_github(self, followed: _FollowedJob) -> Cause | None:
        now = self.clocks.seconds()
        if followed.ended is not None:
            is_over = now - followed.ended > self.patience.end_after_the_job
            return Reason.NONE if is_over else None
        if now - followed.asked < self.patience.between_looks:
            return None
        followed.asked = now
        try:
            shown = self.github.read_if_changed(_job(followed.job.number))
            cause = self._has_lost_its_job(shown, followed.job, followed.runner)
        except GitHubError:
            if followed.silent_since is None:
                followed.silent_since = now
            if now - followed.silent_since > self.patience.silence:
                raise MustStopError(Obstacle.GITHUB_IS_SILENT) from None
            return None
        followed.silent_since = None
        if found_at(shown, "status") == "completed":
            followed.ended = now
        return cause

    def _has_lost_its_job(
        self, shown: object, job: WaitingJob, runner: str
    ) -> Obstacle | None:
        status = found_at(shown, "status")
        if status != "queued":
            name = found_at(shown, "runner_name")
            may_get_a_name = not name and status != "completed"
            is_ours = name == runner or may_get_a_name
            return None if is_ours else Obstacle.NO_LONGER_WAITS
        waited = self.clocks.now() - job.queued
        if waited <= _LATEST_START or not self.runners.is_free_to_go(runner):
            return None
        return Obstacle.NOBODY_CAME

    def _wait_until_deleted(self, job: int) -> None:
        deadline = self.clocks.seconds() + self.patience.deletion
        while self.clocks.seconds() < deadline:
            try:
                report = self.keeper.report(self.patience.report)
            except KEEPER_FAULTS:
                break
            machines = machines_of_jobs_in(report)
            if machines is None:
                break
            if f"{JOB}{job}" not in machines:
                return
            self.guard.pulse()
            self.guard.pause(1)
        self.log.record(job, Result.WARNING, Obstacle.MACHINE_MAY_STAY)

    def take_leave(self) -> None:
        """Say what is left, once no other job is served."""
        with suppress(GitHubError, MustStopError):
            self._settle()
        try:
            is_clean = self.runners.remove_own()
        except GitHubError, NotServedError, OSError:
            is_clean = False
        if not is_clean:
            self.log.record(None, Result.WARNING, Obstacle.RUNNER_STAYS)

    def _settle(self) -> None:
        for machine in tuple(self._unsettled):
            shown = self.github.find(_job(machine.job))
            is_ours = found_at(shown, "runner_name") == machine.runner
            if is_ours and found_at(shown, "status") == "completed":
                self._unsettled.remove(machine)
                self._judge(machine, shown)
            elif not is_ours and self._is_known_by_now(machine):
                self._unsettled.remove(machine)
                if machine.ended_by_itself:
                    self._refuse(machine.job, Obstacle.RUNNER_LEFT_ITS_JOB)

    def _is_known_by_now(self, machine: _EndedMachine) -> bool:
        age = self.clocks.now() - machine.at
        return age >= _GITHUB_KNOWS_THE_RUNNER_AFTER

    def _judge(self, machine: _EndedMachine, shown: object) -> None:
        conclusion = found_at(shown, "conclusion")
        was_ended_from_outside = (
            not machine.ended_by_itself or conclusion == "cancelled"
        )
        if not _a_step_ran(shown):
            if was_ended_from_outside:
                self.log.record(machine.job, Result.ENDED_FROM_OUTSIDE)
            else:
                self._refuse(machine.job, Obstacle.REFUSED_IN_THE_VM)
            return
        has_passed = conclusion == "success"
        self.log.record(
            machine.job, Result.PASSED if has_passed else Result.FAILED
        )
