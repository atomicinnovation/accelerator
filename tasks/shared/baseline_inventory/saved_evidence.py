import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    UnreadableSavedEvidenceError,
)
from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    run_and_attempt,
)
from tasks.shared.ci_timing.copy_source import attempt_directory_name

CONTENDING_RUNS: Final = PurePosixPath("contending-runs")
_JOBS_PAGES: Final = "jobs.json"
_REMEDY: Final = (
    "save the contending run's jobs pages again, through the operator "
    "script's reopened root"
)


def contending_jobs_path(run: AttemptId) -> PurePosixPath:
    run_id, attempt = run_and_attempt(run)
    return (
        CONTENDING_RUNS
        / str(run_id)
        / attempt_directory_name(attempt)
        / _JOBS_PAGES
    )


def contending_jobs_request(run: AttemptId) -> str:
    return f"jobs of {run}"


def _jobs_of(pages: object) -> tuple[ApiJob, ...]:
    if not isinstance(pages, list):
        message = "the jobs pages are not a list of pages"
        raise TypeError(message)
    return tuple(
        ApiJob.from_api(entry) for page in pages for entry in page["jobs"]
    )


def read_contending_jobs(root: Path, run: AttemptId) -> tuple[ApiJob, ...]:
    path = root / contending_jobs_path(run)
    try:
        return _jobs_of(json.loads(path.read_bytes()))
    except OSError as error:
        raise UnreadableSavedEvidenceError(
            f"the jobs pages of contending run {run}, {path}, could not be "
            f"read: {error.strerror}; {_REMEDY}"
        ) from error
    except (ValueError, KeyError, TypeError) as error:
        raise UnreadableSavedEvidenceError(
            f"the jobs pages of contending run {run}, {path}, are not "
            f"readable jobs pages: {error!r}; {_REMEDY}"
        ) from error


@dataclass(frozen=True, slots=True)
class SavedEvidence:
    contending_jobs: Mapping[AttemptId, tuple[ApiJob, ...]]


def read_saved_evidence(root: Path, choices: RecordedChoices) -> SavedEvidence:
    return SavedEvidence(
        contending_jobs={
            contending.run: read_contending_jobs(root, contending.run)
            for contending in choices.contending_runs
        }
    )
