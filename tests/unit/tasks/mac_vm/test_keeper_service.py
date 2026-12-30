import plistlib

import pytest

from tasks.mac_vm.keeper_service import KeeperService


class Launchctl:
    def __init__(self):
        self.calls = []
        self.loaded = False

    def __call__(self, *words):
        self.calls.append(words)
        if words[0] == "bootstrap":
            self.loaded = True
        if words[0] == "bootout":
            was, self.loaded = self.loaded, False
            return was
        return True


@pytest.fixture
def service(tmp_path):
    return KeeperService(tmp_path, 502, Launchctl(), what_runs=str)


def test_the_keeper_starts_at_the_sign_in_of_its_account_only(
    service, tmp_path
):
    service.install()

    entry = tmp_path / "Library/LaunchAgents/ci-vm.keeper.plist"
    settings = plistlib.loads(entry.read_bytes())
    assert settings["ProgramArguments"] == [
        "/opt/ci-vm/program/ci-vm",
        "keeper",
        "serve",
    ]
    assert settings["RunAtLoad"] is True
    assert service.launchctl.calls[-1] == ("bootstrap", "gui/502", str(entry))


def test_installing_twice_leaves_one_entry(service, tmp_path):
    service.install()
    service.install()

    assert len(list((tmp_path / "Library/LaunchAgents").iterdir())) == 1
    assert service.launchctl.loaded


def test_removing_leaves_nothing_and_works_twice(service, tmp_path):
    service.install()
    service.remove()
    service.remove()

    assert list((tmp_path / "Library/LaunchAgents").iterdir()) == []
    assert not service.launchctl.loaded


def test_the_system_gives_the_keeper_time_to_end_its_vms(service, tmp_path):
    from tasks.mac_vm.keeper import SECONDS_TO_STOP

    service.install()

    entry = tmp_path / "Library/LaunchAgents/ci-vm.keeper.plist"
    limit = plistlib.loads(entry.read_bytes())["ExitTimeOut"]
    assert limit > SECONDS_TO_STOP


TART = "/opt/ci-vm/tart.app/Contents/MacOS/tart run --no-graphics job-1"
KEEPER = (
    "/opt/ci-vm/python/bin/python3 -I /opt/ci-vm/program/ci-vm keeper serve"
)


@pytest.mark.parametrize("left", [TART, KEEPER])
def test_a_keeper_whose_programs_run_on_is_not_removed(tmp_path, left):
    service = KeeperService(
        tmp_path,
        502,
        Launchctl(),
        what_runs=lambda: f"/bin/zsh\n{left}\n",
        seconds_to_end=0.2,
    )

    assert not service.remove()


def test_the_removal_waits_until_the_last_vm_ended(tmp_path):
    looks = iter([TART, TART, "/bin/zsh"])
    service = KeeperService(
        tmp_path, 502, Launchctl(), what_runs=lambda: next(looks)
    )

    assert service.remove()


def test_a_new_entry_waits_for_the_end_of_the_old_keeper(tmp_path):
    service = KeeperService(
        tmp_path,
        502,
        Launchctl(),
        what_runs=lambda: KEEPER,
        seconds_to_end=0.2,
    )

    assert not service.install()
    assert not service.launchctl.loaded
