---
type: "pr-description"
id: "364"
title: "Record the Linear sync of the PP-1002 pull and PP-1043 push"
date: "2026-12-29T10:00:39+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1002", "work-item:PP-1043"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/364"
pr_number: 364
tags: ["linear", "sync"]
revision: "804de1b8ec6ff79128f1daedaf93559016914b9a"
repository: "accelerator"
last_updated: "2026-12-29T10:00:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the Linear sync of the PP-1002 pull and PP-1043 push

## Summary

Records a full two-way `/sync-work-items` run against Linear from `main`:
one item pulled from Linear (PP-1002) and one pushed to it (PP-1043), with
the sync baseline advanced for both.

## Changes

- **PP-1002 pulled**: Linear held a newer description of the derived set
  response (the topic page served through `research-views`), so the local
  body now matches it. Only the body changed; the frontmatter, including
  `status: "ready"`, is untouched.
- **PP-1043 pushed**: the line-reflow edits from the PR #352 review went
  to Linear. Nothing in the repository changes for it beyond its baseline
  entry.
- **Baseline**: `last-sync.json` records both; it still holds 501 item
  entries, with the same keys as before the run.

## Context

The run was previewed first (`accelerator work sync --preview
--no-promote`), and the apply matched the preview exactly: one pull, one
push, no conflicts, no untracked remote issues (`found=0`), and 499 items
already in sync. `--no-promote` kept `draft-pve89h` a draft on purpose:
it is not to be synced yet. Because nothing was promoted, no draft ID was
rewritten in prose (the PP-1077 defect had nothing to act on).

## Testing

- [x] Preview and apply both exited 0 with the same plan.
- [x] `accelerator corpus frontmatter validate` passes for PP-1002 and
  PP-1043.
- [x] `last-sync.json` entry count and key set unchanged (501 before and
  after).
- [x] `mise run fix && mise run check` exit 0.

## Notes for Reviewers

PP-1002's pulled body has a `**Status**: Done` line, while its frontmatter
says `ready` and Linear shows the issue as In Progress. The body line is
Linear's own text and was pulled as it is; the status fields were not
changed by this sync. Reconcile it in a later edit if the status is wrong.
The pull also brings in a blank line between the frontmatter and the
title, which is how the sync renders pulled bodies.
