import pytest

from tasks.ci_experiment.job_token import (
    installer_before,
    job_token_withdrawal,
    withdraws_the_exported_job_token,
)
from tasks.ci_experiment.workflow import Step

MISE = {
    "name": "Install dependencies",
    "uses": "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d",
}
REPORT = {
    "name": "Report the runner's CPU counts",
    "run": "mise run host:cpu-counts",
}
SET_UP_THE_RUNNER = {"run": "sudo apt-get install --yes acl"}


def _withdrawal_with(**changes: object) -> Step:
    return Step({**job_token_withdrawal(), **changes})


def _withdrawal_without(key: str) -> Step:
    withdrawal = job_token_withdrawal()
    del withdrawal[key]
    return Step(withdrawal)


def _steps(*definitions: dict) -> tuple[Step, ...]:
    return tuple(Step(definition) for definition in definitions)


def test_the_canonical_withdrawal_is_recognised():
    withdrawal = Step(
        {
            "name": "Withdraw mise's copy of the job token",
            "if": "always() && github.ref != 'refs/heads/main'",
            "env": {"MISE_GITHUB_TOKEN": ""},
            "run": 'echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"',
        }
    )

    assert withdraws_the_exported_job_token(withdrawal)


def test_a_withdrawal_written_as_a_block_scalar_is_recognised():
    withdrawal = _withdrawal_with(
        run=f"{job_token_withdrawal()['run']}\n",
    )

    assert withdraws_the_exported_job_token(withdrawal)


@pytest.mark.parametrize(
    "step",
    [
        pytest.param(
            _withdrawal_with(name="Clear the token"),
            id="renamed",
        ),
        pytest.param(
            _withdrawal_with(**{"if": "github.ref != 'refs/heads/main'"}),
            id="skipped-after-a-failed-install",
        ),
        pytest.param(
            _withdrawal_with(**{"if": "always()"}),
            id="runs-on-main",
        ),
        pytest.param(
            _withdrawal_without("env"),
            id="without-its-own-blank",
        ),
        pytest.param(
            _withdrawal_with(
                env={"MISE_GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
            ),
            id="carrying-the-job-token",
        ),
        pytest.param(
            _withdrawal_with(
                run='echo MISE_GITHUB_TOKEN=leaked >> "$GITHUB_ENV"'
            ),
            id="writing-a-value",
        ),
        pytest.param(
            _withdrawal_with(**{"continue-on-error": True}),
            id="with-an-extra-key",
        ),
        pytest.param(Step(REPORT), id="an-unrelated-run-step"),
        pytest.param(Step(MISE), id="a-uses-step"),
    ],
)
def test_a_step_out_of_the_withdrawal_form_is_not_recognised(step):
    assert not withdraws_the_exported_job_token(step)


def test_a_step_straight_after_mise_has_its_tools_installed():
    steps = _steps(MISE, REPORT)

    assert installer_before(steps, 1) == Step(MISE)


def test_a_step_after_mises_withdrawal_has_its_tools_installed():
    steps = _steps(MISE, job_token_withdrawal(), REPORT)

    assert installer_before(steps, 2) == Step(MISE)


@pytest.mark.parametrize(
    ("steps", "index"),
    [
        pytest.param(
            _steps(
                MISE, job_token_withdrawal(), job_token_withdrawal(), REPORT
            ),
            3,
            id="after-two-withdrawals",
        ),
        pytest.param(
            _steps(MISE, SET_UP_THE_RUNNER, REPORT),
            2,
            id="after-another-step",
        ),
        pytest.param(
            (
                Step(MISE),
                _withdrawal_with(**{"if": "always()"}),
                Step(REPORT),
            ),
            2,
            id="after-a-malformed-withdrawal",
        ),
        pytest.param(_steps(REPORT, MISE), 0, id="the-first-step"),
        pytest.param(
            _steps(MISE, job_token_withdrawal(), REPORT),
            1,
            id="the-withdrawal-itself",
        ),
    ],
)
def test_a_step_without_mise_just_before_it_has_no_installer(steps, index):
    assert installer_before(steps, index) is None
