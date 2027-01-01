import dataclasses
import shutil
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy
from tasks.ci_experiment.github_repository import GitHubRepository
from tasks.ci_experiment.history import ExperimentRecord, ReRun
from tasks.ci_experiment.measured_lanes import MeasuredLanes
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    TransientRefusalError,
)
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_PATH,
    RepetitionRange,
)
from tasks.ci_experiment.vcs import (
    AttemptUnreadableError,
    JjExperimentRepository,
    JjFailedError,
    PartialPushError,
    RemoteRefusedError,
    RemoteUnreachableError,
    RevisionUnresolvableError,
)
from tests.unit.tasks.ci_experiment.jj_experiment import (
    GATE,
    SLUG,
    BookmarksOn,
    Experiment,
    run,
)
from tests.unit.tasks.ci_experiment.push_world import PIPELINE_PATH
from tests.unit.tasks.shared.build_measurement.repositories import isolate


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    isolate(monkeypatch, tmp_path)


@pytest.fixture
def experiment(tmp_path, isolated, experiment_templates):
    return experiment_templates.plain.copied_to(tmp_path)


@pytest.fixture
def topped_up(tmp_path, isolated, experiment_templates):
    return experiment_templates.topped_up.copied_to(tmp_path)


def _new_folder(parent: Path, name: str) -> Path:
    folder = parent / name
    folder.mkdir()
    return folder


def _contents(folder: Path) -> dict[Path, bytes]:
    return {
        path.relative_to(folder): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def test_a_copied_experiment_works_alone_once_its_template_is_gone(
    tmp_path, isolated
):
    template = Experiment(_new_folder(tmp_path, "template"))
    copied = template.copied_to(_new_folder(tmp_path, "copy"))
    shutil.rmtree(template.tmp_path)

    copied.repository.push_attempts([copied.attempt(Arm.CANDIDATE)])

    (attempt,) = copied.repository.history(SLUG, Arm.CANDIDATE).attempts
    assert attempt.commit == copied.remote_commit(attempt.branch)
    assert copied.jj("workspace", "root") == str(copied.root.resolve())


def test_work_in_a_copied_experiment_does_not_reach_its_template(
    experiment, experiment_templates
):
    built = experiment_templates.plain
    before = _contents(built.tmp_path)
    experiment.jj("describe", "-r", experiment.candidate, "-m", "amended")

    experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])

    assert experiment.remote_branches() == [
        "ci-experiment/aa-check/baseline/1",
        "main",
    ]
    assert _contents(built.tmp_path) == before


def test_each_attempt_sits_on_the_base_with_its_arms_tree_and_workflow(
    experiment,
):
    experiment.repository.push_attempts(
        [experiment.attempt(Arm.BASELINE), experiment.attempt(Arm.CANDIDATE)]
    )

    for arm, code in ((Arm.BASELINE, "original"), (Arm.CANDIDATE, "changed")):
        commit = experiment.remote_commit(ExperimentBranch(SLUG, arm, 1))
        parent = run(["git", "rev-parse", f"{commit}^"], experiment.origin)
        files = run(
            ["git", "ls-tree", "-r", "--name-only", commit], experiment.origin
        ).splitlines()
        shown = run(
            ["git", "show", f"{commit}:src/code.txt"], experiment.origin
        )
        assert parent == experiment.base
        assert sorted(files) == sorted(
            [PIPELINE_PATH, GATE, "src/code.txt", EXPERIMENT_WORKFLOW_PATH]
        )
        assert shown == code


def test_pushing_leaves_the_callers_working_copy_unchanged(experiment):
    before = experiment.jj("log", "--no-graph", "-r", "@", "-T", "change_id")

    experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])

    assert (experiment.root / "uncommitted.txt").read_text() == "in progress\n"
    assert not (experiment.root / EXPERIMENT_WORKFLOW_PATH).exists()
    after = experiment.jj("log", "--no-graph", "-r", "@", "-T", "change_id")
    assert after == before


