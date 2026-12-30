---
type: "pr-description"
id: "388"
title: "Close PP-1104 and record the deferred PP-1118 and PP-1123"
date: "2026-12-30T10:48:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1104", "work-item:PP-1118", "work-item:PP-1123"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/388"
pr_number: 388
tags: ["records"]
revision: "eee08915bcfc1ce89e5ca49697c3d19c99304f52"
repository: "accelerator"
last_updated: "2026-12-30T13:00:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Close PP-1104 and record the deferred PP-1118 and PP-1123

## Summary

This PR holds records only: work items, their reviews, this PR's own review
and the Linear sync record. It changes no code, tests, skills or configuration.
It closes PP-1104, whose fix merged in PR #371, and brings two deferred work
items to `main`.

## Changes

- **PP-1104 is done.** Its last open criterion needed the logs of the first
  `main` run after the merge, run 52715624319. In both unit test jobs, Ubuntu
  (163148386278) and macOS (163172182445, attempt 2), the
  `.hljs-diff-deleted → var(--tk-ddel)` line keeps its arrow. Neither log
  holds a replacement character or invalid UTF-8.
- **PP-1118 is added, with its review.** It would store the sync record so that
  branches syncing different items no longer conflict. The item says that
  the user deferred it and that conflicts in the sync record are accepted until
  it is built.
- **PP-1123 is added.** It would move the web page fetcher to the macOS system
  resolver without weakening its address check. It has no review yet.
- **The Linear sync record** changes for these three items only.

## Context

PP-1118 and PP-1123 are deferred. Both stay drafts, and this PR starts no work
on either. PP-1118's open question on the layout is still to be decided.

- `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
- `meta/work/PP-1118-stop-sync-record-conflicts-between-branches-that-sync.md`
- `meta/work/PP-1123-web-page-fetcher-resolves-hosts-through-the-macos-system.md`

## Testing

- [x] The test that checks this repository's own documents passes:
  `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] `accelerator corpus frontmatter validate` passes for each document added
  or changed
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top
  of the stack, #390, which holds this PR's commits. Only the stack's PR
  descriptions changed after that run
- [x] Compared with #384, `last-sync.json` differs only in the PP-1104,
  PP-1118 and PP-1123 entries
- [x] A sync preview of each of the three items reports it in sync with Linear

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389,
  #383, #387 and #390 are stacked in this order on #384. This PR sits on #384
  and holds the commits below it until they merge. #390 is merged with a merge
  commit, which brings all eight to `main`.
- The review of PP-1118 keeps the draft ID in its file name, as other reviews
  written before an item's promotion do.
- The sync record is a single line, so a PR outside the stack that syncs an item
  will conflict with this one. Inside the stack the conflicts are settled: each
  PR keeps the entries from below and adds only its own.
