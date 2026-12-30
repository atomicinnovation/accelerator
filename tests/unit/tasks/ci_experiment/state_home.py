from pathlib import Path

import pytest


def isolated_state_home(
    environment: pytest.MonkeyPatch, directory: Path
) -> Path:
    environment.setenv("XDG_STATE_HOME", str(directory))
    return directory
