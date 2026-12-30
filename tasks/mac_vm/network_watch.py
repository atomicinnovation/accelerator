import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from .channel import Reason
from .host_state import Host, HostStateError, NetworkState
from .network_rules import ClosedNetwork, UnsafeNetworkError, closed_network

_FAILED_READS_ALLOWED = 1


@dataclass(frozen=True)
class Timing:
    look_every: float = 15
    public_address_every: float = 5 * 60
    job_limit: float = 60 * 60
    configuration_limit: float = 60
    answer_limit: float = 180
    network_limit: float = 60


class RefusedError(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass
class NetworkWatch:
    """Stops a VM when the network it was started for is no longer there."""

    host: Host
    before: NetworkState
    public_address: str
    timing: Timing
    stop_vm: Callable[[], None]
    reason: Reason | None = None
    _done: threading.Event = field(default_factory=threading.Event)
    _failed_reads: int = 0

    def _finding(self) -> Reason | None:
        try:
            network = self.host.network()
        except OSError, ValueError, subprocess.SubprocessError:
            return Reason.NETWORK_CHANGED
        if network.vpn_is_up:
            return Reason.VPN_IS_UP
        if network.fingerprint != self.before.fingerprint:
            return Reason.NETWORK_CHANGED
        return None

    def _finding_on_the_address(self) -> Reason | None:
        try:
            address = self.host.public_address()
        except HostStateError:
            self._failed_reads += 1
            too_often = self._failed_reads > _FAILED_READS_ALLOWED
            return Reason.NO_PUBLIC_ADDRESS if too_often else None
        self._failed_reads = 0
        unchanged = address == self.public_address
        return None if unchanged else Reason.NETWORK_CHANGED

    def _look(self, *, at_the_address: bool) -> Reason | None:
        try:
            finding = self._finding()
            if finding is None and at_the_address:
                finding = self._finding_on_the_address()
        except Exception:  # noqa: BLE001
            return Reason.WATCH_FAILED
        return finding

    def _watch(self) -> None:
        next_address = time.monotonic() + self.timing.public_address_every
        while not self._done.wait(self.timing.look_every):
            is_time = time.monotonic() >= next_address
            self.reason = self._look(at_the_address=is_time)
            if self.reason:
                self.stop_vm()
                return
            if is_time:
                next_address = (
                    time.monotonic() + self.timing.public_address_every
                )

    @contextmanager
    def watching(self) -> Iterator[None]:
        thread = threading.Thread(target=self._watch, daemon=True)
        thread.start()
        try:
            yield
        finally:
            self._done.set()
            thread.join()


def watched_network(
    host: Host, timing: Timing, stop_vm: Callable[[], None]
) -> tuple[ClosedNetwork, NetworkWatch]:
    before = host.network()
    if before.vpn_is_up:
        raise RefusedError(Reason.VPN_IS_UP)
    try:
        address = host.public_address()
        network = closed_network(before.own_rules(), address)
    except HostStateError, UnsafeNetworkError:
        raise RefusedError(Reason.NO_PUBLIC_ADDRESS) from None
    return network, NetworkWatch(host, before, address, timing, stop_vm)
