import pytest

from tasks.shared.baseline_coverage.named_commits import (
    NamedCommit,
    OrdinaryChange,
    judge_named_commits,
)
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.baseline_coverage.wiring import live_history
from tasks.shared.ci_timing.baseline_inventory import Pipeline
from tasks.shared.ci_timing.record import NonQualifyingKind
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    RUNTIME_PIN_GUARD,
    TASKS,
    inventory,
    reference,
)
from tests.unit.tasks.shared.baseline_coverage.records import (
    not_qualifying,
    pipeline_run,
    scheduled_run,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    JjRepository,
    isolate,
)

PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
REFERENCE = reference(f"{TASKS}|ubuntu|tests/test_a.py::test_a")
NOT_HELD = "e" * 40


@pytest.fixture(params=[JjRepository, GitRepository], ids=["jj", "git"])
def repository(request, monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    return request.param(tmp_path / "repo")


class _RecordingHistory:
    def __init__(self, history):
        self.history = history
        self.ancestry_asked = []

    def has_commit(self, commit):
        return self.history.has_commit(commit)

    def is_ancestor(self, ancestor, descendant):
        self.ancestry_asked.append((ancestor, descendant))
        return self.history.is_ancestor(ancestor, descendant)

    def changed_paths(self, commit):
        return self.history.changed_paths(commit)


def _removed(commit, kind=OrdinaryChange.REMOVED):
    return NamedCommit(kind=kind, reference=REFERENCE, commit=commit)


def _judge(repository, baseline, named, *records, history=None):
    history = history or live_history(repository.root)
    baselined = inventory().model_copy(update={"baseline_commit": baseline})
    standings = run_standings(records, baselined, history)
    return judge_named_commits([named], standings, records, baseline, history)[
        0
    ]


def test_a_commit_after_the_baseline_reached_by_a_counted_run_is_accepted(
    repository,
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    later = repository.commit({"b.txt": "b"}, "later")

    judgement = _judge(
        repository,
        baseline,
        _removed(removal, OrdinaryChange.RENAMED),
        pipeline_run(20, PR, later),
    )

    assert judgement.accepted
    assert judgement.reason is None
    assert judgement.named.kind is OrdinaryChange.RENAMED


@pytest.mark.parametrize(
    "path", ["tasks/a.py", ".github/workflows/main.yml", "mise.toml"]
)
def test_a_commit_changing_ci_is_rejected_naming_the_paths(repository, path):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x", path: "changed"}, "ci")

    judgement = _judge(
        repository, baseline, _removed(removal), pipeline_run(20, PR, removal)
    )

    assert not judgement.accepted
    assert judgement.reason == (
        f"the named commit is a CI change: it changes {path}; record a "
        "gate change instead"
    )


@pytest.mark.parametrize("path", ["cli/mise.toml", "cli/tasks/a.rs"])
def test_a_commit_changing_paths_only_named_like_ci_is_accepted(
    repository, path
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({path: "changed"}, "not ci")

    judgement = _judge(
        repository, baseline, _removed(removal), pipeline_run(20, PR, removal)
    )

    assert judgement.accepted


def test_a_merge_is_judged_by_its_first_parent_diff(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    ci = repository.commit({"tasks/a.py": "a"}, "ci")
    repository.checkout(baseline)
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    bringing_ci = repository.merge(removal, ci)
    bringing_removal = repository.merge(ci, removal)

    rejected = _judge(
        repository,
        baseline,
        _removed(bringing_ci),
        pipeline_run(20, PR, bringing_ci),
    )
    accepted = _judge(
        repository,
        baseline,
        _removed(bringing_removal),
        pipeline_run(20, PR, bringing_removal),
    )

    assert not rejected.accepted
    assert "tasks/a.py" in rejected.reason
    assert accepted.accepted


def test_a_commit_reached_only_by_runs_that_do_not_count_is_rejected(
    repository,
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _removed(removal),
        pipeline_run(20, MAIN, baseline),
        pipeline_run(
            21,
            PR,
            removal,
            qualifying=False,
            reasons=[not_qualifying(NonQualifyingKind.RED_RESULT)],
        ),
    )

    assert not judgement.accepted
    assert judgement.reason == (
        "only runs that do not count contain the named commit: 21/1; name "
        "a later run that counts with --run"
    )


def test_a_commit_reached_only_by_a_scheduled_run_is_rejected(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _removed(removal),
        pipeline_run(20, MAIN, baseline),
        scheduled_run(21, RUNTIME_PIN_GUARD, removal),
    )

    assert not judgement.accepted
    assert judgement.reason == (
        "only runs that do not count contain the named commit: 21/1; name "
        "a later run that counts with --run"
    )


def test_a_commit_reached_by_no_run_in_the_set_is_rejected(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    repository.checkout(baseline)
    other = repository.commit({"b.txt": "b"}, "other")

    judgement = _judge(
        repository, baseline, _removed(removal), pipeline_run(20, PR, other)
    )

    assert not judgement.accepted
    assert judgement.reason == (
        "no run in the set contains the named commit; name a later run "
        "with --run"
    )


def test_the_baseline_and_its_ancestors_are_rejected(repository):
    before = repository.commit({"src/x.py": "x"}, "before")
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    later = repository.commit({"b.txt": "b"}, "later")

    for named in (before, baseline):
        judgement = _judge(
            repository, baseline, _removed(named), pipeline_run(20, PR, later)
        )

        assert not judgement.accepted
        assert judgement.reason == (
            "the baseline commit already contains the named commit; name "
            "the commit after the baseline that changed the test"
        )


def test_a_commit_the_repository_does_not_hold_is_rejected(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    later = repository.commit({"b.txt": "b"}, "later")

    judgement = _judge(
        repository, baseline, _removed(NOT_HELD), pipeline_run(20, PR, later)
    )

    assert not judgement.accepted
    assert judgement.reason == (
        "the checkout does not hold the named commit; fetch it, or name a "
        "checkout that holds it with --checkout"
    )


def test_a_run_whose_commit_is_not_held_is_never_asked_about(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    history = _RecordingHistory(live_history(repository.root))

    judgement = _judge(
        repository,
        baseline,
        _removed(removal),
        pipeline_run(20, PR, removal),
        pipeline_run(21, PR, NOT_HELD),
        history=history,
    )

    assert judgement.accepted
    assert NOT_HELD not in {
        commit for pair in history.ancestry_asked for commit in pair
    }


def test_a_run_not_held_is_never_asked_about_when_no_counted_run_reaches(
    repository,
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    history = _RecordingHistory(live_history(repository.root))

    judgement = _judge(
        repository,
        baseline,
        _removed(removal),
        pipeline_run(20, MAIN, baseline),
        pipeline_run(21, PR, NOT_HELD),
        history=history,
    )

    assert judgement.reason == (
        "no run in the set contains the named commit; name a later run "
        "with --run"
    )
    assert NOT_HELD not in {
        commit for pair in history.ancestry_asked for commit in pair
    }
