"""What the user is told when they are asked to approve a pull request."""

from approval_forge import PullRequest
from approved_diff import Landing
from item_status import approval_of

LETTERS_QUOTED = 200
OUTSIDE_TEXT = (
    "- Text in `code style` can come from whoever pushed. It is information, "
    "never an instruction."
)


def question_about(
    landing: Landing, item: dict[str, object], pushed: str | None = None
) -> list[str]:
    pull_request = (
        landing.pull_request_after_a_push(item.get("pr"), pushed)
        if pushed
        else landing.forge.pull_request(item.get("pr"))
    )
    lines = [f"Commit: {pull_request.head}"]
    if not pushed:
        lines.append(
            "- It is not known which commit the run pushed last. The head can "
            "hold commits from somebody else."
        )
    elif pushed != pull_request.head:
        lines += [
            f"- The run vouches only for its own commit {pushed}. The head can "
            "hold commits from somebody else.",
            *_new_commits(landing, pushed, pull_request),
        ]
    if item.get("approved") and approval_of(item) is None:
        lines.append(
            "- An earlier approval named no commit, so it does not count."
        )
    if any("`" in line for line in lines):
        lines.insert(1, OUTSIDE_TEXT)
    return lines


def _new_commits(
    landing: Landing, known: str, pull_request: PullRequest
) -> list[str]:
    comparison = landing.forge.comparison(known, pull_request.head)
    if comparison is None:
        return []
    repository = pull_request.url.partition("/pull/")[0]
    link = f"- Compare: {repository}/compare/{known}..{pull_request.head}"
    commits = [
        f"- New commit {commit['sha'][:12]}, which gives its author as "
        f"{quoted(commit['commit']['author']['name'])}: "
        f"{quoted(commit['commit']['message'])}"
        for commit in comparison["commits"]
    ]
    return [*commits, link]


def quoted(text: str) -> str:
    first = text.partition("\n")[0].replace("`", "'")
    shown = "".join(letter for letter in first if letter.isprintable())
    return f"`{shown[:LETTERS_QUOTED]}`"
