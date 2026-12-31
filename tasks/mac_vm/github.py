import json
import subprocess
from collections.abc import Callable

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
