---
type: "plan-validation"
id: "2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation"
title: "Validation Report: CI Experiment Harness and Ledger Implementation Plan"
date: "2026-12-23T00:44:12+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-27T03:51:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: CI Experiment Harness and Ledger Implementation Plan

This validation supersedes the `partial` one of 2026-12-20, which passed
phases 1–8 (with mutation checks closing two task-body test gaps) and left
the plan open for Phase 9's post-merge live checks. Those checks are now
recorded, so the plan is done. The earlier report's verification and
mutation results are carried forward below.

### Implementation Status

✓ Phases 1–8 - Fully implemented, merged in PRs #316, #320 and #322, with
  PP-1052's fix to the top-up count in PR #325
✓ Phase 9: Live verification and the A/A iteration - Steps 1–9 observed
  and recorded; step 10 deferred, as the plan allows, with its owner

Phase 9 by step, as recorded in the ledger's `aa3-check-cli` iteration
(`meta/measurements/PP-1014-experiment-ledger.md`):

| Step | Observed | Run IDs |
|---|---|---|
| 1. A/A on ubuntu | 2026-12-21, after two failed-closed attempts fixed by PRs #320 and #322 | 50869219661, 50869223385 |
| 2. Shape and overlap | 2026-12-21; at most 4 repetitions in progress | as step 1 |
| 3. Names and CPU counts | 2026-12-21 | as step 1 |
| 4. Restore without save | 2026-12-21; no entry on any attempt's ref | as step 1 |
| 5. Top-up | 2026-12-21; rep 6 only, baseline not re-run | 50872900408 |
| 6. Changed step | 2026-12-21 | 50871088433, 50871087817 |
| 7. Direct push with `actions: write` | 2026-12-21; `CAN_WRITE_OTHER_CACHES` read back | 50873464441 |
| 8. Direct push during a real macOS job | 2026-12-22; `REAL_MACOS_JOB` read back | 50948930316 |
| 9. Ledger | iteration recorded, decision rejected (within noise) | — |
| 10. Opt-in saving | deferred | — |

Step 10 is owned elsewhere: D89 refuses a saving push unless the
repository's cache usage plus the 20 × 10^9-byte quota is within the
250 GB limit. On 2026-12-23 the usage was 266,683,214,668 bytes, so about
36.7 × 10^9 bytes must be freed before a saving push is admitted, and the
live check moves to the first of PP-1017, PP-1016 and PP-1028 to opt in
to saving. The ledger records the deferral and the owners.

The A/A comparison and decision, owned by PP-1043's agent once PP-1020
can produce it, is also recorded: `measure:compare-ci` gave "within
noise" and the rule did not accept the A/A candidate: no false
acceptance was observed in this one A/A sample, which cannot by itself
show the rule has no bias. The candidate's job median was 15 s below the
baseline's (79 against 94 s), a gap the rule judged noise.

### Automated Verification Results

✓ Bare `mise run` (full local CI mirror) exits 0 on the first run on
  2026-12-23, 876 s, with no retried test and the visualiser fixtures
  unchanged

### Carried forward from the 2026-12-20 validation

✓ `mise run test:unit:tasks --filter "ci_experiment"` (796 tests)
✓ `mise run build-system:check`
✓ Bare `mise run` (full local CI mirror) exits 0, with the fixes below

Mutation checks, for the TDD gap Phase 8 reported. Each mutation was
applied, the covering tests run, and the code restored.

| Mutation | Result |
|---|---|
| `vcs.py` reads every pushed attempt as restore-only | `test_history_reads_a_saving_attempt_as_saving` fails on its assertion |
| `vcs.py` reads every pushed attempt as saving | `test_history_reads_pushed_attempts_with_their_plans_and_records` fails on its assertion |
| `quota`'s `dry_run` loses its default | `test_every_task_value_is_an_option` fails |
| `quota`'s `dry_run` loses its help text | `test_every_task_parameter_has_help_text` fails |
| `quota` task ignores `--dry-run` (always deletes) | **survived** — fixed |
| `push` task ignores `--save-caches` | **survived** — fixed |
| `_live_ports` omits the experiment caches | survived — accepted (composition root) |

