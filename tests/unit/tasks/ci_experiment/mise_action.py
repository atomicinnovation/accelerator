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


@dataclasses.dataclass(frozen=True)
class MiseActionRun:
    writes: Mapping[Path, str]
    runs_mise_in: Path
    installs: bool
    exports: Mapping[str, str]
    adds_to_path: Path


def run_of_the_verified_mise_action(
    step: Step,
    workspace: Path,
    step_environment: Mapping[str, str],
    mise_data: Path,
) -> MiseActionRun:
    assert step.action == MISE_ACTION, step.name
    assert VERIFIED_MISE_ACTION_REF == MISE_ACTION_MODELLED_AT, (
        f"{MISE_ACTION} moved to {VERIFIED_MISE_ACTION_REF}: re-read its "
        "src/index.ts at that ref, then update this model and "
        "MISE_ACTION_MODELLED_AT"
    )
    inputs = step.inputs
    exports = {"MISE_YES": "1", "MISE_TRUSTED_CONFIG_PATHS": str(workspace)}
    return MiseActionRun(
        writes={
            workspace / file_name: str(inputs[name])
            for name, file_name in CONFIG_FILE_INPUTS.items()
            if inputs.get(name)
        },
        runs_mise_in=Path(inputs.get("working_directory") or workspace),
        installs=_boolean(inputs, "install", default=True),
        exports={
            key: value
            for key, value in exports.items()
            if key not in step_environment
        },
        adds_to_path=mise_data / "shims",
    )


def _boolean(inputs: Mapping[str, object], name: str, *, default: bool) -> bool:
    value = inputs.get(name, default)
    return value is True or str(value).lower() == "true"
