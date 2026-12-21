---
type: "plan-validation"
id: "2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation"
title: "Validation Report: CI Experiment Harness and Ledger Implementation Plan"
date: "2026-12-20T22:07:34+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-20T22:07:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: CI Experiment Harness and Ledger Implementation Plan

The result is `partial` only because Phase 9 is, by design, a post-merge
step owned by PP-1043's agent. Everything this item's pull request delivers
(phases 1–8) is implemented and green; the plan stays open until Phase 9's
live checks are recorded.

### Implementation Status

✓ Phase 1: Workflow model and experiment guard - Fully implemented
✓ Phase 2: Restore-only generator, the guard in the test suite, and the
  gate job - Fully implemented
✓ Phase 3: Experiment ledger - Fully implemented
✓ Phase 4: Budget gate - Fully implemented
✓ Phase 5: Shared API-request record - Fully implemented
✓ Phase 6: Push command for paired arms, top-ups and retries - Fully
  implemented
✓ Phase 7: macOS alternation - Fully implemented
✓ Phase 8: Quota command and opt-in saving - Fully implemented (task-body
  test gap closed during validation, below)
⏳ Phase 9: Live verification and the A/A iteration - Post-merge by design;
  correctly specified (see below)

One commit per phase sits on `main@origin`; every phase 1–8 success
criterion is ticked, and the remaining unticked boxes are Phase 9's.

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "ci_experiment"` (796 tests)
✓ `mise run build-system:check`
✓ Bare `mise run` (full local CI mirror) exits 0, with the fixes below

### Mutation checks (TDD gap reported by Phase 8)

Each mutation was applied, the covering tests run, and the code restored.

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

- `tasks/ci_experiment/` is the self-contained package of Decision 1; the
  four `ci-experiment:*` tasks are in `mise.toml` and the networked three
  are kept out of the `check` and `default` closures by `test_mise.py`.
- The ledger `meta/measurements/PP-1014-experiment-ledger.md` opens with the
  four templates, pinned by `test_experiment_ledger.py`.
- The cache-policy read-back (D68), saving prefixes (D67), trim-after-
  admission (D70), eviction order (D71) and 404 handling (D72) each have a
  pinning test.
- No comments in the new production or test code.

#### Deviations from Plan:

- Decision 3 (one job under test per experiment) narrows the work item, and
  is recorded in both the plan and the work item's Drafting Notes.
- The Decision Log records implementation-time decisions (D66, D68, D73,
  D74 among them), each with its enforcement site and pinning test.

#### Potential Issues:

- The task bodies were untested before this validation (fixed above).

### Phase 9 specification

Every live acceptance criterion in the work item maps to a Phase 9 step
with an owner and a moment:

- shape, no `Main` run, overlap, concurrency ≤ 5 → steps 1–2;
- names and CPU counts → step 3; restore without save → steps 1 and 4;
- top-up → step 5; changed step → step 6;
- direct push with `actions: write` → step 7; direct push during a real
  macOS job → step 8, at the first pull-request macOS job after merge;
- A/A recorded as the first iteration → step 9;
- opt-in saving → step 10, or its deferral to the first of PP-1017,
  PP-1016 and PP-1028 to save.

The done-definitions agree: the work item stays open until the live
criteria are met, with the saving check and the A/A decision allowed to
follow closure; the plan moves PP-1015 to done once steps 1–9 are recorded
and step 10 is done or deferred.

One gap was fixed in the plan: step 9 recorded "steps 2–8's observations"
in the ledger entry at a moment (before PP-1043's first experiment) that
can precede step 8's own moment. Step 9 now records steps 2–7 and adds
step 8's observation when it runs, with PP-1015 open until then.

### Manual Testing Required:

1. Phase 9's live steps, by PP-1043's agent after merge and the confirming
   prerelease after PR #301.

### Recommendations:

- Merge phases 1–8; leave the plan's status open until Phase 9 is recorded.
