"""Turns a copy of the base into the job image. Runs as root in that VM.

It runs on the Python 3.9 of Apple's command line tools. The text comes over
standard input, with a call of `answer` added.
"""

import hashlib
import io
import json
import secrets
import subprocess
import sys
import tarfile
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

_CARD = "Ethernet"
_ACCOUNT = "runner"
_HOME = "/Users/runner"
_BUILDER = "/Users/builder"
START_CHECK = """\
import sys

sys.path.insert(0, "/opt/ci-guest")

from mac_vm.start_check import main

main()
"""
_SETTINGS = "ACTIONS_RUNNER_HOOK_JOB_STARTED=/opt/ci-guest/hook.sh\n"
_NO_UPDATES = (
    "AutomaticCheckEnabled",
    "AutomaticDownload",
    "AutomaticallyInstallMacOSUpdates",
    "ConfigDataInstall",
    "CriticalUpdateInstall",
)
_LISTENERS = ("com.openssh.sshd", "com.apple.screensharing", "com.apple.smbd")


def _run(*words: str) -> None:
    subprocess.run(
        words, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def _open(url: str) -> IO[bytes]:
    return urllib.request.urlopen(url, timeout=60)  # noqa: S310


def _random_password() -> str:
    return secrets.token_urlsafe(32)


class Machine:
    def __init__(
        self,
        root: Path = Path("/"),
        run: Callable[..., None] = _run,
        opener: Callable[[str], IO[bytes]] = _open,
        random_password: Callable[[], str] = _random_password,
    ) -> None:
        self.guest = root / "opt/ci-guest"
        self.run = run
        self.random_password = random_password
        self._open = opener

    def unpack(self, name: str, source: list[str], folder: Path) -> None:
        url, expected = source
        with self._open(url) as answer:
            content = answer.read()
        if hashlib.sha256(content).hexdigest() != expected:
            sys.exit(name + " has the wrong sum")
        folder.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
            archive.extractall(str(folder))  # noqa: S202


def _switch_off(run: Callable[..., None]) -> None:
    run("/usr/sbin/networksetup", "-setv6off", _CARD)
    for listener in _LISTENERS:
        run("/bin/launchctl", "disable", "system/" + listener)
    run("/usr/bin/pmset", "-a", "sleep", "0", "displaysleep", "0")
    for name in _NO_UPDATES:
        run(
            "/usr/bin/defaults",
            "write",
            "/Library/Preferences/com.apple.SoftwareUpdate",
            name,
            "-bool",
            "false",
        )


def _write_programs(guest: Path, request: dict[str, Any]) -> None:
    for name, text in request["files"].items():
        (guest / name).write_text(text)
    for name, text in request["package"].items():
        target = guest / "mac_vm" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    (guest / "start_check.py").write_text(START_CHECK)
    (guest / "runner/.env").write_text(_SETTINGS)


def _add_the_job_account(machine: Machine) -> None:
    machine.run(
        "/usr/sbin/sysadminctl",
        "-addUser",
        _ACCOUNT,
        "-fullName",
        "GitHub runner",
        "-home",
        _HOME,
        "-password",
        machine.random_password(),
    )
    machine.run("/usr/sbin/createhomedir", "-c", "-u", _ACCOUNT)
    machine.run(
        "/usr/bin/install",
        "-d",
        "-o",
        _ACCOUNT,
        "-g",
        "staff",
        _HOME + "/work",
    )


def update(run: Callable[..., None]) -> bool:
    try:
        run(
            "/usr/sbin/softwareupdate",
            "--install",
            "--recommended",
            "--agree-to-license",
        )
    except subprocess.CalledProcessError:
        return False
    return True


def prepare(request: dict[str, Any], machine: Machine) -> bool:
    run, guest = machine.run, machine.guest
    run(
        "/usr/sbin/networksetup",
        "-setdnsservers",
        _CARD,
        *request["resolvers"],
    )
    is_updated = update(run)
    machine.unpack("Python", request["python"], guest)
    machine.unpack("the runner", request["runner"], guest / "runner")
    _write_programs(guest, request)
    run("/usr/sbin/chown", "-R", "root:wheel", str(guest))
    run("/bin/chmod", "-R", "go-w", str(guest))
    _add_the_job_account(machine)
    # With the sticky bit the runner can add its own files here, but it cannot
    # replace the settings file that turns the start check on.
    run("/usr/sbin/chown", "root:staff", str(guest / "runner"))
    (guest / "runner").chmod(0o1775)
    _switch_off(run)
    run("/usr/bin/dscl", ".", "-passwd", _BUILDER, machine.random_password())
    return is_updated


def answer(request: dict[str, Any]) -> None:
    print(json.dumps({"updated": prepare(request, Machine())}))
