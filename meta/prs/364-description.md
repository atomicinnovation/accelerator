---
type: "pr-description"
id: "364"
title: "Record the Linear sync of the PP-1002 pull, PP-1043 push and PP-1100 promotion"
date: "2026-12-29T10:00:39+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1002", "work-item:PP-1043", "work-item:PP-1100", "work-item:PP-1022"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/364"
pr_number: 364
tags: ["work-items", "linear-sync"]
revision: "09ed787a7d567ce1a1e3feb90487a8ebb4f984a9"
repository: "accelerator"
last_updated: "2026-12-29T10:59:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the Linear sync of the PP-1002 pull, PP-1043 push and PP-1100 promotion

## Summary

Records a full two-way `/sync-work-items` run against Linear from `main`.
It pulled PP-1002 from Linear, pushed PP-1043 and PP-1022, and promoted
the last local draft, `draft-pve89h`, to PP-1100. After the run all 502
tracked items were in sync and no drafts remain on `main`; rebased onto
PR #365, which recorded PP-1101, the baseline holds 503.

## Changes

- **PP-1002 pulled**: Linear held a newer description of the derived set
  response, now called the topic page, so the local body was replaced
  with it. Only the body changed. The frontmatter, including
  `status: "ready"`, is untouched.
- **PP-1043 pushed**: the line-reflow edits from the PR #352 review went
  to Linear. In the repository only its baseline entry changes.
- **`draft-pve89h` promoted to PP-1100**: Linear created PP-1100 and the
  draft moved to
  `meta/work/PP-1100-group-runner-speed-calibration-on-a-compile-heavy-figure.md`,
  with `draft-pve89h` kept in `aliases`. Its work-item review keeps its
  file name, as earlier promoted drafts' reviews do, and now targets
  PP-1100.
- **PP-1022 pushed**: its live reference to the sibling item now reads
  PP-1100, and that edit went to Linear in the same run.
- **Historical references restored** (the PP-1077 defect): promotion
  rewrote the draft ID in prose that records the past. Those places,
  the PR #352 and #360 descriptions, the PP-1022 plan's checklist and
  this PR's review, are restored to `draft-pve89h` with "(promoted to
  PP-1100 on 2026-12-29)", the form the ledger already uses for
  `draft-adaz61`. The three PP-1014 ledger mentions, which the
  promotion did not rewrite, take the same note.
- **Baseline**: `last-sync.json` grows from `main`'s 502 entries to 503.
  The only new key is PP-1100, and no key was lost. `main`'s PP-1101
  entry, added by PR #365, is kept as `main` has it.

## Context

The first run was previewed with `--no-promote` and applied with the
same flag: one pull, one push, no conflicts, and no untracked remote
issues. The draft was then included on request. A second preview
showed only its promotion, and the apply promoted it and pushed PP-1022,
whose rewritten reference made it locally modified. A final preview
reported 502 items in sync. The branch was then rebased onto PR #365
(PP-1101), and the two baselines were merged entry by entry.

## Testing

- [x] Every apply exited 0 and matched its preview. The PP-1022 push
  followed from the promotion's rewrite.
- [x] `accelerator corpus frontmatter validate` passes for PP-1002,
  PP-1043, PP-1100 and PP-1022.
- [x] `last-sync.json` has 503 entries: `main`'s 502 keys, PP-1101
  included, plus PP-1100.
- [x] `mise run fix && mise run check` exit 0.

## Notes for Reviewers

- **PP-1002's body is ahead of `main`.** The pulled body reads as
  delivered: `**Status**: Done`, every acceptance criterion ticked and
  the open question resolved. The frontmatter still says `ready`, and
  Linear shows In Progress. The body also cites ADR-0081 and ADR-0082,
  the set-member-api spec, the PP-1002 plan and the `research-views`,
  `views`, `research-declarations` and `unicode-text` crates. None of
  these is on `main`. The `research-views`, `views` and `unicode-text`
  crates are on the open, unmerged PR #296 (`PP-1002-topic-view`); the
  ADRs, spec, plan and `research-declarations` are not in that PR's
  diff either, so they exist only where the PP-1002 work was drafted.
  The local PP-1001 and PP-1000 items still follow the earlier design.
- **PP-1002 was not edited locally.** Changing its body here, whether
  the status or the formatting, would push to Linear on the next sync
  while PR #296 is still open on the same item. Settling its status and
  references belongs with that work.
- **The pulled formatting is Linear's.** The `*` bullets, `[X]` boxes,
  unaligned table and one long line in PP-1002 come from how Linear
  renders the body, not from content edits.
