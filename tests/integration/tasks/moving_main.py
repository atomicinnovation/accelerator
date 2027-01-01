"""A real bare remote whose `main` moves while finalise publishes onto it.

The release job's checkout is a depth-1 `file://` clone of the remote. A
receive-pack wrapper counts pushes and can move `main`, drop the connection
or hand the push to a `pre-receive` hook that declines or holds it, each
scripted per push through files in a control directory beside the checkout.
A held push waits in the hook while the test moves `main` from outside
receive-pack's quarantine, so receive-pack's own ref lock then fails.
"""

import io
import itertools
import json
import re
import shlex
import subprocess
import threading
import time
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import semver
from invoke import Config, Context, Result, UnexpectedExit

from tasks import git, github, release, version
from tasks.shared.paths import DISPATCHED_SUBBINARIES
from tests.support.tools import require
from tests.unit.tasks.shared.build_measurement.repositories import isolate

BUILT_VERSION = "1.2.3-pre.4"
RELEASE_TAG = f"v{BUILT_VERSION}"
GIT_FLOOR = (2, 38)
SEEDED_COMMITS = 30
IN_FLIGHT_HANDSHAKE_SECONDS = 30
IN_FLIGHT_HANDSHAKE_TIMED_OUT = "in-flight handshake timed out"


def _git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _plugin_json(version_text: str, description: str) -> str:
    document = {
        "version": version_text,
        "name": "accelerator",
        "description": description,
    }
    return json.dumps(document, indent=2) + "\n"


def _require_git_floor() -> None:
    reported = subprocess.run(
        ["git", "version"], check=True, capture_output=True, text=True
    ).stdout
    found = re.search(r"(\d+)\.(\d+)", reported)
    if found is None or (int(found[1]), int(found[2])) < GIT_FLOOR:
        floor = ".".join(map(str, GIT_FLOOR))
        pytest.fail(f"finalise needs git {floor} or later; found {reported}")


