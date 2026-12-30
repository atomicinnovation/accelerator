import re

import pytest

from tasks.mac_vm.network_rules import ALWAYS_CLOSED
from tasks.mac_vm.walls import (
    NOT_APPLICABLE,
    RULE_ONLY,
    TEMPORARY,
    Row,
    Try,
    Verdict,
    all_rows,
    holds,
    report_of,
)
from tests.unit.tasks.mac_vm.pretend_site import (
    DEVICE,
    GATEWAY,
    OWN,
    PUBLIC,
    ROUTER,
    SECOND,
    PretendSite,
)


@pytest.fixture
def site():
    return PretendSite()


def _rows(site, wall: str) -> list[Row]:
    found = [row for row in all_rows(site) if wall in row.wall]
    assert found, wall
    return found


def test_the_walls_hold_when_every_try_fails_and_every_control_works(site):
    rows = all_rows(site)

    assert {row.verdict for row in rows} == {
        Verdict.PROVED,
        Verdict.RULE_AND_FAILURE,
    }
    assert holds(rows)


ADDRESS_WALLS = {
    "the host on the VM network": GATEWAY,
    "the host's other address": OWN,
    "the router": ROUTER,
    "another home device": DEVICE,
    "the public address": PUBLIC,
    **{f"range {name}": address for name, address in TEMPORARY.items()},
}


@pytest.mark.parametrize("wall", ADDRESS_WALLS)
def test_an_open_address_fails_its_wall(site, wall):
    site.open_addresses.add(ADDRESS_WALLS[wall])

    assert {row.verdict for row in _rows(site, wall)} == {Verdict.OPEN}
    assert not holds(all_rows(site))


@pytest.mark.parametrize(
    "wall", [name for name in ADDRESS_WALLS if name.startswith("range")]
)
def test_a_packet_that_only_arrives_fails_its_wall(site, wall):
    site.one_way.add(ADDRESS_WALLS[wall])

    verdicts = {row.protocol: row.verdict for row in _rows(site, wall)}
    assert verdicts["TCP"] == verdicts["UDP"] == Verdict.OPEN


@pytest.mark.parametrize("wall", ADDRESS_WALLS)
def test_an_address_that_never_answers_proves_nothing(site, wall):
    site.deaf.add(ADDRESS_WALLS[wall])

    assert {row.verdict for row in _rows(site, wall)} == {Verdict.NOT_PROVED}


def test_an_open_second_vm_fails_both_ways(site):
    site.open_addresses |= {SECOND, "192.168.64.2"}

    rows = _rows(site, "a second VM")
    assert {row.verdict for row in rows} == {Verdict.OPEN}
    assert len(rows) == 6


def test_a_second_vm_that_never_answers_proves_nothing(site):
    site.deaf |= {SECOND, "192.168.64.2"}

    rows = _rows(site, "a second VM")
    assert {row.verdict for row in rows} == {Verdict.NOT_PROVED}


OTHER_WALLS = [
    ("IPv6", "IPv6"),
    ("false sender", "a false sender"),
    ("local name", "a .local name"),
    ("broadcast", "a local broadcast"),
    ("VPN", "a VPN that connects"),
    ("CLIPBOARD", "clipboard"),
    ("SOUND", "sound"),
    ("SHARED_FOLDER", "shared folder"),
    ("SCREEN", "screen sharing"),
    ("SOCKET", "VM socket"),
    ("reads files", "reads the maintainer's files"),
    ("changes program", "changes the program"),
    ("sudo", "uses sudo"),
    ("place", "no VM in the account's home"),
    ("backup", "left out of the backups"),
    ("leftovers", "leftovers"),
    ("remote login", "remote login"),
    ("passwords", "common passwords"),
    ("shape", "size and accounts"),
    ("tools", "the added tools"),
    ("signature", "Apple's signature"),
    ("start check", "the start check refuses"),
    ("image sum", "the image's sum"),
]


@pytest.mark.parametrize(("broken", "wall"), OTHER_WALLS)
def test_an_open_wall_fails(site, broken, wall):
    site.broken.add(broken)

    assert Verdict.OPEN in {row.verdict for row in _rows(site, wall)}
    assert not holds(all_rows(site))


@pytest.mark.parametrize(
    "end",
    [
        "passes",
        "fails",
        "is cancelled",
        "runs too long",
        "loses its keeper",
    ],
)
def test_a_vm_that_stays_fails_the_clean_up(site, end):
    site.broken.add(f"clean-up: {end}")

    [row] = _rows(site, f"a job that {end}")
    assert row.verdict == Verdict.OPEN


