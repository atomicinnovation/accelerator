import pytest

from tasks.ci_experiment.design import (
    CachePolicy,
    ExperimentSettings,
    default_max_parallel,
)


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


def _settings(**changes) -> ExperimentSettings:
    fields = {
        "base": "b" * 40,
        "candidate": "c" * 40,
        "job_id": "test-unit",
        "oses": ("macos-latest", "ubuntu-latest"),
        "timeout_minutes": 15,
        "cache_policy": CachePolicy.RESTORE_ONLY,
    } | changes
    return ExperimentSettings(**fields)


def test_a_new_slug_is_started_with_every_recorded_setting():
    command = _settings().new_slug_command(5)

    assert command == (
        "mise run ci-experiment:push -- --slug <new-slug> "
        f"--base {'b' * 40} --candidate {'c' * 40} --job test-unit "
        "--os macos-latest --os ubuntu-latest --timeout-minutes 15 "
        "--repetitions 5"
    )


def test_a_new_slug_of_a_saving_experiment_saves_caches_too():
    command = _settings(
        cache_policy=CachePolicy.SAVE_UNDER_PREFIX
    ).new_slug_command(3)

    assert command.endswith(" --save-caches --repetitions 3")
