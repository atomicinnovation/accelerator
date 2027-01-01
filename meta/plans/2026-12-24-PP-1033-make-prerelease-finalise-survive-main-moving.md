---
type: "plan"
id: "2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving"
title: "Make Prerelease Finalise Survive Main Moving Implementation Plan"
date: "2026-12-24T14:20:56+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1033"
parent: "work-item:PP-1033"
derived_from: ["codebase-research:2026-12-24-PP-1033-prerelease-finalise-survive-main-moving"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "plan:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow", "plan-review:2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving-review-1"]
tags: ["build-system", "ci", "release", "prerelease", "git", "ci-timing"]
revision: "8e66774dc5e26417c53fa1dc5e5cb76f459b1d14"
repository: "accelerator"
last_updated: "2026-12-24T14:34:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Make Prerelease Finalise Survive Main Moving Implementation Plan

## Overview

`prerelease:finalise` and `release:finalise` commit the version bump (the
*built commit*, B), tag it and push `main` and the tag in one atomic push.
When anyone merges to `main` during the hour-and-a-half compile, that push
is rejected and the prerelease is lost. This plan makes finalise read its
push's per-ref result. On a moved `main` it fetches the new tip, checks
that the tip still descends from what it built on, builds a merge commit
off the working tree (first parent the new tip, second parent B,
`[skip ci]`), and pushes `main` to it with the unchanged tag, at most 4
pushes in all. The release is still created, uploaded and verified from
B's tree. Conflicts, a stable release whose CHANGELOG moved, a rewritten
`main` and any other rejection fail closed, push nothing and create no
release. A push whose outcome git could not report says so instead of
claiming nothing was pushed. The CI timing tool learns the new failures'
signatures.

## Current State Analysis

- `_publish` (`tasks/release.py:172-180`) is shared by
  `prerelease_finalise` (`:211-214`) and `release_finalise` (`:246-249`):
  version read, two guards, `git.commit_version`, `git.tag_version`,
  `git.push`, `github.create_release`, `github.upload_and_verify_release`.
- `git.push` (`tasks/git.py:41-75`) runs
  `git push --atomic <remote> HEAD 'refs/tags/v<v>'` without `warn`, so a
  rejection raises `UnexpectedExit` and nothing reads the result. Under CI
  `<remote>` is the origin URL with its `https://` rewritten to carry
  `x-access-token:${RELEASER_TOKEN}`, left for the shell to expand. It is
  only called from `_publish` and has no `mise.toml` entry.
- `upload_and_verify_release` (`tasks/github.py:422-473`) re-verifies every
  asset with the tracked `bin/accelerator-verify-<platform>` shim against
  the tracked `keys/accelerator-release.pub`, both resolved from
  `REPO_ROOT` (`tasks/shared/paths.py:10, 35, 87, 149-152`). A merge that
  touched the working tree before the upload would verify a B-built release
  against `main`'s copies of those files.
- The job checks out at depth 1 with `persist-credentials: false`
  (`main.yml:1150-1159`, `:1341-1350`); `origin`'s URL is the plain public
  HTTPS URL and every fetch is anonymous. `tests/unit/tasks/job_token_rules.py`
  enforces the checkout shape; this plan does not touch it. Neither job
  sets `timeout-minutes`, and both hold the `accelerator-release` lock.
- The releaser App bypasses the `main` ruleset, so in production nothing
  on the server stops a force-push or a non-fast-forward by finalise; only
  finalise's own commands do. A maintainer can also rewrite `main`.
- `prerelease:prepare` and `release:prepare` depend on `git:check-clean`
  (`mise.toml:968-980`). The stable job runs `prerelease:prepare` after
  `release:finalise` in the same checkout, so finalise must leave the branch
  and working tree together and clean.
- `release:prepare` runs `keepachangelog.release` (`tasks/changelog.py`),
  inserting `## [<v>] - <date>` under `## [Unreleased]`. A CHANGELOG entry
  merged mid-compile would merge cleanly and land under the stable heading.
- `tasks/release.py` imports names directly from `.shared.paths`
  (`RELEASE_MANIFEST`, `PINS_TOML`, …) and names a resolved version
  `resolved_version`, since `version` is an imported module.
- The CI timing tool's only finalise signature is `rejected-push`
  (`tasks/shared/ci_timing/failure_signatures.toml:1-4`), matching the
  human-readable `! [rejected] HEAD -> main (fetch first)`. Its
  `race-rejected-pushes` reference figure (`reference_figures.toml:1283-1291`)
  pins exactly 7 such historical runs. The first signature in file order
  wins (`failures.py:204-232`). `test_failures.py::TestARejectedPush`
  attributes the committed `rejected-push` fixture under the committed
  signatures.
- ruff runs `select = ["ALL"]` without ignoring N818, so every exception
  name ends in `Error` (`VersionCoherenceError`, `CacheDeletionError`, …).
- git is not provisioned by mise; every environment uses its system git.
- Tests: `tests/unit/tasks/test_git.py` (`TestPush`, mocked context);
  `tests/integration/tasks/test_release.py` — `TestPrereleaseFinalise`,
  `TestLeakedArtifactGuard` and `TestStagedManifestGuard` each patch
  `tgit.push`, and the latter two call `tr._publish(ctx)` directly;
  `tests/unit/tasks/shared/build_measurement/repositories.py` (`isolate`,
  `hermetic_environment`, imported by about ten unit test modules);
  `tests/support/tools.py` (`require`). No test drives a real remote, a
  shallow clone or a receive hook.

## Desired End State

- An uncontended finalise makes one atomic push — today's command with
  `--porcelain` added — and no fetch or merge. Under `RELEASER_TOKEN` the
  token's expansion is double-quoted and the URL around it shell-quoted,
  which the shell expands to today's command.
- On a moved-`main` rejection finalise fetches only `refs/heads/main`
  anonymously, confirms the tip moved on from the push's base and still
  descends from it, prints `main moved; merging into <tip>`, merges
  off-tree, pushes `<merge>:refs/heads/main` and the unchanged tag, and
  repeats up to 4 pushes in all. The tag object never changes and always
  points at B.
- The GitHub release is created, uploaded and verified while the checkout is
  still at B; then, only on the merge path, the local `main` and working
  tree fast-forward together to the pushed merge commit.
- `main kept moving`, a named conflict, a stable release's moved
  `CHANGELOG.md`, a `main` that no longer contains the push's base, a git
  failure on the merge path, and any other rejection each exit non-zero
  having pushed nothing and created no release, and say so. A push that
  ends without a definite status for every ref says its outcome is unknown
  and what to check.
- The CI timing tool classifies the kept-moving and conflict failures, and
  recognises a `non-fast-forward` rejected push.
- `.github/workflows/main.yml` and the prepare, sign and attest tasks are
  unchanged, and `mise run` exits 0.

Verify with the acceptance suite
`tests/integration/tasks/test_finalise_onto_a_moving_main.py`, run for both
finalise tasks against a real bare remote and a depth-1 `file://` clone,
plus `mise run`.

### Key Discoveries

Settled empirically against git 2.56 in throwaway repositories while
planning:

- `git push --porcelain --atomic` prints one tab-separated line per ref:
  `!\tHEAD:refs/heads/main\t[rejected] (fetch first)` and
  `!\trefs/tags/v2.0.0:refs/tags/v2.0.0\t[rejected] (atomic push failed)`.
  When the clone already holds the remote's tip the branch reads
  `[rejected] (non-fast-forward)`. An existing tag reads
  `[rejected] (already exists)`. A success reads
  `\t<sha>:refs/heads/main\t<old>..<new>` and `*\trefs/tags/…\t[new tag]`.
  The human-readable `! [rejected] HEAD -> main` table is not printed in
  porcelain mode.
- A genuine in-flight move — a `pre-receive` hook that only waits while the
  test advances `main` from outside the hook — makes receive-pack's own ref
  lock fail: both refs read `[remote rejected] (atomic transaction failed)`,
  with `remote: error: cannot lock ref 'refs/heads/main': is at <C> but
  expected <P>` on stderr, and `main` is left at C. Receive-pack can also
  give the companion ref `atomic push failure`, or give the failing ref its
  own ref-update reason while the companion reads the transaction-wide one.
- git prints `[remote failure] (remote failed to report status)` for a ref
  whose status the remote never sent. Receive-pack applies the update
  before reporting, so such a ref may have been published.
- A narrow `git fetch --no-tags file://… refs/heads/main` into a depth-1
  clone, after `main` advanced by a PR merge whose branch is rooted 10
  commits below the boundary plus 20 more commits, left `.git/shallow`
  unchanged, and `git merge-tree --write-tree <tip> <B>` found the merge
  base (B's parent, the shallow boundary) with no deepening.
- `git merge-tree --write-tree` prints a tree id first even when it exits 1
  for a conflict; that tree holds conflict markers. With `-z` its fields
  are NUL-terminated, so the output ends in a NUL.
- Edits to adjacent lines conflict in a three-way merge; one unchanged line
  between them merges cleanly (checked with `git merge-file`). In the real
  `plugin.json` `"version"` and `"description"` are adjacent.
- `shlex.quote` leaves a string made only of `[\w@%+=:,./-]` unquoted.
- `git clone --depth 1 <plain path>` ignores `--depth`; the tests must clone
  through `file://`.
- `remote.origin.receivepack` set to a wrapper script is honoured for a
  `file://` remote, so a wrapper can count pushes and advance `main` before
  receive-pack advertises its refs.

## What We're NOT Doing

- No change to `.github/workflows/main.yml`, the checkout, the job graph,
  or the prepare, sign and attest tasks (`prerelease_prepare`,
  `release_prepare`, `_sign`, `prerelease_sign`, `release_sign`).
- No rebase, amend, re-tag or force-push, ever; no `--force-with-lease`.
- No deepening of the clone and no `--unshallow` (D4).
- No re-homing of CHANGELOG entries under `[Unreleased]` (D2).
- No change to the push's command text beyond `--porcelain` (Requirement
  2): the push's stall bound travels in its environment, and
  credential-helper hardening applies to the new fetch only.
- No signature for the stable job's `Finalise stable release` step; that job
  is not judged by the CI timing tool.
- No running, approving or cancelling of any release job or environment.
  Verification is by automated tests only; criterion 8 is the maintainer's.

## Implementation Approach

The domain is *publishing the built commit onto `main`*. Three pieces:

1. **`tasks/shared/push_report.py`** — pure: a `PushReport` parsed from
   `git push --porcelain` output and its `PushVerdict`. No I/O.
