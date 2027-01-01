"""A registrar and its service among pretended neighbours."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.mac_vm.channel import Reason, Word
from tasks.mac_vm.github import GitHub
from tasks.mac_vm.registrar import Clocks, Decided, Registrar
from tasks.mac_vm.registrar_words import RegistrarLog
from tasks.mac_vm.runners import Runners
from tasks.mac_vm.serving import Asked, Service, Switch
from tasks.mac_vm.step_runner import Notes
from tasks.mac_vm.waiting_jobs import WaitingJobs
from tests.unit.tasks.mac_vm.pretend_github import (
    SWITCH,
    PretendGitHub,
    World,
    text_of,
)
from tests.unit.tasks.mac_vm.pretend_keeper import (
    COMMIT,
    IMAGE,
    PretendChannel,
    PretendKeeper,
)
from tests.unit.tasks.mac_vm.stand_ins import StandInMac


class Served:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.world = World()
        self.github = PretendGitHub(self.world)
        self.keeper = PretendKeeper(self.world)
        self.mac = StandInMac()
        self.asked = Asked()
        self.lines: list[str] = []
        self.notes = Notes(folder / "registrar.json")
        self.log = RegistrarLog(
            folder / "registrar.jsonl", self.world.now, self.lines.append
        )
        self.clocks = Clocks(self.world.now, self.world.seconds)
        github = GitHub(self.github)
        self.runners = Runners(github, self.notes, self.world.now)
        self.service = Service(
            Switch(github),
            self.asked,
            self.world.now() + timedelta(hours=8),
            self.clocks,
            self.log,
            self.world.wait,
        )
        self.registrar = Registrar(
            github=github,
            jobs=WaitingJobs(github, MAC_VM_LABEL_PREFIX, self.world.now),
            runners=self.runners,
            keeper=self.keeper,
            host=self.mac,
            log=self.log,
            guard=self.service,
            decided=Decided(COMMIT, IMAGE),
            clocks=self.clocks,
        )

    def turn_the_switch_on(self, hours: float = 8) -> None:
        until = self.world.now() + timedelta(hours=hours)
        self.github.variables[SWITCH] = text_of(until)

    def serve(self) -> Any:
        return self.service.serve(self.registrar)

    def the_job_runs_for(
        self, seconds: float, conclusion: str = "success", **changes: Any
    ) -> None:
        """Let each runner take its job, and end its machine after it."""

        def configured(channel: PretendChannel) -> None:
            channel.say(Word.STARTED)
            self.world.in_(10, self.github.take_the_job)
            self.world.in_(
                seconds, lambda: self.github.end_the_job(conclusion, **changes)
            )
            self.world.in_(
                seconds + 5, lambda: channel.say(Word.ENDED, Reason.NONE)
            )

        self.keeper.when_configured = configured

    def asks_to_stop(self, *, at_once: bool = False) -> None:
        self.asked.to_stop = True
        self.asked.times_insisted += 1
        self.asked.at_once = at_once

    @property
    def records(self) -> list[dict[str, Any]]:
        file = self.folder / "registrar.jsonl"
        if not file.exists():
            return []
        return [json.loads(line) for line in file.read_text().splitlines()]

    @property
    def results(self) -> list[str]:
        return [record["result"] for record in self.records]

    @property
    def reasons(self) -> list[str]:
        return [
            record["reason"]
            for record in self.records
            if record["reason"] != "none"
        ]

    @property
    def switch_is_on(self) -> bool:
        return SWITCH in self.github.variables
