---
type: "work-item"
id: "PP-1126"
external_id: "PP-1126"
aliases: ["draft-kqf9yp"]
title: "Give the release jobs their own cache names"
date: "2026-12-30T12:32:45+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1039", "work-item:PP-1017", "work-item:PP-1026", "work-item:PP-1016", "work-item:PP-1028"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T12:32:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1126: Give the release jobs their own cache names

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`prerelease` and `release` build and sign what we ship. Both restore their
tools from a GitHub Actions cache entry that `test-e2e` on macOS usually
saves. This task gives the two release jobs a mise cache name of their own,
and adds a set of test rules, most of the work, that keeps every other job off
that name and off the cargo cache names the release jobs already have.

This separates the caches by name only. It is not a barrier against a harmful
package that deliberately writes to the cache. `tasks/README.md` must say so.

## Context

On 2026-12-30 (UTC) the maintainer, Toby Clemson ("the user" below), decided
that the release jobs use caches of their own, apart from the jobs that run
outside packages. An "outside package" is third-party code from a registry,
such as an npm, PyPI or crates.io package. In this item, "the jobs that run
outside packages" means the test, check and docs jobs, not `prerelease` and
`release`. The user chose separate names so that builds stay fast,
knowing that a package that learns the new name can possibly still reach it.
The user rejected two alternatives: no cache in the release jobs, and leaving
the matter in PP-1116, which is deferred.

**The risk.** Every job of a `main` run shares one cache scope. Test and check
jobs run outside packages in that scope, and `prerelease` waits for most of
them before it restores its caches. A harmful package could possibly put its
own content where a release job restores from, and the release job could then
run it or sign it. Nobody has tried this here, and there is no sign that it
has happened.

**What the release jobs restore today**, read from the workflow and from 12
successful `prerelease` logs of 25 to 30 December 2026:

| Cache | Name | Shared with another job? |
| --- | --- | --- |
| mise tools | `mise-v1-macos-arm64-…`, the action's default | Yes: `test-e2e` on macOS. In all 12 logs the entry already existed. |
| cargo build | `v0-rust-…-prerelease-Darwin-arm64-…` or `…-release-…` | No. `rust-cache` puts the job's id in the name, so each release job has its own already. |

So only the mise name has to change.

**Who can write to and delete from the scope.** GitHub gives a run started by
a push the cache mode `write` unless the workflow says otherwise, and nothing
here does. In that mode a job can save an entry under any unused name.
Deleting an entry needs `actions: write`. Eight jobs that run outside
packages declare it: `test-unit`, `test-integration`, `test-e2e`,
`test-visual-regression`, `check-visualiser-server`, `check-cli`,
`check-architecture` and `check-attribution`. Five more hold it through the
repository's default token until PP-1119 merges.

### What a separate name stops, and what it does not

It stops:

- a release job restoring tools that a test job saved in its normal course
- a later workflow change quietly making another job share a release name,
  because the test fails

It does not stop:

- a package in any `main` job with write access to the cache from possibly
  saving an entry under a release name; the names are in a public repository
- a package in a job with `actions: write` from deleting a release entry
- a release job from trusting what it restores: GitHub does not sign or
  verify cache contents
- the outside packages the release jobs run themselves, such as the crates we
  ship

The first list is small. `mise-action` saves its entry in the install step,
before the job's own tests and checks run, so the entry `test-e2e` saves in
its normal course is not known to carry anything harmful. The gain is a clear
boundary that a test holds and that stronger measures can build on.

## Requirements

1. In `.github/workflows/main.yml`, `prerelease` and `release` set
   `cache_key_prefix: mise-release-v1` on their `jdx/mise-action` step. They
   share it, so `release` can restore what `prerelease` saved.
2. Their cargo cache names stay as they are. They are separate already, and
   renaming them would cost one cold build for no protection.
