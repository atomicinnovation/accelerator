import json
import socket
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest

from tasks.mac_vm.channel import Answer, Channel, ChannelError, Reason, Word
from tasks.mac_vm.image_record import ImageRecord, sum_of_vm
from tasks.mac_vm.keeper import Keeper, KeeperLog, serve
from tasks.mac_vm.network_rules import blocks_in
from tasks.mac_vm.network_watch import Timing
from tasks.mac_vm.tart import Tart
from tests.unit.tasks.mac_vm.stand_ins import (
    GIGABYTE,
    VPN_ROUTE,
    StandInMac,
    only_on_a_mac,
    text_under,
)

NOW = datetime(2027, 1, 20, tzinfo=UTC)
CONFIGURATION = b"SECRET-one-job-configuration"
CHOSEN = {"run": 7, "job": "test-unit-mac-vm", "commit": "a" * 40}
JOB = {"ask": "job", "number": 1, **CHOSEN}
QUICK = Timing(
    look_every=0.05,
    public_address_every=0.1,
    job_limit=30,
    configuration_limit=5,
    answer_limit=10,
)


class Running:
    """A keeper that serves, and what a client can do with it."""

    def __init__(self, layout, mac, stand_in, timing=QUICK, client=None):
        self.layout, self.mac, self.stand_in = layout, mac, stand_in
        self.awake: list[int] = []
        self.keeper = Keeper(
            layout,
            Tart(layout, mac),
            mac,
            KeeperLog(layout.log),
            timing=timing,
            now=lambda: NOW,
            stay_awake=self.awake.append,
        )

    def ask(self, request: dict) -> Channel:
        ours, theirs = socket.socketpair(socket.AF_UNIX)
        self.thread = threading.Thread(
            target=self.keeper.answer_one, args=(Channel(theirs),)
        )
        self.thread.start()
        channel = Channel(ours)
        channel.send_line(json.dumps(request).encode())
        return channel

    def finish(self):
        self.thread.join(30)
        assert not self.thread.is_alive()


def _add_image(layout, stand_in, made=NOW):
    stand_in.add("image-1", "a clean image")
    layout.image_record.write_text(
        ImageRecord(
            name="image-1",
            sum=sum_of_vm(layout.disk_of("image-1")),
            made=made,
            commit="c" * 40,
        ).to_json()
    )


@pytest.fixture
def running(layout, mac, stand_in):
    _add_image(layout, stand_in)
    stand_in.guest["run"] = {"until": "job-ended"}
    stand_in.save()
    running = Running(layout, mac, stand_in)
    yield running
    for vm in stand_in.vms:
        if stand_in.is_running(vm):
            running.keeper.clean_up()


def _start(running, request=JOB) -> Channel:
    channel = running.ask(request)
    assert channel.read_answer(20).word == Word.READY
    channel.send_configuration(CONFIGURATION)
    assert channel.read_answer(10) == Answer(Word.STARTED)
    return channel


def _refused(running, request=JOB) -> Reason:
    answer = running.ask(request).read_answer(20)
    running.finish()
    assert answer.word == Word.REFUSED
    return answer.reason


def test_a_vm_lives_for_one_job(running, stand_in):
    channel = _start(running)
    assert stand_in.is_running("job-1")

    stand_in.mark("job-ended")

    assert channel.read_answer(20) == Answer(Word.ENDED)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_the_vm_is_a_copy_of_a_jobs_size_with_every_rule(running, stand_in):
    _start(running)
    stand_in.mark("job-ended")
    running.finish()

    assert ["clone", "image-1", "job-1"] in stand_in.calls
    assert [
        "set",
        "job-1",
        "--cpu=3",
        "--memory=7168",
        "--random-mac",
        "--random-serial",
    ] in stand_in.calls
    [start] = stand_in.starts()
    assert {
        "@host",
        "@peers",
        "192.168.7.20/32",
        "192.168.7.0/24",
        "8.8.4.4/32",
    } <= blocks_in(start)


def test_the_guest_learns_the_chosen_job_before_the_registration(
    running, stand_in
):
    channel = running.ask(JOB)
    channel.read_answer(20)

    tasks = [t for t, _ in stand_in.given if t != "/usr/bin/true"]
    assert tasks == ["rehearse-refusal", "choose"]
    channel.connection.close()
    running.finish()


def test_the_configuration_reaches_the_guest_and_nothing_else(
    running, stand_in, layout, capfd, short_folder
):
    import hashlib

    channel = _start(running)
    stand_in.mark("job-ended")
    channel.read_answer(20)
    running.finish()

    digest = hashlib.sha256(CONFIGURATION).hexdigest()
    assert ["run", digest] in stand_in.given
    secret = CONFIGURATION.decode()
    assert secret not in text_under(short_folder)
    assert secret not in str(stand_in.calls) + str(stand_in.environments)
    assert secret not in "".join(capfd.readouterr())