2. **`tasks/shared/main_publication.py`** — the bounded loop
   `publish_onto_main(checkout, built, kind, announce)` over a
   `MainCheckout` protocol; the value types `BuiltCommit`, `MainUpdate`,
   `ReleaseKind`, `FrozenFiles`, `Merged`, `Conflicted`, `PublishedMain`;
   the failures that stop finalise before any release is created, all
   under `MainPublicationError`; and `LocalCheckoutNotAdvancedError`,
   outside that family because it follows a published release. Each
   failure's message says exactly what reached the remote: most say
   nothing was pushed, `PushOutcomeUnknownError` says it is unknown, and
   `MainAlreadyHoldsTheBuiltCommitError` says `main` and the tag are
   published. The domain decides what every failure means and composes the
   merge commit's message; the adapter reports git's outcomes and raises
   only `CheckoutCommandError`, the one failure type the protocol declares.
   Unit-tested against an in-memory scripted checkout.
3. **`tasks/git.py` `ReleaseCheckout`** — the `MainCheckout` over an invoke
   `Context`. It replaces the `push` task and alone runs git, rendering
   refspecs and quoting arguments. It validates every object id it reads
   from git — commits and the merge tree — against `[0-9a-f]{40,64}`, so
   ids interpolated into later commands are safe by construction, and it
   turns any failed git command into `CheckoutCommandError`.

`tasks/release.py` defines the two `ReleaseKind`s beside the prepare tasks
whose rewrites they describe, and `_publish(context, kind)` composes the
pieces: publish onto `main`, release from the built tree, then settle the
checkout. Every phase starts with failing acceptance tests in the real-git
harness (built in Phase 1) and failing unit tests, then the minimum code,
then refactoring. Tests a phase lists as *regression guards* already pass
when written; they pin behaviour an earlier phase gave and are not part of
that phase's red-first check. The code sketches show shape and order of
checks; the formatter reflows them to 80 columns.

Each phase is independently mergeable and leaves finalise no less safe
than today: before Phase 2 every rejection still fails; before Phase 3 a
conflict still fails closed as a git failure on the merge path; before
Phase 4 an in-flight rejection fails as today.

## Phase 1: Read the push's outcome, and build the moving-remote harness

### Overview

Finalise pushes with `--porcelain`, records B, parses the per-ref result,
and on any rejection raises `PushRefusedError` naming each rejected ref; a
push without a definite status for every ref raises
`PushOutcomeUnknownError`. The uncontended path is unchanged. The real-git
harness every later phase uses is built here.

### Changes Required

#### 1. The moving-remote harness

**File**: `tests/integration/tasks/moving_main.py` (new)
**Changes**: a test-support module, no tests in it.

- `RemoteScript`: the one owner of the control-directory protocol shared by
  the Python side and the generated shell. It holds the control directory
  (under `tmp_path`, a sibling of the checkout, never inside it), generates
  the receive-pack wrapper and the `pre-receive` hook from the same path
  constants it writes, with absolute paths throughout, and exposes
  `move_before(push, sha)`, `drop_connection(push)`,
  `decline(push, message)`, `hold(push)`, `pushes` and the in-flight
  handshake. Push numbers are 1-based.
  - The wrapper (`remote.origin.receivepack` in the checkout) increments the
    push counter; when a dropped connection is scripted for that push it
    exits 1 at once; when a move is scripted it runs
    `git --git-dir=<remote> update-ref refs/heads/main <sha>`; then it runs
    `exec git receive-pack "$@"`.
  - The hook declines with the scripted message and exits 1 when a decline
    is scripted; when a hold is scripted it marks arrival, waits at most
    30 s for release, and on timeout prints
    `in-flight handshake timed out` and exits 1. It never updates a ref.
- `ReleaseRemote.seeded(tmp_path, monkeypatch)`: calls `isolate`, unsets
  `RELEASER_TOKEN`, checks `git version` is at least 2.38 and fails naming
  the floor otherwise, creates a non-bare `upstream` repository with
  `git init --initial-branch=main` holding 30 commits, a `plugin.json` with
  `"version": "1.2.3-pre.3"`, then `"name"`, then `"description"` — so a
  description edit merges cleanly with the version bump — and a
  `CHANGELOG.md` with `## [Unreleased]`. It then makes a bare `remote.git`
  from it with `receive.denyNonFastForwards true`.
- `remote.checkout()` → `JobCheckout`: `git clone --depth 1 file://…`,
  identity configured, the wrapper wired, then the version bump written
  (`plugin.json` to `1.2.3-pre.4`) as prepare would leave it. The staged
  manifest the task needs lives outside the checkout, so `git add .` never
  sweeps harness files into B.
