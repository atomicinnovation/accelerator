---
type: "pr-description"
id: "330"
title: "[PP-1015] Record the harness's live A/A checks and close the work item"
date: "2026-12-23T01:25:07+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1015"
parent: "work-item:PP-1015"
relates_to: ["work-item:PP-1014", "work-item:PP-1043", "work-item:PP-1052", "work-item:PP-1060", "work-item:PP-1061"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/330"
pr_number: 330
tags: ["build-system", "ci", "experiments"]
revision: "021ec04783065996e8edc000fa0d9b31bc8a1188"
repository: "accelerator"
last_updated: "2026-12-23T01:39:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1015] Record the harness's live A/A checks and close the work item

## Summary

The CI experiment harness merged in #316, #320 and #322, with PP-1052's
fix in #325, but PP-1015 stayed open until its Phase 9 live checks ran
against the real repository. They have now run. This PR records them as
the ledger's first iteration, `aa3-check-cli`, marks the plan and its
validation done, and closes the work item. It changes no code: only
`meta/` documents and the Linear sync state.

## Changes

- **Ledger** (`meta/measurements/PP-1014-experiment-ledger.md`): adds the
  A/A iteration `aa3-check-cli`, with run IDs per arm and, in notes after
  its fields, steps 1–10 of Phase 9. The preamble and the Iteration
  template now allow such notes after an Iteration entry's fields, and no
  other kind's entry carries text outside its fields:
  - steps 1–7 and 9 were observed on 2026-12-21. The A/A arms are runs
    50869219661 (baseline) and 50869223385 (candidate), and the top-up is
    run 50872900408. Step 6, the changed step, used runs 50871088433 and
    50871087817. Step 7, a direct push granting `actions: write`, is run
    50873464441.
  - step 8, a direct push refused by the gate while a pull-request run had
    real macOS jobs queued or running, was observed on 2026-12-22 in run
    50948930316. The gate failed naming `REAL_MACOS_JOB` and the
    repetition was skipped. A repetition skipped behind a failed gate
    keeps its unexpanded matrix name, `<slug> / <arm> / ${{ matrix.os }}
    / rep ${{ matrix.rep }}`, so the job-name criterion is evidenced for
    repetitions that ran.
  - step 10, opt-in saving, is deferred. D89 refuses a saving push
    unless cache usage plus the 20 × 10^9-byte quota is within the 250 GB
    limit. On 2026-12-23 the usage was 266,683,214,668 bytes, so about
    36.7 × 10^9 bytes must be freed first, and this check moves to the
    first of PP-1017, PP-1016 or PP-1028 to opt in to saving.
  - the decision is **rejected**. `measure:compare-ci` judged the A/A
    candidate "within noise", with or without the top-up, so no false
    acceptance was observed in this one A/A sample. The candidate's job
    median was 15 s below the baseline's (79 against 94 s), a gap the
    rule judged noise.
  - the ledger also records the two earlier failed-closed attempts
    (`aa-check-cli` and `aa2-check-cli`), which #320 and #322 fixed.
- **Top-up double count**: the corrected explanation of step 5's
  over-count is recorded. A stray `@git` bookmark was left by a race with
  another jj process, not by a plain push, so the attempt was counted
  twice. The fix is PP-1052
  (#325).
- **Plan** (`meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`): status `done`. Step 1's
  duplicated account of the second failed attempt is merged into one,
  Phase 9's verification boxes are ticked, and two decisions are added:
  D98 (the fresh `aa3-*` slugs) and D99 (the A/A is judged on the figure
  `job:aa3-check-cli / ubuntu-latest`).
- **Validation** (`meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md`): result goes from
  `partial` to `pass`, with a table of Phase 9 by step and run ID, and
  the earlier report's verification and mutation results carried
  forward.
- **Work item** (`meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`): status `done`. Each live
  acceptance criterion gets its evidence from the ledger. The opt-in
  saving criterion stays open, owned by step 10's deferral.
- **Linear sync state**
  (`.accelerator/state/integrations/linear/last-sync.json`): records the
  pushes of PP-1015, PP-1060 and PP-1061.

## Context

- Work item: `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`
- Plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- Validation:
  `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md`
- Earlier PRs: #316, #320, #322 (harness), #325 (PP-1052)

## Testing

- [x] Bare `mise run` (full local CI mirror) exited 0 on 2026-12-23 after
      steps 1–9 were recorded
- [x] Each Phase 9 step 1–9 was observed live, and the ledger cites its
      run IDs
- [ ] Step 10 (opt-in saving) is deferred to the first of PP-1017,
      PP-1016 or PP-1028 to save

## Notes for Reviewers

- **A further harness defect, not part of this PR.** The E1 spike
  (PP-1043) found that a repetition that never ran is counted as landed.
  Its follow-up is PP-1062, and it does not reopen PP-1015. It affects
  how many repetitions a later top-up pushes, not any Phase 9 observation
  recorded here.
- **Ledger merge conflict expected.** PP-1043's own branch also edits
  `meta/measurements/PP-1014-experiment-ledger.md`. Whichever of the two
  merges second should resolve that file by keeping both sides' entries.
- The stack includes a merge of `main`, which adds no changes of its own.
