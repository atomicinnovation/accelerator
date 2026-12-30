"""Runs a part of `mac_vm` with the Python of GitHub's own machine."""

import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType


def _name_this_folder_without_its_build_tooling() -> None:
    """Nothing is installed there, so `tasks/__init__.py` cannot run."""
    package = ModuleType("tasks")
    package.__path__ = [str(Path(__file__).parent)]
    sys.modules["tasks"] = package


def main(task: str) -> int:
    from tasks.ci_experiment.mac_vm_label import (
        MAC_VM_LABEL_PREFIX,
        asks_for_a_mac_vm,
    )
    from tasks.mac_vm import choosing, watching
    from tasks.mac_vm.github import ask_for_all

    match task:
        case "choose":
            now = datetime.now(UTC)
            choosing.main(os.environ, asks_for_a_mac_vm, ask_for_all, now)
            return 0
        case "watch":
            return watching.main(
                os.environ,
                MAC_VM_LABEL_PREFIX,
                ask_for_all,
                now=lambda: datetime.now(UTC),
                sleep=time.sleep,
            )
    return 2


if __name__ == "__main__":
    _name_this_folder_without_its_build_tooling()
    sys.exit(main(*sys.argv[1:]))