def _workspaces(experiment: Experiment) -> list[str]:
    return experiment.jj("workspace", "list", "-T", 'name ++ "\\n"').split()


def test_the_temporary_workspace_is_forgotten_and_removed(experiment):
    experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])

    assert _workspaces(experiment) == ["default"]
    assert list(experiment.scratch.iterdir()) == []


def test_a_jj_failure_partway_still_forgets_and_removes_the_workspace(
    experiment,
):
    with pytest.raises(RevisionUnresolvableError):
        experiment.repository.push_attempts(
            [experiment.attempt(Arm.BASELINE, tree_from="no-such-revision")]
        )

    assert _workspaces(experiment) == ["default"]
    assert list(experiment.scratch.iterdir()) == []
    assert experiment.remote_branches() == ["main"]


def test_a_leftover_workspace_of_the_attempts_name_is_replaced(experiment):
    leftover = experiment.tmp_path / "leftover"
    name = "ci-experiment-aa-check-baseline-1"
    experiment.jj("workspace", "add", "--name", name, str(leftover))

    experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])

    assert _workspaces(experiment) == ["default"]
    assert experiment.remote_branches() == [
        "ci-experiment/aa-check/baseline/1",
        "main",
    ]


def _reject_candidate_refs(origin: Path) -> None:
    hook = origin / "hooks/update"
    hook.write_text(
        '#!/bin/sh\ncase "$1" in *candidate*) exit 1;; esac\nexit 0\n'
    )
    hook.chmod(0o755)


def test_a_push_the_remote_takes_only_in_part_names_the_branches_pushed(
    experiment,
):
    _reject_candidate_refs(experiment.origin)

    with pytest.raises(PartialPushError) as partial:
        experiment.repository.push_attempts(
            [
                experiment.attempt(Arm.BASELINE),
                experiment.attempt(Arm.CANDIDATE),
            ]
        )

    assert partial.value.pushed == (ExperimentBranch(SLUG, Arm.BASELINE, 1),)
    history = experiment.repository.history(SLUG, Arm.BASELINE)
    assert [attempt.branch.attempt for attempt in history.attempts] == [1]
    assert experiment.repository.history(SLUG, Arm.CANDIDATE).attempts == ()


def test_a_branch_the_remote_refused_can_be_pushed_again(experiment):
    _reject_candidate_refs(experiment.origin)
    with pytest.raises(PartialPushError):
        experiment.repository.push_attempts(
            [
                experiment.attempt(Arm.BASELINE),
                experiment.attempt(Arm.CANDIDATE),
            ]
        )
    (experiment.origin / "hooks/update").unlink()

    experiment.repository.push_attempts([experiment.attempt(Arm.CANDIDATE)])

    assert "ci-experiment/aa-check/candidate/1" in experiment.remote_branches()


def _reject_every_ref(origin: Path) -> None:
    hook = origin / "hooks/update"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)


def test_an_origin_refusing_every_branch_needs_a_change(experiment):
    _reject_every_ref(experiment.origin)

    with pytest.raises(RemoteRefusedError) as refused:
        experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])

    assert isinstance(refused.value, ChangeRequiredError)
    assert "could not reach" not in str(refused.value)
    assert experiment.remote_branches() == ["main"]
    (experiment.origin / "hooks/update").unlink()
    experiment.repository.push_attempts([experiment.attempt(Arm.BASELINE)])
    assert "ci-experiment/aa-check/baseline/1" in experiment.remote_branches()


def test_an_unreachable_origin_clears_by_waiting(experiment):
    experiment.jj(
        "git", "remote", "set-url", "origin", "https://127.0.0.1:1/x.git"
    )

    with pytest.raises(RemoteUnreachableError) as unreachable:
        experiment.repository.history(SLUG, Arm.BASELINE)

    assert isinstance(unreachable.value, TransientRefusalError)
    assert "could not reach origin" in str(unreachable.value)


