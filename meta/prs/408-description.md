---
type: "pr-description"
id: "408"
title: "[PP-1132] Ship Node 26.15.1 with the design crawl's browser driver"
date: "2026-12-31T17:51:46+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1132"
parent: "work-item:PP-1132"
relates_to: ["work-item:PP-1114"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/408"
pr_number: 408
tags: ["security", "node", "design-tools"]
revision: "fc7bf3fb34b3313c4700ac4b6c6a80ef68eb0740"
repository: "accelerator"
last_updated: "2026-12-31T19:04:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1132] Ship Node 26.15.1 with the design crawl's browser driver

## Summary

**This is the third of four stacked pull requests: #410, #407, this one and #409.** They merge together through the top one, #409, which holds the commits of all four and whose base is `main`. Do not merge this one by itself.

**New minimums for the design skills' browser: macOS 13.5, and the `libatomic` library on Linux.** The user has accepted both. Small container images often lack `libatomic`.

The design skills drive a browser through a Node that we ship. This pull request moves that Node from 22.23.4 to 26.15.1. The old one has 25 published security advisories, listed in issue #392. It also makes the executor say at once why the driver could not start, so that a user without `libatomic` learns what is missing. This is the second of three pull requests; #400 was the first.

**Before and after the merge:**

- **Approve no stable release** until the first prerelease with Node 26 has passed the checks below. An older run that still waits for approval has the old Node.
- **Issue #392 must stay open.** A person ends it by hand after those checks.
- **A clean run of the pin guard proves nothing now.** See "The advisories".

## What a user sees

| System | Before | Now |
|--------|--------|-----|
| macOS 13.5 or later; Linux with glibc 2.28 and `libatomic` | Works | Works |
| Linux without `libatomic` | Works | A `hybrid` crawl prints a notice that names `libatomic`, and reads only the source code. A `runtime` crawl stops with the reason. On Debian and Ubuntu, `apt-get install libatomic1` helps, then Claude Code in a new terminal |
| macOS before 13.5 | The browser needs 13.0 | Node is built for 13.5. If it cannot start, a `hybrid` crawl prints the general notice, then the executor's message, `The daemon ended as it started. Check <log> for details.`, and reads only the source code. A `runtime` crawl stops with that message. The message does not name macOS. Nobody has tried this on a real 13.0 to 13.4 |

A browser daemon that still runs during the update keeps the old Node until it has been idle for 10 minutes. A crawl stops its daemon at its end, so there is seldom one.

The public documentation site changes only with a stable release. Until then, users of a prerelease find the new limits only in the repository's changelog.

## Changes

- **The pins** (`pins.toml`, and the example manifest that must agree): the Node version, its date and the four driver digests. The browser archives do not change.
- **The executor** (`cli/design`, `cli/design-adapters`) notices that the driver has ended, and reads its log at once. Before, a driver without a library gave an internal error in 58 of 60 runs. An end for an unknown reason gives the new error `daemon-ended-at-start`. The bundled Node's client no longer receives the user's `NODE_OPTIONS`, because an option for another Node can stop it.
- **The skill** (`inventory-design`, step 5) now repeats the executor's own message for every failure that has no notice of its own.
- **The notice** for a missing library names `libatomic` as an example.
- **Documentation**: four pages and the changelog state the limits. "Design Convergence" no longer asks for a Node of the user's own. `RELEASING.md` says to assemble from empty folders, because a leftover older Node would be taken without a warning.

`mise.toml`, `mise.lock`, `keys/` and the licence files do not change. Development and CI move to Node 26 in the third pull request.

## The advisories

The guard reports nothing for Node 26.15.1, but today it reports nothing for 22.23.4 either. On 30 December, after the guard had opened issue #392, the owners of Node's advisory feed took their update back ([security-wg #1608](https://github.com/nodejs/security-wg/pull/1608)). The guard's own matcher gives:

| Feed | 22.23.4 | 26.15.1 |
|------|---------|---------|
| Today | 0 | 0 |
| Before it was taken back (`0ddbd80a`) | 25, the same as in issue #392 | 0 |

So Node's announcements are the evidence. Read on 31 December: 26.15.1 of 17 December is the newest 26. The newest announcement is about CVE-2026-143945, a critical flaw in `JSON.parse` that every earlier 26 has and 26.15.1 corrects.

## The digests

Each archive of Node was compared with Node's `SHASUMS256.txt`, and the list with its signature, by key `890C08DB8579162FEE0DF9DB8BEAB4DFCF555EF4` from our keyring:

| Node archive | SHA-256 |
|--------------|---------|
| macOS arm64 | `61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515` |
| macOS x64 | `e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32` |
| Linux arm64 | `445cbe20f8dd106dabd470c81bcb0f7758684dac81dc2b68dffcb8af6de927b5` |
| Linux x64 | `1866b4e5a0116e006cdffd40c32980429760613406df18fa5e8900efd0a662cd` |

The driver archives were assembled twice, from empty folders and new downloads. Both runs gave these digests, and so did an earlier trial for the plan. The four browser archives equal their old pins.

| Driver archive | SHA-256 |
|----------------|---------|
| macOS arm64 | `e30457d5044fb9460919df3e84d5ac41794348c7e6ee79bc4da35b24c8985710` |
| macOS x64 | `1bb46ab471fe034f4e405029a0e4e6d9b75af4b157c87fbe55625b1a99b42157` |
| Linux arm64 | `8e9643e5c2c385536f8fbe8714b9cf5ed76361eef2b6f3b7208356f2b5e20ebc` |
| Linux x64 | `1a368e5bf9892fc26a4805df6109c9b01832e4d0c30db40aef7d3550f05b12b4` |

**These assemblies ran on one Mac**, and so did the reviewer's, which gives the same eight digests. CI is a second machine for Linux x64: it built the same driver on this pull request. For the other three platforms, the build on `main` is the first on another machine. A wrong pin stops the release there and ships nothing.

## Context

- Work item: `meta/work/PP-1132-update-the-vendored-node-to-26-15-1.md`
- Plan, phases 2 and 3, and Decision Log D11 to D20: `meta/plans/2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1.md`
- Review: `meta/reviews/prs/408-review-1.md`
- Validation: `meta/validations/2026-12-30-PP-1132-update-the-vendored-node-to-26-15-1-validation.md`

## Testing

Proved by the author's agent, on a Mac with an arm64 processor:

- [x] The design-automation lane got `digest-mismatch` from the launcher, built both archives itself, and passed 39 of 39 tests, none skipped. Its `ping` test compares the daemon's Node with the pin.
- [x] In `ubuntu:24.04` on arm64, without a network and without `libatomic`, 60 of 60 runs of `accelerator-design executor ping` exit 3 with `runtime-libraries-missing`. The driver's log says `libatomic.so.1: cannot open shared object file`.
- [x] In a Debian image that has `libatomic`, the same command exits 0 with `"node":"v26.15.1"`.
- [x] A simulated macOS loader error gives `daemon-ended-at-start` within the start limit.
- [x] Node's licence in each driver equals the one in Node's archive.
- [x] With the review's findings corrected, `mise run fix`, `mise run check` and the bare `mise run` exit 0.

Proved by this pull request's CI:

- [x] On Linux x64 the lane got `digest-mismatch`, built both archives, both equal to their pins, and passed 39 of 39 tests, none skipped ([run 53011992321](https://github.com/atomicinnovation/accelerator/actions/runs/53011992321), before the review's corrections).

To be proved only on `main` and by the first prerelease:

- [ ] The lane on macOS arm64.
- [ ] `smoke-runtime` on all four platforms. This is the first start of Node 26 on macOS x64.
- [ ] "Prepare prerelease" accepts all eight archives, and the release's manifest names the four new digests.
- [ ] With that prerelease installed and an empty cache, `accelerator cache ensure driver browser` exits 0. In a repository where no daemon runs, `accelerator design executor ping` gives `v26.15.1`, and a `navigate` to a local page works.

To be done by a person on the day of the merge:

- [ ] Read Node's release list and announcements again.

## Notes for Reviewers

- **Where to look first:** `launch` and `await_start` in `cli/design/src/executor/launch.rs`, and `has_ended` and `hand_over` in `cli/design-adapters/src/process.rs`. A child that has ended is never signalled, because its number may belong to another process by then.
- **How to go back:** revert the two commits "Ship Node 26.15.1 with the design crawl's driver" and "State what the design crawl's runtime needs from the system". The rest can stay; the notice then still names `libatomic` as an example. The 25 flaws are back then. If a prerelease fails because of the new driver, revert at once: until then, every later prerelease and stable release is blocked. Do not delete a bad release before the revert has merged. After a stable release, keep the published changelog section and add a new entry. The plan's "If the prerelease fails" has the details.
- **A red macOS lane on `main` need not come from this change.** On 31 December it failed there once with the old Node, because Chromium took longer than 32 seconds to start (run 53002326841).
