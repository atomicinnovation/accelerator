import os
import socket
import threading
import time

import pytest

from tasks.mac_vm.channel import (
    LONGEST_LINE,
    Answer,
    Channel,
    ChannelError,
    Reason,
    Word,
    peer_of,
)
from tests.unit.tasks.mac_vm.stand_ins import only_on_a_mac


@pytest.fixture
def ends():
    left, right = socket.socketpair(socket.AF_UNIX)
    with left, right:
        yield Channel(left), Channel(right)


def test_an_answer_arrives_whole(ends):
    keeper, client = ends

    keeper.answer(Answer(Word.REFUSED, Reason.ON_BATTERY))

    assert client.read_answer(1) == Answer(Word.REFUSED, Reason.ON_BATTERY)


@pytest.mark.parametrize(
    "line",
    [
        b"nonsense\n",
        b'{"word": "ready; rm", "reason": "none"}\n',
        b'{"word": "ready", "reason": "\\u001b[31m"}\n',
        b'{"word": "ready", "reason": "none", "more": 1}\n',
        b'["ready"]\n',
        b"\xff\xfe\n",
        b"[" * 4000 + b"\n",
        b"",
    ],
)
def test_an_answer_that_is_not_one_of_the_fixed_words_is_refused(ends, line):
    keeper, client = ends
    keeper.connection.sendall(line)
    keeper.connection.close()

    with pytest.raises(ChannelError) as refused:
        client.read_answer(1)
    assert "\x1b" not in str(refused.value)


def _dripping(end, stop):
    while not stop.wait(0.05):
        end.connection.sendall(b"9")


@pytest.mark.parametrize(
    "read",
    [
        lambda client: client.read_line(0.5),
        lambda client: client.read_configuration(0.5),
    ],
)
def test_an_other_end_that_drips_cannot_stretch_the_time(ends, read):
    keeper, client = ends
    stop = threading.Event()
    dripping = threading.Thread(target=_dripping, args=(keeper, stop))
    dripping.start()
    began = time.monotonic()
    try:
        with pytest.raises(ChannelError, match="in time"):
            read(client)
    finally:
        stop.set()
        dripping.join()

    assert time.monotonic() - began < 5


def test_a_line_may_not_be_longer_than_the_limit(ends):
    keeper, client = ends
    keeper.connection.sendall(b"x" * (LONGEST_LINE + 1))

    with pytest.raises(ChannelError, match="too long"):
        client.read_line(1)


def test_the_longest_line_is_four_kilobytes():
    assert LONGEST_LINE == 4096


def test_a_silent_end_is_noticed(ends):
    _, client = ends

    with pytest.raises(ChannelError, match="no answer"):
        client.read_line(0.05)


def test_a_configuration_has_a_length_and_arrives_whole(ends):
    keeper, client = ends
    configuration = os.urandom(100_000)
    sending = threading.Thread(
        target=client.send_configuration, args=(configuration,)
    )
    sending.start()

    assert keeper.read_configuration(20) == configuration
    sending.join()


@pytest.mark.parametrize("length", [b"0\n", b"-4\n", b"9999999\n", b"x\n"])
def test_a_configuration_of_a_strange_length_is_refused(ends, length):
    keeper, client = ends
    client.connection.sendall(length)

    with pytest.raises(ChannelError, match="configuration"):
        keeper.read_configuration(1)


@only_on_a_mac
def test_the_system_names_the_account_at_the_other_end(ends):
    keeper, _ = ends

    assert peer_of(keeper.connection) == os.getuid()


def test_a_closed_end_is_seen(ends):
    keeper, client = ends
    assert not keeper.is_closed()

    client.connection.close()

    assert keeper.is_closed()


@pytest.mark.parametrize("send", ["send_line", "send_configuration"])
def test_an_end_that_never_reads_is_noticed(ends, send, monkeypatch):
    monkeypatch.setattr("tasks.mac_vm.channel._SEND_SECONDS", 0.05)
    keeper, _ = ends

    with pytest.raises(ChannelError):
        getattr(keeper, send)(b"x" * 10_000_000)
