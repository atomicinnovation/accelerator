import pytest

from tasks.ci_experiment.branches import Arm
from tasks.ci_experiment.design import (
    CachePolicy,
    ExperimentSettings,
    default_max_parallel,
)
from tasks.ci_experiment.measured_lanes import MeasuredLanes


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


def test_a_new_slug_after_a_failed_candidate_keeps_the_base():
    command = _settings().new_slug_command(5, {Arm.CANDIDATE})

    assert command == (
        "mise run ci-experiment:push -- --slug <new-slug> "
        f"--base {'b' * 40} --candidate <fixed-candidate> --job test-unit "
        "--os macos-latest --os ubuntu-latest --timeout-minutes 15 "
        "--repetitions 5"
    )


@pytest.mark.parametrize(
    "failed", [{Arm.BASELINE}, {Arm.BASELINE, Arm.CANDIDATE}]
)
def test_a_new_slug_after_a_failed_baseline_replaces_both_revisions(failed):
    command = _settings().new_slug_command(5, failed)

    assert " --base <fixed-base> --candidate <candidate-on-fixed-base> " in (
        command
    )
    assert "b" * 40 not in command
    assert "c" * 40 not in command


def test_a_new_slug_names_no_timeout_when_the_settings_hold_none():
    command = _settings(timeout_minutes=None).new_slug_command(
        5, {Arm.CANDIDATE}
    )

    assert "--timeout-minutes" not in command


def test_a_new_slug_of_a_saving_experiment_saves_caches_too():
    command = _settings(
        cache_policy=CachePolicy.SAVE_UNDER_PREFIX
    ).new_slug_command(3, {Arm.CANDIDATE})

    assert command.endswith(" --save-caches --repetitions 3")


def test_the_new_slug_command_keeps_the_measured_lanes():
    command = _settings(
        measured_lanes=MeasuredLanes.of(
            ["test:integration:release-guard", "test:integration:entrypoint"]
        )
    ).new_slug_command(3, {Arm.BASELINE})

    assert command.endswith(
        " --measured-lane test:integration:entrypoint"
        " --measured-lane test:integration:release-guard --repetitions 3"
    )


def test_settings_name_no_measured_lane_unless_given_one():
    assert not _settings().measured_lanes
    assert "--measured-lane" not in _settings().new_slug_command(
        3, {Arm.CANDIDATE}
    )
