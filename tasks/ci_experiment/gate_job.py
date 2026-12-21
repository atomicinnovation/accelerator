from collections.abc import Mapping
from typing import Any

from .branches import ExperimentBranch
from .refusals import ChangeRequiredError
from .workflow import CHECKOUT_ACTION, MISE_ACTION, Workflow

GATE_JOB_ID = "experiment-gate"
GATE_TIMEOUT_MINUTES = 10
GATE_TOOLS: Mapping[str, str] = {"uv": "0.11.6", "python": "3.14.4"}
VERIFIED_MISE_ACTION_REF = "e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
GATE_MISE_VERSION = "2026.10.8"
GATE_DIRECTORY = "${{ runner.temp }}/gate"
MISE_TRUSTS_THE_GATE_DIRECTORY: Mapping[str, str] = {
    "MISE_TRUSTED_CONFIG_PATHS": GATE_DIRECTORY
}
REPORT_CPU_COUNTS_WITHOUT_TOOLS = (
    'echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"'
)
GATE_COMMAND = (
    "uv run --frozen --only-group build --project . "
    "python -E -s -m ci_experiment.gate "
    '--workflows "$GITHUB_WORKSPACE/.github/workflows"'
)


class ActionNotPinnedError(ChangeRequiredError):
    def __init__(self, action: str) -> None:
        super().__init__(f"the pipeline has no step using {action}")


def gate_job_name(branch: ExperimentBranch) -> str:
    return f"{branch.slug} / {branch.arm} / gate / attempt {branch.attempt}"


def canonical_gate_job(
    branch: ExperimentBranch, pins_from: Workflow
) -> dict[str, Any]:
    return {
        "name": gate_job_name(branch),
        "runs-on": "ubuntu-latest",
        "timeout-minutes": GATE_TIMEOUT_MINUTES,
        "permissions": {"contents": "read", "actions": "read"},
        "steps": [
            {
                "name": "Report the runner's CPU counts",
                "shell": "bash",
                "run": REPORT_CPU_COUNTS_WITHOUT_TOOLS,
            },
            {
                "name": "Check out the attempt",
                "uses": _pinned(CHECKOUT_ACTION, pins_from),
                "with": {"persist-credentials": False},
            },
            {
                "name": "Copy the gate out of the workspace",
                "run": f'mkdir "{GATE_DIRECTORY}"\n'
                "cp -R tasks/ci_experiment pyproject.toml uv.lock "
                f'"{GATE_DIRECTORY}/"\n',
            },
            {
                "name": "Install the gate's tools",
                "uses": _pinned(MISE_ACTION, pins_from),
                "env": dict(MISE_TRUSTS_THE_GATE_DIRECTORY),
                "with": {
                    "version": GATE_MISE_VERSION,
                    "working_directory": GATE_DIRECTORY,
                    "mise_toml": _gate_mise_toml(),
                    "cache": False,
                    "env": False,
                },
            },
            {
                "name": "Run the experiment gate",
                "working-directory": GATE_DIRECTORY,
                "env": {
                    **MISE_TRUSTS_THE_GATE_DIRECTORY,
                    "GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}",
                },
                "run": GATE_COMMAND,
            },
        ],
    }


def _gate_mise_toml() -> str:
    pins = "".join(
        f'{tool} = "{version}"\n' for tool, version in GATE_TOOLS.items()
    )
    return f"[tools]\n{pins}"


def _pinned(action: str, pipeline: Workflow) -> str:
    uses = next(
        (
            step.uses
            for _, step in pipeline.all_steps()
            if step.action == action
        ),
        None,
    )
    if uses is None:
        raise ActionNotPinnedError(action)
    return uses
