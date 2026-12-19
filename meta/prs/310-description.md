---
type: "pr-description"
id: "310"
title: "[PP-1039] Record the guard's probe, first main run and validation"
date: "2026-12-19T20:37:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/310"
pr_number: 310
tags: ["build-system", "ci", "caching", "rust-cache", "cargo"]
revision: "c16527ac24493b0008f4eb17991c17114f945b7a"
repository: "accelerator"
last_updated: "2026-12-19T20:37:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1039] Record the guard's probe, first main run and validation

## Summary

Both PP-1039 pull requests have merged: #306 (cache keys, purge and the
`include-flate-compress` patch removal) and #309 (the shared cargo helper
and its stale-cache guard). This pull request records what happened after
they merged and validates the plan against `main`, so the plan says what is
done and what still waits for later `main` runs. It changes only `meta/`.

## Changes

- The plan records Phase 8's probe (run 50470744705), the annotation
  re-probe (run 50500660089), the probe-free green run (50527808811) and
  the first `main` run after #309 (50531386176), where every guarded job
  logged a prefix of its restored key and `1 entries on refs/heads/main`.
- A validation report against `main` at 7bd7a1b6, result **partial**: the
  code matches the plan and no defect was found; the result is partial only
  because some checks need `main` runs that have not happened yet.
- Two plan boxes already evidenced are ticked: pull request 1's acceptance
  criteria (in #306's description) and Phase 7's first-run token check
  (#309 run 50466776732: `GH_TOKEN` empty, no `MISE_GITHUB_TOKEN`
  exported, no `gh` call).

## Context

- Work item PP-1039; plan
  `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`;
  validation
  `meta/validations/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-validation.md`.
- Follows #306 and #309.

## Testing

- [x] `mise run check` exits 0.
- [x] The plan's frontmatter validates with
      `accelerator corpus frontmatter validate --file`.
- [x] The diff holds only the plan and the validation report under `meta/`.

## Notes for Reviewers

Open follow-ups, as they stand in the plan; each waits for a later `main`
run or event:

- The first `prerelease` exact hit compiling zero third-party crates, and
  its primary key and runner variables for `keys.toml`.
- The 8-run manifest-hash check and the version-only-bump `full match`
  check.
- The first `release` run.
- A CI run showing a sign step's blank `MISE_GITHUB_TOKEN` in its `env:`
  overriding the value exported through `$GITHUB_ENV`.
- The first `release` run and first tool-pin bump noted on the work item
  when they happen.

The validation also suggests a separate work item: `tasks/github.py`'s
`_emit_forensic_alert` prints `::error` from under `mise run`, so its
annotations are likely lost to the same prefix the guard's annotations
file fixed.
