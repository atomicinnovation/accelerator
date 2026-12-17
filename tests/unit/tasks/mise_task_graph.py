import functools
import json
import re
from collections.abc import Mapping

import tasks
from tasks.shared.build_measurement.task_graph import TaskGraph
from tasks.shared.build_measurement.wiring import mise_tasks_json
from tasks.shared.paths import REPO_ROOT

_MISE_RUN = re.compile(r"\bmise run (?P<task>[^\s;&|]+)")
_INVOKE_RUN = re.compile(r"^invoke (?P<name>\S+)")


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


def invoke_module(task: str) -> str | None:
    for line in _run_lines()[task]:
        if invocation := _INVOKE_RUN.match(line):
            return tasks.ns[invocation["name"]].body.__module__
    return None


def tasks_run_by(job: Mapping) -> tuple[str, ...]:
    return tuple(
        run["task"]
        for step in job.get("steps", [])
        for run in _MISE_RUN.finditer(step.get("run", ""))
    )


def tasks_reached_by(job: Mapping) -> frozenset[str]:
    roots = tasks_run_by(job)
    graph = task_graph()
    return frozenset(roots).union(*(graph.closure(root) for root in roots))
