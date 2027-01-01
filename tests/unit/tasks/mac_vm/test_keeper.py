import contextlib
import json
import os
import socket
import subprocess
import threading
import time
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from tasks.mac_vm.channel import Answer, Channel, ChannelError, Reason, Word
from tasks.mac_vm.image_record import ImageRecord, sum_of_vm
from tasks.mac_vm.keeper import Keeper, KeeperLog, account_facts, serve
from tasks.mac_vm.network_rules import blocks_in
from tasks.mac_vm.network_watch import Timing
from tasks.mac_vm.requests import ReportRequest
from tasks.mac_vm.tart import Tart, TartError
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
    configuration_limit=25,
    answer_limit=25,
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
    assert channel.read_answer(60).word == Word.READY
    channel.send_configuration(CONFIGURATION)
    assert channel.read_answer(60) == Answer(Word.STARTED)
    return channel


def _refused(running, request=JOB) -> Reason:
    answer = running.ask(request).read_answer(60)
    running.finish()
    assert answer.word == Word.REFUSED
    return answer.reason


def test_a_vm_lives_for_one_job(running, stand_in):
    channel = _start(running)
    assert stand_in.is_running("job-1")

    stand_in.mark("job-ended")

    assert channel.read_answer(60) == Answer(Word.ENDED)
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
    channel.read_answer(60)

    tasks = [t for t, _ in stand_in.given if t not in {"/usr/bin/true", GITHUB}]
    assert tasks == ["rehearse-refusal", "choose"]
    channel.connection.close()
    running.finish()


def test_the_configuration_reaches_the_guest_and_nothing_else(
    running, stand_in, layout, capfd, short_folder
):
    import hashlib

    channel = _start(running)
    stand_in.mark("job-ended")
    channel.read_answer(60)
    running.finish()

    digest = hashlib.sha256(CONFIGURATION).hexdigest()
    assert ["run", digest] in stand_in.given
    secret = CONFIGURATION.decode()
    assert secret not in text_under(short_folder)
    assert secret not in str(stand_in.calls) + str(stand_in.environments)
    assert secret not in "".join(capfd.readouterr())


@pytest.mark.parametrize("failing", ["exec", "stop", "delete", "list"])
def test_no_failure_shows_the_configuration(
    running, stand_in, layout, failing, short_folder, capfd, monkeypatch
):
    monkeypatch.setattr("tasks.mac_vm.tart._DELETE_TRIES", 2)
    channel = running.ask(JOB)
    channel.read_answer(60)
    stand_in.save(fails=[failing])
    before = len(stand_in.calls)
    channel.send_configuration(CONFIGURATION)
    stand_in.mark("job-ended")
    running.finish()

    assert failing in [call[0] for call in stand_in.calls[before:]]
    if failing in {"delete", "list"}:
        assert Reason.VM_STAYED.value in layout.log.read_text()
    secret = CONFIGURATION.decode()
    assert secret not in text_under(short_folder)
    assert secret not in "".join(capfd.readouterr())
    stand_in.save(fails=[])
    running.keeper.clean_up()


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
    running.keeper.timing = Timing(0.05, 60, 0.3, 25, 25)
    channel = _start(running)

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.TOO_LONG)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_a_job_may_run_for_an_hour():
    assert Timing().job_limit == 60 * 60
    assert Timing().look_every == 15
    assert Timing().public_address_every == 5 * 60


def test_a_vm_that_dies_ends_the_job(running, stand_in):
    channel = _start(running)

    stand_in.mark("shut-down")

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.VM_FAILED)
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

    assert channel.read_answer(60) == answer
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

    assert channel.read_answer(60) == Answer(Word.ENDED, reason)
    running.finish()
    assert stand_in.vms == ["image-1"]


@pytest.mark.parametrize("program", ["run", "exec"])
def test_the_cause_is_named_although_the_vm_ended_at_the_same_moment(
    running, mac, monkeypatch, program
):
    look, begin = subprocess.Popen.poll, Tart.begin_in_guest
    changes = iter([VPN_ROUTE])

    def look_while_the_vm_is_stopped(process):
        if process.args[1] == program and (change := next(changes, None)):
            mac.routes += change
            process.wait(25)
        return look(process)

    def begin_and_watch(*given):
        runner = begin(*given)
        monkeypatch.setattr(
            subprocess.Popen, "poll", look_while_the_vm_is_stopped
        )
        return runner

    monkeypatch.setattr(Tart, "begin_in_guest", begin_and_watch)
    channel = _start(running)

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.VPN_IS_UP)
    running.finish()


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
    while len(reads) < 4 and stand_in.is_running("job-1"):
        time.sleep(0.02)

    assert stand_in.is_running("job-1")
    stand_in.mark("job-ended")
    assert channel.read_answer(60) == Answer(Word.ENDED)
    running.finish()


