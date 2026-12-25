---
type: "work-item"
id: "PP-1066"
external_id: "PP-1066"
aliases: ["draft-7hqab3"]
title: "Give mise a GitHub token in every CI workflow"
date: "2026-12-23T13:40:01+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1039", "work-item:PP-1044", "work-item:PP-1024", "work-item:PP-1028"]
tags: ["ci"]
last_updated: "2026-12-24T17:42:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1066: Give mise a GitHub token in every CI workflow

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

Pull request runs install mise's tools without authenticating to GitHub,
so on shared macOS runners they hit the unauthenticated per-IP API limit
and the "Install dependencies" step fails with 403 Forbidden. Every
`jdx/mise-action` step in every workflow should hand mise the job token
(the run's built-in `GITHUB_TOKEN`), so tool installation stops failing on
rate limits and stops blocking merges. On runs whose ref is not
`refs/heads/main`, a clearing step straight after each mise-action step
withdraws the copy of the job token the action exports, so no later step
can read it, whether the install succeeds or fails. The urgent value is
the `main.yml` pull-request fix; the same token handling deliberately covers
the two places that already authenticate and leave the exported copy
readable by every later step today — the "Guard vendored runtime pins"
job in `runtime-pin-guard.yml` and the ci-experiment gate job — because
one invariant governs every mise-action step.

## Context

On pull request #332, run 51331432786, attempts 1 and 2 (12:50 UTC on
2026-12-23), the macOS integration and E2E jobs failed in "Install
dependencies" (`jdx/mise-action@e6a8b39…`) with 403 Forbidden from
`api.github.com` while installing `ubi:jedisct1/minisign@0.12` and
`ubi:sigstore/cosign@3.1.3` (`ubi:` is mise's backend that installs tools
from GitHub releases). The log warns "No MISE_GITHUB_TOKEN provided. You
may hit GitHub API rate limits" and "mise is making unauthenticated
requests". Unauthenticated requests share a low per-IP limit (60 an hour),
and shared GitHub-hosted runners exhaust it. The failure has blocked merges
repeatedly, and the tooling that merges pull requests now re-runs a job
that fails with a 403 as a known flaky pattern, which costs a full macOS
job each time.

