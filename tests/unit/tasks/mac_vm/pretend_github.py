"""A pretended GitHub that answers the words of `gh` as the real one did."""

import copy
import hashlib
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import unquote

from tests.unit.tasks.mac_vm.recorded import (
    MAINTAINER,
    RUN,
    activity,
    mac_vm_job,
    recorded,
    told_by_gh,
)

ROOT = "repos/atomicinnovation/accelerator"
SECRET = "U0VDUkVULW9uZS1qb2ItY29uZmlndXJhdGlvbg=="
BEGAN = datetime(2026, 12, 30, 16, 58, 44, tzinfo=UTC)
JOB_NUMBER = 7101
NOBODY = "0" * 40
SWITCH = "ACCELERATOR_MAC_VM_UNTIL"


def text_of(moment: datetime) -> str:
    return f"{moment:%Y-%m-%dT%H:%M:%SZ}"


class World:
    """Time that passes only when somebody waits, and what happens in it."""

    def __init__(self) -> None:
        self.passed = 0.0
        self._events: list[tuple[float, int, Callable[[], None]]] = []

    def now(self) -> datetime:
        return BEGAN + timedelta(seconds=20 + self.passed)

    def seconds(self) -> float:
        return 1000 + self.passed

    def at(self, second: float, event: Callable[[], None]) -> None:
        self._events.append((second, len(self._events), event))

    def in_(self, seconds: float, event: Callable[[], None]) -> None:
        self.at(self.passed + seconds, event)

    def wait(self, seconds: float) -> None:
        end = self.passed + seconds
        while due := [each for each in self._events if each[0] <= end]:
            first = min(due)
            self._events.remove(first)
            self.passed = max(self.passed, first[0])
            first[2]()
        self.passed = max(self.passed, end)


