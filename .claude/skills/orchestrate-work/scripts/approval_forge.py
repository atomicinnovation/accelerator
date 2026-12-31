"""What GitHub says about a pull request that an approval is about."""

import json
import re
import subprocess
from dataclasses import dataclass
from urllib.parse import quote

from diff_fingerprint import IncomparableError

DIFF = "application/vnd.github.diff"
JSON = "application/vnd.github+json"
ESCAPES_ALLOWED = "--allow-escape-sequences"
FILES_LISTED_AT_MOST = 300
NOT_FOUND = 404
REFUSALS_OF_A_COMPARISON = {NOT_FOUND, 406, 422}
VIEW_FIELDS = "headRefOid,baseRefName,changedFiles,additions,deletions,url"


class ForgeError(OSError):
    pass


class RefusedComparisonError(IncomparableError):
    def __init__(self, status: int) -> None:
        super().__init__(f"GitHub refuses the comparison (HTTP {status})")
        self.status = status


@dataclass(frozen=True)
class PullRequest:
    head: str
    base: str
    size: tuple[int, int, int]
    url: str


class GitHub:
    def pull_request(self, number: object) -> PullRequest:
        if not re.fullmatch(r"[0-9]+", str(number)):
            raise ForgeError(f"not a pull request number: {number}")
        answer = _json_from(["pr", "view", str(number), "--json", VIEW_FIELDS])
        return PullRequest(
            head=answer["headRefOid"],
            base=answer["baseRefName"],
            size=(
                answer["changedFiles"],
                answer["additions"],
                answer["deletions"],
            ),
            url=answer["url"],
        )

    def diff(self, base: str, commit: str) -> bytes:
        return _output_of(_comparison(_branch(base), commit, DIFF))

    def listed_size(
        self, base: str, commit: str
    ) -> tuple[int, int, int] | None:
        files = _json_from(_comparison(_branch(base), commit, JSON))["files"]
        if len(files) >= FILES_LISTED_AT_MOST:
            return None
        return (
            len(files),
            sum(file["additions"] for file in files),
            sum(file["deletions"] for file in files),
        )

    def comparison(self, old: str, new: str) -> dict | None:
        try:
            return _json_from(_comparison(old, new, JSON))
        except RefusedComparisonError as refusal:
            if refusal.status == NOT_FOUND:
                return None
            raise


def _branch(name: str) -> str:
    return quote(f"refs/heads/{name}", safe="")


def _comparison(old: str, new: str, media_type: str) -> list[str]:
    return [
        "api",
        "--header",
        f"Accept: {media_type}",
        f"repos/{{owner}}/{{repo}}/compare/{old}...{new}",
    ]


def _json_from(arguments: list[str]) -> dict:
    try:
        return json.loads(_output_of(arguments))
    except json.JSONDecodeError as error:
        raise ForgeError(f"gh gave no JSON: {error}") from error


def _output_of(arguments: list[str]) -> bytes:
    result = _run(arguments)
    if result.returncode and ESCAPES_ALLOWED.encode() in result.stderr:
        result = _run([*arguments, ESCAPES_ALLOWED])
    if result.returncode:
        raise _error_from(result.stderr.decode(errors="replace").strip())
    return result.stdout


def _run(arguments: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["gh", *arguments], capture_output=True, check=False)


def _error_from(message: str) -> Exception:
    status = re.search(r"\(HTTP (\d{3})\)", message)
    if status and int(status.group(1)) in REFUSALS_OF_A_COMPARISON:
        return RefusedComparisonError(int(status.group(1)))
    return ForgeError(message or "gh failed and gave no reason")
