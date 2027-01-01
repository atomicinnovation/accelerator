import copy
import dataclasses
import functools
import shutil
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Self, override

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.github_repository import GitHubRepository
from tasks.ci_experiment.history import ExperimentRecord
from tasks.ci_experiment.push import ExperimentPorts
from tasks.ci_experiment.vcs import AttemptCommit, JjExperimentRepository
from tests.unit.tasks.ci_experiment.push_world import (
    GITHUB_REPOSITORY,
    PIPELINE_PATH,
    World,
    candidate_pipeline,
    experiment_base_files,
    experiment_candidate_files,
    generated_workflow,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    JjRepository,
)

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


type WorkflowMaker = Callable[[ExperimentBranch, int, int], str]


def toy_workflow_of(branch: ExperimentBranch, first: int, last: int) -> str:
    return toy_workflow(first, last, arm=branch.arm)


def run(argv: list[str], cwd: Path) -> str:
    return subprocess.run(
        argv, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


TOY_BASE_FILES = {
    PIPELINE_PATH: "jobs: {}\n",
    GATE: "gate = 1\n",
    "src/code.txt": "original\n",
}
TOY_CANDIDATE_FILES = {"src/code.txt": "changed\n"}


@dataclasses.dataclass(frozen=True)
class BookmarksOn:
    local: frozenset[str]
    remote: frozenset[str]

    @classmethod
    def only_remote(cls, branch: ExperimentBranch, *remotes: str) -> Self:
        return cls(
            local=frozenset(),
            remote=frozenset(f"{branch.name}@{remote}" for remote in remotes),
        )

    def __or__(self, other: Self) -> Self:
        return type(self)(
            local=self.local | other.local, remote=self.remote | other.remote
        )


_BOOKMARKS_ON_A_COMMIT = (
    'local_bookmarks.map(|b| b.name()).join(" ") ++ "|" ++ '
    'remote_bookmarks.map(|b| b.name() ++ "@" ++ b.remote()).join(" ")'
)


class Experiment:
    def __init__(
        self,
        tmp_path: Path,
        *,
        base_files: Mapping[str, str] = TOY_BASE_FILES,
        candidate_files: Mapping[str, str] = TOY_CANDIDATE_FILES,
        repository_type: type[JjExperimentRepository] = JjExperimentRepository,
        workflow_of: WorkflowMaker = toy_workflow_of,
    ) -> None:
        self.slug = SLUG
        self.workflow_of = workflow_of
        self.repository_type = repository_type
        self.tmp_path = tmp_path
        run(["git", "init", "--quiet", "--bare", str(self.origin)], tmp_path)
        self.local = JjRepository(tmp_path / "local")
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
        self.scratch.mkdir()
        self.record = ExperimentRecord(
            base=self.base, baseline=self.base, candidate=self.candidate
        )

    @property
    def origin(self) -> Path:
        return self.tmp_path / "origin.git"

    @property
    def root(self) -> Path:
        return self.local.root

    @property
    def scratch(self) -> Path:
        return self.tmp_path / "scratch"

    @property
    def repository(self) -> JjExperimentRepository:
        return self.repository_type(self.root, scratch=self.scratch)

    def copied_to(self, tmp_path: Path) -> Self:
        copied = copy.copy(self)
        copied.tmp_path = tmp_path
        copied.local = self.local.copied_to(tmp_path / "local")
        shutil.copytree(self.origin, copied.origin)
        copied.scratch.mkdir()
        copied.jj("git", "remote", "set-url", "origin", str(copied.origin))
        return copied

    def attempt(
        self,
        arm: Arm,
        attempt: int = 1,
        reps: tuple[int, int] = (1, 5),
        tree_from: str | None = None,
    ) -> AttemptCommit:
        default = self.base if arm is Arm.BASELINE else self.candidate
        branch = self.branch(arm, attempt)
        return AttemptCommit(
            branch=branch,
            base=self.base,
            tree_from=tree_from or default,
            workflow=self.workflow_of(branch, *reps),
            record=self.record,
        )

    def branch(self, arm: Arm, attempt: int) -> ExperimentBranch:
        return ExperimentBranch(self.slug, arm, attempt)

    def push_top_up(self, reps: tuple[int, int]) -> tuple[str, str]:
        self.repository.push_attempts([self.attempt(Arm.CANDIDATE)])
        first = self.remote_commit(self.branch(Arm.CANDIDATE, 1))
        self.repository.push_attempts(
            [self.attempt(Arm.CANDIDATE, attempt=2, reps=reps, tree_from=first)]
        )
        return first, self.remote_commit(self.branch(Arm.CANDIDATE, 2))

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

    def leave_on_git(self, commit: str, *branches: ExperimentBranch) -> None:
        names = [branch.name for branch in branches]
        self.jj("bookmark", "create", *names, "-r", commit)
        self.jj("git", "export")
        self.jj("bookmark", "delete", *(f"exact:{name}" for name in names))

    def add_remote(self, name: str) -> None:
        remote = self.tmp_path / f"{name}.git"
        run(["git", "init", "--quiet", "--bare", str(remote)], self.tmp_path)
        self.jj("git", "remote", "add", name, str(remote))

    def push_to(
        self, commit: str, branch: ExperimentBranch, *, remote: str
    ) -> None:
        self.jj(
            "git",
            "push",
            "--remote",
            remote,
            "--named",
            f"{branch.name}={commit}",
        )
        self.jj("bookmark", "forget", f"exact:{branch.name}")

    def bookmarks_on(self, commit: str) -> BookmarksOn:
        local, _, remote = self.jj(
            "log", "--no-graph", "-r", commit, "-T", _BOOKMARKS_ON_A_COMMIT
        ).partition("|")
        return BookmarksOn(
            local=frozenset(local.split()), remote=frozenset(remote.split())
        )


class LocalOriginStandingInForGitHub(JjExperimentRepository):
    @override
    def origin(self) -> GitHubRepository:
        return GITHUB_REPOSITORY


@dataclasses.dataclass(frozen=True)
class ToppedUpArm:
    experiment: Experiment
    world: World
    top_up: str

    @property
    def slug(self) -> str:
        return self.experiment.slug

    def ports(self) -> ExperimentPorts:
        return dataclasses.replace(
            self.world.ports(),
            revisions=self.experiment.repository,
            attempt_branches=self.experiment.repository,
        )

    def branch(self, attempt: int) -> ExperimentBranch:
        return self.experiment.branch(Arm.CANDIDATE, attempt)

    def top_up_bookmarks(self) -> BookmarksOn:
        return self.experiment.bookmarks_on(self.top_up)

    def top_up_named_on_origin_and_git(self) -> BookmarksOn:
        return BookmarksOn.only_remote(self.branch(2), "git", "origin")


@dataclasses.dataclass(frozen=True)
class ToppedUpExperiment:
    experiment: Experiment
    first: str
    top_up: str

    @classmethod
    def of(cls, experiment: Experiment, reps: tuple[int, int]) -> Self:
        return cls(experiment, *experiment.push_top_up(reps))

    def copied_to(self, tmp_path: Path) -> Self:
        return dataclasses.replace(
            self, experiment=self.experiment.copied_to(tmp_path)
        )


class ExperimentTemplates:
    """Experiments built once, which each test copies.

    The first read of one builds it, in the environment of the test that
    reads it, so a test isolates its environment before it reads any.
    """

    def __init__(self, new_folder: Callable[[str], Path]) -> None:
        self._new_folder = new_folder

    @functools.cached_property
    def plain(self) -> Experiment:
        return Experiment(self._new_folder("plain"))

    @functools.cached_property
    def topped_up(self) -> ToppedUpExperiment:
        return ToppedUpExperiment.of(
            self.plain.copied_to(self._new_folder("topped-up")), reps=(6, 7)
        )

    @functools.cached_property
    def topped_up_and_named_on_git(self) -> ToppedUpExperiment:
        topped_up = ToppedUpExperiment.of(
            Experiment(
                self._new_folder("named-on-git"),
                base_files=experiment_base_files(),
                candidate_files=experiment_candidate_files(),
                repository_type=LocalOriginStandingInForGitHub,
                workflow_of=lambda branch, first, last: generated_workflow(
                    branch, first, last, pipeline=candidate_pipeline()
                ),
            ),
            reps=(6, 6),
        )
        experiment = topped_up.experiment
        experiment.leave_on_git(
            topped_up.top_up, experiment.branch(Arm.CANDIDATE, 2)
        )
        return topped_up


def a_top_up_also_named_on_git(
    tmp_path: Path, templates: ExperimentTemplates
) -> ToppedUpArm:
    copied = templates.topped_up_and_named_on_git.copied_to(tmp_path)
    world = World(tmp_path)
    topped_up = ToppedUpArm(copied.experiment, world, copied.top_up)
    assert topped_up.top_up_bookmarks() == (
        topped_up.top_up_named_on_origin_and_git()
    )
    for attempt, commit in ((1, copied.first), (2, copied.top_up)):
        world.github.start_run(
            topped_up.branch(attempt).name,
            commit,
            status="completed",
            conclusion="success",
        )
    return topped_up
