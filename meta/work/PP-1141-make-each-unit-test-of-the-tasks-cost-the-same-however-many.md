---
type: "work-item"
id: "PP-1141"
external_id: "PP-1141"
aliases: ["draft-ddk3ad"]
title: "Make each unit test of the tasks cost the same however many ran before it"
date: "2026-12-31T22:03:45+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1106"]
tags: ["performance", "testing", "build-system"]
last_updated: "2026-12-31T22:03:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1141: Make each unit test of the tasks cost the same however many ran before it

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

In the lane `test:unit:tasks` every test costs more than the one before it. A
test that does nothing takes 4 to 6 ms at the start of the lane on a hosted
Ubuntu runner and 32 to 36 ms at its end. Remove that growth, and two smaller
faults found with it: a slow YAML loader and a test name of 100,000 characters.

## Context

- The lane has about 15,500 tests and is on the critical path of both hosted
  unit-test jobs. On hosted macOS the same trivial test goes from 10 to 51 ms.
- The cause is pytest's numbered folders. For each new folder,
  `make_numbered_dir` lists the whole base temporary folder to find the next
  free number. Every test asks for two: its own `tmp_path`, and one for
  `RUNNER_TEMP` from an autouse fixture in `tests/unit/tasks/conftest.py`. The
  tests in `ci_experiment/` ask for a third, the `XDG_STATE_HOME` folder of
  the fixture `state_home_in_tmp`. Nothing is removed during the run,
  and pytest also leaves a `<name>current` link beside each folder, so the list
  only grows.
- The estimated cost of these scans is 250 s of the lane on hosted Ubuntu and
  370 s on hosted macOS.
- `yaml.safe_load` parses `.github/workflows/main.yml` in 28.5 ms. The loader
  that PyYAML builds on the C library libyaml takes 2.9 ms and gives the same
  result. Many tests and tasks load that file.
- One case of `test_an_event_that_cannot_be_read_is_refused` has no explicit
  id, so its name holds its 100,000-character value. GitHub's log command cuts
  every log of the lane at that line.

## Requirements

- Create the `RUNNER_TEMP` and `XDG_STATE_HOME` folders of each test in a parent
  of their own, without a scan. They stay private to each test, to each pytest-xdist worker
  and to each lane that runs at the same time.
- Remove the `tmp_path` folder of a test that passed as soon as it ends, and the
  `<name>current` link beside every folder. Keep the folder of a test whose body
  failed. Do this in this lane only.
- Read workflow files through libyaml in `tasks/ci_experiment/workflow.py`,
  `tasks/shared/ci_timing/workflow.py` and the tests that parse workflows. Fall
  back to the Python loader where PyYAML has no C extension. The code that
  writes YAML stays as it is.
- Give the 100,000-character case a short explicit id.
- Weaken, skip, retry or deselect no test.

Out of scope: running the lane with several workers, which PP-1108 does, and
any other change to what the tests do.

## Acceptance Criteria

- [ ] Given the lane before and after the change, when its tests are collected,
  then no existing id is gone or changed except the one renamed id, and every
  new id belongs to a test added by this change.
- [ ] Given the change, when the lane runs serially, then the cheapest tenth of
  its last 500 tests take at most twice as long as the cheapest tenth of its
  first 500.
- [ ] Given the lane measured once before and once after on the same Mac, then
  its time falls by at least a third, and both times are recorded with the
  machine's load.
- [ ] Given the change, when the lane runs with `-n 2`, then every test passes.
- [ ] Given the change, when the other pytest lanes run, then their commands are
  the same as before.
- [ ] Given a test whose body fails, when it ends, then its `tmp_path` folder is still
  there; given one that passes, then its folder is gone.
- [ ] Given every YAML file under `.github/` and `tests/`, when both loaders
  read it, then the results are equal.
- [ ] Given PyYAML without its C extension, when a workflow is read, then the
  Python loader reads it, shown by a test.
- [ ] Given the change, when `mise run fix`, `mise run check` and the bare
  `mise run` run, then each exits 0 and `mise run fix` changes nothing.
- [ ] Given the first three `main` runs after the merge and the last three
  before it, when the median time of the lane on hosted Ubuntu and on hosted
  macOS is compared, then it is at least 150 s shorter on Ubuntu and 200 s shorter on macOS.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none. PP-1108 gains from it, but does not need it.

## Assumptions

- No test of the lane reads the `tmp_path` folder of an earlier test. A run of
  the whole lane shows it.

## Technical Notes

- Before the change, on a 16-core Mac at a load of 6 to 16: 15,518 tests passed
  and 1 was skipped in 704.5 s. The cheapest tenth of the first 500 tests took
  1.2 ms each, and of the last 500 tests 36.3 ms each.
- `tmp_path_retention_policy=failed` makes pytest remove a passed test's folder
  at once. Its `<name>current` link stays, up to one for each of the lane's
  7,267 distinct folder names, so the setting alone does not end the growth.
- pytest keeps the folder of a test whose body fails. It removes the folder of
  a test whose set-up fails, which is accepted.

## Drafting Notes

- One item for the three faults, because all are small, all are in one lane and
  one analysis found them.
- The last criterion needs hosted runs of `main`, so it stays open until the
  change is merged.

## References

- Related: PP-1106, which made the rust-cache rule analysis of this lane
  faster.
- Related: PP-1108, which plans to run this lane with two workers. It is not
  yet on `main`, so only the text of this item names it.
