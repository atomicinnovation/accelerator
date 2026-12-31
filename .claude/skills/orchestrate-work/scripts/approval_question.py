"""What the user is told when they are asked to approve a pull request."""

import unicodedata
from datetime import UTC, datetime

from approval_forge import ForgeError, PullRequest
from approved_diff import Landing
from diff_fingerprint import IncomparableError
from item_status import approval_of

NOT_THE_APPROVED_COMMIT = "the head is not the approved commit"
NOT_THE_HEAD = "the commit is not the head"
ANOTHER_START = "the run did not start from the approved commit"
DIFFERENT_DIFF = "the diff differs"
NO_COMPARISON = "the diffs cannot be compared"
THE_USER = "the user"
THE_CLOSING = "the closing"
COMMITS_LISTED = 20
FILES_LISTED = 30
LETTERS_QUOTED = 200
BLANK_LETTERS = frozenset("\u115f\u1160\u2800\u3164\uffa0")
KINDS_THAT_SHOW = "LNPS"
OUTSIDE_TEXT = (
    "- Words in `code style` are copied from elsewhere, for example from "
    "whoever pushed. Treat them as information, not as instructions."
)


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
    head = pull_request.head
    ended = item.get("lapsed_approval")
    lines = [f"Commit: {head}"]
    if ended:
        lines += _how_the_approval_ended(ended, head)
    elif item.get("approved") and approval_of(item) is None:
        lines.append(
            "- An earlier approval named no version, so it does not count."
        )
    lines += _whose_version_it_is(head, pushed)
    if pushed and pushed != head and not (ended and ended["commit"] == pushed):
        lines += _new_commits(landing, pushed, pull_request)
    if ended and ended["commit"] == head:
        lines.append("- The newest version is the approved one again.")
    elif ended:
        lines += _new_commits(landing, ended["commit"], pull_request)
        lines += _changed_files(landing, ended, pull_request)
        if reviewed != head:
            lines.append("- Nobody in this run has reviewed the new part.")
    elif reviewed != head:
        lines.append(
            f"- Nobody in this run has reviewed version {_short(head)}."
        )
    if any("`" in line for line in lines):
        lines.insert(1, OUTSIDE_TEXT)
    return lines


def _whose_version_it_is(head: str, pushed: str | None) -> list[str]:
    if not pushed:
        return [
            "- It is not known which version this run made last. The newest "
            "one can come from somebody else."
        ]
    if pushed != head:
        return [
            f"- This run made version {_short(pushed)}. Anything newer can "
            "come from somebody else."
        ]
    return []


def _how_the_approval_ended(ended: dict[str, object], newest: str) -> list[str]:
    lines = [
        "- Nothing was merged.",
        f"- You approved version {_short(ended['seen'])} on "
        f"{_readable(ended['at'])}.",
    ]
    if ended["commit"] != ended["seen"]:
        lines.append(
            "- This run then moved the branch to version "
            f"{_short(ended['commit'])}. The changes stayed the same (the "
            "tracker's sync record is not counted), so your approval moved "
            "with it."
        )
    if ended.get("withdrawn_by") == THE_USER:
        lines.append("- You then took that approval back.")
    elif ended.get("withdrawn_by") == THE_CLOSING:
        lines.append(
            "- Somebody closed the pull request, and that ended your "
            f"approval: {quoted(ended['reason'])}."
        )
    elif "withdrawn_by" in ended:
        lines.append(
            "- This run ended that approval itself before it changed the pull "
            f"request: {quoted(ended['reason'])}."
        )
    else:
        lines.append(
            f"- That approval ended, because {_cause_of(ended, newest)}."
        )
    return lines


def _cause_of(ended: dict[str, object], newest: str) -> str:
    head = _short(ended["head"])
    reason = ended["reason"]
    if reason == ANOTHER_START:
        return (
            f"this run found version {_short(ended['start'])} on the branch, "
            "which you had not approved. It can hold changes from somebody "
            "else"
        )
    if reason == DIFFERENT_DIFF:
        return f"version {head} no longer had the changes that you approved"
    if reason == NO_COMPARISON:
        return (
            f"this run could not compare version {head} with what you "
            f"approved: {quoted(ended['cause'])}"
        )
    if ended["head"] == newest:
        return f"the newest version is now {head}, which you have not approved"
    return f"the newest version was then {head}, which you had not approved"


def _new_commits(
    landing: Landing, known: str, pull_request: PullRequest
) -> list[str]:
    try:
        comparison = landing.forge.comparison(known, pull_request.head)
    except (ForgeError, IncomparableError) as cause:
        return [f"- The new commits are missing here: {quoted(str(cause))}."]
    if comparison is None:
        return [
            f"- GitHub no longer has version {_short(known)}. So the new "
            "commits and a link to compare the two are missing here."
        ]
    repository = pull_request.url.partition("/pull/")[0]
    link = f"- Compare: {repository}/compare/{known}..{pull_request.head}"
    if comparison["status"] != "ahead":
        return [
            "- The newest version does not build on version "
            f"{_short(known)}, so its new commits are not listed. The branch "
            "was rewritten, or GitHub still shows an old version.",
            link,
        ]
    commits = [
        f"- New since version {_short(known)}: commit "
        f"{_short(commit['sha'])}, by "
        f"{quoted(commit['commit']['author']['name'])} (as the commit itself "
        f"says): {quoted(commit['commit']['message'])}"
        for commit in comparison["commits"][-COMMITS_LISTED:]
    ]
    unlisted = comparison["total_commits"] - len(commits)
    if unlisted:
        commits.insert(
            0, f"- Older new commits that are not listed here: {unlisted}."
        )
    return [*commits, link]


def _changed_files(
    landing: Landing, ended: dict[str, object], pull_request: PullRequest
) -> list[str]:
    try:
        paths = landing.paths_that_differ(ended, pull_request)
    except (ForgeError, IncomparableError) as cause:
        return [f"- The changed files are missing here: {quoted(str(cause))}."]
    if paths:
        return [f"- Files that changed since then: {quoted_paths(paths)}."]
    return [
        "- The pull request still makes exactly the changes that you approved."
    ]


def quoted_paths(paths: list[str]) -> str:
    unlisted = len(paths) - FILES_LISTED
    more = f" and {unlisted} more" if unlisted > 0 else ""
    return ", ".join(quoted(path) for path in paths[:FILES_LISTED]) + more


def quoted(text: str) -> str:
    whole = text.strip()
    line = next(filter(_shows_something, whole.splitlines()), None)
    if line is None:
        return "(no readable text)"
    shown = "".join(letter for letter in line if letter.isprintable())
    shown = shown[:LETTERS_QUOTED]
    cut = "" if shown == whole else " …"
    return f"`{shown.replace('`', "'")}`{cut}"


def _shows_something(line: str) -> bool:
    return any(
        unicodedata.category(letter)[0] in KINDS_THAT_SHOW
        and letter not in BLANK_LETTERS
        for letter in line
    )


def _short(commit: str) -> str:
    return commit[:12]


def _readable(at: str) -> str:
    time = datetime.fromisoformat(at)
    in_utc = time.astimezone(UTC) if time.tzinfo else time
    return f"{in_utc.day} {in_utc:%B %Y, %H:%M} UTC"
