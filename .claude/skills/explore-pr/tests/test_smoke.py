import shutil
import subprocess
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("suite", ["smoke-options", "smoke-hosted"])
def test_the_smoke_check_passes_its_node_suites(suite):
    run = subprocess.run(
        ["node", "--test", str(TESTS / f"{suite}.test.js")],
        capture_output=True,
        text=True,
        check=False,
    )

    assert run.returncode == 0, run.stdout + run.stderr
