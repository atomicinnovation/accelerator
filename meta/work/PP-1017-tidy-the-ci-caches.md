---
type: "work-item"
id: "PP-1017"
external_id: "PP-1017"
aliases: ["draft-24edks"]
title: "Tidy the CI caches"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "ready"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1039", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1016", "work-item:PP-1028", "work-item:PP-1126", "work-item:PP-1127"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching"]
last_updated: "2027-01-02T13:07:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1017: Tidy the CI caches

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The repository's GitHub Actions caches fill their limit of 250 GiB, and GitHub
removes entries after about 3.5 days instead of 7. Most of that space is
waste: 70% belongs to pull requests, and three quarters of the pull requests'
share was never restored. This task saves the tools and cargo caches only on `main`, gives the
tools cache a key that changes only when a tool changes, and lets the seven
Linux jobs that use Rust share one copy of their tools, as the two long macOS
jobs do. That should bring storage down to about
30 to 45 GB and the bill from about $17 to about $2 a month.

It makes almost no job faster today. Its value is the money, and the room that
PP-1015's saving experiments and PP-1016 need.

## Context

Child of PP-1014, group "Stage 1: tuning what exists", reference [11] in the
research's ranked list. See the epic for the cache plan and the guardrails.

Terms: the **tools cache** is what `jdx/mise-action` saves (key `mise-…`). The
**cargo cache** is what `Swatinem/rust-cache` saves (key `v0-rust-…`). An entry
is **never restored** when its last use is its creation. A **qualifying run**,
the **decision rule** and the **experiment ledger** are defined in the epic,
under "Goals and targets" and "Measurement approach".

Sizes: 1 GB is 10^9 bytes and 1 GiB is 2^30 bytes, which is 7% more. GitHub's
limit of "250 GB" is 250 GiB, or 268.4 GB: the usage that it reports stops just
below that.

### What is stored

Read on 2 January 2027 at about 12:50 UTC.

| | Entries | Size |
| --- | --- | --- |
| All, as listed | 714 | 270.7 GB |
| All, as GitHub's usage figure reports | 702 | 268.4 GB |
| Limit of the repository | - | 268.4 GB (250 GiB) |
| On `main` | 300 | 80.6 GB |
| On 36 pull requests | 414 | 190.1 GB |
| - of these, on 29 closed pull requests | 230 | 102.8 GB |
| - of these, never restored | 296 | 141.2 GB |

| Kind | Entries | Size | On pull requests |
| --- | --- | --- | --- |
| Tools cache | 431 | 184.0 GB | 127.5 GB |
| Cargo cache | 146 | 75.6 GB | 61.7 GB |
| CodeQL, saved by GitHub | 125 | 9.3 GB | none |
| Design automation trees | 12 | 1.8 GB | 0.9 GB |

- **Saved twice.** 136 entries of pull requests, 61.0 GB, have the same key as
  an entry on `main`. Another pull request cannot restore them.
- **What is removed.** GitHub removes the entry that was used longest ago. The
  oldest last use is 85 hours back, so nothing reaches the 7 days that GitHub
  allows. One old set of tools caches on `main` has lost 15 of its 16 entries.
- **Warm entries on `main` are safe today.** In the last 4 complete `main`
  runs, all 12 cargo caches matched in full each time. The draft of this item
  said that they were being evicted. That is no longer so, because each run
  uses them again.

### Why the tools cache is so large

- **The key covers all of `mise.toml`.** That file also declares every task.
  From 20 December to 2 January, 30 commits on `main` changed `mise.toml` or
  `mise.lock`. A tool changed in one of them, and a setting in one more. Each
  change of the file makes every job install its tools again and save a new
  set: 16 entries, 6.2 GB. `main` holds 9 full sets, 55.6 GB.
- **Seven jobs save the same thing.** `test-unit`, `test-integration`,
  `check-visualiser-server`, `check-cli`, `check-supply-chain`,
  `check-architecture` and `check-attribution` each save 513 MB on Linux, with
  sizes within 0.03% of each other. They install the same tools with the same
  settings.
- **The gain is small.** With a match, the step "Install dependencies" takes
  about 15 seconds on Linux. Without one it takes about 25, and about 20 to 25
  more than usual on macOS.

## Requirements

1. **Save only on `main`.** In `main.yml`, the tools cache and the cargo cache
   are saved only when the run is on `main`. A pull request still restores
   them. The design automation trees may stay as they are: they are small and
   keyed on their pins.
