import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

from tasks.mac_vm.guest import job
from tasks.mac_vm.start_hook import PASSED_ON, hook_text
from tests.unit.tasks.mac_vm.prepared_guest import PreparedGuest
from tests.unit.tasks.mac_vm.safe_hook import new_worker_name, write_safe_hook

ALLOWS = "print('allowed')"
REFUSES = "print('the author is not on the list')"
CRASHES = "print('allowed'); raise SystemExit(1)"
CHATTY = "print('allowed'); print('but not really')"

_WORKER = """\
import subprocess, sys
done = subprocess.run(["/bin/bash", sys.argv[1]], stdout=open(sys.argv[2], "w"))
open(sys.argv[2] + ".steps-ran", "w").write(str(done.returncode))
"""


class Guest:
    def __init__(self, folder):
        self.folder = folder
        self.python = sys.executable
        self.worker = new_worker_name()

    def install(self, check: str | None) -> None:
        if check is not None:
            (self.folder / "start_check.py").write_text(check)
        write_safe_hook(self.folder, self.python, self.worker)

    def run_a_job(self, **environ):
        with self.job_that_ended(**environ) as worker:
            return worker.returncode

    @contextlib.contextmanager
    def job_that_ended(self, **environ):
        worker = subprocess.Popen(
            [
                sys.executable,
                "-c",
                _WORKER,
                self.folder / "hook.sh",
                self.folder / "said",
            ],
            env={"PATH": "/nowhere", **environ},
            start_new_session=True,
        )
        try:
            worker.wait(60)
            yield worker
        finally:
            subprocess.run(
                ["/usr/bin/pkill", "-KILL", "-g", str(worker.pid)], check=False
            )

    @property
    def a_step_ran(self) -> bool:
        return (self.folder / "said.steps-ran").exists()

    @property
    def said(self) -> str:
        return (self.folder / "said").read_text()


@pytest.fixture
def guest(tmp_path):
    return Guest(tmp_path)


def test_an_allowed_job_goes_on(guest):
    guest.install(ALLOWS)

    assert guest.run_a_job() == 0
    assert (guest.folder / "said.steps-ran").read_text() == "0"


@pytest.mark.parametrize(
    "check", [REFUSES, CRASHES, CHATTY, "", "syntax error(", None]
)
def test_anything_but_allowed_ends_the_worker(guest, check):
    guest.install(check)

    assert guest.run_a_job() == -9
    assert not guest.a_step_ran


