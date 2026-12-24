import pytest

from tasks.ci_experiment.job_token import job_token_withdrawal
from tasks.ci_experiment.measured_setup import has_its_tools_installed_by_mise
from tasks.ci_experiment.workflow import Step
from tests.unit.tasks.withdrawal_sequences import SET_UP_THE_RUNNER

MISE = {
    "name": "Install dependencies",
    "uses": "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d",
}
REPORT = {
    "name": "Report the runner's CPU counts",
    "run": "mise run host:cpu-counts",
}


def _steps(*definitions: dict) -> tuple[Step, ...]:
    return tuple(Step(definition) for definition in definitions)


def test_a_step_straight_after_mise_has_its_tools_installed():
    steps = _steps(MISE, REPORT)

    assert has_its_tools_installed_by_mise(steps, 1)


def test_a_step_after_mises_withdrawal_has_its_tools_installed():
    steps = _steps(MISE, job_token_withdrawal(), REPORT)

    assert has_its_tools_installed_by_mise(steps, 2)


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
                Step({**job_token_withdrawal(), "if": "always()"}),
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
def test_a_step_without_mise_just_before_it_lacks_its_tools(steps, index):
    assert not has_its_tools_installed_by_mise(steps, index)
