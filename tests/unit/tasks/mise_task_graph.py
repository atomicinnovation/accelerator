import functools
import json
import re
from collections.abc import Callable, Mapping

import tasks
from tasks.shared.build_measurement.task_graph import TaskGraph
from tasks.shared.build_measurement.wiring import mise_tasks_json
from tasks.shared.paths import REPO_ROOT

_MISE_RUN = re.compile(r"\bmise run (?:-\S+ )*(?P<task>[^\s;&|]+)")
_INVOKE_RUN = re.compile(r"^invoke (?P<name>\S+)")
_INVOCATION_SEPARATOR = re.compile(r"\n|&&|;|\|")
_MISE_RUN_INVOCATION = re.compile(r"\bmise run\s+(?P<rest>.*)")
_PARALLEL_TASKS = " ::: "


@functools.cache
def _mise_tasks() -> str:
    return mise_tasks_json(REPO_ROOT)


@functools.cache
def task_graph() -> TaskGraph:
    return TaskGraph.parse(_mise_tasks())


@functools.cache
def _run_lines() -> Mapping[str, tuple[str, ...]]:
    return {
        entry["name"]: tuple(entry["run"])
        for entry in json.loads(_mise_tasks())
    }


def invoke_body(task: str) -> Callable[..., object] | None:
    for line in _run_lines()[task]:
        if invocation := _INVOKE_RUN.match(line):
            return tasks.ns[invocation["name"]].body
    return None


def invoke_module(task: str) -> str | None:
    body = invoke_body(task)
    return None if body is None else body.__module__


@functools.cache
def _tasks_by_module() -> Mapping[str, frozenset[str]]:
    by_module: dict[str, set[str]] = {}
    for task in _run_lines():
        if (module := invoke_module(task)) is not None:
            by_module.setdefault(module, set()).add(task)
    return {module: frozenset(names) for module, names in by_module.items()}


def tasks_in_module(module: str) -> frozenset[str]:
    return _tasks_by_module().get(module, frozenset())


def tasks_run_by_step(step: Mapping) -> tuple[str, ...]:
    return tuple(run["task"] for run in _MISE_RUN.finditer(step.get("run", "")))


def tasks_run_by(job: Mapping) -> tuple[str, ...]:
    return tuple(
        task
        for step in job.get("steps", [])
        for task in tasks_run_by_step(step)
    )


def tasks_reached_by(job: Mapping) -> frozenset[str]:
    roots = tasks_run_by(job)
    graph = task_graph()
    return frozenset(roots).union(*(graph.closure(root) for root in roots))


def _tasks_of_invocation(invocation: str) -> tuple[str, ...]:
    if (mise_run := _MISE_RUN_INVOCATION.search(invocation)) is None:
        return ()
    words = mise_run["rest"].split()
    while words and words[0].startswith("-"):
        words.pop(0)
    return tuple(
        group.split()[0]
        for group in " ".join(words).split(_PARALLEL_TASKS)
        if group.strip()
    )


def tasks_named_by_step(run: str) -> tuple[str, ...]:
    return tuple(
        task
        for invocation in _INVOCATION_SEPARATOR.split(run)
        for task in _tasks_of_invocation(invocation)
    )