- Moves, each committed in `upstream` and pushed to a hidden
  `refs/scripted/<n>` so the objects are already on the remote:
  `advance_main(commits=1, changes=None)`,
  `advance_main_with_pull_request(branch_commits=3, rooted_below=10,
  then_commits=20)`, `advance_main_before_push(n, …)`,
  `rewrite_main_before_push(n)` (resets `main` to a commit that does not
  contain B's parent), `advance_main_while_push_in_flight(n, …)` (Phase 4),
  `decline_push(n, message)`, `drop_push(n)`, `tag(name, on)`.
- Readings: `remote.main`, `remote.tag_object(name)`,
  `remote.tag_target(name)` (peeled), `remote.pushes`,
  `remote.merges_into_main_by(message_fragment)`, `remote.parents(sha)`,
  `remote.message(sha)`, `remote.main_history` (every value `main` held
  after each push, for ancestry assertions).
- `CommandLog(Context)`: a real `invoke.Context` that records every command
  it runs with its output and environment, with `fetches` and `pushes`
  filters.
- `ReleaseRecorder`: patches `github.create_release` and
  `github.upload_and_verify_release` with stand-ins that append, per call,
  the call's name, the remote's `main`, the remote's tag target, the
  checkout's `HEAD` and whether `git status --porcelain` is empty.
- `finalise(task, checkout)` → `FinaliseOutcome` (frozen dataclass:
  `commands`, `releases`, `stdout`, `error`, `tag_object`):
  `monkeypatch.chdir`, patches `version.read` and
  `release.RELEASE_MANIFEST` (as `_stage_manifest` does), records the local
  tag object before the first push, runs the task with a `CommandLog`.
- `assert_published_uncontended(outcome, remote)` and
  `assert_published_as_merge_onto(outcome, remote, tip)`: the criterion-1
  and criterion-2 checks in one place, including that the remote's tag
  object is the one recorded before the first push and that every value
  `main_history` held is an ancestor of the next.
- Calls `require("git")` so it skips locally without git and fails in CI.

`isolate` and `hermetic_environment` are imported from the unit tree's
`build_measurement/repositories.py` rather than moved: about ten unit
modules import them, and moving them is churn outside this item.

#### 2. The push report

**File**: `tasks/shared/push_report.py` (new)

```python
MAIN_BRANCH_REF = "refs/heads/main"


class PushVerdict(Enum):
    ACCEPTED = auto()
    REFUSED = auto()
    OUTCOME_UNKNOWN = auto()


@dataclass(frozen=True, slots=True)
class Updated: ...


@dataclass(frozen=True, slots=True)
class Rejection:
    by_remote: bool
    reason: str


@dataclass(frozen=True, slots=True)
class Unreported: ...


@dataclass(frozen=True, slots=True)
class RefStatus:
    destination: str
    summary: str
    outcome: Updated | Rejection | Unreported


@dataclass(frozen=True, slots=True)
class PushReport:
    statuses: tuple[RefStatus, ...]
    exited: int

    @classmethod
    def of(cls, porcelain: str, exited: int, tag_ref: str) -> Self: ...

    @property
    def rejections(self) -> tuple[RefStatus, ...]: ...

    @property
    def verdict(self) -> PushVerdict: ...
```

`of` reads only lines matching
`^(?P<flag>[ +\-*!=])\t(?P<source>[^\t]*):(?P<destination>[^\t]+)\t(?P<summary>.*)$`.
A non-`!` line is `Updated`. A `!` line whose summary begins
`[remote failure]` is `Unreported`: the remote may have applied it. Every
other `!` line is a `Rejection`: a summary of the form
`[rejected] (<reason>)` or `[remote rejected] (<reason>)` gives that
reason, and any other (`[no match]`, …) gives the reason
`unrecognised: <summary>`. The verdict is decided in this order:
`OUTCOME_UNKNOWN` when any ref is unreported, or the push exited non-zero
with no rejection (authentication, network, a dropped connection);
`REFUSED` when any ref is rejected; `ACCEPTED` only on exit 0 with an
`Updated` status for both `refs/heads/main` and the tag; anything else —
exit 0 with a ref's status missing — is `OUTCOME_UNKNOWN`. `PushReport.of`
takes the tag's destination ref so it can tell.

#### 3. Publishing onto `main`

**File**: `tasks/shared/main_publication.py` (new)

```python
RELEASE_TAG = re.compile(r"v[0-9A-Za-z.+-]+")


@dataclass(frozen=True, slots=True)
class BuiltCommit:
    sha: str
    parent: str
    tag: str

    def __post_init__(self) -> None:
        if not RELEASE_TAG.fullmatch(self.tag):
            raise ValueError(f"not a release tag: {self.tag!r}")


@dataclass(frozen=True, slots=True)
class MainUpdate:
    commit: str
    based_on: str
    merges: bool

    @classmethod
    def fast_forward_to(cls, built: BuiltCommit) -> Self:
        return cls(commit=built.sha, based_on=built.parent, merges=False)


class MainCheckout(Protocol):
    def push(self, update: MainUpdate, tag: str) -> PushReport: ...


@dataclass(frozen=True, slots=True)
class PublishedMain:
    update: MainUpdate

    @property
    def tip(self) -> str:
        return self.update.commit

    @property
    def merged(self) -> bool:
        return self.update.merges


class MainPublicationError(RuntimeError): ...


class PushRefusedError(MainPublicationError):
    def __init__(self, report: PushReport) -> None:
        self.report = report
        super().__init__(
            "the push was refused: "
            + "; ".join(
                f"{s.destination} {s.summary}" for s in report.rejections
            )
            + "; nothing was pushed and no release was created"
        )


class PushOutcomeUnknownError(MainPublicationError):
    def __init__(self, report: PushReport, built: BuiltCommit) -> None:
        self.report = report
        self.built = built
        super().__init__(
            f"git push exited {report.exited} without a definite status "
            f"for every ref, so whether main and {built.tag} reached the "
            f"remote is unknown. git's error above says why: an "
            f"authentication or connection failure before transfer means "
            f"nothing was published, so re-run. If the remote holds "
            f"{built.tag}, do not re-run: no task creates a release for an "
            f"existing tag, so a maintainer creates it by hand"
        )


def publish_onto_main(
    checkout: MainCheckout, built: BuiltCommit
) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    report = checkout.push(update, built.tag)
    verdict = report.verdict
    match verdict:
        case PushVerdict.ACCEPTED:
            return PublishedMain(update=update)
        case PushVerdict.REFUSED:
            raise PushRefusedError(report)
        case PushVerdict.OUTCOME_UNKNOWN:
            raise PushOutcomeUnknownError(report, built)
        case _:
            assert_never(verdict)
```

`kind` and `announce` arrive in Phase 2 with the tests that demand them.
The verdict is bound once and matched exhaustively through `assert_never`,
so every verdict added later forces a decision here.
`PushOutcomeUnknownError` deliberately never says unconditionally that
nothing was published.

#### 4. The release checkout

**File**: `tasks/git.py`
**Changes**: replace the `push` task with `ReleaseCheckout`, keeping the
token URL rewrite.

```python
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


class ReleaseCheckout:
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
            f"git push --porcelain --atomic {remote} "
            f"{branch} 'refs/tags/{tag}'",
            env=environment,
            warn=True,
        )
        return PushReport.of(result.stdout, result.exited, f"refs/tags/{tag}")

    def _output(self, command: str) -> str:
        try:
            return self._context.run(command, hide=True).stdout.strip()
        except UnexpectedExit as failure:
            raise CheckoutCommandError(command) from failure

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
```

`CheckoutCommandError(RuntimeError)` lives in `main_publication.py` with
the protocol that declares it.

`_output` never sets `warn`, so any non-zero exit raises
`CheckoutCommandError`. Only the push and (from Phase 2) the ancestry
check and `merge-tree` run with `warn=True`, and each reads the exit code
before its output; the fetch and the fast-forward raise on any non-zero
exit. The push's command text is today's plus `--porcelain`. Its
environment carries a dead-connection bound — under 1 byte a second for
ten minutes, which receive-pack's keepalives always beat while the server
works — so a dead HTTPS connection frees the release lock without
aborting a push the server is still applying. Under the token the
environment also empties the credential-helper list, so no helper can
store the token. The push is not hidden, so its porcelain lines and git's
stderr reach the job log. The token stays an unexpanded shell variable
inside double quotes and, as today, is only added to an `https` origin; a
non-`https` origin is pushed to as `origin`, without the token. The token
goes to whatever host `origin` names, as today; `actions/checkout` sets
it. The tag is safe to single-quote because `BuiltCommit` admits only
release tags, and every object id is validated where it is read. The
existing docstring's *why* (atomicity, the hour-long token) moves to the
class docstring.

#### 5. `_publish`

**File**: `tasks/release.py`

```python
def _publish(context: Context) -> None:
    resolved_version = str(version.read(context, print_to_stdout=False))
    _assert_no_leaked_artifacts(context)
    _assert_staged_manifest_is_current(resolved_version)
    git.commit_version(context)
    git.tag_version(context)
    checkout = git.ReleaseCheckout(context)
    publish_onto_main(checkout, checkout.built_commit(f"v{resolved_version}"))
    _release_from_the_built_tree(context, resolved_version)


def _release_from_the_built_tree(
    context: Context, resolved_version: str
) -> None:
    github.create_release(context, target_version=resolved_version)
    github.upload_and_verify_release(context, resolved_version)
```

**File**: `tests/integration/tasks/test_release.py` — in
`TestPrereleaseFinalise`, `TestLeakedArtifactGuard._publish` and
`TestStagedManifestGuard._publish`, replace `mocker.patch.object(tgit,
"push")` with patches at the names `release.py` looks up:
`mocker.patch.object(tgit, "ReleaseCheckout")` and
`mocker.patch.object(tr, "publish_onto_main")`. The guard tests keep
asserting the guards run before `commit_version`.

### Tests, red first

- `tests/unit/tasks/shared/test_push_report.py`: parses an accepted push
  (`HEAD:refs/heads/main` fast-forward, `<sha>:refs/heads/main`
  fast-forward, `[new tag]`) as `ACCEPTED`; each of `fetch first`,
  `non-fast-forward`, `already exists`, `pre-receive hook declined` and a
  `[no match]` line as `REFUSED`; a
  `[remote failure] (remote failed to report status)` line, alone or
  beside a rejection, as `OUTCOME_UNKNOWN`; a non-zero exit with no status
  lines, exit 0 with no status lines, and exit 0 with `main` updated but
  no status for the tag, each as `OUTCOME_UNKNOWN`; ignores `To …`, `Done`
  and stderr hint lines.
- `tests/unit/tasks/shared/test_main_publication.py` with a
  `ScriptedCheckout` fake: one accepted push returns `PublishedMain` at B
  with `merged` false; a refused push raises `PushRefusedError` naming every
  rejected ref and its reason; an unknown outcome — no status lines, or a
  `[remote failure]` ref — raises `PushOutcomeUnknownError` keeping the
  report and the built commit, naming the exit code and the tag, saying
  an authentication or connection failure before transfer published
  nothing, saying not to re-run if the remote holds the tag because the
  release must be created by hand, and never saying unconditionally
  that nothing was published; `BuiltCommit` rejects a tag holding a
  quote or space.
- `tests/unit/tasks/test_git.py`: `TestReleaseCheckout` replaces `TestPush`:
  the push command is exactly
  `git push --porcelain --atomic origin HEAD 'refs/tags/v1.2.3'` without a
  token, run with `warn=True`, without `replace_env`, and with exactly the
  dead-connection bound in its environment; with `RELEASER_TOKEN` and
  origin `https://github.com/o/r.git` the remote is
  `https://x-access-token:"${RELEASER_TOKEN}"@github.com/o/r.git`, the
  environment also empties the credential-helper list, and the command
  never holds the secret's value; an origin path holding a space stays
  one shell word; an `http://` origin under `RELEASER_TOKEN` is pushed to
  as `origin` and never carries the token; a merging update pushes
  `<sha>:refs/heads/main`; no push command holds a `+` refspec, `--force`
  or `--force-with-lease`; `built_commit` reads `HEAD` and its parent and
  raises `CheckoutCommandError` for output that is not an object id;
  `_object_id` accepts 40 and 64 lowercase hex characters and rejects 39,
  65 and uppercase; a failing `_output` command raises
  `CheckoutCommandError`.
- `tests/integration/tasks/test_finalise_onto_a_moving_main.py`,
  parametrised over `prerelease_finalise` and `release_finalise`:
  - `test_an_unmoved_main_gets_the_built_commit_in_one_push` (criterion 1):
    `assert_published_uncontended` — the one push command is exactly
    `git push --porcelain --atomic origin HEAD 'refs/tags/v1.2.3-pre.4'`,
    no fetch, remote `main` is B, the tag object is the recorded one and
    peels to B, no merge commit, release calls after the push. Red today:
    the push has no `--porcelain`.
  - `test_an_existing_tag_fails_after_one_push_without_a_release`
    (criterion 6, first case): raises `PushRefusedError` naming the tag
    and `already exists`, one push, no release. Red today: the error is
    `UnexpectedExit`.
  - `test_a_hook_rejection_fails_after_one_push_without_a_release`
    (criterion 6, third case): raises `PushRefusedError` naming the
    hook's reason, one push, no release. Red today, likewise.
  - `test_a_dropped_connection_reports_an_unknown_outcome_without_a_release`:
    the wrapper drops the first push; raises `PushOutcomeUnknownError`
    naming the exit code and the tag, one push, no release, remote `main`
    unchanged and no tag. Red today, likewise.

### Success Criteria

#### Automated Verification

- [x] The new tests fail first for the stated reason, then pass:
      `mise run test:unit:tasks --filter "push_report or main_publication or ReleaseCheckout"`
      and `mise run test:integration:tasks --filter finalise_onto_a_moving_main`
- [x] `mise run test:integration:tasks --filter test_release` passes
- [x] `mise run build-system:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] None.

#### Implementation Notes

- Red evidence: the unit modules failed on import (`push_report`,
  `main_publication`) and `ReleaseCheckout`/`_object_id` were missing. The
  acceptance tests were run against the original `push` task restored
  temporarily: the uncontended case failed on the command lacking
  `--porcelain`; the tag, hook and dropped-connection cases failed with
  `UnexpectedExit` instead of the named errors.
- The harness carries only what Phase 1's tests use (decline, drop, tag);
  the moves are added in Phase 2 with the tests that need them (D18).
- `PushReport` keeps the tag's destination ref it was read against, so its
  verdict can require both refs' statuses.

---

## Phase 2: Merge the built commit into a moved `main`, at most 4 pushes

### Overview

On a moved-`main` rejection, fetch the tip and confirm it: refuse when it
has not moved, stop when it already holds B, refuse when it no longer
descends from the push's base, and refuse a stable release whose CHANGELOG
moved. Then merge off-tree, announce the merge, and push the merge commit
with the unchanged tag, up to 4 pushes. Release from B's tree, then settle
the checkout by fast-forwarding it.

### Changes Required

#### 1. The moved-`main` verdict

**File**: `tasks/shared/push_report.py`
**Changes**: add `PushVerdict.MAIN_MOVED`, decided after `OUTCOME_UNKNOWN`
and before `REFUSED`: the `refs/heads/main` status is `[rejected]` with
reason `fetch first` or `non-fast-forward`, and every other rejected ref's
reason is `atomic push failed`. Anything else rejected stays `REFUSED`.

#### 2. The bounded loop and release kinds

**File**: `tasks/shared/main_publication.py`

```python
MAXIMUM_PUSHES = 4


@dataclass(frozen=True, slots=True)
class FrozenFiles:
    paths: tuple[str, ...]
    why: str


@dataclass(frozen=True, slots=True)
class ReleaseKind:
    frozen: FrozenFiles | None


@dataclass(frozen=True, slots=True)
class Merged:
    commit: str


def publish_onto_main(
    checkout: MainCheckout,
    built: BuiltCommit,
    kind: ReleaseKind,
    announce: Callable[[str], None],
) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    for push in range(1, MAXIMUM_PUSHES + 1):
        report = checkout.push(update, built.tag)
        verdict = report.verdict
        match verdict:
            case PushVerdict.ACCEPTED:
                return PublishedMain(update=update)
            case PushVerdict.REFUSED:
                raise PushRefusedError(report)
            case PushVerdict.OUTCOME_UNKNOWN:
                raise PushOutcomeUnknownError(report, built)
            case PushVerdict.MAIN_MOVED:
                tip = _confirm_main_moved(checkout, update, built, report)
            case _:
                assert_never(verdict)
        if push == MAXIMUM_PUSHES:
            raise MainKeptMovingError(built, pushes=push)
        _refuse_frozen_files_changed(checkout, built, tip, kind)
        announce(f"main moved; merging into {tip}")
        update = _merge_onto(checkout, tip, built)
    raise AssertionError


def _confirm_main_moved(
    checkout: MainCheckout,
    update: MainUpdate,
    built: BuiltCommit,
    report: PushReport,
) -> str:
    with _translating(MainCouldNotBeFetchedError(built)):
        tip = checkout.fetch_main()
    if tip == update.based_on:
        raise PushRefusedError(report, main_unmoved_at=tip)
    with _translating(GitFailedAfterARejectionError(built, tip)):
        holds_built = checkout.contains(tip, built.sha)
        descends = checkout.contains(tip, update.based_on)
    if holds_built:
        raise MainAlreadyHoldsTheBuiltCommitError(built, tip)
    if not descends:
        raise MainHistoryRewrittenError(built, update.based_on, tip)
    return tip


def _merge_onto(
    checkout: MainCheckout, tip: str, built: BuiltCommit
) -> MainUpdate:
    with _translating(GitFailedAfterARejectionError(built, tip)):
        merged = checkout.merge_onto(tip, built.sha, built.merge_message)
    return MainUpdate(commit=merged.commit, based_on=tip, merges=True)


@contextmanager
def _translating(failure: Exception) -> Iterator[None]:
    try:
        yield
    except CheckoutCommandError as cause:
        raise failure from cause
```

The loop raises `MainKeptMovingError` where the decision is made: the 4th
rejection is still confirmed by a 4th fetch first, so `main kept moving`
is only reported once a fetch shows `main` moved, and a rewritten or
already-published `main` is named instead. The closing `raise
AssertionError` only satisfies the type checker. `BuiltCommit.merge_message`
is `Merge <tag> into main [skip ci]`, so the `[skip ci]` rule is the
domain's and is checked by its unit tests. `_translating` catches only the
protocol's `CheckoutCommandError`, so a programming error is never
relabelled as a git failure; it serves the fetch, the merge path,
`_refuse_frozen_files_changed`'s `files_changed` and `settle` alike. The
final shape of the loop is the implementer's, as long as the unit tests
below hold.

`PushRefusedError` gains an optional `main_unmoved_at`; when given its
message adds `; a fetch found main still at <sha>, so main did not move`.

`PublishedMain` gains `settle(branch: LocalBranch)`, where `LocalBranch`
is a one-method protocol (`fast_forward_to(commit)`) that
`ReleaseCheckout` also satisfies. It fast-forwards only when `merged`,
translating a `CheckoutCommandError` into
`LocalCheckoutNotAdvancedError(tip)`.
`LocalCheckoutNotAdvancedError(RuntimeError)` lives in
`main_publication.py`, deliberately outside `MainPublicationError`, and
says `the release is published and main is at <tip>; only this checkout
could not fast-forward to it — do not re-run the release`.

The `MainCheckout` protocol gains `fetch_main() -> str`,
`contains(tip, commit) -> bool`,
`files_changed(base, tip, paths) -> tuple[str, ...]` and
`merge_onto(tip, commit, message) -> Merged`. Every method raises only
`CheckoutCommandError` when git fails; the protocol's docstring says so.

New failures, each under `MainPublicationError` (finalise stopped before
creating any release), each keeping the values its message is built from
and formatting the message itself:

- `MainKeptMovingError(built, pushes)`:
  `main kept moving: 4 pushes of v<version> were rejected because main had
  moved on; nothing was pushed and no release was created`.
- `MainChangedAFrozenFileError(built, tip, files, frozen)`:
  `<files, comma-separated> changed on main (now <tip>) after v<version>
  was prepared from <parent>: <frozen.why>; nothing was pushed and no
  release was created; re-run the release`.
- `MainHistoryRewrittenError(built, based_on, tip)`:
  `main at <tip> no longer contains <based_on>, which v<version> was built
  on; main's history was rewritten, so nothing was pushed and no release
  was created`.
- `MainAlreadyHoldsTheBuiltCommitError(built, tip)`:
  `main at <tip> already contains v<version>'s commit <sha>, although git
  reported the push rejected; main and the tag are published but no
  release was created. Do not re-run: no task creates a release for an
  existing tag, so a maintainer creates it by hand`.
- `MainCouldNotBeFetchedError(built)`:
  `main could not be fetched after the push of v<version> was rejected;
  nothing was pushed and no release was created`.
- `GitFailedAfterARejectionError(built, tip)`:
  `git failed after the push of v<version> was rejected, with main at
  <tip>; nothing was pushed and no release was created`.

`_refuse_frozen_files_changed` raises `MainChangedAFrozenFileError` when
`kind.frozen` is set and
`checkout.files_changed(built.parent, tip, kind.frozen.paths)` is
non-empty.

**File**: `tasks/release.py` — add `CHANGELOG` and `REPO_ROOT` to the
existing `from .shared.paths import (...)`, and beside the prepare tasks:

```python
PRERELEASE = ReleaseKind(frozen=None)
STABLE = ReleaseKind(
    frozen=FrozenFiles(
        paths=(str(CHANGELOG.relative_to(REPO_ROOT)),),
        why=(
            "release:prepare filed every [Unreleased] entry under its "
            "heading, so entries merged since would be filed under a "
            "version that does not contain them"
        ),
    )
)
```

#### 3. The checkout's new operations

**File**: `tasks/git.py` `ReleaseCheckout`

```python
    def fetch_main(self) -> str:
        self._run_or_raise(
            "git -c credential.helper= fetch --no-tags "
            f"{shlex.quote(self._origin_url())} {MAIN_BRANCH_REF}",
            env={**STALLED_FETCH_BOUND, "GIT_TERMINAL_PROMPT": "0"},
        )
        return _object_id(self._output("git rev-parse FETCH_HEAD"))

    def contains(self, tip: str, commit: str) -> bool:
        command = f"git merge-base --is-ancestor {commit} {tip}"
        result = self._context.run(command, hide=True, warn=True)
        if result.exited not in (0, 1):
            raise CheckoutCommandError(command)
        return result.exited == 0

    def files_changed(
        self, base: str, tip: str, paths: tuple[str, ...]
    ) -> tuple[str, ...]:
        listed = self._output(
            f"git diff --name-only {base} {tip} -- {shlex.join(paths)}"
        )
        return tuple(listed.splitlines())

    def merge_onto(self, tip: str, commit: str, message: str) -> Merged:
        command = (
            "git merge-tree --write-tree -z --name-only --no-messages "
            f"{tip} {commit}"
        )
        result = self._context.run(command, hide=True, warn=True)
        if result.exited != 0:
            raise CheckoutCommandError(command)
        tree = _object_id(result.stdout.split("\0")[0])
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
```

`_run_or_raise(command, env=None)` runs a visible command and turns a
non-zero exit into `CheckoutCommandError`. `STALLED_FETCH_BOUND` is
`GIT_HTTP_LOW_SPEED_LIMIT=1000` for 60 s: the fetch is read-only, so
aborting a slow one is harmless and frees the release lock within a
minute. Both bounds apply to HTTPS transports only.

The fetch always uses the origin URL as `git remote get-url origin` reports
it — never the token URL — with credential helpers disabled and no
terminal prompt, so no credential is offered, stored or asked for. It
writes only `FETCH_HEAD`, and a stalled transfer fails within a minute;
a failed fetch raises before `FETCH_HEAD` is read, so a stale value from
prepare's pull is never mistaken for the tip.
Nothing writes git config or remote URLs. `merge-tree` and `commit-tree`
touch neither the index nor the working tree, and `merge_onto` reads
`merge-tree`'s output only after a zero exit, so a conflicted tree can
never reach `commit-tree`.

#### 4. `_publish` and the two tasks

**File**: `tasks/release.py`

```python
def _publish(context: Context, kind: ReleaseKind) -> None:
    ...
    checkout = git.ReleaseCheckout(context)
    published = publish_onto_main(
        checkout, checkout.built_commit(f"v{resolved_version}"), kind, print
    )
    _release_from_the_built_tree(context, resolved_version)
    published.settle(checkout)
```

`prerelease_finalise` passes `PRERELEASE`; `release_finalise` passes
`STABLE`. The uncontended path settles without a command, so its commands
are unchanged. In `test_release.py`, every direct `tr._publish(ctx)` call
in `TestLeakedArtifactGuard` and `TestStagedManifestGuard` becomes
`tr._publish(ctx, tr.PRERELEASE)`.

**File**: `tasks/README.md` — "System prerequisites" gains git 2.38 or
later (for `git merge-tree --write-tree`), which the finalise tasks and
`test:integration:tasks` need.

### Tests, red first

- `test_push_report.py`: `fetch first` and `non-fast-forward` with the
  tag's `atomic push failed` are `MAIN_MOVED`; regression guards:
  `fetch first` with a `[remote failure]` tag stays `OUTCOME_UNKNOWN`;
  `fetch first` with the tag `already exists`, and a `[remote rejected]`
  on `main`, stay `REFUSED`.
- `test_main_publication.py` (scripted fake, announcements recorded as
  data):
  - a moved `main` then an accepted push: fetches once, merges B onto the
    fetched tip with the message `Merge v1.2.3 into main [skip ci]`,
    pushes a merging update with the same tag, announces one
    `main moved; merging into <tip>`, returns `merged` true;
  - four moved-`main` rejections: exactly 4 pushes, 4 fetches and 3
    merges, raises `MainKeptMovingError` whose message starts
    `main kept moving`, never pushes a fifth time;
  - three rejections then acceptance: 4 pushes, 3 announcements naming 3
    tips, each merge onto the newest tip with B as second parent;
  - moved then refused: 2 pushes, raises `PushRefusedError`, no second
    fetch;
  - a fetched tip equal to the push's base: raises `PushRefusedError`
    whose message says a fetch found `main` unmoved;
  - a fetched tip that contains B: raises
    `MainAlreadyHoldsTheBuiltCommitError`, no merge, no further push;
  - a fetched tip that does not contain the push's base: raises
    `MainHistoryRewrittenError` naming both, no merge; on a retry the base
    checked is the previous tip;
  - a fetch raising `CheckoutCommandError` raises
    `MainCouldNotBeFetchedError`; a `contains`, `files_changed` or
    `merge_onto` raising it raises `GitFailedAfterARejectionError` naming
    the tip, chained to the cause; any other exception from the checkout
    propagates unchanged;
  - a message contract, parametrised over every failure: each
    `MainPublicationError` raised after a rejection, except
    `MainAlreadyHoldsTheBuiltCommitError` and `PushOutcomeUnknownError`,
    contains `nothing was pushed and no release was created`;
    `MainAlreadyHoldsTheBuiltCommitError` says `main` and the tag are
    published, not to re-run, and that the release is created by hand;
    `LocalCheckoutNotAdvancedError` says `do not re-run the release`;
    neither of those claims nothing was pushed;
  - a kind freezing `CHANGELOG.md` with it changed: raises
    `MainChangedAFrozenFileError` naming `CHANGELOG.md` after one push, no
    merge; a kind freezing another file names that file instead; a kind
    with nothing frozen asks for no changed files and merges; a clean
    first advance then a `CHANGELOG.md` change raises after exactly 2
    pushes, diffing from B's parent both times;
  - `settle` fast-forwards only when merged, and turns a
    `CheckoutCommandError` into `LocalCheckoutNotAdvancedError`, which is
    not a `MainPublicationError`.
- `test_git.py`: `fetch_main` runs exactly
  `git -c credential.helper= fetch --no-tags https://github.com/o/r.git
  refs/heads/main` with `GIT_TERMINAL_PROMPT=0`,
  `GIT_HTTP_LOW_SPEED_LIMIT=1000` and `GIT_HTTP_LOW_SPEED_TIME=60`, and
  under `RELEASER_TOKEN` never contains `x-access-token` or
  `RELEASER_TOKEN`; a failing fetch raises `CheckoutCommandError` and runs
  no `rev-parse FETCH_HEAD`; a `FETCH_HEAD` that is not an object id
  raises; `contains` maps exit 0 and 1 and raises on any other;
  `merge_onto` quotes the message, returns the validated commit, raises
  for a tree id or `commit-tree` output that is not an object id, and on
  any non-zero `merge-tree` exit raises without running `commit-tree`;
  `fast_forward_to` runs exactly `git merge --ff-only <sha>`; no
  `ReleaseCheckout` command runs `git config` or `git remote set-url`.
- `test_release.py`: on a merged publication with a successful upload,
  `settle` runs once, after both release calls; when
  `upload_and_verify_release` raises, `settle` is never called.
- `test_finalise_onto_a_moving_main.py`, both tasks:
  - `test_main_advanced_by_one_commit_gets_a_merge_of_the_built_commit`
    (criterion 2, `fetch first`): `assert_published_as_merge_onto` — exit
    zero; remote `main` is a merge whose parents are `[advanced tip, B]`;
    its message contains `[skip ci]`; one `main moved; merging into
    <advanced tip>` line; the tag object is the recorded one and peels to
    B; the recorder shows both release calls after the remote holds the
    merge and the tag, with the checkout at B and clean; after finalise the
    checkout's `HEAD` is the merge and `git status --porcelain` is empty.
  - `test_main_advanced_by_a_pull_request_and_twenty_commits_gets_a_merge_without_deepening`
    (criterion 2): the same checks, plus `.git/shallow` unchanged after the
    fetch.
  - `test_a_non_fast_forward_rejection_takes_the_merge_path` (criterion 2):
    after `main` advances, the checkout fetches the advanced tip into a
    ref before finalise runs and the remote stays there, so the first
    push's logged porcelain reads `(non-fast-forward)`; then the same
    checks.
  - `test_a_clean_change_to_a_bump_owned_file_is_merged` (criterion 5,
    second case): `main` changes `plugin.json`'s description line;
    publishes as in criterion 2.
  - `test_main_moving_before_three_pushes_succeeds_on_the_fourth_push`
    (criterion 3): 4 pushes, the log names the 3 tips,
    `assert_published_as_merge_onto` against the newest tip, and exactly
    one merge commit with message `Merge v1.2.3-pre.4 into main` on remote
    `main`.
  - `test_main_moving_before_every_push_fails_saying_it_kept_moving`
    (criterion 4): 4 pushes, non-zero exit with `MainKeptMovingError`,
    remote `main` is the last scripted tip, no `v1.2.3-pre.4` tag, no
    release call.
  - `test_a_rewritten_main_fails_without_merging`: `main` is rewritten
    before the first push; one push, non-zero exit with
    `MainHistoryRewrittenError`, remote `main` is the rewritten commit, no
    tag, no release.
  - `test_a_hook_rejection_after_a_merge_fails_after_two_pushes`
    (criterion 6, fourth case): 2 pushes, one fetch, no release.
  - Regression guard: `test_an_existing_tag_with_a_moved_main_fails_after_one_push`
    (criterion 6, second case): one push, no fetch.
- `test_finalise_onto_a_moving_main.py`, CHANGELOG (criterion 9):
  - `test_a_stable_release_refuses_a_main_whose_changelog_moved`:
    `release_finalise`, `main` advances with a `CHANGELOG.md` entry under
    `### Added`: non-zero exit with `MainChangedAFrozenFileError` naming
    `CHANGELOG.md` and the tip, one push, nothing pushed, no release.
  - `test_a_stable_release_refuses_a_changelog_moved_on_a_retry`:
    `release_finalise`, a clean first advance, then a `CHANGELOG.md`
    advance before the second push: non-zero exit after 2 pushes, nothing
    pushed, no release.
  - `test_a_prerelease_merges_a_main_whose_changelog_moved`:
    `prerelease_finalise`, same advance: publishes as in criterion 2.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks --filter "push_report or main_publication or ReleaseCheckout"`
      and `mise run test:integration:tasks --filter "finalise_onto_a_moving_main or test_release"`
- [x] `mise run build-system:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] None.