def test_a_remote_command_that_hangs_is_refused_once_its_time_is_up(
    experiment, monkeypatch
):
    experiment.jj(
        "git", "remote", "set-url", "origin", "ssh://git@example.test/x.git"
    )
    monkeypatch.setenv("GIT_SSH_COMMAND", "sleep 5 #")
    impatient = JjExperimentRepository(
        experiment.root,
        scratch=experiment.scratch,
        remote_timeout=timedelta(milliseconds=500),
    )

    with pytest.raises(RemoteUnreachableError) as unreachable:
        impatient.history(SLUG, Arm.BASELINE)

    assert "no answer within" in str(unreachable.value)


def test_a_missing_jj_needs_a_change_naming_it(experiment, monkeypatch):
    monkeypatch.setenv("PATH", str(experiment.scratch))

    with pytest.raises(JjFailedError) as failed:
        experiment.repository.origin()

    assert "install jj" in str(failed.value)


def test_history_reads_a_saving_attempt_as_saving(experiment):
    restoring = experiment.attempt(Arm.CANDIDATE)
    saving_step = (
        "      - uses: Swatinem/rust-cache@" + "0" * 40 + "\n"
        "        with:\n"
        "          prefix-key: ci-experiment-aa-check-candidate-v0-rust\n"
    )
    experiment.repository.push_attempts(
        [
            dataclasses.replace(
                restoring, workflow=restoring.workflow + saving_step
            )
        ]
    )

    (attempt,) = experiment.repository.history(SLUG, Arm.CANDIDATE).attempts

    assert attempt.cache_policy is CachePolicy.SAVE_UNDER_PREFIX


def test_history_reads_pushed_attempts_with_their_plans_and_records(
    experiment,
):
    before = datetime.now(tz=UTC) - timedelta(seconds=1)
    experiment.repository.push_attempts([experiment.attempt(Arm.CANDIDATE)])
    first = experiment.remote_commit(ExperimentBranch(SLUG, Arm.CANDIDATE, 1))
    experiment.repository.push_attempts(
        [
            experiment.attempt(
                Arm.CANDIDATE, attempt=2, reps=(6, 7), tree_from=first
            )
        ]
    )

    history = experiment.repository.history(SLUG, Arm.CANDIDATE)

    assert [attempt.branch.attempt for attempt in history.attempts] == [1, 2]
    second = history.attempts[1]
    assert second.plan.repetitions == RepetitionRange(6, 7)
    assert second.plan.job_id == "check-cli"
    assert dict(second.plan.os_counts) == {"ubuntu-latest": 2}
    assert second.plan.timeout_minutes == 30
    assert second.cache_policy is CachePolicy.RESTORE_ONLY
    assert second.record == experiment.record
    assert second.commit == experiment.remote_commit(second.branch)
    assert second.pushed_at >= before
    assert experiment.repository.file_at(second.commit, "src/code.txt") == (
        "changed\n"
    )
    assert experiment.repository.history(SLUG, Arm.BASELINE).attempts == ()


def test_an_attempt_reads_back_the_measured_lanes_it_was_pushed_with(
    experiment,
):
    lanes = MeasuredLanes.of(
        ["test:integration:release-guard", "test:integration:entrypoint"]
    )
    record = dataclasses.replace(experiment.record, measured_lanes=lanes)
    experiment.repository.push_attempts(
        [dataclasses.replace(experiment.attempt(Arm.BASELINE), record=record)]
    )

    (attempt,) = experiment.repository.history(SLUG, Arm.BASELINE).attempts

    assert attempt.record.measured_lanes == lanes


def test_an_attempt_reads_back_the_re_runs_it_marks(experiment):
    record = dataclasses.replace(experiment.record, re_runs=(ReRun(2, 9, 70),))
    experiment.repository.push_attempts(
        [dataclasses.replace(experiment.attempt(Arm.BASELINE), record=record)]
    )

    (attempt,) = experiment.repository.history(SLUG, Arm.BASELINE).attempts

    assert attempt.record.re_runs == (ReRun(2, 9, 70),)