class PretendGitHub:
    def __init__(self, world: World) -> None:
        self.world = world
        self.run = recorded("run") | {"status": "in_progress"}
        self.pull_request = recorded("pull-request") | {"state": "open"}
        commit = self.run["head_sha"]
        self.pull_request["head"]["sha"] = commit
        self.activity = [
            activity("branch_creation", NOBODY, commit, MAINTAINER)
        ]
        self.jobs: list[dict[str, Any]] = [self.new_job()]
        self.runs = [self.run]
        self.runners: list[dict[str, Any]] = []
        self.busy: set[str] = set()
        self.variables: dict[str, str] = {}
        self.approval = "all_external_contributors"
        self.calls: list[tuple[str, str]] = []
        self.words: list[list[str]] = []
        self.before: dict[tuple[str, str], list[Callable[[], None]]] = {}
        self.instead: dict[tuple[str, str], tuple[int, bytes]] = {}
        self.silent = False
        self.each_takes = 0.0
        self.extra_labels: list[str] = []
        self.next_runner = 41
        self.registered: list[dict[str, Any]] = []

    def new_job(self, number: int = JOB_NUMBER, **changes: Any) -> Any:
        return mac_vm_job(
            id=number,
            run_id=RUN,
            steps=[],
            runner_id=0,
            runner_name="",
            created_at=text_of(BEGAN),
            started_at=text_of(BEGAN),
            **changes,
        )

    @property
    def job(self) -> dict[str, Any]:
        return self.jobs[0]

    def just_before(
        self, method: str, path: str, event: Callable[[], None], skip: int = 0
    ) -> None:
        """Let something happen just before GitHub answers a question."""
        nothing = [lambda: None] * skip
        self.before.setdefault((method, path), []).extend([*nothing, event])

    def take_the_job(self, runner: str | None = None) -> None:
        name = runner or self.registered[-1]["name"]
        self.job.update(status="in_progress", runner_id=41, runner_name=name)
        self.busy.add(name)

    def end_the_job(self, conclusion: str = "success", **changes: Any) -> None:
        name = self.job["runner_name"]
        self.runners = [each for each in self.runners if each["name"] != name]
        self.busy.discard(name)
        step = {"status": "completed", "conclusion": conclusion}
        steps = [
            {
                "name": "Set up job",
                "status": "completed",
                "conclusion": "success",
            },
            {"name": "Run unit tests", **step},
        ]
        self.job.update(
            {"status": "completed", "conclusion": conclusion, "steps": steps}
            | changes
        )

    def __call__(self, arguments, given=b"") -> tuple[int, bytes]:
        words = list(arguments)
        self.words.append(words)
        assert words[:4] == ["api", "--hostname", "github.com", "--include"]
        method = words[words.index("--method") + 1]
        path = words[-1].removeprefix(f"{ROOT}/")
        bare = path.partition("?")[0]
        self.calls.append((method, bare))
        self.world.wait(self.each_takes)
        for known, events in self.before.items():
            if known == (method, bare) and events:
                events.pop(0)()
        if self.silent:
            return 1, b""
        if (method, bare) in self.instead:
            return self.instead[method, bare]
        body = json.loads(given) if given else None
        status, document = self._answer(method, path, bare, body)
        if method == "GET" and status == "200 OK":
            return self._unless_it_is_known(words, document)
        code = 0 if status.startswith("2") else 1
        return code, told_by_gh(status, document)

    @staticmethod
    def _unless_it_is_known(words, document) -> tuple[int, bytes]:
        whole = hashlib.sha256(json.dumps(document).encode()).hexdigest()
        etag = f'W/"{whole}"'
        if f"If-None-Match: {etag}" in words:
            return 1, told_by_gh("304 Not Modified", etag=etag)
        return 0, told_by_gh("200 OK", document, etag)

    def _answer(self, method, path, bare, body) -> tuple[str, Any]:
        match bare.split("/"):
            case ["actions", "runs", *more]:
                return self._runs(path, more)
            case ["actions", "runners", *more]:
                return self._answer_about_runners(method, more, body)
            case ["actions", "variables", *name]:
                return self._variable(method, name, body)
            case ["actions", "jobs", number]:
                return _one(self.jobs, int(number))
            case ["actions", "permissions", _]:
                return "200 OK", {"approval_policy": self.approval}
            case ["pulls", _]:
                return "200 OK", self.pull_request
            case ["activity"]:
                reference = unquote(re.search(r"ref=([^&]+)", path)[1])
                is_its = reference.endswith(self.pull_request["head"]["ref"])
                return "200 OK", self.activity if is_its else []
        raise AssertionError(f"nobody knows {method} {path}")

    def _runs(self, path, more) -> tuple[str, Any]:
        match more:
            case []:
                wanted = re.search(r"status=(\w+)", path)
                found = [r for r in self.runs if r["status"] == wanted[1]]
                return _listed("workflow_runs", found)
            case [number, "jobs"]:
                its_own = [j for j in self.jobs if j["run_id"] == int(number)]
                return _listed("jobs", its_own)
            case [number]:
                return _one(self.runs, int(number))
        raise AssertionError(f"nobody knows {path}")

    def _answer_about_runners(self, method, more, body) -> tuple[str, Any]:
        match method, more:
            case "GET", []:
                return _listed("runners", self.runners)
            case "DELETE", [number]:
                return self._remove(int(number))
            case "POST", ["generate-jitconfig"]:
                return self._register(body)
        raise AssertionError(f"nobody knows {method} {more}")

    def _register(self, body) -> tuple[str, Any]:
        labels = [*body["labels"], *self.extra_labels]
        runner = {
            "id": self.next_runner,
            "name": body["name"],
            "os": "unknown",
            "status": "offline",
            "busy": False,
            "labels": [
                {"id": n, "name": label, "type": "custom"}
                for n, label in enumerate(labels)
            ],
        }
        self.next_runner += 1
        self.runners.append(runner)
        self.registered.append({**copy.deepcopy(runner), "asked": body})
        return "201 Created", {"runner": runner, "encoded_jit_config": SECRET}

    def _remove(self, number: int) -> tuple[str, Any]:
        for runner in self.runners:
            if runner["id"] == number:
                if runner["name"] in self.busy:
                    return "422 Unprocessable Entity", {"message": "busy"}
                self.runners.remove(runner)
                return "204 No Content", None
        return "404 Not Found", {"message": "Not Found"}

    def _variable(self, method, name, body) -> tuple[str, Any]:
        missing = "404 Not Found", {"message": "Not Found"}
        match method, name:
            case "POST", []:
                self.variables[body["name"]] = body["value"]
                return "201 Created", {}
            case _, [known] if known not in self.variables:
                return missing
            case "GET", [known]:
                value = self.variables[known]
                return "200 OK", {"name": known, "value": value}
            case "PATCH", [known]:
                self.variables[known] = body["value"]
                return "204 No Content", None
            case "DELETE", [known]:
                del self.variables[known]
                return "204 No Content", None
        raise AssertionError(f"nobody knows {method} {name}")


def _listed(key: str, items: list[Any]) -> tuple[str, Any]:
    return "200 OK", {"total_count": len(items), key: items}


def _one(items: list[Any], number: int) -> tuple[str, Any]:
    for item in items:
        if item["id"] == number:
            return "200 OK", item
    return "404 Not Found", {"message": "Not Found"}
