import dataclasses
import json
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

import yaml

from tasks.ci_experiment.cache_actions import CACHE_ACTIONS, is_cache_step
from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.ci_experiment.workflow import Step
from tasks.mac_vm import allowed
from tests.unit.tasks.workflow_model import steps_of, workflow_paths

GITHUBS_LABELS = ("ubuntu-", "macos-")
LONGEST_MINUTES = 60
_MATRIX_OS = re.compile(r"\$\{\{ matrix\.os \}\}")
_MATRIX_OS_SUBSTITUTED = re.compile(
    r"\$\{\{ matrix\.os == '(?P<os>[^']+)' && '(?P<instead>[^']+)'"
    r" \|\| matrix\.os \}\}"
)
_SECRET_OTHER_THAN_THE_JOB_TOKEN = re.compile(
    r"\bsecrets\b(?!\.GITHUB_TOKEN\b)", re.IGNORECASE
)


@dataclasses.dataclass(frozen=True)
class Finding:
    job: str
    what: str


def label_of(job: allowed.MacVmJob) -> str:
    return f"{MAC_VM_LABEL_PREFIX}${{{{ github.run_id }}}}-{job.name}"


def condition_of(job: allowed.MacVmJob) -> str:
    return (
        "github.event_name == 'pull_request'"
        " && github.event.pull_request.head.repo.full_name"
        " == github.repository"
        " && github.run_attempt == 1"
        f" && needs.choose-mac.outputs.{job.name} == 'mac'"
    )


_LISTED = {job.id: job for job in allowed.LONGEST_FIRST}
_LISTED_IN = Path(allowed.WORKFLOW).name


def _systems_of(job: Mapping) -> list[object]:
    matrix = (job.get("strategy") or {}).get("matrix")
    if not isinstance(matrix, Mapping):
        return [matrix]
    systems = matrix.get("os", [])
    included = matrix.get("include", [])
    if not isinstance(systems, list) or not isinstance(included, list):
        return [systems, included]
    return [*systems, *(each.get("os") for each in included if "os" in each)]


def labels_within_reach(job: Mapping) -> list[object]:
    """Resolve the known expressions. Any other text stays as it is."""
    runs_on = job.get("runs-on")
    labels = runs_on if isinstance(runs_on, list) else [runs_on]
    reached: list[object] = []
    for label in labels:
        if _MATRIX_OS.fullmatch(str(label)):
            reached += _systems_of(job)
        elif form := _MATRIX_OS_SUBSTITUTED.fullmatch(str(label)):
            reached += [form["instead"], *_systems_of(job)]
        else:
            reached.append(label)
    return reached


def _is_one_of_githubs(label: object) -> bool:
    return (
        isinstance(label, str)
        and label.startswith(GITHUBS_LABELS)
        and "${{" not in label
    )


def _names_a_secret(value: object) -> bool:
    return bool(_SECRET_OTHER_THAN_THE_JOB_TOKEN.search(json.dumps(value)))


def _caching_step_that_may_save(job: Mapping) -> Iterator[str]:
    for definition in steps_of(job):
        step = Step(definition)
        if not is_cache_step(step):
            continue
        known = CACHE_ACTIONS.get(step.action or "")
        if known is None or known.saves_in(step):
            yield step.name


def _wrong_places(listed: allowed.MacVmJob, job: Mapping) -> Iterator[str]:
    if job.get("runs-on") != label_of(listed):
        yield "does not ask for the one label of its run and job"
    if " ".join(str(job.get("if")).split()) != condition_of(listed):
        yield "can run on another event, branch, attempt or choice"
    if "strategy" in job:
        yield "has a matrix"
    limit = job.get("timeout-minutes")
    if type(limit) is not int or not 0 < limit <= LONGEST_MINUTES:
        yield "has no time limit of at most 60 minutes"


def _wrong_rights(workflow: Mapping, job: Mapping) -> Iterator[str]:
    if "environment" in job:
        yield "has an environment"
    if _names_a_secret(job) or _names_a_secret(workflow.get("env")):
        yield "holds a secret other than the job token"
    if job.get("permissions") != {"contents": "read"}:
        yield "has a right other than contents: read"
    if job.get("cache-mode") != "read":
        yield "does not declare cache-mode: read"
    for step in _caching_step_that_may_save(job):
        yield f"may save a cache in {step!r}"
    if any("artifact" in step.get("uses", "") for step in steps_of(job)):
        yield "hands off an artifact"


def mac_vm_findings(file: str, workflow: Mapping) -> list[Finding]:
    findings: list[Finding] = []
    for job_id, job in workflow["jobs"].items():
        strange = [
            label
            for label in labels_within_reach(job)
            if not _is_one_of_githubs(label)
        ]
        if file == _LISTED_IN and job_id in _LISTED:
            findings += [
                Finding(job_id, fault)
                for fault in (
                    *_wrong_places(_LISTED[job_id], job),
                    *_wrong_rights(workflow, job),
                )
            ]
        elif strange:
            findings.append(
                Finding(job_id, f"may ask for a runner like {strange[0]!r}")
            )
    return findings


def workflows_in(directory: Path) -> dict[str, Mapping]:
    return {
        path.name: yaml.safe_load(path.read_text())
        for path in workflow_paths(directory)
    }
