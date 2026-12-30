---
type: "work-item"
id: "PP-1128"
external_id: "PP-1128"
aliases: ["draft-0bgc8h"]
title: "Move cosign off mise's removed ubi source, with checksums"
date: "2026-12-30T14:33:27+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
blocked_by: ["work-item:PP-1126"]
relates_to: ["work-item:PP-1066"]
tags: ["ci", "security", "mise", "cosign"]
last_updated: "2026-12-30T14:36:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1128: Move cosign off mise's removed ubi source, with checksums

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`mise.toml` installs `cosign` from mise's `ubi` source. mise removed that source
in version 2026.11.15, so a developer with a newer mise cannot install this
repository's tools, and CI cannot upgrade mise. This task takes `cosign` 3.1.3
from mise's `aqua` source instead, with a checksum for every platform in
`mise.lock`. `aqua` is a public registry of command-line tools, and most of our
tools already come from it.

## Context

**What is broken.** mise 2026.11.15 came out on 29 November 2026 without the
`ubi` source. CI still works, because every job pins mise 2026.10.8. On a newer
mise, `mise install` stops with "the ubi backend was removed from mise" and
installs nothing. `min_version` in `mise.toml` allows those versions.

**Which tools are affected.** Only `minisign` and `cosign` use `ubi`. PP-1126
moves `minisign`. After it, `cosign` is the last one. No other tool in
`mise.toml` uses a removed source, and mise 2026.12.22 gives no deprecation
warning for the rest.

**What `cosign` does here.** We ship files from the `playwright-core` npm
package. `cosign` checks that Microsoft's own release workflow built that
package. If the check fails, nothing is assembled.

| Where | What it does |
| --- | --- |
| `tasks/shared/vendor/npm.py`, `verify_slsa` | The only call: `cosign verify-blob-attestation` |
| `tasks/shared/vendor/upstream.py` | Calls `verify_slsa`, once for each platform we ship |
| `mise run vendor:verify-upstream-inputs` | The task that leads there |
| `assemble-runtime` in `main.yml`, on Linux on x64 | The only CI job that runs the task. It runs only on a push to `main`, never for a pull request |

The unit tests replace `cosign` with a stand-in. So no pull request run proves
that the real program works. Every CI job installs it, because each installs all
the tools.

**No checksum today.** `mise.lock` holds only a version for `cosign`, so nothing
checks the download. A changed `cosign` could approve a changed Playwright.

**The decision.** On 2026-12-30 the user, the maintainer Toby Clemson, chose a
small item of its own. He rejected adding it to PP-1126, and waiting for the next
upgrade of mise. The coordinator of the CI work records this as decision D46.

## Requirements

1. `mise.toml` takes `cosign` from the `aqua` source, at exactly 3.1.3, in place
   of the `ubi` line.
2. `mise.lock` holds a SHA-256 checksum for `cosign` on macOS on ARM, macOS on
   Intel, Linux on x64 and Linux on ARM. The old `ubi` entry is gone. No other
   tool's version, URL or checksum changes.
3. A wrong checksum stops the install.
4. The test that PP-1126 adds for `minisign` in `mise.lock` covers `cosign` too.
   It fails for each breakage below, and names `cosign` and what the table says:

   | Breakage | The failure also names |
   | --- | --- |
   | A checksum that is missing or is not a SHA-256, on each of the four platforms | The platform |
   | A URL of another version, on each of the four platforms | The platform and the version |
   | No `cosign` entry | All four platforms |
   | A source in `mise.toml` that differs from the one in `mise.lock` | Both sources |
   | Another version in `mise.lock` | Both versions |
5. The text that this makes wrong is corrected:
   - `mise.toml`, the comment above `cosign`: it no longer names `ubi`. It keeps
     the reason for the exact version, or goes if the code already says that
   - `mise.toml`, the comment above `lockfile`: it no longer names `cosign` as
     not covered. Only the Rust toolchains are left there
   - `tasks/README.md`, "Locking the tools": only `rust` has no checksum, and the
     lock test covers `cosign` as well as `minisign`
   - `tasks/README.md`, "The release jobs' caches": 14 of the 15 tools have a
     checksum, and `cosign` no longer blocks an upgrade of mise

Out of scope:

- The upgrade of mise in CI. "What an upgrade of mise still needs" lists what is
  left.
