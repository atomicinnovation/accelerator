---
type: "pr-description"
id: "406"
title: "Bring the work items of merged pull requests up to date"
date: "2026-12-31T16:04:03+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1080", "work-item:PP-1083", "work-item:PP-1096", "work-item:PP-1107", "work-item:PP-1114", "work-item:PP-1126", "work-item:PP-1130", "work-item:PP-1133", "work-item:PP-1134", "work-item:PP-1136"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/406"
pr_number: 406
tags: ["work-management"]
revision: "c44e59ba830057c21163bed919e8c744a91c2777"
repository: "accelerator"
last_updated: "2026-12-31T16:04:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Bring the work items of merged pull requests up to date

## Summary

This pull request holds records only. It ticks the criteria that CI runs have
now proved, closes the three items with nothing left open, and writes down what
the others still need. No code, workflow or skill changes.

## Changes

| Item | Status | Recorded | Still open |
|---|---|---|---|
| PP-1096 | in progress → done | The scan names all 48 attached binaries in `v1.24.0-pre.155` | Nothing |
| PP-1133 | ready → done | `CI passed`, both systems on `main`, and the hold on `prerelease` | Nothing |
| PP-1136 | ready → done | Every criterion was already ticked when #403 merged | Nothing |
| PP-1126 | ready | The pull request's run, the `main`-only jobs and the first fresh `prerelease` install | Two more `prerelease` install times |
| PP-1080 | in progress | The 20 macOS jobs after #354, the tests that name each phase, and `mise run` | The cause of the two original timeouts, and the two criteria that depend on it |
| PP-1114 | ready | Two older failures in its table, and 4 of its 20 jobs after the merge | 16 more macOS jobs |
| PP-1107 | ready | 5 passing CI jobs per system and 4 of 5 fast Ubuntu jobs on the final code | 20 local runs, one fast Ubuntu job, and the 20 jobs per system after the merge |
| PP-1083 | in progress | The candidate re-run criterion does not apply | The criterion on `--continue-on-error` |

It also adds records that were waiting:

- **PP-1134, new, draft.** The visualiser changes a work item's status without
  the file lock that the commands take, so one write can replace another.
- **PP-1130** now names PP-1131 as its companion.
- **The reviews of #394 and #395.**
- **The Linear sync record.** `last-sync.json` changes in commits of its own. It
  gains the entry of PP-1134 and updates those of PP-1130 and the eight items
  above.

## Context

Each tick has its evidence beside it, with run and job numbers. These are the
runs that prove most of it:

| Run | What it is | Proves |
|---|---|---|
| 52837570202 | `main`, published `v1.24.0-pre.155` | PP-1096; PP-1126's fresh install |
| 52829997559 | `main`, the merge of #396 | PP-1126's jobs that a pull request does not start |
| 52825131176 | #396's last run | PP-1126's pull-request criterion; PP-1133's `CI passed` |
| 52815306960 | `main`, the merge of #375 | PP-1133's six test jobs |

## Testing

- [x] The run and job results were read from GitHub, and the counts from the job
  logs
- [x] The corpus test passes:
  `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] Frontmatter validation passes for each changed document
- [x] `mise run fix` and `mise run check` exit 0
- [x] The sync was previewed first. It showed eight updates, no creation and no
  conflict, and then did exactly that
- [x] The sync record differs from `main` in those ten entries only

The full `mise run` was not run, because only records change.

## Notes for Reviewers

- PP-1083's criterion is ticked as not applicable, as PP-1095 does. Its
  Dependencies section already said so: no record of task sources exists.
- PP-1080's 20 jobs are those of pull requests and `main`. Ten CI experiment
  jobs ran in the same window and passed too.
- PP-1133's proof that a failed job fails `CI passed` comes from a branch that
  changes the workflow. Its `ci-passed` job is the same as on `main`.
- PP-1135 and PP-1138 stay as they are until the next prerelease.
- Another pull request that also changes `last-sync.json` will conflict with
  this one. PP-1118 covers that.