3. A unit test, beside the other workflow tests in
   `tests/unit/tasks/test_workflows.py`, reads every file in
   `.github/workflows`. For each breakage below it fails, naming the
   workflow file, the job, and the setting at fault or, in rows a and m, the
   missing job or step or the reused id.

   The "release jobs" are `prerelease` and `release` in `main.yml`. Two names
   overlap when they are equal or one is the start of the other. A name that
   holds an expression is compared by the text before its first expression.

   | | Breakage |
   | --- | --- |
   | a | A release job, or its `jdx/mise-action` step, is missing |
   | b | A release job's mise step has no `cache_key_prefix`, or another one |
   | c | A release job's mise step sets `cache_key`, which would replace the whole name |
   | d | Another job's `cache_key_prefix` overlaps `mise-release-v1` |
   | e | Another job's mise `cache_key` overlaps `mise-release-v1` |
   | f | Any `rust-cache` step sets `prefix-key`, unless it starts with `ci-experiment-` |
   | g | Any `rust-cache` step sets `add-job-id-key` |
   | h | A release job's `rust-cache` step sets `shared-key` |
   | i | Another job's `shared-key` contains a release job's id, or any expression but the job's own `steps.cache-pins.outputs.key` |
   | j | The `key` of an `actions/cache` step, or of its `restore` or `save` form, overlaps `mise-release-v1` or `v0-rust-` |
   | k | A line of such a step's `restore-keys` overlaps either |
   | l | A mise `cache_key_prefix` or `cache_key`, or an `actions/cache` `key` or `restore-keys` line, starts with an expression |
   | m | A workflow file other than `main.yml` has a job whose id is `prerelease` or `release` |

   The `cache-pins` output in row i is safe because it holds a hash of
   `cli/Cargo.toml` and tool versions, and no job id.

   For example, `mise-${{ … }}` fails, and `mise-test-unit-${{ … }}-v1`
   passes.
4. `tasks/README.md` says which names the release jobs use, what the
   separation stops and does not stop (as above), and how to start each cache
   again with empty entries:
   - mise: raise `v1` in the prefix in both jobs, and in the test's expected
     name, in one change
   - cargo: a maintainer deletes the two jobs' `v0-rust-…` entries on `main`
     by hand; the next build is then cold

   It also says that the names are no barrier against a package that
   deliberately writes to the cache, and gives three rules for later changes:
   count a new job that builds what we ship as a release job; extend the test
   to any new cache mechanism; recheck how names are built and restored when
   the version of `mise-action` or `rust-cache` changes.

Out of scope:

- Removing the cache from the release jobs, which the user rejected.
- PP-1116's automatic merging, the `approve-release` job, and the repository's
  default token permission, which only the user changes.
- The stronger measures under Open Questions. Each that the user chooses becomes
  an item of its own.
- The size of the repository's caches, which is PP-1017's.

## Acceptance Criteria

- [ ] Given `main.yml`, when its `jdx/mise-action` steps are read, then the
      two in `prerelease` and `release` have
      `cache_key_prefix: mise-release-v1` and no other step has it.
- [ ] Given the repository's workflow files, when the separation test runs,
      then it passes.
- [ ] Given a copy of the workflow files with one breakage from the table in
      requirement 3, when the separation test runs over it, then it fails and
      names what requirement 3 asks for. There is one case for each
      alternative a row states, for each release job where the row is about
      them, and for an equal, a longer and a shorter name in rows d, e, j and
      k. One case puts breakage d in a second workflow file beside an intact
      `main.yml`.
- [ ] Given a job whose names have an expression after a start that overlaps
      nothing, a `prefix-key` that starts with `ci-experiment-`, or another
      job's `shared-key` whose only expression is the one row i allows, when
      the separation test runs, then it passes.
- [ ] Given the change's diff, when `.github/workflows` is read, then the only
      differences are the two added `cache_key_prefix` lines.
- [ ] Given `tasks/README.md`, when a maintainer reads its section on the
      release caches, then it gives the release names, each point of both lists
      under "What a separate name stops, and what it does not", and everything
      else requirement 4 lists.
- [ ] Given the change, when `mise run` runs locally, then it exits 0.
- [ ] Given the first `prerelease` on `main` after the merge that reaches its
      install step, when its log is read, then the step reports that no entry
      was found for a key starting `mise-release-v1-macos-arm64-` and saves
      one under it, and the cargo step's key still contains
      `-prerelease-Darwin-arm64-`.
- [ ] Given the next `prerelease` that seeks the full mise key saved above,
      when its log is read, then it restored that key.

The item is done when all nine are met. The last two can be shown only by
prereleases on `main` after the merge, which its pushes start without anyone's
help. They are read from the logs, and the run ids and keys are recorded in
this item. Nobody runs, re-runs, dispatches or approves a workflow or a release
for this proof. `release` uses the same prefix, and its log is read when the
user next approves a release for other reasons; that does not hold this item
open.

