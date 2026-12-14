---
type: "pr-description"
id: "295"
title: "[PP-1011] Tighten the frontend build swap work item after six review passes"
date: "2026-12-14T09:01:04+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1011"
relates_to: ["work-item:PP-1011", "work-item:PP-953"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/295"
pr_number: 295
tags: ["work-items", "review", "build-system", "frontend"]
revision: "cd385c83bbff6fbc943f95e6172f3f37ad1be567"
repository: "accelerator"
last_updated: "2026-12-14T09:01:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1011] Tighten the frontend build swap work item after six review passes

## Summary

This PR records a review of PP-1011, "Let compiles run alongside the
frontend build", and the work item as it stands after it. The review ran
five lenses over six passes, moving the verdict from REVISE to COMMENT:
ready for planning. No code changes. The work item now settles how the
frontend build swaps its output into `dist/`, and its acceptance criteria
can tell a real atomic swap from the fast imitations that would pass a
weaker test.

## Changes

- **Design decisions** (each recorded in the work item's Drafting Notes):
  - **Fail loudly where the exchange is unsupported.** A fallback to
    delete-then-rename would bring the gap back inside the run once the
    stub stops waiting, and PP-959's `wait_for` is fixed config, so it
    cannot switch on the filesystem.
  - **Always exchange.** `build:frontend` creates an empty `dist/` if it
    is missing, immediately before the exchange, so a first build is not
    a special case and there is no race between the stub and a first
    build to test.
  - **One fixed swap directory.** It holds the staged output before the
    exchange and the swapped-out tree after it, which the next run
    deletes.
  - **Tests over a fake build step.** The swap logic is tested in
    `test:unit:tasks`; real Vite and the concurrency under `mise run` are
    checked by hand once per platform, with a Verification Results
    section to record them.
- **Requirements** grow from five to ten. New ones cover the stub's
  placeholder being swapped out, when the swapped-out tree is deleted,
  `measure:build`'s cold state, a build step that fails before the
  exchange, and keeping the swap directory out of git and Biome.
  Requirement 4 now spells out what a failed exchange cleans up and the
  exact error phrase.
- **Acceptance criteria** each name the requirement they check. The
  strongest:
  - an inode check that rules out delete-then-rename;
  - a wrapped `renameat2`/`renamex_np` call that rules out a swap made of
    two renames, which keeps the old inode yet leaves `dist/` missing for
    an instant;
  - a reader thread that reopens `dist/` on every sample and holds the
    fake build mid-build until it has seen the old output;
  - fault injection for `EINVAL`, `ENOTSUP`, `ENOSYS`, a missing symbol
    and `EACCES`.
- **Dependencies and Assumptions** name the CI jobs and runner images that
  reach `build:frontend`, the release jobs' `macos-latest` runners, PP-960
  (whose `measure:build` changes), and the environments knowingly no
  longer supported for frontend builds.
- **The review** is in
  `meta/reviews/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert-review-1.md`:
  the first review, six re-review passes, and the edits made after the
  last pass, which no lens has re-read.
- **PP-953's decomposition** gains its two missing children: 0371
  (PP-942) and PP-1011.

## Context

- Work item: `meta/work/PP-1011-stop-the-frontend-build-racing-the-dist-assert.md`
- Parent epic: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
- Stacked on #294 (PP-942), which carries the earlier reframing of
  PP-1011. This PR's diff is the review's changes alone.

## Testing

- [x] `accelerator corpus frontmatter validate` passes on all three
  changed files.
- [x] Every line written by this change in the work item fits 80
  columns.
- [ ] CI on this PR.

## Notes for Reviewers

- The file name still reads "stop the frontend build racing the dist
  assert", though the title changed. It is left on purpose: PP-959's
  research, plan and #277's description link to it, and the resolver and
  the Linear sync key off the ID.
- PP-959's Blocks entry still describes PP-1011 as fixing the
  `emptyOutDir` race and building on the manifest. PP-959 is done, so it
  is left as a record of what was true when it closed.
- The work item's `status` stays `draft`.