class RemoteScript:
    """The control directory both the wrapper and the hook read.

    Push numbers are 1-based, counted by the wrapper as each push connects.
    """

    def __init__(self, control: Path, remote: Path) -> None:
        self.control = control
        self.remote = remote
        control.mkdir()
        self._counter.write_text("0\n")
        self.wrapper = control / "receive-pack"
        self.wrapper.write_text(self._wrapper_script())
        self.wrapper.chmod(0o755)
        hook = remote / "hooks" / "pre-receive"
        hook.write_text(self._hook_script())
        hook.chmod(0o755)
        self.record_main()
        self._in_flight_moves: list[InFlightMove] = []

    @property
    def _counter(self) -> Path:
        return self.control / "pushes"

    @property
    def _history(self) -> Path:
        return self.control / "main-history"

    def _scripted(self, what: str, push: int) -> Path:
        return self.control / f"{what}-{push}"

    def move_before(self, push: int, sha: str) -> None:
        self._scripted("move", push).write_text(sha)

    def drop_connection(self, push: int) -> None:
        self._scripted("drop", push).touch()

    def decline(self, push: int, message: str) -> None:
        self._scripted("decline", push).write_text(message + "\n")

    def move_while_in_flight(self, push: int, sha: str) -> None:
        self._scripted("hold", push).touch()
        move = InFlightMove(
            arrived=self._scripted("arrived", push),
            released=self._scripted("released", push),
            move=lambda: self._move_main(sha),
        )
        self._in_flight_moves.append(move)
        move.start()

    def finish_in_flight_moves(self) -> None:
        for move in self._in_flight_moves:
            move.finish()

    def _move_main(self, sha: str) -> None:
        _git(self.remote, "update-ref", "refs/heads/main", sha)
        self.record_main()

    @property
    def pushes(self) -> int:
        return int(self._counter.read_text())

    @property
    def main_history(self) -> list[str]:
        return self._history.read_text().split()

    @property
    def mains_across_each_push(self) -> list[tuple[str, str]]:
        pushed = self.control / "pushed-main"
        if not pushed.exists():
            return []
        return [
            (before, after)
            for before, after in (
                line.split() for line in pushed.read_text().splitlines()
            )
        ]

    def record_main(self) -> None:
        with self._history.open("a") as history:
            history.write(_git(self.remote, "rev-parse", "refs/heads/main"))
            history.write("\n")

    def _wrapper_script(self) -> str:
        control = shlex.quote(str(self.control))
        remote = shlex.quote(str(self.remote))
        return f"""#!/bin/sh
control={control}
remote={remote}
record_main() {{
  git --git-dir="$remote" rev-parse refs/heads/main >>"$control/main-history"
}}
push=$(($(cat "$control/pushes") + 1))
echo "$push" >"$control/pushes"
if [ -e "$control/drop-$push" ]; then
  exit 1
fi
if [ -e "$control/move-$push" ]; then
  git --git-dir="$remote" update-ref refs/heads/main \\
    "$(cat "$control/move-$push")"
  record_main
fi
received_onto=$(git --git-dir="$remote" rev-parse refs/heads/main)
MOVING_MAIN_PUSH=$push git receive-pack "$@"
status=$?
record_main
echo "$received_onto $(git --git-dir="$remote" rev-parse refs/heads/main)" \\
  >>"$control/pushed-main"
exit $status
"""

    def _hook_script(self) -> str:
        control = shlex.quote(str(self.control))
        return f"""#!/bin/sh
control={control}
cat >/dev/null
push=${{MOVING_MAIN_PUSH:-}}
if [ -z "$push" ]; then
  exit 0
fi
if [ -e "$control/decline-$push" ]; then
  cat "$control/decline-$push" >&2
  exit 1
fi
if [ -e "$control/hold-$push" ]; then
  touch "$control/arrived-$push"
  waited=0
  while [ ! -e "$control/released-$push" ]; do
    if [ "$waited" -ge {IN_FLIGHT_HANDSHAKE_SECONDS * 10} ]; then
      echo "{IN_FLIGHT_HANDSHAKE_TIMED_OUT}" >&2
      exit 1
    fi
    sleep 0.1
    waited=$((waited + 1))
  done
fi
exit 0
"""


class InFlightMove:
    """Moves `main` once a held push reaches the hook, then releases it."""

    def __init__(
        self, arrived: Path, released: Path, move: Callable[[], None]
    ) -> None:
        self._arrived = arrived
        self._released = released
        self._move = move
        self._saw_arrival = False
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        deadline = time.monotonic() + IN_FLIGHT_HANDSHAKE_SECONDS
        while not self._arrived.exists():
            if time.monotonic() > deadline:
                return
            time.sleep(0.05)
        self._saw_arrival = True
        try:
            self._move()
        finally:
            self._released.touch()

    def finish(self) -> None:
        self._thread.join(timeout=IN_FLIGHT_HANDSHAKE_SECONDS + 5)
        if self._thread.is_alive() or not self._saw_arrival:
            pytest.fail(IN_FLIGHT_HANDSHAKE_TIMED_OUT)


@dataclass(frozen=True, slots=True)
class LoggedCommand:
    command: str
    env: dict[str, str]
    stdout: str
    stderr: str
    exited: int


class CommandLog(Context):
    """A real context that records every command finalise runs."""

    def __init__(self, before_first_push: Callable[[], None]) -> None:
        super().__init__(Config(overrides={"run": {"in_stream": False}}))
        self.logged: list[LoggedCommand] = []
        self._before_first_push = before_first_push

    def run(self, command: str, **kwargs: object) -> Result:
        if command.startswith("git push") and not self.pushes:
            self._before_first_push()
        try:
            result = super().run(command, **kwargs)
        except UnexpectedExit as failure:
            self._log(command, kwargs, failure.result)
            raise
        self._log(command, kwargs, result)
        return result

    def _log(self, command: str, kwargs: dict, result: Result) -> None:
        self.logged.append(
            LoggedCommand(
                command=command,
                env=dict(kwargs.get("env") or {}),
                stdout=result.stdout,
                stderr=result.stderr,
                exited=result.exited,
            )
        )

    @property
    def pushes(self) -> list[LoggedCommand]:
        return [c for c in self.logged if c.command.startswith("git push")]

    @property
    def fetches(self) -> list[LoggedCommand]:
        return [c for c in self.logged if " fetch " in f" {c.command} "]


