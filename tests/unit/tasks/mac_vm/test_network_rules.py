import ipaddress

import pytest

from tasks.mac_vm.network_rules import (
    ALWAYS_CLOSED,
    ClosedNetwork,
    OpenedNetwork,
    UnsafeNetworkError,
    blocks_in,
    closed_network,
    require_every_block,
)

OWN = ("203.0.113.9/32", "192.168.7.0/24")
PUBLIC = "8.8.4.4"

PLANNED = (
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/24",
    "192.0.2.0/24",
    "192.88.99.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "224.0.0.0/4",
    "240.0.0.0/4",
    "@host",
    "@peers",
)


def _closed() -> ClosedNetwork:
    return closed_network(own=OWN, public_address=PUBLIC)


def test_the_list_is_the_planned_one():
    assert ALWAYS_CLOSED == PLANNED


@pytest.mark.parametrize("target", [*PLANNED, *OWN, f"{PUBLIC}/32"])
def test_each_rule_is_in_the_switches(target):
    assert target in blocks_in(_closed().switches())


def test_tart_gets_one_list_because_it_keeps_only_one_value():
    switches = _closed().switches()

    assert switches[0] == "--net-softnet"
    assert len(switches) == 2
    assert switches[1].startswith("--net-softnet-block=")


@pytest.mark.parametrize("missing", PLANNED)
def test_a_start_without_any_one_rule_is_refused(missing):
    remaining = ",".join(rule for rule in PLANNED if rule != missing)

    with pytest.raises(UnsafeNetworkError, match="is not closed"):
        require_every_block(
            ("--net-softnet", f"--net-softnet-block={remaining}"), ()
        )


def test_a_second_list_is_refused_because_it_would_replace_the_first():
    switches = _closed().switches()

    with pytest.raises(UnsafeNetworkError, match="exactly one list"):
        require_every_block((*switches, "--net-softnet-block=@host"), ())


def test_an_allowed_target_is_refused_in_a_closed_start():
    with pytest.raises(UnsafeNetworkError, match="allow"):
        require_every_block(
            (*_closed().switches(), "--net-softnet-allow=8.8.8.8/32"), ()
        )


@pytest.mark.parametrize("address", ["", "not an address", "::1"])
def test_an_unreadable_public_address_is_refused(address):
    with pytest.raises(UnsafeNetworkError, match="public address"):
        closed_network(own=OWN, public_address=address)


def test_a_mac_without_a_network_address_is_refused():
    with pytest.raises(UnsafeNetworkError, match="no network address"):
        closed_network(own=(), public_address=PUBLIC)


@pytest.mark.parametrize(
    "target", ["10.213.77.1", "192.168.7.20", "203.0.113.9", PUBLIC]
)
def test_the_open_run_differs_in_one_target_only(target):
    opened = OpenedNetwork(_closed(), target)

    allowed = [s for s in opened.switches() if "allow" in s]
    assert allowed == [f"--net-softnet-allow={target}/32"]
    lifted = blocks_in(_closed().switches()) - blocks_in(opened.switches())
    assert lifted <= {f"{target}/32"}


def test_opening_the_host_lifts_its_name_and_nothing_else():
    opened = OpenedNetwork(_closed(), "192.168.64.1", is_the_vm_gateway=True)

    lifted = blocks_in(_closed().switches()) - blocks_in(opened.switches())
    assert lifted == {"@host"}


@pytest.mark.parametrize("target", ["0.0.0.0/0", "10.0.0.0/8", "@host", "::1"])
def test_only_a_single_address_can_be_opened(target):
    with pytest.raises(UnsafeNetworkError, match="one address"):
        OpenedNetwork(_closed(), target)


@pytest.mark.parametrize("rule", [r for r in PLANNED if "/" in r])
def test_every_range_is_a_proper_network(rule):
    assert str(ipaddress.ip_network(rule)) == rule


def test_an_open_start_may_allow_only_the_lifted_target():
    opened = OpenedNetwork(_closed(), "10.213.77.1")
    wide = [
        "--net-softnet-allow=0.0.0.0/0" if "allow" in switch else switch
        for switch in opened.switches()
    ]

    require_every_block(opened.switches(), opened.lifted)
    with pytest.raises(UnsafeNetworkError, match="allow more"):
        require_every_block(wide, opened.lifted)
