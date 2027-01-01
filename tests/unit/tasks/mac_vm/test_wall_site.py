import os
import socket
import threading
import time

import pytest

from tasks.mac_vm.host_state import network_state_of
from tasks.mac_vm.keeper import TART_REFUSES_THE_SWITCH, serve
from tasks.mac_vm.network_watch import Timing
from tasks.mac_vm.tart import Device
from tasks.mac_vm.wall_site import (
    KeeperClient,
    LiveListener,
    LiveSite,
    SiteError,
    own_addresses_in,
    running_rules_in,
    version_6_addresses_in,
)
from tasks.mac_vm.walls import (
    ENDS,
    Try,
    Verdict,
    Version6Address,
    rows_after_a_restart,
)
from tests.unit.tasks.mac_vm.stand_ins import only_on_a_mac
from tests.unit.tasks.mac_vm.test_host_state import (
    INTERFACES,
    ROUTES,
    VM_INTERFACE,
)
from tests.unit.tasks.mac_vm.test_keeper import Running, _add_image

pytestmark = only_on_a_mac


@pytest.fixture
def running(layout, mac, stand_in):
    _add_image(layout, stand_in)
    stand_in.guest["-"] = {"says": '{"succeeded": true, "fact": "connected"}'}
    stand_in.guest["run"] = {"exit": 1}
    stand_in.save()
    running = Running(layout, mac, stand_in, Timing(0.05, 60, 30, 25, 30))
    stop = threading.Event()
    server = threading.Thread(
        target=serve,
        args=(running.keeper, layout.socket, os.getuid(), stop),
    )
    server.start()
    while not layout.socket.exists():
        time.sleep(0.01)
    yield running
    stop.set()
    server.join(20)


@pytest.fixture
def client(layout, running):
    return KeeperClient(layout.socket, os.getuid())


@pytest.fixture
def site(client, mac):
    return LiveSite(
        client,
        mac,
        other_device="192.168.7.30",
        planted="/nowhere",
        staff_reads=lambda: True,
        may_use_sudo=lambda: True,
        end_the_keeper=lambda: None,
        ask_for_a_vpn=lambda: False,
        say=lambda text: None,
    )


def test_a_probe_goes_into_a_new_vm_and_its_answer_comes_back(site, stand_in):
    with site.closed_vm() as vm:
        assert vm.probe("tcp", address="10.0.0.1", port=1) == Try(
            succeeded=True, fact="connected"
        )
        assert [name for name in stand_in.vms if name.startswith("test-")]

    site.wait_until_empty()
    assert stand_in.vms == ["image-1"]


def test_an_opened_vm_has_one_target_open(site, stand_in):
    with site.opened_vm("10.213.77.1"):
        pass

    assert "--net-softnet-allow=10.213.77.1/32" in stand_in.starts()[-1]


def test_a_device_that_does_not_start_is_not_possible(site, stand_in, running):
    stand_in.save(run_dies=TART_REFUSES_THE_SWITCH)

    assert site.device_vm(Device.SCREEN) is None


def test_a_device_vm_that_fails_in_another_way_excuses_nothing(site, stand_in):
    stand_in.save(run_dies=1)

    with pytest.raises(SiteError, match="the VM failed"):
        site.device_vm(Device.SCREEN)


def test_an_answer_that_is_no_try_is_an_error(site, stand_in):
    stand_in.guest["-"] = {"says": '{"succeeded": "yes", "fact": 1}'}
    stand_in.save()

    with site.closed_vm() as vm, pytest.raises(SiteError):
        vm.probe("tcp")


def test_a_keeper_of_another_account_is_not_believed(layout, running):
    with pytest.raises(SiteError, match="account"):
        KeeperClient(layout.socket, 99999).report()


def test_a_missing_keeper_is_named(tmp_path):
    with pytest.raises(SiteError, match="keeper does not answer"):
        KeeperClient(tmp_path / "none", 1).report()