@dataclass(frozen=True, slots=True)
class ReleaseCall:
    name: str
    remote_main: str
    remote_tag_target: str | None
    checkout_head: str
    checkout_clean: bool


@dataclass(frozen=True, slots=True)
class FinaliseOutcome:
    commands: CommandLog
    releases: list[ReleaseCall]
    stdout: str
    error: BaseException | None
    tag_object: str | None


class ReleaseRemote:
    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = root
        self.monkeypatch = monkeypatch
        self.upstream = root / "upstream"
        self.path = root / "remote.git"
        self.script: RemoteScript
        self._commits_made = 0
        self._scripted_refs = 0

    @classmethod
    def seeded(
        cls, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> ReleaseRemote:
        require("git")
        _require_git_floor()
        isolate(monkeypatch, tmp_path)
        monkeypatch.delenv("RELEASER_TOKEN", raising=False)
        remote = cls(tmp_path, monkeypatch)
        remote._seed()
        return remote

    def _seed(self) -> None:
        self.upstream.mkdir()
        _git(self.upstream, "init", "--quiet", "--initial-branch=main")
        (self.upstream / "plugin.json").write_text(
            _plugin_json("1.2.3-pre.3", "Development phases for Claude Code")
        )
        (self.upstream / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Seeded\n"
        )
        for number in range(1, SEEDED_COMMITS + 1):
            self._commit_upstream(
                {"history.txt": f"{number}\n"}, f"seeded commit {number}"
            )
        _git(self.root, "clone", "--quiet", "--bare", "upstream", "remote.git")
        _git(self.path, "config", "receive.denyNonFastForwards", "true")
        _git(self.upstream, "remote", "add", "origin", str(self.path))
        self.script = RemoteScript(self.root / "control", self.path)

    def _commit_upstream(self, files: dict[str, str], message: str) -> str:
        for relative, content in files.items():
            (self.upstream / relative).write_text(content)
        _git(self.upstream, "add", "--all")
        _git(self.upstream, "commit", "--quiet", "-m", message)
        return _git(self.upstream, "rev-parse", "HEAD")

    def _advance_upstream(
        self, commits: int, changes: dict[str, str] | None
    ) -> str:
        for number in range(1, commits + 1):
            self._commits_made += 1
            files = {f"notes/{self._commits_made}.txt": "merged mid-compile\n"}
            if number == commits and changes:
                files = changes
            (self.upstream / "notes").mkdir(exist_ok=True)
            self._commit_upstream(files, f"change {self._commits_made}")
        return _git(self.upstream, "rev-parse", "HEAD")

    def _publish_main(self, sha: str) -> None:
        _git(
            self.upstream, "push", "--quiet", "origin", f"{sha}:refs/heads/main"
        )
        self.script.record_main()

    def _hide_on_remote(self, sha: str) -> None:
        self._scripted_refs += 1
        _git(
            self.upstream,
            "push",
            "--quiet",
            "origin",
            f"{sha}:refs/scripted/{self._scripted_refs}",
        )

    def checkout(self) -> JobCheckout:
        return JobCheckout.cloned_from(self)

    def upstream_file(self, relative: str) -> str:
        return (self.upstream / relative).read_text()

    def advance_main(
        self, commits: int = 1, changes: dict[str, str] | None = None
    ) -> str:
        tip = self._advance_upstream(commits, changes)
        self._publish_main(tip)
        return tip

    def advance_main_with_pull_request(
        self,
        branch_commits: int = 3,
        rooted_below: int = 10,
        then_commits: int = 20,
        branch: str = "pull-request",
    ) -> str:
        _git(
            self.upstream,
            "checkout",
            "--quiet",
            "-b",
            branch,
            f"main~{rooted_below}",
        )
        self._advance_upstream(branch_commits, None)
        _git(self.upstream, "checkout", "--quiet", "main")
        _git(
            self.upstream,
            "merge",
            "--quiet",
            "--no-ff",
            "-m",
            "Merge pull request",
            branch,
        )
        return self.advance_main(commits=then_commits)

    def advance_main_before_push(
        self,
        push: int,
        commits: int = 1,
        changes: dict[str, str] | None = None,
    ) -> str:
        tip = self._advance_upstream(commits, changes)
        self._hide_on_remote(tip)
        self.script.move_before(push, tip)
        return tip

    def advance_main_while_push_in_flight(
        self,
        push: int,
        commits: int = 1,
        changes: dict[str, str] | None = None,
    ) -> str:
        tip = self._advance_upstream(commits, changes)
        self._hide_on_remote(tip)
        self.script.move_while_in_flight(push, tip)
        return tip

    def rewrite_main_before_push(self, push: int) -> str:
        _git(self.upstream, "reset", "--quiet", "--hard", "HEAD~1")
        tip = self._advance_upstream(1, None)
        self._hide_on_remote(tip)
        self.script.move_before(push, tip)
        return tip

    def tag(self, name: str, on: str = "main") -> None:
        _git(self.upstream, "tag", "-a", name, "-m", name, on)
        _git(self.upstream, "push", "--quiet", "origin", f"refs/tags/{name}")

    def push_branch(self, name: str, leaving: str = "main~10") -> str:
        """Push a branch that left `main` below a shallow clone's floor."""
        _git(self.upstream, "checkout", "--quiet", "-b", name, leaving)
        tip = self._advance_upstream(1, None)
        _git(self.upstream, "push", "--quiet", "origin", f"{name}:{name}")
        _git(self.upstream, "checkout", "--quiet", "main")
        return tip

    def decline_push(self, push: int, message: str) -> None:
        self.script.decline(push, message)

    def drop_push(self, push: int) -> None:
        self.script.drop_connection(push)

    @property
    def main(self) -> str:
        return _git(self.path, "rev-parse", "refs/heads/main")

    def _resolve(self, revision: str) -> str | None:
        found = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", revision],
            cwd=self.path,
            capture_output=True,
            text=True,
            check=False,
        )
        return found.stdout.strip() or None

    def tag_object(self, name: str) -> str | None:
        return self._resolve(f"refs/tags/{name}")

    def tag_target(self, name: str) -> str | None:
        return self._resolve(f"refs/tags/{name}^{{commit}}")

    @property
    def pushes(self) -> int:
        return self.script.pushes

    def parents(self, sha: str) -> list[str]:
        return _git(self.path, "rev-list", "--parents", "-n", "1", sha).split()[
            1:
        ]

    def message(self, sha: str) -> str:
        return _git(self.path, "log", "-1", "--format=%B", sha)

    def merges_into_main_by(self, message_fragment: str) -> list[str]:
        return _git(
            self.path,
            "rev-list",
            "--merges",
            "--fixed-strings",
            f"--grep={message_fragment}",
            "refs/heads/main",
        ).split()

    @property
    def main_history(self) -> list[str]:
        return self.script.main_history

    @property
    def mains_across_each_push(self) -> list[tuple[str, str]]:
        return self.script.mains_across_each_push

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return (
            subprocess.run(
                ["git", "merge-base", "--is-ancestor", ancestor, descendant],
                cwd=self.path,
                check=False,
            ).returncode
            == 0
        )


