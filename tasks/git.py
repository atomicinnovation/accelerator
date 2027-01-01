import os
import re
import shlex
from datetime import UTC, datetime

from invoke import Context, Result, UnexpectedExit, task

from . import version
from .shared.main_publication import (
    BuiltCommit,
    CheckoutCommandError,
    Conflicted,
    MainUpdate,
    Merged,
)
from .shared.push_report import MAIN_BRANCH_REF, PushReport

OBJECT_ID = re.compile(r"[0-9a-f]{40,64}")
MERGE_CONFLICTED = 1
DEAD_CONNECTION_BOUND = {
    "GIT_HTTP_LOW_SPEED_LIMIT": "1",
    "GIT_HTTP_LOW_SPEED_TIME": "600",
}
STALLED_FETCH_BOUND = {
    "GIT_HTTP_LOW_SPEED_LIMIT": "1000",
    "GIT_HTTP_LOW_SPEED_TIME": "60",
}
NO_CREDENTIAL_HELPER = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "credential.helper",
    "GIT_CONFIG_VALUE_0": "",
}


def head_commit(context: Context) -> str:
    return context.run("git rev-parse HEAD", hide=True).stdout.strip()


def head_commit_time(context: Context) -> datetime:
    output = context.run(
        "git log -1 --no-show-signature --format=%cI HEAD", hide=True
    ).stdout
    committed = _after_any_signature_block(output)
    return datetime.fromisoformat(committed).astimezone(UTC)


def _after_any_signature_block(output: str) -> str:
    return output.strip().splitlines()[-1]


@task
def check_clean(context: Context) -> None:
    """Abort if the working tree has any uncommitted changes."""
    result = context.run("git status --porcelain", hide=True, warn=True)
    if result.stdout.strip():
        raise RuntimeError(
            f"working tree is not clean; commit or stash changes before "
            f"releasing:\n"
            f"{result.stdout.strip()}"
        )


@task
def configure(
    context: Context,
    user_name: str = "Atomic Maintainers",
    user_email: str = "maintainers@go-atomic.io",
) -> None:
    """Configure git settings for the project."""
    context.run(f"git config --local user.name '{user_name}'")
    context.run(f"git config --local user.email '{user_email}'")


@task
def pull(context: Context) -> None:
    """Bring the current branch, and no other, up to date with origin."""
    branch_ref = context.run("git symbolic-ref HEAD", hide=True).stdout.strip()
    context.run(f"git pull --no-tags origin {shlex.quote(branch_ref)}")


@task
def tag_version(context: Context, target_version: str | None = None) -> None:
    """Tag the current git commit with the current project version."""
    resolved_version = target_version or version.read(
        context, print_to_stdout=False
    )
    context.run(
        f"git tag -a 'v{resolved_version}' "
        f"-m 'Release version {resolved_version}'"
    )


@task
def commit_version(context: Context, target_version: str | None = None) -> None:
    """Commit changes with a version bump message."""
    resolved_version = target_version or version.read(
        context, print_to_stdout=False
    )
    context.run("git add .")
    context.run(f"git commit -m 'Bump version to {resolved_version} [skip ci]'")


