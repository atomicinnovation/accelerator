---
type: "pr-description"
id: "377"
title: "[PP-1110] Find a recorded test's file by its lane's layout in the coverage check"
date: "2026-12-30T02:21:56+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1110"
parent: "work-item:PP-1110"
relates_to: ["work-item:PP-1095", "work-item:PP-1049", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/377"
pr_number: 377
tags: ["build-system", "baseline-coverage", "measurement"]
revision: "311dfc6f2ab6c09a0c180db89eb02429493df568"
repository: "accelerator"
last_updated: "2026-12-30T09:42:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1110] Find a recorded test's file by its lane's layout in the coverage check

## Summary

`measure:check-coverage` accepts a ledger record of an ordinary test removal or rename only if the record's commit changes the file that held the test. The rule read every lane except the frontend's Vitest one as pytest, so a correct record of a nextest or Playwright test would always have been refused, with a reason naming a file that does not exist. This PR gives every lane an explicit test layout, or an explicit "no known layout", and rejects a record it cannot judge with a reason that says so.

No verdict changes today: every record in the ledger is of a pytest test.

## Changes

- **A layout decision for every lane** (`test_layouts.py`, new). `TestLayouts` maps each lane in `LANE_RUNNERS` to its layout. Two guard tests keep the two tables equal, so a new lane fails a test, by name, until someone decides its layout.

| Layout | Lanes | The test's file |
|---|---|---|
| pytest, as before | the 15 pytest lanes | the text before the first `::` |
| Vitest, as before | `test:unit:frontend` | the text before the first ` > `, under `cli/visualiser/frontend/` |
| Playwright | `test:e2e:visualiser`, `test:e2e:visualiser:docker` | the spec, the second ` › ` field, under `cli/visualiser/frontend/` |
| nextest | `test:unit:cli` | the deepest file on the test's module path that the commit's first parent holds, if it holds the test's name |
| libtest | `test:unit:visualiser`, `test:integration:visualiser` | the same search, from the root file the identity names, under `cli/visualiser/server/` |
| none known | the two design-automation lanes, `test:integration:fixture-size`, `test:integration:measure` | none |

- **The Rust layouts read the recorded commit's parent.** `CommitHistory` gains `tree_before(commit)`, for jj and git. `workspace.py` (new) maps a package to its crate's directory from the `cli/` manifests in that tree, not in today's checkout, so a commit that deletes a whole crate can still be recorded. The tree is read only when a Rust record is judged, and once per commit.
- **The file found must hold the test function's name.** Without this, a commit made after the test's file was deleted could be accepted for changing only an ancestor module's file, such as `lib.rs`.
- **Three new reasons under the existing "changes the test file" rule**: the lane has an unknown test layout; the identity does not fit its lane's layout; the test's file cannot be located in the parent tree. For a missing crate or a file that cannot be located, the reason says which commit the record should name, or that the commit may be too late. No rule name is added.
- **A stricter case for pytest and Vitest.** An identity with no separator, such as a bare `tests/test_a.py`, is now rejected as not fitting. It was read as a file path before.
- **The judge takes the layouts as an argument.** `judge_coverage` and `judge_named_commits` gain `test_layouts`, and `test_file_of` is gone. `--removed` and `--renamed` arguments are still not held to this rule.
- **A stricter read-only guard.** The history adapters' test now requires every jj read, except the comparison with the working copy, to pass `--ignore-working-copy`.
- **Docs.** `tasks/README.md` describes each layout, each rejection and the limits of the Rust search.
- **Work item, research, plan, reviews and validation** for PP-1110 under `meta/`. The Linear sync record gains PP-1110's entry and changes no other.

## Context

- Work item: `meta/work/PP-1110-read-every-lane-s-test-layout-in-the-changes-the-test-file.md`
- Plan: `meta/plans/2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule.md`, whose Decision Log (D1 to D16) records the choices
- Research: `meta/research/codebase/2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes.md`
- Validation: `meta/validations/2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule-validation.md`
- First review: `meta/reviews/prs/377-review-1.md`
- The rule itself came with PP-1095, in #370

## Testing

On the rebased branch, after the review changes:

- [x] The bare `mise run` exits 0. Its `test:unit:tasks` lane, which holds all of this PR's tests: 13,490 passed, 1 skipped
- [x] `mise run fix && mise run check` exits 0

After the review changes, but before the last rebase:

- [x] `mise run measure:check-coverage` over the three runs PP-1095 used (`52288254054/1`, `52295065038/3`, `52339719958/1`) exits 0, with nothing missing and the 7 recorded renames accepted
- [x] A one-off script looked up every nextest and libtest reference in the committed inventory at the baseline commit. All 19,467 find a file that holds the test's name, so the name check refuses none of them

The rule's accept and reject paths for each new layout are tested over real jj and git repositories.

## Notes for Reviewers

- **How a Rust test's file is chosen** (`_file_holding`, `_roots_to_search` and `_deepest_held` in `test_layouts.py`) is the part to check most closely. Only the modules of the target's own root file are searched, because a module file beside another target's root cannot hold the test. When the tree holds none of the target's root files, all of them are searched.
- **Not followed**: a `path` set on a `[[bin]]` or `[[test]]`, and `#[path]` modules. A test reached only that way is looked for in Cargo's default layout, so its record is normally rejected.
- **An inline module that shares its name with another target's file.** The search finds that file, so the test's correct record is rejected. No integration test in `cli/` has such a clash today.
- **The name is matched as a whole word, not parsed as Rust.** An ancestor's file that holds the same word for another reason is still accepted.
- **The visualiser server's directory is a constant.** If the crate moves, records at commits on the other side of the move are rejected as not locatable.