If the first run was cancelled during the step, an entry under the new name in
the repository's cache list proves the save instead. If the log shows that the
cache refused the save, the next run that seeks the key is read; a second
refusal is a failure to investigate. A miss in the last criterion counts as
removal by GitHub only if the cache list, read at the time, lacks the key. The
run that missed then saves the entry again, and the run after it must restore
it. A second miss, or a miss while the list holds the key, is a failure to
investigate.

## Open Questions

None blocks this item, but question 2 is best answered before work starts: a
"yes" would leave no mise entry in the release jobs to name, and so replace
requirement 1 and the mise rules in the test. The cargo rules would stay.
Three further measures would add protection that names alone cannot. Each is
the user's choice, and would be its own item. If question 2 is unanswered when
work starts, the work goes ahead as written. A "yes" before the start amends
this item; a later one becomes a new item.

1. **Should the jobs that run outside packages lose write access to the
   cache?** Since September 2026 a job can declare `cache-mode: read`, and
   GitHub enforces it with the job's cache token. This is the only measure
   found that stops such a job from saving under a release name.
   - Cost: those jobs could no longer save their own caches on `main`. Unless
     something else saves for them, their builds run cold after every change of
     lock file or tools, on pull requests too. A separate job that runs no
     outside package and saves only under their own names would avoid that; it
     has not been designed or measured. `actionlint` 1.7.12, our pin, rejects
     the key, so the lint task needs a second exception like the one in
     `tasks/lint/workflows.py` for the `queue` key.
   - Recommendation: yes, as a follow-up that starts with the design of that
     saving job. It protects the release jobs only when it covers every job on
     `main` that runs outside packages.
2. **Should the release jobs install their tools afresh, keeping only the
   cargo cache?** The checksums in `mise.lock` are for downloaded archives, so
   they cover a fresh install but not restored tools.
   - Cost: small, by a first look. Two `test-e2e` macOS jobs without an entry
     took 13 and 15 seconds to install all 15 tools (the rest of the step is
     set-up and, in the one log timed, 21 seconds of saving), and `prerelease`
     spends about 9 seconds installing Rust even when it restores the rest.
     Each run would then depend on the download servers.
   - Recommendation: worth considering, because it closes the tools half for
     almost no time. It is part of the option the user rejected as slower by
     an unmeasured amount, so it needs the user's word. The cargo half stays
     cached and exposed.
3. **Should the eight jobs lose `actions: write`?** Entries cannot be
   overwritten, so without deletion a package could not replace an existing
   one. It could still save under a new name first, such as after a lock file
   change.
   - Cost: the cargo cache guard uses the permission to delete a stale entry
     on `main`, and a workflow test requires it. Without it, a stale entry
     keeps failing `main` until someone deletes it by hand, or a separate job
     that runs no outside package does the deleting.
   - Recommendation: take it together with question 1, not alone.

## Dependencies

