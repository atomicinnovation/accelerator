import shlex
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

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
    BaselineInventoryRefusedError,
    StaleBaselineInventoryError,
    UnreadableJobOsError,
    UnrecordableBaselineInventoryError,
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
    InventoryTexts,
    inventory_texts,
    run_and_attempt,
    stray_test_files,
    write_inventory_texts,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    CiTimingRefusedError,
    UnreadableRunnerOsError,
)
from tasks.shared.ci_timing.failures import Signatures
from tasks.shared.ci_timing.transport import ApiTransport
from tasks.shared.files import atomic_write_bytes


@dataclass(frozen=True, slots=True)
class InventorySources:
    copies: CopySource
    choices: Path
    signatures: Signatures


@dataclass(frozen=True, slots=True)
class InventoryFiles:
    inventory: BaselineInventory
    stored: InventoryTexts
    index: bytes

    def texts(self) -> Iterator[tuple[PurePosixPath, bytes]]:
        yield from self.stored.in_writing_order()
        yield PurePosixPath(INDEX_FILE_NAME), self.index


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


@contextmanager
def _refused_with_a_remedy() -> Iterator[None]:
    try:
        yield
    except BaselineInventoryRefusedError:
        raise
    except CiTimingRefusedError as error:
        raise UnrecordableBaselineInventoryError(
            f"the saved copies and recorded choices build an inventory that "
            f"cannot be recorded: {error}; no edit to the choices or copies "
            f"closes this, so raise it as a bug"
        ) from error


def inventory_files(
    sources: InventorySources,
    transport: ApiTransport,
    ancestry: CommitAncestry,
) -> InventoryFiles:
    with _refused_with_a_remedy():
        return _recorded_inventory_files(sources, transport, ancestry)


def _recorded_inventory_files(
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
        inventory=assembled.inventory,
        stored=inventory_texts(assembled.inventory, name=INVENTORY_FILE_NAME),
        index=index_document(assembled).encode(),
    )


def write_inventory_files(files: InventoryFiles, directory: Path) -> None:
    write_inventory_texts(files.stored, directory / INVENTORY_FILE_NAME)
    atomic_write_bytes(directory / INDEX_FILE_NAME, files.index)
    for relative, _ in files.texts():
        print(f"Wrote {directory / relative}")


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


def _regenerate(sources: InventorySources, directory: Path) -> str:
    return (
        f"run {_regeneration_command(sources, directory)} and commit every "
        f"file it writes"
    )


def check_inventory_files(
    files: InventoryFiles, sources: InventorySources, directory: Path
) -> None:
    for relative, content in files.texts():
        path = directory / relative
        written = _written(path)
        if written != content:
            state = "is missing" if written is None else "is stale"
            raise StaleBaselineInventoryError(
                f"{path} {state}: it is not what the saved copies and "
                f"recorded choices regenerate; "
                f"{_regenerate(sources, directory)}"
            )
        print(f"Checked {path}")
    strays = stray_test_files(files.stored, directory / INVENTORY_FILE_NAME)
    if strays:
        raise StaleBaselineInventoryError(
            f"{strays[0]} is not a test file the regenerated inventory "
            f"lists; {_regenerate(sources, directory)}"
        )
