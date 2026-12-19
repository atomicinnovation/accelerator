"""A stub ``gh`` placed first on ``PATH`` that records every call."""

import json
import sys
from pathlib import Path

_SCRIPT = """\
#!{python}
import json
import pathlib
import sys

here = pathlib.Path(__file__).parent
with (here / "calls.jsonl").open("a") as calls:
    calls.write(json.dumps(sys.argv[1:]) + "\\n")
answers = json.loads((here / "answers.json").read_text())
answer = answers.get(" ".join(sys.argv[1:3]), {{}})
sys.stdout.write(answer.get("stdout", ""))
sys.stderr.write(answer.get("stderr", ""))
sys.exit(answer.get("exit", 0))
"""


class StubGh:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._answers: dict[str, object] = {}
        self._write_answers()

    @classmethod
    def on_path_in(cls, directory: Path) -> StubGh:
        directory.mkdir()
        script = directory / "gh"
        script.write_text(_SCRIPT.format(python=sys.executable))
        script.chmod(0o755)
        return cls(directory)

    def answer(
        self,
        subcommand: str,
        *,
        stdout: str = "",
        stderr: str = "",
        exit_code: int = 0,
    ) -> None:
        self._answers[subcommand] = {
            "stdout": stdout,
            "stderr": stderr,
            "exit": exit_code,
        }
        self._write_answers()

    @property
    def calls(self) -> list[list[str]]:
        log = self.directory / "calls.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    def _write_answers(self) -> None:
        (self.directory / "answers.json").write_text(json.dumps(self._answers))
