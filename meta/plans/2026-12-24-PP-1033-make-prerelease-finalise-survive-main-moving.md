---
type: "plan"
id: "2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving"
title: "Make Prerelease Finalise Survive Main Moving Implementation Plan"
date: "2026-12-24T14:20:56+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1033"
parent: "work-item:PP-1033"
derived_from: ["codebase-research:2026-12-24-PP-1033-prerelease-finalise-survive-main-moving"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "plan:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"]
tags: ["build-system", "ci", "release", "prerelease", "git", "ci-timing"]
revision: "8e66774dc5e26417c53fa1dc5e5cb76f459b1d14"
repository: "accelerator"
last_updated: "2026-12-24T14:20:56+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Make Prerelease Finalise Survive Main Moving Implementation Plan

## Overview

`prerelease:finalise` and `release:finalise` commit the version bump (the
*built commit*, B), tag it and push `main` and the tag in one atomic push.
When anyone merges to `main` during the hour-and-a-half compile, that push
is rejected and the prerelease is lost. This plan makes finalise read its
push's per-ref result, and on a moved `main` fetch the new tip, build a
merge commit off the working tree (first parent the new tip, second parent
B, `[skip ci]`), and push `main` to it with the unchanged tag, at most 4
pushes in all. The release is still created, uploaded and verified from
B's tree. Conflicts, a stable release whose CHANGELOG moved, and any other
rejection fail closed, push nothing and create no release. The CI timing
tool learns the new failures' signatures.

## Current State Analysis

- `_publish` (`tasks/release.py:172-180`) is shared by
  `prerelease_finalise` (`:211-214`) and `release_finalise` (`:246-249`):
  version read, two guards, `git.commit_version`, `git.tag_version`,
  `git.push`, `github.create_release`, `github.upload_and_verify_release`.
- `git.push` (`tasks/git.py:41-75`) runs
  `git push --atomic <remote> HEAD 'refs/tags/v<v>'` without `warn`, so a
  rejection raises `UnexpectedExit` and nothing reads the result. Under CI
  `<remote>` is the origin URL rewritten to carry
  `x-access-token:${RELEASER_TOKEN}`, left for the shell to expand. It is
  only called from `_publish`.
- `upload_and_verify_release` (`tasks/github.py:422-473`) re-verifies every
  asset with the tracked `bin/accelerator-verify-<platform>` shim against
  the tracked `keys/accelerator-release.pub`, both resolved from
  `REPO_ROOT` (`tasks/shared/paths.py:10, 35, 87, 149-152`). A merge that
  touched the working tree before the upload would verify a B-built release
  against `main`'s copies of those files.
- The job checks out at depth 1 with `persist-credentials: false`
  (`main.yml:1150-1159`, `:1341-1350`); `origin`'s URL is the plain public
  HTTPS URL and every fetch is anonymous. `tests/unit/tasks/job_token_rules.py`
  enforces the checkout shape; this plan does not touch it.
- `prerelease:prepare` and `release:prepare` depend on `git:check-clean`
  (`mise.toml:968-980`). The stable job runs `prerelease:prepare` after
  `release:finalise` in the same checkout, so finalise must leave the branch
  and working tree together and clean.
- `release:prepare` runs `keepachangelog.release` (`tasks/changelog.py`),
  inserting `## [<v>] - <date>` under `## [Unreleased]`. A CHANGELOG entry
  merged mid-compile would merge cleanly and land under the stable heading.
- The CI timing tool's only finalise signature is `rejected-push`
  (`tasks/shared/ci_timing/failure_signatures.toml:1-4`), matching the
  human-readable `! [rejected] HEAD -> main (fetch first)`. Its
  `race-rejected-pushes` reference figure (`reference_figures.toml:1283-1291`)
  pins exactly 7 such historical runs. The first signature in file order
  wins (`failures.py:204-232`).
- Tests: `tests/unit/tasks/test_git.py` (`TestPush`, mocked context),
  `tests/integration/tasks/test_release.py` (`TestPrereleaseFinalise`,
  `TestLeakedArtifactGuard` patch `tgit.push` and call `tr._publish(ctx)`),
  `tests/unit/tasks/shared/build_measurement/repositories.py`
  (`isolate`, `hermetic_environment`), `tests/support/tools.py` (`require`).
  No test drives a real remote, a shallow clone or a receive hook.

## Desired End State

