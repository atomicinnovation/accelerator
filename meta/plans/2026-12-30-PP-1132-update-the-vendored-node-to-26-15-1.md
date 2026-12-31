---
type: "plan"
id: "2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1"
title: "Update the Vendored Node to 26.15.1 Implementation Plan"
date: "2026-12-30T16:27:38+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1132"
parent: "work-item:PP-1132"
relates_to: ["work-item:PP-755", "work-item:PP-778", "work-item:PP-1055", "work-item:PP-1074", "work-item:PP-1080"]
tags: ["security", "node", "design-tools", "ci"]
revision: "b45f046da338"
repository: "accelerator"
last_updated: "2026-12-30T16:55:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Update the Vendored Node to 26.15.1 Implementation Plan

## Overview

We ship Node 22.23.4, which has 25 published security flaws. This plan moves it
to 26.15.1 in three pull requests and four phases:

| Pull request | Phase | Result |
|--------------|-------|--------|
| 1 | 1 | The design-automation lane can test a driver that no release has yet, on the driver's own Node |
| 2 | 2 | A driver that cannot start for want of a library gives the right notice |
| 2 | 3 | We ship Node 26.15.1 |
| 3 | 4 | Development and CI use Node 26.15.1 |

Each phase passes all checks alone and can merge alone, in this order. Phase 2
needs nothing from phase 1.

"The lane" is `test:integration:design-automation`. "The driver" is the archive
with Node and `playwright-core`; "the browser" is the archive with Chromium.
"The pin" of an archive is its SHA-256 digest in `pins.toml`.

## Decisions

| # | Decision, 2026-12-30 | Made by |
|---|----------------------|---------|
| 1 | On the day of the merge, a newer Node 26 may be taken if a key in our keyring signed it. Never lower than 26.15.1 | Coordinator |
| 2 | Development and CI move in this item, as the third pull request, after PP-1126 and PP-1128 | Coordinator |
| 3 | `libatomic` is documented and named in the notice. We do not ship it | Coordinator |
| 4 | New Node signing keys are a separate matter | Coordinator |
| 5 | The lane keeps the built *archives*, not the unpacked trees, and compares them with the pins at every run | This plan |
| 6 | The lane looks for a kept archive before it asks the launcher | This plan |
| 7 | The change to the executor (phase 2) goes in pull request 2, before the new Node | This plan |

