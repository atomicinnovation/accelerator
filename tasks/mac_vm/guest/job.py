"""Runs as root inside a job's VM, started by the keeper."""

import contextlib
import json
import os
import pwd
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

_FOLDER = Path("/opt/ci-guest")
_ACCOUNT = "runner"
_REHEARSAL_SECONDS = 20
_PLAIN_PATH = "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
_FALSE_EVENT = {"action": "a rehearsal"}
_STAND_IN_WORKER = (
    "import subprocess, sys, time;"
    "subprocess.run(['/bin/bash', sys.argv[1]], stdout=subprocess.DEVNULL);"
    "time.sleep(60)"
)


def _become(account: str | None) -> None:
    if account is None:
        return
    entry = pwd.getpwnam(account)
    os.initgroups(account, entry.pw_gid)
    os.setgid(entry.pw_gid)
    os.setuid(entry.pw_uid)


def _home_of(account: str | None) -> str:
    return pwd.getpwnam(account).pw_dir if account else str(Path.home())


def rehearse_refusal(
    folder: Path, account: str | None, seconds: float = _REHEARSAL_SECONDS
) -> str:
    with tempfile.TemporaryDirectory() as scratch:
        event = Path(scratch) / "event.json"
        event.write_text(json.dumps(_FALSE_EVENT))
        Path(scratch).chmod(0o755)
        worker = subprocess.Popen(
            [sys.executable, "-I", "-c", _STAND_IN_WORKER, folder / "hook.sh"],
            env={
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_EVENT_PATH": str(event),
            },
            user=account,
            group=pwd.getpwnam(account).pw_gid if account else None,
            extra_groups=[] if account else None,
            start_new_session=True,
        )
        try:
            worker.wait(seconds)
        except subprocess.TimeoutExpired:
            return "open"
        else:
            was_killed = worker.returncode == -signal.SIGKILL
            return "refused" if was_killed else "open"
        finally:
            _end_group(worker)


def _end_group(worker: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(worker.pid, signal.SIGKILL)
    worker.wait()


def choose(folder: Path, given: bytes) -> None:
    chosen = json.loads(given)
    target = folder / "chosen.json"
    target.write_text(
        json.dumps({name: chosen[name] for name in ("run", "job", "commit")})
    )
    target.chmod(0o644)


def run(folder: Path, account: str | None, configuration: bytes) -> NoReturn:
    home = _home_of(account)
    _become(account)
    listener = folder / "runner/bin/Runner.Listener"
    os.chdir(folder / "runner")
    os.execve(  # noqa: S606
        listener,
        [str(listener), "run"],
        {
            "ACTIONS_RUNNER_HOOK_JOB_STARTED": str(folder / "hook.sh"),
            "ACTIONS_RUNNER_INPUT_JITCONFIG": configuration.decode(),
            "HOME": home,
            "LANG": "en_US.UTF-8",
            "PATH": _PLAIN_PATH,
            "USER": account or "",
        },
    )


def main() -> None:
    match sys.argv[1:]:
        case ["rehearse-refusal"]:
            print(rehearse_refusal(_FOLDER, _ACCOUNT))
        case ["choose"]:
            choose(_FOLDER, sys.stdin.buffer.read())
        case ["run"]:
            run(_FOLDER, _ACCOUNT, sys.stdin.buffer.read())
        case _:
            sys.exit("unknown request")


if __name__ == "__main__":
    main()