- An uncontended finalise makes one atomic push — today's command with
  `--porcelain` added — and no fetch or merge.
- On a moved-`main` rejection finalise prints
  `main moved; merging into <tip>`, fetches only `refs/heads/main`
  anonymously, merges off-tree, pushes `<merge>:refs/heads/main` and the
  unchanged tag, and repeats up to 4 pushes in all. The tag object never
  changes and always points at B.
- The GitHub release is created, uploaded and verified while the checkout is
  still at B; then, only on the merge path, the local `main` and working
  tree fast-forward together to the pushed merge commit.
- `main kept moving`, a named conflict, a stable release's moved
  `CHANGELOG.md`, and any other rejection each exit non-zero having pushed
  nothing and created no release.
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
  expected <P>` on stderr, and `main` is left at C.
- A narrow `git fetch --no-tags file://… refs/heads/main` into a depth-1
  clone, after `main` advanced by a PR merge whose branch is rooted 10
  commits below the boundary plus 20 more commits, left `.git/shallow`
  unchanged, and `git merge-tree --write-tree <tip> <B>` found the merge
  base (B's parent, the shallow boundary) with no deepening.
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
- No signature for the stable job's `Finalise stable release` step; that job
  is not judged by the CI timing tool.
- No running, approving or cancelling of any release job or environment.
  Verification is by automated tests only; criterion 8 is the maintainer's.

## Implementation Approach

The domain is *publishing the built commit onto `main`*. Three pieces:

1. **`tasks/shared/push_report.py`** — pure: a `PushReport` parsed from
   `git push --porcelain` output and its `PushVerdict` (accepted, `main`
   moved, `main` may have moved, refused). No I/O.
2. **`tasks/shared/main_publication.py`** — the bounded loop
   `publish_onto_main(checkout, built, kind)` over a `MainCheckout`
   protocol, the value types `BuiltCommit`, `MainUpdate`, `ReleaseKind`
   (`PRERELEASE`, `STABLE`), `PublishedMain`, and the failures
   `PushRefused`, `MainKeptMoving`, `BuiltCommitConflictsWithMain`,
   `MainChangedAFrozenFile`. Unit-tested against an in-memory scripted
   checkout.
3. **`tasks/git.py` `ReleaseCheckout`** — the `MainCheckout` over an invoke
   `Context`: `built_commit`, `push`, `fetch_main`, `files_changed`,
   `merge_onto`, `fast_forward_to`. It replaces the `push` task.

`_publish(context, kind)` composes them. Every phase starts with a failing
acceptance test in the real-git harness (built in Phase 1) and failing unit
tests, then the minimum code, then refactoring.

Each phase is independently mergeable and leaves finalise no less safe
than today: before Phase 2 every rejection still fails; before Phase 3 a
conflict still fails closed through git's own non-zero exit; before Phase 4
an in-flight rejection fails as today.

## Phase 1: Read the push's outcome, and build the moving-remote harness

### Overview

Finalise pushes with `--porcelain`, records B, parses the per-ref result,
and on any rejection raises `PushRefused` naming each rejected ref. The
uncontended path is unchanged. The real-git harness that every later phase
uses is built here.

### Changes Required

#### 1. The moving-remote harness

**File**: `tests/integration/tasks/moving_main.py` (new)
**Changes**: a test-support module, no tests in it.

- `ReleaseRemote.seeded(tmp_path, monkeypatch)`: calls `isolate`, creates a
  non-bare `upstream` working repository with 30 commits including a
  `plugin.json` holding `"version": "1.2.3-pre.3"` and a
  `"description"` line, a `CHANGELOG.md` with `## [Unreleased]`, then a bare
  `remote.git` cloned from it with `receive.denyNonFastForwards true`. It
  installs:
  - a `receive-pack` wrapper (`remote.origin.receivepack` in the checkout)
    that increments `control/pushes`, and when `control/moves/<n>` exists
    runs `git --git-dir=remote.git update-ref refs/heads/main <sha>` before
    `exec git receive-pack "$@"`;
  - a `pre-receive` hook that reads `control/pushes`; when
    `control/declines/<n>` exists it prints that message and exits 1; when
    `control/in-flight/<n>` exists it touches `control/arrived`, waits (at
    most 30 s) for `control/released`, and exits 0. It never updates a ref.
- `remote.checkout()` → `JobCheckout`: `git clone --depth 1 file://…`,
  identity configured, the wrapper wired, then the version bump written
  (`plugin.json` to `1.2.3-pre.4`) as prepare would leave it.
- Moves, each committed in `upstream` and pushed to a hidden
  `refs/scripted/<n>` so the objects are already on the remote:
  `advance_main(commits=1, changes=None)`,
  `advance_main_with_pull_request(branch_commits=3, rooted_below=10,
  then_commits=20)`, `advance_main_before_push(n, …)`,
  `advance_main_while_push_in_flight(n, …)` (Phase 4),
  `decline_push(n, message)`, `tag(name, on)`.
- Readings: `remote.main`, `remote.tag_target(name)` (peeled),
  `remote.pushes`, `remote.merges_into_main_by(message_fragment)`,
  `remote.parents(sha)`, `remote.message(sha)`.
- `CommandLog(Context)`: a real `invoke.Context` that records every command
  it runs, with `fetches` and `pushes` filters.
- `ReleaseRecorder`: patches `github.create_release` and
  `github.upload_and_verify_release` with stand-ins that append, per call,
  the call's name, the remote's `main`, the remote's tag target, the
  checkout's `HEAD` and whether `git status --porcelain` is empty.
- `finalise(task, checkout)`: `monkeypatch.chdir`, patches `version.read`
  and `release.RELEASE_MANIFEST` (as `_stage_manifest` does), runs the task
  with a `CommandLog`, returns the log, the recorder, captured stdout and
  the raised exception, if any.
- Calls `require("git")` so it skips locally without git and fails in CI.

#### 2. The push report

**File**: `tasks/shared/push_report.py` (new)

```python
MAIN_BRANCH_REF = "refs/heads/main"


class PushVerdict(Enum):
    ACCEPTED = auto()
    REFUSED = auto()


@dataclass(frozen=True, slots=True)
class Rejection:
    by_remote: bool
    reason: str


@dataclass(frozen=True, slots=True)
class RefStatus:
    destination: str
    summary: str
    rejection: Rejection | None


@dataclass(frozen=True, slots=True)
class PushReport:
    statuses: tuple[RefStatus, ...]
    exited: int

    @classmethod
    def of(cls, porcelain: str, exited: int) -> Self: ...

    @property
    def rejections(self) -> tuple[RefStatus, ...]: ...

    @property
    def verdict(self) -> PushVerdict: ...
```

`of` reads only lines matching
`^(?P<flag>[ +\-*!=])\t(?P<source>[^\t]*):(?P<destination>[^\t]+)\t(?P<summary>.*)$`
and splits a `!` summary of the form `[rejected] (<reason>)` or
`[remote rejected] (<reason>)`. A push that exited non-zero with no
rejected ref (authentication, network) is `REFUSED`.

#### 3. Publishing onto `main`

**File**: `tasks/shared/main_publication.py` (new)

```python
@dataclass(frozen=True, slots=True)
class BuiltCommit:
    sha: str
    parent: str
    tag: str


@dataclass(frozen=True, slots=True)
class MainUpdate:
    refspec: str
    commit: str
    based_on: str

    @classmethod
    def fast_forward_to(cls, built: BuiltCommit) -> Self:
        return cls(refspec="HEAD", commit=built.sha, based_on=built.parent)


@dataclass(frozen=True, slots=True)
class PublishedMain:
    tip: str
    built: BuiltCommit

    @property
    def merged(self) -> bool:
        return self.tip != self.built.sha


class PushRefused(RuntimeError):
    def __init__(self, report: PushReport) -> None:
        super().__init__(
            "the push was refused, so nothing was published: "
            + "; ".join(f"{s.destination} {s.summary}" for s in report.rejections)
        )


class MainCheckout(Protocol):
    def push(self, update: MainUpdate, tag: str) -> PushReport: ...


def publish_onto_main(checkout: MainCheckout, built: BuiltCommit) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    report = checkout.push(update, built.tag)
    if report.verdict is PushVerdict.REFUSED:
        raise PushRefused(report)
    return PublishedMain(tip=update.commit, built=built)
```

(`ReleaseKind` and the `kind` parameter arrive in Phase 2.)

#### 4. The release checkout

**File**: `tasks/git.py`
**Changes**: replace the `push` task with `ReleaseCheckout`, keeping the
token URL rewrite.

```python
class ReleaseCheckout:
    def __init__(self, context: Context) -> None:
        self._context = context

    def built_commit(self, tag: str) -> BuiltCommit:
        sha, parent = self._output("git rev-parse HEAD HEAD^").split()
        return BuiltCommit(sha=sha, parent=parent, tag=tag)

    def push(self, update: MainUpdate, tag: str) -> PushReport:
        result = self._context.run(
            f"git push --porcelain --atomic {self._push_remote()} "
            f"{update.refspec} 'refs/tags/{tag}'",
            warn=True,
        )
        return PushReport.of(result.stdout, result.exited)

    def _push_remote(self) -> str:
        if not os.environ.get("RELEASER_TOKEN"):
            return "origin"
        return self._origin_url().replace(
            "https://", "https://x-access-token:${RELEASER_TOKEN}@", 1
        )
```

The push is not hidden, so its porcelain lines reach the job log. The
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
    github.create_release(context, target_version=resolved_version)
    github.upload_and_verify_release(context, resolved_version)
```

Update `tests/integration/tasks/test_release.py`'s `TestPrereleaseFinalise`
and `TestLeakedArtifactGuard` to patch `main_publication.publish_onto_main`
(or `git.ReleaseCheckout`) instead of `tgit.push`.

### Tests, red first

- `tests/unit/tasks/shared/test_push_report.py`: parses an accepted push
  (fast-forward and `[new tag]`) as `ACCEPTED`; each of `fetch first`,
  `non-fast-forward`, `already exists`, `pre-receive hook declined`, and a
  non-zero exit with no status lines as `REFUSED`; ignores `To …`, `Done`
  and stderr hint lines.
- `tests/unit/tasks/shared/test_main_publication.py` with a
  `ScriptedCheckout` fake: one accepted push returns `PublishedMain` at B
  with `merged` false; a refused push raises `PushRefused` naming every
  rejected ref and its reason.
- `tests/unit/tasks/test_git.py`: `TestReleaseCheckout` replaces `TestPush`:
  the push command is exactly
  `git push --porcelain --atomic origin HEAD 'refs/tags/v1.2.3'` without a
  token; with `RELEASER_TOKEN` the URL carries the unexpanded
  `${RELEASER_TOKEN}` and never the secret; it runs with `warn=True`;
  `built_commit` reads `HEAD` and its parent.
- `tests/integration/tasks/test_finalise_onto_a_moving_main.py`,
  parametrised over `prerelease_finalise` and `release_finalise`:
  - `test_an_unmoved_main_gets_the_built_commit_in_one_push` (criterion 1):
    one push, no fetch, remote `main` is B, the tag peels to the recorded
    B, no merge commit, release calls after the push.
  - `test_an_existing_tag_fails_after_one_push_without_a_release`
    (criterion 6, first case).
  - `test_a_hook_rejection_fails_after_one_push_without_a_release`
    (criterion 6, third case).

### Success Criteria

#### Automated Verification

- [ ] The new tests fail first for the stated reason, then pass:
      `mise run test:unit:tasks --filter "push_report or main_publication or ReleaseCheckout"`
      and `mise run test:integration:tasks --filter finalise_onto_a_moving_main`
- [ ] `mise run test:integration:tasks --filter test_release` passes
- [ ] `mise run build-system:check` passes
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] None.

---

## Phase 2: Merge the built commit into a moved `main`, at most 4 pushes

### Overview

On a moved-`main` rejection, fetch the tip, refuse a stable release whose
CHANGELOG moved, merge off-tree, print the merge-path line, and push the
merge commit with the unchanged tag, up to 4 pushes. Release from B's tree,
then fast-forward the local branch.

### Changes Required

#### 1. The moved-`main` verdict

**File**: `tasks/shared/push_report.py`
**Changes**: add `PushVerdict.MAIN_MOVED`: the `refs/heads/main` status is
`[rejected]` with reason `fetch first` or `non-fast-forward`, and every
other rejected ref's reason is `atomic push failed`. Anything else rejected
stays `REFUSED`.

#### 2. The bounded loop and release kinds

**File**: `tasks/shared/main_publication.py`

```python
MAXIMUM_PUSHES = 4


@dataclass(frozen=True, slots=True)
class ReleaseKind:
    files_frozen_since_prepare: tuple[str, ...]


PRERELEASE = ReleaseKind(files_frozen_since_prepare=())
STABLE = ReleaseKind(files_frozen_since_prepare=("CHANGELOG.md",))


class MainKeptMoving(RuntimeError): ...


class MainChangedAFrozenFile(RuntimeError): ...


def publish_onto_main(
    checkout: MainCheckout, built: BuiltCommit, kind: ReleaseKind
) -> PublishedMain:
    update = MainUpdate.fast_forward_to(built)
    for push in range(1, MAXIMUM_PUSHES + 1):
        report = checkout.push(update, built.tag)
        if report.verdict is PushVerdict.ACCEPTED:
            return PublishedMain(tip=update.commit, built=built)
        if report.verdict is PushVerdict.REFUSED or push == MAXIMUM_PUSHES:
            break
        tip = checkout.fetch_main()
        if tip == update.based_on:
            raise PushRefused(report)
        _refuse_frozen_files_changed(checkout, built, tip, kind)
        print(f"main moved; merging into {tip}")
        update = MainUpdate.merging(checkout.merge_onto(tip, built), tip)
    if report.verdict is PushVerdict.REFUSED:
        raise PushRefused(report)
    raise MainKeptMoving(
        f"main kept moving: {MAXIMUM_PUSHES} pushes of {built.tag} were "
        "rejected because main had moved on; nothing was pushed"
    )
```

`MainUpdate.merging(merge, tip)` is
`MainUpdate(refspec=f"{merge}:{MAIN_BRANCH_REF}", commit=merge, based_on=tip)`.
`_refuse_frozen_files_changed` raises `MainChangedAFrozenFile` when
`checkout.files_changed(built.parent, tip, kind.files_frozen_since_prepare)`
is non-empty, naming the files, the tip and the tag:
`CHANGELOG.md changed on main (now <tip>) after the stable release was
prepared from <parent>; its entries would be filed under v<version>.
Nothing was pushed; re-run the stable release.` The final shape of the
loop is the implementer's, as long as the unit tests below hold; the
sketch shows the order of checks.

#### 3. The checkout's new operations

**File**: `tasks/git.py` `ReleaseCheckout`

```python
    def fetch_main(self) -> str:
        self._context.run(
            f"git fetch --no-tags {self._origin_url()} {MAIN_BRANCH_REF}"
        )
        return self._output("git rev-parse FETCH_HEAD")

    def files_changed(
        self, base: str, tip: str, paths: tuple[str, ...]
    ) -> tuple[str, ...]:
        if not paths:
            return ()
        listed = self._output(
            f"git diff --name-only {base} {tip} -- {shlex.join(paths)}"
        )
        return tuple(listed.splitlines())

    def merge_onto(self, tip: str, built: BuiltCommit) -> str:
        tree = self._output(
            f"git merge-tree --write-tree --name-only --no-messages "
            f"{tip} {built.sha}"
        ).splitlines()[0]
        return self._output(
            f"git commit-tree {tree} -p {tip} -p {built.sha} "
            f"-m 'Merge {built.tag} into main [skip ci]'"
        )

    def fast_forward_to(self, commit: str) -> None:
        self._context.run(f"git merge --ff-only {commit}")
```

The fetch always uses the origin URL as `git remote get-url origin` reports
it — never the token URL — and writes only `FETCH_HEAD`. Nothing writes git
config or remote URLs. `merge-tree` and `commit-tree` touch neither the
index nor the working tree.

#### 4. `_publish` and the two tasks

**File**: `tasks/release.py`

```python
def _publish(context: Context, kind: ReleaseKind) -> None:
    ...
    checkout = git.ReleaseCheckout(context)
    published = publish_onto_main(
        checkout, checkout.built_commit(f"v{resolved_version}"), kind
    )
    github.create_release(context, target_version=resolved_version)
    github.upload_and_verify_release(context, resolved_version)
    if published.merged:
        checkout.fast_forward_to(published.tip)
```

`prerelease_finalise` passes `PRERELEASE`; `release_finalise` passes
`STABLE`. The uncontended path runs no fast-forward, so its commands are
unchanged.

### Tests, red first

- `test_push_report.py`: `fetch first` and `non-fast-forward` with the
  tag's `atomic push failed` are `MAIN_MOVED`; `fetch first` with the tag
  `already exists` is `REFUSED`; a `[remote rejected]` on `main` is
  `REFUSED`.
- `test_main_publication.py` (scripted fake):
  - a moved `main` then an accepted push: fetches once, merges onto the
    fetched tip, pushes `<merge>:refs/heads/main` with the same tag, prints
    one `main moved; merging into <tip>` line, returns `merged` true;
  - four moved-`main` rejections: exactly 4 pushes, raises `MainKeptMoving`
    whose message starts `main kept moving`, never pushes a fifth time;
  - three rejections then acceptance: 4 pushes, 3 lines naming 3 tips, each
    merge onto the newest tip with B as second parent;
  - moved then refused: 2 pushes, raises `PushRefused`, no second fetch;
  - a fetched tip equal to the push's base: raises `PushRefused`;
  - `STABLE` with `CHANGELOG.md` changed: raises `MainChangedAFrozenFile`
    after one push, no merge; `PRERELEASE` with the same change merges.
- `test_git.py`: `fetch_main` runs
  `git fetch --no-tags <origin url> refs/heads/main` and under
  `RELEASER_TOKEN` never contains `x-access-token` or `RELEASER_TOKEN`; no
  `ReleaseCheckout` command runs `git config` or `git remote set-url`.
- `test_finalise_onto_a_moving_main.py`, both tasks:
  - `test_main_advanced_by_one_commit_gets_a_merge_of_the_built_commit`
    (criterion 2, `fetch first`): exit zero; remote `main` is a merge whose
    parents are `[advanced tip, B]`; its message contains `[skip ci]`; one
    `main moved; merging into <advanced tip>` line; the tag peels to B; the
    recorder shows both release calls after the remote holds the merge and
    the tag, with the checkout at B and clean; after finalise the checkout's
    `HEAD` is the merge and `git status --porcelain` is empty.
  - `test_main_advanced_by_a_pull_request_and_twenty_commits_…` (criterion
    2): the same checks, plus `.git/shallow` unchanged after the fetch.
  - `test_a_non_fast_forward_rejection_takes_the_merge_path` (criterion 2):
    after `main` advances, the checkout fetches the advanced tip into a
    ref before finalise runs, so it holds the remote's tip and the first
    push reads `non-fast-forward`.
  - `test_main_moving_after_two_merges_succeeds_on_the_fourth_push`
    (criterion 3): 4 pushes, the log names the 3 tips, exactly one merge
    commit with message `Merge v1.2.3-pre.4 into main` on remote `main`.
  - `test_main_moving_before_every_push_fails_saying_it_kept_moving`
    (criterion 4): 4 pushes, non-zero exit, remote `main` is the last
    scripted tip, no `v1.2.3-pre.4` tag, no release call.
  - `test_an_existing_tag_with_a_moved_main_fails_after_one_push`
    (criterion 6, second case): one push, no fetch.
  - `test_a_hook_rejection_after_a_merge_fails_after_two_pushes`
    (criterion 6, fourth case): 2 pushes, one fetch, no release.
- `test_finalise_onto_a_moving_main.py`, CHANGELOG (criterion 9):
  - `test_a_stable_release_refuses_a_main_whose_changelog_moved`:
    `release_finalise`, `main` advances with a `CHANGELOG.md` entry under
    `### Added`: non-zero exit naming `CHANGELOG.md`, one push, nothing
    pushed, no release.
  - `test_a_prerelease_merges_a_main_whose_changelog_moved`:
    `prerelease_finalise`, same advance: publishes as in criterion 2.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks --filter "push_report or main_publication or ReleaseCheckout"`
      and `mise run test:integration:tasks --filter finalise_onto_a_moving_main`
- [ ] `mise run build-system:check` passes
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] None.

---

## Phase 3: Fail closed on a conflict, naming the paths

### Overview

After Phase 2 a conflict already fails closed — `merge-tree` exits 1,
`UnexpectedExit` propagates, nothing is pushed — but the message is git's. This phase names the conflicting paths and the tip.

### Changes Required

**File**: `tasks/shared/main_publication.py` — add
`BuiltCommitConflictsWithMain(RuntimeError)` carrying `built`, `tip` and
`paths`, with the message
`v<version> conflicts with main at <tip> in: <path>, <path>; nothing was
pushed and no release was created`.

**File**: `tasks/git.py` `ReleaseCheckout.merge_onto` — run `merge-tree`
with `warn=True, hide=True`; exit 1 raises `BuiltCommitConflictsWithMain`
with the paths from the lines after the tree id; any other non-zero exit
raises git's `UnexpectedExit` as before.

### Tests, red first

- `test_git.py`: `merge_onto` turns exit 1 with output
  `<tree>\nplugin.json\ncli/Cargo.lock\n` into the error with both paths.
- `test_main_publication.py`: a conflict on the first merge raises after one
  push; on the second merge after exactly 2 pushes; no further fetch.
- `test_finalise_onto_a_moving_main.py`, both tasks (criterion 5):
  - `test_a_conflicting_advance_fails_naming_the_paths`: `main` changes
    `plugin.json`'s version line; non-zero exit naming `plugin.json`, one
    push, remote `main` unchanged by finalise, no tag, no release.
  - `test_a_clean_change_to_a_bump_owned_file_is_merged`: `main` changes
    `plugin.json`'s description line; publishes as in criterion 2.
  - `test_a_clean_then_conflicting_advance_fails_after_two_pushes`.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:integration:tasks --filter conflict` and
      `mise run test:unit:tasks --filter "main_publication or ReleaseCheckout"`
- [ ] `mise run build-system:check` passes
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] None.

