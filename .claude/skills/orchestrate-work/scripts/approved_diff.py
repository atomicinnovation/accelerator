"""The diff that an approval covers, and whether a pull request still has it."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from approval_forge import GitHub, PullRequest

SECONDS_BETWEEN_READS = 10
READS_AFTER_A_PUSH = 6


@dataclass(frozen=True)
class Landing:
    run_dir: Path
    key: str
    forge: GitHub
    wait: Callable[[float], None]

    def pull_request_after_a_push(
        self, number: object, commit: str
    ) -> PullRequest:
        pull_request = self.forge.pull_request(number)
        for _ in range(READS_AFTER_A_PUSH - 1):
            if pull_request.head == commit:
                break
            self.wait(SECONDS_BETWEEN_READS)
            pull_request = self.forge.pull_request(number)
        return pull_request
