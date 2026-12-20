import io
import re
import zipfile
from collections.abc import Sequence

from tasks.shared.ci_timing.api_resources import ApiJob

_JOB_LOG_ENTRY = re.compile(r"(?P<ordinal>\d+)_(?P<name>[^/]+)\.txt")


def sanitised_job_name(name: str) -> str:
    return name.replace("/", "_")


def job_log_in(
    archive: bytes, job: ApiJob, jobs: Sequence[ApiJob]
) -> str | None:
    namesakes = sorted(
        other.job_id
        for other in jobs
        if other.ran
        and other.run_attempt == job.run_attempt
        and sanitised_job_name(other.name) == sanitised_job_name(job.name)
    )
    if job.job_id not in namesakes:
        return None
    with zipfile.ZipFile(io.BytesIO(archive)) as logs:
        entries = sorted(
            (int(match["ordinal"]), entry)
            for entry in logs.namelist()
            if (match := _JOB_LOG_ENTRY.fullmatch(entry))
            and match["name"] == sanitised_job_name(job.name)
        )
        position = namesakes.index(job.job_id)
        if position >= len(entries):
            return None
        return logs.read(entries[position][1]).decode("utf-8")
