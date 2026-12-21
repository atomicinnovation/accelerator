import dataclasses
import re
from typing import Self, override

from .refusals import ChangeRequiredError

_GITHUB_REMOTE = re.compile(
    r"(?:git@github\.com:|(?:ssh://git@|https://)github\.com/)"
    r"(?P<owner>[\w.-]+)/(?P<name>[\w.-]+?)(?:\.git)?/?"
)


class NotAGitHubRemoteError(ChangeRequiredError):
    def __init__(self, url: str) -> None:
        super().__init__(
            f"the origin remote {url!r} names no GitHub repository; "
            "experiments push to a repository on github.com"
        )


@dataclasses.dataclass(frozen=True)
class GitHubRepository:
    owner: str
    name: str

    @classmethod
    def from_remote_url(cls, url: str) -> Self:
        remote = _GITHUB_REMOTE.fullmatch(url)
        if remote is None:
            raise NotAGitHubRemoteError(url)
        return cls(owner=remote["owner"], name=remote["name"])

    @override
    def __str__(self) -> str:
        return f"{self.owner}/{self.name}"
