from fractions import Fraction

import pytest

from tasks.shared.ci_timing.errors import NoReleasePathError
from tasks.shared.ci_timing.release_path import ReleasePath
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.paths import REPO_ROOT

BRANCHING_RELEASE = Workflow.parse("""\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
  approve-release:
    runs-on: ubuntu-latest
    needs: build
  stage:
    runs-on: ubuntu-latest
    needs: approve-release
  left:
    runs-on: ubuntu-latest
    needs: stage
  right:
    runs-on: ubuntu-latest
    needs: stage
  assemble:
    runs-on: ubuntu-latest
  release:
    runs-on: macos-latest
    needs: [right, left, assemble]
  docs:
    runs-on: ubuntu-latest
    needs: release
""")


def _totals(**minutes: int) -> dict[str, Fraction]:
    return {key: Fraction(value) for key, value in minutes.items()}


def test_the_path_holds_the_jobs_after_approval_up_to_release() -> None:
    path = ReleasePath.of(BRANCHING_RELEASE)

    assert [job.key for job in path.jobs] == [
        "stage",
        "left",
        "right",
        "release",
    ]


@pytest.mark.parametrize(
    ("left", "right", "counted"),
    [
        (30, 20, ("stage", "left", "release")),
        (20, 30, ("stage", "right", "release")),
    ],
)
def test_the_counted_chain_follows_the_longer_branch(
    left: int, right: int, counted: tuple[str, ...]
) -> None:
    path = ReleasePath.of(BRANCHING_RELEASE)

    assert (
        path.counted_chain(_totals(stage=10, left=left, right=right, release=5))
        == counted
    )


UNEVEN_RELEASE = Workflow.parse("""\
on: push
jobs:
  approve-release:
    runs-on: ubuntu-latest
  a:
    runs-on: ubuntu-latest
    needs: approve-release
  b:
    runs-on: ubuntu-latest
    needs: approve-release
  c:
    runs-on: ubuntu-latest
    needs: b
  release:
    runs-on: macos-latest
    needs: [a, c]
""")


def test_a_two_job_branch_outweighs_one_longer_job() -> None:
    path = ReleasePath.of(UNEVEN_RELEASE)

    assert path.counted_chain(_totals(a=25, b=15, c=15, release=5)) == (
        "b",
        "c",
        "release",
    )


def test_equal_branches_count_the_first_in_workflow_order() -> None:
    path = ReleasePath.of(BRANCHING_RELEASE)

    assert path.counted_chain(
        _totals(stage=10, left=20, right=20, release=5)
    ) == ("stage", "left", "release")


@pytest.mark.parametrize("missing", ["approve-release", "release"])
def test_a_workflow_without_the_approval_or_release_job_has_no_path(
    missing: str,
) -> None:
    workflow = Workflow(
        triggers=BRANCHING_RELEASE.triggers,
        jobs=tuple(job for job in BRANCHING_RELEASE.jobs if job.key != missing),
    )

    with pytest.raises(NoReleasePathError, match=f"no '{missing}' job"):
        ReleasePath.of(workflow)


def test_a_release_job_that_does_not_follow_approval_has_no_path() -> None:
    workflow = Workflow.parse("""\
on: push
jobs:
  approve-release:
    runs-on: ubuntu-latest
  build:
    runs-on: ubuntu-latest
  release:
    runs-on: macos-latest
    needs: build
""")

    with pytest.raises(NoReleasePathError, match="does not follow"):
        ReleasePath.of(workflow)


def test_main_yml_has_a_release_path_ending_in_release() -> None:
    workflow = Workflow.parse(
        (REPO_ROOT / ".github/workflows/main.yml").read_text()
    )

    path = ReleasePath.of(workflow)

    keys = [job.key for job in path.jobs]
    assert keys[-1] == "release"
    assert "approve-release" not in keys
    assert all(
        "release" not in workflow.needs_closure(job) for job in path.jobs[:-1]
    )
