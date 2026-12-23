from collections.abc import Sequence
from typing import Any

from .workflow import MISE_ACTION, Step

JOB_TOKEN = "${{ secrets.GITHUB_TOKEN }}"  # noqa: S105 — an expression the runner resolves
MISE_TOKEN_VARIABLE = "MISE_GITHUB_TOKEN"  # noqa: S105 — a variable name, not a credential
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


def hands_mise_the_job_token(step: Step) -> bool:
    given = " ".join(str(step.inputs.get("github_token") or "").split())
    return step.action == MISE_ACTION and given == JOB_TOKEN


def installer_before(steps: Sequence[Step], index: int) -> Step | None:
    if withdraws_the_exported_job_token(steps[index]):
        return None
    earlier = list(steps[:index])
    if earlier and withdraws_the_exported_job_token(earlier[-1]):
        earlier.pop()
    if earlier and earlier[-1].action == MISE_ACTION:
        return earlier[-1]
    return None
