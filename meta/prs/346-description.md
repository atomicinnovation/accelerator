---
type: "pr-description"
id: "346"
title: "[draft-g3rqsw] Record the runner speed classifying measure search and hand it to a follow-up"
date: "2026-12-26T19:36:36+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1075"
parent: "work-item:PP-1075"
relates_to: ["work-item:PP-1076", "work-item:PP-1077", "work-item:PP-1063", "work-item:PP-1022", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/346"
pr_number: 346
tags: ["build-system", "ci", "measurement", "speed-classes"]
revision: "6737da25b228e5e497b7251d1e371ec217fce947"
repository: "accelerator"
last_updated: "2026-12-26T19:36:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-g3rqsw] Record the runner speed classifying measure search and hand it to a follow-up

## Summary

E1's re-run showed that PP-1063's ubuntu speed classes, placed on the
probe's single-core part, can falsely reject a candidate on tasks it cannot
affect: inside the fast class the candidate drew runners about 7% slower at
multi-core work. This work item searched, offline, for a classifying measure
built from figures the record already holds that would stop that rejection
while still catching a real regression. **No candidate qualifies**, so the PR
takes the item's negative path. It records the search in the experiment
ledger, adds a one-sentence README pointer, hands the search to a follow-up
work item, and closes the item as done. No production code and no
calibration change.

## Changes

- **Experiment ledger**: a new "Classifying measure search" kind, with its
  template and a "Classifying measure searches" section. The entry for this
  search records:
  - the calibration in force (sha256 `f2f1c4db…`, single-core, 0.0045 s);
  - the source runs;
  - the selection criteria S1–S4, and how a criterion that could not be
    judged is recorded;
  - a table of all eleven candidates (K0–K7 on PP-1063's grouping, G1–G3
    regrouped), each with the criteria it failed;
  - the outcome and its cause;
  - a self-contained reproduction, valid until about 2027-03-24;
  - the follow-up.
- **Ledger structure tests** (`tests/unit/tasks/test_experiment_ledger.py`),
  written and seen failing first. They pin the new kind's eight fields, in
  the template and in every entry, its section's position, the opening
  paragraph naming the kind, a `fails` column the template names, a
  non-empty `fails` cell in every full-width candidate row that agrees
  with the heading's outcome, and the README pointer naming an entry's
  heading.
- **`tasks/README.md`**: five added lines, ending the classifying part's
  paragraph, that point at the ledger entry by its heading,
  `ubuntu against speed-calibration-ubuntu-2`, which names no work item. No other file under `tasks/`
  changes, and the calibration file's sha256 is unchanged.
- **Follow-up PP-1076**: a story under PP-1014. It owns making ubuntu
  speed classes separate multi-core differences of a few percent. It may
  change the probe, its record or the grouping, within a stated time-box
  and run budget, before the saved copies expire. It was reviewed over
  three passes, from REVISE to COMMENT.
- **Work items**:
  - PP-1075 is done and no longer blocks PP-1022;
  - PP-1014's "Tooling and preconditions" list carries both items;
  - PP-1065 and PP-1068 name the follow-up as the item that may change the
    ubuntu calibration.
- **Process artefacts**: the work item's reviews, the codebase research
  (whose appendices hold the evaluation script and its expected output),
  the plan and its review, and the validation report.

## Context

- Work item: `meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`
- Plan: `meta/plans/2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on.md`
  (Path A, Decision Log D1–D5)
- Research: `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`
- Follow-up: `meta/work/PP-1076-make-the-runner-speed-probe-separate-multi-core-speed.md`

**Why no candidate qualifies.** Every candidate whose calibration holds
still names pre-lane tasks (`build:server:dev`, `build:cli:fixture-size`)
in a judged class. The rest fail separation. The cause is the probe's
repeat spread, not the choice of measure:

- the smallest all-core guard band the record allows is 0.0263 s;
- between 0.6901 and 0.8234 s the calibration's all-core figures have no
  gap above twice that band;
- the E1 arms' fast-class all-core medians, 0.7328 and 0.7847 s, both lie
  in that range.

**PP-1022.** By the user's decision of 2026-12-26, the follow-up does not
block PP-1022, and PP-1022's own item is not edited here, because another
workspace owns it. Until the follow-up lands, speed classes cannot reliably
judge differences under about 10%. PP-1022's design note should say so,
alongside its expected saving: about 30%, or 100–130 s per ubuntu run in
the without-lane experiment, accepted in both classes, which is far larger.

## Testing

- [x] Offline evaluation re-run from the research appendices and diffed
      against the committed expected output. The in-force control (K0) was
      diffed first, then the whole output; both were identical. The run
      made no request (offline read, read-only copy source, no transport).
- [x] `mise run test:unit:tasks --filter experiment_ledger`: 30 passed
      (6 failed before the ledger change; after review, 2 more failed
      before the template and README changes).
- [x] `mise run build-system:check` and `mise run check` exit 0.
- [x] `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
      exits 0.
- [x] Bare `mise run` exits 0.
- [x] The calibration file's sha256 is unchanged, and the only change under
      `tasks/` is the README pointer, which adds lines and removes none.
- [ ] Linear promotion: `linear.token_cmd` timed out on every try, so
      draft-g3rqsw, draft-awnxed and draft-t7whcn are still drafts
      (promoted on 2026-12-27 to PP-1075, PP-1076 and PP-1077). Run
      `accelerator work sync --push-only --target <id>` (preview first)
      for each, then for PP-1014, PP-1065 and PP-1068.

## Notes for Reviewers

- Promotion rewrites a draft's ID only under the document type
  directories (`meta/work`, `meta/plans`, the research and review
  directories and so on), not in `meta/measurements/` or `tasks/`. So the
  ledger heading and the README pointer name no work item: the entry is
  `ubuntu against speed-calibration-ubuntu-2`. The entry's Work item and
  Follow-up fields still name `draft-g3rqsw` and `draft-awnxed` with
  their titles. Promotion keeps a draft's ID in the promoted item's
  `aliases`, so those IDs still resolve. draft-t7whcn records the
  narrow rewrite scope as a bug.
- The ledger's reproduction pins commit `94d7a120` on `main` (the merge
  of PR #344). The search ran on a change that added only documents under
  `meta/` to it, so no edit is needed after merge.
- The plan's design-time decisions are relabelled P1–P11 under "Planning
  Decisions". This frees "Decision Log" for implement-plan's log, which
  is the plan's last section.