#### Implementation Notes

- Red evidence: with the new failure names stubbed, all 19 merge-path and
  CHANGELOG acceptance cases failed with
  `PushRefusedError: ... refs/heads/main [rejected] (fetch first) ...`,
  while Phase 1's cases and the existing-tag regression guard passed. The
  unit layers failed on the missing `MAIN_MOVED` verdict, the missing
  domain names, the missing `ReleaseCheckout` operations and the missing
  `PRERELEASE`/`STABLE` kinds.
- Two Phase 1 `test_push_report.py` cases that expected `fetch first` and
  `non-fast-forward` beside `atomic push failed` to be `REFUSED` now assert
  `MAIN_MOVED`, as this phase intends.
- `test_main_advanced_by_a_pull_request_and_twenty_commits_gets_a_merge_without_deepening`
  is named `test_a_pull_request_and_twenty_commits_on_main_merge_without_deepening`:
  the plan's name does not fit the 80-column line ruff enforces.
- The harness gained the moves (`advance_main`,
  `advance_main_with_pull_request`, `advance_main_before_push`,
  `rewrite_main_before_push`), `merges_into_main_by`,
  `JobCheckout.fetch_main_into_a_ref` and `assert_published_as_merge_onto`.
- The acceptance suite runs 29 real-git cases in about a minute alone; it
  took about four minutes inside the bare `mise run`, alongside the other
  lanes.