2. **Key the tools cache on the tools.** The key changes when a tool, its
   version, `mise.lock` or anything in `mise.toml` outside its tasks changes.
   It does not change when only a task changes.
3. **One tools cache for the seven Linux Rust jobs** listed above. They share
   one key prefix. `test-e2e` and `test-visual-regression` stay apart, because
   they keep Rust outside the cached folder. The macOS unit and integration
   jobs share one prefix in the same way.
4. **Decide on the separate `cli -> target/release-guard` line** in the step for
   `test-integration`'s cargo cache, which seems to be redundant. Compare the
   number of third-party crates that the job compiles on a full match with the
   line (today) and without it. Drop the line if the number without it is not
   higher. Otherwise keep it. Record both numbers and their runs. This part may
   not hold up the others.
5. **Keep the release jobs as they are.** `prerelease` and `release` restore
   no tools cache (PP-1126), and keep the names of their own cargo caches.
6. **Keep saving experiments working.** PP-1015's harness turns the steps of
   `main.yml` into steps for an experiment branch. When an experiment asks to
   save, the harness must replace a condition "only on `main`" with a save
   under the `ci-experiment-` prefix. Today it would leave the condition in
   place, and the branch would save nothing. When an experiment does not ask,
   the step must only restore.

Requirements 1, 2 and 3 are separate commits in one pull request, so that each
can be taken back alone. That pull request is "the change" below.

No cache entry needs to be deleted by hand. After the change, GitHub removes
the old entries of pull requests when they are 7 days unused.

Out of scope:

- New caches for Playwright, npm and uv, which is PP-1028.
- Which `main` jobs may save at all, a security question that PP-1127 studies.
- The caches that CodeQL saves, which no file here controls.
- The size limit and the budget, which only the user changes.

## Acceptance Criteria

Checked by tests:

- [ ] A workflow test fails if a tools cache or cargo cache step in `main.yml`
      saves on a ref other than `main`.
- [ ] A test shows that the tools cache key stays the same when only a task in
      `mise.toml` changes, and that it changes for a changed tool version, a
      changed `mise.lock` and a changed value in `[settings]` or `[env]`.
- [ ] A workflow test fails if one of the seven Linux Rust jobs, or the macOS
      unit or integration job, uses a tools cache prefix other than its shared
      one, or if a job that keeps Rust outside the cached folder uses a shared
      one.
- [ ] The existing workflow tests still fail if `prerelease` or `release`
      restores a tools cache or shares its cargo cache name.
- [ ] The harness's tests start from a step that saves only on `main`, for
      both cache actions. They show a save under `ci-experiment-` when the
      experiment asks for one, and a restore only when it does not.

Checked after the merge. The **window** is the 8 days that start when the first
`main` run with the change has ended, because that run fills the new keys:

- [ ] `gh api repos/{owner}/{repo}/actions/caches`, read on days 4 and 8,
      lists no tools or cargo entry with a `refs/pull/` ref that was created by
      a run with the change. Runs are matched by pull request and time. A run
      has the change when the merge commit that it checked out contains it.
- [ ] On day 8, the sizes in that list add up to at most 60 GB. Entries under
      `ci-experiment-` are left out.
- [ ] In the first 8 qualifying pull-request runs and the first 8 qualifying
      `main` runs of the window, every job that restores a tools cache reports
      a match. The only exception is a run whose `mise.toml`, outside its
      tasks, or `mise.lock` differs from the last `main` run that saved. If the
      window has fewer than 8 of a kind, it goes on for this check and the next
      until there are 8.
- [ ] In the same runs, no job regresses against the 8 qualifying runs of each
      kind before the merge. The rule is the epic's exception for PP-1017:
      runs on machines with the same processor count are pooled, and the floor
      of 2 seconds does not apply.

Recorded in the experiment ledger:

- [ ] The storage before and after, and a note that the pooled rule was used.
- [ ] The two crate counts of requirement 4, their run IDs and the decision.
- [ ] What a pull request loses, from one test pull request that is never
      merged. It is pushed twice with a changed Rust dependency, and twice
      with a changed tool version. The entry gives, for the second push of
      each pair, the install time and the third-party crates compiled in each
      job, beside the same figures of an ordinary run.

## Open Questions

- None.

## Dependencies

- Blocked by: none any more. PP-1039, PP-1020, PP-1027 and PP-1015 are done.
- Needs a cache that can be written. If the organisation's Actions budget runs
  out, GitHub makes the cache read-only, and only the user can raise it.
