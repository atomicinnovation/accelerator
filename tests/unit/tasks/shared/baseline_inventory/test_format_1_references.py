import tomllib
from typing import Final

import pytest

from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    read_inventory,
)
from tasks.shared.paths import MEASUREMENTS_RELATIVE, REPO_ROOT
from tests.unit.tasks.shared.baseline_inventory.inventory_fixture import (
    EXPECTED,
    FIXTURE,
)
from tests.unit.tasks.shared.baseline_inventory.inventory_references import (
    references_digest,
    references_listing,
)

FORMAT_1_REFERENCES: Final = FIXTURE / "format-1-references.txt"
FORMAT_1_PINS: Final = FIXTURE / "format-1-references.toml"
COMMITTED_INVENTORY: Final = (
    REPO_ROOT / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME
)


def test_the_fixtures_references_are_its_format_1_references():
    inventory = read_inventory(EXPECTED / INVENTORY_FILE_NAME)

    assert references_listing(inventory.references()).encode() == (
        FORMAT_1_REFERENCES.read_bytes()
    )


@pytest.mark.skipif(
    not COMMITTED_INVENTORY.exists(),
    reason="no baseline inventory is committed under meta/measurements/",
)
def test_the_committed_inventorys_references_are_its_format_1_references():
    pinned = tomllib.loads(FORMAT_1_PINS.read_text())["real"]
    references = read_inventory(COMMITTED_INVENTORY).references()

    assert (len(references), references_digest(references)) == (
        pinned["count"],
        pinned["digest"],
    ), (
        f"the committed inventory's references are not those pinned in "
        f"{FORMAT_1_PINS}; if the inventory was deliberately recorded "
        f"again, such as after a window reset, pin [real] again from the "
        f"new inventory's references"
    )
