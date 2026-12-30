import re
import time

import pytest

from tasks.mac_vm.network_rules import OpenedNetwork, blocks_in, closed_network
from tasks.mac_vm.tart import (
    Device,
    Tart,
    TartError,
    UnsafeStartError,
    require_a_safe_start,
)
from tests.unit.tasks.mac_vm.test_network_rules import PLANNED

NETWORK = closed_network(own=("192.168.7.20/32",), public_address="8.8.4.4")


@pytest.fixture
def tart(layout, mac, stand_in):
    return Tart(layout, mac)


def _switch_names(call: list[str]) -> set[str]:
    return {word.split("=")[0] for word in call if word.startswith("-")}


def test_a_job_vm_starts_with_exactly_these_switches(tart, stand_in):
    stand_in.add("job-1")

    with tart.started("job-1", NETWORK):
        tart.wait_until_running("job-1")

    [start] = stand_in.starts()
    assert _switch_names(start) == {
        "--no-graphics",
        "--no-audio",
        "--no-clipboard",
        "--net-softnet",
        "--net-softnet-block",
    }
    assert start[-1] == "job-1"


@pytest.mark.parametrize("rule", [*PLANNED, "192.168.7.20/32", "8.8.4.4/32"])
def test_each_block_is_in_the_command_that_starts_the_vm(rule):
    from tasks.mac_vm.tart import start_command

    assert rule in blocks_in(start_command("job-1", NETWORK))


@pytest.mark.parametrize(
    "switch",
    [
        "--dir=/",
        "--net-bridged=en0",
        "--net-host",
        "--vnc",
        "--vnc-experimental",
        "--vsock-socket=4000",
        "--net-softnet-expose=2222:22",
        "--net-softnet-control-fd=3",
        "--net-softnet-allow=0.0.0.0/0",
        "--rosetta=x",
        "--disk=/dev/disk1",
        "--suspendable",
        "--anything-new",
    ],
)
def test_any_other_switch_is_refused(switch):
    from tasks.mac_vm.tart import start_command

    with pytest.raises(UnsafeStartError):
        require_a_safe_start((*start_command("job-1", NETWORK), switch))


@pytest.mark.parametrize("switch", ["--no-audio", "--no-clipboard"])
def test_a_start_without_a_closing_switch_is_refused(switch):
    from tasks.mac_vm.tart import start_command

    remaining = [w for w in start_command("job-1", NETWORK) if w != switch]

    with pytest.raises(UnsafeStartError, match=switch):
        require_a_safe_start(remaining)


def test_only_the_base_may_have_a_window(tart):
    from tasks.mac_vm.tart import start_command

    assert "--no-graphics" not in start_command("base-26", NETWORK, window=True)
    with pytest.raises(UnsafeStartError, match="window"):
        start_command("job-1", NETWORK, window=True)


def test_only_a_test_copy_may_have_an_opened_network(tart):
    from tasks.mac_vm.tart import start_command

    opened = OpenedNetwork(NETWORK, "10.213.77.1")

    assert "--net-softnet-allow=10.213.77.1/32" in start_command(
        "test-1", opened
    )
    for name in ("job-1", "base-26", "image-1"):
        with pytest.raises(UnsafeStartError, match="test copy"):
            start_command(name, opened)


@pytest.mark.parametrize("device", list(Device))
def test_only_a_test_copy_may_have_a_device(device):
    from tasks.mac_vm.tart import start_command

    closed = set(start_command("test-1", NETWORK))
    with_device = set(start_command("test-1", NETWORK, device=device))

    assert len(closed ^ with_device) == 1
    with pytest.raises(UnsafeStartError, match="test copy"):
        start_command("job-1", NETWORK, device=device)


def test_the_vms_live_on_their_own_volume(tart, stand_in, layout):
    tart.vms()

    [environ] = stand_in.environments
    assert environ["TART_HOME"] == str(layout.volume / "tart")
    assert environ["PATH"].split(":")[0] == str(layout.programs)
    assert environ["TART_NO_AUTO_PRUNE"] == "1"


def test_nothing_of_the_callers_environment_goes_along(
    tart, stand_in, monkeypatch
):
    monkeypatch.setenv("GH_TOKEN", "not-a-token")
    monkeypatch.setenv("TART_HOME", "/elsewhere")

    tart.vms()

    [environ] = stand_in.environments
    allowed = r"PATH|HOME|USER|LOGNAME|TMPDIR|TART_\w+|LC_CTYPE|__CF\w+"
    assert all(re.fullmatch(allowed, name) for name in environ)


def test_a_folder_that_is_not_the_own_volume_is_refused(layout, mac, stand_in):
    mac.volume_is_own = False

    with pytest.raises(TartError, match="own volume"):
        Tart(layout, mac)
    assert stand_in.calls == []


def test_programs_that_others_can_change_are_refused(layout, mac, stand_in):
    mac.programs_are_guarded = False

    with pytest.raises(TartError, match="only root"):
        Tart(layout, mac)


def test_no_program_is_looked_up_elsewhere(layout, mac, stand_in):
    layout.tart.unlink()

    with pytest.raises(TartError, match="only root"):
        Tart(layout, mac)


def test_the_guests_input_is_no_argument(tart, stand_in):
    stand_in.add("job-1")
    with tart.started("job-1", NETWORK):
        tart.wait_until_running("job-1")
        tart.execute("job-1", ["/bin/cat"], b"a-secret")

    assert "a-secret" not in str(stand_in.calls)


def test_a_failed_command_names_the_verb_and_not_its_output(tart, stand_in):
    stand_in.save(fails=["clone"])

    with pytest.raises(TartError, match=r"^tart clone failed$"):
        tart.clone("a", "b")


def test_a_vm_is_deleted_again_until_it_is_gone(tart, stand_in):
    stand_in.add("job-1")
    stand_in.save(failing_deletes=2)

    tart.remove("job-1")

    assert stand_in.vms == []


def test_a_vm_that_stays_is_an_error(tart, stand_in):
    stand_in.add("job-1")
    stand_in.save(failing_deletes=99)

    with pytest.raises(TartError, match="cannot be deleted"):
        tart.remove("job-1", tries=3)


def test_the_answer_of_a_guest_is_cut(tart, stand_in):
    stand_in.add("job-1")
    stand_in.guest["loud"] = {"says": "x" * 100_000}
    stand_in.save()
    with tart.started("job-1", NETWORK):
        tart.wait_until_running("job-1")
        with pytest.raises(TartError, match="too long"):
            tart.execute("job-1", ["loud"])


def test_a_list_that_fails_once_does_not_give_the_deletion_up(tart, stand_in):
    stand_in.add("job-1")
    stand_in.save(failing_lists=2)

    tart.remove("job-1")

    assert stand_in.vms == []


def test_a_list_that_never_answers_is_no_deletion(tart, stand_in):
    stand_in.add("job-1")
    stand_in.save(fails=["list"])

    with pytest.raises(TartError, match="cannot be deleted"):
        tart.remove("job-1", tries=3)


def test_a_vm_that_ended_is_not_waited_for(tart, stand_in):
    stand_in.add("job-1")
    stand_in.save(run_dies=1)

    begun = time.monotonic()
    with (
        tart.started("job-1", NETWORK) as process,
        pytest.raises(TartError, match="ended"),
    ):
        tart.wait_until_running("job-1", 60, process)
    assert time.monotonic() - begun < 10
