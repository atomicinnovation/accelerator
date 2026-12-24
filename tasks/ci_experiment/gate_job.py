from collections.abc import Mapping
from typing import Any

from .branches import ExperimentBranch
from .job_token import JOB_TOKEN, MISE_TOKEN_VARIABLE, job_token_withdrawal
from .workflow import CHECKOUT_ACTION, MISE_ACTION

GATE_JOB_ID = "experiment-gate"
GATE_TIMEOUT_MINUTES = 10
GATE_TOOLS: Mapping[str, str] = {"uv": "0.11.6", "python": "3.14.4"}
VERIFIED_CHECKOUT_ACTION_REF = "9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
VERIFIED_MISE_ACTION_REF = "e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
GATE_MISE_VERSION = "2026.10.8"
GATE_MISE_LINUX_X64_SHA256 = (
    "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428"
)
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


def gate_job_name(branch: ExperimentBranch) -> str:
    return f"{branch.slug} / {branch.arm} / gate / attempt {branch.attempt}"


def canonical_gate_job(branch: ExperimentBranch) -> dict[str, Any]:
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
                "uses": f"{CHECKOUT_ACTION}@{VERIFIED_CHECKOUT_ACTION_REF}",
                "with": {"persist-credentials": False},
            },
            {
                "name": "Copy the gate out of the workspace",
                "run": f'mkdir "{GATE_DIRECTORY}"\n'
                "cp -R tasks/ci_experiment pyproject.toml uv.lock "
                f'"{GATE_DIRECTORY}/"\n',
            },
            {
                "name": "Install mise",
                "uses": f"{MISE_ACTION}@{VERIFIED_MISE_ACTION_REF}",
                "env": dict(MISE_TRUSTS_THE_GATE_DIRECTORY),
                "with": {
                    "github_token": JOB_TOKEN,
                    "version": GATE_MISE_VERSION,
                    "sha256": GATE_MISE_LINUX_X64_SHA256,
                    "working_directory": GATE_DIRECTORY,
                    "install": False,
                    "cache": False,
                    "env": False,
                },
            },
            job_token_withdrawal(),
            {
                "name": "Install the gate's tools",
                "working-directory": GATE_DIRECTORY,
                "env": {
                    **MISE_TRUSTS_THE_GATE_DIRECTORY,
                    MISE_TOKEN_VARIABLE: JOB_TOKEN,
                },
                "run": _writing("mise.toml", _gate_mise_toml_lines())
                + "mise install\n",
            },
            {
                "name": "Run the experiment gate",
                "working-directory": GATE_DIRECTORY,
                "env": {
                    **MISE_TRUSTS_THE_GATE_DIRECTORY,
                    "GH_TOKEN": JOB_TOKEN,
                },
                "run": GATE_COMMAND,
            },
        ],
    }


def _gate_mise_toml_lines() -> list[str]:
    pins = [f'{tool} = "{version}"' for tool, version in GATE_TOOLS.items()]
    return ["[tools]", *pins]


def _writing(file_name: str, lines: list[str]) -> str:
    return "".join(
        f"{line}\n" for line in [f"cat > {file_name} <<'EOF'", *lines, "EOF"]
    )
