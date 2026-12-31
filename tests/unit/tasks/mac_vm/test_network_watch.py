import dataclasses
import threading

import pytest

from tasks.mac_vm.channel import Reason
from tasks.mac_vm.network_watch import Timing, watched_network
from tests.unit.tasks.mac_vm.stand_ins import VPN_ROUTE, StandInMac

QUICK = Timing(look_every=0.01, public_address_every=0.02)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"routes": StandInMac().routes + VPN_ROUTE}, Reason.VPN_IS_UP),
        ({"address": "8.8.4.5"}, Reason.NETWORK_CHANGED),
    ],
)
def test_the_watch_itself_stops_the_vm(change, reason):
    mac, stopped = StandInMac(), threading.Event()
    _, watch = watched_network(mac, QUICK, stopped.set)

    with watch.watching():
        assert not stopped.wait(0.1)
        vars(mac).update(dataclasses.asdict(dataclasses.replace(mac, **change)))

        assert stopped.wait(10)

    assert watch.reason is reason
