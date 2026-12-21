---
type: "pr-description"
id: "316"
title: "[PP-1015] Build a guarded CI experiment harness and ledger"
date: "2026-12-20T23:31:03+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1015"
parent: "work-item:PP-1015"
relates_to: ["work-item:PP-1014", "work-item:PP-1043", "work-item:PP-1045", "work-item:PP-1020", "work-item:PP-1017", "work-item:PP-1016", "work-item:PP-1028"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/316"
pr_number: 316
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
revision: "9d355dd7d9a6590401aca49149b204660e1eaa14"
repository: "accelerator"
last_updated: "2026-12-21T04:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1015] Build a guarded CI experiment harness and ledger

## Summary

PP-1014's improvement loops need to time a change to one CI job against
`main` without touching `main`, the release chain or the shared caches. This
PR adds a harness that does that on branches only. It generates an
experiment workflow from an arm's own `main.yml`, guards it, gates every run
on a CI budget, pushes baseline and candidate attempts to
`ci-experiment/<slug>/<arm>/<attempt>` branches, and records results in a
new experiment ledger. The PR covers phases 1–8 of the plan. Phase 9, the
live verification and the A/A run, can only happen after merge and is owned
by the PP-1043 agent.

## Changes

- **New package `tasks/ci_experiment/`** with four tasks:
  - `ci-experiment:generate` (offline) prints an attempt's workflow.
  - `ci-experiment:push` (networked) pushes paired arms toward a per-arm
    target of landed repetitions, with top-ups, retries, `--dry-run`,
    opt-in `--save-caches`, and alternating single-repetition macOS
    attempts when a pair does not fit.
  - `ci-experiment:runs` (networked) lists attempts, runs, gate rejections
    and landed repetitions.
  - `ci-experiment:quota` (networked) trims `ci-experiment-` cache entries
    to 20 × 10^9 bytes, least recently used first.
- **Workflow model and generator.** A generated workflow keeps the job's
  `main.yml` job id, so cache keys still match. It repeats the job over an
  `os × rep` matrix named `<slug> / <arm> / <os> / rep <n>` and puts an
  `experiment-gate` job in front of every repetition.
- **Experiment guard.** Rule-based checks of every workflow that a
  `ci-experiment/**` push would run (see guardrails below). It runs in the
  unit suite over every supported job, before every push and inside every
  run.
- **Budget gate.** A gate on the live Actions state, applied before the push
  and again as the first job of every run.
- **Shared API-request record.** A rolling-hour count of the harness's
  GitHub requests, shared by every workspace on the machine, with a per-repo
  push lock.
- **Experiment ledger.** `meta/measurements/PP-1014-experiment-ledger.md`
  has templates for an iteration, a gate change, a closure below target and
  an abandoned child.
- **Docs and wiring.** The four tasks are added to `mise.toml` and
  `tasks/__init__.py`, and `tasks/README.md` gets a CI-experiments section
  covering usage, exit codes, emergency stop and recovery.
- **PP-1045 reconciliation (D75–D78).** PP-1045 merged first, so this PR
  brings the harness into line with it:
  - D75: the job under test must carry `main.yml`'s own unconditional
    `mise run host:cpu-counts` right after mise-action, or it is refused.
    The harness no longer inserts that step.
  - D76: the gate job reports its CPU count first, in PP-1045's shell form.
  - D77: a scalar `branches:` filter is read as one pattern.
  - D78: the guard and PP-1045's invariant share one rule,
    `run_by_experiment_pushes`, for which workflows a `ci-experiment/**`
    push runs.
- **Sibling work items** PP-1016, PP-1017, PP-1028 and PP-1043 note how
  they consume the harness.
- **Review response (D79–D89).** After the first review:
  - D79: a gated job's condition may call no status function (`success`,
    `failure`, `always`, `cancelled`, any case, anywhere in it).
  - D80: the guard matches `secrets` case-insensitively, from a value's
    first `${{` to its end.
  - D81: reusable workflows and local actions are refused.
  - D82: `gh` failures exit 1 or 75 by what clears them; a 404 is matched
    on its status.
  - D83: every jj call is bounded; an unreachable origin (75) is told from
    one that refuses (1).
  - D84: the run tracker refuses badly shaped answers.
  - D85: a quota trim stopped partway names what it had deleted.
  - D86: `--timeout-minutes` for a job with its own timeout is refused.
  - D87, superseded by D89: a saving push waits while the repository's
    Actions caches are over GitHub's limit.
  - D88: the README states that the in-run gate is a safety net, not a
    barrier.
  - D89: a saving push waits (exit 75) until the repository's cache usage
    plus the experiments' 20 GB quota fits within the storage limit, so one
    saving experiment can never push it over; the refusal names the usage,
    the limit, the headroom needed and PP-1017 as the way to free room, and
    a dry run says whether a saving push would be admitted.
  - `generate` refuses, exiting 1 and naming the file, a working-copy
    `main.yml` it cannot read or parse.

