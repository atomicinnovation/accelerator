---
type: "pr-description"
id: "315"
title: "[PP-1048] Capture why a full local build is slow after a version bump"
date: "2026-12-20T22:34:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1048"
parent: "work-item:PP-1048"
relates_to: ["work-item:PP-1042", "work-item:PP-958", "work-item:PP-962", "work-item:PP-1024", "work-item:PP-1000"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/315"
pr_number: 315
tags: ["build-system", "cargo", "build-time", "local-build", "research"]
revision: "a6c9ce97c4eb73a914519b5ccef7f70b00d86e0c"
repository: "accelerator"
last_updated: "2026-12-20T22:34:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1048] Capture why a full local build is slow after a version bump

## Summary

On 2026-12-20, a full `mise run` on the PP-1000 branch took 103 minutes.
The recorded cold baseline on the same host is about 480 seconds. This PR
records the research into why, and raises PP-1048, the story that brings
a build after a version bump back near that baseline. It changes no code.

## Changes

- **Codebase research**
  (`meta/research/codebase/2026-12-20-slow-full-local-build-after-a-version-bump.md`).
  It finds three causes that stacked up:
  - **The trigger: a version bump.** A rebase onto `main`, started from
    another jj workspace, moved the branch from `1.24.0-pre.127` to `pre.130`
    in the middle of a run. All 54 `cli/` crates inherit that version, so
    every crate rebuilt in about 13 compile configurations: 267 units,
    against 68 in a warm run.
  - **The host was short of CPU.** A runaway process used about 5.6 of the
    16 cores, and `rustc` processes stalled at 1–9 % CPU. The build ran
    under an IntelliJ IDEA build (`com.jetbrains.intellij`) that may lack
    the Developer Tools exemption. The recorded exemption names the EAP
    build.
  - **One shared lock queues about ten cargo invocations.** These queue on
    `cli/target`'s build lock:
    - `public-api:check`, which runs 22 nightly builds one after another;
    - the clippy lanes;
    - the visualiser test lanes;
    - three pytest lanes that start their own `cargo build`.

    With slow compiles, each queued lane waits for the whole compile in
    front of it. Both clippy lanes waited about 60 minutes, then checked
    their crates in a few minutes.
- **Work item PP-1048**
  (`meta/work/PP-1048-keep-a-full-local-build-fast-after-a-version-bump.md`),
  a medium-priority story, pushed to Linear. It covers five changes:
  - give `public-api:check` its own target directory;
  - make the pytest lanes reuse `build:cli:dev`'s binaries;
  - measure a separate check-mode directory for the clippy lanes;
  - warn before a run on a busy or unexempt host;
  - fix two tests that fail under load.

  Its bar: right after a version bump, a cold measured build on a quiet
  host takes at most 528 seconds, and no lane waits more than 240 seconds
  for a lock.
- **Linear sync state** (`.accelerator/state/integrations/linear/last-sync.json`).
  The only change is the new `PP-1048` entry, written when the draft was
  promoted.

## Context

- Work item: PP-1048
- Earlier work:
  - PP-953, the done epic that cut the warm build to about 190 seconds;
  - PP-958, which left the lock waits in place on purpose;
  - PP-962, which measured the Developer Tools exemption;
  - `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`.
- PP-1042 (draft, CI scope) would take the version out of the compile
  inputs, so a bump would cost a warm build. PP-1048 leaves that to
  PP-1042, and links to it.
- The run that prompted this was on PR #311 (PP-1000).

## Testing

- [x] `accelerator corpus frontmatter validate` passes for the research
      document and the work item.
- [x] The sync state change is limited to the `PP-1048` entry.
- [ ] CI on this PR.

## Notes for Reviewers

- **The research's key claims and their evidence:**
  - The run logs show `pre.127` units in the first run and `pre.130` in
    the second.
  - The jj operation log shows the rebase from another workspace at
    15:51.
  - The line order of the log shows each lane's lock wait.
- **The Developer Tools cause is not confirmed.** Reading the macOS TCC
  database needs Full Disk Access. The research lists a manual check in
  System Settings.
- **The cargo lock is released before tests run.** The cargo research
  behind PP-1048 found that `cargo test` holds the lock only while it
  compiles, and that the lock is per profile directory.
- **Open questions in the work item:** how a task can detect the
  exemption without Full Disk Access, and what load threshold counts as
  "busy".
