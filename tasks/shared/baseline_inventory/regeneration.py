import shlex
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from tasks.shared.baseline_inventory.ancestry import CommitAncestry
from tasks.shared.baseline_inventory.assembly import (
    AssembledInventory,
    InventoryInputs,
    assemble,
)
from tasks.shared.baseline_inventory.choices import (
    RecordedChoices,
    read_choices,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.copy_digest import copy_digest
from tasks.shared.baseline_inventory.errors import (
    StaleBaselineInventoryError,
    UnreadableJobOsError,
)
from tasks.shared.baseline_inventory.index_document import (
    INDEX_FILE_NAME,
    index_document,
)
from tasks.shared.baseline_inventory.saved_evidence import read_saved_evidence
from tasks.shared.baseline_inventory.verification import (
    refuse_unvouched_inputs,
    refuse_unvouched_runs,
)
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    AttemptId,
    BaselineInventory,
    inventory_text,
    run_and_attempt,
    write_inventory,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import UnreadableRunnerOsError
from tasks.shared.ci_timing.failures import Signatures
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


def _copy_digests(
    choices: RecordedChoices, copies: CopySource
) -> dict[AttemptId, str]:
    return {
        run: copy_digest(copies.attempt_directory(*run_and_attempt(run)))
        for run in sorted(choices.accounted_runs, key=run_and_attempt)
    }


def _assembled(inputs: InventoryInputs) -> AssembledInventory:
    try:
        return assemble(inputs)
    except UnreadableRunnerOsError as error:
        raise UnreadableJobOsError(str(error)) from error


def inventory_files(
    sources: InventorySources,
    transport: ApiTransport,
    ancestry: CommitAncestry,
) -> InventoryFiles:
    choices = read_choices(sources.choices)
    evidence = read_saved_evidence(sources.copies.root, choices)
    refuse_unvouched_inputs(choices, evidence)
    copied_runs = CopiedRuns.read(
        choices, sources.copies, sources.signatures, transport, ancestry
    )
    window = BaselineWindow.of(choices, copied_runs)
    refuse_unvouched_runs(choices, evidence, copied_runs, window)
    assembled = _assembled(
        InventoryInputs(
            choices=choices,
            copied_runs=copied_runs,
            evidence=evidence,
            window=window,
            copy_digests=_copy_digests(choices, sources.copies),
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
