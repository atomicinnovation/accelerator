import plistlib
import subprocess
from collections.abc import Callable
from pathlib import Path

_LABEL = "ci-vm.keeper"

type Launchctl = Callable[..., bool]


def launchctl(*words: str) -> bool:
    return (
        subprocess.run(
            ["/bin/launchctl", *words], capture_output=True, check=False
        ).returncode
        == 0
    )


class KeeperService:
    """The one start entry of the VM account."""

    def __init__(
        self, home: Path, account: int, launchctl: Launchctl = launchctl
    ) -> None:
        self._entry = home / "Library/LaunchAgents" / f"{_LABEL}.plist"
        self._account = f"gui/{account}"
        self.launchctl = launchctl

    def install(self) -> bool:
        self.remove()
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
                }
            )
        )
        return self.launchctl("bootstrap", self._account, str(self._entry))

    def remove(self) -> None:
        self.launchctl("bootout", f"{self._account}/{_LABEL}")
        self._entry.unlink(missing_ok=True)

    def is_installed(self) -> bool:
        return self._entry.exists() and self.launchctl(
            "print", f"{self._account}/{_LABEL}"
        )
