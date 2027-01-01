---
type: "pr-description"
id: "430"
title: "Mark PP-891 and PP-995 done now that both have merged"
date: "2027-01-01T18:44:40+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-891", "work-item:PP-995"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/430"
pr_number: 430
tags: ["work-management"]
revision: "1083ed040bd3dd88e8777181ef9d30af1a444af5"
repository: "accelerator"
last_updated: "2027-01-01T18:44:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Mark PP-891 and PP-995 done now that both have merged

## Summary

The work of PP-891 and PP-995 is on `main`, but their records still said
`in-progress` and `ready`. This pull request sets both to `done`. It changes
records only.

## Changes

| Item | Status | Merged in |
|---|---|---|
| PP-891, tier DOI links by venue | in progress → done | #258, 10 December |
| PP-995, Sources parser in the research crate | ready → done | #262, 29 December |

In each item, the `status` field and the status line in the body change.

## Context

Both items belong to the topic research epic, PP-22. PP-995 is a child of
PP-868, whose other seven children are in the stack from #265 to #311.

## Testing

- [x] All 59 criteria of PP-891 were already ticked on `main`
- [x] A trial merge of PP-995's file with the version in #304 has no conflict
- [ ] `mise run check`: still running when this description was written
- [ ] This pull request's CI

## Notes for Reviewers

- **PP-995's 45 criteria stay unticked here.** #304 ticks them and adds the
  closing note.
- **Linear is not updated.** Neither item was synced, so the sync record does
  not change.

https://claude.ai/code/session_01HEhrwWGG3zQxRR22DUNayi
