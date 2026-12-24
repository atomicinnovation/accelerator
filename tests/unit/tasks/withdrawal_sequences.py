from tasks.ci_experiment.job_token import (
    job_token_withdrawal,
    withdraws_the_exported_job_token,
)
from tasks.ci_experiment.workflow import MISE_ACTION, Step

type Steps = list[dict]

SET_UP_THE_RUNNER = {"run": "sudo apt-get install --yes acl"}


def without_withdrawals(steps: Steps) -> None:
    steps[:] = [
        step
        for step in steps
        if not withdraws_the_exported_job_token(Step(step))
    ]


def _after_mise(steps: Steps) -> int:
    return 1 + next(
        index
        for index, step in enumerate(steps)
        if Step(step).action == MISE_ACTION
    )


def between_mise_and_the_report(steps: Steps, *between: dict) -> None:
    without_withdrawals(steps)
    after_mise = _after_mise(steps)
    steps[after_mise:after_mise] = between


def withdraw_before_the_report(steps: Steps) -> None:
    between_mise_and_the_report(steps, job_token_withdrawal())


def withdraw_the_token_twice_before_the_report(steps: Steps) -> None:
    between_mise_and_the_report(
        steps, job_token_withdrawal(), job_token_withdrawal()
    )


def set_up_the_runner_between_the_withdrawal_and_the_report(
    steps: Steps,
) -> None:
    between_mise_and_the_report(
        steps, job_token_withdrawal(), SET_UP_THE_RUNNER
    )


def a_withdrawal_that_runs_on_main_before_the_report(steps: Steps) -> None:
    between_mise_and_the_report(
        steps, {**job_token_withdrawal(), "if": "always()"}
    )


def set_up_the_runner_between_mise_and_the_report(steps: Steps) -> None:
    between_mise_and_the_report(steps, SET_UP_THE_RUNNER)
