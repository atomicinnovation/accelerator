import os
import subprocess
from pathlib import Path

import pytest

from tasks.shared.paths import REPO_ROOT

IDENTITY_REQUEST_VARIABLES = frozenset(
    {"ACTIONS_ID_TOKEN_REQUEST_URL", "ACTIONS_ID_TOKEN_REQUEST_TOKEN"}
)
PRINT_VARIABLE_NAMES = 'python3 -c "import os; print(*os.environ)"'


@pytest.fixture
def scratch_task(tmp_path: Path) -> dict[str, str]:
    config = tmp_path / "mise.toml"
    config.write_text(
        f"[tasks.print-variable-names]\nrun = '{PRINT_VARIABLE_NAMES}'\n"
    )
    return {"MISE_GLOBAL_CONFIG_FILE": str(config)}


def _variables_seen_by(
    *command: str, environment: dict[str, str]
) -> frozenset[str]:
    ran = subprocess.run(
        ["mise", *command],
        cwd=REPO_ROOT,
        env={
            **os.environ,
            **environment,
            **dict.fromkeys(IDENTITY_REQUEST_VARIABLES, "from-the-runner"),
            "HANDED_TO_EVERY_STEP": "kept",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    return frozenset(ran.stdout.split())


@pytest.mark.parametrize(
    "command",
    [
        ("run", "--quiet", "print-variable-names"),
        ("exec", "--", "sh", "-c", PRINT_VARIABLE_NAMES),
    ],
    ids=["mise-run", "mise-exec"],
)
def test_a_program_started_through_mise_cannot_request_the_jobs_identity(
    scratch_task, command
):
    seen = _variables_seen_by(*command, environment=scratch_task)

    assert "HANDED_TO_EVERY_STEP" in seen
    assert not IDENTITY_REQUEST_VARIABLES & seen
