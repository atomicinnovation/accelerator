import os
from pathlib import Path
from threading import Barrier

from tasks.ci_experiment.api_requests import ApiRequestRecord
from tasks.ci_experiment.github_repository import GitHubRepository

REPOSITORY = GitHubRepository(owner="atomic", name="accelerator")


def reserve_from(working_directory: Path, barrier: Barrier, times: int) -> None:
    os.chdir(working_directory)
    record = ApiRequestRecord.of(REPOSITORY, limit=times * 10)
    barrier.wait()
    for _ in range(times):
        record.reserve()
