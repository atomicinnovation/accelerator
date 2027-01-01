import shutil

import pytest

from tasks.shared.baseline_coverage.named_commits import (
    FromRecord,
    NamedCommit,
    NamedCommitRule,
    NamedCommitVerdict,
    OrdinaryChange,
    judge_named_commits,
)
from tasks.shared.baseline_coverage.runs import run_standings
from tasks.shared.baseline_coverage.test_layouts import repository_test_layouts
from tasks.shared.baseline_coverage.wiring import live_history
from tasks.shared.ci_timing.baseline_inventory import Pipeline, escaped_field
from tasks.shared.ci_timing.record import NonQualifyingKind
from tests.unit.tasks.shared.baseline_coverage.histories import (
    BEFORE_BASELINE,
    LATER,
    FakeHistory,
    baseline_history,
    workspace_files,
)
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    BASELINE_COMMIT,
    RUNTIME_PIN_GUARD,
    TASKS,
    inventory,
    playwright_identity,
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
from tests.unit.tasks.shared.build_measurement.repository_templates import (
    RepositoryTemplates,
    TemplatedRepository,
)

NOT_APPLIED = NamedCommitVerdict.NOT_APPLIED
ACCEPTED = NamedCommitVerdict.ACCEPTED
REJECTED = NamedCommitVerdict.REJECTED
PR = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
REFERENCE = reference(f"{TASKS}|ubuntu|tests/test_a.py::test_a")
NOT_HELD = "e" * 40


@pytest.fixture(scope="module")
def templates(new_folder):
    return RepositoryTemplates(new_folder)


@pytest.fixture(params=[JjRepository, GitRepository], ids=["jj", "git"])
def repository(request, monkeypatch, tmp_path, templates):
    isolate(monkeypatch, tmp_path)
    return TemplatedRepository(tmp_path / "repo", request.param, templates)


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


def _recorded(commit, reference=REFERENCE, kind=OrdinaryChange.REMOVED):
    return NamedCommit(
        kind=kind,
        reference=reference,
        commit=commit,
        origin=FromRecord("a1b2c3d4e5f6: remove a test"),
    )


def _playwright_reference(lane, *fields):
    identity = escaped_field(playwright_identity(*fields))
    return reference(f"{lane}|ubuntu|{identity}")


def _judge(
    repository, baseline, named, *records, history=None, test_layouts=None
):
    history = history or live_history(repository.root)
    baselined = inventory().model_copy(update={"baseline_commit": baseline})
    standings = run_standings(records, baselined, history)
    return judge_named_commits(
        [named],
        standings,
        records,
        baseline,
        history,
        test_layouts or repository_test_layouts(history),
    )[0]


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

    assert judgement.verdict is ACCEPTED
    assert judgement.broken is None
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

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.NO_CI_CHANGE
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

    assert judgement.verdict is ACCEPTED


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

    assert rejected.verdict is REJECTED
    assert "tasks/a.py" in rejected.reason
    assert accepted.verdict is ACCEPTED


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

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.REACHED_BY_A_COUNTED_RUN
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

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.REACHED_BY_A_COUNTED_RUN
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

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.REACHED_BY_A_COUNTED_RUN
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

        assert judgement.verdict is REJECTED
        assert judgement.broken.rule is NamedCommitRule.AFTER_THE_BASELINE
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

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.HELD_BEYOND_THE_COUNTED_RUNS
    assert judgement.reason == (
        "the checkout does not hold the named commit; fetch it, or name a "
        "checkout that holds it with --checkout"
    )


def test_a_checkout_lacking_a_counted_head_breaks_the_holding_rule():
    standings = run_standings(
        [pipeline_run(20, PR, LATER)], inventory(), baseline_history()
    )
    checkout_without_the_head = FakeHistory(
        parents={BEFORE_BASELINE: (), BASELINE_COMMIT: (BEFORE_BASELINE,)}
    )

    (judgement,) = judge_named_commits(
        [_removed(NOT_HELD)],
        standings,
        [pipeline_run(20, PR, LATER)],
        BASELINE_COMMIT,
        checkout_without_the_head,
        repository_test_layouts(checkout_without_the_head),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.HELD_BY_THE_CHECKOUT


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

    assert judgement.verdict is ACCEPTED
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


def test_a_record_at_an_ordinary_commit_changing_its_test_file_is_accepted(
    repository,
):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    removal = repository.commit({"tests/test_a.py": "b"}, "remove a test")

    judgement = _judge(
        repository, baseline, _recorded(removal), pipeline_run(20, PR, removal)
    )

    assert judgement.verdict is ACCEPTED


def test_a_record_at_a_commit_not_changing_its_test_file_is_rejected(
    repository,
):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "change something else")

    judgement = _judge(
        repository, baseline, _recorded(removal), pipeline_run(20, PR, removal)
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        "the recorded commit does not change tests/test_a.py, the "
        "reference's test file; record the commit that removed or renamed "
        "the test"
    )


