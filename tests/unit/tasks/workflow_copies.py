from pathlib import Path
from typing import Any

from tasks.ci_experiment.workflow import Workflow
from tests.unit.tasks.workflow_model import workflow_paths

REPO_ROOT = Path(__file__).resolve().parents[3]

type Workflows = dict[str, Workflow]


def repository_workflows() -> Workflows:
    return {
        path.name: Workflow.load(path.read_text())
        for path in workflow_paths(REPO_ROOT / ".github/workflows")
    }


def job_in(workflows: Workflows, file_name: str, job_id: str) -> dict[str, Any]:
    return workflows[file_name].document["jobs"][job_id]


def step_using(job: dict[str, Any], action: str) -> dict[str, Any]:
    return next(
        step
        for step in job["steps"]
        if step.get("uses", "").startswith(f"{action}@")
    )
