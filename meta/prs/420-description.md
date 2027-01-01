---
type: "pr-description"
id: "420"
title: "[PP-1144] Make the slowest unit tests of the tasks faster"
date: "2027-01-01T14:11:31+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1144"
parent: "work-item:PP-1144"
relates_to: ["work-item:PP-1141"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/420"
pr_number: 420
tags: ["performance", "tests", "build-system"]
revision: "a07298c3e57bd8d3f16cfb72156c0ea9978f1e6f"
repository: "accelerator"
last_updated: "2027-01-01T14:11:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1144] Make the slowest unit tests of the tasks faster

## Summary

A few test files take almost half of the lane `test:unit:tasks`, mostly for work that they repeat. This PR does that work once. Four of the files now need 20 to 40% less processor time. No test is weakened, skipped, renamed or removed.

## Changes

- **Workflows are written through libyaml.** `Workflow.dump` uses PyYAML's C dumper, and its Python dumper where the C extension is missing, as `load_yaml` already does. New tests compare the text of both dumpers for every committed workflow and for a generated workflow of every job that an experiment can repeat.
- **Each gate module is parsed once per text.** `gate_closure` keeps the imports that it read from a module's text. The result depends on that text alone. The push tests also write each of their workflows once.
- **Repositories are copied, not rebuilt.** `RepositoryTemplates` builds each jj or git history of the named-commit tests once, and each test works in a private copy. `ExperimentTemplates` does the same for the jj repository and the origin of the experiment tests.
- **Each syntax tree is walked once.** The rules over the task modules share the list of nodes of each module, as they already share its tree.

## Testing

Each file ran three times on `main` and three times on this change, in turn, on one busy Mac. The times are medians:

| Test file | Wall before | Wall after | Processor before | Processor after |
| --- | --- | --- | --- | --- |
| `test_push.py` | 48.4 s | 28.2 s | 26.0 s | 15.6 s |
| `test_named_commit_judgement.py` | 72.6 s | 35.9 s | 31.3 s | 25.2 s |
| `test_vcs.py` | 85.3 s | 44.9 s | 27.7 s | 18.2 s |
| `test_rust_cache_workflow.py` | 33.6 s | 23.2 s | 28.1 s | 17.3 s |

- [x] All 15,534 test ids from before are still there, with 83 new ones.
- [x] The changed files pass 20 times in a row, and once with two workers.
- [x] A copied repository works after its template is deleted, for jj and for git, and work in a copy leaves the template as it was.
- [x] `mise run fix` changes nothing, and `mise run fix`, `mise run check` and the bare `mise run` exit 0.
- [ ] After the merge: the lane is at least 60 s shorter on hosted Ubuntu and 120 s shorter on hosted macOS, as the median of three `main` runs each side.

## Notes for Reviewers

- The whole lane was not faster in its one run here: 627 s before and 650 s after. Other work on the machine hides the gain, so only hosted runs can show it.
- One lane run at a very high load failed in `mac_vm/test_wall_site.py`, which this PR does not touch. The next two lane runs passed.
- The two dumpers differ in texts that no workflow here has: an empty or very long key, a key with a line break or control character, and a text that ends in a blank line. Both texts still read back as the same document. If a workflow ever gains such a text, the comparison test fails.
- The filter examples of `test_mise.py` stay as they are. Collecting them in one pytest process was no faster, and two of the twelve failed.

## Context

- Work item: `meta/work/PP-1144-make-the-slowest-unit-tests-of-the-tasks-faster.md`