@pytest.mark.parametrize("failing", ["exec", "stop", "delete", "clone", "set"])
def test_no_failure_shows_the_configuration(
    running, stand_in, failing, short_folder, capfd
):
    channel = running.ask(JOB)
    channel.read_answer(20)
    stand_in.save(fails=[failing] if failing == "exec" else [])
    channel.send_configuration(CONFIGURATION)
    if failing != "exec":
        stand_in.save(fails=[failing])
        time.sleep(0.2)
        stand_in.save(fails=[])
    stand_in.mark("job-ended")
    running.finish()

    secret = CONFIGURATION.decode()
    assert secret not in text_under(short_folder)
    assert secret not in "".join(capfd.readouterr())


def test_a_job_that_the_other_end_cancels_leaves_nothing(running, stand_in):
    channel = _start(running)

    channel.connection.close()
    running.finish()

    assert stand_in.vms == ["image-1"]


def test_a_client_that_left_early_is_in_the_log(running, layout, stand_in):
    channel = running.ask(JOB)
    channel.connection.close()
    running.finish()

    [line] = layout.log.read_text().splitlines()
    assert json.loads(line)["result"] == "ended"
    assert stand_in.vms == ["image-1"]


def test_a_job_that_runs_too_long_is_ended(layout, mac, stand_in, running):
    running.keeper.timing = Timing(0.05, 60, 0.3, 5, 10)
    channel = _start(running)

    assert channel.read_answer(20) == Answer(Word.ENDED, Reason.TOO_LONG)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_a_job_may_run_for_an_hour():
    assert Timing().job_limit == 60 * 60
    assert Timing().look_every == 15
    assert Timing().public_address_every == 5 * 60


def test_a_vm_that_dies_ends_the_job(running, stand_in):
    channel = _start(running)

    stand_in.mark("shut-down")

    assert channel.read_answer(20) == Answer(Word.ENDED, Reason.VM_FAILED)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_the_mac_stays_awake_while_a_vm_runs(running, stand_in):
    _start(running)
    assert len(running.awake) == 1
    stand_in.mark("job-ended")
    running.finish()


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"mains": False}, Reason.ON_BATTERY),
        ({"free": 50 * GIGABYTE - 1}, Reason.DISK_IS_LOW),
        ({"routes": VPN_ROUTE}, Reason.VPN_IS_UP),
        ({"address": None}, Reason.NO_PUBLIC_ADDRESS),
        ({"interfaces": ""}, Reason.NO_PUBLIC_ADDRESS),
    ],
)
def test_no_vm_starts_when(running, mac, stand_in, change, reason):
    for name, value in change.items():
        setattr(mac, name, value)

    assert _refused(running) == reason
    assert stand_in.starts() == []
    assert stand_in.vms == ["image-1"]


def test_a_changed_image_is_refused(running, layout, stand_in):
    (layout.disk_of("image-1") / "disk.img").write_text("a clean imagE")

    assert _refused(running) == Reason.IMAGE_CHANGED
    assert stand_in.starts() == []


def test_a_missing_image_is_refused(running, layout):
    layout.image_record.unlink()

    assert _refused(running) == Reason.IMAGE_IS_MISSING


@pytest.mark.parametrize(
    ("days", "answer"),
    [
        (45, Answer(Word.READY)),
        (46, Answer(Word.READY, Reason.IMAGE_IS_GETTING_OLD)),
        (60, Answer(Word.READY, Reason.IMAGE_IS_GETTING_OLD)),
        (61, Answer(Word.REFUSED, Reason.IMAGE_IS_TOO_OLD)),
    ],
)
def test_an_image_gets_too_old(running, layout, stand_in, days, answer):
    record = json.loads(layout.image_record.read_text())
    record["made"] = (NOW - timedelta(days=days)).isoformat()
    layout.image_record.write_text(json.dumps(record))

    channel = running.ask(JOB)

    assert channel.read_answer(20) == answer
    channel.connection.close()
    running.finish()


def test_a_second_job_finds_no_place(running, stand_in):
    first = _start(running)
    first_thread = running.thread

    assert _refused(running, {**JOB, "number": 2}) == Reason.LIMIT_REACHED
    assert stand_in.is_running("job-1")

    first.connection.close()
    first_thread.join(30)


