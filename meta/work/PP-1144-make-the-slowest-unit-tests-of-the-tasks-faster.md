---
type: "work-item"
id: "PP-1144"
external_id: "PP-1144"
aliases: ["draft-k5xfvy"]
title: "Make the slowest unit tests of the tasks faster"
date: "2027-01-01T11:39:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1141"]
tags: ["performance", "testing", "build-system"]
last_updated: "2027-01-01T11:39:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1144: Make the slowest unit tests of the tasks faster

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

The lane `test:unit:tasks` takes about 576 s on hosted Ubuntu and 898 s on
hosted macOS, and it is the last lane to end in the hosted unit-test jobs. Five
of its 416 test files take almost half of that time, mostly for work that they
repeat. Do that work once, and weaken no test.

## Context

- PP-1141 made every test of the lane cost the same. What is left is the cost
  of the tests themselves.
- After the other lanes of the job have ended, this lane runs on alone for 93
  to 147 s on Ubuntu and 123 to 203 s on macOS. A faster lane therefore
  shortens the job.
- These files cost the most, as the median of several hosted runs in seconds:

  | Test file | Ubuntu | macOS | Repeated work |
  | --- | --- | --- | --- |
  | `ci_experiment/test_push.py` | 146 | 159 | writes and parses the same workflows and modules |
  | `baseline_coverage/test_named_commit_judgement.py` | 30 | 90 | builds the same small jj and git repositories |
  | `ci_experiment/test_vcs.py` | 27 | 91 | builds the same jj repository and its origin |
  | `test_rust_cache_workflow.py` | 29 | 39 | walks the same syntax trees |
  | `test_mise.py` | 20 | 22 | starts pytest 12 times |

## Requirements

- Write experiment workflows through libyaml, and through PyYAML's Python
  dumper where the C extension is missing. The text of every workflow that is
  committed or generated stays the same to the byte.
- Parse each module of the experiment gate once per text, not once per push.
- Let the simulated repository of the push tests write each workflow once.
- Build each jj and git repository that the named-commit tests and the
  experiment tests start from once per test session and worker. Give each test
  a private copy.
- Walk the syntax tree of each task module once per analysis.
- Weaken, skip, rename, retry or deselect no test.

Out of scope: `mac_vm/test_keeper.py`, `test_mise.py` (see the notes), and
running the lane with several workers.

## Acceptance Criteria

- [ ] Given the lane before and after the change, when its tests are collected,
  then every id from before is still there, and every new id belongs to a test
  added by this change.
- [ ] Given every committed workflow and a generated workflow for every job that
  an experiment can repeat, when both dumpers write it, then the texts are
  equal, shown by a test.
- [ ] Given PyYAML without its C extension, then the Python dumper is used,
  shown by a test.
- [ ] Given a copied repository whose template is deleted, when a test reads it,
  commits to it or pushes from it, then that works, shown by a test for jj and
  for git.
- [ ] Given work in a copied repository, then the files of its template stay the
  same, shown by a test.
- [ ] Given the changed test files, when they run 20 times in a row and once with
  `-n 2`, then every test passes.
- [ ] Given each changed test file and the lane, measured once before and once
  after on the same Mac, then both times are recorded with the machine's load.
- [ ] Given the change, when `mise run fix`, `mise run check` and the bare
  `mise run` run, then each exits 0 and `mise run fix` changes nothing.
- [ ] Given the first three `main` runs after the merge and the last three
  before it, when the median time of the lane is compared, then it is at least
  60 s shorter on hosted Ubuntu and 120 s shorter on hosted macOS.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none.

## Assumptions

- No test needs a repository whose commit ids differ from those of another test.

## Technical Notes

- A commit made by jj waits for the disk, so the repository tests lose more time
  to waiting than to computing. This is why they cost so much more on macOS.

- The filter examples of `test_mise.py` stay as they are. Twelve collections
  in one pytest process took 21.8 s against 21.4 s apart, and two of them
  failed: the folders `entrypoint` and `hooks` clash with modules loaded
  before. One collection with all expressions joined would be weaker, because
  the example of one lane could select a test of another.

## Drafting Notes

- One item for all measures, because each is small and all are in one lane.
- The last criterion needs hosted runs of `main`, so it stays open until the
  change is merged. Its limits are careful guesses: about a third of the time
  of the files that change.

## References

- Related: PP-1141, which ended the growth of each test's cost.
