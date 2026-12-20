import pytest

from tasks.ci_experiment.github_repository import (
    GitHubRepository,
    NotAGitHubRemoteError,
)
from tasks.ci_experiment.refusals import ChangeRequiredError


@pytest.mark.parametrize(
    "url",
    [
        "git@github.com:atomic/accelerator.git",
        "git@github.com:atomic/accelerator",
        "ssh://git@github.com/atomic/accelerator.git",
        "https://github.com/atomic/accelerator.git",
        "https://github.com/atomic/accelerator",
        "https://github.com/atomic/accelerator/",
    ],
)
def test_ssh_and_https_github_urls_name_the_same_repository(url):
    repository = GitHubRepository.from_remote_url(url)

    assert repository == GitHubRepository(owner="atomic", name="accelerator")
    assert str(repository) == "atomic/accelerator"


@pytest.mark.parametrize(
    "url",
    [
        "https://gitlab.com/atomic/accelerator.git",
        "git@github.com:atomic.git",
        "https://github.com/atomic/accelerator/extra",
        "/srv/git/accelerator.git",
        "",
    ],
)
def test_a_url_that_names_no_github_repository_is_refused(url):
    with pytest.raises(NotAGitHubRemoteError) as refused:
        GitHubRepository.from_remote_url(url)

    assert isinstance(refused.value, ChangeRequiredError)
    assert repr(url) in str(refused.value)
