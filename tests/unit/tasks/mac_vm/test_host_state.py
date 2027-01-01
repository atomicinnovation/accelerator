import http.client
import io
import os
import stat

import pytest

from tasks.mac_vm.host_state import (
    HostStateError,
    NetworkState,
    is_guarded,
    network_state_of,
    on_mains_power,
    public_address,
)
from tasks.mac_vm.walls import TEMPORARY

INTERFACES = """\
lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 192.168.7.20 netmask 0xffffff00 broadcast 192.168.7.255
\tinet6 fe80::1%en0 prefixlen 64
\tstatus: active
utun0: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet6 fe80::2%utun0 prefixlen 64
"""
ROUTES = """\
Routing tables

Internet:
Destination        Gateway            Flags               Netif Expire
default            192.168.7.1        UGScg                 en0
127                127.0.0.1          UCS                   lo0
192.168.7          link#14            UCS                   en0      !
"""
VM_INTERFACE = """\
bridge100: flags=8a63<UP,BROADCAST,SMART,RUNNING> mtu 1500
\tinet 192.168.64.1 netmask 0xffffff00 broadcast 192.168.64.255
vmenet0: flags=8963<UP,BROADCAST,RUNNING> mtu 1500
"""
VM_ROUTE = """\
default            link#30            UCSIg           bridge100      !
192.168.64         link#30            UC              bridge100      !
"""
TUNNEL_INTERFACE = """\
utun9: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1420
\tinet 10.9.0.2 --> 10.9.0.1 netmask 0xffffffff
"""
TUNNEL_ROUTE = (
    "10.9/16            10.9.0.1           UGSc                utun9\n"
)


def _state(interfaces: str = INTERFACES, routes: str = ROUTES) -> NetworkState:
    return network_state_of(interfaces, routes)


def test_the_macs_addresses_and_subnets_are_closed_but_not_loopback():
    assert _state().own_rules() == ("192.168.7.20/32", "192.168.7.0/24")


def test_a_tunnel_without_a_version_4_route_is_no_vpn():
    assert not _state().vpn_is_up


@pytest.mark.parametrize("tunnel", ["utun9", "ipsec0", "ppp0", "tun3", "tap1"])
def test_a_version_4_route_through_a_tunnel_is_a_vpn(tunnel):
    route = TUNNEL_ROUTE.replace("utun9", tunnel)

    assert _state(routes=ROUTES + route).vpn_is_up


def test_a_default_route_through_a_tunnel_is_a_vpn():
    assert _state(routes="default  10.9.0.1  UGScg  utun9\n").vpn_is_up


def test_the_vm_networks_own_interface_and_route_change_nothing():
    with_a_vm = _state(INTERFACES + VM_INTERFACE, ROUTES + VM_ROUTE)

    assert with_a_vm.fingerprint == _state().fingerprint
    assert not with_a_vm.vpn_is_up


def test_the_vm_networks_addresses_are_closed_as_well():
    with_a_vm = _state(INTERFACES + VM_INTERFACE, ROUTES + VM_ROUTE)

    assert "192.168.64.1/32" in with_a_vm.own_rules()


@pytest.mark.parametrize(
    ("interfaces", "routes"),
    [
        (INTERFACES.replace("192.168.7.20", "192.168.7.21"), ROUTES),
        (INTERFACES, ROUTES.replace("192.168.7.1 ", "192.168.7.2 ")),
        (INTERFACES + TUNNEL_INTERFACE, ROUTES),
        (INTERFACES, ROUTES + TUNNEL_ROUTE),
    ],
)
def test_a_changed_network_has_another_fingerprint(interfaces, routes):
    assert _state(interfaces, routes).fingerprint != _state().fingerprint


def test_a_thunderbolt_bridge_is_not_a_vm_network():
    bridge = VM_INTERFACE.replace("bridge100", "bridge0")

    assert _state(INTERFACES + bridge).fingerprint != _state().fingerprint


def test_mains_power_is_read_from_a_recorded_report():
    report = (
        "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; "
        "finishing charge; 0:06 remaining present: true\n"
    )

    assert on_mains_power(report)
    assert not on_mains_power(report.replace("AC", "Battery", 1))
    assert not on_mains_power("")


def test_mains_power_is_read_from_the_first_line():
    assert on_mains_power("Now drawing from 'AC Power'\n -InternalBattery-0\n")
    assert not on_mains_power("Now drawing from 'Battery Power'\n AC Power\n")
    assert not on_mains_power("")


def test_the_public_address_is_one_line_of_a_known_service():
    asked = []

    def opener(url):
        asked.append(url)
        return io.BytesIO(b"8.8.4.4\n")

    assert public_address(opener) == "8.8.4.4"
    assert asked == ["https://checkip.amazonaws.com/"]


@pytest.mark.parametrize("answer", [b"", b"<html>", b"::1", b"8.8.4.4 x"])
def test_an_unclear_public_address_is_an_error(answer):
    with pytest.raises(HostStateError, match="public address"):
        public_address(lambda url: io.BytesIO(answer))


def test_a_service_that_does_not_answer_is_an_error():
    def opener(url):
        raise OSError("no route")

    with pytest.raises(HostStateError, match="public address"):
        public_address(opener)


def _file(mode: int, owner: int = 0) -> os.stat_result:
    return os.stat_result((stat.S_IFREG | mode, 0, 0, 1, owner, 0, 0, 0, 0, 0))


@pytest.mark.parametrize(
    ("mode", "owner", "starts_as_root", "guarded"),
    [
        (0o755, 0, False, True),
        (0o775, 0, False, False),
        (0o757, 0, False, False),
        (0o755, 501, False, False),
        (0o4750, 0, True, True),
        (0o4755, 0, True, False),
        (0o755, 0, True, False),
        (0o4770, 0, True, False),
        (0o4755, 0, False, False),
    ],
)
def test_a_program_is_guarded_when_only_root_can_change_it(
    mode, owner, starts_as_root, guarded
):
    assert is_guarded(_file(mode, owner), starts_as_root) is guarded


def test_an_answer_that_is_not_http_is_an_error():
    def opener(url):
        raise http.client.BadStatusLine("nonsense")

    with pytest.raises(HostStateError, match="public address"):
        public_address(opener)


@pytest.mark.parametrize("address", TEMPORARY.values())
def test_an_address_on_the_loopback_is_left_to_the_rule_of_its_range(address):
    loopback = (
        "lo0: flags=8049<UP,LOOPBACK> mtu 16384\n"
        f"\tinet {address} netmask 0xffffffff\n"
    )

    rules = _state(INTERFACES + loopback).own_rules()

    assert rules == ("192.168.7.20/32", "192.168.7.0/24")


def test_a_loopback_address_outside_all_ranges_is_still_closed():
    loopback = "lo0: flags=8049<UP> mtu 1\n\tinet 8.8.4.4 netmask 0xffffffff\n"

    assert "8.8.4.4/32" in _state(INTERFACES + loopback).own_rules()
