import os
import plistlib
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

from .keeper import SECONDS_TO_STOP
from .layout import Layout

_LABEL = "ci-vm.keeper"

type Launchctl = Callable[..., bool]
_SECONDS_TO_EXIT = SECONDS_TO_STOP + 60


def launchctl(*words: str) -> bool:
    return (
        subprocess.run(
            ["/bin/launchctl", *words], capture_output=True, check=False
        ).returncode
        == 0
    )


def _programs_of_this_account() -> str:
    return subprocess.run(
        ["/bin/ps", "-ww", "-U", str(os.getuid()), "-o", "args="],
        capture_output=True,
        text=True,
        errors="replace",
        check=True,
    ).stdout


def _serves(program: str) -> bool:
    return program.startswith(f"{Layout().tart} run ") or program.endswith(
        "ci-vm keeper serve"
    )


class KeeperService:
    """The one start entry of the VM account."""

    def __init__(
        self,
        home: Path,
        account: int,
        launchctl: Launchctl = launchctl,
        what_runs: Callable[[], str] = _programs_of_this_account,
        seconds_to_end: float = _SECONDS_TO_EXIT + 30,
    ) -> None:
        self._entry = home / "Library/LaunchAgents" / f"{_LABEL}.plist"
        self._account = f"gui/{account}"
        self.launchctl = launchctl
        self._what_runs = what_runs
        self._seconds_to_end = seconds_to_end

    def install(self) -> bool:
        if not self.remove():
            return False
        self._entry.parent.mkdir(parents=True, exist_ok=True)
        self._entry.write_bytes(
            plistlib.dumps(
                {
                    "Label": _LABEL,
                    "ProgramArguments": [
                        "/opt/ci-vm/program/ci-vm",
                        "keeper",
                        "serve",
                    ],
                    "RunAtLoad": True,
                    "KeepAlive": {"SuccessfulExit": False},
                    "ExitTimeOut": _SECONDS_TO_EXIT,
                }
            )
        )
        return self.launchctl("bootstrap", self._account, str(self._entry))

    def _all_have_ended(self) -> bool:
        deadline = time.monotonic() + self._seconds_to_end
        while any(map(_serves, self._what_runs().splitlines())):
            if time.monotonic() > deadline:
                return False
            time.sleep(0.05)
        return True

    def remove(self) -> bool:
        self.launchctl("bootout", f"{self._account}/{_LABEL}")
        self._entry.unlink(missing_ok=True)
        return self._all_have_ended()

    def is_installed(self) -> bool:
        return self._entry.exists() and self.launchctl(
            "print", f"{self._account}/{_LABEL}"
        )
