"""The one-job runners that this program registers, and nobody else's."""

import re
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from . import allowed
from .answers import found_at, moment, number, text
from .github import GitHub, GitHubError
from .registrar_words import MustStopError, NotServedError, Obstacle
from .step_runner import Notes

_RUNNERS = f"repos/{allowed.REPOSITORY}/actions/runners"
_MOST_LISTED = 100
_DEFAULT_GROUP = 1
_A_REGISTRATION_APPEARS_WITHIN = timedelta(minutes=5)
_CONFIGURATION = re.compile(r"[A-Za-z0-9+/=_-]{1,200000}")
_NOTE = "runners"
_UNANSWERED = "runners without an answer"


def whole_list(document: object, key: str) -> list[object]:
    found = found_at(document, key)
    if not isinstance(found, list):
        raise GitHubError("the answer has another shape")
    if found_at(document, "total_count") != len(found):
        raise NotServedError(Obstacle.LIST_IS_NOT_WHOLE)
    return found


def new_name(run: int) -> str:
    return f"mac-vm-{run}-{secrets.token_hex(8)}"


def _is_the_one_asked_for(given: object, name: str, label: str) -> bool:
    labels = found_at(given, "runner", "labels")
    return (
        found_at(given, "runner", "name") == name
        and number(found_at(given, "runner", "id")) is not None
        and isinstance(labels, list)
        and [found_at(each, "name") for each in labels] == [label]
    )


class Runners:
    """Notes each name before GitHub hears it, so no runner is forgotten."""

    def __init__(
        self, github: GitHub, notes: Notes, now: Callable[[], datetime]
    ) -> None:
        self._github = github
        self._notes = notes
        self._now = now

    def _own(self) -> dict[str, datetime | None]:
        noted = self._notes.read(_NOTE)
        return {name: moment(since) for name, since in noted.items()}

    def _note(self, name: str, note: str = _NOTE) -> None:
        since = f"{self._now():%Y-%m-%dT%H:%M:%SZ}"
        noted = self._notes.read(note)
        self._notes.write(note, {**noted, name: since})

    def _forget(self, name: str, note: str = _NOTE) -> None:
        noted = self._notes.read(note)
        self._notes.write(
            note, {key: since for key, since in noted.items() if key != name}
        )

    def _registered(self) -> dict[str, int]:
        listed = self._github.read(f"{_RUNNERS}?per_page={_MOST_LISTED}")
        found: dict[str, int] = {}
        for runner in whole_list(listed, "runners"):
            name = text(found_at(runner, "name"))
            runner_number = number(found_at(runner, "id"))
            if name is None or runner_number is None or name in found:
                raise GitHubError("the list of runners cannot be read")
            found[name] = runner_number
        return found

    def require_none(self) -> None:
        registered = set(self._registered())
        if registered - set(self._own()):
            raise MustStopError(Obstacle.UNKNOWN_RUNNER)
        if registered:
            raise NotServedError(Obstacle.OLD_RUNNER_STAYS)

    def remove_own(self) -> bool:
        """Remove each runner of ours, and say whether none can be left."""
        own = self._own()
        if not own:
            return True
        registered = self._registered()
        unanswered = self._notes.read(_UNANSWERED)
        left = False
        for name, since in own.items():
            if name not in registered:
                if self._can_no_longer_appear(since):
                    self._forget(name)
                    self._forget(name, _UNANSWERED)
                elif name in unanswered:
                    left = True
            elif self._is_removed(registered[name]):
                # GitHub's list may show it for a while, and it is still ours.
                self._note(name)
                self._forget(name, _UNANSWERED)
            else:
                left = True
        return not left

    def _can_no_longer_appear(self, since: datetime | None) -> bool:
        # A registration whose answer was lost can still be on its way.
        return (
            since is None
            or self._now() - since > _A_REGISTRATION_APPEARS_WITHIN
        )

    def _is_removed(self, runner: int) -> bool:
        reply = self._github.change("DELETE", f"{_RUNNERS}/{runner}")
        return reply.status in {204, 404}

    def is_free_to_go(self, name: str) -> bool:
        """Remove a runner, unless GitHub says that it has a job by now."""
        registered = self._registered()
        return name not in registered or self._is_removed(registered[name])

    def register(self, name: str, label: str) -> bytes:
        """Give the configuration of one runner. It is a secret."""
        self._note(name)
        self._note(name, _UNANSWERED)
        reply = self._github.change(
            "POST",
            f"{_RUNNERS}/generate-jitconfig",
            {
                "name": name,
                "runner_group_id": _DEFAULT_GROUP,
                "labels": [label],
                "work_folder": "_work",
            },
        )
        if reply.status < 500:
            self._forget(name, _UNANSWERED)
        if reply.status != 201:
            raise GitHubError(f"the answer has the status {reply.status}")
        given = reply.document
        configuration = text(found_at(given, "encoded_jit_config")) or ""
        if not _is_the_one_asked_for(
            given, name, label
        ) or not _CONFIGURATION.fullmatch(configuration):
            raise MustStopError(Obstacle.ANOTHER_RUNNER)
        return configuration.encode()