---

## Phase 3: Fail closed on a conflict, naming the paths

### Overview

After Phase 2 a conflict already fails closed — `merge-tree`'s exit 1
raises `CheckoutCommandError`, surfacing as
`GitFailedAfterARejectionError`, and nothing is pushed — but it names no
paths. This phase reports the conflict as such.

### Changes Required

**File**: `tasks/shared/main_publication.py` — add
`Conflicted(paths: tuple[str, ...])`; `merge_onto` returns
`Merged | Conflicted`; `_merge_onto` raises
`BuiltCommitConflictsWithMainError(MainPublicationError)` for a
`Conflicted`, carrying `built`, `tip` and `paths`, with the message
`v<version> conflicts with main at <tip> in: <path>, <path>; nothing was
pushed and no release was created`.

**File**: `tasks/git.py` `ReleaseCheckout.merge_onto` — exit 1 returns
`Conflicted` with the non-empty NUL-separated fields after the tree id;
any other non-zero exit still raises `CheckoutCommandError`. Neither
reads the tree id.

### Tests, red first

- `test_git.py`: `merge_onto` turns exit 1 with output
  `<tree>\0plugin.json\0cli/Cargo.lock\0` into
  `Conflicted(paths=("plugin.json", "cli/Cargo.lock"))` exactly and runs
  no `commit-tree`; exit 2 raises `CheckoutCommandError`.
- `test_main_publication.py`: a conflict on the first merge raises
  `BuiltCommitConflictsWithMainError` after one push; on the second merge
  after exactly 2 pushes; no further fetch.
- `test_finalise_onto_a_moving_main.py`, both tasks (criterion 5):
  - `test_a_conflicting_advance_fails_naming_the_paths`: `main` changes
    `plugin.json`'s version line; raises
    `BuiltCommitConflictsWithMainError` whose message reads
    `conflicts with main at <tip> in: plugin.json;`, one push, remote
    `main` unchanged by finalise, no tag, no release. Red after Phase 2:
    the error is `GitFailedAfterARejectionError`.
  - `test_a_clean_then_conflicting_advance_fails_naming_the_paths_after_two_pushes`.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:integration:tasks --filter "finalise_onto_a_moving_main and conflict"`
      and `mise run test:unit:tasks --filter "main_publication or ReleaseCheckout"`
- [x] `mise run build-system:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] None.

#### Implementation Notes

- Red evidence: the unit modules first failed on import (`Conflicted`,
  `BuiltCommitConflictsWithMainError`). With both names stubbed, the domain
  cases failed on `'Conflicted' object has no attribute 'commit'`, the
  adapter cases on `CheckoutCommandError` from `merge-tree`'s exit 1, the
  message contract on an empty message, and all four acceptance cases with
  `GitFailedAfterARejectionError`, as the plan predicted.
- Phase 2's `test_a_failed_merge_never_commits` was parametrised over exits
  1 and 2; it now covers exit 2 only, and exit 1 has its own cases.
- `test_a_clean_then_conflicting_advance_fails_naming_the_paths_after_two_pushes`
  is named `test_a_clean_then_conflicting_advance_names_the_paths_after_two_pushes`
  to fit the 80-column line.
- Real git 2.56 lists each conflicted path once under `--name-only`, so
  `plugin.json` is named once although it holds three stages.
- The bare `mise run` was taken once, at the end of Phase 5, for Phases 3
  to 5.

---

## Phase 4: Survive `main` moving while the push is in flight

### Overview

When `main` moves between the remote's advertisement and its ref update,
receive-pack's ref lock fails and git reports `[remote rejected]` with a
ref-update reason. That reason alone cannot prove `main` moved, so finalise
confirms it with the fetch it needs anyway.

### Changes Required

**File**: `tasks/shared/push_report.py` — add
`PushVerdict.MAIN_MAY_HAVE_MOVED`, decided with `MAIN_MOVED` after
`OUTCOME_UNKNOWN` and before `REFUSED`: `refs/heads/main` is
`[remote rejected]` with a ref-update reason — `atomic transaction failed`,
`failed to update ref`, `incorrect old value provided`, or one beginning
`cannot lock ref 'refs/heads/main'` — and every other rejected ref is
`[rejected] (atomic push failed)` or `[remote rejected]` with a companion
reason: `atomic push failure`, `atomic transaction failed`, or exactly the
reason `main` received. A ref-update failure naming any other ref, such as
`cannot lock ref 'refs/tags/…'`, is that ref's own rejection and stays
`REFUSED`, as Requirement 6 asks. That guard holds only for servers that
report per-ref reasons: stock receive-pack gives every ref
`atomic transaction failed` whichever ref's lock failed, so porcelain
cannot attribute a transaction-wide failure, and the fetch (D10) is the
only discriminator. If such a failure was the tag's own while `main` also
moved, finalise makes at most one more push, which the remote refuses on
`already exists`; no release is created.