- Blocks: none formally. PP-1015's harness refuses an experiment that saves
  until usage plus 20 GB fits in the limit, so the saving experiments of
  PP-1016 and PP-1028 wait for this item in practice. Changes of theirs that
  add a cache merge after this item's window of 8 days.
- PP-1028 also names the key of the tools cache in its summary, as does the
  epic. This item takes that part over, because the storage target needs it.
  PP-1028 keeps the new caches. It also plans to route `RUSTUP_HOME` in
  `test-e2e` and `test-visual-regression`, and may then let them share the
  tools cache and change the test that forbids it.
- PP-1127 may later limit which `main` jobs save. After this item, `main` is
  the only writer of both the tools and the cargo caches. So a PP-1127 design
  in which no `main` job saves would leave pull requests without a cache too.
  PP-1127 must count that cost. This item goes first and changes nothing in
  who may save on `main`.
- PP-1063 (done) gives this item its own rule for regressions, because its
  calibration could have needed the warm caches. It no longer waits for this
  item.
- PP-1126 (done) still binds: the release jobs install their tools fresh, and
  no other job shares their cargo cache names.
- PP-1039 (done) still binds: a cargo cache key starts with the manifest hash.
- PP-1015's live check of a saving experiment belongs to whichever of PP-1017,
  PP-1016 and PP-1028 first runs one. This item runs none, so it passes on.
- External: GitHub's removal rules and its price.

## Assumptions

- **Storage after the change**, from today's sizes: cargo caches 14 GB (two
  sets), tools caches up to 6 GB (two smaller sets), CodeQL 10 to 20 GB when
  its entries live the full 7 days, design automation trees 1 to 2 GB. That
  is about 30 to 45 GB. The limit of 60 GB (6 x 10^10 bytes) in the criteria
  leaves room.
- **Cost**: GitHub charges $0.07 a month for each GB above 10. At the limit of
  250 that is about $17 a month, and at 30 to 45 GB about $1.50 to $2.50.
  GitHub bills by use, so the saving is an estimate.
- **What pull requests lose.** A pull request that changes a tool installs it
  on each push: about 10 seconds more per Linux job and 20 to 25 per macOS
  job. One that changes a Rust dependency starts each push from `main`'s
  partial match and compiles the changed crates again. Nobody has measured
  that yet. One of the last 9 pull-request runs was of this kind.
- This item claims no time saving, so the epic's test that a candidate must be
  faster does not apply. Only its regression test does.

## Technical Notes

**Size**: M — one workflow file, a small key helper, and the tests and harness
rules that pin both.

- `Swatinem/rust-cache` has `save-if`, and `jdx/mise-action` has `cache_save`
  and `cache_key`. GitHub's `cache-mode` key is an alternative for whole jobs;
  the pinned actionlint does not know it (see PP-1127).
- `mise-action` saves straight after the install, in the same step. So what a
  job installs later, such as the nightly toolchain in `check-architecture`,
  is not in the shared entry.
- The separate prefixes came from a race between parallel cargo calls that
  installed the toolchain. Routing `RUSTUP_HOME` into the cached folder solved
  it, and all seven jobs do that.
- `tasks/ci_experiment/cache_actions.py:42-65` decides what counts as a save.
  `tests/unit/tasks/ci_experiment/test_generator.py` (lines 265, 278 and 1073)
  pins the inputs of both actions, and
  `tests/unit/tasks/test_mac_vm_workflow.py:381-398` compares the steps of
  `test-unit` with those of the Mac VM job. These tests need an update.
- The cargo cache guard (`tasks/shared/cargo_cache_guard.py:440-454`) deletes
  only entries on `main`, and works unchanged.
- `tests/integration/release_guard/test_release_guard.py` still builds into
  `cli/target/release-guard`, which lies inside the `cli` workspace's own
  `target/`.
- The runner's Python runs before mise is installed, so a key helper must not
  need a newer Python than the images ship. `hashFiles` on a small file of
  pins is another way.

## Drafting Notes

- The draft said that the item also limits what is evicted from `main`. See
  "What is stored": that no longer happens to entries in use.
- The draft expected storage to fall to about $6 a month with the first step
  of the cache plan. That step alone would leave `main` at 80 GB and growing,
  because each change of `mise.toml` adds 6.2 GB. So the key moved into this
  item.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Experiment ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Related: PP-1015, PP-1016, PP-1028, PP-1039, PP-1126, PP-1127
- Cache rules: <https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching>
- Cache prices: <https://docs.github.com/en/billing/concepts/product-billing/github-actions>