@dataclass
class JobCheckout:
    remote: ReleaseRemote
    path: Path
    manifest: Path
    based_on: str
    releases: list[ReleaseCall] = field(default_factory=list)

    @classmethod
    def cloned_from(cls, remote: ReleaseRemote) -> JobCheckout:
        path = remote.root / "checkout"
        _git(
            remote.root,
            "clone",
            "--quiet",
            "--depth",
            "1",
            f"file://{remote.path}",
            str(path),
        )
        _git(
            path,
            "config",
            "remote.origin.fetch",
            "+refs/heads/*:refs/remotes/origin/*",
        )
        _git(path, "config", "user.name", "Atomic Maintainers")
        _git(path, "config", "user.email", "maintainers@go-atomic.io")
        _git(
            path,
            "config",
            "remote.origin.receivepack",
            str(remote.script.wrapper),
        )
        manifest = remote.root / "staged" / "manifest.json"
        manifest.parent.mkdir()
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "version": BUILT_VERSION,
                    "binaries": {name: {} for name in DISPATCHED_SUBBINARIES},
                }
            )
        )
        checkout = cls(
            remote=remote,
            path=path,
            manifest=manifest,
            based_on=_git(path, "rev-parse", "HEAD"),
        )
        checkout._bump_version()
        return checkout

    @property
    def head(self) -> str:
        return _git(self.path, "rev-parse", "HEAD")

    @property
    def clean(self) -> bool:
        return _git(self.path, "status", "--porcelain") == ""

    @property
    def shallow(self) -> str:
        return (self.path / ".git" / "shallow").read_text()

    def prepare_from_the_newest_main(self) -> None:
        _git(self.path, "checkout", "--quiet", "--", "plugin.json")
        self.pull()
        self._bump_version()
        self.based_on = self.head

    def pull(self) -> None:
        self.remote.monkeypatch.chdir(self.path)
        git.pull(Context(Config(overrides={"run": {"in_stream": False}})))

    def detach(self) -> None:
        _git(self.path, "checkout", "--quiet", "--detach")

    def holds(self, sha: str) -> bool:
        return (
            subprocess.run(
                ["git", "cat-file", "-e", sha],
                cwd=self.path,
                check=False,
                capture_output=True,
            ).returncode
            == 0
        )

    def refs(self, namespace: str) -> list[str]:
        return _git(
            self.path, "for-each-ref", "--format=%(refname)", namespace
        ).split()

    def _bump_version(self) -> None:
        plugin = self.path / "plugin.json"
        description = json.loads(plugin.read_text())["description"]
        plugin.write_text(_plugin_json(BUILT_VERSION, description))

    def fetch_main_into_a_ref(self) -> None:
        _git(
            self.path,
            "fetch",
            "--quiet",
            "--no-tags",
            "origin",
            "refs/heads/main:refs/remotes/origin/advanced",
        )

    def _local_tag_object(self) -> str | None:
        found = subprocess.run(
            [
                "git",
                "rev-parse",
                "--verify",
                "--quiet",
                f"refs/tags/{RELEASE_TAG}",
            ],
            cwd=self.path,
            capture_output=True,
            text=True,
            check=False,
        )
        return found.stdout.strip() or None

    def _record_release(self, name: str) -> Callable[..., None]:
        def record(*_arguments: object, **_options: object) -> None:
            self.releases.append(
                ReleaseCall(
                    name=name,
                    remote_main=self.remote.main,
                    remote_tag_target=self.remote.tag_target(RELEASE_TAG),
                    checkout_head=self.head,
                    checkout_clean=self.clean,
                )
            )

        return record

    def finalise(self, task: Callable[[Context], None]) -> FinaliseOutcome:
        patch = self.remote.monkeypatch
        patch.chdir(self.path)
        patch.setattr(
            version,
            "read",
            lambda *_a, **_k: semver.Version.parse(BUILT_VERSION),
        )
        patch.setattr(release, "RELEASE_MANIFEST", self.manifest)
        patch.setattr(
            github, "create_release", self._record_release("create_release")
        )
        patch.setattr(
            github,
            "upload_and_verify_release",
            self._record_release("upload_and_verify_release"),
        )
        tag_objects: list[str | None] = []
        log = CommandLog(lambda: tag_objects.append(self._local_tag_object()))
        printed = io.StringIO()
        error: BaseException | None = None
        with redirect_stdout(printed), redirect_stderr(printed):
            try:
                task(log)
            except (RuntimeError, UnexpectedExit) as failure:
                error = failure
        self.remote.script.finish_in_flight_moves()
        return FinaliseOutcome(
            commands=log,
            releases=list(self.releases),
            stdout=printed.getvalue(),
            error=error,
            tag_object=tag_objects[0] if tag_objects else None,
        )


