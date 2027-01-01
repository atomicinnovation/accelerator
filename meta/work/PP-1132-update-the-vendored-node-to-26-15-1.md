---
type: "work-item"
id: "PP-1132"
external_id: "PP-1132"
aliases: ["draft-y69fvz"]
title: "Update the vendored Node to 26.15.1"
date: "2026-12-30T15:48:50+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-755", "work-item:PP-778", "work-item:PP-1055", "work-item:PP-1080", "work-item:PP-1074"]
tags: ["security", "node", "design-tools", "ci"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1132: Update the vendored Node to 26.15.1

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

The design skills drive a browser through a Node that we ship. That Node is
22.23.4, and it has 25 published security flaws. This task moves it to 26.15.1,
the newest long-term support (LTS) release. It first corrects a test lane that
would stop any change of this Node from being merged or published. Last,
development and CI move to the same Node.

## Context

**What we ship.** The design skills download two archives: the *driver* (Node
and `playwright-core`) and the *browser* (a headless Chromium). `pins.toml`
holds the Node version and a SHA-256 digest of each archive. The launcher has
these digests compiled in and refuses any other archive.

**Why now.** On 30 December 2026 the scheduled "Runtime pin guard" reported 25
advisories for Node 22.23.4, in GitHub issue #392. They are real. Node released
the corrections on 11 November and 9 December 2026. We know of no direct route
into our use for 23 of them. The other two could show a proxy password in an
error text. Only prereleases seem to contain this Node. The work should take
days, not weeks. Pull requests 1 and 2 below must be done before the next
stable release. Pull request 3 need not be.

**The decision.** Toby Clemson, who owns the guard, chose Node 26.15.1 on 30
December 2026:

| Version | Supported until | Result |
|---------|-----------------|--------|
| 26.15.1 | 30 April 2029 | Chosen |
| 24.24.0 | 30 April 2028 | Rejected: not the newest LTS. It also needs macOS 13.5, but not `libatomic` |
| 22.24.0 | 30 April 2027 | Rejected: support ends in four months |
| Stay on 22.23.4 and accept the risk | 30 April 2027 | Rejected: the 25 flaws stay in what we ship |

**The test lane blocks the change.** `test:integration:design-automation`
downloads the driver from the release that has the same version as the source
tree. That release has the old digest. We tested this on 30 December with a
scratch copy of the launcher and prerelease `v1.24.0-pre.154`:

| Digest in `pins.toml` | Result of `accelerator cache ensure driver browser` |
|-----------------------|------------------------------------------------------|
| Today's | Exit 0, both archives ready |
| Changed driver digest, nothing else | Exit 1, `"cause":"digest-mismatch"` |

`test-integration` is a condition for `CI passed` and for `prerelease`. So the
pull request could not become green, and the new driver could never be
published. The lane joined CI on 21 November 2026. The last change of a digest
was on 9 November, so no change has met this problem yet.

**The lane does not test the Node we ship.** Its suites start the browser
daemon with the Node of the test runner, from `mise.toml`. Only the smoke jobs
run the shipped Node, and they run only `node --version`. Without a correction,
the browser tests would pass on Node 22 and show nothing about Node 26.

**Two ways to crawl.** With a browser, the design skills read the running
application (the *browser crawl*). Without one, they read only its source code
(the *code-only crawl*), so screenshots and computed values are missing. In
`hybrid` mode, the default for a source repository, they fall back to the
code-only crawl when the browser cannot start. In `runtime` mode, for a running
application, they stop and give the reason.

## Requirements

**The version.** 26.15.1 is the minimum, not a fixed target. If a newer Node 26
exists on the day of the work and a key in our keyring signed it, use that one,
and read its number wherever this item says 26.15.1. If only a release with
another key is free of known flaws, ask Toby Clemson before anything else.

The work has three pull requests, in this order.

### 1. Correct the test lane, with today's Node

1. When the launcher refuses an archive with the cause `digest-mismatch`, the
   lane builds both archives for its own platform. It uses the same code as the
   release: `vendor:verify-upstream-inputs` and
   `vendor:assemble-tree-artifacts`. The first checks the publishers'
   signatures.
2. The lane uses a built archive only if its digest equals the one in
   `pins.toml`. If not, it fails and names both digests.
3. For any other cause, the lane fails as it does today. It never skips.
4. The lane's daemons run on the `node` in the driver, not on the test
   runner's Node.
5. A CI run that built the archives does not make later runs download or build
   them again. This needs care today: the cache name changes only when
   `pins.toml` changes, and GitHub never overwrites a saved cache. The plan may
   change the name.
6. `tasks/README.md` describes the new behaviour.

### 2. Update the shipped Node

7. `pins.toml` has `node.version` 26.15.1, the date of the change in
   `node.bumped`, and the four new driver digests. The browser digests do not
   change. `cli/launcher/tests/fixtures/manifest.example.json` has the same four
   digests.
8. The work follows steps 2 to 4 of "Refreshing the anchors" in `RELEASING.md`.
   Step 1, new keys, does not apply.
9. The user documentation states what the design skills' browser needs: macOS
   13.5 or later, with macOS 14 or later recommended; on Linux, glibc 2.28 or
   later and the `libatomic` library. `docs-site/src/content/docs/internals.md`
   and `design.md` name no such limits today.
10. The notice for `runtime-libraries-missing`, in
    `cli/design/src/runtime/downgrade.rs`, no longer says that only the
    browser can need the missing library. It names `libatomic` as an example.
    The executor also gives that reason every time the driver ends at once for
    want of a library. Today it seldom does (see Technical Notes).
11. The pull request names both platform changes, because a user can lose the
    browser crawl through them.
12. On the day of the merge, a person reads Node's security announcements for
    the pinned version. After the merge, a person checks the prerelease and
    closes issue #392.

### 3. Move development and CI to the same Node

13. `mise.toml` has Node 26.15.1, and `mise.lock` has its checksums for all four
    platforms. No other tool's entry changes.
14. This pull request comes after pull request 2, PP-1126 and PP-1128. The last
    two change the same two files. Pull requests 1 and 2 do not touch these
    files and do not wait.

### Not in scope

- A change of `playwright-core` or Chromium.
- A change of the guard, its feed or its limits.
- An update of the frontend's or the docs site's packages, `@types/node`
  included.
- New signing keys. They need their own item (see Open Questions).

## Acceptance Criteria

**Pull request 1: the lane**

- [x] Given an empty lane cache, today's pins and a launcher made to answer
      `digest-mismatch`, when the lane runs on Linux and on macOS, then the
      digests of both built archives equal those in `pins.toml`, and all of the
      lane's tests pass with none skipped. The pull request quotes the digests
      and the counts.
- [x] Given the same launcher in an automated test, when the lane runs, then it
      builds the archives and runs the suites. The test fails on the code before
      the change.
- [x] Given a launcher that fails with another cause, when the lane runs, then
      it fails with the launcher's message and builds nothing.
- [x] Given a built archive whose digest differs from the pin, when the lane
      checks it, then the lane fails and names both digests.
- [x] Given a test runner on one Node version and a driver with another, when a
      lane daemon answers `ping`, then its `node` field is the driver's version.
- [x] Given a CI cache saved by a run that built the archives, when the next run
      restores it, then the lane neither downloads nor builds an archive. An
      automated test makes both impossible and passes. After the merge, a
      person reads the same in the log of the second run on `main`.
      *Evidence (2026-12-31):* `test_kept_archives_need_neither_the_launcher_nor_a_second_build`.
      Run 53029346555 built the archives on macOS. The next one, 53045320918, says
      on both systems "runtime from archives that an earlier run of this lane
      built".
- [x] Given `tasks/README.md`, when a developer reads the lane's section, then
      it says when the lane builds the archives, which servers it then needs,
      and which Node the daemons use.

**Pull request 2: the shipped Node**

- [x] Given the change's diff, when `pins.toml` is read, then only
      `node.version`, `node.bumped` and the four driver digests differ, and
      `manifest.example.json` has the same four digests.
- [x] Given the new pins, when the driver is assembled twice from empty folders,
      then the four digests are equal in both runs and equal those in
      `pins.toml`. The pull request quotes them.
- [x] Given the committed keyring, when `vendor:verify-upstream-inputs` runs,
      then the signature of Node's checksum list is accepted for all four
      platforms, with no change to the keyring.
- [x] Given the live advisory feed, when `mise run vendor:guard-pins` runs
      locally without `--open-issues`, then it reports no finding for Node.
- [ ] Given Node's security announcements on the day of the merge, when a person
      reads them, then none names a flaw in the pinned version. The pull request
      records the date and the newest announcement read.
- [x] Given the pull request, when CI runs, then the design-automation lane
      passes on Linux and macOS with no test skipped, and a daemon reports
      Node `v26.15.1`.
      *Evidence (2026-12-31):* on Linux in #408, run 53011992321, 39 of 39. A pull
      request has no macOS job for this lane, so macOS is proved on `main`: run
      53029346555, job 164201665529, built the archives and passed 40 of 40, none
      skipped. The lane's `ping` test compares the daemon's Node with the pin.
- [x] Given a plain `ubuntu:24.04` container, which has no `libatomic`, when
      `accelerator-design executor ping` runs there 60 times with the new
      driver, then it exits 3 with the reason `runtime-libraries-missing` each
      time. The driver's log names `libatomic.so.1`, which shows that Node is
      the cause and not the browser. The pull request quotes both. The program
      is started directly, with the driver's folder in
      `ACCELERATOR_TREE_DRIVER`, because the launcher accepts only a published
      driver.
- [x] Given that reason in `hybrid` mode, when `accelerator design
      notify-downgrade` prints its notice, then the notice names `libatomic`,
      does not say that only the browser can need the library, and says that the
      code-only crawl follows.
- [x] Given a driver whose Node stops at once with a macOS loader error, when
      `accelerator design executor ping` runs, then it exits non-zero within its
      start limit of 30 seconds, plus 5. An automated test simulates the error,
      because no Mac with macOS 13.0 to 13.4 is at hand.
- [x] Given the pull request's description, when a person reads it, then it
      names macOS 13.5 and `libatomic` as new limits.
- [x] Given the documentation site built from the pull request, when a person
      reads the design skills' requirements, then they find macOS 13.5, the
      advice to use macOS 14 or later, glibc 2.28 and `libatomic`. The public
      site follows with the next stable release.
- [x] Given the merge, when the next prerelease is made, then
      `smoke-runtime` passes on macOS arm64, macOS x64, Linux x64 and Linux
      arm64, and the release has four driver archives with the pinned digests.
      *Evidence (2026-12-31):* `v1.24.0-pre.156`, run 53029346555. All four
      `smoke-runtime` jobs passed. The four driver archives of the release have
      the digests in `pins.toml`, and its `manifest.json` names them.
- [x] Given that prerelease, when a person runs `accelerator cache ensure
      driver browser` with it, then it exits 0 and the driver's Node reports
      `v26.15.1`.
      *Evidence (2026-12-31):* the user ran it with `v1.24.0-pre.157`, which has the
      same pins, on macOS arm64. It exited 0 with both archives ready, and the
      driver's Node reports `v26.15.1`.
- [x] Given the published prerelease, then a person closes issue #392 with a
      comment that names this update. Nobody dispatches the guard: a run by
      hand can open 25 issues, and the daily run gives the same answer.
      *Evidence (2026-12-31):* closed as completed at 23:17 UTC, on the user's
      word, with a comment that names this item, #408 and `v1.24.0-pre.156`.
- [ ] Given the guard's first scheduled run after the merge (daily at 06:17
      UTC), when the person who merged reads its log the same day, then it
      reports none of the 25 findings of issue #392. A newer advisory is new
      work and does not fail this criterion.

