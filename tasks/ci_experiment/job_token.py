from collections.abc import Sequence
from typing import Any

from .workflow import MISE_ACTION, Step

JOB_TOKEN = "${{ secrets.GITHUB_TOKEN }}"  # noqa: S105 — an expression the runner resolves
MAIN_ONLY_JOB_TOKEN = (
    "${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}"  # noqa: S105 — an expression the runner resolves
)
MISE_TOKEN_VARIABLE = "MISE_GITHUB_TOKEN"  # noqa: S105 — a variable name, not a credential
MISE_TOKEN_INPUT = "github_token"  # noqa: S105 — an input name, not a credential
_TOKENS_BLANK_OFF_MAIN = frozenset({"", MAIN_ONLY_JOB_TOKEN})
WITHDRAWAL_STEP_NAME = "Withdraw mise's copy of the job token"
OFF_MAIN_EVEN_AFTER_A_FAILURE = "always() && github.ref != 'refs/heads/main'"
WITHDRAW_THE_EXPORTED_COPY = f'echo {MISE_TOKEN_VARIABLE}= >> "$GITHUB_ENV"'


def job_token_withdrawal() -> dict[str, Any]:
    return {
        "name": WITHDRAWAL_STEP_NAME,
        "if": OFF_MAIN_EVEN_AFTER_A_FAILURE,
        "env": {MISE_TOKEN_VARIABLE: ""},
        "run": WITHDRAW_THE_EXPORTED_COPY,
    }


def withdraws_the_exported_job_token(step: Step) -> bool:
    return {
        **step.definition,
        "run": step.run_text.strip(),
    } == job_token_withdrawal()


def normalised(expression: object) -> str:
    return " ".join(str(expression or "").split())


def _token_mise_is_given(step: Step) -> str | None:
    given = step.inputs.get(MISE_TOKEN_INPUT)
    return None if given is None else normalised(given)


def hands_mise_the_job_token(step: Step) -> bool:
    return (
        step.action == MISE_ACTION and _token_mise_is_given(step) == JOB_TOKEN
    )


def exports_a_token_off_main(step: Step) -> bool:
    return (
        step.action == MISE_ACTION
        and _token_mise_is_given(step) not in _TOKENS_BLANK_OFF_MAIN
    )


def installer_before(steps: Sequence[Step], index: int) -> Step | None:
    if withdraws_the_exported_job_token(steps[index]):
        return None
    earlier = list(steps[:index])
    if earlier and withdraws_the_exported_job_token(earlier[-1]):
        earlier.pop()
    if earlier and earlier[-1].action == MISE_ACTION:
        return earlier[-1]
    return None
