import os
import tempfile
from pathlib import Path

from tasks.shared.dev_binary_claims import (
    cargo_output_path,
    copy_through_uplift_gap,
)
from tasks.shared.paths import CLI_TARGET_DIR


def assert_claimed_copy_of(claimed: Path, binary: str) -> None:
    assert CLI_TARGET_DIR not in claimed.resolve().parents
    assert os.access(claimed, os.X_OK)
    with tempfile.TemporaryDirectory() as reference:
        built = copy_through_uplift_gap(
            cargo_output_path(binary), Path(reference) / binary
        )
        assert claimed.read_bytes() == built.read_bytes()
