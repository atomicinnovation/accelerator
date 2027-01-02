---
type: "pr-description"
id: "439"
title: "Close PP-1034 and PP-1113, and make PP-1017 ready"
date: "2027-01-02T13:23:55+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1014", "work-item:PP-1017", "work-item:PP-1034", "work-item:PP-1113", "work-item:PP-1129"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/439"
pr_number: 439
tags: ["work-management"]
revision: "795937c0ec6c161d68f30cb9a6c851d9a4eb5dbe"
repository: "accelerator"
last_updated: "2027-01-02T13:23:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Close PP-1034 and PP-1113, and make PP-1017 ready

## Summary

Records only. Two items of the CI programme are closed, and one is refreshed and ready to plan.

## Changes

| Item | Status | Why |
|---|---|---|
| PP-1113 | in progress → done | #438 merged its last phases, and every criterion holds. The plan and its validation now list the proof from CI |
| PP-1034 | draft → abandoned | The user closed it on 2 January 2027 without the probe |
| PP-1017 | draft → ready | Measured again on 2 January 2027, reviewed, and its requirements brought up to date |

- **Why PP-1034 is closed:** only 6 of 529 macOS jobs had 5 processors, and GitHub documents 3 for every free arm64 label. Look again only if GitHub documents 5 for a free label. Its criteria stay open, because nothing was measured on another label.
- **PP-1014 and PP-1129** named PP-1034 as open work and now say that it is closed.
- **The Linear sync record** of PP-1113, PP-1017 and PP-1034.

## Testing

- [x] `mise run check` exits 0
- [x] The sync was previewed first. It showed these three items and no conflict, and then did exactly that
- [ ] This pull request's CI

## Notes for Reviewers

- **One criterion of PP-1113 changed.** A test daemon that starts without the supervisor may now take 10 s instead of 6 s to start, also in the converted cases. The user allowed this on 2 January 2027.
- **PP-1014 and PP-1129 are not synced to Linear yet.** Their new lines go with their next sync.
