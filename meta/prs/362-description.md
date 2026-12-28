---
type: "pr-description"
id: "362"
title: "[PP-1022] Record the coverage and asset-scan decisions"
date: "2026-12-28T19:24:27+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014", "work-item:PP-1049", "work-item:PP-1095", "work-item:PP-1096"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/362"
pr_number: 362
tags: ["build-system", "ci", "release-guard", "gate-change"]
revision: "82156fcbe7e5406f74de13f5613ec660c5df0cad"
repository: "accelerator"
last_updated: "2026-12-28T22:06:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the coverage and asset-scan decisions

## Summary

PR #359 left two PP-1022 questions for the user: what to do about the
references `measure:check-coverage` reported missing, and whether the
stand-in evidence for the asset-scan criterion was enough. This PR
records the user's three decisions (option A each time), and the
user's acceptance of the ledger convention change the first needs. It
amends the merged gate change entry with PR #358's own 8 renames,
raises PP-1095 for the 312 references ordinary commits removed or
renamed, ticks the asset-scan criterion on the accepted evidence, and
raises PP-1096 so the scan itself provides that evidence next time. The PR changes only
records under `meta/` and the Linear sync state. No code changes.

## Changes

- **Ledger, gate change entry for `test:integration:release-guard`**:
  the 8 references PR #358 renamed, 4 per OS, are now listed as
  replacements. These are `test_release.py`'s
  `TestPrereleasePrepare`/`TestReleasePrepare::test_asserts_the_staged_launchers_were_built_from_head`
  and `test_build.py`'s
  `TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[cli]`
  and `[server]`. A dated note above the entry says it was amended
  after the merge, and why: the tool refuses a rename at a CI change as
  ordinary, so only the gate change entry can account for it. The
  ledger's introduction now allows exactly this: one dated amendment note
  above the fields of a gate change entry amended after its PR merged.
  The user accepted this convention change on 2026-12-28.
- **Ledger, decisions and `release-guard-canary-ubuntu`'s notes**:
  four dated decision entries: the three decisions and the acceptance
  of the convention change. The coverage note now gives the
  post-amendment result (`Coverage: lost`, 312 missing references, none
  in the release-guard lane or from PR #358). The asset-scan note
  records the user's acceptance.
- **Plan**: decisions D40 (amend the entry), D41 (move the 312 to their
  own item) and D42 (accept the stand-in evidence), each with the
  alternatives that were rejected, its cost and where it is enforced.
- **Work item PP-1022**: the asset-scan criterion is ticked as met on
  stand-in evidence. The `measure:check-coverage` criterion stays open,
  now waiting on PP-1095. PP-1095 is added to `blocked_by` and PP-1096
  to `relates_to`, and the dependency lists are updated to match.
- **New work item PP-1095** (task, high): account for the 312 baseline
  references ordinary commits removed or renamed since `5682cc35`. It
  can either record them in the repository or move the coverage
  baseline forward, so the tool can report `holds` without per-run
  `--removed`/`--renamed` arguments. The user left that choice open.
  It must keep PP-1049's guarantee that a CI change's removal is still
  reported. That guarantee also covers the window a baseline move skips,
  and a recorded removal whose commit is a CI change. The item does not
  yet assume that every one of the 312 removing commits is ordinary.
- **New work item PP-1096** (task, medium): make
  `_assert_no_test_loopback` print each asset it checks when it passes,
  and also scan the 4 attached visualiser servers. Until it lands, any
  crate adopting the test-loopback seam must first be in the scan's set.
- **`.accelerator/state/integrations/linear/last-sync.json`**: entries
  for PP-1095 and PP-1096, and PP-1022's entry refreshed. No other item
  entry changes.
- **Review**: `meta/reviews/prs/362-review-1.md` records the first
  review, and its findings are answered in the records above.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`
  (D40 to D42)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Follows PR #359, which recorded the post-merge evidence and left
  these decisions open. The gate change is PR #358, merged as
  `d66ee540`.

## Testing

- [x] `measure:check-coverage` re-run over runs 52288254054/1,
      52295065038/3 and 52339719958/1 against this branch's ledger
      reports `Coverage: lost` with 312 missing references, and 0
      missing checks, fallen lane counts, malformed entries and runs
      not read. The 312 are
      155 `test:unit:tasks` on each OS, 1 `test:integration:pup` and 1
      `test:unit:frontend`. None is in the release-guard lane or among
      #358's 8 renames, so the amended entry accounts for those 8.
- [x] `last-sync.json` against `main` after PRs #360 and #361: 498
      item entries before and 500 after. No entry is lost, PP-1095 and
      PP-1096 are added, and only PP-1022's entry changes.
- [x] `mise run fix && mise run check` exit 0, and `fix` changes
      nothing.

## Notes for Reviewers

- The gate change entry is edited after its PR merged. This is
  deliberate (D40), the dated note makes it visible, and the user
  accepted the convention that allows the note. The
  alternative was to pass the 8 as `--renamed` on every coverage run.
- PP-1022's coverage criterion is still open. With this PR it waits
  only on PP-1095 and on a pull-request run on a post-merge base.
- The asset-scan criterion is ticked although the log still cannot show
  the scan over each asset. The user accepted that gap on purpose, and
  PP-1096 is there to close it.
