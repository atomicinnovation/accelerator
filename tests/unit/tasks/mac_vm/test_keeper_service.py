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
    return KeeperService(tmp_path, 502, Launchctl())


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
