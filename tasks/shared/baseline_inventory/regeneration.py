import shlex
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.baseline_inventory.ancestry import (
    CommitAncestry,
    confirm_ancestry,
)
from tasks.shared.baseline_inventory.assembly import InventoryInputs, assemble
from tasks.shared.baseline_inventory.choices import read_choices
from tasks.shared.baseline_inventory.copy_digest import copy_digest
from tasks.shared.baseline_inventory.errors import StaleBaselineInventoryError
from tasks.shared.baseline_inventory.index_document import (
    INDEX_FILE_NAME,
    index_document,
)
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    AttemptId,
    BaselineInventory,
    inventory_text,
    write_inventory,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.failures import Signatures
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.run_copy import RunCopy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tasks.shared.ci_timing.transport import ApiTransport
from tasks.shared.files import atomic_write_text


@dataclass(frozen=True, slots=True)
class InventorySources:
    copies: CopySource
    choices: Path
    signatures: Signatures


@dataclass(frozen=True, slots=True)
class InventoryFiles:
    inventory: BaselineInventory
    index: str

    def texts(self) -> Iterator[tuple[str, str]]:
        yield INVENTORY_FILE_NAME, inventory_text(self.inventory)
        yield INDEX_FILE_NAME, self.index


def _address(repository: str, run: AttemptId) -> RunAddress:
    run_id, attempt = run.split("/")
    return RunAddress(repository, int(run_id), int(attempt))


def inventory_files(
    sources: InventorySources,
    transport: ApiTransport,
    ancestry: CommitAncestry,
) -> InventoryFiles:
    choices = read_choices(sources.choices)
    addresses = {
        run: _address(choices.repository, run)
        for run in sorted(choices.accounted_runs)
    }
    records = {
        run: record_for(
            address.repository,
            RunReference(address.run_id, address.attempt),
            transport,
            sources.copies,
            offline=True,
            signatures=sources.signatures,
        )
        for run, address in addresses.items()
    }
    confirm_ancestry(
        choices,
        {run: record.head_sha for run, record in records.items()},
        ancestry,
    )
    assembled = assemble(
        InventoryInputs(
            choices=choices,
            records=records,
            workflow_texts={
                run: RunCopy.open(address, sources.copies).workflow_text
                for run, address in addresses.items()
            },
            copy_digests={
                run: copy_digest(
                    sources.copies.attempt_directory(
                        address.run_id, address.attempt
                    )
                )
                for run, address in addresses.items()
            },
        )
    )
    return InventoryFiles(
        inventory=assembled.inventory, index=index_document(assembled)
    )


def write_inventory_files(files: InventoryFiles, directory: Path) -> None:
    inventory = directory / INVENTORY_FILE_NAME
    write_inventory(files.inventory, inventory)
    print(f"Wrote {inventory}")
    index = directory / INDEX_FILE_NAME
    atomic_write_text(index, files.index)
    print(f"Wrote {index}")


def _written(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _regeneration_command(sources: InventorySources, directory: Path) -> str:
    return shlex.join(
        (
            "mise",
            "run",
            "measure:baseline-inventory",
            "--",
            "--copies",
            str(sources.copies.root),
            "--choices",
            str(sources.choices),
            "--output",
            str(directory),
        )
    )


def check_inventory_files(
    files: InventoryFiles, sources: InventorySources, directory: Path
) -> None:
    for name, text in files.texts():
        path = directory / name
        written = _written(path)
        if written != text.encode():
            state = "is missing" if written is None else "is stale"
            raise StaleBaselineInventoryError(
                f"{path} {state}: it is not what the saved copies and "
                f"recorded choices regenerate; run "
                f"{_regeneration_command(sources, directory)} and commit "
                f"both files"
            )
        print(f"Checked {path}")
