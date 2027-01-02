---
type: "work-item"
id: "PP-1144"
external_id: "PP-1144"
aliases: ["draft-k5xfvy"]
title: "Make the slowest unit tests of the tasks faster"
date: "2027-01-01T11:39:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "review"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1141"]
tags: ["performance", "testing", "build-system"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1144: Make the slowest unit tests of the tasks faster

**Kind**: Task
**Status**: Review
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
- Parse each YAML text of the experiment tests once, and give each reader a copy
  of its own.
- Keep the record of API requests in memory in the simulated world of the push
  tests. Production keeps its file, its lock and its atomic replacement.
- Read the files of the running experiment harness once in the experiment tests.
- Build the repositories of `build_measurement/test_history.py` from the same
  templates.
- Weaken, skip, rename, retry or deselect no test.

Out of scope: `mac_vm/test_keeper.py`, `test_mise.py` (see the notes), and
running the lane with several workers.

## Acceptance Criteria

- [x] Given the lane before and after the change, when its tests are collected,
  then every id from before is still there, and every new id belongs to a test
  added by this change.
- [x] Given every committed workflow and a generated workflow for every job that
  an experiment can repeat, when both dumpers write it, then the texts are
  equal, shown by a test.
- [x] Given PyYAML without its C extension, then the Python dumper is used,
  shown by a test.
- [x] Given a copied repository whose template is deleted, when a test reads it,
  commits to it or pushes from it, then that works, shown by a test for jj and
  for git.
- [x] Given work in a copied repository, then the files of its template stay the
  same, shown by a test.
- [x] Given every committed workflow and a generated workflow for every job that
  an experiment can repeat, when the experiment tests read it a second time,
  then they get what a fresh parse gives, and a change by one reader reaches no
  other, shown by tests.
- [x] Given a whole push on the real request file while another process reserves
  requests in it, then the file counts every request of both, shown by a test.
- [x] Given the changed test files, when they run 20 times in a row and once with
  `-n 2`, then every test passes.
- [x] Given each changed test file and the lane, measured once before and once
  after on the same Mac, then both times are recorded.
- [x] Given the change, when `mise run fix`, `mise run check` and the bare
  `mise run` run, then each exits 0 and `mise run fix` changes nothing.
- [ ] Given the first three `main` runs after the merge and the last three
  before it, when the median time of the lane is compared, then it is at least
  60 s shorter on hosted Ubuntu and 120 s shorter on hosted macOS.

The last criterion stays open. The change merged in two parts, #420 and #426, both
on 1 January 2027, and the result depends on which runs are compared. Times of
the lane in seconds, as the median of three `main` runs that ran it:

| Runs | Ubuntu | macOS |
| --- | --- | --- |
| Last three before #420 | 573 | 982 |
| First three after #420 | 565 | 800 |
| Last three before #426 | 565 | 800 |
| First three after #426 | 493 | 799 |
| Newest three on 2 January | 476 | 882 |

- From before #420 to after #426 the lane is 80 s shorter on Ubuntu and 184 s on
  macOS, which would meet the limits.
- Each part alone does not meet both limits. Against the newest three runs,
  macOS is 101 s shorter and not 120 s.
- Other changes merged between these runs, and the lane grew from about 15,700 to
  16,500 tests. One macOS run before #420 took 647 s and another 1,073 s, so
  three runs say little.

## Open Questions

- Which runs decide the last criterion, now that the change merged in two parts?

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

- Each changed file ran three times on `main` and three times on the change, in
  turn, on one Mac that also did other work. The times are medians, and the
  processor time says more than the wall time:

  | Test file | Wall before | Wall after | Processor before | Processor after |
  | --- | --- | --- | --- | --- |
  | `test_push.py` | 48.4 s | 28.2 s | 26.0 s | 15.6 s |
  | `test_named_commit_judgement.py` | 72.6 s | 35.9 s | 31.3 s | 25.2 s |
  | `test_vcs.py`, two more tests after | 85.3 s | 44.9 s | 27.7 s | 18.2 s |
  | `test_rust_cache_workflow.py` | 33.6 s | 23.2 s | 28.1 s | 17.3 s |

- A second change followed for `test_push.py` and `test_history.py`. They ran
  five and ten times on each side, in turn, on one Mac that also did other work.
  The medians are:

  | Test file | Wall before | Wall after | Processor before | Processor after |
  | --- | --- | --- | --- | --- |
  | `test_push.py`, one more test after | 21.3 s | 15.4 s | 13.3 s | 7.3 s |
  | `test_history.py` | 20.5 s | 15.5 s | 7.4 s | 7.0 s |

- On the code before that change, `test_push.py` parsed 145 YAML texts 4,461
  times and wrote the request record 4,126 times. A write costs about 10 ms on a
  hosted runner.
- The parsed texts are kept by the tests and not by `load_yaml`. The experiment
  gate runs from a copy of that package, so its code stays as it is.
- The lane ran once before, in 627 s with 15,533 tests, and once after, in
  650 s with 15,629 tests. Other work on the machine hides the gain, so only
  the hosted runs can show it. An earlier run after the change took 1,150 s. In
  it `test_a_listener_counts_what_arrives` of `mac_vm/test_wall_site.py`
  failed, which this change does not touch. It passed in every other run.
- `test_named_commit_judgement.py` passed in all 35 runs made for this item,
  before and after the change, so the one failure seen in an earlier profiled
  run could not be repeated.
- libyaml and the Python dumper write the same text for every workflow in the
  repository. They differ for a key that is empty, longer than about 120
  characters or has a line break or control character in it. They also differ
  after a text that ends in a blank line: libyaml can then end the file with
  `...`. In 40,000 random documents both texts always read back as the same
  document.

## Drafting Notes

- One item for all measures, because each is small and all are in one lane.
- The last criterion needs hosted runs of `main`, so it stays open until the
  change is merged. Its limits are careful guesses: about a third of the time
  of the files that change.

## References

- Related: PP-1141, which ended the growth of each test's cost.