---

## Phase 4: Survive `main` moving while the push is in flight

### Overview

When `main` moves between the remote's advertisement and its ref update,
receive-pack's ref lock fails and git reports `[remote rejected]` with a
ref-update reason. That reason alone cannot prove `main` moved, so finalise
confirms it with the fetch it needs anyway.

### Changes Required

**File**: `tasks/shared/push_report.py` — add
`PushVerdict.MAIN_MAY_HAVE_MOVED`: `refs/heads/main` is
`[remote rejected]` with a reason that is `atomic transaction failed`,
`failed to update ref`, or begins `cannot lock ref`, and every other
rejected ref's reason is that same reason or `atomic push failed`.

**File**: `tasks/shared/main_publication.py` — no new branch: the loop
already fetches on any non-accepted, non-refused verdict and raises
`PushRefused` when the fetched tip equals `update.based_on`. Add the
verdict to the unit tests.

**File**: `tests/integration/tasks/moving_main.py` —
`advance_main_while_push_in_flight(n)` writes `control/in-flight/<n>` and
starts a thread that waits for `control/arrived`, runs
`git --git-dir=remote.git update-ref refs/heads/main <scripted sha>` from
the test process, then touches `control/released`; the fixture joins the
thread with a timeout.

### Tests, red first

- `test_push_report.py`: `[remote rejected] (atomic transaction failed)` on
  both refs, `(failed to update ref)`, and
  `(cannot lock ref 'refs/heads/main': is at … but expected …)` are
  `MAIN_MAY_HAVE_MOVED`; `(pre-receive hook declined)` stays `REFUSED`.
