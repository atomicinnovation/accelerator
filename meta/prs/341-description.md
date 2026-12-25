---
type: "pr-description"
id: "341"
title: "Record Linear pushes for PP-1046, PP-1066 and PP-1033 and promote PP-1071"
date: "2026-12-25T11:18:26+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1046", "work-item:PP-1066", "work-item:PP-1033", "work-item:PP-1071"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/341"
pr_number: 341
tags: ["work-items", "linear-sync"]
revision: "1fca2b081112d7be06e67df6f09d47b87acecae7"
repository: "accelerator"
last_updated: "2026-12-25T11:18:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record Linear pushes for PP-1046, PP-1066 and PP-1033 and promote PP-1071

## Summary

Records the sync baseline after PP-1046, PP-1066 and PP-1033 were pushed
to Linear, and after the draft `draft-2nxrgt` was created in Linear as
PP-1071. The syncs ran after PRs #339 and #340 had merged, so the baseline
they wrote lands in its own PR.

## Changes

- `last-sync.json` holds new entries for PP-1046, PP-1066 and PP-1033, and
  a first entry for PP-1071.
- The draft is renamed to
  `meta/work/PP-1071-tidy-the-release-estimate-s-structural-seams.md`. Its
  id is now `PP-1071`, with `external_id: "PP-1071"` and the old draft id
  kept in `aliases`.
- `meta/prs/340-description.md` names the follow-up by its new id.

No other entry changed, and no code did.

## Testing

- [x] `mise run build-system:check` passes.
- [x] `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
  passes.
- [x] The commit was rebased onto `main` after PR #336 merged.
  `last-sync.json` was merged by item, and no item entry from either side
  was lost.