- A new version of `cosign`, or any change to how it is called.
- A checksum for `rust`. rustup checks its own downloads.
- Any change to the workflows.

## Acceptance Criteria

Before the merge:

- [ ] Given `mise.toml` and `mise.lock`, when they are read, then neither names
      `ubi`, and `cosign` comes from `aqua` at 3.1.3.
- [ ] Given `mise.lock`, when its `cosign` entry is read, then each of the four
      platforms has `provenance = "cosign"` and a checksum equal to the one in
      `cosign_checksums.txt` of the 3.1.3 release.
- [ ] Given the change's diff, when `mise.lock` is read, then no other tool's
      version, URL or checksum has changed.
- [ ] Given a scratch copy of the two files with only `cosign` in them, when it
      is installed with mise 2026.10.8 and `--locked` for each of the four
      platforms, then the right checksum passes and a wrong one fails with a
      checksum mismatch. The pull request names the platforms that were tried
      without a machine of that kind.
- [ ] Given a scratch copy of the two files and an empty mise data folder, when
      mise 2026.12.22 runs `mise install --locked` on macOS on ARM, then all 15
      tools install and `mise.lock` does not change. The pull request quotes the
      mise version and the line with the tool count.
- [ ] Given the repository's files, when the lock test runs, then it passes.
      Given each breakage in requirement 4, then it fails and names what the
      table there says.