def test_a_re_run_naming_a_repetition_outside_its_attempt_is_unreadable(
    experiment,
):
    record = dataclasses.replace(experiment.record, re_runs=(ReRun(6, 3, 70),))
    experiment.repository.push_attempts(
        [dataclasses.replace(experiment.attempt(Arm.BASELINE), record=record)]
    )

    with pytest.raises(AttemptUnreadableError) as refused:
        experiment.repository.history(SLUG, Arm.BASELINE)

    assert "rep 6 re-runs rep 3 of run 70" in str(refused.value)


def _attempts_read_keeping(
    experiment: Experiment, built: Mapping[str, BookmarksOn]
) -> list[int]:
    assert {commit: experiment.bookmarks_on(commit) for commit in built} == (
        built
    )
    attempts = [
        attempt.branch.attempt
        for attempt in experiment.repository.history(
            SLUG, Arm.CANDIDATE
        ).attempts
    ]
    assert {commit: experiment.bookmarks_on(commit) for commit in built} == (
        built
    )
    return attempts


def test_an_attempt_also_named_on_git_is_read_once(topped_up):
    experiment, top_up = topped_up.experiment, topped_up.top_up
    attempt_two = experiment.branch(Arm.CANDIDATE, 2)
    experiment.leave_on_git(top_up, attempt_two)

    attempts = _attempts_read_keeping(
        experiment,
        {top_up: BookmarksOn.only_remote(attempt_two, "git", "origin")},
    )

    assert attempts == [1, 2]


def test_an_attempt_named_on_every_remote_is_read_once(topped_up):
    experiment, top_up = topped_up.experiment, topped_up.top_up
    attempt_two = experiment.branch(Arm.CANDIDATE, 2)
    experiment.add_remote("third")
    experiment.push_to(top_up, attempt_two, remote="third")
    experiment.leave_on_git(top_up, attempt_two)

    attempts = _attempts_read_keeping(
        experiment,
        {
            top_up: BookmarksOn.only_remote(
                attempt_two, "git", "origin", "third"
            )
        },
    )

    assert attempts == [1, 2]


def test_another_attempts_name_on_git_adds_no_attempt(topped_up):
    experiment, top_up = topped_up.experiment, topped_up.top_up
    attempt_two = experiment.branch(Arm.CANDIDATE, 2)
    attempt_three = experiment.branch(Arm.CANDIDATE, 3)
    experiment.leave_on_git(top_up, attempt_three)

    attempts = _attempts_read_keeping(
        experiment,
        {
            top_up: BookmarksOn.only_remote(attempt_two, "origin")
            | BookmarksOn.only_remote(attempt_three, "git")
        },
    )

    assert attempts == [1, 2]


def test_attempts_off_origin_are_not_in_the_history(topped_up):
    experiment = topped_up.experiment
    attempt_three = experiment.branch(Arm.CANDIDATE, 3)
    attempt_four = experiment.branch(Arm.CANDIDATE, 4)
    on_git_only = experiment.local.commit({"three.txt": "3\n"}, "three")
    on_third_only = experiment.local.commit({"four.txt": "4\n"}, "four")
    experiment.add_remote("third")
    experiment.push_to(on_third_only, attempt_four, remote="third")
    experiment.leave_on_git(on_git_only, attempt_three)

    attempts = _attempts_read_keeping(
        experiment,
        {
            on_git_only: BookmarksOn.only_remote(attempt_three, "git"),
            on_third_only: BookmarksOn.only_remote(attempt_four, "third"),
        },
    )

    assert attempts == [1, 2]