- Blocked by: none. PP-1119 (pull request #390) changes the same two files,
  `main.yml` and `test_workflows.py`; whichever merges second resolves a small
  conflict.
- Blocks: none
- Not a blocker, but the user's answer to open question 2 should be sought
  before the start, because a "yes" replaces requirement 1.
- The proof after the merge needs a writable Actions cache, which depends on
  the organisation's budget, and an entry that GitHub does not remove first.
  PP-1017 is to bring storage back under the limit. This holds back neither the
  start nor the merge.
- PP-1116 (not on `main` yet) can count only the naming part of its open
  question 1 as answered. The rest is under Open Questions here.
- PP-1028 plans to key the mise cache on tool pins and to add caches. It must
  keep the release prefix, and its new caches must pass the test.
- PP-1017 plans to share cargo keys where builds coincide. It may do so only
  among jobs other than the release jobs, and only as rows f to i allow.
- PP-1015's experiment harness needs no change. It already rewrites an
  explicit `cache_key_prefix`, and the names it saves under start with
  `ci-experiment-`, which row f allows.
- PP-1026 may split `prerelease` into several jobs. The test must then count
  each new job that builds what we ship as a release job.
- The names hold for the versions of `mise-action` and `rust-cache` that are
  pinned now. A change of either version must recheck how it builds and
  restores names.
- PP-1016 may share compiled output between jobs; the test limits which
  `shared-key` it can use. If it adds another mechanism, such as sccache, it
  must keep the release jobs off the shared store or extend the test.

## Assumptions

- The user's aim is met for cargo by the names `rust-cache` already makes. If
  the user wants fresh cargo entries as well, that adds one cold build (see
  Technical Notes).
- The two release jobs may share one mise entry, because both build and sign
  what we ship.

## Technical Notes

**First run.** Every new mise key now costs the release job one install without
a cache; until now `test-e2e` usually paid it. The install step took 34 and 53
seconds in the two `test-e2e` macOS jobs without an entry, with set-up and
saving included, against 22 to 37 seconds in `prerelease` with one. So the
first run is about half a minute slower at most, and so is the first after each
change of tools. The cargo cache keeps its name and stays warm.

Renaming the cargo cache would cost far more. "Prepare prerelease" took 40 and
49 minutes in the two runs that found no cargo entry, against a median of
about 18 minutes in the runs with a full match, all on 3-CPU runners.

**Space.** The mise entry is about 230 MB. `main` held seven macOS ones on 30
December, so the new name adds about 1.6 GB at that rate. GitHub's default
limit is 10 GB, but this repository's is set to 250 GB. It used 268.8 GB on
30 December, over the limit, where GitHub removes the least recently used
entries. The addition is under 1% of the limit.

**PP-1014's tools.** PP-1014 is the CI speed epic. Its coverage check compares
later runs with a recorded inventory of tests (`meta/measurements/`), and its
timing tool (`tasks/shared/ci_timing/`) times each run. No job, step or
existing test is renamed or removed, so the inventory sees no loss. The timing
tool reads `rust-cache` keys, which do not change, and no mise key. The only
visible effect is the slower install step above.

**Why each stronger measure is in or out:**

| Measure | Effect | Cost | Here? |
| --- | --- | --- | --- |
| Test that holds the names apart | Stops sharing by mistake | The 13 rows of the test | Yes |
| Only release jobs save release entries | By configuration only; GitHub does not enforce it by name | None | Yes, through the test |
| `cache-mode: read` for jobs that run outside packages | Stops saves under any name | Slower test jobs, or a new saving job | Question 1 |
| Fresh tools in release jobs | Tools checked against `mise.lock` | About nothing in time; needs a measurement | Question 2 |
| Drop `actions: write` | Stops deletion | Stale entries deleted by hand, or a new job | Question 3 |
| Check restored tools against pinned checksums | Would detect changed tools | `mise.lock` has none for unpacked files; a list per tool and platform would have to be kept | No |
| Check restored cargo output | None possible short of building again | A cold build | No |

**Where things are.** `RELEASE_PATH_JOBS` in
`tasks/shared/cargo_cache_guard.py` already names the two release jobs. The
default prefix `mise-v1` is modelled in `tasks/ci_experiment/cache_actions.py`.
`mise-action` restores by the full key alone. `rust-cache` also tries one
shorter key, which still contains the job's id. So neither falls back to
another job's entry.

## Drafting Notes

- The task that asked for this item, given after the user's decision, named
  both the mise and the cargo caches. The cargo names turned out to be separate
  already, so this item keeps them and guards them.
- PP-1116 and PP-1119 are named in the text but not linked in the frontmatter,
  because their files are not on `main` yet.
- `mise-release-v1` is this draft's choice of name.
- No parent is set. PP-1014, the CI epic, is about speed and reliability, and
  PP-1119 left its parent empty for the same reason.
- The three open questions are not part of this item, because the user chose
  separate names so that builds stay fast.
- Timings come from few runs and are rough. They size the cost and are not a
  baseline.

## References

- Related: PP-1116, open question 1, where the risk was first written down
- Related: PP-1119, which narrows five jobs' tokens
- Related: PP-1039, which built the cargo cache guard; PP-1017, PP-1016,
  PP-1026 and PP-1028
- Runs without a cargo entry: 51679214501 and 52227536253
- `test-e2e` macOS jobs without a mise entry: in runs 51356904161 and
  52631415021
- GitHub, dependency caching:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching>
- GitHub, `cache-mode`:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>
- GitHub, permissions for the cache endpoints:
  <https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps>