def test_a_second_vm_does_not_stop_the_first(running, mac, stand_in):
    job = _start(running)
    job_thread = running.thread
    mac.interfaces += (
        "bridge100: flags=1<UP> mtu 1500\n"
        "\tinet 192.168.64.1 netmask 0xffffff00\n"
    )
    test = running.ask({"ask": "test copy", "number": 2})
    assert test.read_answer(60).word == Word.READY
    looks = Counter()
    network = mac.network

    def counted():
        looks[threading.get_ident()] += 1
        return network()

    mac.network = counted
    while stand_in.is_running("job-1") and (
        len(looks) < 2 or min(looks.values()) < 3
    ):
        time.sleep(0.01)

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
    channel.read_answer(60)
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
    assert channel.read_answer(60).word == Word.READY

    channel.send_configuration(CONFIGURATION)

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.BAD_REQUEST)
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


@contextlib.contextmanager
def _served(running, layout, maintainer=None):
    stop = threading.Event()
    server = threading.Thread(
        target=serve,
        args=(
            running.keeper,
            layout.socket,
            os.getuid() if maintainer is None else maintainer,
            stop,
        ),
    )
    server.start()
    while not layout.socket.exists():
        time.sleep(0.01)
    try:
        yield server, stop
    finally:
        stop.set()
        server.join(30)
        assert not server.is_alive()


def _connected(layout, request=JOB) -> Channel:
    client = socket.socket(socket.AF_UNIX)
    client.connect(str(layout.socket))
    channel = Channel(client)
    channel.send_line(json.dumps(request).encode())
    return channel


@only_on_a_mac
def test_an_ordinary_stop_ends_the_vm_and_waits_for_it(
    running, layout, stand_in
):
    with _served(running, layout) as (server, stop):
        channel = _connected(layout)
        channel.read_answer(60)
        channel.send_configuration(CONFIGURATION)
        channel.read_answer(60)
        begun = time.monotonic()
        stop.set()
        server.join(20)

        assert not server.is_alive()
        assert time.monotonic() - begun < 15
        assert stand_in.vms == ["image-1"]
        assert not layout.socket.exists()
        assert channel.read_answer(60) == Answer(
            Word.ENDED, Reason.KEEPER_STOPPED
        )


@only_on_a_mac
@pytest.mark.parametrize("task", ["/usr/bin/true", "rehearse-refusal"])
def test_a_stop_ends_a_vm_that_is_not_ready_yet(
    running, layout, stand_in, task
):
    stand_in.guest[task] = {"until": "never"}
    stand_in.save()
    with _served(running, layout) as (server, stop):
        channel = _connected(layout)
        while not stand_in.starts():
            time.sleep(0.01)
        stop.set()
        server.join(20)

        assert not server.is_alive()
        assert stand_in.vms == ["image-1"]
        assert channel.read_answer(60).reason == Reason.KEEPER_STOPPED


def test_a_stopped_keeper_starts_no_vm(running, stand_in):
    running.keeper.finish([])

    assert _refused(running) == Reason.KEEPER_STOPPED
    assert stand_in.starts() == []


def test_a_stop_while_the_image_is_read_starts_no_vm(
    running, stand_in, monkeypatch
):
    def stopped_meanwhile(folder):
        running.keeper.finish([])
        return sum_of_vm(folder)

    monkeypatch.setattr("tasks.mac_vm.keeper.sum_of_vm", stopped_meanwhile)

    assert _refused(running) == Reason.KEEPER_STOPPED
    assert stand_in.starts() == []


def test_a_client_that_leaves_while_the_image_is_read_gets_no_vm(
    running, stand_in, layout, monkeypatch
):
    has_left = threading.Event()

    def left_meanwhile(folder):
        assert has_left.wait(30)
        return sum_of_vm(folder)

    monkeypatch.setattr("tasks.mac_vm.keeper.sum_of_vm", left_meanwhile)
    running.ask(JOB).close()
    has_left.set()
    running.finish()

    assert Reason.CLIENT_LEFT.value in layout.log.read_text()
    assert "clone" not in [call[0] for call in stand_in.calls]


