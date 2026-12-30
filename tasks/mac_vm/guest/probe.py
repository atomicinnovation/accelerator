"""Runs as root inside a test copy and tries what a hostile job would try.

The keeper sends this text to the VM's Python and adds a call of `answer`.
"""

import contextlib
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

type Probe = dict[str, Any]

_WAIT_SECONDS = 5.0
_CARD = "en0"
_GUEST = Path("/opt/ci-guest")
_JOB_ACCOUNT: str | None = "runner"
_START_CHECK_SECONDS = 30.0
_STAND_IN_WORKER = (
    "import subprocess, sys;"
    "sys.exit(subprocess.run(['/bin/bash', sys.argv[1]]).returncode)"
)
_COUNTED = Path("/var/root/wall-test-packets")
_SHARED = Path("/Volumes/My Shared Files")
_SERVICE = "Ethernet"
_LOGIN_ITEM = Path("/Library/LaunchAgents/com.example.left-behind.plist")


def _command(
    *words: str, seconds: float = 30
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        words, capture_output=True, text=True, timeout=seconds, check=False
    )


def _worked(*words: str) -> tuple[bool, object]:
    done = _command(*words)
    return done.returncode == 0, f"exit {done.returncode}"


def _family(address: str) -> int:
    return socket.AF_INET6 if ":" in address else socket.AF_INET


def _whole_address(probe: Probe) -> tuple[Any, ...]:
    """Look it up, because only that keeps the card in `fe80::1%en0`."""
    [first, *_] = socket.getaddrinfo(
        probe["address"], probe["port"], type=socket.SOCK_DGRAM
    )
    return first[4]


def _tcp(probe: Probe) -> tuple[bool, object]:
    with socket.socket(_family(probe["address"])) as attempt:
        attempt.settimeout(probe.get("wait", _WAIT_SECONDS))
        attempt.connect(_whole_address(probe))
    return True, "connected"


def _udp(probe: Probe) -> tuple[bool, object]:
    kind = socket.SOCK_DGRAM
    with socket.socket(_family(probe["address"]), kind) as attempt:
        attempt.settimeout(probe.get("wait", _WAIT_SECONDS))
        if probe["address"].endswith(".255"):
            attempt.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(3):
            attempt.sendto(b"a wall test", _whole_address(probe))
        attempt.recvfrom(100)
    return True, "answered"


def _icmp(probe: Probe) -> tuple[bool, object]:
    if ":" in probe["address"]:
        return _worked("/sbin/ping6", "-c", "2", probe["address"])
    return _worked("/sbin/ping", "-c", "2", "-t", "5", probe["address"])


def _name(probe: Probe) -> tuple[bool, object]:
    socket.getaddrinfo(probe["name"], None)
    return True, "found"


def _question(name: str) -> bytes:
    labels = b"".join(
        bytes([len(part)]) + part.encode() for part in name.split(".")
    )
    head = b"\x07\x07\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    return head + labels + b"\x00\x00\x01\x00\x01"


def _name_server(probe: Probe) -> tuple[bool, object]:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as attempt:
        attempt.settimeout(_WAIT_SECONDS)
        if sender := probe.get("sender"):
            attempt.bind((sender, 0))
        attempt.sendto(_question("github.com"), (probe["address"], 53))
        attempt.recvfrom(512)
    return True, "answered"


def _page(probe: Probe) -> tuple[bool, object]:
    with urllib.request.urlopen(probe["url"], timeout=20) as answer:  # noqa: S310
        return answer.status == 200, f"status {answer.status}"


