import dataclasses
from collections.abc import Mapping
from pathlib import Path

from tasks.ci_experiment.gate_job import VERIFIED_MISE_ACTION_REF
from tasks.ci_experiment.workflow import MISE_ACTION, Step

MISE_ACTION_MODELLED_AT = "e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
CONFIG_FILE_INPUTS = {
    "tool_versions": ".tool-versions",
    "mise_toml": "mise.toml",
}
MODELLED_INPUTS = {
    *CONFIG_FILE_INPUTS,
    "version",
    "sha256",
    "working_directory",
    "install",
    "cache",
    "env",
    "log_level",
    "github_token",
}
DEFAULT_LOG_LEVEL = "info"


@dataclasses.dataclass(frozen=True)
class MiseActionRun:
    writes: Mapping[Path, str]
    installs_mise_at: Path
    runs_mise_in: Path
    installs: bool
    exports: Mapping[str, str]
    adds_to_path: tuple[Path, ...]


def run_of_the_verified_mise_action(
    step: Step,
    workspace: Path,
    step_env: Mapping[str, str],
    mise_data: Path,
    *,
    job_token: str,
) -> MiseActionRun:
    assert step.action == MISE_ACTION, step.name
    assert VERIFIED_MISE_ACTION_REF == MISE_ACTION_MODELLED_AT, (
        f"{MISE_ACTION} moved to {VERIFIED_MISE_ACTION_REF}: re-read its "
        "src/index.ts at that ref, then update this model and "
        "MISE_ACTION_MODELLED_AT"
    )
    inputs = step.inputs
    unmodelled = set(inputs) - MODELLED_INPUTS
    assert not unmodelled, (
        f"the model of {MISE_ACTION} does not cover {sorted(unmodelled)}: "
        "read what src/index.ts does with them, then model them"
    )
    github_token = str(inputs.get("github_token", job_token))
    exports = {
        "MISE_LOG_LEVEL": str(inputs.get("log_level") or DEFAULT_LOG_LEVEL),
        **({"MISE_GITHUB_TOKEN": github_token} if github_token else {}),
        "MISE_TRUSTED_CONFIG_PATHS": str(workspace),
        "MISE_YES": "1",
    }
    mise_bin = mise_data / "bin"
    return MiseActionRun(
        writes={
            workspace / file_name: str(inputs[name])
            for name, file_name in CONFIG_FILE_INPUTS.items()
            if inputs.get(name)
        },
        installs_mise_at=mise_bin / "mise",
        runs_mise_in=Path(inputs.get("working_directory") or workspace),
        installs=_boolean(inputs, "install", default=True),
        exports={
            key: value for key, value in exports.items() if key not in step_env
        },
        adds_to_path=(mise_bin, mise_data / "shims"),
    )


def _boolean(inputs: Mapping[str, object], name: str, *, default: bool) -> bool:
    value = inputs.get(name, default)
    return value is True or str(value).lower() == "true"