## Guardrails (please review closely)

- **Guard rules** (`tasks/ci_experiment/guard.py`, `GuardRule`). An
  experiment workflow is refused if it:
  - releases, publishes, signs or tags;
  - declares an environment;
  - references a secret other than `GITHUB_TOKEN`;
  - grants `actions: write` or leaves the token at the repository default;
  - grants a write permission that no experiment needs;
  - saves a cache under a key outside the `ci-experiment-` prefix;
  - triggers on anything other than pushes to `ci-experiment/**`;
  - lacks the gate job or lets a job start without it, including a job
    whose condition calls any status function;
  - calls a reusable workflow or a local action the guard cannot see into;
  - cannot be read.

  An unlisted caching action fails closed. One known limit: the guard does
  not look inside `run:` scripts, so a script could still save through the
  runner's token. The README says so.
- **In-run budget gate.** `experiment-gate` runs the guard and the budget
  from a copy of the package in `${{ runner.temp }}`, using
  `python -E -s`. It does not run the candidate's mise or uv config. Its
  import closure is pinned to the package, stdlib and `yaml`. The push
  refuses an attempt tree whose `tasks/ci_experiment/`, `pyproject.toml` or
  `uv.lock` differs from the base. The gate is a safety net, not a
  barrier: it runs the harness from the tree it judges, so a hand push can
  edit or drop it. The barrier to the release secrets is the `publish`
  environment's main-only policy, checked live. The limits are:
  - at most 1 macOS experiment job at a time (2 off-peak);
  - at most 5 concurrent experiment jobs;
  - at most 2 experiment runs in flight;
  - at most 24 runs and 4 macOS job-hours per UTC day.

  Experiments also pause while a real run has a job queued for more than 3
  minutes, while a real run has a macOS job queued or running, and while 3
  or more real runs are in progress. Any rejection skips every repetition.
- **Restore-only caches by default.** Experiments restore `main`'s entries
  and save nothing (`save-if: false`, `cache_save: false`,
  `actions/cache/restore`). Saving is opt-in with `--save-caches`. A saving
  experiment rewrites every key under `ci-experiment-<slug>-<arm>-`, runs
  one repetition at a time, and trims the prefix to quota before pushing.
  It also waits (exit 75) until the repository's Actions cache usage plus
  the experiments' 20 GB quota fits within GitHub's storage limit (GB read
  as 10^9 bytes), since GitHub would otherwise evict `main`'s entries. At
  about 236 GB of 250 GB today, saving is refused until PP-1017, or another
  tidy-up, frees at least 20 GB.
- **No secrets, no environments, no `actions: write`.** The gate job has
  `contents: read, actions: read`. `GH_TOKEN` is set only on the gate step.
  The gate copies its action pins from the base `main.yml`, and a test
  forces the mise-action inputs to be checked again whenever that pin
  changes.
- **Shared API-request record.** The record allows at most 1,000 requests
  per rolling hour, at
  `${XDG_STATE_HOME:-~/.local/state}/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`.
  Paginated reads count every page. If the record cannot be read, every
  push is refused. **The harness uses the user's own `gh` login and SSH
  key; this is the user's decision.** No dedicated token is provisioned,
  and other tooling's requests are not counted. The networked tasks are
  kept out of `check` and `default` by `test_mise.py`.
- **Publish-chain refusal.** A job that deploys to `publish`, or that
  needs one that does (even transitively), is refused with
  `PublishingJobRefusedError`, which names the publishing job it reaches.
  Before every push, the command also checks that the `publish`
  environment admits deployments from `main` only.