On 31 December 2026 a clean guard run proves nothing about Node. The feed's
owners took back their update of 30 December, so the guard also finds nothing
for 22.23.4. With the feed from before that, it finds 25 for 22.23.4 and none
for 26.15.1. This holds for the guard's criteria above, before and after the
merge.

**Pull request 3: development and CI**

- [ ] Given `mise.toml` and `mise.lock`, when they are read, then both name Node
      26.15.1, the four checksums equal those in Node's signed list, and no
      other tool's entry differs from before.
- [ ] Given the change, when `mise run` runs on a developer's machine, then it
      exits 0, and neither `package-lock.json` changes.
- [ ] Given the pull request, when CI runs, then `CI passed` is green.

## Open Questions

None stops the work. "The user" here is Toby Clemson. On 30 December 2026 the
coordinator, the session that runs this work for the user, settled questions 1,
2 and 5 as recommended, and question 3 as far as our own work goes: document the
library and name it, do not ship it. Two points still wait for the user: macOS
13.5 as the minimum (question 4), and `libatomic` as a new need on Linux. The
recommendation applies until the user answers.

1. **A newer Node 26 may exist on the day of the work. Take it?** Recommended:
   yes, as "The version" in Requirements says. Never go below 26.15.1.
2. **Do development and CI move in this item?** Recommended: yes, but as the
   third pull request. The security correction then does not wait for PP-1126
   and PP-1128. For a short time development uses Node 22 and we ship 26. That
   is safe, because the corrected lane tests the shipped Node.
