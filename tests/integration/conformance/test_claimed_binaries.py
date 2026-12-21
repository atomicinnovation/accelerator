from pathlib import Path

import pytest

from tasks.test.helpers import accelerator_env
from tests.support.claimed_copies import assert_claimed_copy_of


def test_the_overlay_hands_over_claimed_copies_of_the_dev_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ACCELERATOR_BIN", raising=False)
    monkeypatch.delenv("ACCELERATOR_CORPUS_BIN", raising=False)

    overlay = accelerator_env(corpus_bin=True)

    assert_claimed_copy_of(Path(overlay["ACCELERATOR_BIN"]), "accelerator")
    assert_claimed_copy_of(
        Path(overlay["ACCELERATOR_CORPUS_BIN"]), "accelerator-corpus"
    )