def test_a_start_check_that_lets_a_false_event_through_is_refused(
    running, stand_in
):
    stand_in.guest["rehearse-refusal"] = {"says": "open\n"}
    stand_in.save()

    assert _refused(running) == Reason.START_CHECK_IS_OPEN
    assert stand_in.vms == ["image-1"]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"routes": StandInMac().routes + VPN_ROUTE}, Reason.VPN_IS_UP),
        (
            {"interfaces": StandInMac().interfaces.replace(".20", ".21")},
            Reason.NETWORK_CHANGED,
        ),
        ({"address": "8.8.4.5"}, Reason.NETWORK_CHANGED),
        ({"address": None}, Reason.NO_PUBLIC_ADDRESS),
    ],
)
def test_a_running_vm_is_stopped_when_the_network_changes(
    running, mac, stand_in, change, reason
):
    channel = _start(running)

    for name, value in change.items():
        setattr(mac, name, value)

    assert channel.read_answer(20) == Answer(Word.ENDED, reason)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_one_failed_read_of_the_public_address_is_forgiven(
    running, mac, stand_in
):
    channel = _start(running)
    reads = []

    def one_failure():
        reads.append(1)
        if len(reads) == 1:
            from tasks.mac_vm.host_state import HostStateError

            raise HostStateError("no answer")
        return "8.8.4.4"

    mac.public_address = one_failure
    while len(reads) < 4:
        time.sleep(0.02)

    assert stand_in.is_running("job-1")
    stand_in.mark("job-ended")
    assert channel.read_answer(20) == Answer(Word.ENDED)
    running.finish()


def test_a_second_vm_does_not_stop_the_first(running, mac, stand_in):
    job = _start(running)
    job_thread = running.thread
    mac.interfaces += (
        "bridge100: flags=1<UP> mtu 1500\n"
        "\tinet 192.168.64.1 netmask 0xffffff00\n"
    )
    test = running.ask({"ask": "test copy", "number": 2})
    assert test.read_answer(20).word == Word.READY
    time.sleep(0.3)

    assert stand_in.is_running("job-1")
    test.connection.close()
    running.finish()
    job.connection.close()
    job_thread.join(30)


def test_a_start_deletes_what_a_crash_left(running, stand_in):
    stand_in.add("job-9")
    stand_in.add("test-9")
    stand_in.add("base-26")

    running.keeper.clean_up()

    assert stand_in.vms == ["base-26", "image-1"]


@pytest.mark.parametrize(
    "request_",
    [
        {},
        {"ask": "shell"},
        {**JOB, "number": "1; rm"},
        {**JOB, "number": -1},
        {**JOB, "commit": "main"},
        {**JOB, "job": "../../etc"},
        {**JOB, "more": 1},
        {"ask": "test copy", "number": 1, "opened": "0.0.0.0/0"},
        {"ask": "test copy", "number": 1, "device": "everything"},
    ],
)
def test_a_strange_request_is_refused(running, request_, stand_in):
    assert _refused(running, request_) == Reason.BAD_REQUEST
    assert stand_in.starts() == []


def test_the_log_has_fixed_words_and_a_number_only(running, layout, stand_in):
    channel = _start(running)
    stand_in.mark("job-ended")
    channel.read_answer(20)
    running.finish()

    lines = [json.loads(x) for x in layout.log.read_text().splitlines()]
    assert lines == [
        {
            "time": NOW.isoformat(),
            "vm": "job-1",
            "result": "ended",
            "reason": "none",
        }
    ]


def test_an_opened_test_copy_never_takes_a_configuration(running, stand_in):
    channel = running.ask(
        {"ask": "test copy", "number": 1, "opened": "10.213.77.1"}
    )
    assert channel.read_answer(20).word == Word.READY

    channel.send_configuration(CONFIGURATION)

    assert channel.read_answer(20) == Answer(Word.ENDED, Reason.BAD_REQUEST)
    running.finish()
    assert "run" not in [task for task, _ in stand_in.given]


@only_on_a_mac
def test_only_the_maintainers_account_is_served(
    running, layout, mac, monkeypatch
):
    stop = threading.Event()
    server = threading.Thread(
        target=serve, args=(running.keeper, layout.socket, 99999, stop)
    )
    server.start()
    try:
        client = socket.socket(socket.AF_UNIX)
        while not layout.socket.exists():
            time.sleep(0.01)
        client.connect(str(layout.socket))
        with pytest.raises(ChannelError):
            Channel(client).read_answer(5)
    finally:
        stop.set()
        server.join(10)


def test_the_socket_appears_only_when_the_keeper_listens(
    running, layout, monkeypatch
):
    seen = []

    class Listening(socket.socket):
        def listen(self, *arguments):
            seen.append(layout.socket.exists())
            super().listen(*arguments)

    monkeypatch.setattr("tasks.mac_vm.keeper.socket.socket", Listening)
    stop = threading.Event()
    stop.set()

    serve(running.keeper, layout.socket, 1, stop)

    assert seen == [False]
    assert not layout.socket.exists()
