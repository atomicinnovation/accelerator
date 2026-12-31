---
type: "pr-description"
id: "413"
title: "[PP-1141] Make each unit test of the tasks cost the same"
date: "2026-12-31T22:31:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1141"
parent: "work-item:PP-1141"
relates_to: ["work-item:PP-1106"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/413"
pr_number: 413
tags: ["performance", "tests", "build-system"]
revision: "2f129f8c23bb1bcfeb4267e38379c1f5656ed64d"
repository: "accelerator"
last_updated: "2026-12-31T22:31:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1141] Make each unit test of the tasks cost the same

## Summary

In the lane `test:unit:tasks` every test cost more than the one before it. This
PR removes the growth. On one Mac the lane falls from 704.5 s to 319.0 s, and a
test that does nothing takes 0.7 ms at the end of the lane, not 36 ms. It also
reads workflow files with a faster YAML loader and shortens a test name of
100,000 characters that cut every log of the lane on GitHub.

## Why the tests grew slower

For each new temporary folder, pytest lists the whole base folder to find the
next free number. Every test made two such folders and those of
`ci_experiment/` made three. Nothing was removed during the run, and pytest
also leaves a `<name>current` link for each folder name. With 15,500 tests the
lists became long.

## Changes

- `tests/unit/tasks/conftest.py`: the `RUNNER_TEMP` folder of each test, and the
  `XDG_STATE_HOME` folder in `ci_experiment/`, come from a new fixture
  `new_folder`. It makes them with `tempfile.mkdtemp` in a parent of their own,
  so nothing is listed. The parent lies in pytest's own base folder, which is
  private to each run and to each pytest-xdist worker.
- `tasks/test/unit.py`: the lane runs with `tmp_path_retention_policy=failed`,
  so pytest removes the folder of a passed test at once and keeps the folder of
  a test whose body failed. An override of `tmp_path` removes the link that
  pytest leaves.
- `tasks/ci_experiment/yaml_documents.py`: `load_yaml` reads YAML through
  libyaml, and through PyYAML's Python loader where the C extension is missing.
  Both `workflow.py` modules and the tests that parse workflows use it. `main.yml`
  takes 2.9 ms, not 28.5 ms. The code that writes YAML is unchanged.
- `test_start_check.py`: the case with 100,000 brackets has the id
  `nested too deep`.

## Testing

| Run | Passed | Time | Trivial test, first 500 | Trivial test, last 500 | Load, start to end |
| --- | --- | --- | --- | --- | --- |
| Before | 15,518 | 704.5 s | 1.2 ms | 36.3 ms | 14 to 16 |
| After | 15,529 | 319.0 s | 0.7 ms | 0.7 ms | 22 to 6 |
| After, `-n 2` | 15,529 | 327.6 s | 0.9 ms | 0.8 ms | 7 to 13 |

- [x] The collected test ids are the same, apart from the one renamed id and 11
  new tests.
- [x] A run with two workers passes, so the folders stay private.
- [x] A test whose body fails keeps its folder; a passed one does not.
- [x] Both loaders give the same result for all 22 YAML files under `.github/`
  and `tests/`.
- [x] `mise run fix` changes nothing, and `mise run fix`, `mise run check` and
  the bare `mise run` exit 0.
- [ ] After the merge: the lane is at least 150 s shorter on hosted Ubuntu and
  200 s shorter on hosted macOS, as the median of three `main` runs each side.

## Notes for Reviewers

- The retention setting is in this lane's command only. Other lanes start
  servers and builds in their folders, and it was not checked that none of them
  needs a folder after its test.
- pytest also removes the folder of a test whose set-up fails.
- `load_yaml` sits in `tasks/ci_experiment/`, because the experiment gate runs
  from a copy of that package alone. The gate's expected list of modules gains
  it.
- The two-worker run was not faster here. The machine was busy in the middle of
  it, so its time says little about what two workers gain.

## Context

- Work item:
  `meta/work/PP-1141-make-each-unit-test-of-the-tasks-cost-the-same-however-many.md`
