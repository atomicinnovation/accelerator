---
type: "plan-validation"
id: "2026-12-22-PP-1052-count-a-topped-up-attempt-once-validation"
title: "Validation Report: Count a Topped-Up Attempt Once Implementation Plan"
date: "2026-12-22T02:04:25+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-22-PP-1052-count-a-topped-up-attempt-once"
tags: ["build-system", "ci", "experiments", "jj"]
last_updated: "2026-12-22T09:38:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Count a Topped-Up Attempt Once Implementation Plan

### Implementation Status

✓ Phase 1: Share the Real-jj Experiment Repository - Fully implemented
(`kkwxulms`)
✓ Phase 2: Identify an Attempt by Its Branch on Origin - Fully implemented
(`ywmtypok`)
✓ The full local CI mirror exits 0 after PP-1053's docs audit fix
merged into the stack

### Automated Verification Results

✓ Moved and touched suites, and all task unit tests:
`mise run test:unit:tasks` (inside the full run)
✓ Format, lint and types: `build-system:check` (inside the full run's
`format:fix`, `lint:check` and `types:check`)
✓ Red before the fix: with `tasks/ci_experiment/vcs.py` restored from
`kkwxulms` in a throwaway change (abandoned afterwards),
`mise run test:unit:tasks --filter "named_on_git or named_on_every_remote or name_on_git or off_origin"`
gave 5 failed, 1 passed, each for the stated reason:
`[1, 2, 2]`, `[1, 2, 2, 2]` and `[1, 2, 3]` from the history tests,
`candidate/2` on two lines and `candidate: 7 landed repetitions` from
`runs`, and `NothingToPush` with 7 candidate repetitions landed from the
dry-run top-up. The guard test
`test_attempts_off_origin_are_not_in_the_history` passed.
✓ Green after the fix: the same filter passes at `ywmtypok`
✓ Every dependency of the default task except `docs:audit:check`, in one
invocation (`build:frontend`, `build:server:dev`, `format:fix`,
`lint:check`, `types:check`, `deny:check`, `pup:check`,
`public-api:check`, `notices:check`, `docs:build`, `docs:generate:check`,
`test`, separated by `:::`): exit 0. No known-flaky test failed, and the
working copy was unchanged afterwards (no visualiser fixture drift).
✓ The bare `mise run`, after `main@origin` with PP-1053's parse5 fix
(PR #323) was merged into the stack: exit 0 end to end, including
`docs:audit:check`. No known-flaky test failed, and the working copy
was unchanged afterwards (no visualiser fixture drift). The earlier
run had failed only at `docs:audit:check`, on the parse5 advisory
GHSA-wp8c-jm64-5g84.
✓ Decision log: `.claude/skills/explore-pr/scripts/decision_log.py`
reads 7 entries, 7 active, with no problems, and every Enforced at anchor
now matches exactly one line of its file

### Code Review Findings

#### Matches Plan:

- `history()` names attempts with
  `remote_bookmarks.filter(|b| b.remote() == "origin")`, built from
  `ORIGIN` as `_ATTEMPT_NAMES_ON_ORIGIN`
- `_bookmarked_on_origin(matcher)` is the one selecting revset, used by
  both `history()` and `_is_on_origin`
- The comprehension's variables are named for the names on origin
- `jj_experiment.py` holds `Experiment`, its bookmark-state helpers
  (`leave_on_git`, `add_remote`, `push_to`, `bookmarks_on`),
  `LocalOriginStandingInForGitHub`, `ToppedUpArm` and
  `a_top_up_also_named_on_git`; `push_world.py` holds
  `experiment_base_files`, `experiment_candidate_files` and
  `generated_workflow`
- `test_vcs.py` no longer defines `Experiment`, `_workflow` or `_run`;
  `test_push.py` no longer defines `_generated`; `test_commands.py` no
  longer imports from `test_push`
- Every new test asserts the bookmark state it built before and after the
  read
- Live check: `jj bookmark list --all-remotes
  'glob:ci-experiment/aa3-check-cli/*'` still shows
  `candidate/2 (deleted)` with `@git` and `@origin` on `2165cfae`, and
  `mise run ci-experiment:runs -- --slug aa3-check-cli` lists
  `candidate/2` once and reports `candidate: 6 landed repetitions`; the
  stray `@git` bookmark is still in place afterwards

#### Deviations from Plan:

- `ToppedUpArm` also carries the top-up's commit and names the built
  state once (`top_up_named_on_origin_and_git`); recorded as D7
- D5's Enforced at anchor matched both the criterion and D5's own line;
  it is now wrapped so the anchor text sits on one line only

- After the live check, the stray `candidate/2@git` bookmark was erased
  by operation `b097fd8b97ae` (an `import git refs` at 01:58:54 UTC,
  run by another workspace's session alongside the PP-1053 push), not by
  this validation or the implementation. It was not recreated, as that
  would change a real bookmark. The live check cannot be repeated
  against that state.

#### Potential Issues:

- None found. The fix relies on jj's `b.remote()` template method, as D3
  notes; a jj pin bump should rerun the real-jj tests.

### Manual Testing Required:

1. After PP-1053 merged:
  - [x] Re-run a bare `mise run` and confirm it exits 0, then tick the
        plan's last automated criterion

### Recommendations:

- None: every criterion is met, so the plan is marked done
