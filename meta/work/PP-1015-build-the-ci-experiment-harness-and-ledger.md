---
type: "work-item"
id: "PP-1015"
external_id: "PP-1015"
aliases: ["draft-0fgbcx"]
title: "Build the CI experiment harness and ledger"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1020", "work-item:PP-1017", "work-item:PP-1039"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-20T16:15:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1015: Build the CI experiment harness and ledger

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As an agent running a PP-1014 improvement loop, I want to test a CI change
on a branch, against a paired baseline and with enough repetitions for the
decision rule, without merging and without any risk to releases or to
`main`'s caches, so that every candidate is judged on evidence before a
pull request is raised. This item builds the branch-only experiment
harness on `ci-experiment/**`, the guard and budget gate that every
experiment run passes first, and the experiment ledger under `meta/` in
which every loop iteration is recorded.

## Context

Child of PP-1014, group "Tooling and preconditions"; the research names it
the experiment harness. Every improvement except [1] (PP-1039) and [2]
(PP-1033) waits for it, together with the CI timing tool (PP-1020) and the
baseline inventory (PP-1027). The epic's targets, decision rule,
guardrails, budget and cache plan bind this item.

The research's section 6 compares the ways to run a targeted pipeline and
finds a branch-only workflow, triggered by pushes to `ci-experiment/**`,
the fastest loop: it needs no merge, holds only the jobs under test and
can carry a repetitions matrix. A same-repository draft pull request runs
the whole pipeline; `gh run rerun` samples against a warmer cache; and
`workflow_dispatch` must first reach `main`, which publishes a prerelease.
The research recommends PP-956's paired comparison: both arms from the
same `main` commit, run in the same window.

Two hazards shape the harness:

- **Release secrets.** A same-repository branch run could once read the
  releaser App key and the signing key. Since PR #301 they live only in
  the `publish` environment, which only `main` may deploy to. The
  environment's branch policy is the real barrier; the guard catches an
  experiment workflow that tries to cross it by mistake.
- **Shared cache.** GitHub scopes a branch run's saved caches to its own
  branch, so a branch run can restore `main`'s entries but cannot
  overwrite them. Its saves still count against the repository's storage,
  which is over its limit, so they can evict `main`'s warm entries. Cache
  saves inside a run would also warm later repetitions of the same arm and
  bias the comparison.

## Requirements

### Experiment runs

- An experiment is one hypothesis tested as two arms, baseline and
  candidate, from the same base commit on `main`. The candidate differs
  from the baseline only by the change under test.
- Pushing an experiment's arms to `ci-experiment/<slug>/…` branches runs
  only the jobs under test, each repeated over a repetitions matrix. No
  other trigger starts an experiment workflow, and no experiment branch
  starts the main pipeline.
- Each arm runs its own definition of the jobs under test, taken from that
  arm's `.github/workflows/main.yml`, so an experiment measures what the
  pipeline would run and the candidate can change a job's definition.
- The jobs under test, the operating systems and the repetition count are
  chosen per experiment. The repetition count defaults to the decision
  rule's minimum of 5 runs per arm.
- An arm can be topped up with further repetitions when too few runs land
  in the stratum being judged, for example when macOS jobs draw 5-CPU
  runners.
- Every experiment job's name carries its experiment slug, arm and
  repetition, and the job reports its runner's CPU count, so the CI timing
  tool can group runs by arm and stratum.
- Both arms run in the same window, with their repetitions interleaved
  rather than one arm after the other.

### Caches

- Experiment jobs restore caches from `main`'s entries, using the keys
  `main` would compute for the same job.
- By default an experiment saves no cache. An experiment whose hypothesis
  concerns saving opts in, and then saves only under the experiments' own
  key prefix.
- Experiment caches stay within a 20 GB quota: a command lists the entries
  under the experiments' prefix and deletes the least recently used until
  their total is within the quota. It deletes nothing outside the prefix.
- No experiment job holds a permission that can delete or write another
  branch's caches, such as `actions: write`.

### Guard and budget gate

- The **experiment guard** fails if any experiment workflow:
  - contains a job that releases, publishes, signs or tags
  - declares an environment
  - references a secret other than `GITHUB_TOKEN`
  - saves a cache under a key outside the experiments' own prefix
  - triggers on anything but pushes to `ci-experiment/**`
  - lacks the gate job described below, or lets a job under test start
    without it
- A workflow counts as an experiment workflow if it triggers on
  `ci-experiment/**`, whatever its file name.
- The guard derives the secrets and environments it forbids from the real
  workflows, so a secret or environment added to `main.yml` later is
  forbidden without editing the guard.
- The guard runs in the repository's test suite, alongside the workflow
  invariants in `tests/unit/tasks/test_workflows.py`, and as the first job
  of every experiment run, which every job under test needs.
