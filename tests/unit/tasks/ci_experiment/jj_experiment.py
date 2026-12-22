import subprocess
from collections.abc import Mapping
from pathlib import Path

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.history import ExperimentRecord
from tasks.ci_experiment.vcs import AttemptCommit, JjExperimentRepository
from tests.unit.tasks.shared.build_measurement.repositories import JjRepository

PIPELINE = ".github/workflows/main.yml"
GATE = "tasks/ci_experiment/gate.py"
SLUG = "aa-check"


def toy_workflow(first: int, last: int, arm: Arm = Arm.BASELINE) -> str:
    repetitions = ", ".join(str(rep) for rep in range(first, last + 1))
    return f"""\
name: CI experiment
run-name: {SLUG} / {arm} / attempt 1
on:
  push:
    branches: [ci-experiment/**]
permissions: {{}}
jobs:
  experiment-gate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - run: true
  check-cli:
    needs: experiment-gate
    strategy:
      fail-fast: false
      max-parallel: 2
      matrix:
        os: [ubuntu-latest]
        rep: [{repetitions}]
    runs-on: ${{{{ matrix.os }}}}
    timeout-minutes: 30
    steps:
      - run: true
"""


def run(argv: list[str], cwd: Path) -> str:
    return subprocess.run(
        argv, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


TOY_BASE_FILES = {
    PIPELINE: "jobs: {}\n",
    GATE: "gate = 1\n",
    "src/code.txt": "original\n",
}
TOY_CANDIDATE_FILES = {"src/code.txt": "changed\n"}


class Experiment:
    def __init__(
        self,
        tmp_path: Path,
        *,
        base_files: Mapping[str, str] = TOY_BASE_FILES,
        candidate_files: Mapping[str, str] = TOY_CANDIDATE_FILES,
    ) -> None:
        self.tmp_path = tmp_path
        self.origin = tmp_path / "origin.git"
        run(["git", "init", "--quiet", "--bare", str(self.origin)], tmp_path)
        self.local = JjRepository(tmp_path / "local")
        self.root = self.local.root
        run(
            ["jj", "git", "remote", "add", "origin", str(self.origin)],
            self.root,
        )
        self.base = self.local.commit(base_files, "base")
        run(["jj", "bookmark", "create", "main", "-r", self.base], self.root)
        run(
            ["jj", "git", "push", "--remote", "origin", "--bookmark", "main"],
            self.root,
        )
        self.candidate = self.local.commit(candidate_files, "candidate")
        self.local.commit({"scratch.txt": "mine\n"}, "the agent's own work")
        (self.root / "uncommitted.txt").write_text("in progress\n")
        self.scratch = tmp_path / "scratch"
        self.scratch.mkdir()
        self.repository = JjExperimentRepository(
            self.root, scratch=self.scratch
        )
        self.record = ExperimentRecord(
            base=self.base, baseline=self.base, candidate=self.candidate
        )

    def attempt(
        self,
        arm: Arm,
        attempt: int = 1,
        reps: tuple[int, int] = (1, 5),
        tree_from: str | None = None,
    ) -> AttemptCommit:
        default = self.base if arm is Arm.BASELINE else self.candidate
        return AttemptCommit(
            branch=ExperimentBranch(SLUG, arm, attempt),
            base=self.base,
            tree_from=tree_from or default,
            workflow=toy_workflow(*reps, arm=arm),
            record=self.record,
        )

    def remote_commit(self, branch: ExperimentBranch) -> str:
        return run(
            ["git", "rev-parse", f"refs/heads/{branch.name}"], self.origin
        )

    def remote_branches(self) -> list[str]:
        listed = run(
            ["git", "for-each-ref", "--format=%(refname:short)"], self.origin
        )
        return sorted(listed.splitlines())

    def jj(self, *argv: str, cwd: Path | None = None) -> str:
        return run(["jj", *argv], cwd or self.root)
