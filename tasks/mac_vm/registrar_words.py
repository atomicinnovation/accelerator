"""The fixed words in which the registrar says what it did and why not."""

import json
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from . import channel, rules


class Obstacle(StrEnum):
    STOP_WAS_ASKED = "you asked to stop"
    TIME_IS_OVER = "the end time of this start is over"
    SWITCH_IS_OFF = "the switch on GitHub is off"
    GITHUB_GAVE_NO_ANSWER = "GitHub gave no clear answer"
    GITHUB_IS_SILENT = "GitHub has given no answer for ten minutes"
    TOO_SLOW = "the last look at GitHub took too long"
    MAC_IS_UNCLEAR = "the state of this Mac cannot be read"
    UNKNOWN_RUNNER = "GitHub lists a runner that this program did not register"
    OLD_RUNNER_STAYS = "a runner of an earlier job is still registered"
    ANOTHER_RUNNER = "GitHub registered another runner than the one asked for"
    KEEPER_IS_AWAY = "the keeper does not answer as it should"
    KEEPER_IS_SLOW = "the keeper made no machine in time"
    ANOTHER_IMAGE = "the keeper or its image is not the one that you decided on"
    WAITED_TOO_LONG = "the job has waited too long"
    NO_LONGER_WAITS = "the job does not wait any more"
    MOVED_ON = "the pull request has moved on since"
    SEVERAL_JOBS = "more than one job of the run asks for a label of this Mac"
    LIST_IS_NOT_WHOLE = "GitHub's list is longer than one page"
    NOBODY_CAME = "the runner got no job in time"
    REFUSED_IN_THE_VM = "the job ended in the machine before its first step"
    RUNNER_LEFT_ITS_JOB = "the runner ended without the job it was made for"
    THREE_REFUSALS = "three jobs were refused within an hour"
    RUNNER_STAYS = (
        "a runner is still registered, or may appear within five minutes. "
        "GitHub keeps one until its job has ended"
    )
    MACHINE_MAY_STAY = "the keeper has not deleted its machine yet"
    SWITCH_STAYS = (
        "the switch may still be on. To be sure, delete the variable "
        "ACCELERATOR_MAC_VM_UNTIL on GitHub. Until then this tries again, and "
        "Ctrl-C ends the tries"
    )
    FAULT = "this program has a fault"


type Cause = Obstacle | rules.Reason | channel.Reason


class Result(StrEnum):
    BEGINS = "begins"
    NOT_SERVED = "not served"
    REFUSED = "refused"
    ENDED = "the machine ended"
    PASSED = "passed"
    FAILED = "failed"
    ENDED_FROM_OUTSIDE = "ended from outside"
    SWITCH_IS_OFF = "the switch is off"
    SWITCH_STAYED_ON = "the switch stayed on"
    WARNING = "warning"
    SERVES = "serves"
    STOPS = "stops"


class NotServedError(Exception):
    """A job gets no runner, and the service goes on."""

    def __init__(self, cause: Cause, *, is_a_refusal: bool = False) -> None:
        super().__init__(cause.value)
        self.cause = cause
        self.is_a_refusal = is_a_refusal


class MustStopError(Exception):
    def __init__(self, cause: Obstacle) -> None:
        super().__init__(cause.value)
        self.cause = cause


class RegistrarLog:
    """Takes only fixed words and GitHub's numbers, so no secret gets in."""

    def __init__(
        self,
        path: Path,
        now: Callable[[], datetime],
        say: Callable[[str], None],
    ) -> None:
        self._path = path
        self._now = now
        self._say = say
        self._told: set[tuple[int | None, Result, Cause | None]] = set()

    def record(
        self, job: int | None, result: Result, cause: Cause | None = None
    ) -> None:
        """Tell each thing once, however often the registrar finds it."""
        if (job, result, cause) in self._told:
            return
        self._told.add((job, result, cause))
        time = self._now()
        subject = f"job {job}" if job else "the registrar"
        because = f", because {cause.value}" if cause else ""
        self._say(f"{time:%H:%M:%S} UTC  {subject}: {result.value}{because}")
        fields = {
            "time": time.isoformat(),
            "job": job,
            "result": result.value,
            "reason": cause.value if cause else "none",
        }
        # A full disk must not cost more than a line.
        with suppress(OSError):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a") as log:
                log.write(json.dumps(fields) + "\n")
