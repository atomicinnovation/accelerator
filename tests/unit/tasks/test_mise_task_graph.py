import pytest

from tests.unit.tasks.mise_task_graph import (
    invoke_module,
    tasks_in_module,
    tasks_reached_by,
    tasks_run_by,
    tasks_run_by_step,
)


def test_a_prerelease_task_resolves_to_the_release_module():
    assert invoke_module("prerelease:prepare") == "tasks.release"


def test_a_run_line_with_extra_arguments_resolves_to_its_task_module():
    assert invoke_module("test:unit:cli") == "tasks.test.cli"


def test_the_check_of_the_published_files_is_a_mise_task():
    task = "attestation:check-published-files"

    assert invoke_module(task) == "tasks.attestation"


def test_a_module_holds_the_tasks_whose_bodies_it_defines():
    assert tasks_in_module("tasks.release") >= {
        "prerelease:prepare",
        "release:prepare",
    }


def test_a_module_defining_no_task_body_holds_no_task():
    assert tasks_in_module("tasks.shared.rust") == frozenset()


def test_a_task_without_an_invoke_run_line_resolves_to_no_module():
    assert invoke_module("check") is None


def test_a_job_runs_each_task_its_steps_name():
    job = {
        "steps": [
            {"uses": "actions/checkout@v4"},
            {"run": "mise run host:cpu-counts"},
            {"run": "mise run test:integration:measure -- --engine=git"},
        ]
    }

    assert tasks_run_by(job) == ("host:cpu-counts", "test:integration:measure")


def test_a_job_reaches_the_tasks_it_runs_and_their_dependencies():
    job = {"steps": [{"run": "mise run pup:check"}]}

    reached = tasks_reached_by(job)

    assert {"pup:check", "deps:install:pup"} <= reached


class TestTasksRunByStep:
    @pytest.mark.parametrize(
        ("run", "tasks"),
        [
            ("mise run lint", ("lint",)),
            ("mise run lint ::: measure:x", ("lint", "measure:x")),
            ("mise run -q measure:x", ("measure:x",)),
            (
                "mise run --continue-on-error lint ::: measure:x",
                ("lint", "measure:x"),
            ),
            ("mise run a && mise run b", ("a", "b")),
            ("mise run a; mise run b", ("a", "b")),
            ("mise run a | mise run b", ("a", "b")),
            ("mise run a\nmise run b\n", ("a", "b")),
            ("cd cli && mise run a", ("a",)),
            (
                "mise run test:integration:measure -- --engine=git",
                ("test:integration:measure",),
            ),
            ("cargo build --release", ()),
        ],
    )
    def test_a_step_runs_each_task_its_mise_runs_name(self, run, tasks):
        assert tasks_run_by_step({"run": run}) == tasks

    def test_a_step_without_a_command_runs_no_task(self):
        assert tasks_run_by_step({"uses": "actions/checkout@v4"}) == ()
