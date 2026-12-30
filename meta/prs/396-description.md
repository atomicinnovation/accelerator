---
type: "pr-description"
id: "396"
title: "[PP-1126] Install the release jobs' tools fresh and check mise and minisign"
date: "2026-12-30T18:29:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1126"
parent: "work-item:PP-1126"
relates_to: ["work-item:PP-1127", "work-item:PP-1128"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/396"
pr_number: 396
tags: ["ci", "security", "github-actions", "mise", "minisign"]
revision: "b475454f4ac2c0b18682ca91a68fd92ea63993ef"
repository: "accelerator"
last_updated: "2026-12-30T19:11:48+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1126] Install the release jobs' tools fresh and check mise and minisign

## Summary

`prerelease` and `release` restored their build and signing tools from a cache
that the test jobs on `main` can write to. They now install their tools fresh
on every run. Every job also checks two downloads that had no checksum:
`minisign`, which signs the release, and mise itself. Tests keep it so.

## Changes

- **The release jobs**: `cache: false` on the `jdx/mise-action` step of
  `prerelease` and `release`. They still restore a cargo cache, which another
  job could change. PP-1127 deals with that.
- **mise**: all 19 `jdx/mise-action` steps, 18 in `main.yml` and one in
  `runtime-pin-guard.yml`, get a `sha256`. Each workflow file holds one map of
  four checksums. A runner that the map does not cover gets a text that no
  checksum matches, because the action checks nothing when the value is empty.
- **`minisign`**: from mise's `github` source instead of `ubi`, with four
  checksums in `mise.lock`. The version stays 0.12.
- **Tests**: `test_workflows.py` fails when a release job gets a tools cache,
  uses an unlisted action or shares its cargo cache names, when a step does not
  check mise, or when any tool in `mise.lock` but `rust` and `cosign` has no
  checksum on one of the four platforms.
- **`tasks/README.md`**: what is protected and what is not, how to upgrade
  mise and `minisign`, and how to lock one tool. The old lock command left out
  Linux on ARM.
- **`meta/` and the Linear sync record**: the work items, plan, research,
  reviews and validation. PP-1127 and PP-1128 are new items only; nothing of
  them is built here.

## Context

- Work item: `meta/work/PP-1126-give-the-release-jobs-their-own-cache-names.md`
- Plan:
  `meta/plans/2026-12-30-PP-1126-install-the-release-jobs-tools-fresh.md`

## The checksums, and where each was checked

`minisign` 0.12, in `mise.lock`:

| Platform | File | SHA-256 |
| --- | --- | --- |
| Linux x64 | `minisign-0.12-linux.tar.gz` | `9a599b48ba6eb7b1e80f12f36b94ceca7c00b7a5173c95c3efc88d9822957e73` |
| Linux ARM | the same file | `9a599b48ba6eb7b1e80f12f36b94ceca7c00b7a5173c95c3efc88d9822957e73` |
| macOS ARM | `minisign-0.12-macos.zip` | `89000b19535765f9cffc65a65d64a820f433ef6db8020667f7570e06bf6aac63` |
| macOS Intel | the same file | `89000b19535765f9cffc65a65d64a820f433ef6db8020667f7570e06bf6aac63` |

Both files were downloaded from the
[0.12 release](https://github.com/jedisct1/minisign/releases/tag/0.12) and
hashed. The release has no checksum list, so each file's `.minisig` signature
was checked too, with OpenSSL and not with `minisign`. The key is
`RWQf6LRCGA9i53mlYecO4IzT51TGPpvWucNSCh1CBM0QTaLn73Y7GFO3`, from the project's
README at tag 0.12. The README at tag 0.10 has the same key.

mise 2026.10.8, in both workflow files and in
`tests/unit/tasks/mise_release_checksums.py`:

| Platform | SHA-256 |
| --- | --- |
| Linux x64 | `c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428` |
| Linux ARM | `6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5` |
| macOS Intel | `a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627` |
| macOS ARM | `dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73` |

Each was compared with the line for the program itself in `SHASUMS256.txt` of
[the release](https://github.com/jdx/mise/releases/tag/v2026.10.8).

## Testing

- [x] The bare `mise run` exits 0 on this branch, on top of #375
- [x] One breakage for each rule, made in a scratch copy of the real files,
      fails the test over the real files that guards it, which names the place.
      The rules' own tests start from the same files, so some of them fail too
- [x] Without the macOS ARM checksum of `uv`, and then of `gh`, the new test
      fails and names the tool and the platform
- [x] A scratch install of `minisign` passes on all four platforms with the
      right checksum, and fails with a wrong one
- [x] The pinned action's own script fails on a wrong `sha256` and passes on
      the right one
- [ ] This pull request's CI: every job passes its install step, and the
      signing tests pass on Linux and on macOS
- [ ] The runs on `main` after the merge, as described below

**Tried without such a machine.** The `minisign` installs ran on one ARM Mac.
Three platforms were tried on it without a machine of that kind: macOS on
Intel, with mise's Intel program under Rosetta; and Linux on x64 and Linux on
ARM, with mise told to act as them. The two Linux programs were not started.
The macOS file of `minisign` 0.12 holds an ARM program only. An Intel Mac
installs it and cannot run it, as before this change. No CI job runs it there.

**The action's failure**, with a wrong checksum on macOS on ARM:

```text
::error::SHA256 mismatch: expected 0000000000000000000000000000000000000000000000000000000000000000, got dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73 for .../data/bin/mise
```

## Notes for Reviewers

**What each developer must do.** Run `mise install` once after this merges,
with a mise from 2026.10.8 to 2026.11.14. Later versions have no `ubi` source,
which `cosign` still uses. That limit is not new, and PP-1128 is the item that
will remove it.

**What changes for other work.**

- The tools cache of every job is cold once, here and on `main`, because
  `mise.toml` and `mise.lock` changed.
- Another pull request that adds a `jdx/mise-action` step without `sha256`
  fails the new test once it takes in `main`. That is intended.

**What only `main` proves.** A pull request does not start these jobs:

- `smoke-runtime`, the only job on Linux on ARM and on macOS on Intel. All
  four of its jobs must pass their install step. `prerelease` waits for them
- `assemble-runtime`, `check-measure-harness`, and the macOS jobs of
  `test-integration` and `test-e2e`
- the first `prerelease`. Its install step must report 15 tools installed and
  none already installed. No line may report a tools cache restored or saved.
  The cargo key must contain `-prerelease-Darwin-arm64-`

`release` and `build-docs` run only when a release is next approved, and
`runtime-pin-guard.yml` runs once a day.

**If one fails.** `prerelease` publishes no release, tag or commit before
"Finalise prerelease". In `release`, the stable release is public once "Finalise
stable release" has passed. If a later step fails, do not re-run the job, and
follow `RELEASING.md`. The plan's section "How to Go Back" has every case. In
short:

- **A checksum mismatch: do not revert, and tell the maintainer at once.**
  For mise and `minisign`, compare our value with the tables above. For any
  other tool, compare it with the tool's entry in `mise.lock` before this
  change. If ours differs, correct it. If ours is equal, the file or the
  download has changed: leave prereleases stopped, and take no new value from
  the release page.
- **`expected no-checksum-is-pinned-for-this-runner`:** GitHub gives the
  runner a name that the map does not hold. Correct the key in both maps and in
  `RUNNER_OS_AND_ARCH`.
- **A time-out, a 5xx or a rate limit in an install step:** do not revert. The
  next push to `main` tries again, or a maintainer re-runs the job.
- **`minisign` cannot be unpacked or found, though its download is right:**
  revert "Require a checksum of every locked tool but rust and cosign",
  "Document how to lock one tool, and minisign's missing checksums" and "Check
  minisign against a pinned checksum on every platform", in this order.
- **The `sha256` expression is refused:** revert "Check mise itself against a
  pinned checksum in every job".
- **A mise tool is missing in `prerelease` only:** revert "Document what
  protects the release jobs from a changed cache" and "Install the release
  jobs' tools fresh on every run". The release jobs then use the shared tools
  cache again.
- **A mise tool behaves differently from the last prerelease:** do not revert.
  The cached tool was never checked. The fresh one matched its checksum in
  `mise.lock`, except `rust`, which has none there: rustup checks its own
  downloads.

A correction or a revert is a pull request of its own. A re-run of a failed job
does not pick it up.
