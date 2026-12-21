from pathlib import Path

import pytest

from tasks.shared.dev_binary_claims import (
    ClaimedBinaries,
    copy_through_uplift_gap,
)
from tests.support.claimed_copies import assert_claimed_copy_of


def _built_into(target_dir: Path, binary: str, payload: bytes) -> Path:
    built = target_dir / "debug" / binary
    built.parent.mkdir(parents=True, exist_ok=True)
    built.write_bytes(payload)
    built.chmod(0o755)
    return built


@pytest.fixture
def target_dir(tmp_path: Path) -> Path:
    return tmp_path / "target"


@pytest.fixture
def claims() -> ClaimedBinaries:
    return ClaimedBinaries("accelerator-claimed-copies-test-")


def test_a_claim_still_holds_after_cargo_relinks_its_output(
    target_dir: Path, claims: ClaimedBinaries
) -> None:
    built = _built_into(target_dir, "accelerator", b"first build")
    claimed = claims.claim("accelerator", target_dir=target_dir, timeout=0.1)
    built.unlink()
    built.write_bytes(b"second build")

    assert_claimed_copy_of(claimed, "accelerator", target_dir=target_dir)


def test_a_claim_of_another_binary_is_not_a_copy_of_this_one(
    target_dir: Path, claims: ClaimedBinaries
) -> None:
    _built_into(target_dir, "accelerator-work", b"work")
    claimed = claims.claim(
        "accelerator-work", target_dir=target_dir, timeout=0.1
    )

    with pytest.raises(AssertionError):
        assert_claimed_copy_of(claimed, "accelerator", target_dir=target_dir)


def test_a_claim_changed_after_it_was_taken_is_not_a_copy(
    target_dir: Path, claims: ClaimedBinaries
) -> None:
    _built_into(target_dir, "accelerator", b"launcher")
    claimed = claims.claim("accelerator", target_dir=target_dir, timeout=0.1)
    claimed.write_bytes(b"tampered")

    with pytest.raises(AssertionError):
        assert_claimed_copy_of(claimed, "accelerator", target_dir=target_dir)


def test_a_binary_that_was_never_claimed_is_not_a_copy(
    target_dir: Path, tmp_path: Path
) -> None:
    unclaimed = tmp_path / "accelerator"
    unclaimed.write_bytes(b"launcher")
    unclaimed.chmod(0o755)

    with pytest.raises(AssertionError):
        assert_claimed_copy_of(unclaimed, "accelerator", target_dir=target_dir)


def test_a_copy_left_inside_cargos_target_directory_is_not_a_claim(
    target_dir: Path,
) -> None:
    built = _built_into(target_dir, "accelerator", b"launcher")
    inside = copy_through_uplift_gap(built, target_dir / "accelerator")

    with pytest.raises(AssertionError):
        assert_claimed_copy_of(inside, "accelerator", target_dir=target_dir)
