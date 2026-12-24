import os
import re
import shlex

from invoke import Context, UnexpectedExit, task

from . import version
from .shared.main_publication import (
    BuiltCommit,
    CheckoutCommandError,
    MainUpdate,
)
from .shared.push_report import MAIN_BRANCH_REF, PushReport

OBJECT_ID = re.compile(r"[0-9a-f]{40,64}")
DEAD_CONNECTION_BOUND = {
    "GIT_HTTP_LOW_SPEED_LIMIT": "1",
    "GIT_HTTP_LOW_SPEED_TIME": "600",
}
NO_CREDENTIAL_HELPER = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "credential.helper",
    "GIT_CONFIG_VALUE_0": "",
}


def head_commit(context: Context) -> str:
    return context.run("git rev-parse HEAD", hide=True).stdout.strip()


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
    """Ensure current branch up to date with remote."""
    context.run("git pull")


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

    def _output(self, command: str) -> str:
        try:
            return self._context.run(command, hide=True).stdout.strip()
        except UnexpectedExit as failure:
            raise CheckoutCommandError(command) from failure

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


def _object_id(text: str) -> str:
    if not OBJECT_ID.fullmatch(text):
        raise CheckoutCommandError(f"not an object id: {text!r}")
    return text
