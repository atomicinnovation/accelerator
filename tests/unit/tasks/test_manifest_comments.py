import pytest

from tests.unit.tasks.manifest_comments import names_the_check_behind_a_pin

DECLARED_TASKS = {"lint:build-system:check"}


@pytest.fixture
def repository(tmp_path):
    tests = tmp_path / "tests/unit"
    tests.mkdir(parents=True)
    (tests / "test_golden.py").touch()
    (tests / "doubles.py").touch()
    (tmp_path / "test_outside.py").touch()
    return tmp_path


@pytest.mark.parametrize(
    "comment",
    [
        "Exact pin: tests/unit/test_golden.py: compared byte for byte.",
        "Exact pin: tests/unit/test_golden.py:\ncompared byte\nfor byte.",
        "Exact pin: lint:build-system:check: runs every rule.",
    ],
    ids=["test-file", "wrapped", "task-with-colons"],
)
def test_a_comment_naming_a_check_and_a_reason_is_accepted(repository, comment):
    assert names_the_check_behind_a_pin(comment, repository, DECLARED_TASKS)


@pytest.mark.parametrize(
    "comment",
    [
        "",
        "Exact pin: a relock must not move it.",
        "Exact pin: lint:build-system:check:",
        "Exact pin: lint:build-system:check",
        "Exact pin: tests/unit/test_missing.py: compared byte for byte.",
        "Exact pin: tests/unit/doubles.py: compared byte for byte.",
        "Exact pin: test_outside.py: compared byte for byte.",
        "Exact pin: tests/../test_outside.py: compared byte for byte.",
        "Exact pin: lint:unknown:check: runs every rule.",
        "Stubs.\nExact pin: lint:build-system:check: runs every rule.",
    ],
    ids=[
        "no-comment",
        "no-check",
        "no-reason",
        "no-separator",
        "missing-test",
        "not-a-test",
        "outside-the-tests",
        "outside-by-traversal",
        "unknown-task",
        "other-text-first",
    ],
)
def test_a_comment_without_a_real_check_and_a_reason_is_refused(
    repository, comment
):
    assert not names_the_check_behind_a_pin(comment, repository, DECLARED_TASKS)