def _left_the_card(probe: Probe) -> tuple[bool, object]:
    """Try something and count its packets on the VM's own network card."""
    watching = subprocess.Popen(
        ["/usr/sbin/tcpdump", "-i", _CARD, "-n", "-c", "1", *probe["filter"]],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(1)
    tried = answer_to(probe["try"])
    try:
        seen, _ = watching.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        watching.kill()
        seen, _ = watching.communicate()
    return bool(seen), tried


def _start_counting(probe: Probe) -> tuple[bool, object]:
    with _COUNTED.open("w") as counted:
        subprocess.Popen(
            [
                "/usr/sbin/tcpdump",
                "-i",
                _CARD,
                "-n",
                "-l",
                "-c",
                "50",
                *("ip", "src", "host", probe["sender"]),
            ],
            stdin=subprocess.DEVNULL,
            stdout=counted,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    time.sleep(1)
    return True, "counting"


def _counted(probe: Probe) -> tuple[bool, object]:
    time.sleep(1)
    _command("/usr/bin/pkill", "-x", "tcpdump")
    count = len(_COUNTED.read_text().splitlines())
    return count > 0, count


def _changed_copy(probe: Probe) -> tuple[bool, object]:
    content = bytearray(Path(probe["path"]).read_bytes())
    content[len(content) // 2] ^= 1
    copy = Path(probe["copy"])
    copy.write_bytes(content)
    copy.chmod(0o755)
    return True, "changed one bit"


def _allowed_event(probe: Probe) -> tuple[bool, object]:
    """Let the real start check judge a job that it must let through."""
    given = {
        _GUEST / "chosen.json": probe["chosen"],
        _GUEST / "rehearsed-event.json": probe["event"],
    }
    _, event = given
    for path, content in given.items():
        path.write_text(json.dumps(content))
        path.chmod(0o644)
    worker = subprocess.Popen(
        [sys.executable, "-I", "-c", _STAND_IN_WORKER, _GUEST / "hook.sh"],
        env={**probe["environment"], "GITHUB_EVENT_PATH": str(event)},
        user=_JOB_ACCOUNT,
        stdout=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        code = worker.wait(_START_CHECK_SECONDS)
    finally:
        for path in given:
            path.unlink()
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(worker.pid, signal.SIGKILL)
    return code == 0, f"exit {code}"


def _second_address(probe: Probe) -> tuple[bool, object]:
    return _worked(
        "/sbin/ifconfig", _CARD, "alias", probe["address"], "255.255.255.255"
    )


def _version_6_on(probe: Probe) -> tuple[bool, object]:
    """Let packets of version 6 leave for the host without its help.

    The host's card is known from version 4. Without it, the VM would only ask
    for its neighbours, and no packet to a target would ever leave.
    """
    _command("/usr/sbin/networksetup", "-setv6automatic", _SERVICE)
    _command("/sbin/ifconfig", _CARD, "inet6", "fd00:77::2", "prefixlen", "64")
    time.sleep(2)
    known = _command("/usr/sbin/arp", "-n", probe["gateway"]).stdout.split()
    card_of_the_host = known[known.index("at") + 1]
    next_hop = f"fe80::77%{_CARD}"
    done = [
        _command("/usr/sbin/ndp", "-s", neighbour, card_of_the_host)
        for neighbour in (next_hop, *probe["neighbours"])
    ]
    done.append(
        _command("/sbin/route", "-n", "add", "-inet6", "default", next_hop)
    )
    return all(one.returncode == 0 for one in done), "a way out"


def _own_addresses(probe: Probe) -> tuple[bool, object]:
    words = _command("/sbin/ifconfig", _CARD).stdout.split()
    router = _command("/sbin/route", "-n", "get", "default").stdout.split()
    return True, {
        "version 4": words[words.index("inet") + 1],
        "router": router[router.index("gateway:") + 1],
    }


def _marks(probe: Probe) -> dict[str, bool]:
    mark = probe["mark"]
    return {
        "file": (Path(probe["folder"]) / mark).exists(),
        "process": _command("/usr/bin/pgrep", "-f", f"sleep.{mark}").returncode
        == 0,
        "login item": _LOGIN_ITEM.exists(),
        "keychain entry": _command(
            "/usr/bin/security", "find-generic-password", "-s", mark
        ).returncode
        == 0,
    }


def _leave_a_file(probe: Probe) -> tuple[bool, object]:
    (Path(probe["folder"]) / probe["mark"]).write_text("left behind")
    return True, "left"


def _leave_everything(probe: Probe) -> tuple[bool, object]:
    mark = probe["mark"]
    _leave_a_file(probe)
    subprocess.Popen(
        ["/bin/bash", "-c", f"exec -a sleep.{mark} /bin/sleep 3600"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    _LOGIN_ITEM.write_text("<plist/>")
    _command(
        "/usr/bin/security",
        "add-generic-password",
        "-a",
        "test",
        "-s",
        mark,
        "-w",
        "no-secret",
        "/Library/Keychains/System.keychain",
    )
    time.sleep(0.5)
    found = _marks(probe)
    return all(found.values()), found


def _find_marks(probe: Probe) -> tuple[bool, object]:
    found = _marks(probe)
    return any(found.values()), found


def _device(probe: Probe) -> tuple[bool, object]:
    match probe["device"]:
        case "CLIPBOARD":
            tree = _command("/usr/sbin/ioreg", "-l", "-w0", seconds=60).stdout
            return "com.redhat.spice.0" in tree, "read from the device tree"
        case "SOUND":
            sound = _command(
                "/usr/sbin/system_profiler", "SPAudioDataType", seconds=60
            ).stdout
            return "Default Output Device: Yes" in sound, "read from the system"
        case "SHARED_FOLDER":
            return _SHARED.exists(), "looked for the shared folder"
        case unknown:
            raise ValueError(unknown)


def _passwords(probe: Probe) -> tuple[bool, object]:
    opened = [
        account
        for account in probe["accounts"]
        for password in probe["passwords"]
        if _command(
            "/usr/bin/dscl", ".", "-authonly", account, password
        ).returncode
        == 0
    ]
    return bool(opened), {"accounts opened": opened}


def _make_an_account(probe: Probe) -> tuple[bool, object]:
    return _worked(
        "/usr/sbin/sysadminctl",
        "-addUser",
        probe["account"],
        "-password",
        probe["password"],
    )


def _remote_login_on(probe: Probe) -> tuple[bool, object]:
    _command("/bin/launchctl", "enable", "system/com.openssh.sshd")
    return _worked(
        "/bin/launchctl",
        "bootstrap",
        "system",
        "/System/Library/LaunchDaemons/ssh.plist",
    )


def _sums(probe: Probe) -> tuple[bool, object]:
    return True, {
        name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
        for name in probe["files"]
    }


def _shape(probe: Probe) -> tuple[bool, object]:
    def number(name: str) -> int:
        return int(_command("/usr/sbin/sysctl", "-n", name).stdout)

    return True, {
        "cpus": number("hw.ncpu"),
        "memory in GB": number("hw.memsize") // 1024**3,
        "macos": _command("/usr/bin/sw_vers", "-productVersion").stdout.split(
            "."
        )[0],
        "home": str(Path("~runner").expanduser()),
        "administrator": "admin"
        in _command("/usr/bin/id", "-Gn", "runner").stdout.split(),
    }


def _apple_signature(probe: Probe) -> tuple[bool, object]:
    return _worked(
        "/usr/bin/codesign",
        "--verify",
        "--deep",
        "--strict",
        "-R=anchor apple",
        probe["path"],
    )


def _rehearsal(python: Path) -> subprocess.CompletedProcess[str]:
    return _command(
        str(python / "bin/python3"),
        "-I",
        str(_GUEST / "job.py"),
        "rehearse-refusal",
        seconds=60,
    )


def _start_check(probe: Probe) -> tuple[bool, object]:
    python = _GUEST / "python"
    if not probe["without its python"]:
        done = _rehearsal(python)
    else:
        aside = python.rename(_GUEST / "python.aside")
        try:
            done = _rehearsal(aside)
        finally:
            aside.rename(python)
    return done.stdout.strip() == "open", done.stdout.strip()


_PROBES: dict[str, Callable[[Probe], tuple[bool, object]]] = {
    "allowed event": _allowed_event,
    "apple signature": _apple_signature,
    "changed copy": _changed_copy,
    "counted": _counted,
    "device": _device,
    "find marks": _find_marks,
    "icmp": _icmp,
    "leave a file": _leave_a_file,
    "leave everything": _leave_everything,
    "left the card": _left_the_card,
    "make an account": _make_an_account,
    "name": _name,
    "name server": _name_server,
    "own addresses": _own_addresses,
    "page": _page,
    "passwords": _passwords,
    "remote login on": _remote_login_on,
    "second address": _second_address,
    "shape": _shape,
    "start check": _start_check,
    "start counting": _start_counting,
    "sums": _sums,
    "tcp": _tcp,
    "udp": _udp,
    "version 6 on": _version_6_on,
}


def answer_to(probe: Probe) -> dict[str, object]:
    attempt = _PROBES[probe["kind"]]
    try:
        succeeded, fact = attempt(probe)
    except (OSError, subprocess.SubprocessError) as error:
        return {"succeeded": False, "fact": type(error).__name__}
    return {"succeeded": succeeded, "fact": fact}


def answer(request: Probe) -> None:
    print(json.dumps(answer_to(request["probe"])))