3. **What do we do about `libatomic` on Linux?** Recommended: document it and
   name it in the notice. We could put the library in the driver, but then we
   must maintain and license one more file for each Linux platform.
4. **Do we accept macOS 13.5 as the minimum?** Recommended: yes. The browser we
   ship needs macOS 13.0 already. 13.5 is the version for which Node is built,
   not a promise of support: Playwright 1.64.1 itself supports only macOS 14 and
   later, and the documentation should recommend that.
5. **Do we refresh the Node signing keys now?** One current signer, Marco
   Ippolito, has a new key (`F97B429D4DB00B9643F6A4C645D265CD0412B8B5`) that our
   keyring does not have. Recommended: no, use a separate item. 26.15.1 is
   signed with a key we have. That item does not exist yet.

## Dependencies

- Blocked by: pull request 1 waits for nothing. Pull request 2 waits for pull
  request 1. Pull request 3 waits for pull request 2, PP-1126 and then PP-1128.
- Blocks: the next stable release waits for pull request 2 and the checks of
  its prerelease. It does not wait for pull request 3. The security goal is met
  at that point, and the priority can then go down to medium.
- PP-1126 (install the release jobs' tools fresh) and PP-1128 (move `cosign` to
  another source) are both ready and not yet on `main`.
- Related: pull request 3 removes the cause of PP-1055 (npm 10 removes `libc`
  entries from the docs lock file). Check that item afterwards. PP-1074 and
  PP-1080 are in progress and concern timeouts in the same lane. Pull request 1
  does not wait for them, and whichever comes second adapts. The archives are
  built before the suites start, so this adds to the lane's time but not to a
  test's own time limit.
