"""Asks the real tools of macOS, because a pretended one can be imagined."""

import plistlib
import subprocess
import sys

import pytest

from tasks.mac_vm.host_state import network_state_of
from tasks.mac_vm.step_runner import Desk, ThisMachine
from tasks.mac_vm.steps import facts
from tasks.mac_vm.wall_site import single_packets_of_version_6_in
from tests.unit.tasks.mac_vm.pretend_mac import PretendMac
from tests.unit.tasks.mac_vm.stand_ins import only_on_a_mac

pytestmark = only_on_a_mac
MODES = [(0o4750, "4750"), (0o755, "0755"), (0o700, "0700")]


@pytest.fixture
def desk():
    return Desk(ThisMachine(), None, None, None)


@pytest.mark.parametrize(("mode", "told"), MODES)
def test_stat_tells_every_digit_of_a_mode(desk, tmp_path, mode, told):
    program = tmp_path / "program"
    program.touch()
    program.chmod(mode)

    owner, group, found = facts.owner_and_mode(str(program))(desk).split(":")

    assert found == told
    assert owner == program.owner()
    assert group == program.group()


@pytest.mark.parametrize("before", [0o755, 0o1777, 0o2755])
def test_a_folder_loses_every_other_right_with_chmod_700(
    desk, tmp_path, before
):
    folder = tmp_path / "volume"
    folder.mkdir()
    folder.chmod(before)

    assert desk.mac.run(["/bin/chmod", "700", str(folder)])

    assert facts.owner_and_mode(str(folder))(desk).endswith(":0700")


@pytest.mark.parametrize("shown", ["%Lp", "%Mp%Lp"])
@pytest.mark.parametrize(("mode", "_"), MODES)
def test_the_pretended_stat_answers_like_the_real_one(
    desk, tmp_path, mode, _, shown
):
    program = tmp_path / "program"
    program.touch()
    program.chmod(mode)
    pretended = PretendMac()
    pretended.add(str(program), mode=mode)
    words = ["/usr/bin/stat", "-f", shown, str(program)]

    assert pretended.output(words) == desk.mac.output(words)


def test_find_sees_who_else_can_change_a_program(desk, tmp_path, monkeypatch):
    monkeypatch.setattr(facts, "ROOT", "/usr/share/dict")
    assert facts.only_root_can_change_the_programs(desk)

    (tmp_path / "program").touch()
    monkeypatch.setattr(facts, "ROOT", str(tmp_path))
    assert not facts.only_root_can_change_the_programs(desk)


def test_ps_names_a_program_with_its_account(desk):
    [own, *_] = desk.mac.output(["/usr/bin/id", "-un"]).split()

    assert any(
        sys.executable.rsplit("/", 1)[-1] in program
        for program in facts.programs_of(own, desk)
    )


@pytest.mark.parametrize(
    ("setting", "is_softnets"),
    [
        ({"DHCPLeaseTimeSecs": 600, "dhcp_ignore_client_identifier": True}, 1),
        ({"DHCPLeaseTimeSecs": 600}, 0),
        (None, 0),
    ],
)
def test_defaults_gives_the_network_setting(
    desk, tmp_path, monkeypatch, setting, is_softnets
):
    settings = tmp_path / "com.example.sharing.plist"
    if setting:
        settings.write_bytes(plistlib.dumps({"bootpd": setting}))
    monkeypatch.setattr(facts, "_SHARING", str(settings))

    assert facts.has_softnets_setting(desk) == bool(is_softnets)


def _told_by(*words):
    return subprocess.run(
        words, capture_output=True, text=True, check=True
    ).stdout


def test_every_address_that_ifconfig_shows_is_read():
    interfaces = _told_by("/sbin/ifconfig", "-a")

    state = network_state_of(interfaces, "")

    assert len(state.addresses) == interfaces.count("\tinet ") > 0


def test_every_way_out_that_netstat_shows_is_read():
    routes = _told_by("/usr/sbin/netstat", "-rn", "-f", "inet")

    ways_out = [
        route
        for route in network_state_of("", routes).routes
        if route.destination == "default"
    ]

    assert len(ways_out) == routes.count("\ndefault ")


def test_the_packets_of_version_6_are_counted():
    counts = _told_by(*("/usr/sbin/netstat", "-s", "-f", "inet6", "-I", "lo0"))

    assert single_packets_of_version_6_in(counts) is not None


def test_the_mac_says_since_when_it_runs(desk):
    assert len(desk.mac.boot_session()) == 36


@pytest.mark.parametrize("is_a_link", [True, False])
def test_a_copied_link_is_told_from_a_copied_folder(desk, tmp_path, is_a_link):
    elsewhere, log = tmp_path / "elsewhere", tmp_path / "log"
    elsewhere.mkdir()
    log.symlink_to(elsewhere) if is_a_link else log.mkdir()
    template = str(tmp_path / "copy.XXXXXX")
    fresh = desk.mac.output(["/usr/bin/mktemp", "-d", template]).strip()

    assert desk.mac.run(["/bin/cp", "-R", str(log), fresh])

    words = ["/usr/bin/find", f"{fresh}/log", "-maxdepth", "0", "-type", "d"]
    assert bool(desk.mac.output(words).strip()) is not is_a_link
    assert list(elsewhere.iterdir()) == []
