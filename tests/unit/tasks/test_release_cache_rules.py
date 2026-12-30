from typing import Any

import pytest

from tasks.ci_experiment.cache_actions import EXPERIMENT_CACHE_PREFIX
from tasks.ci_experiment.workflow import MISE_ACTION, RUST_CACHE_ACTION
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tests.unit.tasks.release_cache_rules import release_cache_findings
from tests.unit.tasks.rust_cache_rules import CACHE_PINS_OUTPUT
from tests.unit.tasks.workflow_copies import (
    Workflows,
    job_in,
    repository_workflows,
    step_using,
)

MAIN = "main.yml"
PIN_GUARD = "runtime-pin-guard.yml"
ANOTHER_CARGO_JOB = "check-cli"
A_JOB_WITHOUT_CARGO = "check-docs"

each_release_job = pytest.mark.parametrize("job_id", RELEASE_BUILDING_JOB_KEYS)


@pytest.fixture
def workflows() -> Workflows:
    return repository_workflows()


def _inputs_of(
    workflows: Workflows, job_id: str, action: str
) -> dict[str, Any]:
    return step_using(job_in(workflows, MAIN, job_id), action)["with"]


def _add_step(
    workflows: Workflows, job_id: str, action: str, **inputs: str
) -> None:
    job_in(workflows, MAIN, job_id)["steps"].append(
        {"uses": f"{action}@{'0' * 40}", "with": inputs}
    )


@each_release_job
def test_a_missing_release_job_is_found(workflows, job_id):
    del workflows[MAIN].document["jobs"][job_id]

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: the job is missing"
    ]


@each_release_job
def test_a_release_job_without_a_mise_step_is_found(workflows, job_id):
    job = job_in(workflows, MAIN, job_id)
    job["steps"].remove(step_using(job, MISE_ACTION))

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: no jdx/mise-action step"
    ]


@each_release_job
def test_a_missing_cache_input_is_found(workflows, job_id):
    del _inputs_of(workflows, job_id, MISE_ACTION)["cache"]

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: jdx/mise-action sets no cache input, which must "
        "be false"
    ]


@each_release_job
@pytest.mark.parametrize(
    "value",
    [True, "false", "${{ false }}"],
    ids=["true", "quoted-false", "expression"],
)
def test_a_cache_input_other_than_the_boolean_false_is_found(
    workflows, job_id, value
):
    _inputs_of(workflows, job_id, MISE_ACTION)["cache"] = value

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: jdx/mise-action sets cache to {value!r}, not to "
        "the boolean false"
    ]


@each_release_job
def test_a_mise_input_that_switches_off_the_locked_install_is_found(
    workflows, job_id
):
    _inputs_of(workflows, job_id, MISE_ACTION)["mise_toml"] = "[tools]"

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: jdx/mise-action sets mise_toml"
    ]


@each_release_job
@pytest.mark.parametrize("action", ["actions/cache", "someone-else/checkout"])
def test_an_unlisted_action_in_a_release_job_is_found(
    workflows, job_id, action
):
    _add_step(workflows, job_id, action)

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: {action} is not a listed action"
    ]


@each_release_job
def test_another_cargo_cache_input_in_a_release_job_is_found(workflows, job_id):
    _inputs_of(workflows, job_id, RUST_CACHE_ACTION)["shared-key"] = (
        CACHE_PINS_OUTPUT
    )

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: Swatinem/rust-cache sets shared-key"
    ]


@each_release_job
def test_a_second_cargo_workspace_in_a_release_job_is_found(workflows, job_id):
    _inputs_of(workflows, job_id, RUST_CACHE_ACTION)["workspaces"] = (
        "cli\ncli/visualiser\n"
    )

    assert release_cache_findings(workflows) == [
        f"main.yml {job_id}: Swatinem/rust-cache sets workspaces to other "
        "than cli"
    ]


@pytest.mark.parametrize(
    ("name", "value", "finding"),
    [
        ("add-job-id-key", False, "sets add-job-id-key"),
        ("prefix-key", "v0-rust", "sets prefix-key to 'v0-rust'"),
        ("shared-key", "prerelease", "sets shared-key to 'prerelease'"),
    ],
    ids=["add-job-id-key", "prefix-key", "shared-key"],
)
def test_another_job_that_could_borrow_a_release_cargo_name_is_found(
    workflows, name, value, finding
):
    _inputs_of(workflows, ANOTHER_CARGO_JOB, RUST_CACHE_ACTION)[name] = value

    assert release_cache_findings(workflows) == [
        f"main.yml check-cli: Swatinem/rust-cache {finding}"
    ]


def test_a_borrowed_name_is_found_when_the_action_is_in_another_case(workflows):
    step = step_using(
        job_in(workflows, MAIN, ANOTHER_CARGO_JOB), RUST_CACHE_ACTION
    )
    step["uses"] = step["uses"].lower()
    step["with"]["shared-key"] = "prerelease"

    assert release_cache_findings(workflows) == [
        "main.yml check-cli: Swatinem/rust-cache sets shared-key to "
        "'prerelease'"
    ]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("prefix-key", f"{EXPERIMENT_CACHE_PREFIX}check-cli"),
        ("shared-key", CACHE_PINS_OUTPUT),
    ],
    ids=["experiment-prefix", "own-cache-pins"],
)
def test_another_job_may_use_a_name_no_release_job_has(workflows, name, value):
    _inputs_of(workflows, ANOTHER_CARGO_JOB, RUST_CACHE_ACTION)[name] = value

    assert release_cache_findings(workflows) == []


@pytest.mark.parametrize("action", ["actions/cache", "actions/cache/save"])
@pytest.mark.parametrize(
    "key",
    ["v0-rust-prerelease", "${{ github.job }}-tools"],
    ids=["cargo-name", "expression"],
)
def test_a_saved_key_that_can_name_a_cargo_cache_is_found(
    workflows, action, key
):
    _add_step(workflows, A_JOB_WITHOUT_CARGO, action, key=key)

    assert release_cache_findings(workflows) == [
        f"main.yml check-docs: {action} sets a key that can name a cargo "
        f"cache: {key}"
    ]


@each_release_job
def test_a_release_job_id_in_another_workflow_is_found(workflows, job_id):
    workflows[PIN_GUARD].document["jobs"][job_id] = {
        "runs-on": "ubuntu-latest",
        "steps": [],
    }

    assert release_cache_findings(workflows) == [
        f"runtime-pin-guard.yml {job_id}: the job id belongs to main.yml"
    ]
