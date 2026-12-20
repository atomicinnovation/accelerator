---
type: "pr-description"
id: "313"
title: "[PP-1039] Close the cargo cache work and track its later checks"
date: "2026-12-20T11:52:11+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
relates_to: ["work-item:draft-h4786m"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/313"
pr_number: 313
tags: ["build-system", "ci", "caching", "rust-cache"]
revision: "a15f74b3f0ab934bf9eb04cba9498544aa2e10c7"
repository: "accelerator"
last_updated: "2026-12-20T11:52:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1039] Close the cargo cache work and track its later checks

## Summary

PP-1039 stayed open only because some checks needed `main` runs that had
not happened yet. Three green `main` runs have now settled most of them.
This PR marks PP-1039 done, with each acceptance criterion pointing at its
evidence. The checks that still need later events, such as a `release` run
or a tool-pin bump, move to a new work item, draft-h4786m. Only `meta/`
changes; no code or workflow changes.

## Changes

- **New work item draft-h4786m**, "Verify the cargo cache fix on later
  main runs and releases". It has five acceptance criteria:
  1. qualifying `main` runs 5 to 8 keep the manifest-hash segment in every
     rust-cache primary key;
  2. the first `release` exact hit compiles no third-party crate, and the
     guard's prefix is a prefix of its key;
  3. the `release` job's two sign steps show `MISE_GITHUB_TOKEN` blank;
  4. after the first real tool-pin bump, the next warm run restores the new
     binary without building it;
  5. `keys.toml` replaces the pre-change `prerelease` fixture key with run
     50531386176's real key.
- **Plan**: Phase 4 step 10 and Phase 8's open follow-ups record what the
  later `main` runs verified, and point what remains at draft-h4786m.
  Phase 7's env-precedence check is recorded as shown on `main`.
- **Validation**: the result moves from `partial` to `pass`. It was
  `partial` only because those checks were waiting for later runs, not
  because anything was wrong.
- **PP-1039**: status `done`. Every acceptance criterion except one is
  ticked and points at its evidence (a PR, run ID or plan section). The
  8-run manifest-hash check (4 of 8 so far) stays unticked and points at
  draft-h4786m criterion 1.

## Context

What the green `main` runs verified:

- **First `prerelease` exact hit.** Run 50531386176 (attempt 2) restored
  with `full match: true` and compiled zero third-party crates. The
  `prerelease` jobs of runs 50553964818 and 50556450134 did the same.
- **Version-only bumps.** Runs 50531386176 and 50553964818 came after the
  bumps to 1.24.0-pre.127 and pre.128. Every rust-cache step in them
  restored with `full match: true` and kept the manifest-hash segment.
- **Blank `MISE_GITHUB_TOKEN` in the sign step.** In all three runs
  (50531386176, 50553964818 and 50556450134), the `env:` of the "Sign
  prerelease" step shows `MISE_GITHUB_TOKEN` blank, while every other step
  shows the `***` that mise-action exported. So the step's own `env:`
  overrides the `$GITHUB_ENV` export.

Earlier PRs for PP-1039: #306 (key every rust-cache step and remove the
patch), #309 (the shared cargo helper and its guard), #310 (the
validation record) and #312 (the release's forensic alert as an
annotation under mise).

- Work item: `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`
- Follow-up: `meta/work/drafts/draft-h4786m-verify-the-cargo-cache-fix-on-later-main-runs-and-releases.md`
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- Validation: `meta/validations/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-validation.md`

## Testing

- [x] `mise run check` passes.
- [x] `accelerator corpus frontmatter validate` reports no violations.
- [x] Each ticked criterion was checked against the evidence it cites in
      the plan and the validation.

## Notes for Reviewers

- The commits sit on an older `main` and are deliberately not rebased.
  They touch only `meta/` files that nothing on `main` has changed since.
- No `release` run and no tool-pin bump has happened since #306 merged.
  Those checks therefore wait in draft-h4786m and do not hold PP-1039
  open; the work item already said these follow-ups "do not keep the item
  open".

https://claude.ai/code/session_01HEhrwUnJWxxs7e7v5ghhp5