- [ ] Given the change on a developer's machine, when `mise run
      vendor:verify-upstream-inputs` runs, then it exits 0. The pull request
      quotes that result and the path that `mise which cosign` prints, which
      shows the `aqua` install. No pull request job does this check.
- [ ] Given the two comments and the two README sections in requirement 5, when
      they are read, then each is as that requirement says.
- [ ] Given the change, when `mise run` runs locally, then it exits 0.
- [ ] Given the pull request's CI run, when it ends, then every job that it
      started has passed its install step, on Linux on x64 and on macOS on ARM.

After the merge, from ordinary runs on `main`:

- [ ] Given `assemble-runtime`, when the log of one of its runs is read, then its
      install step and "Verify upstream inputs" have both passed.
- [ ] Given the four `smoke-runtime` jobs, one for each platform, when their logs
      are read, then each has passed its install step once. Different runs may
      prove different jobs.

Whoever does this item reads those logs and records the run ids here. They also
record every earlier failure of these steps, with its cause, and tell the user. A
failure that this change caused keeps the item open until a correction or a
revert, and the steps have then passed. Nobody starts, re-runs or approves a
workflow for this proof.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1126. It moves `minisign`, and it adds the lock test and both
  README sections that this item changes. Work can start when PP-1126 has merged.
  Merge this item only after `smoke-runtime` and one `prerelease` have passed on
  `main` with PP-1126 in it, so that a failed install has one possible cause.
  PP-1126's later proofs need not be complete.
- Blocks: no item. An upgrade of mise past 2026.11.14 needs this first, and no
  item for that upgrade exists yet.
- Every prerelease waits for `assemble-runtime` and all four `smoke-runtime`
  jobs. A `cosign` that does not install there stops prereleases until it is
  corrected.
- Outside systems, at every install: GitHub's download server, as today.
- Outside systems, only while this change is made: GitHub's API, for `mise
  lock`, and the npm registry, Node's and Chromium's servers, for the local check. If GitHub refuses a request, `mise lock` can
  write an entry with no platforms and still exit 0. The lock test finds that.

## Assumptions

- PP-1126 is built as its plan says. If its test or README text turns out
  differently, requirements 4 and 5 apply to whatever is there.

## Technical Notes

**Size**: S — one line and one lock entry, a small extension of a test, and four
short corrections of text. The trials below leave little unknown.

### Why `aqua` and not `github`

Both were tried on scratch copies on 2026-12-30, with mise 2026.10.8 and
2026.12.22. Both record a checksum for all
four platforms, with the same values, and need no extra options.

`aqua` is chosen because mise also checks the publisher's signature when it
writes the entry, and records that with `provenance = "cosign"`. `github` records
only the checksum. Most of the repository's tools already come from `aqua`. For
`minisign`, PP-1126 could not use it, because it lacks two platforms there. It has
all four for `cosign`.

```toml
"aqua:sigstore/cosign" = "3.1.3"
```

```sh
mise lock --platform linux-x64,linux-arm64,macos-x64,macos-arm64 aqua:sigstore/cosign
```

Name the tool. Without a name the command also changes other tools. With mise
2026.10.8 the command has two effects to know about:

- It leaves the old `ubi` entry in the file. Delete it by hand.
- It sorts the file, so PP-1126's `minisign` entry may move below `gh`. Its
  content stays the same.

The checksums that the trial recorded. They equal `cosign_checksums.txt` of the
release:

| Platform | SHA-256 |
| --- | --- |
| macOS on ARM | `5cf948c2f4dfe59687bdd0b8523709067383e03982cc543475c8a7dc70e92a76` |
| macOS on Intel | `2347488e5d5b25336644024dfeca5601b190e91197a71a917bda44744aff106c` |
| Linux on x64 | `4629c757b7618056f8ddd7e2625ae9fdd94c0372a65049520bc7d9df9efc7f71` |
| Linux on ARM | `c5d324e091826b0d7a78eb16fef316450b4eb9aaec045611c08ba06f5e73220a` |

### What the trials showed

The full list is today's 15 tools, with PP-1126's `minisign` lines and with
`"aqua:sigstore/cosign" = "3.1.3"`. Only the first row keeps `cosign` on `ubi`.
All data stayed in a scratch folder.

| Trial | Result |
| --- | --- |
| mise 2026.12.22, full list, `cosign` still on `ubi` | Fails: "the ubi backend was removed from mise" |
| mise 2026.12.22, full list, macOS on ARM and on Intel | 15 of 15 tools installed, `mise.lock` unchanged |
| mise 2026.10.8, full list, macOS on ARM | 15 of 15 tools installed, `mise.lock` unchanged |
| mise 2026.10.8 and 2026.12.22, `cosign` alone, right and wrong checksum, four platforms | Right: installs. Wrong: checksum mismatch |
| One install of `cosign` from the lock file | No call to GitHub's API. The `ubi` source makes such calls, and PP-1066 records that they failed CI |
| A lock entry with a URL and no checksum | Installs without a warning, so only a test finds a lost checksum |
| The installed `cosign` on the real `playwright-core` 1.64.1, with the arguments of `verify_slsa` | "Verified OK". A changed file, and another publisher, are refused |

Intel ran under Rosetta. For Linux, mise on a Mac was told to act as each
platform, which proves the download and the checksum but does not run the
program. 
PP-1126's lock test need not be copied. Its rules can take the tool's repository
and the form of its release tag as parameters. The rule for the URL looks for
`/0.12/`, and `cosign`'s URLs hold `/v3.1.3/`. The URL check must stay exact.

### What happens once after the merge

- Each developer runs `mise install`. Until then a direct call of `cosign` may
  say that no version is set.
- Every CI job starts once without a tools cache, because the cache name holds a
  hash of the two files. So the first runs really install the new `cosign`.

### What an upgrade of mise still needs

After this item nothing in `mise.toml` stops it. What is left:

- The version, its checksums and the places that repeat them. PP-1126's plan
  lists them under "What an Upgrade Must Change", with the test that finds each
  forgotten one.
- A new check that installs in CI still use the GitHub token, which PP-1066 asks
  for at every new mise version.
- A decision on the lock file's format. mise 2026.12.22 calls ours "format
  version 0" and offers `mise lock --upgrade`. It works without that.

## Drafting Notes

- "Move" means a new source for the same program, not a new version.
- The parent is empty on purpose. The open CI epic, PP-1014, is about fast and
  reliable feedback, and PP-1126 has no parent either.
- Priority is medium: CI works today, but a new developer who installs the
  newest mise is stopped at once.

## References

- Related: PP-1126, PP-1066
- Plan: `meta/plans/2026-12-30-PP-1126-install-the-release-jobs-tools-fresh.md`
- Codebase research: `meta/research/codebase/2026-12-30-PP-1126-fresh-release-tools-and-checksums-for-minisign-and-mise.md`
- mise on the removed source: <https://mise.jdx.dev/dev-tools/backends/ubi.html>
- mise on the new source: <https://mise.jdx.dev/dev-tools/backends/aqua.html>
- `cosign` 3.1.3: <https://github.com/sigstore/cosign/releases/tag/v3.1.3>
