---
type: "pr-description"
id: "284"
title: "Sync work items with Linear, promoting PP-959's follow-up and two other drafts"
date: "2026-12-05T23:08:45+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-959", "work-item:PP-1011"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/284"
pr_number: 284
tags: ["work-items", "linear", "sync"]
revision: "b6ced872ed6edcf2e3287d3565b04332aadb2983"
repository: "accelerator"
last_updated: "2026-12-05T23:08:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Sync work items with Linear, promoting PP-959's follow-up and two other drafts

## Summary

This PR records a full sync of `meta/work/` with Linear, run after #277
merged. The sync pushed thirteen items to Linear, pulled five that other
workspaces had refined there, and turned three drafts into Linear issues,
among them the follow-up #277 left for the frontend build's `dist/` race.
PP-891 is left in conflict on purpose until #258 merges.

## Changes

- **Promoted drafts.** Each draft now has a Linear issue, and its file is
  renamed to the new key:
  - `draft-01raev` → PP-1010, "Keep conduct's Grants Through a Headless
    Session";
  - `draft-4h880w` → PP-1011, "Stop the frontend build racing the dist
    assert", the follow-up #277 left;
  - `draft-m8c9pb` → PP-1012, "Treat empty and unsafe paths.\* values
    consistently across migrations".

  The old draft ID joins each item's `aliases`, and every reference across
  `meta/` is rewritten to the new key. That accounts for the edits to PP-959's
  work item, plan, research and reviews and to the #246, #250 and #277
  descriptions. PP-959's `blocks` now names PP-1011.
- **Pulled from Linear.** None of the five changes a frontmatter field. All
  arrive in Linear's Markdown dialect: `*` bullets, autolinked bare domains,
  `| -- |` table rules.
  - PP-167: only two words change in substance. 0320's rewrites drop from
    three to two, and "blocked by 0296" becomes "0296 done".
  - PP-876 and PP-907: each gains a coordination note with 0320 (PP-906).
  - PP-897: gains a coordination note with PP-891, which also rewrites the
    web profile's Reputation Tiers section.
  - PP-906: a full refinement of the draft, about 2,400 words added. It is
    still `draft`.
- **Pushed to Linear, no file change here.** PP-1000, PP-1002, PP-701,
  PP-893, PP-926, PP-943, PP-958, PP-959, PP-990, PP-994, PP-995, PP-996 and
  PP-998 matched `main` already. PP-959's Linear description now reads done
  rather than Draft.
- **Sync record.** `.accelerator/state/integrations/linear/last-sync.json`
  records all of the above, so the next sync starts from this state.

## Context

Housekeeping, with no owning work item. PP-959 (#277) prompted it: its
Linear state was already Done, but the description Linear shows still read
Draft. PP-1011 is the follow-up recorded in #277's Context.

## Testing

- [x] `accelerator corpus frontmatter validate` passes on all nine changed
      work items.
- [x] `accelerator work sync --preview` on the branch reports 414 items in
      sync, nothing to push or pull, no untracked issues, and only PP-891's
      conflict (see below).
- [x] `mise run check` exits 0.

## Notes for Reviewers

- **PP-891 is left in conflict deliberately.** Linear holds the work item from
  #258's branch, which is still open: every acceptance criterion ticked, and
  Baseline and Closing Run sections added. `main` holds the earlier text.
  Taking the remote version here would land #258's work-item edits ahead of
  the PR itself, and taking the local version would erase them from Linear.
  Once #258 merges, `main` and Linear hold the same text and the next sync
  should settle it. Until then every sync exits 4 on it.
- **Merge order with other workspaces.** The five pulled items came from
  work pushed to Linear but not yet merged, PP-906's refinement among them.
  Whichever of that work merges second may conflict on those files. Keep the
  workspace's version: it carries the item's own status and original
  Markdown.
- **A dialect wrinkle in PP-167.** One italic question wrapped across two
  lines comes back as two italic runs,
  `*…tracker-unreachable*` / `*creation handled?*`. A space joins them, so it
  renders the same.
