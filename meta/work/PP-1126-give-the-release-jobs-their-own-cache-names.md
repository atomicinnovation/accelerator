---
type: "work-item"
id: "PP-1126"
external_id: "PP-1126"
aliases: ["draft-kqf9yp"]
title: "Install the release jobs' tools fresh, without a tools cache"
date: "2026-12-30T12:32:45+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1039", "work-item:PP-1017", "work-item:PP-1026", "work-item:PP-1016", "work-item:PP-1028", "work-item:PP-1127", "work-item:PP-1015"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T13:02:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1126: Install the release jobs' tools fresh, without a tools cache

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`prerelease` and `release` build and sign what we ship. Today both restore
their tools from a GitHub Actions cache entry that a test job usually saves.
This task makes them install their tools fresh on every run, so that no other
job's cache supplies them, and adds a workflow test that keeps it so. The test
also stops another job from sharing their cargo cache names by accident.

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

### Which tools have no checksum in `mise.lock`

`mise.lock` holds a macOS checksum for 12 of the 15 tools. The rest:

| Tool | Do the release jobs run it? | What stands in for a checksum |
| --- | --- | --- |
| `minisign` | **Yes: it signs the release, in the step that holds the signing key** | Nothing: only its version is pinned |
| `rust` | Yes: it compiles what we ship | rustup compares its downloads with Rust's own release list, from the same server. Only the version is pinned here |
| `cosign` | No: installed, never run by these jobs | Nothing: only its version is pinned |
| mise itself (not in `mise.lock`) | Yes | Nothing: only its version is pinned. The action has a `sha256` input, which these jobs do not set |

This differs from what the user was told when deciding, which was that the
checksums would cover every tool these jobs use. A fresh install still removes
the other jobs' cache from the path for all of them. What it does not do is
prove that the download server sent the right `minisign`, `rust` or mise. Open
question 1 asks whether to close that gap here.

### What this item protects, and what it does not

It stops:

- a changed tools cache entry from reaching a release job
- a later workflow change from quietly giving a release job a tools cache
  again, or making another job share its cargo cache names, because the test
  fails

It does not stop:

- a package in any `main` job with write access to the cache from possibly
  saving an entry under a release job's cargo name
- **such a cargo entry from changing the fresh tools too.** The cargo cache is
  restored after the tools are installed, and GitHub warns that "extracted
  caches may modify files that are subsequently executed in a workflow run".
  So the tools are safe from every cache only once the cargo cache is
- a package in one of the eight jobs with `actions: write`, which PP-1127
  lists, from deleting a release job's entry
- a download server from sending a wrong `minisign`, `rust` or mise
- the outside packages the release jobs run themselves, such as the crates we
  ship

## Requirements

1. In `.github/workflows/main.yml`, the `jdx/mise-action` step of `prerelease`
   and of `release` sets `cache: false`. The action then neither restores nor
   saves a tools cache. Nothing else in the workflows changes.
2. Their cargo cache stays, under its present names.
3. A unit test in `tests/unit/tasks/test_workflows.py` reads every file in
   `.github/workflows`. The "release jobs" are `prerelease` and `release` in
   `main.yml`. For each breakage below the test fails and names the workflow
   file, the job, and the setting or action at fault. In row a it names what
   is missing, and in row g the file and the job id.

   | | Breakage |
   | --- | --- |
   | a | A release job is missing, or has no `jdx/mise-action` step |
   | b | A `jdx/mise-action` step in a release job has no `cache` input, or any value but the YAML boolean `false`. A quoted `'false'` fails too |
   | c | A release job uses an action that is not on the test's list. Owner and name must both match. The list holds the six they use now: `actions/create-github-app-token`, `actions/checkout`, `jdx/mise-action`, `Swatinem/rust-cache`, `actions/download-artifact` and `actions/attest-build-provenance` |
   | d | A `rust-cache` step in a release job sets any input but `key` and `workspaces`, or a workspace other than `cli` |
   | e | Another job's `rust-cache` step sets `add-job-id-key`, a `prefix-key` that does not start with `ci-experiment-`, or a `shared-key` that is not exactly `${{ steps.cache-pins.outputs.key }}` |
   | f | The `key` of an `actions/cache` step, or of its `save` form, starts with `v0-rust-` or with an expression, in any job |
   | g | A workflow file other than `main.yml` has a job whose id is `prerelease` or `release` |

   Row c makes whoever adds an action to a release job check first that it
   restores no cache. Rows d to g keep the cargo names apart from other jobs,
   which costs little here and is the only guard on them until PP-1127's
   design is built. Row e allows two things: the CI experiments' names, which
   start with `ci-experiment-`, and the hash that each job already uses as its
   key, which holds no job id.
4. `tasks/README.md` gains the section under Technical Notes, "README text".
   The wording may change; each fact in it must stay.
5. No retry is added. See "When a download server fails" below.

Out of scope:

- The cargo cache's contents, and the other jobs' write access to it:
  PP-1127. Only its names are guarded here.
- Checksums for `minisign` and mise, unless the user chooses option A in open
  question 1. Those for `cosign` and `rust` are out of scope either way.
- Every job but `prerelease` and `release`. That includes `build-docs`, which
  builds the public documentation site with tools from the shared cache, but
  signs nothing and holds no release key.
- The size of the repository's caches, which is PP-1017's.

## Acceptance Criteria