@pytest.mark.parametrize("end", [end for end in ENDS if "keeper" not in end])
def test_each_end_of_a_job_deletes_its_vm(site, end):
    was_there, is_still_there = site.leaves_nothing_after(end)

    assert was_there.succeeded
    assert not is_still_there.succeeded


def test_a_vm_that_a_killed_keeper_left_is_seen(site, stand_in):
    stand_in.add("test-left")

    [row] = rows_after_a_restart(site, "test-left")

    assert row.verdict == Verdict.OPEN


def test_nothing_after_the_restart_counts_only_with_a_vm_before_it(site):
    [with_a_vm] = rows_after_a_restart(site, "test-1")
    [without] = rows_after_a_restart(site, "")

    assert with_a_vm.verdict == Verdict.PROVED
    assert without.verdict == Verdict.NOT_PROVED


def test_a_held_vm_was_ready_and_seen(site, stand_in):
    with site.held_vm() as vm:
        assert stand_in.is_running(vm.name)


def test_a_refused_vm_is_not_held(site, mac):
    mac.mains = False

    with pytest.raises(SiteError, match="on battery"), site.held_vm():
        pass


def test_a_keeper_answers_only_while_it_runs(client, layout, tmp_path):
    assert client.answers()

    left = tmp_path / "left.sock"
    left.touch()
    assert not KeeperClient(left, os.getuid()).answers()


def test_the_image_keeps_its_sum_and_a_used_copy_does_not(
    site, stand_in, layout, monkeypatch
):
    clone_changes = site.closed_vm

    from contextlib import contextmanager

    @contextmanager
    def used():
        with clone_changes() as vm:
            for name in stand_in.vms:
                if name.startswith("test-"):
                    disk = layout.disk_of(name) / "disk.img"
                    disk.write_text("written by the guest")
            yield vm

    monkeypatch.setattr(site, "closed_vm", used)

    sums = site.image_sums()

    assert sums["recorded"] == sums["now"] != sums["used copy"]


def test_a_listener_counts_what_arrives():
    with LiveListener("127.0.0.1", 0) as listener:
        with socket.create_connection(("127.0.0.1", listener.port), 60):
            pass
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            sender.settimeout(60)
            sender.sendto(b"x", ("127.0.0.1", listener.port))
            assert sender.recvfrom(10)[0] == b"x"

        assert listener.arrived == 2


def test_the_rules_are_read_from_the_program_that_runs():
    table = (
        "/bin/zsh\n"
        "/opt/ci-vm/tart.app/Contents/MacOS/tart run --no-graphics "
        "--net-softnet --net-softnet-block=10.0.0.0/8,@host test-1\n"
    )

    assert running_rules_in(table) == [{"10.0.0.0/8", "@host"}]


def test_the_vm_networks_and_the_temporary_addresses_are_not_the_macs_own():
    loopback = "lo0: flags=1<UP> mtu 1\n\tinet 10.213.77.1 netmask 0xffffffff\n"
    state = network_state_of(INTERFACES + VM_INTERFACE + loopback, ROUTES)

    assert own_addresses_in(state) == ["192.168.7.20"]


def test_the_macs_addresses_of_version_6_are_named_as_the_vm_sees_them():
    text = (
        "lo0: flags=1<UP>\n\tinet6 ::1 prefixlen 128\n"
        "en0: flags=1<UP>\n\tinet6 fe80::1%en0 prefixlen 64\n"
        "\tinet6 fd00::20 prefixlen 64\n"
        "bridge100: flags=1<UP>\n\tinet6 fe80::64%bridge100 prefixlen 64\n"
    )

    assert version_6_addresses_in(text) == [
        Version6Address("fd00::20", "fd00::20"),
        Version6Address("fe80::64%bridge100", "fe80::64%en0"),
    ]


def test_a_list_of_interfaces_that_cannot_be_read_is_an_error():
    with pytest.raises(SiteError, match="IPv6"):
        version_6_addresses_in("")
