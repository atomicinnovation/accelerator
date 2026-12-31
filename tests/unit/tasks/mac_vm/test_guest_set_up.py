import ast
import hashlib
import io
import plistlib
import tarfile
from pathlib import Path

import pytest

from tasks.mac_vm import guest_programs
from tasks.mac_vm.guest import bootstrap, prepare
from tasks.mac_vm.pins import pinned

GUEST = Path(bootstrap.__file__).parent


@pytest.mark.parametrize("name", ["bootstrap.py", "prepare.py"])
def test_a_program_for_apples_own_python_uses_only_old_syntax(name):
    tree = ast.parse((GUEST / name).read_text(), feature_version=(3, 9))

    unions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr)
    ]
    assert unions == []


def test_the_bootstrap_has_the_agents_pin():
    pin = pinned("guest-agent")

    assert pin.url == bootstrap.AGENT_URL
    assert pin.sha256 == bootstrap.AGENT_SUM


def _archive(name: str, content: bytes) -> bytes:
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        member = tarfile.TarInfo(name)
        member.size = len(content)
        archive.addfile(member, io.BytesIO(content))
    return packed.getvalue()


class Guest:
    """Records what a set-up program does to its VM."""

    def __init__(self, folder: Path, contents: dict[str, bytes]):
        self.folder = folder
        self.contents = contents
        self.commands: list[list[str]] = []

    def run(self, *words: str) -> None:
        self.commands.append(list(words))

    def open(self, url: str):
        return io.BytesIO(self.contents[url])

    def index_of(self, *part: str) -> int:
        for index, command in enumerate(self.commands):
            if all(word in " ".join(command) for word in part):
                return index
        raise AssertionError(f"no command with {part}: {self.commands}")


def test_the_bootstrap_installs_the_agent_as_roots_service(tmp_path):
    archive = _archive("tart-guest-agent", b"the agent")
    guest = Guest(tmp_path, {bootstrap.AGENT_URL: archive})

    bootstrap.install(
        tmp_path, guest.run, guest.open, hashlib.sha256(archive).hexdigest()
    )

    agent = tmp_path / "opt/ci-guest/bin/tart-guest-agent"
    assert agent.read_bytes() == b"the agent"
    [service] = (tmp_path / "Library/LaunchDaemons").iterdir()
    assert plistlib.loads(service.read_bytes())["ProgramArguments"] == [
        str(agent),
        "--run-rpc",
    ]


def test_the_bootstrap_installs_nothing_with_a_wrong_sum(tmp_path):
    guest = Guest(tmp_path, {bootstrap.AGENT_URL: b"changed"})

    with pytest.raises(SystemExit, match="wrong sum"):
        bootstrap.install(tmp_path, guest.run, guest.open)

    assert list(tmp_path.iterdir()) == []
    assert guest.commands == []


@pytest.fixture
def prepared(tmp_path):
    python = _archive("python/bin/python3", b"python")
    runner = _archive("bin/Runner.Listener", b"runner")
    guest = Guest(tmp_path, {"https://p": python, "https://r": runner})
    passwords = iter(["first-random", "second-random"])
    prepare.prepare(
        {
            "resolvers": ["9.9.9.9", "1.1.1.1"],
            "python": ["https://p", hashlib.sha256(python).hexdigest()],
            "runner": ["https://r", hashlib.sha256(runner).hexdigest()],
            "files": {"job.py": "the job", "hook.sh": "the hook"},
            "package": {"start_check.py": "the check"},
        },
        prepare.Machine(
            tmp_path, guest.run, guest.open, lambda: next(passwords)
        ),
    )
    return guest


def test_the_name_servers_come_first(prepared):
    assert prepared.commands[0] == [
        "/usr/sbin/networksetup",
        "-setdnsservers",
        "Ethernet",
        "9.9.9.9",
        "1.1.1.1",
    ]


def test_every_password_becomes_a_random_one_at_the_end(prepared):
    made = prepared.index_of("-addUser runner", "first-random")
    replaced = prepared.index_of("-passwd /Users/builder", "second-random")

    assert made < replaced == len(prepared.commands) - 1


def test_the_job_account_is_no_administrator(prepared):
    command = prepared.commands[prepared.index_of("-addUser")]

    assert "-admin" not in command


@pytest.mark.parametrize(
    "part",
    [
        ("softwareupdate", "--install"),
        ("-setv6off", "Ethernet"),
        ("launchctl disable system/com.openssh.sshd",),
        ("launchctl disable system/com.apple.screensharing",),
        ("pmset -a sleep 0",),
        ("AutomaticCheckEnabled", "false"),
    ],
)
def test_the_vm_neither_listens_nor_sleeps_nor_updates(prepared, part):
    prepared.index_of(*part)


def test_the_programs_of_the_start_check_are_roots(prepared, tmp_path):
    guest = tmp_path / "opt/ci-guest"

    assert (guest / "hook.sh").read_text() == "the hook"
    assert (guest / "mac_vm/start_check.py").read_text() == "the check"
    assert (
        "from mac_vm.start_check import main"
        in (guest / "start_check.py").read_text()
    )
    owned = prepared.commands[prepared.index_of("chown -R root:wheel")]
    assert owned[-1] == str(guest)


def test_the_runners_settings_file_turns_the_check_on(prepared, tmp_path):
    settings = tmp_path / "opt/ci-guest/runner/.env"

    assert settings.read_text() == (
        "ACTIONS_RUNNER_HOOK_JOB_STARTED=/opt/ci-guest/hook.sh\n"
    )


def test_the_runner_may_add_files_but_not_replace_roots(prepared, tmp_path):
    folder = tmp_path / "opt/ci-guest/runner"

    assert folder.stat().st_mode & 0o7777 == 0o1775
    prepared.index_of("chown root:staff", str(folder))


def test_the_job_has_the_folders_of_githubs_image(prepared):
    prepared.index_of("-home /Users/runner")
    prepared.index_of("install -d -o runner", "/Users/runner/work")


def test_a_wrong_sum_ends_the_set_up(tmp_path):
    guest = Guest(tmp_path, {"https://p": b"changed", "https://r": b""})

    with pytest.raises(SystemExit, match="wrong sum"):
        prepare.prepare(
            {
                "resolvers": ["9.9.9.9"],
                "python": ["https://p", "0" * 64],
                "runner": ["https://r", "0" * 64],
                "files": {},
                "package": {},
            },
            prepare.Machine(tmp_path, guest.run, guest.open, lambda: "x"),
        )


def test_a_guest_program_ends_with_its_request():
    text = guest_programs.program_with("prepare.py", {"a": 'it\'s "b"\n'})

    compile(text, "prepare", "exec")
    assert text.count(b"answer(") == 2


def test_a_failed_update_is_reported_and_does_not_end_the_set_up(tmp_path):
    import subprocess

    def run(*words):
        if "softwareupdate" in words[0]:
            raise subprocess.CalledProcessError(1, words)

    assert not prepare.update(run)
    assert prepare.update(lambda *words: None)
