import dataclasses

from tasks.shared.paths import REPO_ROOT

from .api_requests import ApiRequestRecord, CountedGh
from .gh import run_gh
from .github_repository import GitHubRepository
from .vcs import JjExperimentRepository


@dataclasses.dataclass(frozen=True)
class LiveHarness:
    repository: JjExperimentRepository
    github: GitHubRepository
    request_record: ApiRequestRecord
    gh: CountedGh


def live_harness() -> LiveHarness:
    repository = JjExperimentRepository(REPO_ROOT)
    github = repository.origin()
    record = ApiRequestRecord.of(github)
    return LiveHarness(repository, github, record, CountedGh(record, run_gh))