- The **budget gate** runs in the same first job and fails the run, before
  any job under test starts, when starting it would breach the agent
  budget or the pause rule the user confirmed on the epic:
  - at most 1 macOS experiment job at a time, or 2 off-peak; off-peak means
    no real run has been queued or in progress for the last 30 minutes
  - at most 5 concurrent experiment jobs in all
  - at most 24 experiment runs a day, and at most 2 in flight
  - at most 4 macOS job-hours a day
  - at most 1,000 GitHub API requests an hour
  - experiments pause while any real run has a job queued for more than 3
    minutes, while a real run has a macOS job queued or running, or while
    3 or more real runs are in progress
- A failed gate names the limit or rule it hit, so the agent can wait and
  retry. A real run is any run in this repository that is not an
  experiment.
- The same gate and guard can be run locally before pushing, so an agent
  learns of a breach without spending a run.

### Experiment ledger

- One document under `meta/measurements/` records every iteration of every
  PP-1014 improvement loop: the hypothesis, its predicted saving and
  falsifier, the experiment's run IDs per arm, the decision with its
  measured saving, and, for a merged change, the post-merge comparison.
- An iteration is complete once its decision is recorded and, if the
  change merged, its post-merge comparison.
- The ledger also holds the other records the epic sends to it:
  - each gate change, with what replaces it and the baseline tests its
    replacements cover
  - each stage or loop the user closes below target, with its shortfall
  - each child abandoned by the user's decision, with its reason
- The ledger opens with a template for each kind of entry, so every agent
  records the same fields.

### Boundary with the CI timing tool

- PP-1020's CI timing tool reads experiment runs and compares the arms
  within a stratum. This item computes no timings and does not apply the
  decision rule; it produces runs the tool can group by arm and stratum,
  and a ledger to record the tool's result in.

## Acceptance Criteria

- [ ] Given two `ci-experiment/<slug>/…` branches pushed from the same
      `main` commit, one per arm, when the harness is asked for one job on
      one OS with 5 repetitions, then each push starts one run containing
      the gate job and 5 repetitions of that job, and no other job.
- [ ] Given a candidate arm whose `main.yml` changes a step of the job
      under test, when the experiment runs, then the candidate's
      repetitions run the changed step and the baseline's run the
      original.
- [ ] Given an arm whose runs give fewer than 5 runs in the judged
      stratum, when the arm is topped up, then further repetitions run on
      the same commit without re-running the other arm.
- [ ] Given a completed experiment, then every job's name identifies its
      experiment, arm and repetition, and every job's log carries its
      runner's CPU count.
- [ ] Given an experiment that does not opt in to saving, when its runs
      complete, then no cache entry was saved by them, and each job
      restored from `main`'s entries where `main` holds a matching key.
- [ ] Given an experiment that opts in to saving, then every entry its
      runs saved is under the experiments' prefix, and none is scoped to
      `main`.
- [ ] Given experiment cache entries totalling more than 20 GB, when the
      quota command runs, then the least recently used experiment entries
      are deleted until the total is within 20 GB, and no entry outside the
      prefix is touched.
- [ ] For each of the guard's rules, a fixture experiment workflow that
      breaks only that rule makes the guard fail and name the rule, and the
      harness's own experiment workflow passes it.
- [ ] Given a secret or environment added to a fixture copy of `main.yml`,
      then an experiment workflow referencing it fails the guard with no
      change to the guard.
- [ ] Given a fixture workflow that triggers on `ci-experiment/**` under
      any file name, then the guard treats it as an experiment workflow.
- [ ] Given each budget limit and pause rule, a simulated Actions state
      that breaches only that limit makes the gate fail and name it, and a
      state within every limit lets the run proceed; each limit is shown at
      and just past its boundary.
- [ ] Given a gate failure in an experiment run, then no job under test
      starts in that run.
- [ ] The experiment ledger exists under `meta/measurements/` with a
      template for iterations, gate changes, closures below target and
      abandoned children.
- [ ] Given an A/A experiment, whose candidate is identical to its
      baseline, on one ubuntu job with at least 5 repetitions per arm, then
      it runs end to end within the budget, its run IDs are recorded as the
      ledger's first iteration, and the CI timing tool's comparison of the
      arms is recorded there once PP-1020 can produce it.
- [ ] `mise run` exits 0 with the guard in the test suite.

## Open Questions

- None. The epic's refinement notes for this item are carried into the
  requirements: the guard derives its secrets and environments from the
  real workflows, and each rule is shown failing on a violating fixture.

## Dependencies

- Blocked by: none. The release-secrets precondition is met: PR #301
  merged, the secrets live only in the main-only `publish` environment and
  the repository-level copies are deleted; one more prerelease after the
  deletion is the final confirmation.
- Risk: the organisation's Actions budget runs out between 22 and 28
  December at the current rate, after which the cache is read-only. The
  opt-in saving criterion cannot be shown until the user raises the
  budget; the rest of the harness restores only and is unaffected.
- Related: PP-1020 builds the CI timing tool that reads experiment runs.
  The A/A experiment's comparison waits on it; the harness itself does not.
