import json
import subprocess
import sys
from pathlib import Path

from tasks.mac_vm.guest import prepare
from tasks.mac_vm.image import package_modules
from tasks.mac_vm.start_hook import hook_text
from tests.unit.tasks.mac_vm.recorded import (
    COMMIT,
    JOB,
    RUN,
    recorded,
    runner_environment,
)

_STEP_THAT_ALWAYS_RUNS = """\
import subprocess, sys
with open(sys.argv[2], "w") as said:
    subprocess.run(["/bin/bash", sys.argv[1]], stdout=said)
open(sys.argv[2] + ".a-step-ran", "w").close()
"""


class PreparedGuest:
    """A VM's folder as the image has it, with one chosen job."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.python = sys.executable
        self.event = recorded("event")
        self.environment = runner_environment()
        self.chosen = {"run": RUN, "job": JOB, "commit": COMMIT}
        self.event_text: str | None = None
        (folder / "mac_vm").mkdir()
        for name, text in package_modules().items():
            (folder / "mac_vm" / name).write_text(text)
        (folder / "start_check.py").write_text(
            prepare.START_CHECK.replace("/opt/ci-guest", str(folder))
        )

    def run_a_job(self) -> int:
        event = self.folder / "event.json"
        if self.event_text != "no file":
            event.write_text(self.event_text or json.dumps(self.event))
        if self.chosen is not None:
            (self.folder / "chosen.json").write_text(json.dumps(self.chosen))
        hook = self.write_the_hook()
        worker = subprocess.Popen(
            [
                sys.executable,
                "-c",
                _STEP_THAT_ALWAYS_RUNS,
                hook,
                self.folder / "said",
            ],
            env={"GITHUB_EVENT_PATH": str(event), **self.environment},
            start_new_session=True,
        )
        try:
            return worker.wait(30)
        finally:
            subprocess.run(
                ["/usr/bin/pkill", "-KILL", "-g", str(worker.pid)], check=False
            )

    def write_the_hook(self) -> Path:
        hook = self.folder / "hook.sh"
        hook.write_text(hook_text(self.folder, self.python, pause_seconds=0))
        return hook

    @property
    def said(self) -> str:
        return (self.folder / "said").read_text()

    @property
    def a_step_ran(self) -> bool:
        return (self.folder / "said.a-step-ran").exists()