- **Structural limit.** Only jobs that can be repeated on their own are
  supported: the twelve `ci-passed` inputs plus `check-measure-harness`.
  `ci-passed`, `assemble-runtime` and `smoke-runtime` are refused with
  `UnsupportedJobError` because they need upstream jobs or would collide on
  artifact names. A test pins the supported set, so any new `main.yml` job
  must be classified on purpose. Each experiment tests one job, which
  narrows the work item (Decision 3, recorded in its Drafting Notes).

## Context

- Work item: `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`
  (stays `in-progress` until Phase 9 is recorded)
- Plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  (Decision Log D1–D88)
- Research:
  `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- Validation:
  `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md`
- Builds on PP-1045 (#314); epic PP-1014.

## Testing

- [x] `mise run build-system:check` passes on the branch tip.
- [x] `mise run test:unit:tasks` passes on the branch tip. The
  `ci_experiment` tests cover:
  - each guard rule at its breaking point;
  - guard-clean and actionlint-clean output for every supported job and OS;
  - every budget limit at and just past its boundary;
  - concurrent writers to the request record;
  - push parity with every limit, and macOS alternation;
  - quota eviction order;
  - jj integration against a bare git remote;
  - the gate run as a subprocess from a copy of its package.
- [x] Mutation checks during validation found two task-body gaps
  (`quota --dry-run` and `push --save-caches`); both are now covered.
- [x] Bare `mise run` exited 0 during plan validation, again after the
  PP-1045 reconciliation (during the acceptance review), again on the
  branch tip after the review response, and again after the stricter
  saving guard (D89) and the `generate` refusal.
- [ ] Live checks: Phase 9, after merge (below).

## Notes for Reviewers

**Phase 9 is a post-merge step and is not part of this PR.** It needs a
`main` commit that contains the harness, plus the confirming prerelease
after PR #301. PP-1015 stays `in-progress` until its checks are recorded in
the ledger.

| Phase 9 check | Owner | When |
|---|---|---|
| 1. A/A on ubuntu (`aa-check-cli`, 5 reps, `max-parallel` 2) | PP-1043's agent | After merge and the confirming prerelease, before PP-1043's first experiment |
| 2. Shape and overlap: one gate job and 5 reps per run, no `Main` run, arms overlap, at most 5 concurrent jobs | PP-1043's agent | Same |
| 3. Unique job names, CPU-count report in every rep | PP-1043's agent | Same |
| 4. Restores `main` keys; no cache entry on attempt refs | PP-1043's agent | Same |
| 5. Top-up to 6 reps re-runs only the candidate | PP-1043's agent | Same |
| 6. Changed step shows only in the candidate's log | PP-1043's agent | Same |
| 7. Direct push with `actions: write` is rejected by the gate, and `gate_reasons` parses it | PP-1043's agent | Same |
| 8. Direct push during a real macOS job is rejected by the gate | PP-1043's agent | The first PR run after merge with a macOS job queued or running |
| 9. Ledger: A/A run IDs and the observations from steps 2–7 recorded as the first iteration; step 8 added when it runs | PP-1043's agent | After steps 1–7, then again after step 8 |
| 10. Opt-in saving keeps `ci-experiment-` keys and stays within quota | PP-1043's agent if the Actions budget has been raised; otherwise the first of PP-1017, PP-1016 and PP-1028 to save | Same as steps 1–7, or that item's first saving experiment; not before PP-1017, or another tidy-up, frees at least 20 GB of the repository's cache limit (about 236 of 250 GB in use) |
| A/A comparison and decision | PP-1043's agent | Once PP-1020 can produce the comparison |

Where to focus:

- `guard.py`, `branches.py` (`run_by_experiment_pushes`), `gate_job.py`
  and `publishing.py`: the trust boundary.
- `budget.py` and `actions_state.py`: limit semantics and failing closed.
- `push.py` and `vcs.py`: attempt commits are built on the base, not the
  candidate, so they stay immutable and survive amends; the two-step
  history covers top-ups and retries.

Known limits:

- `run:` scripts are not inspected for cache saves.
- While any workflow pushes on `**` with only a `!ci-experiment/**`
  exclusion, the guard refuses all experiments (D78's cost).
- Old `ci-experiment/**` branches and runs are not deleted.