Fixes:

- `test_cache_quota.py::test_the_quota_task_deletes_only_when_not_a_dry_run`
  drives the `quota` task body against a fake cache API; it now fails when
  the task drops `--dry-run` (a dry run would have deleted entries).
- `test_commands.py::test_the_push_task_passes_every_flag_on_to_the_experiment`
  drives the `push` task body and compares the whole `ExperimentRequest`;
  it fails when `--save-caches`, `--dry-run` or `--os` is dropped.

`_live_ports` is the composition root over the real jj repository and
`gh` login; none of its ports is unit-tested, and Phase 8's manual
`ci-experiment:quota -- --dry-run` against the real repository exercised
this wiring. No other test is flagged as never seen red in the plan's
Decision Log or phase notes.

### Code Review Findings

#### Matches Plan:

- Every Phase 9 step has its observation and run IDs in the ledger
  iteration, under the owners and moments of the plan's table.
- No code under `tasks/` or the workflows changed after the harness
  merged: besides the merge of `main`, the stack touches only `meta/`
  documents and the Linear sync state.
- D98 (the fresh `aa3-check-cli` slug) and D99 (the figure named by slug
  and OS) record the two places the live run departs from the plan's
  literal commands.

#### Deviations from Plan:

- Steps 1, 5, 6, 7 and 8 ran under `aa3-*` slugs (`aa3-check-cli`,
  `aa3-changed-step`, `aa3-direct-write` and `aa3-direct-macos`) rather
  than the plan's `aa-check-cli` (D98).
- The top-up's double count found in step 5 was fixed under its own work
  item, PP-1052 (PR #325), not in this plan.

#### Fixes made during this validation:

- The plan's step 1 described the second failed attempt twice; the two
  paragraphs are merged, and the closing line now says steps 1–9 are
  recorded.
- The ledger's step 9 bullet said it recorded steps 2–7; it now names
  step 8, added on 2026-12-22.
- The plan's "Full local CI mirror passes" box is ticked, and its status
  set to `done`.

#### Potential Issues:

- A newly found harness defect: a repetition that never ran is counted as
  landed. It is captured as its own bug work item, PP-1062, and does not
  reopen PP-1015; it bears on later top-ups' repetition counts, not on any
  Phase 9 observation recorded here.

### Manual Testing Required:

1. Step 10, opt-in saving, by the first of PP-1017, PP-1016 and PP-1028
   to save: a saving experiment's entries all carry `ci-experiment-` keys,
   then `ci-experiment:quota` leaves the prefix within 20 GB.

### Recommendations:

- PP-1015 is closed in the same pull request, which ticks the plan's
  "PP-1015 moved to done" box.
- Fix PP-1062 before the next top-up relies on the landed count.

### Re-validation at PP-1043's close (2026-12-27)

PP-1043's agent re-checked Phase 9, the part of this plan it owns,
after merging `main` (to PR #347) into the E1 stack. Result: **pass**,
unchanged.

- The ledger's `aa3-check-cli` iteration still holds steps 1–9's
  observations and run IDs, step 8's (50948930316) and step 10's
  deferral, and the A/A verdict "within noise"; the merge kept every
  iteration from both sides in order, the `aa3-check-cli` iteration
  first.
- The plan's Phase 9 boxes stay ticked and its status stays `done`;
  PP-1015 is `done`.
- E1 itself is outside this plan. Its post-#335 iterations
  (`e1-release-guard-ubuntu-2`, `e1-release-guard-ubuntu-without-lane`,
  `e1-release-guard-macos-3` to `-6`) were checked against PP-1043's
  Requirement 4: every template field is filled. The ruled-out
  `-3` to `-5` gave "none" as Decision, which this pass corrected to
  Requirement 4's "diagnostic, not for merge", with no perturbation
  verdict. The `-5` and `-6` iterations now point at the work item's
  renamed and new macOS Findings sections, and PP-1022 now links to
  the post-#335 Findings.
- Bare `mise run` exits 0 (790.6 s) and `mise run fix && mise run
  check` exits 0, on the merged stack with these edits.
