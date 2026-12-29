---
type: "pr-description"
id: "369"
title: "[PP-1022] Record the post-merge pull-request comparison and the user's decisions on it"
date: "2026-12-29T17:36:29+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014", "work-item:PP-1095"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/369"
pr_number: 369
tags: ["build-system", "ci", "release-guard", "measurement"]
revision: "65b7c607c1a5121a6d6fe80a24ab3bef6873760d"
repository: "accelerator"
last_updated: "2026-12-29T18:08:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the post-merge pull-request comparison and the user's decisions on it

## Summary

This PR records PP-1022's post-merge pull-request comparison, which compares the 8 qualifying pull-request runs after PR #358 merged against the 12-run fresh baseline, together with the user's five decisions of 2026-12-29 on it. Both OSes' savings land inside their predictions, and the one shortfall, PR #358's own cost in `test:unit:tasks`, whose revert the user declined, is recorded. Still open: the merge-to-prerelease comparison and the coverage criterion.

## Changes

- **Ledger, `release-guard-canary-ubuntu`**: the Post-merge comparison and Status fields now give the result. A new notes item, "Post-merge, the pull-request comparison (2026-12-29, UTC)", records:
  - the run IDs on both sides, with PR #358's own run 52288254054 left out;
  - each class's verdict. ubuntu's fast class went from 340 s to 260 s, an 80 s saving inside the predicted 61.6–95.6 s. ubuntu's slow class is too thin, with 2 runs after. macOS, judged as one class, went from 787 s to 608 s, a 179 s saving inside 10.6 s to about 258–262 s;
  - each after run's critical path and its job, and the medians per class on both sides;
  - the cause of each task regression, checked against its test counts;
  - the shortfall, in its two effects: the slower existing rust-cache rule tests and #358's own 284 added tests.

  Five dated "the user decided" lines join the design note's decisions.
- **Ledger, `release-guard-canary-macos-3`**: its Post-merge comparison and Status fields give the macOS result, and it carries the same five dated decision lines.
- **Plan**: Phase 7 Step 5 gains the pull-request comparison bullet, and its Open line now names only coverage and the merge-to-prerelease comparison. New Decision Log entries:
  - D44: the before side is the fresh baseline;
  - D45: each regressed task is judged against its test counts;
  - D46: the rust-cache test slowdown is a shortfall, and the change is kept;
  - D48: the four flagged macOS tasks outside the regression analysis are noise;
  - D49: #358's own added tests count in its shortfall.
- **Work item**: the critical-path criterion is ticked. The post-merge comparison criterion stays open on the merge-to-prerelease comparison only, and its note now carries the five dated decisions.
- **The 312 missing references**: the work item, the ledger and the plan each said all 312 were removed or renamed by ordinary commits. Each now carries a dated correction, from PP-1095's research: 16 CI-change commits dropped 304 of them, 3 ordinary commits dropped 7, and 1, a `test:unit:frontend` name, is a misread in the CI log. The coverage criterion's status is otherwise unchanged, and it still waits on PP-1095.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`, Phase 7, Step 5, D44 to D46, D48 and D49
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`

The user's decisions of 2026-12-29:

- **Decision 1, option B.** The before side is the 12-run fresh baseline, and PR #358's own run is excluded. The user signed off on the result: "the change clearly produces an improvement".
- **Decision 2, option C.** Each regressed task is checked against its test counts, from the regression analysis of 2026-12-29. A rise explained by other PRs' test growth is not a shortfall. Nor is one explained by contention or noise: `test:unit:frontend-licenses`, `deps:install:docs-playwright`, and macOS's `test:integration:hooks`, `test:integration:eval-fixtures` and `test:integration:design-automation`.
- **Decision 2b, option A.** PR #358's own slowdown of the existing rust-cache rule tests in `test:unit:tasks`, about +45 s on ubuntu and +67 s on macOS, is recorded as a shortfall. The user declined the revert, because the net effect is a large saving. Follow-up items for the unit-test optimisations are being raised.
- **The four flagged macOS tasks, option A.** `test:e2e:visualiser`, `test:integration:visualiser`, `test:unit:frontend` and `build:frontend` are noise: the same test counts on both sides, every after median inside the before range, and no PR in #359 to #366 touched them.
- **#358's own added tests, option A.** Its 284 new tests, about 21 s on ubuntu and 30 s on macOS in `test:unit:tasks`, are covered by decision 2b too: a shortfall caused by #358, with the revert declined because of the net saving. The record names both effects. PP-1106, "Parse each task module once in the rust-cache rule analysis", is the follow-up that speeds up both.

## Testing

- [x] `mise run fix && mise run check` exit 0.
- [x] `mise run test:unit:tasks --filter "experiment_ledger or ledger"` passes (40 tests), so the ledger parser still reads the ledger.
- [x] The critical-path figures come from each run's `measure:ci-run` record, built from the saved copies with no API requests. The before side's per-run figures match those already in the ledger's fresh-baseline item.
- [x] The test counts for the four macOS tasks the regression analysis did not cover were read from the same saved logs. Each count is the same on both sides: `test:e2e:visualiser` 355, `test:integration:visualiser` 146, `test:unit:frontend` 2,723, and `build:frontend`, which runs no tests.
- [x] The first review's findings are answered in a follow-up commit: macOS `frontend-licenses` is added, #358's own added-test time is split out, the range claim and the 94 s breakdown are corrected, the closure wording now names the pending readings, the PP-1095 research is cited by path, D41's correction moves to a new entry, D47, and the work item's note is restructured so that it renders correctly.

## Notes for Reviewers

- **The two readings that waited on the user are now decided** (see Context). The four macOS tasks moved by 225.4 → 255.6 s (`test:e2e:visualiser`), 210.3 → 229.2 s (`test:integration:visualiser`), 79.7 → 86.7 s (`test:unit:frontend`) and 35.8 → 41.0 s (`build:frontend`). No criterion is ticked by them: the post-merge comparison criterion stays open on the merge-to-prerelease comparison.
- **The regression analysis is not committed.** The ledger item carries its figures.
- **The merge-to-prerelease comparison is still open.** It needs 8 qualifying `main` runs after the merge that each cut a prerelease, and only 3 have so far. Only the 22 s falsifier over those three, which does not fire, has been judged.
- **The macOS saving has two medians.** The 179 s saving uses `measure:compare-ci`'s before median of 787 s, which includes 51610570646's cold-restore job. Leaving that job out, as the fresh baseline's medians do, gives 781 s and a 173 s saving. Both are inside the prediction.
- PP-1106 is the follow-up named for #358's shortfall. Any other unit-test optimisation items are still named without keys, which will be added once they are raised.
