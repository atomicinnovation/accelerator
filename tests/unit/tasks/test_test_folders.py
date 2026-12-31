import os
from pathlib import Path

import pytest

from tests.unit.tasks.numbered_folders import link_beside


@pytest.fixture
def runner_temp() -> Path:
    return Path(os.environ["RUNNER_TEMP"])


def test_two_folders_of_one_name_are_apart_and_empty(new_folder):
    first, second = new_folder("state"), new_folder("state")

    assert first != second
    assert [*first.iterdir(), *second.iterdir()] == []


def test_the_runner_s_folder_adds_nothing_to_the_folder_pytest_scans(
    runner_temp, tmp_path
):
    assert runner_temp.parent != tmp_path.parent


def test_the_runner_s_folder_is_private_to_the_pytest_process(
    runner_temp, tmp_path_factory
):
    assert runner_temp.is_relative_to(tmp_path_factory.getbasetemp())


def test_the_link_removed_after_a_test_is_the_one_pytest_made(tmp_path):
    assert link_beside(tmp_path).resolve() == tmp_path.resolve()
