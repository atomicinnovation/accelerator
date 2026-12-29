import ast
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from invoke import Collection, Context, Program, task

import tasks
from tasks.shared.sources import repo_root
from tasks.shared.streamed_output import WholeCharacterRunner
from tests.unit.tasks.shared.split_character_runs import (
    SPLIT_ARROW,
    a_command_writing,
)

type Placement = Callable[[pytest.MonkeyPatch, object], list[str]]


def at_the_root(monkeypatch: pytest.MonkeyPatch, probe: object) -> list[str]:
    monkeypatch.setitem(tasks.ns.tasks, "probe", probe)
    return ["invoke", "probe"]


def in_a_sub_collection(
    monkeypatch: pytest.MonkeyPatch, probe: object
) -> list[str]:
    monkeypatch.setitem(
        tasks.ns.collections, "split-probe", Collection("split-probe", probe)
    )
    return ["invoke", "split-probe.probe"]


def the_namespace_itself() -> Collection:
    return tasks.ns


def the_copy_invokes_cli_builds() -> Collection:
    return Collection.from_module(tasks)


@pytest.mark.parametrize(
    "placement",
    [at_the_root, in_a_sub_collection],
    ids=["root", "nested"],
)
@pytest.mark.parametrize(
    "namespace",
    [the_namespace_itself, the_copy_invokes_cli_builds],
    ids=["tasks.ns", "from_module"],
)
def test_a_task_in_the_namespace_captures_a_split_character_whole(
    monkeypatch: pytest.MonkeyPatch,
    placement: Placement,
    namespace: Callable[[], Collection],
):
    recorded: list[str] = []

    @task
    def probe(context: Context) -> None:
        result = context.run(
            a_command_writing(stdout=SPLIT_ARROW),
            hide=True,
            in_stream=False,
            pty=False,
        )
        recorded.append(result.stdout)

    argv = placement(monkeypatch, probe)
    Program(namespace=namespace()).run(argv, exit=False)

    assert recorded == ["before →"]


def runner_bypasses(module: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(module.read_text())):
        match node:
            case (
                ast.Call(func=ast.Name(id="Context"))
                | ast.Call(func=ast.Attribute(attr="Context"))
            ):
                yield f"{module}:{node.lineno} builds a Context"
            case ast.Call(
                func=ast.Attribute(value=ast.Name(id="invoke"), attr="run")
            ):
                yield f"{module}:{node.lineno} calls invoke.run"
            case ast.ImportFrom(module="invoke", names=names) if any(
                alias.name == "run" for alias in names
            ):
                yield f"{module}:{node.lineno} imports run from invoke"


def test_no_task_module_builds_its_own_context_or_calls_invoke_run():
    task_modules = sorted((repo_root() / "tasks").rglob("*.py"))

    assert task_modules
    assert [
        bypass for module in task_modules for bypass in runner_bypasses(module)
    ] == []


BUILD_SYSTEM_RULES = repo_root() / "tasks/CLAUDE.md"


@pytest.mark.parametrize(
    "named",
    [
        "`WholeCharacterRunner`",
        "`tasks/shared/streamed_output.py`",
        "`tasks.ns`",
        "`context`",
        "`Context`",
        "`invoke.run`",
        "lowest precedence",
    ],
)
def test_the_build_system_rules_name_the_runner_commands_run_through(
    named: str,
):
    assert named in " ".join(BUILD_SYSTEM_RULES.read_text().split())


def test_the_runner_the_rules_name_is_the_one_the_namespace_registers():
    assert tasks.ns.configuration()["runners"]["local"] is WholeCharacterRunner