**Decided by the user on 2026-12-30:** macOS 13.5 as the minimum and `libatomic`
as a new need on Linux are both accepted, so
[If the answer is "no"](#if-the-answer-is-no) no longer applies.

## Current State Analysis

- `_resolve_runtime_trees` (`tasks/test/integration.py:334`) uses the trees in
  `ACCELERATOR_TREE_DRIVER` and `ACCELERATOR_TREE_BROWSER`, or runs `accelerator
  cache ensure driver browser`. The launcher takes the archives only from the
  release with its own version. So a new pin gives `digest-mismatch` until a
  release has it, and no release can have it while this lane fails.
- `ensure` (`cli/launcher/src/launch/cache.rs`) stops at the first failure and
  prints one JSON line on stderr, with a `cause`.
- `supervised-daemon.js:122` starts daemons with `fork`, on the test runner's
  Node.
- `tasks/vendor/commands.py` verifies and assembles for all four platforms in
  two loops. No test covers the two tasks.
- `assert_matches_pin` (`tasks/shared/vendor/assemble.py:255`) is the check that
  `prerelease:prepare` makes before it signs (`tasks/release.py:132`).
- CI keeps `cli/target/design-automation-cache` under a name that holds the hash
  of `pins.toml` (`.github/workflows/main.yml:194`).

### Key Discoveries

What follows was tried on 2026-12-30 on scratch copies, on macOS arm64 except
where it says otherwise.

- **Phase 1 works as written here.** With a launcher that always answers
  `digest-mismatch`, today's pins and an empty folder, the lane built both
  archives, both equal to their pins, and passed 39 of 39 tests with none
  skipped. The next run passed 39 of 39 with no call of the launcher and no
  build. Both were repeated with the code in this plan.
- **A Mac builds the same bytes as the Linux release job.** Both macOS arm64
  archives built here equal their pins.
- **Node 26.15.1 passes the lane under a Node 22 test runner.** With the new
  pin, 39 of 39 passed, and the `ping` test saw Node 26.15.1. This is the state
  between pull requests 2 and 3.
- **A wrong pin fails the lane.** With zeros as the driver's pin, it built,
  exited 1 and named both digests, and it kept nothing new.
- **An old driver under a new version fails the lane.** With `node.version`
  26.15.1 and today's digests, only the `ping` test failed.
- **A driver without its library is seldom reported as such.** In a plain
  `ubuntu:24.04` container, `accelerator-design executor ping` with Node 26.15.1
  gave an internal error, exit 1, in 58 of 60 runs, and
  `runtime-libraries-missing`, exit 3, in 2. The driver ends before the executor
  has written the daemon's identity to it. The write fails, and nobody reads the
  log (`cli/design-adapters/src/process.rs:221`). Without phase 2, the notice
  would almost never appear.
- **A host failure stays recorded for the whole terminal session.** After
  `runtime-libraries-missing`, the executor does not try again in that POSIX
  session (`cli/design-adapters/src/marker.rs:29`), even when the library is
  there. `accelerator cache repair` does not change this for a sound driver.
  `design.md:219` and `PROTOCOL.md:650` say that it does.
- **The new driver digests are known** for Node 26.15.1. macOS arm64 and Linux
  x64 gave the same digest in two assemblies here:

  | Platform | Driver digest | Size |
  |----------|---------------|------|
  | macOS arm64 | `e30457d5044fb9460919df3e84d5ac41794348c7e6ee79bc4da35b24c8985710` | 48.0 MB |
  | macOS x64 | `1bb46ab471fe034f4e405029a0e4e6d9b75af4b157c87fbe55625b1a99b42157` | 49.6 MB |
  | Linux arm64 | `8e9643e5c2c385536f8fbe8714b9cf5ed76361eef2b6f3b7208356f2b5e20ebc` | 52.9 MB |
  | Linux x64 | `1a368e5bf9892fc26a4805df6109c9b01832e4d0c30db40aef7d3550f05b12b4` | 53.7 MB |

  All four browser archives still equal their pins. Phase 3 assembles twice
  again and does not copy these values.
- **Phase 2's change was tried on macOS only.** All unit tests of `design`, all
  tests of `design-adapters` and the program's 9 runtime tests passed. The
  container's 60 runs must prove it on Linux.
- **Old files give an old driver without a warning.** `_sole` in `assemble.py`
  takes the first of several Node folders, and `node-v22…` sorts before
  `node-v26…`. So assemble only from empty folders.
- **The lane's Node is the same version as the driver's today**, 22.23.4. The
  runtime suites can therefore not show which one a daemon uses. A unit test
  with a Node that records its own start can.
- **A container does not see a scratch folder** with `docker run -v` on this
  machine. `docker cp` works.

## Desired End State

- A pull request that changes a pin of Linux x64 passes the lane only if the
  verified publishers' files give exactly that pin. For macOS arm64, the lane on
  `main` gives the same proof before a prerelease, and a run on a Mac gives it
  before the merge. The other two platforms are proved by two assemblies before
  the merge, and by `smoke-runtime` after it.
- The lane tests the Node that `pins.toml` names.
- `pins.toml` holds Node 26.15.1 or a newer 26, and a prerelease has it.
- A user without `libatomic` reads a notice that names it.
- Development, CI and the product use the same Node.

## What We're NOT Doing

- No change of `playwright-core`, Chromium, the guard, its feed or its limits.
- No new signing keys, and no change to `keys/`.
- No change to the launcher, to what it accepts, or to the release jobs.
- No separate cause for "the release has another digest" and "the download is
  damaged" (see [Risks](#risks)).
- No `--platform` option for the two `vendor:` tasks. The lane calls the code
  below them, so `mise.toml` does not change in pull requests 1 and 2.
- No run, re-run, dispatch or approval of a workflow, and no deleted cache.
- No change to `CLAUDE.md`, which says that a first run downloads about 325 MB.
  That is about the size on disk. The download is 137 MB to 161 MB.

## Phase 1: Let the lane test an unpublished driver (pull request 1)

### Overview

The order in which the lane looks for its runtime:

1. The two `ACCELERATOR_TREE_*` folders, if both are set. As today.
2. Archives that an earlier run built and kept, if **both** equal their pins.
3. The launcher. As today.
4. If the launcher's cause is `digest-mismatch`: build both archives, compare
   both with their pins, keep them, use them.

Any other cause, an answer without a cause, a failed check of a publisher's
signature and a digest that differs all fail the lane.

Kept archives come before the launcher for a reason. A saved CI cache is never
overwritten. If the launcher came first, it would download the new driver at
every run once a release has it, because the cache saved before that release
does not hold it.

#### Why a pull request cannot misuse this

| Attempt | What stops it |
|---------|---------------|
| A pin of a changed archive, for Linux x64 | The lane builds from files whose publisher signatures it checks, so its digest differs from the pin, and the lane fails |
| The same for macOS arm64 | The same check, but only on `main`: a pull request has no macOS integration job. The lane then fails on `main`, and no prerelease comes out. Before the merge, the reviewer compares the digest, as in the next row |
| The same for macOS x64 or Linux arm64 | Not the lane, which runs on no such machine. The reviewer compares these digests with an assembly that the pull request's author did not make (phase 3). `prerelease:prepare` refuses a wrong one |
| A new `node.version` with the old digests | The launcher then accepts the old driver, but the `ping` test compares the daemon's Node with `node.version`, and fails |
| A changed archive in a cache | A pull request can save only in its own scope. In every scope, the digest is compared at every run, and the launcher or a build takes over when it differs |
| An unpacked tree in a cache | Built runtimes are kept only as archives, and unpacked again at each run. The launcher's own trees are in the same entry, and the launcher checks their signed description but not each file. This is so today, and nothing from there reaches a release |
| Built archives that reach a release | They stay in `cli/target/design-automation-archives`. The release takes its archives from `assemble-runtime` and compares them with the pins itself |
| A changed check in the pull request itself, or `ACCELERATOR_TREE_*` set in a workflow | Nothing automatic, as today. A review of `tasks/shared/vendor/`, `tasks/test/runtime_trees.py`, `keys/`, `mise.toml` and `main.yml` stops it |

The lane and the release call the same `assert_matches_pin` over the same
`pins.toml`. The new code needs no token. On `main`, the whole integration step
has one with `actions: write`, and the lane already runs the driver there. This
plan does not change that; PP-1127 looks at that right.

### Changes Required

#### 1. One platform's assembly as code that both callers use (commit 1)

**Test first**: `tests/unit/tasks/test_vendor_platform_archives.py`

- `verify_inputs` asks `upstream.verify_upstream_inputs` for the given platform,
  folder and pins, with the repository's `package.json` and `keys/`.
- `assemble_archives` hands the three input files in the folder to
  `assemble.assemble_tree_artifacts`, without the smoke check.
- The two `vendor:` tasks still handle all four platforms, with the folders of
  today. This passes before the change too; it protects the release.

**File**: `tasks/shared/vendor/platform_archives.py` (new)

```python
"""The two assembly stages for one platform, over the repository's anchors."""

from pathlib import Path

from tasks.shared.paths import KEYS_DIR, PINS_TOML, PLAYWRIGHT_PACKAGE_JSON
from tasks.shared.targets import Platform
from tasks.shared.vendor import assemble, upstream


def verify_inputs(
    platform: Platform, inputs: Path, *, pins: Path = PINS_TOML
) -> None:
    upstream.verify_upstream_inputs(
        platform=platform,
        staging_dir=inputs,
        package_json=PLAYWRIGHT_PACKAGE_JSON,
        keys_dir=KEYS_DIR,
        pins_path=pins,
    )


def assemble_archives(
    platform: Platform,
    *,
    inputs: Path,
    staging: Path,
    archives: Path,
    pins: Path = PINS_TOML,
) -> None:
    assemble.assemble_tree_artifacts(
        playwright_tarball=next(inputs.glob("playwright-core-*.tgz")),
        node_tarball=next(inputs.glob("node-v*.tar.gz")),
        chromium_archive=next(inputs.glob("chromium-headless-shell-*.zip")),
        platform=platform,
        staging_dir=staging,
        dist_dir=archives,
        spec_builder=assemble.default_spec_builder,
        run_smoke=False,
        pins_path=pins,
    )
```

**File**: `tasks/vendor/commands.py`: the two loops call these functions, with
`dist/vendor-inputs/<platform>`, `dist/release/.assemble-<platform>` and
`dist/release`, as now.

#### 2. The daemons' Node (commit 2)

**Tests first**, in `skills/design/inventory-design/scripts/playwright/lib/`:

- `__fixtures__/node-that-records-its-launch.js` (new) writes a small shell
  script that records its start and then becomes the real Node.
- `supervised-daemon.test.js`: a daemon runs on the Node that its suite names.
  Red: `0 !== 1` recorded starts.
- `browser-warm-up.test.js`: the entry point's daemon runs on the `node` in the
  driver folder. Its driver folder becomes a temporary one that holds this
  script and a link to the fake `node_modules`.

| File | Change |
|------|--------|
| `supervised-daemon.js` | A new option `resolveNode`, with no default: a suite that forgets it fails at once. `fork` gets `execPath: node` and `execArgv: []`, so no option of the test runner's Node reaches another Node |
| The unit suites in `lib/` | They pass `() => process.execPath` |
| `runtime-preflight.js` | `requireNode()` returns the driver's `node`, and fails if there is none. `requirePinnedNodeVersion()` reads `ACCELERATOR_PINNED_NODE` |
| `browser-warm-up.js`, `run-browser-warm-up.js` | Pass `resolveNode` on |
| `daemon-runtime.test.js`, `test-run.js` | Pass `resolveNode: requireNode`. The first `ping` test compares `res.node` with the pinned version |
| `tasks/test/integration.py` | The lane sets `ACCELERATOR_PINNED_NODE` to `node.version` of `pins.toml` |
| `tasks/test/unit.py` | The floor of cases, 231, becomes 232 |

#### 3. The runtime the lane tests (commit 3)

**Tests first**: `tests/unit/tasks/test_design_automation_built_archives.py`.
The two assembly stages are replaced by a stand-in that packs two small folders
with the real `write_deterministic_archive`. The pins are a temporary file. The
digest check is the real one.

| Case | Expected |
|------|----------|
| `digest-mismatch` | One build for the host's platform; the suites run on its content |
| Each other cause, an unknown cause, the word in plain text, other JSON, no output | The lane fails with the launcher's text, and builds nothing |
| A wrong pin, for each archive | The lane fails, names both digests and keeps nothing |
| A signature that is refused, a server that does not answer, a missing `cosign`, a `gpg` that takes too long | The lane fails with the reason, before any assembly, and keeps nothing |
| Kept archives | No call of the launcher and no build |
| A changed kept archive, for each | It is not used |
| After a run | Only the kept archives are left |
| Each source | The lane prints one line: the launcher's trees, archives built now, or archives that an earlier run built |

The existing tests in `test_design_automation_runtime_trees.py` need two
changes: a fixture that points the kept-archive folder at a temporary one,
because they could otherwise find a developer's own archives, and the new text
for a tree that the launcher does not report.

**File**: `tasks/test/runtime_trees.py` (new). It takes over the functions about
trees from `integration.py`. The core:

```python
@dataclass(frozen=True, slots=True)
class BuiltArchives:
    """Archives this lane built, usable only while they equal their pins."""

    directory: Path
    platform: Platform
    pins: Path

    def equal_their_pins(self) -> bool:
        try:
            self._refuse_unpinned(self.directory)
        except FileNotFoundError, ValueError:
            return False
        return True

    def build(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        with _working_directory() as work:
            platform_archives.verify_inputs(
                self.platform, work / "inputs", pins=self.pins
            )
            platform_archives.assemble_archives(
                self.platform,
                inputs=work / "inputs",
                staging=work / "staging",
                archives=work / "archives",
                pins=self.pins,
            )
            self._refuse_unpinned(work / "archives")
            for artifact in _ARTIFACTS:
                built = self._archive(artifact, work / "archives")
                built.replace(self._archive(artifact, self.directory))

    @contextmanager
    def unpacked(self) -> Iterator[RuntimeTrees]:
        with _working_directory() as work:
            trees = RuntimeTrees.under(work)
            assemble.extract_tar(
                self._archive("driver", self.directory), trees.driver
            )
            assemble.extract_tar(
                self._archive("browser", self.directory), trees.browser
            )
            yield trees

    def _archive(self, artifact: assemble.Artifact, directory: Path) -> Path:
        return tree_artifact_asset_path(artifact, self.platform, directory)

    def _refuse_unpinned(self, directory: Path) -> None:
        for artifact in _ARTIFACTS:
            assemble.assert_matches_pin(
                self._archive(artifact, directory),
                artifact=artifact,
                platform=self.platform,
                pins_path=self.pins,
            )


@contextmanager
def available_runtime_trees(context: Context) -> Iterator[RuntimeTrees]:
    """Yield the trees to test, or refuse the lane; never skip."""
    if exported := RuntimeTrees.exported(os.environ):
        yield exported
        return
    archives = BuiltArchives(BUILT_ARCHIVES, host_platform(), PINS_TOML)
    if archives.equal_their_pins():
        _announce("archives that an earlier run of this lane built")
    else:
        ensured = _ensured_by_the_launcher(context)
        if isinstance(ensured, RuntimeTrees):
            _announce("the launcher's trees")
            yield ensured
            return
        if ensured.cause != _DIGEST_MISMATCH:
            raise _unavailable(
                f"The launcher said:\n  {ensured.stderr.strip()}"
            )
        print(f"design-automation: {ensured.stderr.strip()}")
        _announce("archives built now from the publishers' files")
        _build(archives)
    with archives.unpacked() as trees:
        yield trees


def _announce(source: str) -> None:
    print(f"design-automation: runtime from {source}")


def _build(archives: BuiltArchives) -> None:
    try:
        archives.build()
    except _BUILD_FAILURES as error:
        raise _unavailable(
            f"The lane's own build was refused:\n  {error}"
        ) from error
```

`RuntimeTrees` holds the two folders and gives the two variables.
`LauncherRefusal.cause` reads the JSON line, and is `None` when there is none.
`_ensured_by_the_launcher` and `_unavailable` are today's code, moved.
`_BUILD_FAILURES` holds `ValueError`, `OSError`, `httpx.HTTPError`,
`UnpinnedRevisionError` and `subprocess.SubprocessError`.

`_working_directory` is a temporary folder in `cli/target/`, on the same disk as
the kept archives, so the final step is a rename. A build needs about 1 GB of
disk there for a short time.

**File**: `tasks/test/integration.py`: `design_automation` runs the suites
inside `with available_runtime_trees(context) as trees:`.

#### 4. The CI cache and the README (commit 4)

**Test first**:
`test_the_integration_job_restores_the_runtime_trees_before_the_tests` in
`tests/unit/tasks/test_workflows.py:774` expects both folders.

**File**: `.github/workflows/main.yml`

```yaml
          path: |
            cli/target/design-automation-cache
            cli/target/design-automation-archives
```

The name stays. GitHub's cache action also compares the list of paths, so old
entries do not match and each scope starts cold once. A folder that is not there
is not an error while the other one is. The comment above the step loses its
wrong size.

No release job restores this entry. PP-1126 and PP-1127 are about the tools and
cargo caches, and this changes neither: the cargo cache's own clean-up does not
keep unknown folders in `target`, and the entry above is saved before it runs.

**File**: `tasks/README.md`, "The design-automation runtime lane" and the
paragraph before it. It says: the order above; that a build happens only for a
pin that no release has; that it then needs nodejs.org, the npm registry,
Sigstore, Playwright's download server and `gpg`, `cosign`; the 1 GB; that the
daemons run on the driver's Node; and how to delete kept archives, and the
`design-automation-work-*` folders that a killed run leaves in `cli/target`.
"~325 MB" becomes "about 140 MB to 170 MB", which is right for both Nodes.

### The proof in CI

It uses two pushes, and nobody starts a workflow by hand.

1. **The first push** of the branch holds commits 1 to 4 and one more, "Prove
   the lane's own build". It adds a script that answers `digest-mismatch`, and
   sets `ACCELERATOR_BIN` to that script in the `env` of the mise task
   `test:integration:design-automation` alone. So the lane builds in its normal
   place, beside the other lanes, with commits 1 to 4 unchanged. The paths are
   new, so no cache matches. The log shows "archives built now", 39 passes and
   no skip, on Linux. Record how long the lane took. This push also installs
   every job's tools once, because `mise.toml` is in the name of the tools
   caches.
2. Wait until the `test-integration` job has **ended green**. A push before that
   cancels it, and only a green job saves its cache.
3. **The second push** removes that commit. Its log shows a cache hit and
   "archives that an earlier run of this lane built". This proves the cache rule
   before the merge.

The pull request quotes the digests, the counts and both run ids.

A pull request has no macOS integration job, so the same two runs on a Mac
stand in for it. They do not show whether the hosted macOS machine has `gpg` and
enough memory. The first run on `main` with a pin that no release has shows
that, and the runner's image list names `gpg`. To know it earlier, "Prove the
lane's own build" can also take the exclusion of macOS out of
`test-integration`. That costs one macOS job, and the coordinator decides it.

**Decided by the coordinator on 2026-12-30**: the proof takes the exclusion out
of `test-integration`, and of no other job (see D7 in the
[Decision Log](#decision-log)). So the proof is two temporary commits. The
second push removes only the first, the script, because the cache rule can be
seen on macOS only while the job still runs there. The last push removes the
other.

**Results of 2026-12-30**, pull request #400. A temporary step printed the
digests of the kept archives after the tests.

| Push, run | System, job | Runtime from | Tests | The lane took |
|-----------|-------------|--------------|-------|---------------|
| 1, 52850997813 | Linux x64, 163608335598 | Archives built now | 39 passed, none skipped | 164 seconds, 122 of them until the warm-up ended |
| 1, 52850997813, attempt 2 | macOS arm64, 163625317268 | Archives built now | 39 passed, none skipped | 322 seconds, 289 of them until the warm-up ended |
| 2, 52859425583 | Linux x64, 163636874062 | Archives that an earlier run built, after a cache hit | 39 passed, none skipped | 70 seconds |
| 2, 52859425583 | macOS arm64, 163636873895 | The same, after a cache hit | 39 passed, none skipped | 138 seconds |

Both pushes gave these digests, each equal to its pin:

| Archive | Digest |
|---------|--------|
| Driver, Linux x64 | `45c9a760f1c50e6de5ec2ea49e18e105023f64e8db6b2af4e2eaeae0ba9762d9` |
| Browser, Linux x64 | `a74c5a0f879b0813578f429d95b02ffc72649f54cd4bb4d35ccde5ec7edd9bef` |
| Driver, macOS arm64 | `545e85fa4d1fda32afef09bbc8612b76fcbeaf31c09d5de61f1792143cb26f4f` |
| Browser, macOS arm64 | `752c22209a252737740a47ddf0cad7d64e631ca338c3f3c3c0a081d87bda34e0` |

In attempt 1 of the first run the macOS job got no machine and was cancelled
after 15 minutes. It was run again once.

**On a developer's machine**, with the same script, also:

- a wrong pin fails the lane and names both digests;
- a script that answers `unreachable` fails the lane and builds nothing;
- with the test runner on another Node (24.x is enough), `ping` still gives the
  driver's version.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "design_automation or platform_archives
      or vendor or workflows"`
- [x] `mise run test:unit:design-automation`, with 232 cases or more
- [x] `mise run test:integration:design-automation`, with today's launcher
- [x] `mise run check` and the bare `mise run` exit 0
- [x] `mise.toml`, `mise.lock` and `pins.toml` do not change

Results of 2026-12-30, on macOS arm64: 729 tests of the tasks, 233 cases of the
unit lane and 39 of the runtime lane passed, none skipped. After the rebase onto
`main` with PP-1114, the unit lane has 263 cases, which is its new floor.

The local proofs, with a script in the launcher's place:

| The launcher answers | State | Result |
|----------------------|-------|--------|
| `digest-mismatch` | No kept archives | Both archives built, both equal to today's pins; 39 passed, none skipped; 93 seconds in all on a busy machine |
| `unreachable` | Archives of that run kept | "archives that an earlier run of this lane built", no call of the launcher; 39 passed, none skipped; 24 seconds |
| `unreachable` | No kept archives | Exit 1 with the launcher's text, nothing built |
| `digest-mismatch` | Zeros as the driver's pin | Exit 1, both digests named, nothing kept |
| `unreachable` | Kept archives, test runner on Node 24.21.0 | 39 passed: `ping` gives the driver's 22.23.4 |

#### Manual Verification

- [x] The two CI pushes show what is described above on Linux and on macOS
- [x] The three local proofs above are quoted in the pull request
- [ ] After the merge, the log of the second `main` run shows a cache hit and
      "the launcher's trees", because today's pins are published
- [ ] A person reads the README's section: when the lane builds, which servers
      it then needs, and which Node the daemons use

## Phase 2: Report a driver that ends as it starts (pull request 2)

### Overview

The executor notices that the driver has ended, whether that was before or after
it wrote the daemon's identity. It then reads the log at once and gives the
reason that the loader names. Today it either reports an internal error or waits
30 seconds. This helps today's users too, for example with a glibc that is too
old.

### Changes Required

#### 1. The executor (commit 1)

**Tests first**:

| File | Test |
|------|------|
| `cli/design/src/executor/launch.rs` | A driver that has ended, with `libatomic.so.1` in its log, gives `RuntimeLibrariesMissing`, with no wait on the clock, no signal and the lock released |
| Same | With a line that the classifier does not know, it gives `daemon-ended-at-start` with the log's name, and does not guess |
| `cli/design-adapters/src/process.rs` | Writing the identity to a real pipe with no reader is no failure |
| Same | `has_ended` is false for a running child, true once it has ended, and still true when asked again |
| `cli/design-cli/tests/executor_runtime.rs` | `ping` with a driver that prints the Linux loader's line and ends: exit 3 and the reason |
| Same | `ping` with a driver that prints a macOS loader error and ends: exit 1 and `daemon-ended-at-start`, in less than 35 seconds |

The last two use a small shell script as the driver's `node`. All six passed on
macOS with the change below, the last two in less than a second. On the old code
the Linux one can pass after 30 seconds. The other five cannot.

**Files**:

- `cli/design/src/executor/ports.rs`: `ProcessControl` gets
  `fn has_ended(&self, pid: i32) -> bool`, "Whether the launcher's own
  just-spawned child has ended". The comment above the trait, "only the
  start-poll timeout signals", stays true.
- `cli/design-adapters/src/process.rs`:

```rust
fn has_ended(&self, pid: i32) -> bool {
    let mut status = 0;
    let waited = unsafe { libc::waitpid(pid, &raw mut status, libc::WNOHANG) };
    waited == pid
        || (waited == -1
            && std::io::Error::last_os_error().raw_os_error()
                == Some(libc::ECHILD))
}
```

```rust
/// A child that has already ended closed the pipe: the launcher learns of that
/// from the child itself, so it is no failure of the handoff.
fn hand_over(
    identity: &Identity,
    mut write_end: File,
) -> Result<(), kernel::Error> {
    match write_end.write_all(identity.render().as_bytes()) {
        Err(error) if error.kind() == std::io::ErrorKind::BrokenPipe => Ok(()),
        written => written.map_err(failed("write the identity handoff")),
    }
}
```

- `cli/design/src/executor/launch.rs`: `await_readiness` returns `Ready`,
  `Ended` or `TimedOut`. In each poll it first looks for the daemon's record,
  then asks `has_ended`, then looks at the clock. An ended child is not
  signalled, because its number may belong to another process by then.
  `classify_start_failure` takes the failure to give when the log names no known
  cause: the timeout as today, or the new one below.
- `cli/design/src/executor/envelope.rs`: a new `LauncherError`,
  `DaemonEndedAtStart { bootstrap_log }`, with the code `daemon-ended-at-start`,
  the category `bootstrap` and exit 1. Its text: "The daemon ended as it
  started. Check <log> for details." The skill treats it like any other error.
  Add it to `every_error` in that file's tests, and to the text at its top.
- `cli/design/tests/fixtures/public-api.txt`: the new method and variant.

#### 2. The notice and its documentation (commit 2)

**Test first**: change the expected text in
`cli/design/tests/fixtures/notify-downgrade/runtime-libraries-missing.expected.txt`,
and see `downgrade_goldens.rs` fail:

> inventory-design: Playwright runtime is unavailable (a shared library that the
> bundled Node or browser needs is missing). Falling back to code-only crawler.
> Install the missing library, then restart Claude Code in a new terminal, or
> pass --crawler code to suppress this notice.

Then change `cli/design/src/runtime/downgrade.rs`. In `design.md` and
`PROTOCOL.md`, correct the sentence about `accelerator cache repair`: these two
reasons last for the terminal session.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter "package(design) |
      package(design-adapters) | package(accelerator-design)"`
- [x] `mise run public-api:check`. `mise run public-api:update` writes the new
      method and variant into the fixture; read its diff
- [x] `mise run check` exits 0

Results of 2026-12-31, on macOS arm64: 361 tests of the three packages passed.
In one of the runs, on a machine with a load of 106, the older test
`the_child_s_streams_are_redirected_to_the_bootstrap_log` read the log between
its child's two lines and failed. The bare `mise run` exits 0, with 9308 tests
of the CLI and 39 of the runtime lane, none of those 39 skipped.

#### Manual Verification

- [x] In a plain `ubuntu:24.04` container, 60 runs of `accelerator-design
      executor ping` with a Node 26.15.1 driver all exit 3 with
      `runtime-libraries-missing`, and the log names `libatomic.so.1`. With Node
      22.23.4 it exits 0

For the container: build `accelerator-design` for Linux as the release does,
copy it and the driver's folder in with `docker cp`, and start it directly with
`ACCELERATOR_TREE_DRIVER`, `ACCELERATOR_TREE_BROWSER` and
`ACCELERATOR_PLUGIN_ROOT` set. The launcher would clear the first two. Before
each run, delete the repository's `.accelerator` folder in the container.
Otherwise the first result is recorded, and the other 59 runs repeat it. An
empty executable file named `chrome-headless-shell` is enough as the browser,
because `ping` does not start it. The container needs no network.

**Result of 2026-12-31**, in `ubuntu:24.04` on arm64, without a network and with
no `libatomic`:

| Driver | Runs | Answer | Log |
|--------|------|--------|-----|
| Node 26.15.1 | 60 of 60, in 1 second in all | Exit 3, `{"error":"downgrade","reason":"runtime-libraries-missing"}` | `/t/driver26/node: error while loading shared libraries: libatomic.so.1: cannot open shared object file: No such file or directory` |
| Node 22.23.4 | 1 | Exit 0, `"node":"v22.23.4"` | |

Both drivers were assembled from the verified publishers' files. The one with
Node 26.15.1 has the digest of the table in "Key Discoveries", and the one with
Node 22.23.4 equals its pin.

## Phase 3: Ship Node 26.15.1 (pull request 2)

### Overview

This phase needs phase 1 on `main`, and the user's answer.

### On the day, before the change

A person does this and writes the date and the result in the pull request:

1. Read `https://nodejs.org/dist/index.json` for the newest 26.x.
2. Read Node's security announcements, at
   `https://nodejs.org/en/blog/vulnerability`, for every flaw since 26.0.0. No
   flaw may name the chosen version. The guard is not enough: it finds nothing
   for 26.15.0, which has the critical CVE-2026-143945.
3. If the newest 26.x is newer than 26.15.1, take it, provided that our keyring
   accepts its signature. If only a version with an unknown key is free of
   flaws, stop and ask the user.

Repeat steps 1 and 2 on the day of the merge, if it is another day.

### Changes Required

#### 1. The pins (commit 3)

**Test first**: change only `node.version` and the four driver digests in
`pins.toml`. `test_manifest_fixture_digests_are_the_pinned_ones` then fails
until `manifest.example.json` agrees.

1. Set `node.version`, and `node.bumped` to today's date from `date -u`.
2. Move `dist/vendor-inputs` and `dist/release` away if they exist. This is not
   optional: see "Old files give an old driver" above.
3. Run `mise run vendor:verify-upstream-inputs` and `mise run
   vendor:assemble-tree-artifacts`. Note the eight digests of
   `dist/release/accelerator-*.tar.gz`.
4. Move both folders away again and repeat step 3. All eight digests must be
   equal in both runs. The four browser digests must equal today's pins.
5. Write the four driver digests into `pins.toml` and
   `cli/launcher/tests/fixtures/manifest.example.json`.
6. Run `mise run vendor:check-trust-anchors`.

The `sha256` lines are the only change to the example manifest.

#### 2. The notice and the documentation (commit 4)

The notice needs no change here: it names libatomic since phase 2 (see D15 in
the [Decision Log](#decision-log)).

**File**: `docs-site/src/content/docs/design.md`, "Runtime and cache":

> The bundled runtime needs macOS 13.5 or later; we recommend macOS 14 or later.
> On Linux it needs glibc 2.28 or later and the `libatomic` library, which small
> container images often lack. On Debian and Ubuntu, `apt-get install
> libatomic1` installs it. Then restart Claude Code in a new terminal. Without
> the runtime, a `hybrid` crawl reads only the source code, and a `runtime`
> crawl stops.

**File**: `docs-site/src/content/docs/internals.md`, "Supported platforms": the
sentence "there is no glibc floor" is about the CLI. Add that the design skills'
browser needs more, with a link to that section.

**File**: `RELEASING.md`, step 3 of "Refreshing the anchors": start from empty
`dist/vendor-inputs` and `dist/release` folders.

#### 3. The pull request's text

It names macOS 13.5 and `libatomic` as new limits, and quotes both sets of
digests, the reading of the announcements and the container's output.

### If the answer is "no"

| The user says no to | Then |
|---------------------|------|
| `libatomic` | Node 24.24.0 needs macOS 13.5 but not `libatomic`, and has support until 30 April 2028. Or ship the library in the driver, which is new work with a licence to add |
| macOS 13.5 | Node 22.24.0 keeps both of today's limits. Its support ends on 30 April 2027, so this work comes again in four months |

The guard's matcher finds nothing for either version on today's feed. For both,
the announcements must still be read. In both cases only the version, the
digests, the documentation and the example in the notice change. Phases 1 and 2
stay as they are. Phase 4 follows the version that is chosen.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "pins or manifest or trust_anchors"`
- [x] `mise run test:integration:design-automation` passes with none skipped. It
      builds the driver, and the `ping` test shows that the daemons run on Node
      26.15.1
- [x] The two assemblies give equal digests, equal to `pins.toml`
- [x] `keys/` does not change
- [x] `mise run vendor:guard-pins`, without `--open-issues`, reports nothing for
      Node. It reads GitHub's issues and writes nothing
- [x] `mise run docs:check`, `mise run check` and the bare `mise run` exit 0
- [ ] In CI, both `test-integration` jobs pass with none skipped

Results of 2026-12-31, on macOS arm64: 265 tests of the pins, the manifest and
the trust anchors passed, and 265 cases of the unit lane. The launcher answered
`digest-mismatch`, the lane built both archives, and its 39 tests passed, none
skipped.

`mise run vendor:assemble-tree-artifacts` ran twice, each time from empty
folders and new downloads. Both runs gave the four driver digests of the table
in "Key Discoveries", and today's four browser digests. Node's signed list and
its four archives, all signed with key
`890C08DB8579162FEE0DF9DB8BEAB4DFCF555EF4`:

| Node archive | SHA-256 |
|--------------|---------|
| `darwin-arm64` | `61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515` |
| `darwin-x64` | `e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32` |
| `linux-arm64` | `445cbe20f8dd106dabd470c81bcb0f7758684dac81dc2b68dffcb8af6de927b5` |
| `linux-x64` | `1866b4e5a0116e006cdffd40c32980429760613406df18fa5e8900efd0a662cd` |

**The guard proves less than this plan says.** It reports nothing for Node, but
today it also finds nothing for 22.23.4. On 30 December at 17:36 UTC, after it
had opened issue #392, the feed's owners took its update back (their pull
request 1608). With the feed of commit `0ddbd80a`, from before that, the guard's
matcher finds the same 25 for 22.23.4, and none for 26.15.1. So a clean daily
run after the merge is no proof while the feed has its old contents.

**In CI, on Linux x64**, the lane of pull request #408 got `digest-mismatch`,
built both archives, both equal to their pins, and passed 39 of 39, none skipped
(run 53011992321). The macOS job runs only on `main`, so the criterion stays
open.

On 2026-12-31 the newest 26.x was 26.15.1, of 17 December. The newest
announcement was the one of that day, about CVE-2026-143945, which names 26.15.1
as its correction.

#### Manual Verification

- [ ] The announcements were read on the day of the merge, with the date and the
      newest one recorded
- [x] The container's result from phase 2 is repeated with the assembled driver
- [x] The built documentation shows the four limits
- [x] The diff of `pins.toml` has only `node.version`, `node.bumped` and the
      four driver digests
- [ ] The pull request names macOS 13.5 and `libatomic`
- [ ] The digests for macOS x64 and Linux arm64 equal those of an assembly that
      the pull request's author did not make. For 26.15.1, the table in "Key
      Discoveries" is one. For any other version, the reviewer assembles once

**The container, on 2026-12-31**, on arm64, without a network, with the driver
of the second assembly:

| Image | `libatomic` | Runs | Answer |
|-------|-------------|------|--------|
| `ubuntu:24.04` | No | 60 of 60 | Exit 3, `runtime-libraries-missing`; the log names `libatomic.so.1` |
| `uv:python3.14-bookworm` | Yes | 1 | Exit 0, `"node":"v26.15.1"` |

### Who may approve a release

Every green `main` run waits for an approval that would make a stable release.
From now until checks 1 to 6 below have passed, **nobody approves one**: it
would ship the 25 flaws or an unchecked Node. After that, approve only a run
whose commit contains phase 3. An older run that still waits has the old driver.
The coordinator tells the people who can approve, and tells them again after a
revert.

### After the merge: only a `main` run and a person can do this

No pull request runs these jobs. The person who merges reads, in this order:

1. `assemble-runtime`: "Verify upstream inputs" and "Assemble tree artifacts"
   pass.
2. `smoke-runtime`: all four jobs pass. macOS on Intel and Linux on arm64 are
   proved only here.
3. `prerelease`: "Prepare prerelease" accepts all eight archives.
4. The release has eight archives, and its `manifest.json` names the four new
   driver digests.
5. With that prerelease installed, and an empty cache folder in
   `ACCELERATOR_CACHE_DIR`: `accelerator cache ensure driver browser` exits 0,
   and the `node` in the printed driver folder reports `v26.15.1`.
6. In a repository where no daemon runs, such as a new one, `accelerator design
   executor ping` gives `"node":"v26.15.1"`, and one `navigate` to a local page
   works. A daemon from before the update would answer with the old Node.
7. The next `main` run: the lane restores its cache, and prints "archives that
   an earlier run of this lane built".

Then that person closes issue #392 as **completed**, with a comment that names
this update. "Not planned" would mean that we accept the flaws. They
read the guard's next daily run (06:17 UTC): none of the 25 findings is there.
Nobody dispatches the guard.

### If the prerelease fails

First check that the failed run's commit contains phase 3. "Prepare prerelease"
takes the newest `main` but its own run's archives. So a run that started before
the merge can fail there although the new driver is good. The same can happen
around a revert. Wait for the next run then.

| What failed | State | What to do |
|-------------|-------|------------|
| `assemble-runtime` or `smoke-runtime`, because a server was down | Nothing is published | A person may re-run the job |
| Either of them, or "Prepare prerelease", because of the new driver | Nothing is published. **Every later prerelease and stable release is blocked** | Revert phase 3 at once, then look for the cause |
| "Finalise prerelease", after it pushed the new version | A draft and a tag may exist | Follow "Partial failure triage" and "AssetVerificationError" in `RELEASING.md`. This is not about Node |
| The published driver, on a user's machine | Prerelease users have it | Revert phase 3. The next prerelease has the old driver |

Revert only commits 3 and 4. Phases 1 and 2 stay. How the revert's own pull
request passes the lane:

| State | The lane |
|-------|----------|
| The cache for today's pins is still there | It takes the old driver from the launcher's trees in it |
| No such cache, and the last release has the new driver | The launcher answers `digest-mismatch`, and the lane builds Node 22.23.4's driver, which nodejs.org still has |
| No such cache, and the last release has the old driver | The launcher downloads it |
| No such cache, and `main` has a version without a published release | The launcher cannot fetch, so the lane fails. Any pull request has this problem then, today too. First repair or replace that release |

So do not delete a bad release before the revert has merged. Without phase 1,
the second state would stop the revert.

After a revert, `node.bumped` has its old date and the 25 flaws are back. If
issue #392 is closed already, a person opens it again. Tell the user the same
day. No stable release is approved until the update is in again.

## Phase 4: Move development and CI (pull request 3)

### Overview

This starts after phase 3's prerelease is good, and PP-1126 and then PP-1128 are
on `main`.

### Changes Required

**File**: `mise.toml`: `node = "26.15.1"`, or the version that phase 3 took.

**File**: `mise.lock`: only the `node` entry, for `linux-x64`, `linux-arm64`,
`macos-x64` and `macos-arm64`. Use the command in "Locking the tools" of
`tasks/README.md`, as PP-1126 leaves it, for `node` alone. Then:

- compare the four checksums with Node's signed `SHASUMS256.txt`. Get it with
  `mise run vendor:verify-upstream-inputs` into an empty `dist/vendor-inputs`,
  because that task checks its signature;
- read the diff: no other tool's entry changes.

**Files**: `.claude/skills/diagram-kit/tools/check-page.js:7`,
`.claude/skills/explore-pr/SKILL.md:302` and
`.claude/skills/explore-pr/reference/content-model.md:1121`: "Node 22" becomes
"Node 22 or later".

There is no new test. No behaviour of ours changes, and `mise install --locked`
checks the checksums. The proof is that everything still passes on the new Node.

### Success Criteria

#### Automated Verification

- [ ] `mise install --locked` ends with no change to `mise.lock`, and `node
      --version` in the repository gives the new version
- [ ] The bare `mise run` exits 0. This includes the end-to-end and visual
      tests, which nobody has run on Node 26 yet
- [ ] `npm ci` changes neither `cli/visualiser/frontend/package-lock.json` nor
      `docs-site/package-lock.json`
- [ ] `node --test .claude/skills/explore-pr/tests/*.test.js` passes on the new
      Node. No `mise run` lane covers it
- [ ] `CI passed` is green

#### Manual Verification

- [ ] The four checksums equal those in Node's signed list
- [ ] The next `main` run's `prerelease` passes
- [ ] PP-1055 is looked at again, because npm 11 removes its cause

To go back, revert the pull request. It touches nothing that we ship.

## Testing Strategy

Each commit starts with its failing test, except where this plan says that there
is none. Unit tests use stand-ins for the network, `gpg`, `cosign` and the
assembly, and the real digest check. The real assembly is proved by the two CI
pushes of phase 1, by every CI run of phase 3 and by `assemble-runtime`.

## Performance Considerations

macOS runners are this repository's bottleneck, so this is per job
`test-integration` on `macos-latest`:

| Case | Added time | When |
|------|-----------|------|
| No change of a pin | None | Until pull request 2, and later whenever no archives are kept |
| First run after pull request 1, in each scope | 10 to 20 seconds, one download by the launcher | Once |
| Cold, with an unpublished pin | About 1 minute, at most 2 | Every run of pull request 2 until one `test-integration` job on macOS ends green, again after each change of `pins.toml`, the same on `main`, and other pull requests that take in that `main` before its cache is saved |
| Warm, with kept archives | A few seconds, to compare and unpack | The normal case after pull request 2, until the next change of `pins.toml` |

A pull request has no macOS integration job, so all macOS times below fall on
`main`. The figures are estimates for the runner. Their basis:

- `assemble-runtime` on Linux, last 8 `main` runs: 7 to 13 seconds to fetch and
  verify all four platforms, and 108 to 185 seconds to assemble them. So 27 to
  46 seconds for one platform.
- This Mac, one platform: 20 seconds of processor time, and 24 to 39 seconds to
  assemble.
- To compare and unpack both archives: 1.1 seconds here. We allow a few seconds
  on a busy runner.

**Measured on 2026-12-30, and longer than estimated**: a cold build took about 2
minutes on the hosted Linux runner and nearly 5 on the hosted macOS one, beside
the other lanes. On macOS this lane then ended last, 2 seconds after two others.

The lanes run beside each other. In the last six macOS jobs on `main` that were
read, this lane ended 2 to 3 minutes before the last lane did. So a cold build
should add little or nothing to the job's length. It still uses one of the
runner's few cores, and the first push of phase 1 measures it.

Assembling one platform took at most 1.0 GB of memory here, for macOS arm64 and
for Linux x64. The macOS runner should have 7 GB; the first push shows whether
that is enough beside the other lanes.

Two costs to know: a run that fails, or that a new push cancels, saves no cache,
so the next one builds again. And a new cache entry is about 150 MB for each
system and scope.

Phase 4 changes `mise.lock`, which is in the name of every tools cache. Each job
then installs its tools once. On macOS that is about 26 to 33 seconds, and about
20 more to save them. A pull request has three such macOS jobs. A `main` run has
three more, plus `prerelease`, which after PP-1126 installs fresh in any case.

Together, pull request 2 adds about 1 to 2 minutes of macOS time to each run
until the first green one, the same on `main`, and a few seconds to each later
run.

## Risks

| Risk | What we do |
|------|-----------|
| The launcher also answers `digest-mismatch` for a damaged download from a good release. The lane then builds, and hides that | The lane prints the launcher's text first. What it tests still equals the pin. A separate cause would need a change of the launcher, and the executor reads the same word |
| After a build, the lane no longer uses the launcher's download until the pins change again | This is so today too: the cache entry in use is from 22 November. Step 5 after the merge checks the download |
| A publisher's server is down during a cold run | The lane fails. A person runs it again |
| The macOS runner has no `gpg`, or the build needs too much memory beside other lanes | The first CI push of phase 1 shows it, before anything depends on it |
| Node 26 is not tested on Intel macOS or Linux arm64 before the merge | Only `smoke-runtime` can. The revert is ready, and the image lists of both Linux runners name `g++`, which brings `libatomic` |
| A user on macOS 13.0 to 13.4 loses the browser crawl | It waits for the user's answer. The error names the log |
| PP-1074 or PP-1080 changes `supervised-daemon.js` first | Phase 1 changes six places in it. Whoever comes second adapts |
| PP-1126 or PP-1128 changes `main.yml` or `cosign` during this work | Phase 1 changes one step's `path`. A new `cosign` source changes nothing here, and the lane then tests it |

## Migration Notes

A developer's `cli/target/design-automation-cache` stays valid. After phase 3,
the first local run of the lane builds, and needs the network. After phase 4,
each developer runs `mise install`.

## References

- Work item: `meta/work/PP-1132-update-the-vendored-node-to-26-15-1.md`
- Its review:
  `meta/reviews/work/draft-y69fvz-update-the-vendored-node-to-26-15-1-review-1.md`
- `RELEASING.md`, "Vendored-runtime trust anchors"
- PP-1126, PP-1127 and PP-1128, which are not on `main` yet

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Prove macOS on a Mac before the merge and on `main` after it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - prove Linux and macOS with two pushes, as the plan first said
  - always take the exclusion of macOS out for the proving push
- **Why**: since the plan was written, `main` stopped running the macOS
  integration job on pull requests, because hosted macOS machines are scarce.
- **Cost**: a wrong macOS arm64 pin, or a macOS runner that cannot build, shows
  only on `main`. It stops the next prerelease, but ships nothing.
- **Enforced at**: `tasks/README.md` — ``| `test-integration` | Linux           |``

### D2: Every suite names the Node its daemons run on

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - default to the test runner's Node
  - put the driver's Node first on `PATH` and start the suites with it
- **Why**: a default would let a suite test the wrong Node unnoticed, which is
  the fault this corrects. The daemon also gets none of the test runner's own
  options: today they reach it, `--test-name-pattern` of a filtered run
  included.
- **Cost**: each suite that starts a daemon passes one more option.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
    `node: resolveNode(),`
  - `skills/design/inventory-design/scripts/playwright/supervised-daemon.js` —
    `execArgv: [],`
- **Pinned by**:
  - `lib/supervised-daemon.test.js::a daemon starts once, on the named Node`
  - `lib/supervised-daemon.test.js::the test runner's NODE_OPTIONS do not reach
    the named Node`
  - `lib/supervised-daemon.test.js::no option of the test runner's Node reaches
    the named Node`

### D3: Keep the built archives, and compare them with the pins at every run

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the unpacked trees, which need no unpacking
- **Why**: the pins name an archive's digest. An unpacked tree from a cache could
  not be compared with anything reviewed.
- **Cost**: each run that uses them hashes and unpacks both archives again.
- **Enforced at**: `tasks/test/runtime_trees.py` —
  `def equal_their_pins(self) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/test_design_automation_built_archives.py::test_a_changed_kept_archive_is_not_used`
  - `tests/unit/tasks/test_design_automation_built_archives.py::test_a_run_leaves_only_the_kept_archives_behind`

### D4: Look for kept archives before asking the launcher

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ask the launcher first, and fall back to kept archives
- **Why**: a saved CI cache is never overwritten. The cache of a new pin holds no
  launcher tree, so a lane that asked first would download at every run.
- **Cost**: a machine that has built archives no longer tests the launcher's own
  download, until the pins change or the archives are deleted.
- **Enforced at**: `tasks/test/runtime_trees.py` —
  `if archives.equal_their_pins():`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_built_archives.py::test_kept_archives_need_neither_the_launcher_nor_a_second_build`

### D5: Build only when the launcher's cause is `digest-mismatch`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - build whenever the launcher fails
  - give a damaged download a cause of its own in the launcher
- **Why**: any other cause is a fault of the launcher, the release or the
  network, and a build would hide it.
- **Cost**: a damaged download of a good release has the same cause, so the lane
  builds then too. It prints the launcher's text first.
- **Enforced at**: `tasks/test/runtime_trees.py` —
  `if refusal.cause != _DIGEST_MISMATCH:`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_built_archives.py::test_any_other_refusal_fails_the_lane_and_builds_nothing`

### D6: Keep the cache's name, and add the archives' folder to its paths

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - give the cache a new name
  - keep the archives in a cache of their own
- **Why**: GitHub also compares the list of paths, so an entry without the
  archives no longer matches. A second cache would need a second step for the
  same life cycle.
- **Cost**: each system and scope starts cold once after this change.
- **Enforced at**: `.github/workflows/main.yml` —
  `cli/target/design-automation-archives`
- **Pinned by**:
  `tests/unit/tasks/test_workflows.py::test_the_integration_job_restores_the_runtime_trees_before_the_tests`

### D7: Prove the build on a hosted macOS machine before the merge

- **Decided in**: implementation, by the coordinator, on 2026-12-30
- **Status**: active; supersedes D1 for pull request 1. D1 still holds for every
  later change of a pin
- **Alternatives**:
  - let two runs on a Mac stand in for the hosted machine, as D1 says
  - take the exclusion of macOS out for good
- **Why**: a Mac on a desk does not show whether the hosted machine has `gpg`,
  the memory and the network that a build needs. New pins reach `main` with pull
  request 2, and a lane that cannot build there would stop the prerelease.
- **Cost**: a macOS integration job for each proving push, while hosted macOS
  machines are scarce. A job that gets no machine is run again, at most three
  times, which "What We're NOT Doing" otherwise rules out.
- **Enforced at**: nothing. The commits that prove it are removed before the
  pull request is ready, and its difference from `main` leaves the exclusion as
  it is.

### D8: Tell the two Nodes apart by the file that was started

- **Decided in**: review of pull request #400
- **Status**: active
- **Alternatives**:
  - compare versions only, which proves nothing while both Nodes are 22.23.4
  - let the shipped daemon report its Node's path in its answer to `ping`
  - share one object with the driver's Node between both suites
- **Why**: the supervision knows which file it started, so a test can compare
  that with the driver's `node` whatever the versions are, and the product does
  not change for a test.
- **Cost**: each runtime suite checks it once, in its first `ping` test.
- **Enforced at**:
  - `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js` —
    `assert.equal(daemon.node, requireNode());`
  - `skills/design/inventory-design/scripts/playwright/test-run.js` —
    `assert.equal(daemon.node, requireNode());`
- **Pinned by**:
  `lib/supervised-daemon.test.js::a daemon says which Node it was started on`

### D9: Give the lane's vendored programs no job token

- **Decided in**: review of pull request #400
- **Status**: active; changes what phase 1 says about the token on `main`
- **Alternatives**: leave the token to PP-1127, as the plan first did
- **Why**: Node, `playwright-core` and Chromium need no token, and since this
  pull request the driver's own Node runs where one is set.
- **Cost**: none known. The other lanes and the job's rights stay with PP-1127.
- **Enforced at**: `tasks/test/integration.py` —
  `**dict.fromkeys(JOB_TOKEN_VARIABLES, ""),`
- **Pinned by**:
  `tests/unit/tasks/test_design_automation_runtime_trees.py::test_no_node_process_in_the_lane_gets_the_job_s_token`

### D10: Leave the launcher's restored trees as they are

- **Decided in**: review of pull request #400
- **Status**: active
- **Alternatives**: check each file of the launcher's trees after CI restores
  them, or no longer keep them in the cache
- **Why**: this is so today, and nothing from there reaches a release. The
  launcher checks their signed description. A pull request can save a cache only
  in its own scope.
- **Cost**: a changed file in a restored tree is not noticed by the lane. The
  archives that the lane builds do not have this gap.
- **Enforced at**: nothing; this is a choice not to act.

### D11: Treat a broken pipe at the handoff as the child's end, not as a fault

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - read the log and classify it inside the spawner
  - make the child wait until the identity has been written
- **Why**: a driver without a library ends before the write. The cause is in its
  log, and the launch sequence is the one place that reads it.
- **Cost**: the spawner can return the identity of a child that has ended, so
  its caller must ask.
- **Enforced at**: `cli/design-adapters/src/process.rs` —
  `Err(error) if error.kind() == std::io::ErrorKind::BrokenPipe => Ok(()),`
- **Pinned by**:
  `cli/design-adapters/src/process.rs::a_handoff_to_a_child_that_has_ended_is_no_failure`

### D12: Ask the system for the child's exit, and count a reaped child as ended

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - `kill(pid, 0)`, as the reuse check does: it still finds a child that has
    ended, until someone reaps it
  - carry the `Child` through the ports instead of its number
- **Why**: only `waitpid` tells a parent that its own child has ended. The child
  is gone after the first answer, or at once where the caller ignores `SIGCHLD`,
  and "no such child" then means that it has ended.
- **Cost**: the answer is right only for a child of this process, so the port's
  text says so.
- **Enforced at**: `cli/design-adapters/src/process.rs` —
  `let already_reaped = reaped == -1`
- **Pinned by**:
  `cli/design-adapters/src/process.rs::a_child_has_ended_only_once_it_ends_and_from_then_on`

### D13: Give an unexplained end a code of its own, and do not guess its cause

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - reuse `daemon-start-timeout`, whose text says that 30 seconds passed
  - recognise the macOS loader's lines and downgrade with a new reason
- **Why**: only the two conditions that the Linux loader names have a remedy we
  know. For anything else the log holds the cause, so the text names the log.
- **Cost**: a user on macOS 13.0 to 13.4 finds the macOS version in the log and
  the documentation, not in the message.
- **Enforced at**: `cli/design/src/executor/launch.rs` —
  `Start::Ended => LauncherError::DaemonEndedAtStart { bootstrap_log },`
- **Pinned by**:
  - `cli/design/src/executor/launch.rs::a_daemon_that_ended_for_an_unknown_reason_is_reported_with_its_log`
  - `cli/design-cli/tests/executor_runtime.rs::a_driver_the_macos_loader_refuses_is_reported_within_the_start_limit`

### D14: In each poll, look for the record, then the child's end, then the clock

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ask first whether the child has ended
- **Why**: a published record means a good start, as today, whatever happens to
  the daemon next. An end is more exact than a timeout, so it comes before the
  clock.
- **Cost**: a daemon that publishes and then ends at once is handed to the
  client, which reports a refused connection. This is so today too.
- **Enforced at**: `cli/design/src/executor/launch.rs` —
  `if self.control.has_ended(pid) {`
- **Pinned by**:
  - `cli/design/src/executor/launch.rs::a_daemon_that_published_its_record_is_ready_even_if_it_then_ended`
  - `cli/design/src/executor/launch.rs::a_daemon_that_ended_is_classified_at_once_and_never_signalled`

### D15: Name `libatomic` in the notice already in this phase

- **Decided in**: implementation, after the coordinator asked that the message
  name what is missing
- **Status**: active; changes the plan, which adds the example in phase 3
- **Alternatives**:
  - add the example with the new pins, as the plan says
  - carry the library that the loader names from the log into the executor's
    answer and the notice
- **Why**: the old notice speaks of a "named library" and names none. Both
  phases go in one pull request, so no user sees the text without the Node that
  needs the library.
- **Cost**: the notice is a fixed text. For any other library, only the driver's
  log has the exact name. If phase 3 alone is reverted, the example names a
  library that the old Node does not need.
- **Enforced at**: `cli/design/src/runtime/downgrade.rs` —
  `is missing, for example libatomic)`
- **Pinned by**:
  `cli/design/tests/downgrade_goldens.rs::every_reason_reproduces_its_golden_byte_for_byte`

### D16: Take Node 26.15.1, the newest 26 on the day of the change

- **Decided in**: plan
- **Status**: active
- **Alternatives**: Node 24.24.0, which does not need `libatomic`, or 22.24.0,
  which keeps both of the old limits
- **Why**: it has the longest support, and no announcement up to 17 December
  2026 names a flaw in it. The user accepted macOS 13.5 and `libatomic`.
- **Cost**: a user on macOS 13.0 to 13.4, or on Linux without `libatomic`, loses
  the browser crawl.
- **Enforced at**: `pins.toml` — `version = "26.15.1"`
- **Pinned by**:
  `tests/unit/tasks/test_tree_artifact_pins.py::test_manifest_fixture_digests_are_the_pinned_ones`

### D17: Name the limits wherever requirements are stated, and explain them once

- **Decided in**: implementation
- **Status**: active; adds two pages to those that the plan names
- **Alternatives**: change only `design.md` and `internals.md`, as the plan says
- **Why**: "Getting Started" said only "macOS or Linux", and "Design
  Convergence" still asked for a Node 20 of the user's own and named a cache
  folder that is gone. How to install `libatomic` stays in one place, and the
  other pages link to it.
- **Cost**: a change of a limit now touches four pages and the changelog.
- **Enforced at**:
  - `docs-site/src/content/docs/design.md` —
    `The bundled runtime needs macOS 13.5 or later`
  - `docs-site/src/content/docs/internals.md` —
    `no glibc floor. The browser that the design skills drive needs more`
  - `docs-site/src/content/docs/getting-started.mdx` —
    `The design skills' browser needs macOS 13.5 or later`
  - `docs-site/src/content/docs/skills/design-convergence.md` —
    `They need **macOS 13.5 or later**`

### D18: Give the client everything the user has set except `NODE_OPTIONS`

- **Decided in**: review of pull request #408
- **Status**: active
- **Alternatives**:
  - give the client an allowlist, as the daemon has
  - leave the variable, as before
- **Why**: Node refuses to start with an option that it does not accept there,
  and the lists of 22 and 26 differ. The client reads the login values from its
  environment, so an allowlist would have to grow with each of them.
- **Cost**: nobody can tune the bundled Node's client through this variable.
- **Enforced at**: `cli/design-adapters/src/process.rs` —
  `command.env_remove("NODE_OPTIONS");`
- **Pinned by**:
  `cli/design-cli/tests/executor_runtime.rs::the_client_does_not_obey_options_meant_for_the_user_s_node`

### D19: Let the skill repeat the executor's message for any other failure

- **Decided in**: review of pull request #408
- **Status**: active
- **Alternatives**:
  - give `daemon-ended-at-start` a reason and a notice of its own
  - only say in the changelog that `executor ping` shows the message
- **Why**: the message names the log, and the general notice does not. It needs
  no new reason, and it helps with every other failure too.
- **Cost**: it is an instruction to a model. A test holds the text, not what the
  model does with it.
- **Enforced at**: `skills/design/inventory-design/SKILL.md` —
  `can name the log that holds the cause.`
- **Pinned by**:
  `tests/unit/tasks/test_design_structure.py::test_a_failed_ping_passes_on_what_the_executor_said`

### D20: Let a daemon from before an update run until it is idle

- **Decided in**: review of pull request #408
- **Status**: active
- **Alternatives**:
  - record the driver in the daemon's state, end a daemon of another driver and
    start anew
  - give each driver a state folder of its own, as each browser has
- **Why**: a crawl stops its daemon at its end, so few are left, and an idle one
  ends after 10 minutes. The executor never signals a recorded daemon, because
  its number may belong to another process by then.
- **Cost**: a crawl right after an update can still run on the old Node. On a
  Linux without `libatomic` its client then fails without the notice.
- **Enforced at**: nothing; this is a choice not to act.