- [ ] Given `main.yml`, when the `jdx/mise-action` steps of `prerelease` and
      `release` are read, then each has `cache: false`.
- [ ] Given the change's diff, when `.github/workflows` is read, then the only
      difference is `cache: true` becoming `cache: false` in those two steps.
- [ ] Given the repository's workflow files, when the test runs, then it
      passes.
- [ ] Given a copy of the workflow files with one breakage from the table in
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
- [ ] Given another job with a `prefix-key` that starts with
      `ci-experiment-`, or the one `shared-key` row e allows, when the test
      runs, then it passes.
- [ ] Given `tasks/README.md`, when a maintainer reads its section on the
      release jobs' caches, then it states every fact in "README text".
- [ ] Given the change, when `mise run` runs locally, then it exits 0.
- [ ] Given the first `prerelease` on `main` after the merge that completes
      its install step, when its log is read, then that step reports 15 tools
      installed and none already installed, no line reports a tools cache
      restored or saved, and the cargo step's key still contains
      `-prerelease-Darwin-arm64-`.
- [ ] Given the first three such runs, when their logs are read, then the run
      ids and the length of each install step are recorded in this item, under
      "Added time". So is any `prerelease` before the third whose install step
      failed, with the cause. If a step failed or took more than 60 seconds,
      the user is told, and the date is recorded beside the run.

The item is done when all nine are met. The last two come only from ordinary
prereleases, which pushes to `main` start without anyone's help. Whoever does
this item reads those logs, records the results and tells the user. Nobody
runs, re-runs, dispatches or approves a workflow or a release for this proof.

`release` has the same setting. When the user next approves a release for other
reasons, its log should show the same facts, with `-release-Darwin-arm64-` in
the cargo key, and its run id is added beside the others. That does not hold
this item open.

## Open Questions

1. **Should this item also pin checksums for `minisign` and mise?** It does not
   block the start. Unanswered, the work goes ahead without it.
   - Option A: add both here. `minisign` moves in `mise.toml` from mise's `ubi`
     source to its `aqua` source. A trial `mise lock` on 30 December recorded a
     SHA-256 checksum for `minisign` 0.12 that way, for macOS on ARM and Linux
     on x64. The other two platforms still need a try. mise gets the action's
     `sha256` input in the two release jobs, as the CI experiments' gate job
     already has. This changes `mise.toml` and `mise.lock` for every job, and
     each mise upgrade must then update one more value.
   - Option B: a separate item, later.
   - Option C: leave it.
   - Recommendation: A. `minisign` runs beside the signing key, so it is the
     tool that most needs a checksum, and the user's reason for this item was
     that checksums would cover the tools. It is best answered before the work
     starts. `cosign` stays out: its trial entry failed a provenance check,
     which would need looking into, and the release jobs do not run it. `rust`
     stays as it is, because mise records only its version.

   If the user chooses A, this item changes as follows before work starts:
   - Requirement 1 and the second criterion also allow a `sha256` input in the
     same two steps.
   - A new criterion: `mise.lock` holds a checksum for `minisign` on macOS on
     ARM, any other listed platform without one is recorded here, and both
     release jobs set the same `sha256` for mise.
   - A new row in the test: a release job's mise step has no `sha256`, or one
     that differs from the other release job's. Each is a case.
   - Ten criteria are then to be met, not nine.
   - The checksum change is a commit of its own.
   - The README text says 13 of the 15 tools, and drops `minisign` and mise
     from the list of those without a checksum.
   - The size stays S, but `mise.toml` and `mise.lock` change for every job.

## Dependencies

- Blocked by: none. Ask the user for the answer to open question 1 before the
  start; without one, go ahead without the checksums.
- PP-1119 (pull request #390, open) changes the same two files, `main.yml` and
  `test_workflows.py`. Whichever merges second resolves a small conflict.
- Blocks: none. PP-1127 can start before this item is done. The item that
  builds its chosen design must look again at this item's README section and at
  rows c to g of the test. One of the designs that PP-1127 compares takes
  the cargo cache away from the release jobs.
- Outside systems: the install now needs the tools' download servers, GitHub
  and nodejs.org, on every release run. It already needed PyPI, npm and Rust's
  server.
- An upgrade to mise 2027.1.0 or later: mise says that version removes the
  `ubi` source, which `minisign` and `cosign` are installed from. Both must move
  off it first, or fresh installs fail. Option A in open question 1 does this
  for `minisign`. No item covers the rest yet.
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

**Size**: S — two changed lines in `main.yml`, one table-driven test in
`tests/unit/tasks/test_workflows.py`, and one README section. The test, with
about 30 cases, is most of the work.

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
> `mise.lock` holds a checksum for 12 of the 15 tools. `rust`, `minisign` and
> `cosign` have only a pinned version, and so has mise itself. rustup checks
> its downloads against Rust's own release list.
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

If the user chooses option A in open question 1, the second paragraph changes
as described there.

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
  for mise, in `tasks/ci_experiment/gate_job.py`.

## Drafting Notes

- This item first gave the release jobs a tools cache name of their own. It was
  reworked after the user's second decision of 2026-12-30. The file keeps its
  first name.
- PP-1116 and PP-1119 are named in the text but not linked in the frontmatter,
  because their files are not on `main` yet.
- No parent is set. PP-1014, the CI epic, is about speed and reliability.
- The list of allowed actions in row c is this draft's choice. It is stricter
  than a list of known caching actions, but it also catches one that nobody has
  thought of.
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
