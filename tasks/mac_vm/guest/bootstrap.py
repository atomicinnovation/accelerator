"""Adds Tart's guest agent to the base VM. Run once, with sudo, in that VM.

It runs on the Python 3.9 of Apple's command line tools.
"""

import hashlib
import io
import plistlib
import subprocess
import sys
import tarfile
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import IO

AGENT_URL = (
    "https://github.com/openai/tart-guest-agent/releases/download/v0.16.0/"
    "tart-guest-agent-darwin-all.tar.gz"
)
AGENT_SUM = "eba1075696c9ef92fd9da6a7d66e2fcaf999f12ea313d83630dea994cfbc459d"
_AGENT = "tart-guest-agent"
_LABEL = "ci-guest.tart-guest-agent"


def _run(*words: str) -> None:
    subprocess.run(words, check=True)


def _open(url: str) -> IO[bytes]:
    return urllib.request.urlopen(url, timeout=60)  # noqa: S310


def install(
    root: Path = Path("/"),
    run: Callable[..., None] = _run,
    opener: Callable[[str], IO[bytes]] = _open,
    expected: str = AGENT_SUM,
) -> None:
    with opener(AGENT_URL) as answer:
        content = answer.read()
    if hashlib.sha256(content).hexdigest() != expected:
        sys.exit("the guest agent has the wrong sum; nothing was installed")
    folder = root / "opt/ci-guest/bin"
    folder.mkdir(parents=True, exist_ok=True)
    agent = folder / _AGENT
    with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
        member = archive.extractfile(_AGENT)
        if member is None:
            sys.exit("the archive has no guest agent")
        agent.write_bytes(member.read())
    agent.chmod(0o755)
    services = root / "Library/LaunchDaemons"
    services.mkdir(parents=True, exist_ok=True)
    service = services / (_LABEL + ".plist")
    service.write_bytes(
        plistlib.dumps(
            {
                "Label": _LABEL,
                "ProgramArguments": [str(agent), "--run-rpc"],
                "RunAtLoad": True,
                "KeepAlive": True,
            }
        )
    )
    service.chmod(0o644)
    run("/usr/sbin/chown", "-R", "root:wheel", str(folder.parent))
    run("/usr/sbin/chown", "root:wheel", str(service))


if __name__ == "__main__":
    install()
    print("The guest agent is installed. Now shut this VM down.")
