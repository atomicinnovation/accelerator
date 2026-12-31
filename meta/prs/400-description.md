---
type: "pr-description"
id: "400"
title: "[PP-1132] Let the design-automation lane build a runtime that no release has"
date: "2026-12-30T23:22:15+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1132"
parent: "work-item:PP-1132"
relates_to: ["work-item:PP-1114", "work-item:PP-1133"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/400"
pr_number: 400
tags: ["build-system", "design-automation", "ci", "node", "security"]
revision: "9702ccc38beb0010130c2cbdc64006386870dd12"
repository: "accelerator"
last_updated: "2026-12-31T15:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1132] Let the design-automation lane build a runtime that no release has

## Summary

The integration lane for our browser tools takes Node and Chromium from a published release. So nobody can change a pin: the lane fails until a release has the new archive, and no release comes out while the lane fails. With this change the lane builds the archives itself when no release has them, and uses them only if they equal their pins. This is the first of three pull requests that replace our vendored Node 22.23.4, which has 25 published security flaws; it does not change any pin.

**This pull request merges as part of one stack of seven.** From the bottom up it is #401, #397, #398, #399, #400, #403, #404. They merge together through #404, the top one. #397 and #398 must never merge alone.

## Changes

- **The lane builds what no release has** (`tasks/test/runtime_trees.py`, new). It looks for its runtime in this order: the two `ACCELERATOR_TREE_*` folders, archives that an earlier run built, the launcher, and its own build. It builds only when the launcher answers `digest-mismatch`. Any other answer, a publisher's signature that does not verify, or a digest that differs from the pin fails the lane, with the reason and the server's address where there is one. It never skips.
- **The release's own assembly code does the build** (`tasks/shared/vendor/platform_archives.py`, new). It is taken out of the two `vendor:` tasks, which still handle all four platforms as before. A refused provenance check now quotes `cosign`'s own message, in a release too.
- **The lane's daemons run on the driver's own Node.** Until now they ran on the Node of the test runner, so the lane did not test the Node we ship. The `ping` tests check which `node` was started, and compare its version and that of `playwright-core` with the declared ones. `NODE_OPTIONS` and the job's GitHub token no longer reach these daemons.
- **CI keeps the built archives** (`.github/workflows/main.yml`), in the cache entry that already holds the launcher's trees. Every run compares them with the pins again.
- **Documentation** (`tasks/README.md`): the order above, what a build needs, and how to delete kept archives.

`pins.toml`, `mise.toml`, the launcher and the release jobs do not change.

## Context

- Work item: `meta/work/PP-1132-update-the-vendored-node-to-26-15-1.md`
- Plan and Decision Log (D1 to D10): `meta/plans/2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1.md`, phase 1

## Testing

- [x] With the review's findings fixed, `mise run fix` and `mise run check` exit 0.
- [x] The bare `mise run` exits 0 at the top of the stack, which holds the same code.
- [x] On a Mac, with a script that answers `digest-mismatch` in the launcher's place and nothing kept, the lane built both archives, both equal to today's pins, and passed 39 of 39 tests. The next run used the kept archives, without a call of the launcher, and passed 39 of 39. These runs, and the three below, were made before the review.
- [x] With zeros as the driver's pin, the lane fails, names both digests and keeps nothing.
- [x] With a script that answers `unreachable` and nothing kept, the lane fails with the launcher's text and builds nothing.
- [x] With the test runner on Node 24.21.0, `ping` still gives the driver's 22.23.4.
- [x] **In CI, on Linux and macOS**, the lane built both archives, both equal to their pins, and passed 39 of 39 tests with none skipped. The next push found them in the cache and passed 39 of 39 again. See below.
- [ ] After the merge: the log of the second run on `main` shows a cache hit and "the launcher's trees", because today's pins are published.

### The proof in CI

Earlier pushes of this pull request carried two temporary commits, which are now removed. One put a script that answers `digest-mismatch` in the launcher's place. The other ran the integration job on macOS too, and printed the digests.

| Run | System | Runtime from | Tests | The lane took |
|-----|--------|--------------|-------|---------------|
| [52850997813](https://github.com/atomicinnovation/accelerator/actions/runs/52850997813) | Linux x64 | archives built now | 39 passed, 0 skipped | 164 s |
| the same, attempt 2 | macOS arm64 | archives built now | 39 passed, 0 skipped | 322 s |
| [52859425583](https://github.com/atomicinnovation/accelerator/actions/runs/52859425583) | Linux x64 | archives an earlier run built (cache hit) | 39 passed, 0 skipped | 70 s |
| the same | macOS arm64 | archives an earlier run built (cache hit) | 39 passed, 0 skipped | 138 s |

The macOS job of the first attempt got no machine, so it was run again once. The digests, the same in both runs and equal to `pins.toml`:

| Archive | SHA-256 |
|---------|---------|
| Driver, Linux x64 | `45c9a760f1c50e6de5ec2ea49e18e105023f64e8db6b2af4e2eaeae0ba9762d9` |
| Browser, Linux x64 | `a74c5a0f879b0813578f429d95b02ffc72649f54cd4bb4d35ccde5ec7edd9bef` |
| Driver, macOS arm64 | `545e85fa4d1fda32afef09bbc8612b76fcbeaf31c09d5de61f1792143cb26f4f` |
| Browser, macOS arm64 | `752c22209a252737740a47ddf0cad7d64e631ca338c3f3c3c0a081d87bda34e0` |

## Notes for Reviewers

- **Where to look first:** `available_runtime_trees` and `BuiltArchives` in `tasks/test/runtime_trees.py`. They decide what the lane trusts. The digest check is `assert_matches_pin`, the one the release makes before it signs.
- **A wrong macOS pin shows only on `main`.** Pull requests have no macOS integration job since #395. Such a pin stops the next prerelease but ships nothing. For a change of a pin, run the lane on a Mac before the merge. A cold build takes about 2 minutes on the hosted Linux runner and nearly 5 on the hosted macOS one.
- **A damaged download of a good release also gives `digest-mismatch`.** The lane then builds too. It prints the launcher's text first (D5).
- **Each system and scope starts with an empty cache once**, because the list of cached folders changes.
