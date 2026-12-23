from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.probe_step import probe_step_seconds
from tasks.shared.ci_timing.workflow import Workflow
from tests.unit.tasks.shared.ci_timing.doubles import api_job, api_step

PROBE = "Probe the runner's speed"
WORKFLOW = Workflow.parse(
    f"""\
on: push
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - run: mise run host:cpu-counts
      - name: {PROBE}
        run: mise run host:runner-speed
        timeout-minutes: 2
      - run: mise run cli:check
"""
)
CHECK_CLI = WORKFLOW.job_named("Check cli")
ANOTHER_TASK_UNDER_THE_PROBES_NAME = f"""\
on: push
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - run: mise run host:cpu-counts
      - name: {PROBE}
        run: mise run host:another-probe
      - run: mise run cli:check
"""


def _job(*probe: dict) -> ApiJob:
    return ApiJob.from_api(
        api_job(
            1,
            "Check cli",
            started_at="2026-12-16T17:15:00Z",
            completed_at="2026-12-16T17:20:00Z",
            steps=[
                api_step(
                    1,
                    "Set up job",
                    "2026-12-16T17:15:00Z",
                    "2026-12-16T17:15:02Z",
                ),
                api_step(
                    2,
                    "Run mise run host:cpu-counts",
                    "2026-12-16T17:15:02Z",
                    "2026-12-16T17:15:05Z",
                ),
                *probe,
                api_step(
                    4,
                    "Run mise run cli:check",
                    "2026-12-16T17:15:17Z",
                    "2026-12-16T17:20:00Z",
                ),
            ],
        )
    )


def test_a_probe_step_that_ran_is_its_execution():
    job = _job(
        api_step(3, PROBE, "2026-12-16T17:15:05Z", "2026-12-16T17:15:17Z")
    )

    assert probe_step_seconds(job, CHECK_CLI) == 12.0


def test_a_skipped_probe_step_counts_nothing():
    job = _job(
        api_step(
            3,
            PROBE,
            "2026-12-16T17:15:05Z",
            "2026-12-16T17:15:17Z",
            conclusion="skipped",
        )
    )

    assert probe_step_seconds(job, CHECK_CLI) == 0.0


def test_a_probe_step_without_timestamps_counts_nothing():
    job = _job(
        api_step(3, PROBE, "2026-12-16T17:15:05Z", "2026-12-16T17:15:17Z")
        | {"started_at": None, "completed_at": None}
    )

    assert probe_step_seconds(job, CHECK_CLI) == 0.0


def test_a_job_without_a_probe_step_counts_nothing():
    assert probe_step_seconds(_job(), CHECK_CLI) == 0.0


def test_a_step_is_the_probe_by_its_command_not_its_name():
    another_task = Workflow.parse(ANOTHER_TASK_UNDER_THE_PROBES_NAME).job_named(
        "Check cli"
    )
    job = _job(
        api_step(3, PROBE, "2026-12-16T17:15:05Z", "2026-12-16T17:15:17Z")
    )

    assert probe_step_seconds(job, another_task) == 0.0