class ReleaseCheckout:
    """The release job's checkout, publishing the built commit onto `main`.

    The push is --atomic, so the branch and the version tag are one
    all-or-nothing update: a rejected branch never leaves the tag behind,
    orphaned on a commit that never reached main. It pushes the one explicit
    version tag rather than --tags, so the result never depends on which tags
    happen to be in the runner's checkout.

    Under CI the push authenticates with a GitHub App token in RELEASER_TOKEN,
    minted immediately beforehand: the checkout credential lives 60 minutes
    and the cross-compile in *:prepare routinely outlives it. The token reaches
    git through the remote URL, left unexpanded so the shell substitutes it at
    push time and the secret never enters this process's arguments. Local dev
    has no RELEASER_TOKEN and pushes through the developer's own `origin`
    credential.

    The push's environment bounds only a dead connection: receive-pack's
    keepalives always beat one byte a second while the server still works, so
    a push it is applying is never aborted.

    After a rejection, `main` is fetched from the public origin URL with
    credential helpers, extra headers and prompts disabled, so no credential
    is offered, stored or asked for, whatever the checkout persisted. The
    merge is built with plumbing that touches neither the index nor the
    working tree, so the checkout stays at the built commit until it is told
    to fast-forward.
    """

    def __init__(self, context: Context) -> None:
        self._context = context

    def built_commit(self, tag: str) -> BuiltCommit:
        sha, parent = self._output("git rev-parse HEAD HEAD^").split()
        return BuiltCommit(
            sha=_object_id(sha), parent=_object_id(parent), tag=tag
        )

    def push(self, update: MainUpdate, tag: str) -> PushReport:
        branch = (
            f"{update.commit}:{MAIN_BRANCH_REF}" if update.merges else "HEAD"
        )
        remote, environment = self._push_remote()
        result = self._context.run(
            f"git push --porcelain --atomic {remote} {branch} "
            f"'refs/tags/{tag}'",
            env=environment,
            warn=True,
        )
        return PushReport.of(result.stdout, result.exited, f"refs/tags/{tag}")

    def fetch_main(self) -> str:
        origin = self._origin_url()
        self._run_or_raise(
            f"git fetch --no-tags {shlex.quote(origin)} {MAIN_BRANCH_REF}",
            env={
                "GIT_TERMINAL_PROMPT": "0",
                **STALLED_FETCH_BOUND,
                **_anonymous_to(origin),
            },
        )
        return _object_id(self._output("git rev-parse FETCH_HEAD"))

    def contains(self, tip: str, commit: str) -> bool:
        command = f"git merge-base --is-ancestor {commit} {tip}"
        result = self._context.run(command, hide=True, warn=True)
        if result.exited not in (0, 1):
            raise _git_failure(result)
        return result.exited == 0

    def files_changed(
        self, base: str, tip: str, paths: tuple[str, ...]
    ) -> tuple[str, ...]:
        listed = self._output(
            f"git diff --name-only {base} {tip} -- {shlex.join(paths)}"
        )
        return tuple(listed.splitlines())

    def merge_onto(
        self, tip: str, commit: str, message: str
    ) -> Merged | Conflicted:
        command = (
            "git merge-tree --write-tree -z --name-only --no-messages "
            f"{tip} {commit}"
        )
        result = self._context.run(command, hide=True, warn=True)
        if result.exited not in (0, MERGE_CONFLICTED):
            raise _git_failure(result)
        written_tree, *conflicted = result.stdout.split("\0")
        if result.exited == MERGE_CONFLICTED:
            return Conflicted(paths=tuple(path for path in conflicted if path))
        tree = _object_id(written_tree)
        return Merged(
            commit=_object_id(
                self._output(
                    f"git commit-tree {tree} -p {tip} -p {commit} "
                    f"-m {shlex.quote(message)}"
                )
            )
        )

    def fast_forward_to(self, commit: str) -> None:
        self._run_or_raise(f"git merge --ff-only {commit}")

    def _run_or_raise(
        self, command: str, env: dict[str, str] | None = None
    ) -> None:
        try:
            self._context.run(command, env=env or {})
        except UnexpectedExit as failure:
            raise _git_failure(failure.result) from failure

    def _output(self, command: str) -> str:
        try:
            return self._context.run(command, hide=True).stdout.strip()
        except UnexpectedExit as failure:
            raise _git_failure(failure.result) from failure

    def _origin_url(self) -> str:
        return self._output("git remote get-url origin")

    def _push_remote(self) -> tuple[str, dict[str, str]]:
        if not os.environ.get("RELEASER_TOKEN"):
            return "origin", DEAD_CONNECTION_BOUND
        origin = self._origin_url()
        if not origin.startswith("https://"):
            return "origin", DEAD_CONNECTION_BOUND
        return (
            shlex.quote("https://x-access-token:")
            + '"${RELEASER_TOKEN}"'
            + shlex.quote("@" + origin.removeprefix("https://")),
            DEAD_CONNECTION_BOUND | NO_CREDENTIAL_HELPER,
        )


def _anonymous_to(url: str) -> dict[str, str]:
    """Clear every credential the checkout's config could offer `url`.

    An extra header scoped to a URL survives an unscoped reset, and the most
    specific scope wins, so the header is also reset for `url` itself.
    """
    return _config_overrides(
        {
            "credential.helper": "",
            "http.extraheader": "",
            f"http.{url}.extraheader": "",
        }
    )


def _config_overrides(settings: dict[str, str]) -> dict[str, str]:
    overrides = {"GIT_CONFIG_COUNT": str(len(settings))}
    for index, (key, value) in enumerate(settings.items()):
        overrides[f"GIT_CONFIG_KEY_{index}"] = key
        overrides[f"GIT_CONFIG_VALUE_{index}"] = value
    return overrides


def _git_failure(result: Result) -> CheckoutCommandError:
    return CheckoutCommandError(
        f"{result.command} exited {result.exited}: {result.stderr.strip()}"
    )


def _object_id(text: str) -> str:
    if not OBJECT_ID.fullmatch(text):
        raise CheckoutCommandError(f"not an object id: {text!r}")
    return text
