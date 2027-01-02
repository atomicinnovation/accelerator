"""A pretended keeper whose machines live in the time of a `World`."""

from collections.abc import Callable
from typing import Any

from tasks.mac_vm.channel import Answer, ChannelError, Reason, Word
from tasks.mac_vm.wall_site import SiteError
from tests.unit.tasks.mac_vm.pretend_github import World

COMMIT, IMAGE = "c" * 40, "d" * 64


class PretendChannel:
    def __init__(self, keeper: PretendKeeper, vm: str) -> None:
        self._keeper, self.vm = keeper, vm
        self._answers: list[Answer] = []
        self.configurations: list[bytes] = []
        self.is_closed = False
        self.has_left = False

    def say(self, word: Word, reason: Reason = Reason.NONE) -> None:
        self._answers.append(Answer(word, reason))

    def leave(self) -> None:
        self.has_left = True

    def has_input(self, seconds: float) -> bool:
        if not self._answers and not self.has_left:
            self._keeper.world.wait(seconds)
        return bool(self._answers) or self.has_left

    def read_answer(self, seconds: float) -> Answer:
        if not self._answers:
            raise ChannelError("the other end left")
        return self._answers.pop(0)

    def send_configuration(self, configuration: bytes) -> None:
        if self.has_left:
            raise ChannelError("the other end left")
        self.configurations.append(configuration)
        self._keeper.when_configured(self)

    def close(self) -> None:
        self.is_closed = True
        self._keeper.machine_ends(self)


class PretendKeeper:
    def __init__(self, world: World) -> None:
        self.world = world
        self.is_there = True
        self.commit: object = COMMIT
        self.image: object = IMAGE
        self.sum_now: object = IMAGE
        self.requests: list[dict[str, Any]] = []
        self.channels: list[PretendChannel] = []
        self.vms: set[str] = set()
        self.places: object = []
        self.warning = Reason.NONE
        self.ready_after: float | None = 60
        self.refuses: Reason | None = None
        self.deletes_after = 5.0
        self.when_configured: Callable[[PretendChannel], None] = (
            lambda channel: channel.say(Word.STARTED)
        )

    def connect(self, request: dict[str, Any]) -> PretendChannel:
        if not self.is_there:
            raise SiteError("the keeper does not answer")
        self.requests.append(request)
        channel = PretendChannel(self, f"job-{request['number']}")
        self.channels.append(channel)
        if self.refuses:
            channel.say(Word.REFUSED, self.refuses)
            return channel
        self.vms.add(channel.vm)
        if self.ready_after is not None:
            self.world.in_(
                self.ready_after, lambda: channel.say(Word.READY, self.warning)
            )
        return channel

    def answers(self) -> bool:
        return self.is_there

    def machine_ends(self, channel: PretendChannel) -> None:
        self.world.in_(self.deletes_after, lambda: self.vms.discard(channel.vm))

    def report(self, seconds: float = 0, **given: object) -> dict[str, Any]:
        if not self.is_there:
            raise SiteError("the keeper does not answer")
        return {
            "commit": self.commit,
            "image": self.image,
            "vms": [{"name": vm, "running": True} for vm in sorted(self.vms)],
            "places": self.places,
            "sums": {"now": self.sum_now} if given.get("sums") else None,
        }