The unauthenticated installs are deliberate. PP-1039 (the self-correcting
cargo cache) gave the test and check jobs `actions: write` and, to keep
that scope away from pull-request code, made every mise-action step in
`main.yml` pass `github_token: ${{ github.ref == 'refs/heads/main' &&
secrets.GITHUB_TOKEN || '' }}` (decision D45 in PP-1039's plan). The
pinned action exports any non-empty `github_token` as `MISE_GITHUB_TOKEN`
to `$GITHUB_ENV`, where every later step of the job can read it. PP-1039's
plan records the threat model: a job token with `actions: write` can
delete caches, artifacts and logs and cancel or re-run workflows. The rule
`MISE_TOKEN_NOT_MAIN_ONLY` in `tests/unit/tasks/rust_cache_rules.py`
enforces the main-only spelling, so pull request runs today carry no token
by design. This work item keeps that protection and closes the gap it
left: the job token must reach mise's install, but its exported copy must
not outlive the install on runs off `main`.

Terms used below:

- **Job token**: the run's built-in `GITHUB_TOKEN` credential.
- **Exported copy**: the job token as mise-action writes it to
  `$GITHUB_ENV` — `MISE_GITHUB_TOKEN`, and any other variable the pinned
  action writes carrying it. Wherever this item names `MISE_GITHUB_TOKEN`
  as a variable (not inside a quoted log line), it means each such
  variable.
- **Off `main`**: any run whose `github.ref` is not `refs/heads/main` —
  pull requests (including those targeting `main`), pushes to other
  branches, `ci-experiment/**` runs and manual dispatches on other refs.
- **Clearing step**: the step the change adds immediately after each
  mise-action step. It runs only off `main`, under `always()` so that it
  runs even when the install fails or the job is cancelled; it writes an
  empty `MISE_GITHUB_TOKEN` to `$GITHUB_ENV` and blanks
  `MISE_GITHUB_TOKEN` in its own `env:`.
- **Withdrawn**: the exported copy is removed for every later step of the
  job, through `$GITHUB_ENV`. A step that blanks the variable in its own
  `env:` only — as the sign steps do — does not withdraw it.
- **Sign steps**: the three `main.yml` steps that carry the signing secret
  `ACCELERATOR_RELEASE_SECRET_KEY` — "Sign prerelease", "Sign stable
  release" and "Sign post-stable prerelease". Each blanks
  `MISE_GITHUB_TOKEN` in its own `env:` today, and the rule
  `JOB_TOKEN_BESIDE_SIGNING_SECRET` enforces that.
- **Generated ci-experiment workflows**: the workflows
  `tasks/ci_experiment/generator.py` builds, one for each `main.yml` job
  it supports (the kept job), each with the gate job from
  `tasks/ci_experiment/gate_job.py`, run on `ci-experiment/**` branches.
- **Cache guard**: PP-1039's cargo cache guard in `main.yml`, which takes
  the job token as its own `GH_TOKEN` on `main` only.
- **Runtime-pin guard**: the "Guard vendored runtime pins" job in
  `runtime-pin-guard.yml`, which takes the job token as its own
  `GH_TOKEN` to open issues for stale pins.
- **Implementation plan**: PP-1066's own plan, still to be written — not
  PP-1039's plan.

## Requirements

1. Every `jdx/mise-action` step in `.github/workflows/*.yml` — 18 in
   `main.yml` and 1 in `runtime-pin-guard.yml` today — and every
   mise-action step in the generated ci-experiment workflows pass
   `github_token: ${{ secrets.GITHUB_TOKEN }}` explicitly, on every ref
   and event, including pull requests from forks (where the job token is
   read-only, which suffices for downloading public releases). That exact
   spelling is required: an absent input relying on the action's default,
   or the equivalent `${{ github.token }}`, does not satisfy this.
2. Off `main`, the exported copy reaches only the mise-action step itself.
   Every mise-action step is
   followed immediately by a clearing step, so no later step of the job,
   the clearing step and steps that run after a failure included, can
   read it. Other deliberate uses of the job token — a step's own
   `GH_TOKEN`, or a step's own `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`
   such as the gate job's "Install the gate's tools" step takes — are
   outside this requirement, as long as the step does not pass the token
   on to later steps. Inside the mise-action step itself the token stays
   readable by everything that step runs, including mise's `postinstall`
   hook (`uv sync`) and the evaluation of `mise env`; this requirement
   accepts that. The user accepted it explicitly: same-repository pull
   request authors already have write access, fork pull requests get a
   read-only token, and the clearing step guards every later step.
3. Runs on `main` keep today's job-long exported copy: nothing withdraws
   it on `main`. Confining it there too is out of scope.
4. The sign steps keep their guarantee that the job token never sits
   beside the signing secret.
5. No workflow's or job's `permissions:` widens, the generated
   ci-experiment workflows included.
6. A test-enforced invariant covers every mise-action step in every
   workflow, and in the workflow generated for every `main.yml` job the
   generator supports. It fails the build-system unit tests, naming the
   job and step, when a mise-action step does not pass the job token
   explicitly, when a later step can read the exported copy off `main`, or
   when the exported copy is withdrawn on `main`. It accepts a step's own
   `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` and still fails when
   such a step passes the token on to a later step, through `$GITHUB_ENV`
   or a job- or workflow-level `env:`. The rule
   `MISE_TOKEN_NOT_MAIN_ONLY` and both its negative cases,
   `a-mise-action-given-the-token-on-every-ref` and
   `a-mise-action-left-to-its-default-token`, are removed, not kept
   beside it.
7. No job's work beyond installing its tools changes: the same tasks run,
   with the same tool versions, matrices and cache keys. The only
   additions allowed are the token handling itself (inputs, `env:` entries
   and clearing steps).
8. D45's record in PP-1039's plan says that its mise-action half is
   superseded by PP-1066, and that its half handing the cache guard
   `GH_TOKEN` on `main` only stays in force; its "Enforced at" and "Pinned
   by" entries drop the removed rule and fixture. Any other PP-1039
   decision whose record states that a pull-request run's mise-action
   step carries no token (D44's cost, D47) is corrected the same way, and
   the threat-model text records that off `main` the token stays readable
   inside the mise-action step itself.
9. The two checks that require the CPU-count report to follow the
   mise-action step directly — the rule `follows_mise_directly` in
   `tests/unit/tasks/cpu_count_report_rules.py` and the generator's check
   in `tasks/ci_experiment/generator.py` — accept exactly one step between
   them, and only when it is the clearing step in its exact recognised
   form (name, condition, `$GITHUB_ENV` write and own `env:` blank). Any
   other step between them still fails, and the existing negative case
   `_set_up_the_runner_between_mise_and_the_report` keeps failing. In the
   generator the clearing step is optional, so experiments begun from
   older `main.yml` arms keep generating.

## Acceptance Criteria

- [x] **Exported variables recorded**: Given the implementation plan, when
  it is read, then it lists every variable the pinned mise-action writes
  to `$GITHUB_ENV` carrying the job token, read from the action's source
  at the pinned commit.
- [x] **Rate-limit budget recorded**: Given the implementation plan, when
  it is read, then it estimates the authenticated GitHub API requests one
  pull-request run and one `main` run make with the job token (mise
  installs plus PP-1039's cache guard); records the busiest hour of runs
  in the last 30 days with warm mise caches against the repository's
  1,000-an-hour limit; records the cold-run estimate (about 5
  authenticated requests per cold job, about 2,025 if every job of that
  hour had been cold, break-even at about 13 fully cold pull-request runs
  an hour); and notes that a change to `mise.toml` makes every cache
  cold. No historical cold-run rate is mined.
- [x] **PR-run authentication check**: Given the change's own pull
  request, when its CI run completes, then each mise-action step's logged
  inputs show `github_token` as `***`; no step of any job it runs logs "No
  MISE_GITHUB_TOKEN provided" or "making unauthenticated requests"; and
  none fails with a 403 from `api.github.com`.
- [x] **PR-run `env:` listing check**: Given the change's own pull request
  run, when the `env:` listing in the log of every step after each
  mise-action step is read, the clearing step included, then
  `MISE_GITHUB_TOKEN` is absent or blank in every job the run executes.
  Both PR-run checks read the run's logs read-only with `gh`; they are the
  live evidence for the 403 and for the `env:` blanks.
- [x] **Runtime-pin guard on `main`**: Given the invariant and its
  fixtures cover `runtime-pin-guard.yml`, and the change has merged, when
  the logs of that workflow's next scheduled run on `main` are read, then
  its mise-action step's logged inputs show `github_token` as `***`, no
  step logs "No MISE_GITHUB_TOKEN provided" or "making unauthenticated
  requests", none fails with a 403 from `api.github.com`, and the clearing
  step shows as skipped. Nobody dispatches the workflow for this check: a
  dispatch cannot open zero issues (`--maximum-new-issues` is at least 1
  and `--open-issues` is hard-coded), so it would act outside the
  repository. The generated ci-experiment workflows do not run on the
  pull request; for them the invariant's fixtures are the evidence.
  Met by scheduled run 51599311981 on `main` at 2026-12-24T13:56Z: the
  mise-action step showed `github_token: ***`, "Withdraw mise's copy of
  the job token" was skipped, and "Guard the vendored runtime pins"
  succeeded with no 403.
- [x] **Invariant passes**: Given every mise-action step in
  `.github/workflows/*.yml` and in the workflow generated for every
  `main.yml` job the generator supports, when the invariant test runs,
  then it passes.
- [x] **Token fixtures**: Given a separate copy of `main.yml`, of
  `runtime-pin-guard.yml` and of a generated ci-experiment workflow for
  each mutation of one mise-action step — token left empty; token made
  main-only; input removed — when the invariant test runs over each copy,
  then it fails naming that job and step (nine fixtures).
- [x] **Confinement fixtures**: Given a separate copy of `main.yml` for
  each of these regressions, when the invariant test runs over it, then it
  fails naming the job and step that can read the exported copy off
  `main`: (a) no clearing step; (b) a step inserted between the
  mise-action step and the clearing step; (c) a clearing step that can be
  skipped off `main`, including one without `always()` that a failed
  install would skip, followed by an `if: always()` step; (d) a clearing
  step that does not blank `MISE_GITHUB_TOKEN` in its own `env:`; (e) a
  clearing step that writes a non-empty value. Each fixture names the
  first step after the mise-action step that can read the exported copy:
  the step after the mise-action step for (a), the inserted step for (b),
  the `if: always()` step for (c), and the clearing step for (d) and (e).
  Regression (a) also has a copy of `runtime-pin-guard.yml` and of a
  generated ci-experiment workflow, each failing the same way.
- [x] **`main` fixture**: Given a copy of `main.yml` whose clearing step
  also runs on `main`, when the invariant test runs over it, then it fails
  naming that job and step; and the sign steps' own `env:` blanks do not
  make the invariant fail.
- [x] **Gate's own token**: Given the generated ci-experiment workflow,
  when the invariant runs over it, then it passes with "Install the
  gate's tools" taking its own
  `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`; and, given a copy in
  which that step writes the token to `$GITHUB_ENV`, and a copy in which
  the gate job's own `env:` carries it, the invariant fails naming the
  step that passes it on or can read it.
- [x] **CPU-count checks step over the clearing step**: Given `main.yml`
  and the generated ci-experiment workflows, when the CPU-count report
  checks and the generator run, then they accept the clearing step
  between the mise-action step and the report; given a copy with any
  other step there, a second clearing step, or a clearing step out of
  its recognised form, both still fail for that job; and given an arm
  without the clearing step, the generator still generates.
- [x] **Old rule removed**: Given the change, when the test suite is read,
  then `rust_cache_rules.py` no longer defines `MISE_TOKEN_NOT_MAIN_ONLY`
  and neither fixture `a-mise-action-given-the-token-on-every-ref` nor
  `a-mise-action-left-to-its-default-token` exists.
- [x] **Sign steps**: Given the workflows after the change, when the
  `JOB_TOKEN_BESIDE_SIGNING_SECRET` check runs, then it passes, and its
  negative case (`_job_token_beside_the_signing_secret`) still fails
  naming the sign step.
- [x] **Permissions unchanged**: Given every workflow file, and the
  workflow generated for every supported `main.yml` job, before and after
  the change, when their `permissions:` blocks at workflow and job level
  are compared, then none grants a scope it did not grant before.
- [x] **Job work unchanged**: Given the same workflows before and after
  the change, with the mise-action `github_token` inputs, the token `env:`
  entries and the clearing steps removed from both, when they are
  compared, then the jobs, steps, commands, matrices and cache-key
  expressions are identical, and `mise.toml` is unchanged.
- [x] **D45 updated**: Given PP-1039's plan, when D45 is read, then it
  records its mise-action half as superseded by PP-1066 and its cache
  guard `GH_TOKEN` half as still in force, and no longer cites
  `MISE_TOKEN_NOT_MAIN_ONLY` or `a-mise-action-given-the-token-on-every-ref`;
  and no other decision there says a pull-request run's mise-action step
  carries no token; and the D44/D45 threat-model text records that off
  `main` the token stays readable inside the mise-action step itself.
- [x] **Full run**: Given the change, when `mise run` runs locally, then
  it exits 0.

## Open Questions

None. Two findings are recorded by the implementation plan rather than
decided here: which variables the pinned action exports carrying the job
token, and the rate-limit budget. The item is re-scoped rather than
expanded in place if any of these turns out true: the action exposes the
token by a route other than `$GITHUB_ENV` variables; the PR-run
authentication check finds a tool installed lazily after the mise-action
step, other than the gate job's own install, which takes its own token; or
the busiest hour of the last 30 days does not fit under the limit with
warm caches.

## Dependencies

- Blocked by: none
- Blocks: none
- External: the GitHub REST API's authenticated rate limit for the job
  token, which is scoped to the repository (1,000 requests an hour) rather
  than the runner's IP. Pull-request installs now draw on it alongside
  every other caller of the job token, including the cache guard on
  `main`. The rate-limit budget criterion checks the fit before merge;
  after merge, a 403 or 429 from `api.github.com` in an authenticated
  install or in the cache guard is the signal it is exhausted. The fallbacks are
  caching mise's downloads (PP-1028) or a different credential; the latter
  needs a repository administrator to provision a secret, is not available
  to fork pull requests, and would re-scope this item.
- External: the pinned `jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d`
  and its export behaviour (see Technical Notes). A later bump of that pin
  must re-check which variables the action writes to `$GITHUB_ENV`.
- External: the mise CLI's `ubi:` and `aqua:` backends reading
  `MISE_GITHUB_TOKEN` during install. A mise version bump must re-check
  that installs stay authenticated; the PR-run authentication check is the
  signal.
- External: the GitHub Actions runner's handling of `$GITHUB_ENV` writes,
  of a step's own `env:` overriding them, and of `always()` steps after a
  failure. The confinement relies on all three. The PR-run `env:` listing
  check confirms the first two on a real run; the third, on a failed
  install, is covered only by confinement fixture (c).
- Related: open pull request #332 (PP-1063) adds "Probe the runner's
  speed" after the CPU-count report in the same 18 `main.yml` jobs and
  widens the generator's check to install, report and probe. Whichever
  lands second rebases: if #332 lands first, this item widens the
  sequence to install, optional clearing step, report and probe; if this
  item lands first, #332 must step over the clearing step.
- Related: PP-1039. This item supersedes the mise-action half of its
  decision D45 (requirement 8).
- Related: PP-1044 records the release job's sign-step evidence on `main`
  runs. Because runs on `main` are unchanged here, that evidence stays
  valid and neither item waits for the other.
- Related: PP-1028 rekeys the mise cache on the same mise-action steps.
  This item leaves cache keys unchanged, so the two can land in either
  order; whichever lands second rebases on the other's step edits.
- Related: PP-1024 owns recurring CI flakes. This item removes the 403
  install flake; retiring the merge tooling's re-run on a 403 belongs
  with PP-1024 once this lands, and is not part of this item.

## Assumptions

- The job token, read-only as it is on fork pull requests, authenticates
  the GitHub API reads mise makes for public releases and lifts them onto
  the authenticated limit. If it did not, a different credential would be
  needed and the scope would change. The fork case is accepted on this
  assumption and the invariant test; it is not verified end to end before
  merge.
- Every tool a job uses is installed in its "Install dependencies" step
  (`install: true`), so withdrawing the exported copy from later steps
  does not send later lazy installs back to unauthenticated requests. The
  "making unauthenticated requests" line in the PR-run authentication
  check would reveal a lazy install in a later step.
- No step after a mise-action step reads the exported copy for its own
  work. The steps that need the job token after install — the
  runtime-pin guard, the gate job's step and the cache guard — each take
  it as their own `GH_TOKEN`, which this item does not change. The gate
  job's mise-action step installs only mise (`install: false`), and its
  next step, "Install the gate's tools", runs `mise install`; that step
  takes the job token as its own `MISE_GITHUB_TOKEN`, so its install stays
  authenticated after the clearing step. If the implementation plan finds
  another step that relies on the exported copy, the item is re-scoped.
- The generator copies a kept job's steps unchanged apart from the
  rewrites it already makes (triggers, repetition, names), so the clearing
  steps survive into the generated workflows; the invariant's run over
  every generated workflow checks this.

## Technical Notes

- The pinned `jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d`
  takes a `github_token` input defaulting to `${{ github.token }}`; when it
  is non-empty the action sets `MISE_GITHUB_TOKEN` through `$GITHUB_ENV`,
  and when it is empty it logs the "No MISE_GITHUB_TOKEN provided" warning
  seen in the failing runs.
- A clearing step's condition combines `always()` with the off-`main`
  test, for example `if: always() && github.ref != 'refs/heads/main'`.
  Post-job steps of other actions run after every main step, so after the
  clearing step.
- `runtime-pin-guard.yml` and the ci-experiment gate job leave
  `github_token` at its default today, so they already authenticate and
  already export the token to later steps on every ref.
- The existing rules and their negative cases live in
  `tests/unit/tasks/rust_cache_rules.py` and
  `tests/unit/tasks/test_rust_cache_workflow.py`.

## Drafting Notes

- Treated the brief's "give every mise-action step the token" as needing to
  respect PP-1039's deliberate main-only decision, which the brief did not
  mention: rather than simply reversing it, the item requires the exported
  copy to be confined to the install step off `main`.
- Chose `task` over `bug`: the unauthenticated installs are a recorded
  design choice whose cost turned out too high, not a defect in code.
- Counted 19 mise-action steps in `.github/workflows/` (18 in `main.yml`,
  1 in `runtime-pin-guard.yml`), not the 21 the brief estimated, plus the
  generated gate job's step.
- Parented under PP-1014, the CI feedback epic; the flaky install is one of
  the untrustworthy signals it targets.
- Planning settled the research's open questions: the CPU-count checks
  step over exactly the recognised clearing step (requirement 9); the gate
  job's tools step takes its own token; the dispatched guard check became
  a read of the next scheduled run on `main`; the budget rests on the
  warm-cache busiest hour plus the cold-run estimate; and both fixtures
  pinning `MISE_TOKEN_NOT_MAIN_ONLY` go.
- Review 1 settled the draft's open question about `main`: runs on `main`
  keep today's exposure, which keeps PP-1044's sign-step evidence valid.
  It also settled the withdrawal mechanism (a clearing step under
  `always()`), so the criteria can name the regressions it must catch.

## References

- Evidence: pull request #332, run 51331432786, attempts 1 and 2
- Related: PP-1039 (introduced the main-only token), PP-1044 (sign-step
  evidence on `main`), PP-1024 (recurring flakes), PP-1028 (caching what
  every CI run downloads)
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- Code: `tests/unit/tasks/rust_cache_rules.py`,
  `tests/unit/tasks/test_rust_cache_workflow.py`,
  `tasks/ci_experiment/generator.py`, `tasks/ci_experiment/gate_job.py`