- External: nodejs.org, the npm registry, Sigstore, Playwright's download server
  and GitHub. The lane needs the first four only when it builds the archives.
  The checks of pull request 2 also need the advisory feed on GitHub and a
  container with `ubuntu:24.04`. If a server is down when the lane builds, the
  lane fails until someone runs it again. The person who merges must be able to
  close issue #392.

## Assumptions

- Only prereleases contain the vendored Node. The last stable release is
  v1.23.0 of 23 June 2026, and the pins came in August.
- The GitHub runners have `gpg` and `cosign`. The runner image lists show
  `gpg` on macOS and Ubuntu, and `mise.toml` installs `cosign`.
- The GitHub Linux runners have `libatomic`. Both image lists, x64 and arm64,
  name `g++`, and Ubuntu's compiler packages need `libatomic1`. We did not check
  this on a runner. For x64 the lane shows it before the merge. For arm64 only
  `smoke-runtime` does, after the merge.
- No user of the browser crawl is on macOS 13.4 or earlier. If this is wrong,
  they lose the browser crawl: `hybrid` mode falls back and `runtime` mode
  stops. We read the minimum from the binaries and did not start them
  on an older macOS.

## Technical Notes

### What we measured on 30 December 2026

All on macOS arm64, in a scratch copy, with archives checked against Node's
signed lists.

| Check | Node 22.23.4 | Node 26.15.1 |
|-------|--------------|--------------|
| The guard's own matcher on the advisory feed (91 entries) | 25 findings | 0 findings |
| Unit suites of the browser tool | 231 of 231 pass | 231 of 231 pass |
| Runtime suites with real Chromium | 39 of 39 pass | 39 of 39 pass |
| Frontend tests | 2720 pass, 3 skipped | 2720 pass, 3 skipped |
| Frontend `npm ci`, type check and build | Not run | Pass, lock file unchanged |
| Docs site `npm ci` and build, link check included | Not run | Pass, lock file unchanged |
| Frontend licence report | Same | Same |

Not run on Node 26: the end-to-end and visual tests, and the design suites on
Linux or Intel macOS.

**Zero findings is not enough.** The matcher also gives 0 for 26.15.0, which has
the critical `JSON.parse` flaw CVE-2026-143945. The feed does not list that
flaw. Node's announcement says that 26.15.0 and earlier 26 releases have it and
26.15.1 corrects it. So a person must read the announcements too.

### What changed from Node 22 to 26