**File**: `tasks/shared/main_publication.py` — add
`PushVerdict.MAIN_MAY_HAVE_MOVED` to the `MAIN_MOVED` case of the `match`;
`assert_never` fails type-checking until it is.

**File**: `tests/integration/tasks/moving_main.py` —
`advance_main_while_push_in_flight(n)` scripts a hold for push `n` and
starts a daemon thread that waits at most 30 s for the hook's arrival
marker, runs `git --git-dir=<remote> update-ref refs/heads/main <scripted
sha>` from the test process, then marks release. The fixture joins the
thread with a timeout and fails with `in-flight handshake timed out` if the
join expires or the thread never saw arrival.

### Tests, red first

- `test_push_report.py`: `[remote rejected] (atomic transaction failed)` on
  both refs; `main` `(failed to update ref)` with the tag
  `(atomic push failure)`; `main`
  `(cannot lock ref 'refs/heads/main': is at … but expected …)` with the
  tag `(atomic transaction failed)`; `main`
  `(incorrect old value provided)`; both refs `(failed to update ref)`,
  the tag matching `main`'s reason exactly — each `MAIN_MAY_HAVE_MOVED`.
  Stay `REFUSED`: `(pre-receive hook declined)`; a ref-update reason on
  `main` with the tag `already exists`; `main`
  `(cannot lock ref 'refs/heads/main': …)` with the tag
  `(failed to update ref)`. Regression guard, for servers that report
  per-ref reasons: `main` `(atomic transaction failed)` with the tag
  `(cannot lock ref 'refs/tags/v1.2.3': …)` stays `REFUSED`. Regression
  guard: `main` `[remote rejected] (atomic transaction failed)` with the
  tag `[remote failure]` stays `OUTCOME_UNKNOWN`.
- `test_main_publication.py`: `MAIN_MAY_HAVE_MOVED` with a moved tip
  merges and retries; with an unmoved tip raises `PushRefusedError` after
  one fetch; on the 4th push with an unmoved tip raises `PushRefusedError`,
  not `MainKeptMovingError`.
- `test_finalise_onto_a_moving_main.py`, both tasks:
  `test_main_moving_while_the_push_is_in_flight_takes_the_merge_path`
  (criterion 2, in-flight): the first push's logged porcelain reads
  `[remote rejected]`, then `assert_published_as_merge_onto` against the
  tip the thread moved `main` to.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:integration:tasks --filter in_flight` and
      `mise run test:unit:tasks --filter "push_report or main_publication"`
- [x] `mise run build-system:check` passes
- [x] `mise run` exits 0

#### Manual Verification

- [x] None.

#### Implementation Notes

- Red evidence: six `test_push_report.py` cases failed on the missing
  `PushVerdict.MAIN_MAY_HAVE_MOVED`; the three `test_main_publication.py`
  cases failed with `PushRefusedError` naming
  `[remote rejected] (atomic transaction failed)` and no fetch; both
  in-flight acceptance cases failed with `PushRefusedError`, git's stderr
  reading `remote: error: cannot lock ref 'refs/heads/main': is at <C> but
  expected <P>` — the real lock failure the harness was built to produce.
  The refused and unknown guards passed before the change, as guards.
- Phase 2's `test_push_report.py` case that expected `main`
  `[remote rejected] (atomic transaction failed)` beside the tag's
  `[rejected] (atomic push failed)` to be `REFUSED` now pairs a declined
  `main` with that tag instead; the original pair is `MAIN_MAY_HAVE_MOVED`,
  as this phase intends.
- The in-flight handshake is joined at the end of `JobCheckout.finalise`
  rather than in the fixture's teardown (D20).
- The in-flight cases passed five consecutive runs, in 4–9 s each.
- The bare `mise run` was taken once, at the end of Phase 5, for Phases 3
  to 5.

---

## Phase 5: Teach the CI timing tool the new failures

### Overview

So criterion 8 can be judged by the tool, add signatures ahead of
`rejected-push`, and widen `rejected-push` to the `non-fast-forward`
wording, without changing what the historical runs match.

### Changes Required

**File**: `tasks/shared/ci_timing/failure_signatures.toml`

```toml
[[signature]]
name = "main-kept-moving"
step = "Finalise prerelease"
pattern = 'main kept moving: \d+ pushes'

[[signature]]
name = "built-commit-conflicts-with-main"
step = "Finalise prerelease"
pattern = 'conflicts with main at [0-9a-f]{7,64} in: '

[[signature]]
name = "rejected-push"
step = "Finalise prerelease"
pattern = '! \[rejected\] +HEAD -> main \((?:fetch first|non-fast-forward)\)'
```

The two new entries precede `rejected-push`. `rejected-push` still matches
only git's human-readable table, which porcelain mode no longer prints, so
a merge-path run that later fails elsewhere is not misread as a rejected
push. The figure of 7 cannot change: every historical run pushed from a
depth-1 clone that lacked the new tip, so git printed `fetch first`, which
the old pattern already matched; the widening only adds; and the two new
patterns match messages no historical run printed.

### Tests, red first

`tests/unit/tasks/shared/ci_timing/test_failures.py`, through
`attribute_failure` with the committed signatures and synthetic steps
framed as a job log frames an uncaught task exception — the
`[prerelease:finalise]` prefix and the qualified class name before the
message — with the message itself taken from `str(...)` of the real
exception, so rewording an exception fails these tests:

- a failed `Finalise prerelease` step ending
  `str(MainKeptMovingError(built, pushes=4))` and holding earlier porcelain
  `[rejected] (fetch first)` lines is `main-kept-moving`;
- one ending `str(BuiltCommitConflictsWithMainError(built, tip,
  ("plugin.json",)))` is `built-commit-conflicts-with-main`;
- a step holding both a human-readable
  `! [rejected]        HEAD -> main (fetch first)` line and the kept-moving
  message is `main-kept-moving`, and likewise for the conflict message, so
  the new entries' precedence is pinned;
- `! [rejected]        HEAD -> main (non-fast-forward)` is
  `rejected-push`;
- regression guards: a merge-path log (the announced
  `main moved; merging into …` line, porcelain lines) failing later in an
  upload is not `rejected-push`; `TestARejectedPush` still attributes the committed
  `rejected-push` fixture as `rejected-push`, and `test_accuracy.py` and
  `test_job_log.py` stay green.

### Success Criteria

#### Automated Verification

- [x] New tests fail first, then pass:
      `mise run test:unit:tasks --filter "failures or signatures or accuracy or job_log"`
- [x] `mise run build-system:check` passes
- [x] `jj diff --from main --stat` lists neither
      `.github/workflows/main.yml` nor any change to the prepare, sign or
      attest functions in `tasks/release.py` (criterion 7)
- [x] `mise run` exits 0

#### Manual Verification

- [x] Criterion 8, judged later by the maintainer from the CI timing tool's
      records and the job logs. The first merge-path and in-flight logs
      from GitHub show its real wording; a reason missing from Phase 4's
      lists is corrected from them.
      *Evidence (2027-01-01):* the item's Verification Runs. The one merge-path
      log says `[rejected] (fetch first)`, which the lists hold. No in-flight
      rejection has been seen yet.

#### Implementation Notes

- Red evidence: the kept-moving and conflict steps were `Unmatched`; with a
  human-readable `fetch first` line beside either message they read as
  `rejected-push`; the `non-fast-forward` line was `Unmatched`. The
  merge-path guard and the committed `rejected-push` fixture passed before
  the change, as guards.
- The local `main` has moved on since this branch forked, so
  `jj diff --from main` also lists files `main` changed. Against the fork
  point, `jj diff --from 'heads(::@ & ::main)' --stat` lists only this
  item's files: no `.github/workflows/main.yml`, and `tasks/release.py`
  changes only `_publish`, the two finalise tasks' calls and the two
  release kinds.
- The synthetic steps frame each message as invoke prints an uncaught
  exception under mise: the `[prerelease:finalise]` prefix, then the
  exception's module-qualified class name, then `str(...)` of a real
  `MainKeptMovingError` or `BuiltCommitConflictsWithMainError`.
- Criterion 8 stays the maintainer's: no release job was run.
- The three layout-v1 golden records under
  `tests/unit/tasks/fixtures/ci-timing/layout-v1/` pin the committed
  signature file's sha256, so they now carry the new digest. Re-reading
  each preserved copy under the new signatures changed that digest and
  nothing else: no job in them is attributed differently. The filtered
  run in the first criterion missed `test_run_copy.py`; the bare run
  caught it.
- The bare `mise run` for Phases 3 to 5 exited 0 on its third attempt. The
  first stopped on `test_dev_integration.py::test_stale_cleanup_after_out_of_band_kill`
  (a SIGKILL escalation under load, in code this item does not touch; it
  passed three runs alone); the second on the golden digests above.

---

## Testing Strategy

### Unit Tests

- `PushReport` parsing and every verdict, from literal porcelain captured
  while planning.
- `publish_onto_main` over a scripted fake: push, fetch and merge counts,
  announcements, merge parents and message, ancestry checks, every failure
  and its message, `settle`.
- `ReleaseCheckout` commands against a recording context: the token rule
  and its quoting, the push's dead-connection bound and helper reset, the
  anonymous fetch with helpers disabled and its stall bound, no persisted
  config, no force, object-id validation, `merge-tree` exit handling and
  conflict parsing.
- Failure signatures through `attribute_failure`, built from the real
  exception messages.

### Integration Tests

`tests/integration/tasks/test_finalise_onto_a_moving_main.py`, every case
parametrised over `prerelease_finalise` and `release_finalise` except the
CHANGELOG cases, against a bare remote refusing non-fast-forwards and a
depth-1 `file://` clone, with the GitHub release calls recorded in order
with the remote's refs. Because production's App bypasses that refusal,
the shared assertions also check every value `main` held is an ancestor of
the next, and the unit tests forbid `+` refspecs and `--force`. Criterion
map: 1 (Phase 1), 2 (Phases 2 and 4), 3 and 4 (Phase 2), 5 (Phases 2 and
3), 6 (Phases 1 and 2), 9 (Phase 2), 10 (Phase 5).

### Manual Testing Steps

None. No release job is run, approved or cancelled.

## Performance Considerations

The uncontended path adds one read-only `git rev-parse` and `--porcelain`;
its timing is unchanged. The merge path adds a narrow fetch of only the
commits since B's parent, two ancestry checks, two plumbing commands and a
push per retry — seconds against Finalise's 7–9 minutes. A stalled fetch
fails within a minute; a dead push connection within ten.

