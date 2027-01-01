import json
import os
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from .answers import found_at

type Asker = Callable[[str, str], list[object]]
_ANSWER_SECONDS = 60


class GitHubError(Exception):
    pass


def ask_for_all(path: str, key: str) -> list[object]:
    """Read every page of a list. An error never carries GitHub's own text."""
    try:
        answer = subprocess.run(
            ["gh", "api", "--paginate", "--slurp", path],
            check=True,
            capture_output=True,
            timeout=_ANSWER_SECONDS,
        ).stdout
        pages = json.loads(answer)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise GitHubError(type(error).__name__) from None
    if not isinstance(pages, list):
        raise GitHubError("the answer has another shape")
    items: list[object] = []
    for page in pages:
        listed = found_at(page, key)
        if not isinstance(listed, list):
            raise GitHubError("the answer has another shape")
        items.extend(listed)
    return items


type Gh = Callable[[Sequence[str], bytes], tuple[int, bytes]]
_REGISTRAR_WAITS = 20.0
_STEERING = frozenset(
    {
        *("GH_HOST", "GH_REPO", "GH_DEBUG", "DEBUG"),
        *("GH_FORCE_TTY", "CLICOLOR_FORCE"),
    }
)
_FIRST_LINE = re.compile(rb"HTTP/[0-9.]+ ([1-5][0-9]{2}) [^\r\n]*\r?\n")
_MOST_KEPT = 200
_UNREADABLE = (RecursionError, ValueError)


def run_gh(
    arguments: Sequence[str],
    given: bytes = b"",
    seconds: float = _REGISTRAR_WAITS,
) -> tuple[int, bytes]:
    """Run `gh` out of the reach of a Ctrl-C, and drop its error text."""
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in _STEERING
    }
    try:
        done = subprocess.run(
            ["gh", *arguments],
            input=given,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=environment,
            timeout=seconds,
            start_new_session=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise GitHubError(type(error).__name__) from None
    return done.returncode, done.stdout


@dataclass(frozen=True)
class Reply:
    status: int
    etag: str | None = field(repr=False)
    body: bytes = field(repr=False)

    @property
    def document(self) -> object:
        try:
            return json.loads(self.body)
        except _UNREADABLE:
            raise GitHubError("the answer cannot be read") from None


def _etag_in(headers: bytes) -> str | None:
    for line in headers.splitlines():
        name, _, value = line.partition(b":")
        if name.lower() == b"etag":
            return value.strip().decode("ascii", "replace")
    return None


def _reply_in(told: bytes) -> Reply:
    first = _FIRST_LINE.match(told)
    headers, end, body = told.partition(b"\r\n\r\n")
    if first is None or not end:
        raise GitHubError("the answer has another shape")
    return Reply(int(first[1]), _etag_in(headers), body)


class GitHub:
    """Asks GitHub through `gh`, which alone knows the sign-in."""

    def __init__(self, gh: Gh = run_gh) -> None:
        self._gh = gh
        self._last: dict[str, Reply] = {}

    @property
    def kept(self) -> int:
        return len(self._last)

    def _ask(self, *words: str, given: bytes = b"") -> Reply:
        code, told = self._gh(
            ["api", "--hostname", "github.com", "--include", *words], given
        )
        reply = _reply_in(told)
        if (code == 0) != (reply.status < 300):
            raise GitHubError("the answer and its exit code differ")
        return reply

    def read(self, path: str) -> object:
        reply = self._ask("--method", "GET", path)
        if reply.status != 200:
            raise GitHubError(f"the answer has the status {reply.status}")
        return reply.document

    def find(self, path: str) -> object | None:
        reply = self._ask("--method", "GET", path)
        if reply.status == 404:
            return None
        if reply.status != 200:
            raise GitHubError(f"the answer has the status {reply.status}")
        return reply.document

    def read_if_changed(self, path: str) -> object:
        """Ask for changes only, which costs nothing of the hourly limit."""
        last = self._last.get(path)
        condition = (
            ("--header", f"If-None-Match: {last.etag}")
            if last and last.etag
            else ()
        )
        reply = self._ask("--method", "GET", *condition, path)
        if last and reply.status == 304:
            return last.document
        if reply.status != 200:
            raise GitHubError(f"the answer has the status {reply.status}")
        document = reply.document
        if len(self._last) >= _MOST_KEPT:
            self._last.clear()
        self._last[path] = reply
        return document

    def change(
        self, method: str, path: str, body: dict[str, object] | None = None
    ) -> Reply:
        if body is None:
            return self._ask("--method", method, path)
        given = json.dumps(body).encode()
        return self._ask("--method", method, "--input", "-", path, given=given)