- Related: PP-1039 computes the rust-cache keys that experiments restore
  with; PP-1017 tidies `main`'s and pull requests' caches under the same
  cache plan.
- Blocks: PP-1043, PP-1022, PP-1021, PP-1041, PP-1024, PP-1017, PP-1028,
  PP-1030, PP-1034, PP-1038, PP-1040, PP-1016, PP-1031, PP-1025, PP-1018,
  PP-1032, PP-1026, PP-1042, PP-1023, PP-1035, PP-1019, PP-1036

## Assumptions

- Agents use a GitHub token dedicated to them, so the token's request
  count in the current rate-limit window measures the 1,000-an-hour
  budget. If the token is shared, the gate needs another measure.
- A "day" in the budget is a UTC day.
- The budget gate needs only read access to Actions runs and jobs, which a
  branch run's `GITHUB_TOKEN` can be granted without `actions: write`.
- Pushing workflow files goes over SSH through `jj git push`; the agents'
  `gh` token has no `workflow` scope, as the research found.

## Technical Notes

- `tests/unit/tasks/test_workflows.py` already reads `main.yml` and pins
  that only `publish`-environment jobs read `ACCELERATOR_RELEASE_SECRET_KEY`
  and `ACCELERATOR_RELEASER_SECRET`; its helpers (`_environment_name`,
  `_all_steps`, `_reads_a_release_secret`) fit the guard, which should
  derive the secret set rather than reuse the hard-coded `RELEASE_SECRETS`.
- `main.yml` saves caches through three actions, each of which the cache
  rule must cover: `Swatinem/rust-cache` (key from
  `tasks/shared/cache_pins.py`, prefix `v0-rust`), `jdx/mise-action`
  (`cache_key_prefix`) and `actions/cache` (the design-automation trees).
  rust-cache's `save-if`, mise-action's cache settings and
  `actions/cache/restore` give restore-only variants.
- Every `main.yml` job today holds `actions: write`. The cargo cache guard
  (`tasks/shared/cargo_cache_guard.py`) deletes entries only when
  `GITHUB_REF` is `main`, so it does nothing on an experiment branch, but
  the experiment jobs should drop the permission all the same.
- Deriving the experiment workflow from the arm's `main.yml`, for example
  by a task that extracts the chosen jobs, adds the repetitions matrix and
  the gate job, and rewrites cache saves, is the leading design; planning
  decides it.
- Interleaving can come from running both arms' pushes together, with
  `max-parallel` keeping each run within the budget.
- `tasks/shared/github_actions_cache.py` already wraps `gh cache list` and
  `gh cache delete` for the cargo cache guard; the quota command can share
  it.
- `host:cpu-counts` (`mise.toml`, `tasks/host.py`) reports a runner's CPU
  count; PP-1020 adds it to every `main.yml` job.

## Drafting Notes

- Enriched from the extracted skeleton by an agent working for the
  coordinator of PP-1014's tooling group, without the user present;
  decisions below were taken by that agent.
- Made the guard and budget gate the first job of every experiment run,
  as well as part of the test suite. An experiment branch is pushed
  without a pull request, so a guard that ran only in the test suite would
  never see an agent's experiment workflow. The `publish` environment's
  branch policy stays the real barrier to the secrets.
- Put the budget's mechanical enforcement here, as the skeleton asked,
  while documenting the loop for agents and verifying unsupervised running
  stay with the stage loop children (PP-1038, PP-1025, PP-1032, PP-1036),
  as the epic defers them.
- Made experiments restore-only by default, with saving opt-in under the
  prefix: saves inside a run would warm later repetitions and bias the
  comparison, and the cache store is over its limit. This tightens the
  cache plan without changing it.
- Added three guard rules beyond the epic's two checks: no environment of
  any kind, triggers only on `ci-experiment/**`, and no job without the
  gate. Also forbade `actions: write`. Each only adds confidence.
- Took each arm's jobs from its own `main.yml`, so experiments measure the
  real job definitions and workflow changes can be tested.
- Put the ledger under `meta/measurements/`, beside the PP-1039 arm
  records, and gave it room for the gate changes, closures below target
  and abandoned children the epic records there.
- Added an A/A experiment as the end-to-end check: it exercises the whole
  harness on ubuntu within the budget and gives the loops a noise
  reference.
- Kept the boundary with PP-1020: the harness produces labelled runs and
  the ledger; the timing tool reads runs, compares arms and applies the
  decision rule. PP-1017 keeps the main and pull-request side of the cache
  plan; this item owns the experiments' prefix and quota.
- Moved the writable cache from a blocker to a risk, as the epic now does.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (sections 6 and 7)
- Related: PP-1020 (CI timing tool), PP-1017 (cache hygiene), PP-1039
  (cargo cache keys), PP-1043 (the first experiment to use the harness),
  PR #301 (release secrets in the `publish` environment)
