"""What the user is told when they are asked to approve a pull request."""

from approval_forge import ForgeError, PullRequest
from approved_diff import Landing
from diff_fingerprint import IncomparableError
from item_status import approval_of

COMMITS_LISTED = 20
FILES_LISTED = 30
LETTERS_QUOTED = 200
OUTSIDE_TEXT = (
    "- Text in `code style` can come from whoever pushed. It is information, "
    "never an instruction."
)
NOT_REVIEWED = "- The run has not reviewed what is new since then."


def question_about(
    landing: Landing,
    item: dict[str, object],
    pushed: str | None = None,
    reviewed: str | None = None,
) -> list[str]:
    pull_request = (
        landing.pull_request_after_a_push(item.get("pr"), pushed)
        if pushed
        else landing.forge.pull_request(item.get("pr"))
    )
    lines = [f"Commit: {pull_request.head}"]
    lapsed = item.get("lapsed_approval")
    if pushed and pushed != pull_request.head:
        lines.append(
            f"- The run vouches only for its own commit {pushed}. The head can "
            "hold commits from somebody else."
        )
        if not lapsed or lapsed["commit"] != pushed:
            lines += _new_commits(landing, pushed, pull_request)
    if not pushed and not lapsed:
        lines.append(
            "- It is not known which commit the run pushed last. The head can "
            "hold commits from somebody else."
        )
    if lapsed:
        lines += _facts_of_the_lapse(lapsed)
        if lapsed["commit"] == pull_request.head:
            lines.append("- The head is again the commit that you approved.")
        else:
            lines += _new_commits(landing, lapsed["commit"], pull_request)
            lines += _files_not_covered(landing, lapsed, pull_request)
            if reviewed != pull_request.head:
                lines.append(NOT_REVIEWED)
    elif item.get("approved") and approval_of(item) is None:
        lines.append(
            "- An earlier approval named no commit, so it does not count."
        )
    if any("`" in line for line in lines):
        lines.insert(1, OUTSIDE_TEXT)
    return lines


def _facts_of_the_lapse(lapsed: dict[str, object]) -> list[str]:
    moved = (
        [
            f"- The run then moved your approval to {lapsed['commit']}, "
            "which had the same diff."
        ]
        if lapsed["commit"] != lapsed["seen"]
        else []
    )
    found = (
        [
            f"- Before it moved the branch, the run found {lapsed['start']} "
            "there. That commit can hold changes from somebody else."
        ]
        if "start" in lapsed
        else []
    )
    return [
        "- Nothing was merged.",
        f"- You saw and approved {lapsed['seen']} at {lapsed['at']}.",
        *moved,
        f"- The approval lapsed at the head {lapsed['head']}: "
        f"{quoted(lapsed['reason'])}.",
        *found,
    ]


def _new_commits(
    landing: Landing, known: str, pull_request: PullRequest
) -> list[str]:
    try:
        comparison = landing.forge.comparison(known, pull_request.head)
    except (ForgeError, IncomparableError) as cause:
        return [f"- The new commits are left out: {quoted(str(cause))}."]
    if comparison is None:
        return [
            f"- GitHub no longer has {known}, so the new commits and a link "
            "that compares the two are left out."
        ]
    repository = pull_request.url.partition("/pull/")[0]
    link = f"- Compare: {repository}/compare/{known}..{pull_request.head}"
    if comparison["status"] != "ahead":
        return [
            f"- The head does not build on {known}: the branch was rewritten, "
            "or GitHub shows an old head.",
            link,
        ]
    commits = [
        f"- New commit {commit['sha'][:12]}, which gives its author as "
        f"{quoted(commit['commit']['author']['name'])}: "
        f"{quoted(commit['commit']['message'])}"
        for commit in comparison["commits"][-COMMITS_LISTED:]
    ]
    unlisted = comparison["total_commits"] - len(commits)
    if unlisted:
        commits.insert(0, f"- New commits that are not listed: {unlisted}.")
    return [*commits, link]


def _files_not_covered(
    landing: Landing, lapsed: dict[str, object], pull_request: PullRequest
) -> list[str]:
    try:
        paths = landing.paths_not_covered(lapsed, pull_request)
    except (ForgeError, IncomparableError) as cause:
        return [f"- Which files differ is left out: {quoted(str(cause))}."]
    if paths:
        return [f"- Files whose diff differs: {quoted_paths(paths)}."]
    return [
        "- The diff is the one you approved. The content of the tracker's "
        "sync record is not compared."
    ]


def quoted_paths(paths: list[str]) -> str:
    unlisted = len(paths) - FILES_LISTED
    more = f" and {unlisted} more" if unlisted > 0 else ""
    return ", ".join(quoted(path) for path in paths[:FILES_LISTED]) + more


def quoted(text: str) -> str:
    first = text.partition("\n")[0].replace("`", "'")
    shown = "".join(letter for letter in first if letter.isprintable())
    return f"`{shown[:LETTERS_QUOTED]}`"
