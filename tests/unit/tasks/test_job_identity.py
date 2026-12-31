import os
import subprocess
from pathlib import Path

import pytest

from tasks.ci_experiment.workflow import WRITE_ALL
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.job_identity_rules import identity_findings
from tests.unit.tasks.workflow_copies import (
    Workflows,
    job_in,
    repository_workflows,
)

IDENTITY_REQUEST_VARIABLES = frozenset(
    {"ACTIONS_ID_TOKEN_REQUEST_URL", "ACTIONS_ID_TOKEN_REQUEST_TOKEN"}
)
PRINT_VARIABLE_NAMES = 'python3 -c "import os; print(*os.environ)"'


@pytest.fixture
def scratch_task(tmp_path: Path) -> dict[str, str]:
    config = tmp_path / "mise.toml"
    config.write_text(
        f"[tasks.print-variable-names]\nrun = '{PRINT_VARIABLE_NAMES}'\n"
    )
    return {"MISE_GLOBAL_CONFIG_FILE": str(config)}


def _variables_seen_by(
    *command: str, environment: dict[str, str]
) -> frozenset[str]:
    ran = subprocess.run(
        ["mise", *command],
        cwd=REPO_ROOT,
        env={
            **os.environ,
            **environment,
            **dict.fromkeys(IDENTITY_REQUEST_VARIABLES, "from-the-runner"),
            "HANDED_TO_EVERY_STEP": "kept",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    return frozenset(ran.stdout.split())


@pytest.mark.parametrize(
    "command",
    [
        ("run", "--quiet", "print-variable-names"),
        ("exec", "--", "sh", "-c", PRINT_VARIABLE_NAMES),
    ],
    ids=["mise-run", "mise-exec"],
)
def test_a_program_started_through_mise_cannot_request_the_jobs_identity(
    scratch_task, command
):
    seen = _variables_seen_by(*command, environment=scratch_task)

    assert "HANDED_TO_EVERY_STEP" in seen
    assert not IDENTITY_REQUEST_VARIABLES & seen


MAIN = "main.yml"
IDENTITY_JOBS = ("prerelease", "release", "deploy-docs")
A_JOB_WITHOUT_THE_IDENTITY = "check-cli"
ADDED_STEP = "Added step"


@pytest.fixture
def workflows() -> Workflows:
    return repository_workflows()


def _add_step(
    workflows: Workflows, job_id: str, run: str, **settings: str
) -> None:
    job_in(workflows, MAIN, job_id)["steps"].append(
        {"name": ADDED_STEP, "run": run, **settings}
    )


def _finding(job_id: str, detail: str) -> str:
    return f"{MAIN} {job_id}, {ADDED_STEP!r}: {detail}"


def test_no_step_of_an_identity_job_starts_a_program_outside_mise(workflows):
    assert identity_findings(workflows) == []


@pytest.mark.parametrize("job_id", IDENTITY_JOBS)
def test_each_identity_job_is_held_to_mise(workflows, job_id):
    _add_step(workflows, job_id, "cargo build")

    assert identity_findings(workflows) == [
        _finding(job_id, "'cargo build' starts outside mise")
    ]


@pytest.mark.parametrize(
    ("run", "outside_mise"),
    [
        ("npm ci", "npm ci"),
        ("uv sync --frozen", "uv sync --frozen"),
        ("rustup target add wasm32", "rustup target add wasm32"),
        ("pip install invoke", "pip install invoke"),
        ("python -m build", "python -m build"),
        ("env cargo build", "env cargo build"),
        ("MODE=fast cargo build", "MODE=fast cargo build"),
        ("echo built\ncargo build", "cargo build"),
        ("echo built # so far\ncargo build", "cargo build"),
        ("echo built && cargo build", "cargo build"),
        ("echo built || cargo build", "cargo build"),
        ("echo built; cargo build", "cargo build"),
        ("echo built | cargo build", "cargo build"),
        ("echo built & cargo build", "cargo build"),
        ("echo built > log; cargo build", "cargo build"),
        ("cat <(cargo build)", "cargo build"),
        ("(cargo build)", "cargo build"),
        ("{ cargo build; }", "cargo build"),
        ("! cargo build", "cargo build"),
        ("if cargo build; then echo built; fi", "cargo build"),
        ("if [ -f log ]; then cargo build; fi", "cargo build"),
        ('echo "$(cargo build)"', "cargo build"),
        ('echo "$(echo "$(cargo build)")"', "cargo build"),
        ("mise install", "mise install"),
        ("mise run", "mise run"),
        ("mise run --cd /tmp build", "mise run --cd /tmp build"),
        ("mise exec --cd /tmp -- cargo", "mise exec --cd /tmp -- cargo"),
        ("mise --no-config run build", "mise --no-config run build"),
    ],
)
def test_a_program_started_outside_mise_is_found(workflows, run, outside_mise):
    _add_step(workflows, "prerelease", run)

    assert identity_findings(workflows) == [
        _finding("prerelease", f"{outside_mise!r} starts outside mise")
    ]


@pytest.mark.parametrize(
    "run",
    ["echo `cargo build`", 'echo "built', 'echo "$( (cargo build) )"'],
    ids=["backquotes", "an-open-quote", "brackets-in-a-substitution"],
)
def test_a_step_that_cannot_be_read_is_found(workflows, run):
    _add_step(workflows, "prerelease", run)

    assert identity_findings(workflows) == [
        _finding("prerelease", "its commands cannot be read")
    ]


def test_a_step_in_another_shell_is_found(workflows):
    _add_step(workflows, "prerelease", "echo built", shell="python")

    assert identity_findings(workflows) == [
        _finding("prerelease", "its commands cannot be read")
    ]


def test_a_step_in_another_folder_is_found(workflows):
    _add_step(
        workflows,
        "prerelease",
        "mise exec -- cargo build",
        **{"working-directory": "/tmp"},
    )

    assert identity_findings(workflows) == [
        _finding("prerelease", "sets working-directory")
    ]


@pytest.mark.parametrize(
    "setting",
    [
        {"env": {"MISE_OVERRIDE_CONFIG_FILENAMES": "other.toml"}},
        {"run": 'echo MISE_OVERRIDE_CONFIG_FILENAMES=o >> "$GITHUB_ENV"'},
    ],
    ids=["env", "github-env"],
)
def test_a_step_that_configures_mise_is_found(workflows, setting):
    job_in(workflows, MAIN, "prerelease")["steps"].append(
        {"name": ADDED_STEP, "run": "mise run build", **setting}
    )

    assert identity_findings(workflows) == [
        _finding("prerelease", "sets MISE_OVERRIDE_CONFIG_FILENAMES")
    ]


@pytest.mark.parametrize(
    ("setting", "name"),
    [
        ({"defaults": {"run": {"shell": "python"}}}, "defaults"),
        ({"env": {"MISE_ENV": "other"}}, "MISE_ENV"),
    ],
)
def test_a_job_that_changes_how_its_steps_run_is_found(
    workflows, setting, name
):
    job_in(workflows, MAIN, "prerelease").update(setting)

    assert identity_findings(workflows) == [f"{MAIN} prerelease: sets {name}"]


@pytest.mark.parametrize(
    ("setting", "name"),
    [
        ({"defaults": {"run": {"shell": "python"}}}, "defaults"),
        ({"env": {"MISE_ENV": "other"}}, "MISE_ENV"),
    ],
)
def test_a_workflow_that_changes_how_its_steps_run_is_found(
    workflows, setting, name
):
    workflows[MAIN].document.update(setting)

    assert identity_findings(workflows) == [
        f"{MAIN} {job_id}: its workflow sets {name}" for job_id in IDENTITY_JOBS
    ]


def test_a_step_may_set_mises_github_token(workflows):
    _add_step(workflows, "prerelease", "mise run build")
    job_in(workflows, MAIN, "prerelease")["steps"][-1]["env"] = {
        "MISE_GITHUB_TOKEN": ""
    }

    assert identity_findings(workflows) == []


@pytest.mark.parametrize(
    "run",
    [
        "mise run build:frontend",
        "mise run build:frontend && mise run prerelease:sign",
        'mise exec -- cargo build >> "$GITHUB_OUTPUT"',
        'mise exec -- \\\n  cargo build "$GITHUB_JOB"',
        'if [ -f "$LOG" ]; then cat "$LOG" 2>&1; fi',
        'echo "CPUs: $(getconf _NPROCESSORS_ONLN)"',
    ],
)
def test_mise_and_plain_shell_are_no_finding(workflows, run):
    _add_step(workflows, "prerelease", run)

    assert identity_findings(workflows) == []


def test_a_job_that_may_not_request_the_identity_is_left_alone(workflows):
    _add_step(workflows, A_JOB_WITHOUT_THE_IDENTITY, "cargo build")

    assert identity_findings(workflows) == []


@pytest.mark.parametrize("granted", [WRITE_ALL, {"id-token": "write"}])
def test_a_job_that_inherits_the_permission_is_an_identity_job(
    workflows, granted
):
    job = job_in(workflows, MAIN, A_JOB_WITHOUT_THE_IDENTITY)
    del job["permissions"]
    workflows[MAIN].document["permissions"] = granted
    job["steps"] = []
    _add_step(workflows, A_JOB_WITHOUT_THE_IDENTITY, "cargo build")

    assert _finding(
        A_JOB_WITHOUT_THE_IDENTITY, "'cargo build' starts outside mise"
    ) in identity_findings(workflows)
