from pathlib import Path

import pytest

from tests.support import artefacts


@pytest.fixture(scope="module", autouse=True)
def cargo_is_unreachable():
    def refuse(*_):
        pytest.fail("the hooks lane claims what build:cli:dev built")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(artefacts, "_cargo_build", refuse)
        yield


@pytest.fixture(scope="module")
def shim_bin() -> Path:
    return artefacts.claim_task_built("accelerator-verify")