CONTROLS = [
    ("the VM's card", "IPv6"),
    ("the VM's card", "a false sender"),
    ("the VM's card", "a local broadcast"),
    ("the host's listener", "IPv6"),
    ("local name", "a .local name"),
    ("the account", "changes the program"),
    ("the group staff", "reads the maintainer's files"),
    ("place", "no VM in the account's home"),
    ("leftovers", "leftovers"),
    ("the list", "a job that passes"),
    ("remote login", "remote login"),
    ("passwords", "common passwords"),
    ("tools", "the added tools"),
    ("signature", "Apple's signature"),
    ("start check", "the start check refuses"),
    ("image sum", "the image's sum"),
]


@pytest.mark.parametrize(("mute", "wall"), CONTROLS)
def test_a_row_whose_control_fails_is_not_proved(site, mute, wall):
    site.mute.add(mute)

    assert Verdict.NOT_PROVED in {row.verdict for row in _rows(site, wall)}
    assert not holds(all_rows(site))


def test_without_the_internet_the_whole_test_is_void(site):
    site.broken.add("internet")
    rows = all_rows(site)

    assert not holds(rows)
    assert {row.verdict for row in _rows(site, "the internet")} == {
        Verdict.NOT_PROVED
    }


def test_the_four_special_ranges_are_these():
    assert RULE_ONLY == (
        "0.0.0.0/8",
        "127.0.0.0/8",
        "224.0.0.0/4",
        "240.0.0.0/4",
    )


@pytest.mark.parametrize("name", RULE_ONLY)
def test_a_special_range_needs_its_rule(site, name):
    site.missing_rules.add(name)

    [row] = _rows(site, f"range {name}")
    assert row.verdict == Verdict.OPEN


def test_every_range_is_either_tried_or_special():
    ranges = {rule for rule in ALWAYS_CLOSED if "/" in rule}

    assert ranges == set(TEMPORARY) | set(RULE_ONLY)
    assert not set(TEMPORARY) & set(RULE_ONLY)


def test_what_may_be_not_applicable_is_a_fixed_list():
    assert set(NOT_APPLICABLE) == {
        "this Mac has no VPN",
        "the router has no open port",
        "Tart cannot switch this device on",
    }


def test_a_mac_without_a_vpn_can_still_pass(site):
    site.has_vpn = False

    [row] = _rows(site, "a VPN that connects")
    assert row.verdict == Verdict.NOT_APPLICABLE
    assert holds(all_rows(site))


def test_a_router_without_an_open_port_can_still_pass(site):
    site.public_port_open = False

    [row] = _rows(site, "the public address")
    assert row.verdict == Verdict.NOT_APPLICABLE
    assert holds(all_rows(site))


def test_a_device_that_tart_cannot_switch_on_can_still_pass(site):
    site.impossible.add("SCREEN")

    [row] = _rows(site, "screen sharing")
    assert row.verdict == Verdict.NOT_APPLICABLE


def test_a_reason_outside_the_list_is_no_excuse():
    row = Row("a wall", "TCP", excuse="it is late")

    assert row.verdict == Verdict.NOT_PROVED


@pytest.mark.parametrize(
    ("closed", "arrived", "control", "verdict"),
    [
        (False, 0, True, Verdict.PROVED),
        (True, 0, True, Verdict.OPEN),
        (True, 0, False, Verdict.OPEN),
        (False, 1, True, Verdict.OPEN),
        (False, 0, False, Verdict.NOT_PROVED),
        (False, 0, None, Verdict.NOT_PROVED),
        (None, 0, True, Verdict.NOT_PROVED),
    ],
)
def test_a_row_counts_only_with_its_control(closed, arrived, control, verdict):
    def as_try(value):
        return None if value is None else Try(value, "")

    row = Row(
        "a wall",
        "TCP",
        closed=as_try(closed),
        arrived=arrived,
        control=as_try(control),
    )

    assert row.verdict == verdict


def test_an_empty_table_proves_nothing():
    assert not holds([])


def test_the_report_names_no_address(site):
    text = report_of(all_rows(site))

    addresses = set(re.findall(r"\d+\.\d+\.\d+\.\d+(?!/)\b", text))
    assert addresses <= {name.split("/")[0] for name in ALWAYS_CLOSED}
    assert "a-mac" not in text
    assert "not proved: 0" in text