@contextlib.contextmanager
def _worker_elsewhere(folder, name):
    program = folder / name
    program.symlink_to(sys.executable)
    worker = subprocess.Popen(
        [program, "-I", "-S", "-c", "print(flush=True); input()"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        start_new_session=True,
    )
    worker.stdout.readline()
    try:
        yield worker
    finally:
        worker.kill()
        worker.communicate()


def test_a_refusal_ends_a_worker_that_did_not_start_the_hook_itself(guest):
    guest.install(REFUSES)

    with (
        _worker_elsewhere(guest.folder, guest.worker) as worker,
        _worker_elsewhere(guest.folder, new_worker_name()) as other,
        guest.job_that_ended(),
    ):
        assert worker.wait(60) == -9
        assert other.poll() is None


GITHUBS_WORKER = "Runner.Worker"


def test_the_hook_of_the_image_ends_githubs_worker(tmp_path):
    text = hook_text(tmp_path, "/python")

    assert f"/usr/bin/pkill -KILL -x {GITHUBS_WORKER}\n" in text


def test_no_test_can_end_the_worker_of_the_machine_that_runs_it(
    guest, tmp_path_factory
):
    guest.install(REFUSES)
    prepared = PreparedGuest(tmp_path_factory.mktemp("prepared"))

    for hook in (guest.folder / "hook.sh", prepared.write_the_hook()):
        assert "/usr/bin/pkill -KILL -x tw-" in hook.read_text()
        assert GITHUBS_WORKER not in hook.read_text()


def test_every_hook_that_a_test_can_run_comes_from_one_place():
    here = Path(__file__).parent
    makers = {
        module.name
        for module in here.rglob("*.py")
        if re.search(
            r"^from .* import .*\bhook_text\b", module.read_text(), re.MULTILINE
        )
    }

    assert makers == {"safe_hook.py", Path(__file__).name}


def test_a_missing_python_ends_the_worker(guest):
    guest.python = str(guest.folder / "no-python")
    guest.install(ALLOWS)

    assert guest.run_a_job() == -9
    assert not guest.a_step_ran


def test_the_reason_is_in_the_log(guest):
    guest.install(REFUSES)
    guest.run_a_job()

    assert "refuses the job: the author is not on the list" in guest.said


def test_the_check_sees_githubs_values_and_nothing_else(guest):
    guest.install(
        textwrap.dedent("""
            import json, os, pathlib
            pathlib.Path(__file__).with_name("seen").write_text(
                json.dumps(dict(os.environ)))
            print("allowed")
        """)
    )
    guest.run_a_job(
        GITHUB_RUN_ID="7", PYTHONPATH="/tmp", BASH_ENV="/dev/null", OTHER="1"
    )

    seen = json.loads((guest.folder / "seen").read_text())
    assert seen["GITHUB_RUN_ID"] == "7"
    assert set(seen) - {"LC_CTYPE", "__CF_USER_TEXT_ENCODING"} == set(PASSED_ON)


def test_the_hook_is_plain_shell_for_the_shell_of_macos(tmp_path):
    hook = tmp_path / "hook.sh"
    hook.write_text(hook_text(tmp_path, "/python"))

    subprocess.run(["/bin/bash", "-n", hook], check=True)
    if shellcheck := shutil.which("shellcheck"):
        subprocess.run([shellcheck, "--shell=bash", hook], check=True)


@pytest.mark.parametrize("check", [REFUSES, None])
def test_the_rehearsal_sees_a_check_that_refuses(guest, check):
    guest.install(check)

    assert job.rehearse_refusal(guest.folder, None, seconds=60) == "refused"


def test_the_rehearsal_sees_a_check_that_lets_everything_through(guest):
    guest.install(ALLOWS)

    assert job.rehearse_refusal(guest.folder, None, seconds=2) == "open"


def test_the_rehearsal_sees_a_check_that_hangs(guest):
    guest.install("import time; time.sleep(60)")

    assert job.rehearse_refusal(guest.folder, None, seconds=0.5) == "open"


def test_the_chosen_job_is_written_for_the_check(tmp_path):
    chosen = {"run": 7, "job": "test-unit-mac-vm", "commit": "a" * 40}

    job.choose(tmp_path, json.dumps(chosen).encode())

    assert json.loads((tmp_path / "chosen.json").read_text()) == chosen
    assert (tmp_path / "chosen.json").stat().st_mode & 0o777 == 0o644


def test_the_runner_gets_its_configuration_in_one_variable_only(tmp_path):
    runner = tmp_path / "runner/bin"
    runner.mkdir(parents=True)
    listener = runner / "Runner.Listener"
    listener.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, sys\n"
        "pathlib.Path(__file__).with_name('seen').write_text("
        "json.dumps([sys.argv[1:], dict(os.environ)]))\n"
    )
    listener.chmod(0o755)
    pid = os.fork()
    if pid == 0:
        job.run(tmp_path, None, b"one-job-configuration")
        os._exit(1)
    os.waitpid(pid, 0)

    arguments, environ = json.loads((runner / "seen").read_text())
    assert arguments == ["run"]
    holding = [k for k, v in environ.items() if "one-job-configuration" in v]
    assert holding == ["ACTIONS_RUNNER_INPUT_JITCONFIG"]
    assert environ["ACTIONS_RUNNER_HOOK_JOB_STARTED"] == str(
        tmp_path / "hook.sh"
    )


def test_the_runner_gives_root_up_before_it_starts(tmp_path, monkeypatch):
    done = []
    entry = SimpleNamespace(pw_uid=503, pw_gid=20, pw_dir="/Users/runner")
    monkeypatch.setattr(job.pwd, "getpwnam", lambda name: entry)
    for name in ("initgroups", "setgid", "setuid", "chdir", "execve"):
        monkeypatch.setattr(
            job.os, name, lambda *given, name=name: done.append((name, given))
        )

    job.run(tmp_path, "runner", b"a configuration")

    assert [name for name, _ in done] == [
        "initgroups",
        "setgid",
        "setuid",
        "chdir",
        "execve",
    ]
    assert dict(done)["initgroups"] == ("runner", 20)
    assert dict(done)["setgid"] == (20,)
    assert dict(done)["setuid"] == (503,)