def test_history_sees_attempts_another_clone_pushed(experiment):
    clone = experiment.tmp_path / "clone"
    run(
        ["jj", "git", "clone", "--no-colocate", str(experiment.origin), "c"],
        experiment.tmp_path,
    )
    (experiment.tmp_path / "c").rename(clone)
    JjExperimentRepository(clone, scratch=experiment.scratch).push_attempts(
        [experiment.attempt(Arm.BASELINE)]
    )

    history = experiment.repository.history(SLUG, Arm.BASELINE)

    assert [attempt.branch.name for attempt in history.attempts] == [
        "ci-experiment/aa-check/baseline/1"
    ]


def test_the_local_history_reads_only_what_was_fetched_before(experiment):
    clone = experiment.tmp_path / "clone"
    run(
        ["jj", "git", "clone", "--no-colocate", str(experiment.origin), "c"],
        experiment.tmp_path,
    )
    (experiment.tmp_path / "c").rename(clone)
    JjExperimentRepository(clone, scratch=experiment.scratch).push_attempts(
        [experiment.attempt(Arm.BASELINE)]
    )

    unfetched = experiment.repository.local_history(SLUG, Arm.BASELINE)
    experiment.repository.history(SLUG, Arm.BASELINE)
    fetched = experiment.repository.local_history(SLUG, Arm.BASELINE)

    assert unfetched.attempts == ()
    assert [attempt.branch.name for attempt in fetched.attempts] == [
        "ci-experiment/aa-check/baseline/1"
    ]


def test_amending_the_candidate_leaves_pushed_attempts_where_they_are(
    experiment,
):
    experiment.repository.push_attempts([experiment.attempt(Arm.CANDIDATE)])
    branch = ExperimentBranch(SLUG, Arm.CANDIDATE, 1)
    pushed = experiment.remote_commit(branch)

    experiment.jj("describe", "-r", experiment.candidate, "-m", "amended")

    assert experiment.remote_commit(branch) == pushed
    (attempt,) = experiment.repository.history(SLUG, Arm.CANDIDATE).attempts
    assert attempt.commit == pushed


def test_the_revisions_are_read_at_the_revision_named(experiment):
    repository = experiment.repository
    (experiment.root / GATE).write_text("gate = 'working copy'\n")

    assert repository.resolve("main@origin") == experiment.base
    assert repository.file_at(experiment.base, "src/code.txt") == "original\n"
    assert repository.file_at(experiment.base, "missing.txt") is None
    assert repository.workflows_at(experiment.base) == {
        "main.yml": "jobs: {}\n"
    }
    assert repository.harness_at(experiment.base) == {"gate.py": "gate = 1\n"}
    assert repository.is_on_main(experiment.base)
    assert not repository.is_on_main(experiment.candidate)
    assert repository.descends_from(experiment.candidate, experiment.base)
    assert repository.descends_from(experiment.base, experiment.base)
    assert not repository.descends_from(experiment.base, experiment.candidate)
    assert repository.paths_changed(experiment.base, experiment.candidate) == [
        "src/code.txt"
    ]


def test_an_unresolvable_revision_is_refused_naming_it(experiment):
    with pytest.raises(RevisionUnresolvableError) as refused:
        experiment.repository.resolve("no-such-revision")

    assert "no-such-revision" in str(refused.value)


def test_every_workspace_of_a_repository_resolves_the_same_origin(
    experiment,
):
    experiment.jj(
        "git",
        "remote",
        "set-url",
        "origin",
        "git@github.com:atomicinnovation/accelerator.git",
    )
    second = experiment.tmp_path / "second"
    experiment.jj("workspace", "add", "--name", "second", str(second))

    origins = {
        JjExperimentRepository(root, scratch=experiment.scratch).origin()
        for root in (experiment.root, second)
    }

    assert origins == {GitHubRepository("atomicinnovation", "accelerator")}


def test_the_record_round_trips_through_a_description():
    record = ExperimentRecord(base="a" * 40, baseline="a" * 40, candidate="b")

    description = record.describing("CI experiment aa / baseline / attempt 1")

    assert ExperimentRecord.from_description(description) == record
    assert ExperimentRecord.from_description("no trailers") is None
