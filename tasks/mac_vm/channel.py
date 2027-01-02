import json
import select
import socket
import struct
import time
from dataclasses import dataclass
from enum import StrEnum

LONGEST_LINE = 4096
_SEND_SECONDS = 30.0
_LONGEST_CONFIGURATION = 256 * 1024
_SOL_LOCAL = 0
_LOCAL_PEERCRED = 1
_PEER_BYTES = 76


class ChannelError(Exception):
    pass


class Word(StrEnum):
    READY = "ready"
    STARTED = "started"
    ENDED = "ended"
    REFUSED = "refused"
    STATUS = "status"


class Reason(StrEnum):
    NONE = "none"
    IMAGE_IS_GETTING_OLD = "the image is older than 45 days"
    IMAGE_IS_TOO_OLD = "the image is older than 60 days"
    IMAGE_IS_MISSING = "there is no job image"
    IMAGE_CHANGED = "the image's sum changed"
    ON_BATTERY = "the Mac is on battery"
    DISK_IS_LOW = "less than 50 GB of disk is free"
    VPN_IS_UP = "a VPN is up"
    NO_PUBLIC_ADDRESS = "the public address cannot be read"
    NETWORK_CHANGED = "the Mac's network changed"
    LIMIT_REACHED = "no VM is free"
    START_CHECK_IS_OPEN = "the start check did not refuse a false event"
    VM_FAILED = "the VM failed"
    TOO_LONG = "the job ran longer than its limit"
    CLIENT_LEFT = "the other end left"
    NO_CONFIGURATION = "no configuration came"
    VM_HAS_NO_NETWORK = "the VM has no network"
    VM_STAYED = "the VM could not be deleted"
    DISK_RAN_LOW = "the Mac's disk ran low while the VM ran"
    WATCH_FAILED = "the watch of the Mac's network failed"
    DEVICE_IS_IMPOSSIBLE = "Tart refuses the switch of this device"
    KEEPER_STOPPED = "the keeper was stopped"
    KEEPER_FAILED = "the keeper failed"
    BAD_REQUEST = "the request cannot be read"


@dataclass(frozen=True)
class Answer:
    word: Word
    reason: Reason = Reason.NONE


def peer_of(connection: socket.socket) -> int:
    credentials = connection.getsockopt(
        _SOL_LOCAL, _LOCAL_PEERCRED, _PEER_BYTES
    )
    _, account = struct.unpack_from("=II", credentials)
    return int(account)


class Channel:
    def __init__(self, connection: socket.socket) -> None:
        self.connection = connection

    def close(self) -> None:
        self.connection.close()

    def _receive(self, count: int, deadline: float) -> bytes:
        left = deadline - time.monotonic()
        if left <= 0:
            raise ChannelError("no answer in time")
        try:
            self.connection.settimeout(left)
            return self.connection.recv(count)
        except TimeoutError:
            raise ChannelError("no answer in time") from None
        except OSError:
            raise ChannelError("the other end left") from None

    def read_line(self, seconds: float, longest: int = LONGEST_LINE) -> bytes:
        line = bytearray()
        deadline = time.monotonic() + seconds
        while not line.endswith(b"\n"):
            if len(line) >= longest:
                raise ChannelError("a line is too long")
            byte = self._receive(1, deadline)
            if not byte:
                raise ChannelError("the other end left")
            line += byte
        return bytes(line[:-1])

    def _send(self, content: bytes) -> None:
        try:
            self.connection.settimeout(_SEND_SECONDS)
            self.connection.sendall(content)
        except OSError:
            raise ChannelError("the other end left") from None

    def send_line(self, line: bytes) -> None:
        self._send(line + b"\n")

    def answer(self, answer: Answer) -> None:
        fields = {"word": answer.word.value, "reason": answer.reason.value}
        self.send_line(json.dumps(fields).encode())

    def read_answer(self, seconds: float) -> Answer:
        line = self.read_line(seconds)
        try:
            fields = json.loads(line)
            if set(fields) != {"word", "reason"}:
                raise ChannelError("the answer is not one of the fixed ones")
            return Answer(Word(fields["word"]), Reason(fields["reason"]))
        except RecursionError, TypeError, ValueError:
            raise ChannelError(
                "the answer is not one of the fixed ones"
            ) from None

    def send_configuration(self, configuration: bytes) -> None:
        self.send_line(str(len(configuration)).encode())
        self._send(configuration)

    def read_configuration(self, seconds: float) -> bytes:
        length = self.read_line(seconds)
        if (
            not length.isdigit()
            or not 0 < int(length) <= _LONGEST_CONFIGURATION
        ):
            raise ChannelError("the configuration has a strange length")
        content = bytearray()
        deadline = time.monotonic() + seconds
        while len(content) < int(length):
            part = self._receive(int(length) - len(content), deadline)
            if not part:
                raise ChannelError("the configuration is not whole")
            content += part
        return bytes(content)

    def has_input(self, seconds: float) -> bool:
        waiting = select.poll()
        waiting.register(self.connection, select.POLLIN)
        return bool(waiting.poll(seconds * 1000))

    def is_closed(self) -> bool:
        if not self.has_input(0):
            return False
        try:
            return not self.connection.recv(1, socket.MSG_PEEK)
        except OSError:
            return True