def test_a_report_names_a_vm_before_it_is_made(running, monkeypatch):
    reports = []

    def asked_meanwhile(folder):
        reports.append(running.keeper._report(ReportRequest()))
        return sum_of_vm(folder)

    monkeypatch.setattr("tasks.mac_vm.keeper.sum_of_vm", asked_meanwhile)
    running.ask(JOB).close()
    running.finish()

    assert reports[0]["places"] == ["job-1"]
    assert running.keeper._report(ReportRequest())["places"] == []


def test_a_new_keeper_ends_and_deletes_the_vm_of_a_killed_one(
    running, layout, mac, stand_in
):
    stand_in.add("job-9")
    left = subprocess.Popen(
        [layout.tart, "run", "job-9"],
        env={"TART_HOME": str(layout.tart_home)},
        start_new_session=True,
    )
    while not stand_in.is_running("job-9"):
        time.sleep(0.01)
    stop = threading.Event()
    stop.set()

    serve(running.keeper, layout.socket, 1, stop)

    assert stand_in.vms == ["image-1"]
    assert left.wait(60) != 0


@only_on_a_mac
def test_a_second_keeper_does_not_touch_the_vms_of_the_first(
    running, layout, mac, stand_in
):
    with _served(running, layout):
        channel = _connected(layout)
        channel.read_answer(60)
        stopped = threading.Event()
        stopped.set()

        with pytest.raises(TartError, match="another keeper"):
            serve(
                Running(layout, mac, stand_in).keeper,
                layout.socket,
                1,
                stopped,
            )

        assert stand_in.is_running("job-1")
        assert layout.socket.exists()
        channel.connection.close()


GITHUB = "https://github.com/"


def test_a_vm_without_a_network_is_not_ready_and_leaves_its_place(
    running, stand_in
):
    running.keeper.timing = Timing(0.05, 60, 30, 25, 25, network_limit=0.5)
    stand_in.guest[GITHUB] = {"exit": 6}
    stand_in.save()

    channel = running.ask(JOB)

    assert channel.read_answer(60) == Answer(
        Word.ENDED, Reason.VM_HAS_NO_NETWORK
    )
    running.finish()
    assert stand_in.vms == ["image-1"]
    stand_in.guest[GITHUB] = {}
    stand_in.save()
    channel = running.ask(JOB)
    assert channel.read_answer(60).word == Word.READY
    channel.connection.close()
    running.finish()


def test_the_network_of_a_vm_may_come_a_moment_later(running, stand_in):
    stand_in.guest[GITHUB] = {"exit": 6}
    stand_in.save()

    channel = running.ask(JOB)
    while GITHUB not in [task for task, _ in stand_in.given + _plain(stand_in)]:
        time.sleep(0.01)
    stand_in.guest[GITHUB] = {}
    stand_in.save()

    assert channel.read_answer(60).word == Word.READY
    channel.connection.close()
    running.finish()


def _plain(stand_in):
    return [(call[-1], "") for call in stand_in.calls]


def test_the_network_is_tried_over_https_from_inside_the_vm(running, stand_in):
    channel = running.ask(JOB)
    channel.read_answer(60)
    channel.connection.close()
    running.finish()

    [tried] = [call for call in stand_in.calls if call[-1] == GITHUB]
    assert tried[:2] == ["exec", "job-1"]
    assert tried[2] == "/usr/bin/curl"
    assert "--fail" in tried
    assert "--insecure" not in tried


def test_a_vm_that_cannot_be_deleted_keeps_its_place(
    running, stand_in, monkeypatch, layout
):
    monkeypatch.setattr("tasks.mac_vm.tart._DELETE_TRIES", 2)
    channel = _start(running)
    stand_in.save(fails=["delete"])
    stand_in.mark("job-ended")
    assert channel.read_answer(60) == Answer(Word.ENDED)
    running.finish()
    assert "job-1" in stand_in.vms

    assert _refused(running, {**JOB, "number": 2}) == Reason.LIMIT_REACHED

    stand_in.save(fails=[])
    channel = running.ask({**JOB, "number": 2})
    assert channel.read_answer(60).word == Word.READY
    assert "job-1" not in stand_in.vms
    channel.connection.close()
    running.finish()


def test_a_disk_that_fills_up_ends_the_job(running, mac, stand_in):
    channel = _start(running)

    mac.free = 19 * GIGABYTE

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.DISK_RAN_LOW)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_the_time_limit_goes_on_while_the_mac_sleeps(running):
    asleep = [0.0]
    running.keeper.clock = lambda: time.monotonic() + asleep[0]
    channel = _start(running)

    asleep[0] = 3600

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.TOO_LONG)
    running.finish()


