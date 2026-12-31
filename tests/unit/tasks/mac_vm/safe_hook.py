"""The start hook as a test may run it: it knows a worker of its own only."""

import secrets
from pathlib import Path

from tasks.mac_vm.start_hook import hook_text


def new_worker_name() -> str:
    # Linux keeps only 15 characters of a program's name.
    return f"tw-{secrets.token_hex(6)}"


def write_safe_hook(folder: Path, python: str, worker: str) -> Path:
    hook = folder / "hook.sh"
    hook.write_text(hook_text(folder, python, pause_seconds=0, worker=worker))
    return hook