def test_a_record_at_a_ci_change_is_rejected_naming_the_ci_paths(repository):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    removal = repository.commit(
        {"tests/test_a.py": "b", "tasks/a.py": "a"}, "ci"
    )

    judgement = _judge(
        repository, baseline, _recorded(removal), pipeline_run(20, PR, removal)
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.NO_CI_CHANGE
    assert "tasks/a.py" in judgement.reason


def test_a_record_the_baseline_contains_is_rejected(repository):
    removal = repository.commit({"tests/test_a.py": "a"}, "remove a test")
    baseline = repository.commit({"a.txt": "a"}, "baseline")

    judgement = _judge(
        repository, baseline, _recorded(removal), pipeline_run(20, PR, baseline)
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.AFTER_THE_BASELINE


def test_a_commit_moving_the_test_file_changes_it(repository):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    move = repository.move("tests/test_a.py", "tests/moved/test_a.py", "move")

    judgement = _judge(
        repository, baseline, _recorded(move), pipeline_run(20, PR, move)
    )

    assert judgement.verdict is ACCEPTED


@pytest.mark.parametrize(
    ("recorded", "changed", "verdict"),
    [
        pytest.param(
            f"{TASKS}|ubuntu|tests/unit/test_a.py::test_a[x]",
            "tests/unit/test_a.py",
            NamedCommitVerdict.ACCEPTED,
            id="a pytest identity",
        ),
        pytest.param(
            "test:unit:frontend|ubuntu|src/a.test.ts%20>%20a%20suite%20>%20a%20test",
            "cli/visualiser/frontend/src/a.test.ts",
            NamedCommitVerdict.ACCEPTED,
            id="a vitest identity under the frontend root",
        ),
        pytest.param(
            "test:unit:frontend|ubuntu|src/a.test.ts%20>%20a%20suite%20>%20a%20test",
            "src/a.test.ts",
            NamedCommitVerdict.REJECTED,
            id="a vitest file at the repository root",
        ),
        pytest.param(
            f"{TASKS}|ubuntu|tests/unit/test_a.py::test_a",
            "tests/other/test_a.py",
            NamedCommitVerdict.REJECTED,
            id="a same-named file in another directory",
        ),
        pytest.param(
            f"{TASKS}|ubuntu|tests/unit/test_a.py::test_a[a::b%20>%20c]",
            "tests/unit/test_a.py",
            NamedCommitVerdict.ACCEPTED,
            id="a parametrisation holding both separators",
        ),
        pytest.param(
            "test:unit:frontend|ubuntu|src/a.test.ts%20>%20it::works%20>%20b",
            "cli/visualiser/frontend/src/a.test.ts",
            NamedCommitVerdict.ACCEPTED,
            id="a vitest title holding both separators",
        ),
    ],
)
def test_the_test_file_is_the_identitys_file_part_under_its_leafs_root(
    repository, recorded, changed, verdict
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({changed: "changed"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal, reference(recorded)),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is verdict


def test_a_record_the_checkout_does_not_hold_is_not_applied(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    later = repository.commit({"b.txt": "b"}, "later")

    judgement = _judge(
        repository, baseline, _recorded(NOT_HELD), pipeline_run(20, PR, later)
    )

    assert judgement.verdict is NOT_APPLIED
    assert judgement.broken.rule is NamedCommitRule.HELD_BEYOND_THE_COUNTED_RUNS
    assert judgement.reason == "no counted run contains the recorded commit yet"


def test_a_record_held_by_neither_the_checkout_nor_a_counted_head_is_rejected():
    standings = run_standings(
        [pipeline_run(20, PR, LATER)], inventory(), baseline_history()
    )
    checkout_without_the_head = FakeHistory(
        parents={BEFORE_BASELINE: (), BASELINE_COMMIT: (BEFORE_BASELINE,)}
    )

    (judgement,) = judge_named_commits(
        [_recorded(NOT_HELD)],
        standings,
        [pipeline_run(20, PR, LATER)],
        BASELINE_COMMIT,
        checkout_without_the_head,
        repository_test_layouts(checkout_without_the_head),
    )

    assert judgement.verdict is REJECTED
    assert judgement.reason.startswith("the checkout does not hold")


def _reached_by_no_run(repository, baseline, removal):
    repository.checkout(baseline)
    other = repository.commit({"b.txt": "b"}, "other")
    return [pipeline_run(20, PR, other)]


def _reached_only_by_runs_not_counted(repository, baseline, removal):
    return [
        pipeline_run(20, MAIN, baseline),
        pipeline_run(
            21,
            PR,
            removal,
            qualifying=False,
            reasons=[not_qualifying(NonQualifyingKind.RED_RESULT)],
        ),
    ]


@pytest.mark.parametrize(
    "runs",
    [_reached_by_no_run, _reached_only_by_runs_not_counted],
    ids=["no run in the set", "only runs that do not count"],
)
def test_a_record_no_counted_run_contains_is_not_applied(repository, runs):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    removal = repository.commit({"tests/test_a.py": "b"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal),
        *runs(repository, baseline, removal),
    )

    assert judgement.verdict is NOT_APPLIED
    assert judgement.broken.rule is NamedCommitRule.REACHED_BY_A_COUNTED_RUN
    assert judgement.reason == "no counted run contains the recorded commit yet"


@pytest.mark.parametrize(
    "lane", ["test:unit:design-automation", "test:unit:no-such-lane"]
)
def test_a_record_in_a_lane_with_no_known_layout_is_rejected_saying_so(
    repository, lane
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal, reference(f"{lane}|ubuntu|a%20test")),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        f"{lane} has an unknown test layout, so no commit can be shown to "
        "change the reference's test file; give the lane a test layout "
        "before recording its references"
    )


def test_a_record_whose_identity_does_not_fit_its_lanes_layout_is_rejected(
    repository,
):
    baseline = repository.commit({"tests/test_a.py": "a"}, "baseline")
    removal = repository.commit({"tests/test_a.py": "b"}, "remove a test")

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal, reference(f"{TASKS}|ubuntu|tests/test_a.py")),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        "the reference's identity does not fit the pytest layout of "
        f"{TASKS}: it holds no '::'; correct the record"
    )


def test_an_argument_in_a_lane_with_no_known_layout_is_still_accepted(
    repository,
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit({"src/x.py": "x"}, "remove a test")
    argument = NamedCommit(
        kind=OrdinaryChange.REMOVED,
        reference=reference("test:unit:design-automation|ubuntu|a%20test"),
        commit=removal,
    )

    judgement = _judge(
        repository, baseline, argument, pipeline_run(20, PR, removal)
    )

    assert judgement.verdict is ACCEPTED


@pytest.mark.parametrize("kind", OrdinaryChange)
@pytest.mark.parametrize(
    ("lane", "spec"),
    [
        ("test:e2e:visualiser", "e2e/cross-refs.spec.ts"),
        (
            "test:e2e:visualiser:docker",
            "tests/visual-regression/tokens.spec.ts",
        ),
    ],
)
def test_a_playwright_record_is_held_to_its_spec_under_the_frontend(
    repository, lane, spec, kind
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    at_the_root = repository.commit({spec: "a"}, "change a namesake")
    under_the_frontend = repository.commit(
        {f"cli/visualiser/frontend/{spec}": "a"}, "change the spec"
    )
    recorded = _playwright_reference(lane, "[chromium]", spec, "a", "b")
    run = pipeline_run(20, PR, under_the_frontend)

    accepted = _judge(
        repository, baseline, _recorded(under_the_frontend, recorded, kind), run
    )
    rejected = _judge(
        repository, baseline, _recorded(at_the_root, recorded, kind), run
    )

    assert accepted.verdict is ACCEPTED
    assert rejected.verdict is REJECTED
    assert rejected.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert rejected.reason == (
        f"the recorded commit does not change cli/visualiser/frontend/{spec}, "
        "the reference's test file; record the commit that removed or renamed "
        "the test"
    )


def test_a_rename_changing_only_the_replacements_spec_is_rejected(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    rename = repository.commit(
        {"cli/visualiser/frontend/e2e/navigation.spec.ts": "a"}, "rename a test"
    )

    judgement = _judge(
        repository,
        baseline,
        _recorded(
            rename,
            _playwright_reference(
                "test:e2e:visualiser",
                "[chromium]",
                "e2e/cross-refs.spec.ts",
                "a",
            ),
            OrdinaryChange.RENAMED,
        ),
        pipeline_run(20, PR, rename),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert (
        "does not change cli/visualiser/frontend/e2e/cross-refs.spec.ts,"
        in judgement.reason
    )


def test_a_playwright_record_with_no_title_is_rejected(repository):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit(
        {"cli/visualiser/frontend/e2e/a.spec.ts": "a"}, "remove a test"
    )

    judgement = _judge(
        repository,
        baseline,
        _recorded(
            removal,
            _playwright_reference(
                "test:e2e:visualiser",
                "[chromium]",
                "e2e/a.spec.ts",
            ),
        ),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        "the reference's identity does not fit the Playwright layout of "
        "test:e2e:visualiser: it names no project, spec and title; correct "
        "the record"
    )


NEXTEST_LANE = "test:unit:cli"
WORKSPACE = workspace_files(
    {
        "accelerator": "launcher",
        "accelerator-work": "work-cli",
        "accelerator-corpus": "corpus-cli",
    }
)
LAUNCHER = "cli/launcher/src"
WORK = "cli/work-cli"
LIBRARY_TEST = "accelerator config_command::core::context::tests::t"
BINARY_TEST = "accelerator-work::bin/accelerator-work sync::t"
INTEGRATION_TEST = "accelerator-work::cli_show t"


def _nextest_reference(identity):
    return reference(f"{NEXTEST_LANE}|ubuntu|{escaped_field(identity)}")


def _judge_change(repository, identity, held, changed):
    baseline = repository.commit(
        {**WORKSPACE, **dict.fromkeys(held, "fn t() {}")}, "baseline"
    )
    removal = repository.commit(
        dict.fromkeys(changed, "after"), "remove a test"
    )
    return _judge(
        repository,
        baseline,
        _recorded(removal, _nextest_reference(identity)),
        pipeline_run(20, PR, removal),
    )


@pytest.mark.parametrize(
    ("identity", "held"),
    [
        (LIBRARY_TEST, [f"{LAUNCHER}/lib.rs"]),
        (
            LIBRARY_TEST,
            [f"{LAUNCHER}/lib.rs", f"{LAUNCHER}/config_command/core/mod.rs"],
        ),
        (
            LIBRARY_TEST,
            [
                f"{LAUNCHER}/lib.rs",
                f"{LAUNCHER}/config_command/core/mod.rs",
                f"{LAUNCHER}/config_command/core/context.rs",
            ],
        ),
        (BINARY_TEST, [f"{WORK}/src/lib.rs", f"{WORK}/src/main.rs"]),
        (BINARY_TEST, [f"{WORK}/src/main.rs", f"{WORK}/src/sync.rs"]),
        (INTEGRATION_TEST, [f"{WORK}/tests/cli_show.rs"]),
    ],
    ids=[
        "a library's root",
        "an intermediate module",
        "the innermost module",
        "a binary's root",
        "a binary's module",
        "an integration test",
    ],
)
def test_a_nextest_record_whose_commit_changes_the_tests_file_is_accepted(
    repository, identity, held
):
    judgement = _judge_change(repository, identity, held, [held[-1]])

    assert judgement.verdict is ACCEPTED, judgement.reason


@pytest.mark.parametrize(
    ("identity", "held", "changed"),
    [
        (
            LIBRARY_TEST,
            f"{LAUNCHER}/config_command/core/context.rs",
            f"{LAUNCHER}/config_command/core/get.rs",
        ),
        (
            LIBRARY_TEST,
            f"{LAUNCHER}/config_command/core/context.rs",
            f"{LAUNCHER}/config_command/core/mod.rs",
        ),
        (BINARY_TEST, f"{WORK}/src/main.rs", f"{WORK}/src/lib.rs"),
        (BINARY_TEST, f"{WORK}/src/sync.rs", f"{WORK}/src/lib.rs"),
        (
            INTEGRATION_TEST,
            f"{WORK}/tests/cli_show.rs",
            f"{WORK}/tests/cli_list.rs",
        ),
    ],
    ids=[
        "a sibling of a library's module",
        "an ancestor of a library's module",
        "the library beside a binary's root",
        "the library beside a binary's module",
        "another integration test",
    ],
)
def test_a_nextest_record_whose_commit_changes_another_file_is_rejected(
    repository, identity, held, changed
):
    judgement = _judge_change(repository, identity, [held, changed], [changed])

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        f"the recorded commit does not change {held}, the reference's test "
        "file; record the commit that removed or renamed the test"
    )


def test_a_nextest_record_after_its_tests_file_was_deleted_is_rejected(
    repository,
):
    root, module = f"{LAUNCHER}/lib.rs", f"{LAUNCHER}/foo.rs"
    baseline = repository.commit(
        {**WORKSPACE, root: "mod foo;", module: "fn t() {}"}, "baseline"
    )
    (repository.root / module).unlink()
    repository.commit({root: ""}, "remove a test's module")
    later = repository.commit({root: "mod other;"}, "change the root")

    judgement = _judge(
        repository,
        baseline,
        _recorded(later, _nextest_reference("accelerator foo::tests::t")),
        pipeline_run(20, PR, later),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE


def test_a_nextest_record_at_a_commit_deleting_the_whole_crate_is_accepted(
    repository,
):
    baseline = repository.commit(
        {**WORKSPACE, f"{LAUNCHER}/lib.rs": "fn t() {}"}, "baseline"
    )
    shutil.rmtree(repository.root / "cli/launcher")
    removal = repository.commit(
        workspace_files({"accelerator-work": "work-cli"}), "drop the launcher"
    )

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal, _nextest_reference(LIBRARY_TEST)),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is ACCEPTED, judgement.reason


@pytest.mark.parametrize(
    ("identity", "unfit"),
    [
        ("a_test_with_no_binary", "it names no binary and test"),
        (
            "no-such-crate a::b",
            "no-such-crate names no crate of the parent tree's cli/ workspace, "
            "so the recorded commit may be later than the one that renamed or "
            "removed the crate",
        ),
    ],
)
def test_a_nextest_record_whose_identity_does_not_fit_is_rejected(
    repository, identity, unfit
):
    source = f"{LAUNCHER}/lib.rs"

    judgement = _judge_change(repository, identity, [source], [source])

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        "the reference's identity does not fit the nextest layout of "
        f"{NEXTEST_LANE}: {unfit}; correct the record"
    )


def test_a_nextest_record_whose_parents_workspace_is_unreadable_is_rejected(
    repository,
):
    baseline = repository.commit({"a.txt": "a"}, "baseline")
    removal = repository.commit(
        {**WORKSPACE, f"{LAUNCHER}/lib.rs": "a"}, "add the workspace"
    )

    judgement = _judge(
        repository,
        baseline,
        _recorded(removal, _nextest_reference(LIBRARY_TEST)),
        pipeline_run(20, PR, removal),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        f"the nextest layout of {NEXTEST_LANE} cannot locate the "
        "reference's test file in the tree of the recorded commit's parent: "
        "the parent tree holds no cli/Cargo.toml; record the commit that "
        "removed or renamed the test, whose parent still holds the test"
    )


def test_a_libtest_record_whose_test_file_cannot_be_located_is_rejected(
    repository,
):
    lane, root = "test:unit:visualiser", "cli/visualiser/server/src/lib.rs"
    baseline = repository.commit({root: "a"}, "baseline")
    later = repository.commit({root: "b"}, "change the root")

    judgement = _judge(
        repository,
        baseline,
        _recorded(later, reference(f"{lane}|ubuntu|src/lib.rs%20t")),
        pipeline_run(20, PR, later),
    )

    assert judgement.verdict is REJECTED
    assert judgement.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert judgement.reason == (
        f"the libtest layout of {lane} cannot locate the reference's test "
        f"file in the tree of the recorded commit's parent: {root}, the "
        "deepest of the test's files that the parent tree holds, does not "
        "name t; record the commit that removed or renamed the test, whose "
        "parent still holds the test"
    )


@pytest.mark.parametrize(
    ("lane", "identity", "held"),
    [
        (
            "test:unit:visualiser",
            "src/lib.rs activity_feed::tests::t",
            "cli/visualiser/server/src/activity_feed.rs",
        ),
        (
            "test:integration:visualiser",
            "tests/api_docs.rs t",
            "cli/visualiser/server/tests/api_docs.rs",
        ),
    ],
)
def test_a_libtest_record_is_held_to_the_file_that_held_its_test(
    repository, lane, identity, held
):
    root = "cli/visualiser/server/src/lib.rs"
    baseline = repository.commit({root: "a", held: "fn t() {}"}, "baseline")
    of_the_root = repository.commit({root: "b"}, "change the root")
    of_the_test = repository.commit({held: "no test"}, "remove a test")
    recorded = reference(f"{lane}|ubuntu|{escaped_field(identity)}")
    run = pipeline_run(20, PR, of_the_test)

    accepted = _judge(
        repository, baseline, _recorded(of_the_test, recorded), run
    )
    rejected = _judge(
        repository, baseline, _recorded(of_the_root, recorded), run
    )

    assert accepted.verdict is ACCEPTED, accepted.reason
    assert rejected.verdict is REJECTED
    assert rejected.broken.rule is NamedCommitRule.CHANGES_THE_TEST_FILE
    assert rejected.reason == (
        f"the recorded commit does not change {held}, the reference's test "
        "file; record the commit that removed or renamed the test"
    )
