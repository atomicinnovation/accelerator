from collections.abc import Callable

import pytest
from invoke import Collection, Context, Program, task

import tasks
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