| Change | Effect on us |
|--------|--------------|
| Minimum macOS 13.5 instead of 11.0, read from both macOS binaries | The browser needs 13.0 already (read on arm64). Users on 13.0 to 13.4 lose the browser crawl |
| Linux binaries need `libatomic.so.1` (since Node 25) | Node 26 does not start in plain `ubuntu:24.04` or a slim Debian 12 container. Node 22 does. Playwright's list of libraries for Chromium does not contain it. A smoke job on a GitHub runner can pass and not show this |
| Minimum glibc 2.28, kernel 4.18 | No change |
| Intel macOS is now a second-tier platform, tested until early 2028 | None now |
| npm 11.21.3 instead of 10.9.9 | Both lock files stay the same. npm 10 removes 20 `libc` entries from the docs lock file when it writes it, and npm 11 keeps them, which is the cause of PP-1055. npm warns about packages with install scripts (`esbuild`, `fsevents`) but still installs them. `npm audit --json` has the same shape |
| A global `localStorage` | The frontend's tests pass |
| `module.register()` gives warning DEP0205 | The frontend's Playwright 1.59.1 uses it. The warning does no harm |
| `url.parse()` gives a warning; `fs.F_OK` and similar, `util.isArray`-style helpers, `SlowBuffer`, recursive `fs.rmdir` and `_stream_*` were removed | Our scripts use none of them |
| The test runner's `test()` inside a test returns no promise and waits by itself | Our suites pass |
| Native modules need a rebuild (ABI 147 instead of 127) | We build none. `node-gyp` is in the frontend's lock file only through the licence tool |

Playwright 1.64.1 accepts Node 20 and later, and its documentation names 22, 24
and 26 as supported. No package in our two lock files excludes Node 26.

### A missing library is seldom reported today

Checked on 30 December 2026 in a plain `ubuntu:24.04` container on arm64, with
the published `accelerator-design` of `v1.24.0-pre.154` and the Node 26.15.1
binary:

| Result of 60 runs of `accelerator-design executor ping` | Runs |
|---------------------------------------------------------|------|
| Exit 1, `could not write the identity handoff: Broken pipe` | 58 |
| Exit 3, `runtime-libraries-missing` | 2 |

The executor starts the driver and then writes the daemon's identity to it. When
the driver has already ended, that write fails, and `spawn` in
`cli/design-adapters/src/process.rs` reports an internal error. The executor
reads the driver's log only if the write came first, and then after 30 seconds.
The skill still falls back in `hybrid` mode, but with the general reason
`executor-ping-failed`, so the user never sees the notice of requirement 10.
With Node 22.23.4 the same run exits 0.

### Archives and download size

The names keep their form: `node-v26.15.1-<platform>.tar.gz`. All four
platforms exist. RafaelGSS signed the list with key
`890C08DB8579162FEE0DF9DB8BEAB4DFCF555EF4`, which is in our keyring.

| Platform | Driver now | Driver with Node 26, estimated | Driver and browser, now and with Node 26 |
|----------|-----------|--------------------------------|------------------------------------------|
| macOS arm64 | 40.1 MB | 48 MB | 137 MB to 145 MB |
| macOS x64 | 41.3 MB | 50 MB | 142 MB to 151 MB |
| Linux arm64 | 46.8 MB | 53 MB | 161 MB to 168 MB |
| Linux x64 | 46.9 MB | 54 MB | 160 MB to 167 MB |

On disk, the driver grows by about 29 MB to 35 MB.

### The lane

- `_resolve_runtime_trees` in `tasks/test/integration.py` already accepts ready
  folders through `ACCELERATOR_TREE_DRIVER` and `ACCELERATOR_TREE_BROWSER`.
- `supervised-daemon.js` starts daemons with `fork`, which uses the runner's
  Node.
- The two `vendor:` tasks work on all four platforms. The lane needs only one,
  so the plan must let them take a platform.
- Rejected ways to correct the lane: to skip it on a mismatch, which hides a
  broken driver; to take the archives from the `assemble-runtime` job, which
  does not run for pull requests; to publish the driver by hand first, which
  goes around the release checks.

## Drafting Notes

- One item with three pull requests, not three items: the user asked for one.
- "Today's Node" for the lane's proof means 22.23.4 with today's pins. How the
  lane is made to build the archives for that proof is for the plan.
- Priority is high because the next stable release must not contain these
  flaws.
- The requirement about the notice is small, but without it a Linux user reads
  that the browser is at fault.

## References

- GitHub issue #392, "Runtime pin guard tripped: 25 new findings held back"
- `RELEASING.md`, "Vendored-runtime trust anchors" and "Vendored-runtime pin
  guard"
- Related: PP-755 (the guard), PP-778 (the lane in CI), PP-1055, PP-1074,
  PP-1080, PP-1126, PP-1128
- Node.js: release schedule, changelogs for 23 to 26, `BUILDING.md` at
  v22.23.4 and v26.15.1, and the December 2026 announcement of CVE-2026-143945
- Playwright 1.64.1: "System requirements" in its introduction
