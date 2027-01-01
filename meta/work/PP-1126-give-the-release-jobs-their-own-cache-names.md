---
type: "work-item"
id: "PP-1126"
external_id: "PP-1126"
aliases: ["draft-kqf9yp"]
title: "Install the release jobs' tools fresh, without a tools cache"
date: "2026-12-30T12:32:45+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1039", "work-item:PP-1017", "work-item:PP-1026", "work-item:PP-1016", "work-item:PP-1028", "work-item:PP-1127", "work-item:PP-1015"]
tags: ["ci", "security", "github-actions"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1126: Install the release jobs' tools fresh, without a tools cache

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`prerelease` and `release` build and sign what we ship. Today both restore
their tools from a GitHub Actions cache entry that a test job usually saves.
This task makes them install their tools fresh on every run, so that no other
job's cache supplies them, and adds a workflow test that keeps it so. The test
also stops another job from sharing their cargo cache names by accident.

It also pins two checksums that are missing today, for every job: one for
`minisign`, which signs the release, and one for mise itself.

The two jobs keep their cargo build cache, which other jobs could still write
to. PP-1127, the second half of the same decision, deals with that.

## Context

An "outside package" is third-party code from a registry, such as an npm, PyPI
or crates.io package. "The user" is the maintainer, Toby Clemson.

**The risk.** Every job of a `main` run shares one cache scope. Test and check
jobs run outside packages in that scope, and `prerelease` waits for most of
them before it restores its caches. A harmful package could possibly put its
own content where a release job restores from, and the release job could then
run it or sign it. Nobody has tried this here, and there is no sign that it
has happened. GitHub's documentation says: "Cache contents are not signed or
verified". mise's says: "`mise.lock` verifies what mise downloads, not what is
already on disk. A restored CI cache or a shared extraction store is trusted
as is."

**The decision.** On 2026-12-30 (UTC) the user decided to take both measures:

1. The release jobs install their tools fresh and restore no tools cache. This
   item.
2. The other jobs that run outside packages lose the right to save cache
   entries. PP-1127 designs and measures that first, and the user decides
   again before it is built.

This replaces the user's earlier choice of the same day, to give the release
jobs a tools cache under a name of their own. A name is no barrier to a
package that deliberately writes to the cache. A fresh install is a barrier
against a changed tools cache, and only against that. See "What this item
protects, and what it does not".

**The decision on checksums.** On 2026-12-30 the user decided that this item
also pins checksums for `minisign` and for mise itself. The number of this
decision in the CI epic's run is D45. The other options were a separate item
later, or no change. `minisign` runs beside the signing key, so it most needs
one.
Two tools stay without a checksum, as named limits:

- `rust` stays as it is, because rustup checks its own downloads.
- `cosign` stays as it is, because the release jobs never run it.

### What the release jobs take from a cache

| What | From a cache now? | After this item | What checks it then |
| --- | --- | --- | --- |
| mise itself and 14 of the 15 tools in `mise.toml` | Yes: `mise-v1-macos-arm64-…`, which `test-e2e` and `smoke-runtime` on macOS share | Downloaded | See the next table |
| rust, the 15th tool | No: installed on each run, outside the cached folder | Unchanged | See the next table |
| Python packages | No | Unchanged | Hashes in `uv.lock` |
| Frontend npm packages | No | Unchanged | Hashes in `package-lock.json` |
| Crate sources, programs in `~/.cargo/bin` and compiled output in `cli/target` | **Yes**: `v0-rust-…-prerelease-Darwin-arm64-…` or `…-release-…` | **Unchanged: still from a cache** | Nothing |

So the cargo cache is the only one left. The names keep it apart from other
jobs in normal use, but any `main` job with write access to the cache could
save an entry under them.

The vendored browser and driver archives come from the `assemble-runtime` job
as workflow artifacts, not from a cache. That job does restore the shared
tools cache, but `prepare` checks each archive against `pins.toml` before
anything is signed.

### Which tools have no checksum today

`mise.lock` holds a checksum for 12 of the 15 tools, on all four platforms. The
rest:

| Tool | Do the release jobs run it? | What stands in for a checksum today | After this item |
| --- | --- | --- | --- |
| `minisign` | **Yes: it signs the release, in the step that holds the signing key** | Nothing: only its version is pinned | A checksum in `mise.lock` |
| `rust` | Yes: it compiles what we ship | rustup compares its downloads with Rust's own release list, from the same server. Only the version is pinned here | Unchanged: a named limit |
| `cosign` | No: installed, never run by these jobs | Nothing: only its version is pinned | Unchanged: a named limit |
| mise itself (not in `mise.lock`) | Yes | Nothing: only its version is pinned. The action has a `sha256` input, which no job sets | A checksum in every job that installs it |

The four platforms are macOS on ARM, macOS on Intel, Linux on x64 and Linux on
ARM. `smoke-runtime` is the one CI job that runs on all four, and it installs
every tool on each. `minisign` 0.12 has no Intel build for macOS: the file it
publishes for macOS holds an ARM program only. The Intel job installs that file
today and never runs it.

### What this item protects, and what it does not

It stops:

- a changed tools cache entry from reaching a release job
- a later workflow change from quietly giving a release job a tools cache
  again, or making another job share its cargo cache names, because the test
  fails
- a download server from sending a wrong `minisign` or a wrong mise, in any job
  that downloads it

It does not stop:

- a package in any `main` job with write access to the cache from possibly
  saving an entry under a release job's cargo name
- **such a cargo entry from changing the fresh tools too.** The cargo cache is
  restored after the tools are installed, and GitHub warns that "extracted
  caches may modify files that are subsequently executed in a workflow run".
  So the tools are safe from every cache only once the cargo cache is
- a package in one of the eight jobs with `actions: write`, which PP-1127
  lists, from deleting a release job's entry
- a download server from sending a wrong `rust` or `cosign`
- **a changed mise in another job's restored tools cache from running once.**
  The action asks a restored mise for its version before it checks the
  checksum. The step then fails, but the program has run. The release jobs
  restore no mise, so this does not reach them
- a wrong mise on a developer's machine. Each developer installs mise their own
  way, and nothing here checks it. `minisign` is checked there
- the outside packages the release jobs run themselves, such as the crates we
  ship

## Requirements

1. In `.github/workflows/main.yml`, the `jdx/mise-action` step of `prerelease`
   and of `release` sets `cache: false`. The action then neither restores nor
   saves a tools cache.
2. Their cargo cache stays, under its present names.
3. A unit test in `tests/unit/tasks/test_workflows.py` reads every file in
   `.github/workflows`. The "release jobs" are `prerelease` and `release` in
   `main.yml`. For each breakage below the test fails and names the workflow
   file, the job, and the setting or action at fault. In row a it names what
   is missing, and in row g the file and the job id. In row h it also names the
   platform. In row i it names the tool and the platform, or all four platforms
   when the entry is missing.

   | | Breakage |
   | --- | --- |
   | a | A release job is missing, or has no `jdx/mise-action` step |
   | b | A `jdx/mise-action` step in a release job has no `cache` input, or any value but the YAML boolean `false`. A quoted `'false'` fails too |
   | c | A release job uses an action that is not on the test's list. Owner and name must both match. The list holds the six they use now: `actions/create-github-app-token`, `actions/checkout`, `jdx/mise-action`, `Swatinem/rust-cache`, `actions/download-artifact` and `actions/attest-build-provenance` |
   | d | A `rust-cache` step in a release job sets any input but `key` and `workspaces`, or a workspace other than `cli` |
   | e | Another job's `rust-cache` step sets `add-job-id-key`, a `prefix-key` that does not start with `ci-experiment-`, or a `shared-key` that is not exactly `${{ steps.cache-pins.outputs.key }}` |
   | f | The `key` of an `actions/cache` step, or of its `save` form, starts with `v0-rust-` or with an expression, in any job |
   | g | A workflow file other than `main.yml` has a job whose id is `prerelease` or `release` |
   | h | A `jdx/mise-action` step, in any job of any workflow file, has a `sha256` that does not come out, on each platform its job runs on, as the checksum in the test's own table for that platform and that step's mise version. A missing input, a platform that comes out empty, and a version or platform that is not in the table all fail |
   | i | `mise.lock` has no SHA-256 checksum for `minisign` on one of the four platforms, or has no `minisign` entry |

   Row c makes whoever adds an action to a release job check first that it
   restores no cache. Rows d to g keep the cargo names apart from other jobs,
   which costs little here and is the only guard on them until PP-1127's
   design is built. Row e allows two things: the CI experiments' names, which
   start with `ci-experiment-`, and the hash that each job already uses as its
   key, which holds no job id. Row h fails on a platform without a checksum
   because the action skips the check, without a word, when `sha256` is empty.
4. **A checksum for `minisign`.** `mise.lock` holds a SHA-256 checksum for
   `minisign` on all four platforms, so an install fails on a mismatch, in CI
   and on a developer's machine. To get one, `minisign` moves in `mise.toml`
   from mise's `ubi` source to one that records checksums. The version stays
   0.12. The new source must install on all four platforms, and must put the
   right program on the path on Linux, where one archive holds two. The plan
   chooses the source, and mise's `github` source is the first candidate. The
   `aqua` source does not meet this: it covers only macOS on ARM and Linux on
   x64, and the install then fails on the other two.
5. **A checksum for mise itself.** Every `jdx/mise-action` step in
   `.github/workflows` checks the mise it installs against a pinned SHA-256
   checksum for the platform it runs on. There are 19 such steps, 18 in
   `main.yml` and one in `runtime-pin-guard.yml`. The checksums are those of the
   program file itself, in the mise release's `SHASUMS256.txt`. The workflows
   hold the values that the action uses. The test holds a second copy, a table
   by mise version and platform, as the test of the CI experiments' gate job
   does today. So the two must agree, and a new mise version fails the test
   until its four checksums are in both.
6. The change to `mise.toml` and `mise.lock` works for every job, not only for
   the release jobs.
7. `tasks/README.md` gains the section under Technical Notes, "README text".
   The wording may change; each fact in it must stay.
8. No retry is added. See "When a download server fails" below.

Out of scope:

- The cargo cache's contents, and the other jobs' write access to it:
  PP-1127. Only its names are guarded here.
- Checksums for `cosign` and `rust`, by the user's decision above.
- The tools cache of every job but `prerelease` and `release`. That includes
  `build-docs`, which builds the public documentation site with tools from the
  shared cache, but signs nothing and holds no release key.
- An upgrade of mise.
- The size of the repository's caches, which is PP-1017's.

## Acceptance Criteria

- [x] Given `main.yml`, when the `jdx/mise-action` steps of `prerelease` and
      `release` are read, then each has `cache: false`.
- [x] Given the change's diff, when `.github/workflows` is read, then the only
      differences are `cache: true` becoming `cache: false` in those two steps,
      a `sha256` input in each of the 19 `jdx/mise-action` steps, and the
      pinned checksums that those inputs use.
- [x] Given `mise.lock`, when its `minisign` entry is read, then it holds a
      SHA-256 checksum for each of the four platforms, and each equals the
      checksum of the file that `minisign` 0.12 publishes for that platform.
- [x] Given a scratch copy of `mise.toml` and `mise.lock`, when `minisign` is
      installed for each of the four platforms, then the install passes with
      the right checksum and fails with a wrong one. After the install that
      passed, the `minisign` on the path is the program built for that platform
      and reports version 0.12 where it can run, except on macOS on Intel,
      where it is the ARM program, as today. The platforms that were tried
      without a machine of that kind are named in the pull request.
- [x] Given the pinned checksum of mise for each of the four platforms, when it
      is compared with the mise release's `SHASUMS256.txt`, then the two are
      equal. Given the pinned action's own script, run on a developer's machine
      with a scratch home folder and a wrong `sha256`, then it fails with
      "SHA256 mismatch", and its output is quoted in the pull request.
- [x] Given the repository's workflow files, when the test runs, then it
      passes.
- [x] Given a copy of the workflow files with one breakage from the table in
      requirement 3, when the test runs over it, then it fails and names what
      requirement 3 asks for. The cases are:
      - rows a to d, each for both release jobs: a, a missing job and a missing
        step; b, a missing input, `true`, `'false'` in quotes and an
        expression; c, an unlisted action and a listed name from another
        owner; d, one other input and one other workspace
      - row e: each of the three settings
      - row f: each of the two starts, in `actions/cache` and in its `save`
        form
      - row g: each of the two ids
      - row h: a missing input in a release job, in another job and in
        `runtime-pin-guard.yml`; a platform that comes out empty; a value that
        differs from the table; and a mise version, and a platform, that is not
        in the table
      - row i: a missing checksum for each of the four platforms, and a missing
        `minisign` entry
- [x] Given another job with a `prefix-key` that starts with
      `ci-experiment-`, or the one `shared-key` row e allows, when the test
      runs, then it passes.
- [x] Given `tasks/README.md`, when a maintainer reads its section on the
      release jobs' caches, then it states every fact in "README text".
- [x] Given the change, when `mise run` runs locally, then it exits 0.
- [x] Given the pull request's CI run, when it ends, then every job that a pull
      request starts has passed its install step, on Linux and on macOS, and
      the tests that sign with `minisign`, in `test_signing.py` and in
      `cli/launcher`, have passed on both.
      *Evidence (2026-12-31):* run 52825131176, on the merged head `f87e9f6f`.
      All 13 jobs that did work passed, install step included. The Linux and
      macOS unit jobs (163520450068 and 163520450032) each passed all 16 tests
      of `test_signing.py` and the whole `cli` lane, which holds the launcher's
      tests. Since PP-1133, a pull request starts one macOS job.
- [x] Given `main` runs after the merge, when the jobs that a pull request does
      not start are read, then `check-measure-harness` on both systems,
      `assemble-runtime` and all four `smoke-runtime` jobs have each passed
      their install step once. Different runs may prove different jobs. The run
      ids are recorded in this item, and so is any earlier failure of these
      steps, with its cause.
      *Evidence (2026-12-31):* the first `main` run after the merge,
      52829997559, proves all seven. `check-measure-harness`: 163536994829
      (macOS) and 163536994874 (Linux). `assemble-runtime`: 163536995983.
      `smoke-runtime`: 163539114389 (macOS on Intel), 163539114403 (macOS on
      ARM), 163539114488 (Linux on ARM) and 163539114554 (Linux on x64). There
      was no earlier failure of these steps.
- [x] Given the first `prerelease` on `main` after the merge that completes
      its install step, when its log is read, then that step reports 15 tools
      installed and none already installed, no line reports a tools cache
      restored or saved, and the cargo step's key still contains
      `-prerelease-Darwin-arm64-`.
      *Evidence (2026-12-31):* run 52837570202, job 163593124711. The step
      reports "15/15 · installed 15 tools in 10.9s" and none already installed.
      No line reports a tools cache restored or saved. The cargo key holds
      `-prerelease-Darwin-arm64-3eccf5f7-b2f0e48a`. The `prerelease` job of the
      `main` run before it, 52829997559, was cancelled before it got a runner.
- [x] Given the first three `prerelease` runs on `main` whose install step
      passed after the merge, when their logs are read, then the run
      ids and the length of each install step are recorded in this item, under
      "Added time". So is any `prerelease` before the third whose install step
      failed, with the cause. If a step failed or took more than 60 seconds,
      the user is told, and the date is recorded beside the run.
      *Evidence (2026-12-31):* 20, 20 and 25 s, under "Added time". None failed,
      and none took more than 60 s.

The item is done when all fourteen are met. The last three come only from
ordinary `main` runs, which pushes to `main` start without anyone's help.
Whoever does this item reads those logs, records the results and tells the
user. Nobody runs, re-runs, dispatches or approves a workflow or a release for
this proof.

`release` has the same setting. When the user next approves a release for other
reasons, its log should show the same facts, with `-release-Darwin-arm64-` in
the cargo key, and its run id is added beside the others. `build-docs` runs
only then too, and its install step is read at the same time.
`runtime-pin-guard.yml` runs on a schedule, and its next run is read as well.
None of that holds this item open.

## Open Questions

None. The first question, on checksums for `minisign` and mise, was decided on
2026-12-30. See "The decision on checksums" in the Context.

## Dependencies

- Blocked by: none.
- PP-1119 (pull request #390, open) changes the same two files, `main.yml` and
  `test_workflows.py`. Whichever merges second resolves a small conflict.
- Blocks: none. PP-1127 can start before this item is done. The item that
  builds its chosen design must look again at this item's README section and at
  rows c to g of the test. One of the designs that PP-1127 compares takes
  the cargo cache away from the release jobs.
- Outside systems: the install now needs the tools' download servers, GitHub
  and nodejs.org, on every release run. It already needed PyPI, npm and Rust's
  server.
- An upgrade of mise past 2026.11.14: mise's documentation says that later
  releases no longer have the `ubi` source. An earlier notice named 2027.1.0,
  but the removal came sooner. This item moves `minisign` off `ubi`. `cosign`
  is still installed from it, so it must move too before mise is upgraded.
  Until then a developer whose own mise is newer than that cannot install this
  repository's tools, before or after this item. No item covers `cosign` yet.
- Each later upgrade of mise must also update its four checksums, and each
  upgrade of `minisign` its checksums in `mise.lock`. The test fails, or the
  install does, when one is forgotten.
- PP-1116 (not on `main` yet) can count the tools half of its open question 1
  as answered once this merges. The cargo half waits for PP-1127.
- PP-1028 plans to cache what every CI run downloads. It must leave the two
  release jobs out, and the test holds that.
- PP-1017 plans to share cargo keys where builds coincide. It may do so only
  among other jobs, as row e allows.
- PP-1026 may split `prerelease` into several jobs. The test must then count
  each new job that builds or signs what we ship as a release job.
- PP-1016 may share compiled output between jobs. A new mechanism, such as
  sccache, must stay out of the release jobs, or this decision is reopened.
- PP-1015's experiment harness needs no change. It refuses both release jobs
  and already understands `cache: false`.

## Assumptions

- `mise-action` keeps its present meaning of `cache: false`: no restore and no
  save. This was read in the source of the pinned commit. Whoever changes that
  version checks it again.
- The macOS runner image has no mise tools of its own. The 30 installs without
  a cache that were read all installed all 15.

## Technical Notes

**Size**: M — two changed lines and 19 `sha256` inputs in the workflows, the
`minisign` entry in `mise.toml` and `mise.lock`, one table-driven test in
`tests/unit/tasks/test_workflows.py`, and one README section. The test, with
about 40 cases, is most of the work. The tool change reaches every job.

### Added time

About none. The figures come from CI runs of 24 to 30 December 2026.

| Install step | Runs | Shortest | Median | Longest |
| --- | --- | --- | --- | --- |
| `prerelease`, tools from the cache | 13 | 23 s | 30 s | 37 s |
| `test-e2e` macOS, no cache entry, without the save | 4 | 24 s | 30 s | 33 s |
| All macOS jobs, no cache entry, without the save | 30 | 24 s | 33 s | 37 s |

`test-e2e` is the closest match, because it installs the same tools in the
same way. Its tools took 11 to 16 seconds to install. In `prerelease` that
install replaces a restore of 6 to 17 seconds. Rust and the Python packages,
which take most of the rest, are downloaded on every run already. The release
jobs will save no tools cache, so the 7 to 36 seconds of saving that other jobs
show does not apply.

The first three `prerelease` install steps after the merge:

| Run | Job | Install step |
| --- | --- | --- |
| 52837570202 | 163593124711 | 20 s, on 2026-12-30 |
| 53029346555, attempt 2 | 164217897274 | 20 s, on 2026-12-31 |
| 53045320918 | 164268291119 | 25 s, on 2026-12-31 |

The `prerelease` jobs of runs 52829997559 and 52868230517 were cancelled before
they got a runner, so neither has an install step.

These logs came from the slower jobs of the period, so they are more likely to
overstate the time than to understate it. No macOS runner is held for longer
in any way that could be measured, and the cargo cache stays warm.

### When a download server fails

- **mise's own downloads** (the tools): mise retries three times by default,
  waiting about 0.2, 1 and 4 seconds. It does so for server errors, rate limits
  and network failures, but not for "not found". uv and rustup retry in their
  own ways.
- **The download of mise itself**: the action calls `curl` once, with no retry.
- **The step and the job**: no retry exists.
- **If the install still fails**, the job stops at its third step. It has
  committed, tagged, signed and published nothing. After a failed `prerelease`,
  the next push to `main` makes a new one. The failed run itself cannot go on
  to a `release` unless a maintainer re-runs its failed job. After a failed
  `release`, the prerelease from the same run is already out, and a maintainer
  re-runs the failed job.
- **How often**: none of the 3,962 install steps that ended in 300 CI runs failed. Most
  of them restored a cache, so this shows that failures are rare, not that
  they cannot happen.

So this item adds no retry. A failed install is safe, rare and cheap to repeat,
and a retry around the step would be more to maintain. If it fails twice in a
month, that is a reason to look again.

### README text

A new section in `tasks/README.md`, after "Compiling cargo calls":

> ### The release jobs' caches
>
> `prerelease` and `release` install their mise tools fresh on every run
> (`cache: false` on their `jdx/mise-action` step). `mise.lock` checks what
> mise downloads, not what a cache restores, and test jobs that run
> third-party packages can write to the caches of `main`.
>
> `mise.lock` holds a checksum for 13 of the 15 tools. `rust` and `cosign` have
> only a pinned version. rustup checks its downloads against Rust's own release
> list, and the release jobs never run `cosign`.
>
> Every `jdx/mise-action` step checks mise itself against a pinned checksum for
> its platform. If `sha256` is empty, the action checks nothing. When you
> upgrade mise, take the four new checksums from the release's
> `SHASUMS256.txt`: the lines for the program itself, not for the archives. Put
> them in the workflows and in the table in `test_workflows.py`. When
> you upgrade `minisign`, see that `mise.lock` has a checksum on all four
> platforms.
>
> Both jobs still restore a cargo cache, `v0-rust-…-prerelease-…` and
> `v0-rust-…-release-…`. No other job uses those names, but a name is not a
> barrier: any `main` job that may write to the cache could save an entry under
> them. The cargo cache is restored after the tools and could change them too.
> So fresh tools protect against a changed tools cache, and not against a
> changed cargo cache.
>
> `test_workflows.py` fails if a release job gets a tools cache, uses an action
> the test does not list, or shares its cargo cache names. Before you add an
> action to the list, check that it restores no cache. Count any new job that
> builds or signs what we ship as a release job. When the version of
> `mise-action` or `rust-cache` changes, check again what it restores.
>
> If a download fails, mise retries it three times; the download of mise itself
> is tried once. If the install still fails, nothing has been signed or
> published. The next push to `main` makes a new prerelease. For a stable
> release, re-run the failed job.
>
> To empty the cargo cache, a maintainer deletes the two jobs' `v0-rust-…`
> entries on `main` by hand. The next build is then cold.

### Where things are

- The two install steps: the `jdx/mise-action` steps of `prerelease` and
  `release` in `.github/workflows/main.yml`.
- `RELEASE_PATH_JOBS` in `tasks/shared/cargo_cache_guard.py` names the two
  jobs. `tests/unit/tasks/workflow_model.py` has the helpers that find a job's
  steps.
- `rust_cache_rules.py` beside it already requires that each `key` or
  `shared-key` in `main.yml` comes from the job's own `cache-pins` output.
- `minisign` is run by `sign_file` in `tasks/signing.py`. `cosign` is run only
  by `vendor:verify-upstream-inputs`, in `assemble-runtime`.
- No existing test was found that expects `cache: true` in the release jobs.
  This was read, not run.
- The gate job of the CI experiments already sets `cache: false` and a `sha256`
  for mise, in `tasks/ci_experiment/gate_job.py`. Its value is the one for Linux
  on x64.
- `minisign` and `cosign` are pinned in `mise.toml`. The comment above
  `minisign` names the `ubi` source and must change with it.

## Drafting Notes

- This item first gave the release jobs a tools cache name of their own. It was
  reworked when the user decided on 2026-12-30 to install the tools fresh. The
  file keeps its first name.
- PP-1116 and PP-1119 are named in the text but not linked in the frontmatter,
  because their files are not on `main` yet.
- No parent is set. PP-1014, the CI epic, is about speed and reliability.
- The list of allowed actions in row c is this draft's choice. It is stricter
  than a list of known caching actions, but it also catches one that nobody has
  thought of.
- The checksum work first covered the `sha256` input of the two release jobs
  only. The user's decision covers every CI platform, so it now covers every
  job that installs mise.
- The 60-second limit in the last criterion is this draft's choice: about twice
  the median, and well above the longest time seen.

## References

- Related: PP-1127, the second half of the decision
- Related: PP-1116, open question 1, where the risk was first written down
- Related: PP-1119, which narrows five jobs' tokens
- Related: PP-1039, which built the cargo cache guard; PP-1015, PP-1017,
  PP-1016, PP-1026 and PP-1028
- `test-e2e` macOS jobs without a tools cache: in runs 52280097079,
  52631415021, 52635570749 and 52741261602
- GitHub, dependency caching:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching>
- mise, lockfile and restored caches:
  <https://mise.jdx.dev/dev-tools/mise-lock.html>
- mise, the removal of the `ubi` source:
  <https://mise.jdx.dev/dev-tools/backends/ubi.html>
