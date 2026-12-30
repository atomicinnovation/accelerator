---
type: "pr-description"
id: "394"
title: "Record two deferred template follow-ups and close the read-only token item"
date: "2026-12-30T15:50:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1119", "work-item:PP-1130", "work-item:PP-1131"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/394"
pr_number: 394
tags: ["work-management"]
revision: "d605d4c0f9348ec48ce6a1aac92448a269a620a2"
repository: "accelerator"
last_updated: "2026-12-30T15:50:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record two deferred template follow-ups and close the read-only token item

## Summary

This pull request holds records only. It adds two deferred follow-up items of
PP-1115 and closes PP-1119, whose last criterion could only be proved by a run
on `main` after its merge. No code, workflow or skill changes.

## Changes

- **PP-1130, new, draft and deferred.** `/refine-work-item` stops when an item
  has no `## Acceptance Criteria` section. The item also covers an older fault:
  `accelerator work update --append blocks=7` writes a bare ID that our own
  frontmatter check refuses.
- **PP-1131, new, draft and deferred.** `/create-work-item`,
  `/extract-work-items`, the completeness review lens and the review's output
  format expect that section, even when a project's template has none.
- **PP-1119, now done.** Its sixth criterion is ticked with its evidence, and so
  is the matching check in its plan. The plan was already done.
- **Linear sync record.** `last-sync.json` changes in commits of its own. It
  gains the entries of the two new items and updates that of PP-1119.

## Context

PP-1115 makes the work-item commands work with any section that has check boxes,
because a project's template may have no Acceptance Criteria. Its plan lists the
places it leaves out, and these two items hold them. The user decided on
2026-12-30 to create and defer them, so neither has been reviewed.

PP-1115 is not on `main` yet. The new items name it in their text and have no
frontmatter link to it.

The evidence for PP-1119 is run 52770717043, the push of merge commit
`51a301ba`:

| Job | ID | Result |
|---|---|---|
| Build system | 163334481609 | Succeeded |
| Supply chain | 163334481915 | Succeeded |
| Visualiser frontend | 163334481736 | Succeeded |
| Documentation site | 163334481863 | Succeeded |
| Measurement harness, Ubuntu | 163334481631 | Succeeded, smoke check included |
| Measurement harness, macOS | 163334481610 | Succeeded, smoke check included |

Each log lists only `Contents: read` and `Metadata: read`, and shows no denied
request.

## Testing

- [x] The corpus test passes:
  `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] Frontmatter validation passes for each changed document and for the whole
  corpus
- [x] `mise run check` exits 0
- [x] Each sync was previewed first and did only what was expected: one creation
  for each new item and one update for PP-1119
- [x] The sync record differs from `main` in those three entries only

The full `mise run` was not run, because only records change.

## Notes for Reviewers

- Run 52770717043 failed as a whole, because three other macOS jobs were
  cancelled. None of them is among the jobs PP-1119 covers.
- In two of the six jobs, mise could not save its cache because another job was
  saving the same key. That is a race between jobs, not a refused permission.
- Another pull request that also changes `last-sync.json` will conflict with
  this one. PP-1118 covers that.