def _assert_main_only_moved_forward(remote: ReleaseRemote) -> None:
    history = remote.main_history
    for earlier, later in itertools.pairwise(history):
        assert remote.is_ancestor(earlier, later), (earlier, later)


def _assert_released_after_publication(
    outcome: FinaliseOutcome, built: str, main: str
) -> None:
    assert [call.name for call in outcome.releases] == [
        "create_release",
        "upload_and_verify_release",
    ]
    for call in outcome.releases:
        assert call.remote_main == main
        assert call.remote_tag_target == built
        assert call.checkout_head == built
        assert call.checkout_clean


def assert_published_uncontended(
    outcome: FinaliseOutcome, remote: ReleaseRemote
) -> None:
    assert outcome.error is None, outcome.stdout
    built = remote.main
    assert [push.command for push in outcome.commands.pushes] == [
        f"git push --porcelain --atomic origin HEAD 'refs/tags/{RELEASE_TAG}'"
    ]
    assert outcome.commands.fetches == []
    assert remote.pushes == 1
    assert len(remote.parents(built)) == 1
    assert outcome.tag_object is not None
    assert remote.tag_object(RELEASE_TAG) == outcome.tag_object
    assert remote.tag_target(RELEASE_TAG) == built
    _assert_released_after_publication(outcome, built=built, main=built)
    _assert_main_only_moved_forward(remote)
    _assert_every_push_only_moved_main_forward(remote)


