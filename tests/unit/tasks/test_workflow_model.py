import pytest

from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.workflow_model import (
    MISE_ACTION_USES_PREFIX,
    RUST_CACHE_ACTION_USES_PREFIX,
    index_of_step_using,
    index_of_step_with_id,
    push_branches_of,
    variables_set_by,
    workflow_paths,
)

JOB = {
    "steps": [
        {"uses": "actions/checkout@abc"},
        {"uses": f"{MISE_ACTION_USES_PREFIX}abc"},
        {"id": "cache-pins", "run": "true"},
        {"uses": f"{RUST_CACHE_ACTION_USES_PREFIX}abc"},
    ]
}


def test_a_steps_env_block_sets_its_variables():
    step = {"env": {"CARGO_INCREMENTAL": "0", "GH_TOKEN": "x"}}

    assert variables_set_by(step) == {"CARGO_INCREMENTAL", "GH_TOKEN"}


def test_a_github_env_write_sets_its_variable():
    step = {
        "run": 'echo "RUSTUP_HOME=$HOME/.rustup" >> "$GITHUB_ENV"\n'
        "echo LOCAL=1\n"
        "echo RUSTFLAGS=-Dwarnings >> $GITHUB_ENV\n"
    }

    assert variables_set_by(step) == {"RUSTUP_HOME", "RUSTFLAGS"}


def test_a_step_using_an_action_is_found_by_its_position():
    assert index_of_step_using(JOB, RUST_CACHE_ACTION_USES_PREFIX) == 3


def test_a_job_without_the_action_has_no_such_step():
    assert (
        index_of_step_using({"steps": []}, RUST_CACHE_ACTION_USES_PREFIX)
        is None
    )


def test_a_step_is_found_by_its_id():
    assert index_of_step_with_id(JOB, "cache-pins") == 2
    assert index_of_step_with_id(JOB, "rust-cache") is None


@pytest.mark.parametrize(
    ("text", "branches"),
    [
        ("on: {push: {branches: [a]}}", ("a",)),
        ('"on": {push: {branches: [a]}}', ("a",)),
        ("on: {push: {branches: a}}", ("a",)),
        ("on: push", ()),
        ("on: [push, pull_request]", ()),
        ("on: {push: }", ()),
        ("on: {schedule: [{cron: '0 0 * * *'}]}", ()),
        ("", ()),
    ],
)
def test_push_branches_are_read_from_every_trigger_shape(text, branches):
    assert push_branches_of(load_yaml(text)) == branches


def test_workflow_paths_include_both_extensions(tmp_path):
    for name in ("a.yml", "b.yaml", "c.txt"):
        (tmp_path / name).write_text("")

    assert workflow_paths(tmp_path) == [tmp_path / "a.yml", tmp_path / "b.yaml"]