- `test_main_publication.py`: `MAIN_MAY_HAVE_MOVED` with a moved tip
  merges and retries; with an unmoved tip raises `PushRefused` after one
  fetch.
- `test_finalise_onto_a_moving_main.py`, both tasks:
  `test_main_moving_while_the_push_is_in_flight_takes_the_merge_path`
  (criterion 2, in-flight): every criterion-2 check, against the tip the
  thread moved `main` to.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:integration:tasks --filter in_flight` and
      `mise run test:unit:tasks --filter "push_report or main_publication"`
- [ ] `mise run build-system:check` passes
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] None.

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
pattern = 'conflicts with main at [0-9a-f]{7,40} in: '

[[signature]]
name = "rejected-push"
step = "Finalise prerelease"
pattern = '! \[rejected\] +HEAD -> main \((?:fetch first|non-fast-forward)\)'
```

The two new entries precede `rejected-push`. `rejected-push` still matches
only git's human-readable table, which porcelain mode no longer prints, so
a merge-path run that later fails elsewhere is not misread as a rejected
push.

### Tests, red first

`tests/unit/tasks/shared/ci_timing/test_failures.py`, through
`attribute_failure` with the committed signatures and synthetic steps:

- a failed `Finalise prerelease` step ending
  `RuntimeError: main kept moving: 4 pushes of v1.2.3-pre.4 were rejected…`
  and holding earlier porcelain `[rejected] (fetch first)` lines is
  `main-kept-moving`;