## Migration Notes

None. The tag, the marketplace pin and the release are built as before.
Siblings that later change finalise (PP-1019, PP-1026, PP-1023, PP-1042)
keep `test_finalise_onto_a_moving_main.py` green.

## References

- Work item: `meta/work/PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Work item review: `meta/reviews/work/PP-1033-make-prerelease-finalise-survive-main-moving-review-1.md`
- Plan review: `meta/reviews/plans/2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving-review-1.md`
- Research: `meta/research/codebase/2026-12-24-PP-1033-prerelease-finalise-survive-main-moving.md`
- `tasks/release.py:172-180`, `tasks/git.py:41-97`,
  `tasks/github.py:75-101, 188-200, 422-473`,
  `tasks/shared/ci_timing/failure_signatures.toml`,
  `tasks/shared/ci_timing/failures.py:204-232`

## Decision Log

Entries are append-only; a changed decision is a new entry that supersedes
the old. **Enforced at** and **Pinned by** are kept current in place as
code moves.

The maintainer approved this design on 2026-12-24 before implementation
began: an off-tree merge into a moved `main` with a `[skip ci]` merge
commit; the release created and verified from B's tree; the tag stays on
B; no force-push, rebase, amend or re-tag; at most 4 pushes; a stable
release fails closed when `CHANGELOG.md` moved; an unknown push outcome is
reported as unknown; no workflow, prepare, sign or attest change.

### D1: Merge off the working tree; release from B's tree; move the branch last

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**:
  - `git merge` in the index and working tree before the push
  - leave the local branch at B
- **Why**: `upload_and_verify_release` reads the tracked shim and public key
  after the push; a working-tree merge would verify a B-built release
  against `main`'s copies. `merge-tree --write-tree` + `commit-tree` builds
  the merge without touching them. Fast-forwarding after the release keeps
  the branch and working tree together and clean for the stable job's
  post-stable `prerelease:prepare` (`git:check-clean`).
- **Cost**: needs git 2.38 or later; the fast-forward runs only after a
  successful release, so a failed upload leaves the checkout at B (the step
  has failed and nothing follows it). In the stable job a failed
  fast-forward also skips the post-stable prerelease steps that follow
  `release:finalise`, so `main` stays on the stable version until the next
  prerelease run bumps it; `LocalCheckoutNotAdvancedError` says not to
  re-run the release.
- **Enforced at**: `tasks/git.py` — `def merge_onto(`;
  `tasks/release.py` — `published.settle(checkout)`
- **Pinned by**:
  `test_finalise_onto_a_moving_main.py::test_main_advanced_by_one_commit_gets_a_merge_of_the_built_commit`,
  `test_release.py` (no settle after a failed upload)

### D2: A stable release fails closed when `main`'s CHANGELOG moved

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**:
  - accept misfiled entries under the stable heading
  - re-home entries under `[Unreleased]`
- **Why**: a clean merge would silently file a PR's entry under a version
  that does not contain it. Prereleases do not rewrite the CHANGELOG, so
  they merge normally.
- **Cost**: a stable release whose compile overlaps a CHANGELOG edit must be
  re-run. Judged by the net diff between B's parent and the fetched tip.
- **Enforced at**: `tasks/release.py` — `STABLE = ReleaseKind(`
- **Pinned by**: `test_a_stable_release_refuses_a_main_whose_changelog_moved`,
  `test_a_stable_release_refuses_a_changelog_moved_on_a_retry`,
  `test_a_prerelease_merges_a_main_whose_changelog_moved`

### D3: Classify by `--porcelain` per-ref status, not prose

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: match stderr text such as `fetch first` or `cannot lock ref`
- **Why**: porcelain gives each ref's flag and reason. `MAIN_MOVED` is
  `main` `[rejected]` for `fetch first`/`non-fast-forward` with every other
  ref `atomic push failed`; anything else is refused at once.
- **Cost**: porcelain mode drops the human-readable table the old
  `rejected-push` signature matched (D6).
- **Enforced at**: `tasks/shared/push_report.py` — `def verdict(self) -> PushVerdict:`
- **Pinned by**: `tests/unit/tasks/shared/test_push_report.py`

### D4: Fetch only `refs/heads/main`, anonymously, never deepening

- **Decided in**: plan (coordinator, settled by experiment)
- **Status**: active
- **Alternatives**: `git pull`; fetch through the token URL; `--deepen`
  or `--unshallow` when the merge base is missing
- **Why**: the merge base is always B's parent, which the depth-1 checkout
  holds, and `main` only fast-forwards; the 20-commit PR-merge experiment
  found it with no deepening. "Deepening only as needed" is therefore
  never. The origin URL is public and credential-free under
  `persist-credentials: false`; nothing writes config, so no credential is
  persisted (PP-1066's rule).
- **Cost**: GitHub's protocol-v2 server could in principle negotiate
  differently from the local one; a merge base not found fails closed
  through `merge-tree`'s error, pushing nothing.
- **Enforced at**: `tasks/git.py` — `def fetch_main(self) -> str:`
- **Pinned by**:
  `test_a_pull_request_and_twenty_commits_on_main_merge_without_deepening`,
  `tests/unit/tasks/test_git.py::TestReleaseCheckoutFetchingMain`
  (anonymous fetch),
  `tests/integration/tasks/test_release_checkout.py` (no persisted extra
  header is sent)

### D5: Simulate the in-flight move with a waiting hook and an outside mover

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**:
  - update `main` inside `pre-receive` (refused under quarantine)
  - a hook that fakes a moved-`main` status
  - a receive-pack wrapper (moves before advertisement, which is the
    `fetch first` case, not in-flight)
- **Why**: the hook only waits; the test process moves `main` outside
  quarantine; receive-pack's own lock check then fails, so the rejection
  is git's real one (`[remote rejected] (atomic transaction failed)`), and
  a handshake makes it deterministic. The receive-pack wrapper is still used
  for moves *before* a push.
- **Cost**: a thread and two marker files per in-flight test; a 30 s
  timeout guards a stuck handshake.
- **Enforced at**: `tests/integration/tasks/moving_main.py` —
  `def advance_main_while_push_in_flight(`
- **Pinned by**:
  `test_main_moving_while_the_push_is_in_flight_takes_the_merge_path`

### D6: Name the new failures in the CI timing tool

- **Decided in**: plan (coordinator)
- **Status**: superseded by D24
- **Alternatives**: judge criterion 8 from logs only
- **Why**: `main-kept-moving` and `built-commit-conflicts-with-main` precede
  `rejected-push`; `rejected-push` also takes `non-fast-forward`. The
  historical figure of 7 is unchanged, and merge-path porcelain lines never
  match `rejected-push`.
- **Cost**: the patterns pin finalise's message wording; changing either
  message means changing its signature, which the tests built from the
  real messages enforce.
- **Enforced at**: `tasks/shared/ci_timing/failure_signatures.toml` —
  `name = "main-kept-moving"`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_failures.py`

### D7: Never force, rebase, amend or re-tag; the tag stays on B; at most 4 pushes

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: rebase B onto the tip and re-tag
- **Why**: B's tree is what was built, signed and attested. Every retry
  re-pushes the same tag object; `main` moves only by fast-forward to a
  merge that contains B.
- **Cost**: `main` gains a merge commit on the merge path.
- **Enforced at**: `tasks/shared/main_publication.py` — `MAXIMUM_PUSHES = 4`
- **Pinned by**:
  `test_main_moving_before_every_push_fails_saying_it_kept_moving`,
  `test_main_moving_before_three_pushes_succeeds_on_the_fourth_push`

### D8: No workflow, prepare, sign or attest change; tests only

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: none considered
- **Why**: the CI timing tool judges the `prerelease` job by key and
  `needs`; release jobs are never run to verify this item.
- **Cost**: none.
- **Enforced at**: Phase 5's diff check
- **Pinned by**: criterion 7

### D9: Strict red-first TDD, domain names, no referential comments

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: none
- **Why**: repository rule. Names follow the domain: built commit,
  `main` update, push report, verdict, release kind, frozen files.
- **Cost**: none.
- **Enforced at**: every phase's "Tests, red first"
- **Pinned by**: review

### D10: Confirm an in-flight rejection by the fetched tip

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - trust `[remote rejected] (atomic transaction failed)` as moved-`main`
  - treat it as refused
- **Why**: GitHub's wording for the ref-lock failure is unverified and the
  same reasons can arise from other server faults. Stock receive-pack
  reports a transaction-wide failure identically on every ref, so
  porcelain cannot say whose lock failed; the fetch is the only
  discriminator. It is needed for the merge anyway; a tip equal to the
  push's base means `main` did not move, so the push is refused. A misread
  either way is bounded (at most one more push, never a release) or is
  today's behaviour.
- **Cost**: one fetch before failing on such a rejection.
- **Enforced at**: `tasks/shared/main_publication.py` —
  `if tip == update.based_on:`
- **Pinned by**: `test_main_publication.py` (unmoved tip after
  `MAIN_MAY_HAVE_MOVED`)

### D11: Separate the pure report, the domain loop and the git adapter

- **Decided in**: plan
- **Status**: active
- **Alternatives**: extend `git.push` in place
- **Why**: the loop's cases (push counts, ordering, failures) are tested
  fast against a fake; the adapter's commands against a recording context;
  the whole against real git. The `push` task had one caller.
- **Cost**: three new modules and a protocol.
- **Enforced at**: `tasks/shared/push_report.py` — `class PushReport:`;
  `tasks/shared/main_publication.py` — `def publish_onto_main(`;
  `tasks/git.py` — `class ReleaseCheckout:`
- **Pinned by**: the three test files

### D12: Confirm every moved-`main` verdict by fetch, ancestry and containment

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**:
  - merge onto whatever tip the fetch returns (D4's assumption alone)
  - skip the fetch after the 4th rejection
- **Why**: the releaser App bypasses the ruleset, so a rewritten `main`
  would have B's excised history merged back and published; today that is
  a harmless rejection. Requiring the push's base to be an ancestor of the
  tip enforces D4's own assumption. A tip already containing B means the
  push landed despite its report, which must not be merged again. Fetching
  after the 4th rejection means `main kept moving` is reported only once a
  fetch shows it, and a misread in-flight fault reads as refused.
- **Cost**: two `merge-base --is-ancestor` calls per retry and one more
  fetch on the kept-moving path.
- **Enforced at**: `tasks/shared/main_publication.py` —
  `def _confirm_main_moved(`
- **Pinned by**: `test_a_rewritten_main_fails_without_merging`,
  `test_main_publication.py` (tip containing B; unmoved tip on the 4th push)

### D13: Report a push without a definite status for every ref as of unknown outcome

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**:
  - call it refused, saying nothing was published
  - fetch to settle the outcome
- **Why**: a dropped connection, or a `[remote failure] (remote failed to
  report status)`, can follow a server-side apply, so "nothing was
  published" may be false and would hide the one partial state that
  breaks installs. A further fetch on a failing network is unreliable;
  naming the exit code and what to check is honest and fails closed.
- **Cost**: the operator checks the remote by hand in that rare case.
- **Enforced at**: `tasks/shared/push_report.py` —
  `OUTCOME_UNKNOWN = auto()`
- **Pinned by**: `test_push_report.py` (`[remote failure]`),
  `test_a_dropped_connection_reports_an_unknown_outcome_without_a_release`

### D14: Name the stable kind's frozen files beside prepare, from `paths`

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**: define both kinds in `main_publication.py` with a
  literal `"CHANGELOG.md"`
- **Why**: the frozen files are a fact about what `release_prepare`
  rewrites; defining `PRERELEASE` and `STABLE` in `tasks/release.py` from
  `CHANGELOG`, with the reason carried in `FrozenFiles`, keeps them next to
  that fact and leaves `main_publication` the generic concept.
- **Cost**: none.
- **Enforced at**: `tasks/release.py` — `PRERELEASE = ReleaseKind(frozen=None)`
- **Pinned by**: `test_main_publication.py` (a kind freezing another file)

### D15: The domain owns failure meaning; the adapter reports git's outcomes

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**:
  - the adapter raises the named domain errors itself
  - catch any exception from the checkout
- **Why**: every failure after a rejection must say exactly what reached
  the remote, and the CI timing signatures depend on those names.
  Translating adapter outcomes (`Merged`/`Conflicted`, a raised
  `CheckoutCommandError`) into named errors inside `main_publication`, and
  composing the merge message there, keeps one owner for that meaning and
  lets the scripted fake test it. Catching only `CheckoutCommandError`
  keeps a programming error from reading as a git failure.
  `MainPublicationError` means finalise stopped before creating any
  release; `LocalCheckoutNotAdvancedError` sits outside it because the
  release is already published.
- **Cost**: one translation context manager, one adapter error type and
  two small result types.
- **Enforced at**: `tasks/shared/main_publication.py` —
  `def _translating(failure: Exception) -> Iterator[None]:`
- **Pinned by**: `test_main_publication.py` (failing fetch, `contains`,
  `files_changed`, `merge_onto`; `settle`)

### D16: Bound the push only against a dead connection

- **Decided in**: plan review 1
- **Status**: active
- **Alternatives**:
  - the fetch's one-minute bound on the push too
  - no bound on the push
- **Why**: neither job sets `timeout-minutes`, so a dead HTTPS push would
  hold the `accelerator-release` lock for six hours. A tight bound would
  abort a push the server is still applying — receive-pack's keepalives
  are a few bytes every few seconds — and turn a slow success into the
  unknown-outcome state. Under 1 byte a second for ten minutes only fires
  on a dead connection. The bound and the token path's helper reset travel
  in the environment, so the command text stays today's plus
  `--porcelain`.
- **Cost**: a dead push connection holds the lock for up to ten minutes.
- **Enforced at**: `tasks/git.py` — `"GIT_HTTP_LOW_SPEED_TIME": "600",`
- **Pinned by**: `tests/unit/tasks/test_git.py::TestReleaseCheckout`
  (push environment)

### D17: Act on a scripted push only when the wrapper numbered it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let the hook read the push counter directly
- **Why**: the harness itself pushes moves and tags to the remote; those
  pushes also run the `pre-receive` hook. The wrapper hands the push number
  to receive-pack in `MOVING_MAIN_PUSH`, so only finalise's pushes, which go
  through the wrapper, can be declined or held.
- **Cost**: the hook depends on receive-pack passing its environment to
  hooks, which git does.
- **Enforced at**: `tests/integration/tasks/moving_main.py` —
  `MOVING_MAIN_PUSH=$push git receive-pack "$@"`
- **Pinned by**:
  `test_finalise_onto_a_moving_main.py::test_a_hook_rejection_fails_after_one_push_without_a_release`

### D18: Finalise runs through the job checkout, which records the release calls

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a module-level `finalise(task, checkout)` and a separate
  `ReleaseRecorder`, as the plan sketched
- **Why**: the checkout already knows its path, its remote and the staged
  manifest; recording the release calls needs all three, so one object owns
  the run and the readings it takes.
- **Cost**: `JobCheckout` holds the test's `monkeypatch`, by way of its
  remote.
- **Enforced at**: `tests/integration/tasks/moving_main.py` —
  `def finalise(self, task: Callable[[Context], None]) -> FinaliseOutcome:`
- **Pinned by**: every test in `test_finalise_onto_a_moving_main.py`

### D19: Fail closed on any conflict, naming the conflicted paths

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - resolve a conflict in a bump-owned file in the built commit's favour
  - leave the conflict reported as a git failure on the merge path
- **Why**: a conflict means `main` changed what the built commit changed;
  any automatic resolution would publish a tree nobody built or reviewed.
  Naming the paths tells the maintainer what to reconcile before re-running.
  Only `merge-tree`'s exit 1 is a conflict; any other non-zero exit stays a
  git failure, and neither reads the tree id.
- **Cost**: a release whose compile overlaps a conflicting change must be
  re-run.
- **Enforced at**:
  - `tasks/shared/main_publication.py` —
    `raise BuiltCommitConflictsWithMainError(built, tip, merged.paths)`
  - `tasks/git.py` — `if result.exited == MERGE_CONFLICTED:`
- **Pinned by**:
  `test_finalise_onto_a_moving_main.py::test_a_conflicting_advance_fails_naming_the_paths`,
  `tests/unit/tasks/test_git.py::TestReleaseCheckoutMerging`

### D20: Join the in-flight handshake when finalise returns

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: join it in the `remote` fixture's teardown, as the plan
  sketched
- **Why**: by the time finalise returns, the held push has either reached
  the hook or never will; joining there makes a stuck handshake fail the
  test that scripted it, with `in-flight handshake timed out`, instead of
  erroring in teardown after the test's own assertions have already run.
- **Cost**: every finalise run asks the script for in-flight moves, which
  most tests never schedule.
- **Enforced at**: `tests/integration/tasks/moving_main.py` —
  `self.remote.script.finish_in_flight_moves()`
- **Pinned by**:
  `test_finalise_onto_a_moving_main.py::test_main_moving_while_the_push_is_in_flight_takes_the_merge_path`

### D21: A ref-update failure on `main` may mean it moved only when every other ref failed with it

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - any `[remote rejected]` on `main` may mean it moved
  - only `atomic transaction failed` on both refs
- **Why**: receive-pack reports the ref lock failing as a ref-update
  reason on `main`, and gives its companions `atomic push failure`,
  `atomic transaction failed` or `main`'s own reason. A reason of the tag's
  own, such as `already exists` or its own lock failing, is that ref's
  rejection, which no merge can cure. The fetch (D10) then settles whether
  `main` moved.
- **Cost**: a server that reports transaction-wide failures identically on
  every ref cannot be told apart from a tag's own failure, which costs at
  most one more refused push.
- **Enforced at**: `tasks/shared/push_report.py` —
  `def _failed_with_mains_update(companion: Rejection, main: Rejection) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_push_report.py::TestAPushRejectedWhileMainMayHaveMoved`

### D22: Create the release only against a tag that already exists

- **Decided in**: review
- **Status**: active
- **Alternatives**: rely on the atomic push having just been accepted
- **Why**: without `--verify-tag`, `gh release create` creates a tag it
  cannot see from the default branch. Before the merge path that was the
  built commit; now `main`'s head may be the merge, so a tag deleted by hand
  or not yet visible would cut the release on a tree nobody built while the
  verified assets are the built commit's.
- **Cost**: a tag GitHub cannot yet see fails the release instead of being
  created, leaving `main` and the tag published with no release.
- **Enforced at**: `tasks/github.py` — `"--verify-tag",`
- **Pinned by**:
  `tests/integration/tasks/test_github.py::TestCreateRelease::test_creates_the_release_only_against_an_existing_tag`

### D23: A push that updated one ref and rejected another is of unknown outcome

- **Decided in**: review
- **Status**: active
- **Alternatives**: call it refused, as any rejection was
- **Why**: `--atomic` should make the shape impossible, but the report is
  the safety net for an anomalous remote. Refused would say "nothing was
  pushed" beside a ref the remote reported updated.
- **Cost**: none on a conforming remote; otherwise the operator checks the
  remote by hand, as for any unknown outcome.
- **Enforced at**: `tasks/shared/push_report.py` —
  `partly_updated = bool(self.rejections) and self._any_updated`
- **Pinned by**:
  `tests/unit/tasks/shared/test_push_report.py::TestAPushOfUnknownOutcome::test_a_ref_updated_beside_a_rejected_one_is_unknown`

### D24: Name finalise's failures by the exception it raised, in every finalise step

- **Decided in**: review
- **Status**: active
- **Supersedes**: D6
- **Alternatives**:
  - match each message's prose
  - widen `rejected-push` to the porcelain form
- **Why**: finalise pushes with `--porcelain`, so the human-readable
  `rejected-push` line only appears in logs from before it; most new
  failures matched nothing. The qualified class name in Python's
  uncaught-exception line is stable while the wording evolves. Scoping by
  task covers the stable and post-stable steps as well as the prerelease.
  `rejected-push` keeps its original pattern for historical logs.
- **Cost**: renaming or moving an exception class means changing its
  signature, which the tests built from `traceback.format_exception_only`
  of each real exception enforce, along with a test that every publication
  failure has one.
- **Enforced at**: `tasks/shared/ci_timing/failure_signatures.toml` —
  `pattern = 'tasks\.shared\.main_publication\.PushRefusedError: '`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_failures.py::TestAFinaliseThatCouldNotPublishOntoMain`

### D25: Fail after publication naming what is published and how to recover

- **Decided in**: review
- **Status**: active
- **Alternatives**: let a `gh` or upload failure surface as raised
- **Why**: once `main` and the tag are out, re-running fails on the
  existing tag, and on the merge path `main`'s commit appears nowhere else
  in the log. An unknown outcome likewise names the `main` commit it tried
  to push and the read-only `git ls-remote` that settles it. Both point at
  one recovery section in `tasks/README.md`, and say that a stable job
  skipped its post-stable prerelease.
- **Cost**: the messages carry a README section title, which must be kept
  in step with the heading.
- **Enforced at**: `tasks/shared/main_publication.py` —
  `def reporting_an_unfinished_release(`
- **Pinned by**:
  `tests/unit/tasks/shared/test_main_publication.py::TestReleasingFromThePublishedMain`,
  `tests/integration/tasks/test_release.py::TestPrereleaseFinalise::test_a_failed_release_says_what_is_published_and_never_settles`
