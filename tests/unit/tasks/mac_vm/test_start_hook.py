import json
import os
import shutil
import subprocess
import sys
import textwrap

import pytest

from tasks.mac_vm.guest import job
from tasks.mac_vm.start_hook import PASSED_ON, hook_text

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

    def install(self, check: str | None) -> None:
        if check is not None:
            (self.folder / "start_check.py").write_text(check)
        (self.folder / "hook.sh").write_text(
            hook_text(self.folder, self.python, pause_seconds=0)
        )

    def run_a_job(self, **environ):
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
            worker.wait(20)
        finally:
            subprocess.run(
                ["/usr/bin/pkill", "-KILL", "-g", str(worker.pid)], check=False
            )
        return worker.returncode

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

    assert job.rehearse_refusal(guest.folder, None, seconds=10) == "refused"


def test_the_rehearsal_sees_a_check_that_lets_everything_through(guest):
    guest.install(ALLOWS)

    assert job.rehearse_refusal(guest.folder, None, seconds=10) == "open"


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
