import pytest

from tasks.ci_experiment.design import CachePolicy, default_max_parallel


@pytest.mark.parametrize(
    ("oses", "max_parallel"),
    [
        (("ubuntu-latest",), 2),
        (("ubuntu-latest", "ubuntu-24.04"), 2),
        (("macos-latest",), 1),
        (("ubuntu-latest", "macos-latest"), 1),
    ],
)
def test_macos_runs_one_repetition_at_a_time_and_ubuntu_two(oses, max_parallel):
    assert default_max_parallel(oses, CachePolicy.RESTORE_ONLY) == max_parallel


@pytest.mark.parametrize("oses", [("ubuntu-latest",), ("macos-latest",)])
def test_a_saving_experiment_runs_one_repetition_at_a_time(oses):
    assert default_max_parallel(oses, CachePolicy.SAVE_UNDER_PREFIX) == 1
