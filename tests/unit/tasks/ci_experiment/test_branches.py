import pytest

from tasks.ci_experiment.branches import (
    EXPERIMENT_BRANCH_ROOT,
    SLUG_PATTERN,
    Arm,
    ExperimentBranch,
    InvalidAttemptError,
    InvalidSlugError,
    NotAnExperimentBranchError,
    UnknownArmError,
    push_filter_admits,
)
from tasks.ci_experiment.refusals import (
    ChangeRequiredError,
    ExperimentRefusedError,
    TransientRefusalError,
)

BRANCH = "ci-experiment/warm-cache/candidate/3"


def test_a_branch_renders_as_root_slug_arm_and_attempt():
    branch = ExperimentBranch("warm-cache", Arm.CANDIDATE, 3)

    assert branch.name == BRANCH
    assert branch.name.startswith(EXPERIMENT_BRANCH_ROOT)


def test_a_rendered_branch_parses_back():
    assert ExperimentBranch.parse(BRANCH) == ExperimentBranch(
        "warm-cache", Arm.CANDIDATE, 3
    )


@pytest.mark.parametrize(
    "name",
    [
        "main",
        "ci-experiment/warm-cache/candidate",
        "ci-experiment/warm-cache/candidate/3/extra",
        "ci-experiment/warm-cache/candidate/three",
        "other/warm-cache/candidate/3",
    ],
)
def test_a_name_outside_the_shape_is_not_an_experiment_branch(name):
    with pytest.raises(NotAnExperimentBranchError, match=name):
        ExperimentBranch.parse(name)


@pytest.mark.parametrize(
    "slug", ["", "Warm-cache", "warm_cache", "-warm", "warm-", "warm--cache"]
)
def test_a_bad_slug_is_rejected_naming_the_allowed_pattern(slug):
    with pytest.raises(InvalidSlugError) as refused:
        ExperimentBranch(slug, Arm.BASELINE, 1)

    assert SLUG_PATTERN in str(refused.value)


def test_a_parsed_bad_slug_is_rejected_naming_the_allowed_pattern():
    with pytest.raises(InvalidSlugError, match="Warm"):
        ExperimentBranch.parse("ci-experiment/Warm/baseline/1")


def test_an_arm_other_than_baseline_or_candidate_is_rejected():
    with pytest.raises(UnknownArmError, match="control"):
        ExperimentBranch.parse("ci-experiment/warm-cache/control/1")


@pytest.mark.parametrize("attempt", [0, -1])
def test_an_attempt_below_one_is_rejected(attempt):
    with pytest.raises(InvalidAttemptError, match=str(attempt)):
        ExperimentBranch("warm-cache", Arm.BASELINE, attempt)


@pytest.mark.parametrize(
    "build",
    [
        lambda: ExperimentBranch.parse("main"),
        lambda: ExperimentBranch("Warm", Arm.BASELINE, 1),
        lambda: Arm.named("control"),
        lambda: ExperimentBranch("warm-cache", Arm.BASELINE, 0),
    ],
)
def test_a_malformed_branch_is_a_refusal_that_needs_a_change(build):
    with pytest.raises(ExperimentRefusedError) as refused:
        build()

    assert isinstance(refused.value, ChangeRequiredError)
    assert not isinstance(refused.value, TransientRefusalError)


@pytest.mark.parametrize(
    ("triggers", "admitted"),
    [
        ("push", True),
        (["push"], True),
        ({"push": None}, True),
        ({"push": {}}, True),
        ("pull_request", False),
        (["pull_request", "workflow_dispatch"], False),
        ({"push": {"branches": ["main"]}}, False),
        ({"push": {"branches": ["ci-experiment/**"]}}, True),
        ({"push": {"branches": ["ci-experiment/*"]}}, False),
        ({"push": {"branches": ["ci-experiment/*/*/*"]}}, True),
        ({"push": {"branches": ["ci-experiment/warm-*/**"]}}, True),
        ({"push": {"branches": ["**"]}}, True),
        ({"push": {"branches": ["*"]}}, False),
        (
            {
                "push": {
                    "branches": ["ci-experiment/**", "!ci-experiment/warm*/**"]
                }
            },
            False,
        ),
        (
            {
                "push": {
                    "branches": [
                        "!ci-experiment/warm*/**",
                        "ci-experiment/**",
                    ]
                }
            },
            True,
        ),
        ({"push": {"branches-ignore": ["main"]}}, True),
        ({"push": {"branches-ignore": ["ci-experiment/**"]}}, False),
        ({"push": {"branches": "ci-experiment/**"}}, True),
        ({"push": {"branches": "main"}}, False),
        ({"push": {"branches-ignore": "ci-experiment/**"}}, False),
        ({"push": {"tags": ["v*"]}}, False),
        ({"push": {"tags-ignore": ["v*"]}}, False),
        ({"push": {"paths": ["tasks/**"]}}, True),
    ],
)
def test_push_filters_admit_branches_by_githubs_rules(triggers, admitted):
    assert push_filter_admits(triggers, BRANCH) is admitted
