import tempfile
from pathlib import Path

import pytest

from tasks.mac_vm.layout import Layout
from tests.unit.tasks.mac_vm.stand_ins import StandInMac, StandInTart


@pytest.fixture
def short_folder():
    # A socket's path may have only 104 bytes, and pytest's folders are longer.
    with tempfile.TemporaryDirectory(prefix="ci-vm-", dir="/tmp") as folder:
        yield Path(folder)


@pytest.fixture
def layout(short_folder) -> Layout:
    return Layout(root=short_folder / "opt", volume=short_folder / "volume")


@pytest.fixture
def mac() -> StandInMac:
    return StandInMac()


@pytest.fixture
def stand_in(layout, short_folder) -> StandInTart:
    return StandInTart(layout, short_folder / "state")
