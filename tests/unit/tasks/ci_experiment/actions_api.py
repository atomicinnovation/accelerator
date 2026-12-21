"""Raw GitHub Actions records, and a fake API answering from them."""

import base64
import json
import re
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

REPOSITORY = "atomicinnovation/accelerator"
EXPERIMENT_PATH = ".github/workflows/ci-experiment.yml"
PAGE_SIZE = 100

_RUNS = re.compile(r"repos/[^/]+/[^/]+/actions/runs")
_RUN = re.compile(r"repos/[^/]+/[^/]+/actions/runs/(?P<run>[0-9]+)")
_JOBS = re.compile(r"repos/[^/]+/[^/]+/actions/runs/(?P<run>[0-9]+)/jobs")
_CONTENTS = re.compile(r"repos/[^/]+/[^/]+/contents/(?P<path>.+)")
_ANNOTATIONS = re.compile(
    r"repos/[^/]+/[^/]+/check-runs/(?P<job>[0-9]+)/annotations"
)


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def run_record(
    run_id: int,
    status: str,
    created_at: datetime,
    *,
    updated_at: datetime | None = None,
    branch: str = "main",
    path: str = ".github/workflows/main.yml",
    event: str = "push",
    head_repository: str = REPOSITORY,
    head_sha: str | None = None,
    conclusion: str = "success",
) -> dict[str, object]:
    return {
        "id": run_id,
        "status": status,
        "conclusion": None if status != "completed" else conclusion,
        "event": event,
        "path": path,
        "head_branch": branch,
        "head_sha": head_sha or f"{run_id:040x}",
        "head_repository": {"full_name": head_repository},
        "created_at": stamp(created_at),
        "updated_at": stamp(updated_at or created_at),
    }


def experiment_run_record(
    run_id: int,
    status: str,
    created_at: datetime,
    *,
    branch: str = "ci-experiment/aa-check/baseline/1",
    updated_at: datetime | None = None,
    conclusion: str = "success",
) -> dict[str, object]:
    return run_record(
        run_id,
        status,
        created_at,
        updated_at=updated_at,
        branch=branch,
        path=EXPERIMENT_PATH,
        conclusion=conclusion,
    )


def job_record(
    status: str,
    labels: Sequence[str],
    created_at: datetime,
    *,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
    name: str = "a job",
    job_id: int = 1,
    conclusion: str | None = None,
) -> dict[str, object]:
    return {
        "id": job_id,
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "labels": list(labels),
        "created_at": stamp(created_at),
        "started_at": started_at and stamp(started_at),
        "completed_at": completed_at and stamp(completed_at),
    }


class FakeActionsApi:
    """Answers ``gh api`` requests from runs, their jobs and workflows."""

    def __init__(
        self,
        runs: Sequence[dict[str, object]] = (),
        jobs: dict[int, list[dict[str, object]]] | None = None,
        workflows: dict[str, str] | None = None,
        failing: str | None = None,
        annotations: dict[int, list[dict[str, object]]] | None = None,
        answers: dict[str, object] | None = None,
    ) -> None:
        self.runs = list(runs)
        self.jobs = jobs or {}
        self.workflows = workflows or {}
        self.failing = failing
        self.annotations = annotations or {}
        self.answers = answers or {}
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str]) -> str:
        from tasks.ci_experiment.gh import gh_failure

        answer = self.answer(argv)
        if answer is None:
            raise gh_failure(
                " ".join(["gh", *argv]), 1, "gh: Not Found (HTTP 404)"
            )
        return answer

    def answer(self, argv: Sequence[str]) -> str | None:
        self.calls.append(list(argv))
        address = urlsplit(argv[-1])
        query = {
            key: values[0] for key, values in parse_qs(address.query).items()
        }
        if self.failing and self.failing in address.path:
            return None
        page = int(query.get("page", "1"))
        if address.path in self.answers:
            return json.dumps(self.answers[address.path])
        if annotated := _ANNOTATIONS.fullmatch(address.path):
            listed = self.annotations.get(int(annotated["job"]), [])
            return json.dumps(_page(listed, page))
        if single := _RUN.fullmatch(address.path):
            run = next(
                (run for run in self.runs if run["id"] == int(single["run"])),
                None,
            )
            return None if run is None else json.dumps(run)
        if jobs := _JOBS.fullmatch(address.path):
            listed = self.jobs.get(int(jobs["run"]), [])
            return json.dumps({"jobs": _page(listed, page)})
        if _RUNS.fullmatch(address.path):
            return json.dumps(
                {"workflow_runs": _page(self._runs_matching(query), page)}
            )
        if (contents := _CONTENTS.fullmatch(address.path)) and contents[
            "path"
        ] == EXPERIMENT_PATH:
            text = self.workflows.get(query.get("ref", ""))
            if text is None:
                return None
            encoded = base64.encodebytes(text.encode()).decode()
            return json.dumps({"content": encoded, "encoding": "base64"})
        return None

    def _runs_matching(self, query: dict[str, str]) -> list[dict[str, object]]:
        runs = self.runs
        for field, key in (
            ("status", "status"),
            ("branch", "head_branch"),
            ("event", "event"),
        ):
            if field in query:
                runs = [run for run in runs if run[key] == query[field]]
        if "created" in query:
            since = query["created"].removeprefix(">=")
            runs = [run for run in runs if str(run["created_at"]) >= since]
        return runs

    def save(self, path: Path) -> None:
        path.write_text(
            json.dumps(
                {
                    "runs": self.runs,
                    "jobs": {str(run): jobs for run, jobs in self.jobs.items()},
                    "workflows": self.workflows,
                    "failing": self.failing,
                    "annotations": {
                        str(job): listed
                        for job, listed in self.annotations.items()
                    },
                    "answers": self.answers,
                }
            )
        )

    @classmethod
    def load(cls, path: Path) -> FakeActionsApi:
        saved = json.loads(path.read_text())
        return cls(
            saved["runs"],
            {int(run): jobs for run, jobs in saved["jobs"].items()},
            saved["workflows"],
            saved["failing"],
            {int(job): listed for job, listed in saved["annotations"].items()},
            saved["answers"],
        )


def _page(
    records: list[dict[str, object]], page: int
) -> list[dict[str, object]]:
    return records[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]


_FAKE_GH = """\
#!{python}
import sys
from pathlib import Path

sys.path.insert(0, {root!r})
from tests.unit.tasks.ci_experiment.actions_api import FakeActionsApi

here = Path(__file__).parent
api = FakeActionsApi.load(here / "actions.json")
with (here / "calls.log").open("a") as calls:
    calls.write(" ".join(sys.argv[1:]) + "\\n")
answer = api.answer(sys.argv[1:]) if sys.argv[1:2] == ["api"] else None
if answer is None:
    sys.stderr.write("gh: Not Found (HTTP 404)\\n")
    sys.exit(1)
sys.stdout.write(answer)
"""


def fake_gh_on_path(directory: Path, api: FakeActionsApi) -> Path:
    """Write a ``gh`` executable answering from ``api`` into ``directory``."""
    directory.mkdir(parents=True, exist_ok=True)
    api.save(directory / "actions.json")
    script = directory / "gh"
    root = str(Path(__file__).resolve().parents[4])
    script.write_text(_FAKE_GH.format(python=sys.executable, root=root))
    script.chmod(0o755)
    return directory