def _assert_every_push_only_moved_main_forward(remote: ReleaseRemote) -> None:
    for before, after in remote.mains_across_each_push:
        assert remote.is_ancestor(before, after), (before, after)


def assert_failed_without_a_release(
    outcome: FinaliseOutcome,
    remote: ReleaseRemote,
    error: type[BaseException],
    pushes: int,
    tag_before: str | None = None,
) -> None:
    assert isinstance(outcome.error, error), (outcome.error, outcome.stdout)
    assert remote.pushes == pushes
    assert len(outcome.commands.pushes) == pushes
    assert outcome.releases == []
    assert remote.tag_object(RELEASE_TAG) == tag_before
    _assert_every_push_only_moved_main_forward(remote)


def assert_published_as_merge_onto(
    outcome: FinaliseOutcome,
    remote: ReleaseRemote,
    checkout: JobCheckout,
    tip: str,
) -> None:
    assert outcome.error is None, outcome.stdout
    merge = remote.main
    built = remote.tag_target(RELEASE_TAG)
    assert built is not None
    assert remote.parents(merge) == [tip, built]
    assert remote.parents(built) == [checkout.based_on]
    assert "[skip ci]" in remote.message(merge)
    assert outcome.stdout.count(f"main moved; merging into {tip}") == 1
    assert outcome.commands.pushes[-1].command == (
        f"git push --porcelain --atomic origin {merge}:refs/heads/main "
        f"'refs/tags/{RELEASE_TAG}'"
    )
    assert outcome.tag_object is not None
    assert remote.tag_object(RELEASE_TAG) == outcome.tag_object
    _assert_released_after_publication(outcome, built=built, main=merge)
    assert checkout.head == merge
    assert checkout.clean
    _assert_main_only_moved_forward(remote)
    _assert_every_push_only_moved_main_forward(remote)
