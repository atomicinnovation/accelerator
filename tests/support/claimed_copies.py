import os
from pathlib import Path

from tasks.shared.dev_binary_claims import (
    cargo_output_path,
    digest_of,
    provenance_of,
)
from tasks.shared.paths import CLI_TARGET_DIR


def assert_claimed_copy_of(
    claimed: Path, binary: str, *, target_dir: Path = CLI_TARGET_DIR
) -> None:
    assert target_dir not in claimed.resolve().parents
    assert os.access(claimed, os.X_OK)
    provenance = provenance_of(claimed)
    assert provenance is not None, f"never claimed: {claimed}"
    assert provenance.built == cargo_output_path(binary, target_dir)
    assert digest_of(claimed) == provenance.digest
