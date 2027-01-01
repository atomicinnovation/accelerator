"""The registrar and the real keeper over a real socket."""

import os
import threading
import time
from datetime import UTC, datetime

import pytest

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.mac_vm.github import GitHub
from tasks.mac_vm.image_record import ImageRecord, sum_of_vm
from tasks.mac_vm.keeper import Keeper, KeeperLog, serve
from tasks.mac_vm.registrar import Clocks, Decided, Patience, Registrar
from tasks.mac_vm.registrar_words import Obstacle
from tasks.mac_vm.tart import Tart
from tasks.mac_vm.waiting_jobs import WaitingJobs
from tasks.mac_vm.wall_site import KeeperClient
from tests.unit.tasks.mac_vm.pretend_github import SECRET
from tests.unit.tasks.mac_vm.served import Served
from tests.unit.tasks.mac_vm.stand_ins import only_on_a_mac, text_under
from tests.unit.tasks.mac_vm.test_keeper import QUICK

pytestmark = only_on_a_mac
COMMIT = "c" * 40
QUICKLY = Patience(
    tick=0.02, between_looks=0.1, ready=30, started=30, deletion=30
)


class Together:
    def __init__(self, folder, layout, mac, stand_in) -> None:
        self.served = Served(folder)
        self.layout, self.stand_in = layout, stand_in
        stand_in.add("image-1")
        layout.commit.parent.mkdir()
        layout.commit.write_text(COMMIT + "\n")
        whole = sum_of_vm(layout.disk_of("image-1"))
        made = datetime.now(UTC)
        layout.image_record.write_text(
            ImageRecord("image-1", whole, made, COMMIT).to_json()
        )
        keeper = Keeper(
            layout,
            Tart(layout, mac),
            mac,
            KeeperLog(layout.log),
            timing=QUICK,
            stay_awake=lambda process: None,
        )
        self.stop = threading.Event()
        self.thread = threading.Thread(
            target=serve, args=(keeper, layout.socket, os.getuid(), self.stop)
        )
        self.thread.start()
        github = GitHub(self.served.github)
        now = self.served.world.now
        self.served.turn_the_switch_on()
        self.registrar = Registrar(
            github=github,
            jobs=WaitingJobs(github, MAC_VM_LABEL_PREFIX, now),
            runners=self.served.runners,
            keeper=KeeperClient(layout.socket, os.getuid()),
            host=mac,
            log=self.served.log,
            guard=self.served.service,
            decided=Decided(COMMIT, whole),
            clocks=Clocks(now, time.monotonic),
            patience=QUICKLY,
        )
        while not layout.socket.exists():
            time.sleep(0.01)

    def close(self) -> None:
        self.stop.set()
        self.thread.join(60)


@pytest.fixture
def together(tmp_path, layout, mac, stand_in):
    together = Together(tmp_path, layout, mac, stand_in)
    yield together
    together.close()


def _end_the_runner_when_it_started(together):
    while "run" not in [task for task, _ in together.stand_in.given]:
        time.sleep(0.01)
    together.served.github.take_the_job()
    together.served.github.end_the_job()
    together.stand_in.mark("done")


def test_a_whole_job_passes_through_a_machine_that_is_gone_after_it(together):
    together.stand_in.guest["run"] = {"until": "done"}
    together.stand_in.save()
    job = threading.Thread(
        target=_end_the_runner_when_it_started, args=(together,)
    )
    job.start()

    together.registrar.look()
    job.join(30)
    together.registrar.look()

    served = together.served
    assert [record["result"] for record in served.records] == [
        "begins",
        "the machine ended",
        "passed",
    ]
    assert together.stand_in.vms == ["image-1"]
    assert SECRET not in text_under(served.folder, together.stand_in.state)
    assert SECRET not in text_under(together.layout.log.parent)


def test_a_stop_at_once_ends_the_machine_that_runs(together):
    together.stand_in.guest["run"] = {"until": "never"}
    together.stand_in.save()

    def stop_it():
        while "run" not in [task for task, _ in together.stand_in.given]:
            time.sleep(0.01)
        together.served.asks_to_stop(at_once=True)

    stopping = threading.Thread(target=stop_it)
    stopping.start()
    together.registrar.look()
    stopping.join(30)

    assert together.stand_in.vms == ["image-1"]
    assert together.served.github.runners == []
    assert together.served.reasons == [Obstacle.STOP_WAS_ASKED.value]
