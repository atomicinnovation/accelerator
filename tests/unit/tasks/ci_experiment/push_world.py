"""A simulated repository, GitHub and clock for driving the push command."""

import copy
import dataclasses
import functools
import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from tasks.ci_experiment.actions_state import GhActions
from tasks.ci_experiment.api_requests import (
    API_REQUEST_LIMIT,
    ApiRequestRecord,
    ApiRequestStore,
    CountedGh,
)
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.cache_quota import GhExperimentCaches
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.gate_job import gate_job_name
from tasks.ci_experiment.generator import (
    cache_policy_of,
    continues_past_a_failed_task,
    experiment_workflow,
)
from tasks.ci_experiment.gh import gh_failure
from tasks.ci_experiment.github_repository import GitHubRepository
from tasks.ci_experiment.history import (
    ExperimentRecord,
    PushedAttempt,
    PushedAttempts,
)
from tasks.ci_experiment.publish_policy import GhPublishPolicy
from tasks.ci_experiment.push import ExperimentPorts
from tasks.ci_experiment.recorded_repetitions import (
    RecordedJob,
    RepetitionOnOs,
    RepetitionRecordsUnreachableError,
    RepetitionRecordsUnreadableError,
)
from tasks.ci_experiment.repetition_job import repetition_job_name
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_PATH,
    ExperimentRunPlan,
    RepetitionRange,
)
from tasks.ci_experiment.runs import RunTracker
from tasks.ci_experiment.vcs import (
    HARNESS_DIRECTORY,
    AttemptCommit,
    PartialPushError,
    RemoteUnreachableError,
    RevisionUnresolvableError,
)
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    JobConclusion,
    JobRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunnerSpeedReading,
    StepRecord,
    Unmatched,
)
from tasks.shared.ci_timing.speed_classes import (
    RunnerSpeedClassification,
    UncalibratedClassification,
)
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.clock import Clock
from tests.unit.tasks.ci_experiment import requests_made
from tests.unit.tasks.ci_experiment.actions_api import (
    REPOSITORY,
    FakeActionsApi,
    experiment_run_record,
    job_record,
    stamp,
)
from tests.unit.tasks.ci_experiment.api_request_memory import (
    ApiRequestMemory,
)
from tests.unit.tasks.ci_experiment.cache_api import FakeCaches
from tests.unit.tasks.ci_experiment.harness_read_once import harness_read_once
from tests.unit.tasks.shared.ci_timing import calibration_doubles
from tests.unit.tasks.shared.ci_timing.doubles import task_record
from tests.unit.tasks.shared.ci_timing.speed_class_doubles import (
    UBUNTU,
    fast_and_slow,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
REPETITION_DURATION = timedelta(minutes=10)
REPO_ROOT = Path(__file__).resolve().parents[4]
PIPELINE_PATH = ".github/workflows/main.yml"
MAIN_TEXT = (REPO_ROOT / PIPELINE_PATH).read_text()
GITHUB_REPOSITORY = GitHubRepository("atomicinnovation", "accelerator")
MARKER_STEP = {"name": "Mark the candidate", "run": "echo candidate"}
PUBLISH = f"repos/{REPOSITORY}/environments/publish"
PUBLISH_POLICIES = f"{PUBLISH}/deployment-branch-policies"
MAIN_ONLY_ENVIRONMENT = {
    "name": "publish",
    "deployment_branch_policy": {
        "protected_branches": False,
        "custom_branch_policies": True,
    },
}
FAST_RUNNER = 1.0
SLOW_RUNNER = 1.6
REQUESTS_PER_SPEED_READ = 4
SINGLE_RUN = re.compile(r"repos/[^/]+/[^/]+/actions/runs/(?P<run>[0-9]+)")
MAIN_ONLY_POLICIES = {
    "total_count": 1,
    "branch_policies": [{"id": 1, "name": "main", "type": "branch"}],
}


TASK_STEP = "Run the job's tasks"
TASK_COMMAND = "mise run --continue-on-error test:integration"
PROBE_STEP = calibration_doubles.PROBE_STEP
RELEASE_GUARD = "test:integration:release-guard"
DESIGN_AUTOMATION = "test:integration:design-automation"
REFUSED_CLICK = "a click that navigates to an internal host is refused"
LANE_SECONDS = 600.0


@dataclasses.dataclass(frozen=True)
class RepetitionFailure:
    """How a repetition job failed, as its listing and its record show it.

    `step` is the step the record attributes the failure to, `None` for
    none; `tasks` each failing task with its failing test; `passing` each
    task run to its end beside them in the task step.
    """

    conclusion: str = "failure"
    step: str | None = TASK_STEP
    tasks: tuple[tuple[str, str | None], ...] = (
        (DESIGN_AUTOMATION, REFUSED_CLICK),
    )
    passing: tuple[str, ...] = (RELEASE_GUARD,)

    def recorded(self, job: JobRecord) -> JobRecord:
        failing = tuple(
            FailingTask(
                task=task, test=None if test is None else Reported(value=test)
            )
            for task, test in self.tasks
        )
        first = failing[0] if failing else None
        return job.model_copy(
            update={
                "conclusion": Reported(value=JobConclusion(self.conclusion)),
                "steps": (
                    *job.steps,
                    StepRecord(
                        name=TASK_STEP,
                        command=Reported(value=TASK_COMMAND),
                        execution_seconds=Reported(value=LANE_SECONDS),
                    ),
                ),
                "tasks": Reported(
                    value=(
                        *(
                            task_record(
                                task, step=TASK_STEP, seconds=LANE_SECONDS
                            )
                            for task in self.passing
                        ),
                        *(
                            task_record(
                                task.task,
                                step=TASK_STEP,
                                seconds=None,
                                outcome=TaskOutcome.FAILED,
                            )
                            for task in failing
                        ),
                    )
                ),
                "failure": Reported(
                    value=FailureAttribution(
                        step=NotReported(
                            reason=NotReportedReason.NO_FAILING_STEP
                        )
                        if self.step is None
                        else Reported(value=self.step),
                        task=None if first is None else first.task,
                        test=None if first is None else first.test,
                        failing_tasks=failing,
                        cause=Unmatched(error_lines=(), lines_before=()),
                    )
                ),
            }
        )


type FailurePlace = tuple[Arm, int, str]

FLAKE_OUTSIDE_THE_MEASURED_LANE = RepetitionFailure()


@functools.cache
def candidate_pipeline() -> str:
    pipeline = Workflow.load(MAIN_TEXT)
    document = copy.deepcopy(pipeline.document)
    document["jobs"]["check-cli"]["steps"].append(dict(MARKER_STEP))
    return Workflow(document).dump()


class FakeTime:
    def __init__(self, start: datetime = NOW) -> None:
        self.moment = start
        self.sleeps: list[float] = []
        self.on_sleep: list[Callable[[], None]] = []

    def now(self) -> datetime:
        return self.moment

    def monotonic(self) -> float:
        return (self.moment - NOW).total_seconds()

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.moment += timedelta(seconds=seconds)
        for hook in list(self.on_sleep):
            hook()

    def clock(self) -> Clock:
        return Clock(sleep=self.sleep, now=self.monotonic)


@dataclasses.dataclass
class Commit:
    files: dict[str, str]
    parent: str | None


def harness_files() -> dict[str, str]:
    return {
        f"{HARNESS_DIRECTORY}/{name}": text
        for name, text in harness_read_once().items()
    }


def experiment_base_files() -> dict[str, str]:
    return {
        PIPELINE_PATH: MAIN_TEXT,
        "src/code.txt": "original\n",
        "pyproject.toml": "[project]\n",
        "uv.lock": "lock\n",
        **harness_files(),
    }


def experiment_candidate_files() -> dict[str, str]:
    return {PIPELINE_PATH: candidate_pipeline(), "src/code.txt": "new\n"}


@functools.cache
def generated_workflow(
    branch: ExperimentBranch,
    first: int,
    last: int,
    *,
    pipeline: str = MAIN_TEXT,
    job: str = "check-cli",
    oses: tuple[str, ...] = ("ubuntu-latest",),
    max_parallel: int = 2,
    timeout_minutes: int = 60,
) -> str:
    return experiment_workflow(
        Workflow.load(pipeline),
        ExperimentDesign(
            branch=branch,
            job_id=job,
            oses=oses,
            repetitions=RepetitionRange(first, last),
            max_parallel=max_parallel,
            timeout_minutes=timeout_minutes,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    ).dump()


class FakeRepository:
    def __init__(self, time: FakeTime) -> None:
        self.time = time
        self.commits: dict[str, Commit] = {}
        self.names: dict[str, str] = {}
        self.remote: dict[str, PushedAttempt] = {}
        self.pushes: list[list[AttemptCommit]] = []
        self.rejecting: set[Arm] = set()
        self.origin_hangs = False
        self.on_push: list[Callable[[AttemptCommit, str], None]] = []
        self.workflows_by_commit: dict[str, str] = {}
        base_files = experiment_base_files()
        self.add("old-main", base_files, None)
        self.add("base", base_files, "old-main")
        self.names["main@origin"] = "base"
        self.add("candidate", base_files | experiment_candidate_files(), "base")

    def add(
        self, commit: str, files: dict[str, str], parent: str | None
    ) -> str:
        self.commits[commit] = Commit(dict(files), parent)
        return commit

    def child(
        self, commit: str, parent: str, changes: Mapping[str, str] = {}
    ) -> str:
        return self.add(commit, self.commits[parent].files | changes, parent)

    def origin(self) -> GitHubRepository:
        return GITHUB_REPOSITORY

    def resolve(self, revision: str) -> str:
        commit = self.names.get(revision, revision)
        if commit not in self.commits:
            raise RevisionUnresolvableError(revision, "no such commit")
        return commit

    def file_at(self, revision: str, path: str) -> str | None:
        return self.commits[self.resolve(revision)].files.get(path)

    def workflows_at(self, revision: str) -> dict[str, str]:
        return self._directory_at(revision, ".github/workflows/")

    def harness_at(self, revision: str) -> dict[str, str]:
        return self._directory_at(revision, f"{HARNESS_DIRECTORY}/")

    def _directory_at(self, revision: str, directory: str) -> dict[str, str]:
        return {
            path.removeprefix(directory): text
            for path, text in self.commits[self.resolve(revision)].files.items()
            if path.startswith(directory)
            and "/" not in path.removeprefix(directory)
        }

    def _ancestors(self, commit: str | None) -> list[str]:
        ancestors: list[str] = []
        while commit is not None:
            ancestors.append(commit)
            commit = self.commits[commit].parent
        return ancestors

    def is_on_main(self, revision: str) -> bool:
        return self.resolve(revision) in self._ancestors(
            self.names["main@origin"]
        )

    def descends_from(self, revision: str, ancestor: str) -> bool:
        return self.resolve(ancestor) in self._ancestors(self.resolve(revision))

    def paths_changed(self, base: str, revision: str) -> list[str]:
        before = self.commits[self.resolve(base)].files
        after = self.commits[self.resolve(revision)].files
        return sorted(
            path
            for path in before.keys() | after.keys()
            if before.get(path) != after.get(path)
        )

    def history(self, slug: str, arm: Arm) -> PushedAttempts:
        return PushedAttempts(
            tuple(
                sorted(
                    (
                        attempt
                        for attempt in self.remote.values()
                        if attempt.branch.slug == slug
                        and attempt.branch.arm is arm
                    ),
                    key=lambda attempt: attempt.branch.attempt,
                )
            )
        )

    def local_history(self, slug: str, arm: Arm) -> PushedAttempts:
        return FakeRepository.history(self, slug, arm)

    def push_attempts(self, attempts: Sequence[AttemptCommit]) -> None:
        self.pushes.append(list(attempts))
        if self.origin_hangs:
            raise RemoteUnreachableError(
                ["git", "push"], "no answer within 300s"
            )
        pushed: list[ExperimentBranch] = []
        for attempt in attempts:
            if attempt.branch.arm in self.rejecting:
                continue
            self.land(attempt)
            pushed.append(attempt.branch)
        if len(pushed) < len(attempts):
            raise PartialPushError(pushed)

    def land(self, attempt: AttemptCommit) -> str:
        commit = f"{attempt.branch.name}#commit"
        tree = self.commits[self.resolve(attempt.tree_from)].files
        self.add(
            commit,
            tree | {EXPERIMENT_WORKFLOW_PATH: attempt.workflow},
            attempt.base,
        )
        self.workflows_by_commit[commit] = attempt.workflow
        self.remote[attempt.branch.name] = PushedAttempt(
            branch=attempt.branch,
            commit=commit,
            plan=ExperimentRunPlan.of(Workflow.load(attempt.workflow)),
            record=attempt.record,
            pushed_at=self.time.now(),
            cache_policy=cache_policy_of(Workflow.load(attempt.workflow)),
            continues_past_a_failed_task=continues_past_a_failed_task(
                Workflow.load(attempt.workflow)
            ),
        )
        for hook in self.on_push:
            hook(attempt, commit)
        return commit

    @property
    def pushed_branches(self) -> list[str]:
        return [attempt.branch.name for push in self.pushes for attempt in push]


def repetition_job(
    branch: ExperimentBranch,
    os: str,
    repetition: int,
    *,
    job_id: int,
    status: str = "completed",
    conclusion: str | None = "success",
    created_at: datetime = NOW,
) -> dict[str, object]:
    return job_record(
        status,
        [os],
        created_at,
        name=repetition_job_name(branch, os, repetition),
        job_id=job_id,
        conclusion=conclusion,
    )


@dataclasses.dataclass
class RunScript:
    """How a run progresses as its status is read, one read at a time."""

    polls_in_progress: int = 2
    conclusion: str = "success"
    gate: str = "success"
    annotations: Sequence[dict[str, object]] = ()
    repetitions: Mapping[int, str] = dataclasses.field(default_factory=dict)
    other_repetitions: str = "success"

    def conclusion_of(self, repetition: int) -> str:
        return self.repetitions.get(repetition, self.other_repetitions)


class FakeGitHub(FakeActionsApi):
    def __init__(self, time: FakeTime) -> None:
        super().__init__(
            answers={
                PUBLISH: MAIN_ONLY_ENVIRONMENT,
                PUBLISH_POLICIES: MAIN_ONLY_POLICIES,
            }
        )
        self.time = time
        self.unlisted_polls: dict[str, int] = {}
        self.server_errors: set[str] = set()
        self.next_run_id = 1000
        self.scripts: dict[int, RunScript] = {}
        self.caches = FakeCaches()
        self.failures: dict[FailurePlace, str] = {}

    def __call__(self, argv: Sequence[str]) -> str:
        if urlsplit(argv[-1]).path in self.server_errors:
            self.calls.append(list(argv))
            raise gh_failure(
                " ".join(["gh", *argv]), 1, "gh: Bad Gateway (HTTP 502)"
            )
        return super().__call__(argv)

    def answer(self, argv: Sequence[str]) -> str | None:
        if self.caches.is_cache_request(argv):
            self.calls.append(list(argv))
            return self.caches.answer(argv)
        address = urlsplit(argv[-1])
        if single := SINGLE_RUN.fullmatch(address.path):
            self._progress(int(single["run"]))
        branch = parse_qs(address.query).get("branch", [None])[0]
        if branch is not None and self.unlisted_polls.get(branch, 0) > 0:
            self.calls.append(list(argv))
            self.unlisted_polls[branch] -= 1
            return json.dumps({"workflow_runs": []})
        return super().answer(argv)

    def _progress(self, run_id: int) -> None:
        script = self.scripts.get(run_id)
        if script is None:
            return
        run = next(run for run in self.runs if run["id"] == run_id)
        if script.polls_in_progress > 0:
            script.polls_in_progress -= 1
            run["status"] = "in_progress"
            return
        del self.scripts[run_id]
        run["status"] = "completed"
        run["conclusion"] = script.conclusion
        run["updated_at"] = stamp(self.time.now())
        gate_job_id = run_id * 10
        branch = ExperimentBranch.parse(str(run["head_branch"]))
        self.jobs[run_id] = [
            job_record(
                "completed",
                ["ubuntu-latest"],
                self.time.now(),
                name=gate_job_name(branch),
                job_id=gate_job_id,
                conclusion=script.gate,
            ),
            *self._repetitions_of(run, branch, gate_job_id, script),
        ]
        self.annotations[gate_job_id] = list(script.annotations)

    def _repetitions_of(
        self,
        run: dict[str, object],
        branch: ExperimentBranch,
        gate_job_id: int,
        script: RunScript,
    ) -> list[dict[str, object]]:
        plan = ExperimentRunPlan.of(
            Workflow.load(self.workflows[str(run["head_sha"])])
        )
        started = self.time.now() - REPETITION_DURATION
        return [
            repetition_job(
                branch,
                os,
                repetition,
                job_id=gate_job_id + index,
                conclusion=self.failures.get(
                    (branch.arm, repetition, os),
                    script.conclusion_of(repetition),
                ),
                created_at=started,
            )
            for index, (os, repetition) in enumerate(
                (
                    (os, repetition)
                    for os in plan.os_counts
                    for repetition in plan.repetitions.repetitions
                ),
                start=1,
            )
        ]

    def re_run_on_github(self, run_id: int, *, succeeded: bool) -> None:
        """Re-run a completed run's failed jobs as GitHub's button does.

        Only the listing moves on to the next attempt: a record already
        read keeps the attempt it was read from.
        """
        run = next(run for run in self.runs if run["id"] == run_id)
        run["run_attempt"] = int(str(run["run_attempt"])) + 1
        if succeeded:
            run["conclusion"] = "success"
            for job in self.jobs.get(run_id, []):
                job["conclusion"] = "success"

    def start_run(
        self,
        branch: str,
        commit: str,
        *,
        status: str = "queued",
        conclusion: str = "success",
        created_at: datetime = NOW,
        gate_conclusion: str | None = None,
        gate_name: str | None = None,
        repetition_jobs: Sequence[dict[str, object]] = (),
    ) -> int:
        self.next_run_id += 1
        run_id = self.next_run_id
        run = experiment_run_record(
            run_id, status, created_at, branch=branch, conclusion=conclusion
        )
        run["head_sha"] = commit
        self.runs.append(run)
        gate = (
            []
            if gate_conclusion is None
            else [
                job_record(
                    "completed",
                    ["ubuntu-latest"],
                    created_at,
                    name=gate_name or "",
                    job_id=run_id * 10,
                    conclusion=gate_conclusion,
                )
            ]
        )
        if gate or repetition_jobs:
            self.jobs[run_id] = [*gate, *repetition_jobs]
        return run_id


def calibrated_ubuntu(stratum: Stratum) -> RunnerSpeedClassification:
    """The fixture calibration: `fast` and `slow` on ubuntu, else none."""
    if stratum == UBUNTU:
        return fast_and_slow()
    return UncalibratedClassification()


def _runner_os(label: str) -> tuple[OperatingSystem, int]:
    if label.startswith("macos-"):
        return OperatingSystem.MACOS, 3
    return OperatingSystem.UBUNTU, 4


class FakeRepetitionRecords:
    """Each repetition job's record, on a fast runner unless told otherwise.

    The first read of a run reserves `REQUESTS_PER_SPEED_READ` requests, as
    fetching its copy would; a later read of it reads the saved copy. A job
    the run's listing holds is recorded under its listed ID.
    """

    def __init__(
        self,
        record: ApiRequestRecord,
        listed: Mapping[int, Sequence[Mapping[str, object]]],
    ) -> None:
        self._record = record
        self._listed = listed
        self.figures: dict[tuple[Arm, int], float] = {}
        self.speeds: dict[tuple[Arm, int], RunnerSpeedReading] = {}
        self.cpus: dict[tuple[Arm, int], int] = {}
        self.failures: dict[FailurePlace, RepetitionFailure] = {}
        self.unreadable: set[int] = set()
        self.unreachable: set[int] = set()
        self.fetched: list[int] = []

    def repetition_jobs(
        self, branch: ExperimentBranch, plan: ExperimentRunPlan, run_id: int
    ) -> Mapping[RepetitionOnOs, RecordedJob]:
        if run_id in self.unreachable:
            raise RepetitionRecordsUnreachableError(run_id, "HTTP 502")
        if run_id in self.unreadable:
            raise RepetitionRecordsUnreadableError(run_id, "no saved copy")
        if run_id not in self.fetched:
            for _ in range(REQUESTS_PER_SPEED_READ):
                self._record.reserve()
            self.fetched.append(run_id)
        return {
            RepetitionOnOs(os, repetition): RecordedJob(
                self._job(branch, os, repetition, run_id), 1
            )
            for os in plan.os_counts
            for repetition in plan.repetitions.repetitions
        }

    def _listed_job_id(self, run_id: int, name: str) -> int | None:
        return next(
            (
                int(str(job["id"]))
                for job in self._listed.get(run_id, ())
                if job["name"] == name
            ),
            None,
        )

    def _job(
        self, branch: ExperimentBranch, os: str, repetition: int, run_id: int
    ) -> JobRecord:
        key = (branch.arm, repetition)
        system, cpus = _runner_os(os)
        job = calibration_doubles.repetition_job(
            repetition,
            str(branch.arm),
            all_core=self.figures.get(key, FAST_RUNNER),
            speed=self.speeds.get(key),
            labels=(os,),
            os=system,
            cpus=self.cpus.get(key, cpus),
            slug=branch.slug,
        )
        listed_id = self._listed_job_id(
            run_id, repetition_job_name(branch, os, repetition)
        )
        if listed_id is not None:
            job = job.model_copy(update={"job_id": listed_id})
        failure = self.failures.get((branch.arm, repetition, os))
        return job if failure is None else failure.recorded(job)


class RecordedProgress:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.on_report: list[Callable[[str], None]] = []

    def report(self, line: str) -> None:
        self.lines.append(line)
        for hook in self.on_report:
            hook(line)


class World:
    def __init__(self, requests: ApiRequestStore | None = None) -> None:
        self.time = FakeTime()
        self.repository = FakeRepository(self.time)
        self.github = FakeGitHub(self.time)
        self.github.workflows = self.repository.workflows_by_commit
        self.run_scripts: dict[str, RunScript] = {}
        self.default_script: RunScript | None = None
        self._requests = requests or ApiRequestMemory()
        self.record = ApiRequestRecord(self._requests, now=self.time.now)
        self.start_runs_on_push = True
        self.repository.on_push.append(self._start_run)
        self.repetition_records = FakeRepetitionRecords(
            self.record, self.github.jobs
        )
        self.classification: Callable[[Stratum], RunnerSpeedClassification] = (
            calibrated_ubuntu
        )

    def _start_run(self, attempt: AttemptCommit, commit: str) -> None:
        if self.start_runs_on_push:
            run_id = self.github.start_run(
                attempt.branch.name, commit, created_at=self.time.now()
            )
            script = self.run_scripts.get(
                attempt.branch.name, self.default_script
            )
            if script is not None:
                self.github.scripts[run_id] = copy.copy(script)

    def ports(
        self, progress: RecordedProgress | None = None
    ) -> ExperimentPorts:
        counted = CountedGh(self.record, self.github)
        return ExperimentPorts(
            revisions=self.repository,
            attempt_branches=self.repository,
            actions=GhActions(REPOSITORY, counted),
            run_tracker=RunTracker(REPOSITORY, counted),
            publish_policy=GhPublishPolicy(REPOSITORY, counted),
            experiment_caches=GhExperimentCaches(REPOSITORY, counted),
            request_record=self.record,
            progress=progress or RecordedProgress(),
            now=self.time.now,
            clock=self.time.clock(),
            repetition_records=self.repetition_records,
            speed_classification=self.classification,
        )

    def seed(
        self,
        branch: ExperimentBranch,
        workflow: str,
        *,
        pushed_at: datetime,
        tree_from: str | None = None,
        record: ExperimentRecord | None = None,
    ) -> str:
        default = "base" if branch.arm is Arm.BASELINE else "candidate"
        start = self.repository.time.moment
        self.repository.time.moment = pushed_at
        hooks, self.repository.on_push = self.repository.on_push, []
        try:
            return self.repository.land(
                AttemptCommit(
                    branch=branch,
                    base="base",
                    tree_from=tree_from or default,
                    workflow=workflow,
                    record=record
                    or ExperimentRecord(
                        base="base", baseline="base", candidate="candidate"
                    ),
                )
            )
        finally:
            self.repository.on_push = hooks
            self.repository.time.moment = start

    def request_count(self) -> int:
        return self.record.count()

    def record_requests_made(self, count: int) -> None:
        if self.request_count() + count > API_REQUEST_LIMIT:
            raise ValueError(
                f"{count} more requests would take the hour past the limit "
                f"of {API_REQUEST_LIMIT}"
            )
        requests_made.record_requests_made(
            self._requests, self.time.now(), count
        )

    def fail(
        self,
        arm: Arm,
        repetition: int,
        *,
        os: str = "ubuntu-latest",
        failure: RepetitionFailure = FLAKE_OUTSIDE_THE_MEASURED_LANE,
    ) -> RepetitionFailure:
        place = (arm, repetition, os)
        self.repetition_records.failures[place] = failure
        self.github.failures[place] = failure.conclusion
        listed = f" / {arm} / {os} / rep {repetition}"
        for jobs in self.github.jobs.values():
            for job in jobs:
                if str(job["name"]).endswith(listed):
                    job["conclusion"] = failure.conclusion
        return failure


def runs_listed_for(github: FakeGitHub) -> Mapping[str, int]:
    return {str(run["head_branch"]): int(str(run["id"])) for run in github.runs}
