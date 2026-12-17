---
type: "pr-description"
id: "303"
title: "[PP-1014] Research CI speed and plan the epic for fast, trustworthy CI feedback"
date: "2026-12-17T09:15:09+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1014"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-953", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/303"
pr_number: 303
tags: ["build-system", "ci", "performance", "work-items", "research", "linear"]
revision: "66fa4e7de0daea6f40760beec39426ea9b9c1ce6"
repository: "accelerator"
last_updated: "2026-12-17T09:15:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1014] Research CI speed and plan the epic for fast, trustworthy CI feedback

## Summary

PP-1014 took over PP-953's unmet CI target: no pull-request job longer
than 12 minutes. This PR delivers the research that measured the whole
pipeline, from pull request to release, and reshapes PP-1014 around it.
PP-1014 is now an epic with staged targets, the tooling to measure changes
against them, and an improvement loop that agents can run. Its 29
workstreams are extracted as skeleton children and synced to Linear as
PP-1015 to PP-1043. The PR contains no code changes.

## Changes

- **Codebase research**
  (`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`).
  It maps the pipeline and records where the time goes. Key findings:
  - A pull request waits about 37 minutes for `CI passed` when it runs
    alone, and `release-guard`'s two LTO builds set the integration jobs'
    length.
  - `macos-latest` assigns 3 or 5 CPUs, and macOS integration takes a
    median of 30.7 minutes on 3 CPUs against 12.1 on 5.
  - The rust-cache key ignores `[profile.*]`. Every pull request based on
    `main` restores a full match and then recompiles 120–670 third-party
    crates per lane. The research proves this cause.
  - Merge to prerelease takes about 2h19m, most of it a serial four-target
    cross-compile. 7 of 29 recent prereleases failed because `main` moved
    during the run.
  - The research also weighs each suite's cost against what it has caught,
    and ranks 19 candidate improvements. An appendix lists the reference
    runs that later measurements are checked against.
- **The epic, reshaped** (`meta/work/PP-1014-…`, renamed from
  `PP-1014-bring-every-pull-request-ci-job-under-12-minutes.md`). It is
  now "Get fast, trustworthy CI feedback across the whole pipeline". It
  defines:
  - pull-request targets in three stages: about 12, 8 and 3–5 minutes,
    all by execution time on 3-CPU macOS runners
  - a merge-to-prerelease target under 20 minutes, and a recorded release
    estimate
  - confidence principles: every gate change is the user's decision
  - a CI timing tool, an experiment harness on `ci-experiment/**`, a
    decision rule and an experiment ledger
  - one bounded improvement loop per stage, with guardrails, a budget and
    stopping rules
- **Three review passes** (`meta/reviews/work/PP-1014-…-review-1.md`).
  The verdict moved from REVISE to COMMENT. The user settled the
  escalations, including a noise-aware regression rule.
- **29 skeleton children.** Each child is one workstream, with the
  research's dependency edges as `blocks`/`blocked_by` and its refinement
  notes. Each child is ready for `/refine-work-item`. They are grouped
  under the epic as follows:
  - tooling: PP-1015, PP-1020, PP-1027 and PP-1029
  - stage 1: PP-1017, PP-1021, PP-1022, PP-1024, PP-1028, PP-1030,
    PP-1034, PP-1038, PP-1039, PP-1041 and PP-1043
  - stage 2: PP-1016, PP-1025, PP-1031 and PP-1040
  - stage 3: PP-1018, PP-1032 and PP-1037
  - merge to release: PP-1019, PP-1023, PP-1026, PP-1033, PP-1035,
    PP-1036 and PP-1042
- **PR #301's merge recorded.** The release secrets now live only in the
  main-only `publish` environment. The epic records that precondition as
  met, with one prerelease after the deletion as the final confirmation,
  and five children no longer list #301 as a blocker.
- **Linear sync.** The sync promoted each draft to a Linear issue and
  retired its `draft-` ID across `meta/` into `aliases`. It pushed
  PP-1014's new title and body, and PP-953's done status and link to
  PP-1014. `.accelerator/state/integrations/linear/last-sync.json` records
  the new state.

## Context

- Work item: PP-1014 (epic). Source: PP-953, which met its local target
  and handed over its CI criterion.
- Research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`.
- PR #301 moved the release secrets to the `publish` environment, a
  precondition for agents to experiment freely.

## Testing

- [x] `accelerator corpus frontmatter validate` passes on the whole
      corpus.
- [x] No reference to the 29 retired `draft-` IDs remains in the
      repository outside `aliases`, and no Linear issue body carries one.
- [x] A targeted `accelerator work sync --preview` over PP-1014, PP-953
      and the 29 children reports all 31 in sync.
- [x] `mise run lint:corpus-identity:check` exits 0.
- [x] `mise run check` exits 0.

## Notes for Reviewers

- **The sync was targeted.** A whole-corpus preview also wanted to push
  PP-1011, PP-123, PP-891, PP-943, PP-958, PP-961 and PP-962, and to pull
  PP-1002. Those edits already sit on `main` or in Linear and are unrelated
  to this work, so they are left for a separate sync.
- **Two corrective pushes.** Promoting the drafts one at a time rewrote
  references in children whose issues had already been created. A second,
  targeted sync pushed 15 of them again so that Linear's bodies name PP IDs.
- **Open questions are for the user.** The epic lists them: the agent
  budget, the cache plan, the version-stamp design, which gate changes to
  propose first, and the Actions budget.
- **The Actions budget blocks every cache-writing workstream.** At the
  current rate it runs out between 22 and 28 December, after which the
  Actions cache becomes read-only.
