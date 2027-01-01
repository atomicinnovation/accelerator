---
type: "pr-description"
id: "426"
title: "[PP-1144] Make the experiment push tests faster"
date: "2027-01-01T17:05:46+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1144"
parent: "work-item:PP-1144"
relates_to: ["pr-description:420"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/426"
pr_number: 426
tags: ["performance", "tests", "build-system"]
revision: "776ab2a73ef056fea271588e85eef5f57d000045"
repository: "accelerator"
last_updated: "2027-01-01T17:05:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1144] Make the experiment push tests faster

## Summary

After #420, `test_push.py` still took about two minutes on a hosted runner. It parsed the same 145 YAML texts 4,461 times and wrote a small file 4,126 times. This PR stops that repeated work, and the file now needs about half of the processor time. No test is weakened, skipped, renamed or removed.

## Changes

- **Each workflow text is parsed once.** The experiment tests keep the parsed document as bytes and give each reader a copy of its own. This lives in the tests only: `load_yaml` stays as it is, because the experiment gate runs from a copy of that package.
- **The push tests keep the record of API requests in memory.** `ApiRequestRecord` now gets its store from outside. Production uses `ApiRequestFile`, and the simulated world of the push tests uses a store in memory. The same new tests run against both stores.
- **The harness files are read once.** Every simulated push read all files of `tasks/ci_experiment` again, about 30,000 reads per run of the file.
- **The history tests copy their repositories.** `build_measurement/test_history.py` uses the repository templates from #420 and starts 224 processes instead of 324.

## Production code

Only `tasks/ci_experiment/api_requests.py` changes. The code that reads, locks and replaces the file moved unchanged from `ApiRequestRecord` into `ApiRequestFile`. The path, the file's content, the lock file, the order of the steps and the error texts are the same.

`test_api_requests.py` still works on the real file, with two processes that reserve at once. A new test makes a whole push on the real file while another process reserves requests in it. Without the lock, that test fails.

## Testing

Both versions ran in turn on one busy Mac, five times for `test_push.py` and ten times for `test_history.py`. The times are medians:

| Test file | Wall before | Wall after | Processor before | Processor after |
| --- | --- | --- | --- | --- |
| `test_push.py` | 21.3 s | 15.4 s | 13.3 s | 7.3 s |
| `test_history.py` | 20.5 s | 15.5 s | 7.4 s | 7.0 s |

- [x] All 15,828 test ids from before are still there, with 67 new ones.
- [x] The changed files pass 20 times in a row, and once with two workers.
- [x] The tests for the copies fail when the copy is left out, and the tests for the lock fail when the lock is left out.
- [x] `mise run fix` changes nothing, and `mise run fix`, `mise run check` and the bare `mise run` exit 0.
- [ ] The gain on hosted runners, which only CI can show.

## Notes for Reviewers

- The whole lane shows no gain here: 417 s before and 713 s after, in one run each. Other work on the machine was about twice as heavy during the second run.
- The gain for `test_history.py` is small, and single runs overlap.
- `World` no longer takes a folder, so many tests in `test_commands.py` and `test_calibration_runs.py` lose an unused `tmp_path`. Their checks are the same.

## Context

- Work item: `meta/work/PP-1144-make-the-slowest-unit-tests-of-the-tasks-faster.md`