- one ending `… conflicts with main at 731c2339 in: plugin.json; …` is
  `built-commit-conflicts-with-main`;
- `! [rejected]        HEAD -> main (non-fast-forward)` is
  `rejected-push`;
- a merge-path log (`main moved; merging into …`, porcelain lines) failing
  later in an upload is not `rejected-push`;
- the existing `rejected-push.log` fixture and the
  `race-rejected-pushes = 7` reference figure are unchanged
  (`test_accuracy.py`, `test_job_log.py` stay green).

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, then pass:
      `mise run test:unit:tasks --filter "failures or signatures or accuracy"`
- [ ] `mise run build-system:check` passes
- [ ] `jj diff --from main --stat` lists neither
      `.github/workflows/main.yml` nor any change to the prepare, sign or
      attest functions in `tasks/release.py` (criterion 7)
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Criterion 8, judged later by the maintainer from the CI timing tool's
      records and the job logs.

---

## Testing Strategy

### Unit Tests

- `PushReport` parsing and every verdict, from literal porcelain captured
  while planning.
- `publish_onto_main` over a scripted fake: push counts, fetch counts,
  printed lines, merge parents, every failure and its message.
- `ReleaseCheckout` commands against a recording context: the token rule,
  the anonymous fetch, no persisted config, `merge-tree` conflict parsing.
