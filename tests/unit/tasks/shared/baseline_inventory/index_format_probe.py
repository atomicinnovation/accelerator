from pathlib import Path

from tasks.shared.baseline_inventory.assembly import assemble
from tasks.shared.baseline_inventory.index_document import index_document
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    inventory_inputs,
    older_main_run,
    scenario_choices,
    scenario_runs,
    with_the_older_main_run,
)


def index_format_probe(root: Path) -> str:
    return index_document(
        assemble(
            inventory_inputs(
                root,
                with_the_older_main_run(scenario_choices()),
                (
                    *scenario_runs(frontend=True, legs_differ=True),
                    older_main_run(),
                ),
            )
        )
    )