def test_a_sleep_while_the_runner_starts_counts_for_the_time_limit(
    running, monkeypatch
):
    asleep = [0.0]
    running.keeper.clock = lambda: time.monotonic() + asleep[0]
    begin = Tart.begin_in_guest

    def begin_and_sleep(*given):
        runner = begin(*given)
        asleep[0] = 3600
        return runner

    monkeypatch.setattr(Tart, "begin_in_guest", begin_and_sleep)
    channel = _start(running)

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.TOO_LONG)
    running.finish()


def test_a_sleep_right_after_ready_counts_for_the_limit_of_a_test_copy(
    running, monkeypatch
):
    asleep = [0.0]
    running.keeper.clock = lambda: time.monotonic() + asleep[0]
    say = Channel.answer

    def say_and_sleep(channel, answer):
        say(channel, answer)
        asleep[0] = 3600

    monkeypatch.setattr(Channel, "answer", say_and_sleep)
    channel = running.ask({"ask": "test copy", "number": 1})
    assert channel.read_answer(60).word == Word.READY

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.TOO_LONG)
    running.finish()


@only_on_a_mac
def test_the_keepers_clock_is_the_one_that_counts_sleep(running):
    now = time.clock_gettime(time.CLOCK_MONOTONIC)

    assert 0 <= running.keeper.clock() - now < 5


def test_a_full_volume_does_not_lose_the_last_answer(running, layout, stand_in):
    layout.log.parent.write_text("no folder can be made here")
    channel = _start(running)
    stand_in.mark("job-ended")

    assert channel.read_answer(60) == Answer(Word.ENDED)
    running.finish()


@pytest.mark.parametrize(("sent", "limit"), [(None, 0.3), (b"nonsense\n", 60)])
def test_a_client_without_a_configuration_gets_no_runner(
    running, stand_in, sent, limit
):
    running.keeper.timing = Timing(0.05, 60, 30, limit, 25)
    channel = running.ask(JOB)
    channel.read_answer(60)
    if sent:
        channel.connection.sendall(sent)

    assert channel.read_answer(20) == Answer(
        Word.ENDED, Reason.NO_CONFIGURATION
    )
    running.finish()
    assert "run" not in [task for task, _ in stand_in.given]
    assert stand_in.vms == ["image-1"]


@pytest.mark.parametrize("reading", ["network", "public_address"])
def test_an_unexpected_error_in_the_watch_stops_the_vm(
    running, mac, stand_in, reading
):
    channel = _start(running)

    def broken():
        raise RuntimeError("nobody expected this")

    setattr(mac, reading, broken)

    assert channel.read_answer(60) == Answer(Word.ENDED, Reason.WATCH_FAILED)
    running.finish()
    assert stand_in.vms == ["image-1"]


def test_an_unexpected_error_of_the_keeper_is_an_answer(running, mac):
    def broken(path):
        raise OSError("no disk")

    mac.free_bytes = broken

    assert running.ask(JOB).read_answer(60) == Answer(
        Word.ENDED, Reason.KEEPER_FAILED
    )
    running.finish()


class TestTheReadingsOfTheAccount:
    @pytest.fixture
    def readings(self, layout, stand_in, tmp_path, monkeypatch):
        layout.commit.parent.mkdir()
        self.planted = tmp_path / "planted"
        self.planted.write_text("x")
        monkeypatch.setenv("HOME", str(tmp_path))
        self.folders = (
            layout.root,
            layout.programs,
            layout.commit.parent,
            layout.volume,
        )
        yield lambda may_use_sudo=lambda: False: account_facts(
            layout, str(self.planted), tmp_path, may_use_sudo
        )
        for folder in self.folders:
            folder.chmod(0o755)
        self.planted.chmod(0o644)

    def test_a_closed_account_reads_as_closed(self, readings):
        self.planted.chmod(0)
        for folder in self.folders:
            folder.chmod(0o555)

        assert set(readings().values()) == {False}

    def test_each_open_thing_is_seen(self, readings, tmp_path):
        (tmp_path / ".tart").mkdir()

        assert set(readings(lambda: True).values()) == {True}

    @pytest.mark.parametrize("which", [0, 1, 2])
    def test_one_folder_of_the_program_is_enough(self, readings, which):
        for folder in self.folders:
            folder.chmod(0o555)
        self.folders[which].chmod(0o755)

        assert readings()["changes the program"]


def test_a_report_looks_at_the_account_only_when_it_is_asked(running):
    answer = running.ask({"ask": "report"}).read_line(20)
    running.finish()

    assert json.loads(answer)["account"] is None
