import os
from datetime import datetime
from pathlib import Path
from threading import Barrier

from tasks.ci_experiment.api_requests import (
    ApiRequestFile,
    ApiRequestRecord,
)
from tasks.ci_experiment.github_repository import GitHubRepository

REPOSITORY = GitHubRepository(owner="atomic", name="accelerator")


def reserve_from(working_directory: Path, barrier: Barrier, times: int) -> None:
    os.chdir(working_directory)
    record = ApiRequestRecord.of(REPOSITORY, limit=times * 10)
    barrier.wait()
    for _ in range(times):
        record.reserve()


def reserve_in_file_at(
    path: Path, moment: datetime, barrier: Barrier, times: int
) -> None:
    record = ApiRequestRecord(ApiRequestFile(path), now=lambda: moment)
    barrier.wait()
    for _ in range(times):
        record.reserve()