- Failure signatures through `attribute_failure`.

### Integration Tests

`tests/integration/tasks/test_finalise_onto_a_moving_main.py`, every case
parametrised over `prerelease_finalise` and `release_finalise` except the
CHANGELOG pair, against a bare remote refusing non-fast-forwards and a
depth-1 `file://` clone, with the GitHub release calls recorded in order
with the remote's refs. Criterion map: 1 (Phase 1), 2 (Phases 2 and 4),
3 and 4 (Phase 2), 5 (Phase 3), 6 (Phases 1 and 2), 9 (Phase 2).

### Manual Testing Steps

None. No release job is run, approved or cancelled.

## Performance Considerations

The uncontended path adds one read-only `git rev-parse` and `--porcelain`;
its timing is unchanged. The merge path adds a narrow fetch of only the
commits since B's parent, two plumbing commands and a push per retry —
seconds against Finalise's 7–9 minutes.

## Migration Notes

None. The tag, the marketplace pin and the release are built as before.
Siblings that later change finalise (PP-1019, PP-1026, PP-1023, PP-1042)
keep `test_finalise_onto_a_moving_main.py` green.

## References

- Work item: `meta/work/PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Work item review: `meta/reviews/work/PP-1033-make-prerelease-finalise-survive-main-moving-review-1.md`
- Research: `meta/research/codebase/2026-12-24-PP-1033-prerelease-finalise-survive-main-moving.md`
- `tasks/release.py:172-180`, `tasks/git.py:41-97`,
  `tasks/github.py:75-101, 188-200, 422-473`,
  `tasks/shared/ci_timing/failure_signatures.toml`,
  `tasks/shared/ci_timing/failures.py:204-232`

## Decision Log

Entries are append-only; a changed decision is a new entry that supersedes
the old.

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
  has failed and nothing follows it).
- **Enforced at**: `tasks/git.py` — `def merge_onto(self, tip: str, built: BuiltCommit) -> str:`;
  `tasks/release.py` — `if published.merged:`
- **Pinned by**:
  `test_finalise_onto_a_moving_main.py::test_main_advanced_by_one_commit_gets_a_merge_of_the_built_commit`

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
- **Enforced at**: `tasks/shared/main_publication.py` —
  `STABLE = ReleaseKind(files_frozen_since_prepare=("CHANGELOG.md",))`
- **Pinned by**: `test_a_stable_release_refuses_a_main_whose_changelog_moved`,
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
  `test_main_advanced_by_a_pull_request_and_twenty_commits_…`,
  `tests/unit/tasks/test_git.py::TestReleaseCheckout` (anonymous fetch)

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
- **Status**: active
- **Alternatives**: judge criterion 8 from logs only
- **Why**: `main-kept-moving` and `built-commit-conflicts-with-main` precede
  `rejected-push`; `rejected-push` also takes `non-fast-forward`. The
  historical figure of 7 is unchanged, and merge-path porcelain lines never
  match `rejected-push`.
- **Cost**: the patterns pin finalise's message wording; changing either
  message means changing its signature.
- **Enforced at**: `tasks/shared/ci_timing/failure_signatures.toml`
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
  `test_main_moving_after_two_merges_succeeds_on_the_fourth_push`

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
  same reasons can arise from other server faults. The fetch is needed for
  the merge anyway; a tip equal to the push's base means `main` did not
  move, so the push is refused. A misread either way is bounded or is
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
- **Enforced at**: `tasks/shared/push_report.py`,
  `tasks/shared/main_publication.py`, `tasks/git.py` `ReleaseCheckout`
- **Pinned by**: the three test files
