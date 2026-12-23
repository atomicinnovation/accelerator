---
type: "work-item"
id: "PP-1066"
external_id: "PP-1066"
aliases: ["draft-7hqab3"]
title: "Give mise a GitHub token in every CI workflow"
date: "2026-12-23T13:40:01+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1039", "work-item:PP-1024", "work-item:PP-1028"]
tags: ["ci"]
last_updated: "2026-12-23T13:40:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1066: Give mise a GitHub token in every CI workflow

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Pull request runs install mise's tools without authenticating to GitHub,
so on shared macOS runners they hit the unauthenticated per-IP API limit
and the "Install dependencies" step fails with 403 Forbidden. Every
`jdx/mise-action` step in every workflow should hand mise the run's
built-in `GITHUB_TOKEN`, without exposing that token to the code a pull
request runs after install, so tool installation stops failing on rate
limits and stops blocking merges.

## Context

On pull request #332, run 51331432786, attempts 1 and 2 (12:50 UTC on
2026-12-23), the macOS integration and E2E jobs failed in "Install
dependencies" (`jdx/mise-action@e6a8b39…`) with 403 Forbidden from
`api.github.com` while installing `ubi:jedisct1/minisign@0.12` and
`ubi:sigstore/cosign@3.1.3`. The log warns "No MISE_GITHUB_TOKEN provided.
You may hit GitHub API rate limits" and "mise is making unauthenticated
requests". Unauthenticated requests share a low per-IP limit (60 an hour),
and shared GitHub-hosted runners exhaust it. The failure has blocked merges
repeatedly, and the merge tooling now re-runs on a 403 as a known flaky
pattern, which costs a full macOS job each time.

The unauthenticated installs are deliberate. PP-1039 (the self-correcting
cargo cache) gave the test and check jobs `actions: write` and, to keep
that scope away from pull-request code, made every mise-action step pass
`github_token: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN
|| '' }}`. The pinned action exports any non-empty `github_token` as
`MISE_GITHUB_TOKEN` to `$GITHUB_ENV`, where every later step of the job can
read it, and the threat model recorded there is that such a token can
delete caches, artifacts and logs and cancel or re-run workflows. The rule
`MISE_TOKEN_NOT_MAIN_ONLY` in `tests/unit/tasks/rust_cache_rules.py`
enforces the main-only spelling, so pull request runs today carry no token
by design. This work item keeps that protection and closes the gap it left:
the token must reach mise's install, but must not outlive it on runs
outside `main`.

## Requirements

1. Every `jdx/mise-action` step in `.github/workflows/*.yml` — 18 in
   `main.yml` and 1 in `runtime-pin-guard.yml` today — and the mise-action
   step of the generated `ci-experiment` gate job authenticate mise's tool
   installs with the run's built-in `GITHUB_TOKEN`, on every ref and event,
   including pull requests from forks (where that token is read-only, which
   suffices for downloading public releases).
2. On runs outside `main`, no step after the install can read the token
   through `MISE_GITHUB_TOKEN` (or any other variable the install sets);
   only the install itself sees it. Runs on `main` keep today's exposure.
3. The sign steps keep their guarantee that the job token never sits beside
   the signing secret.
4. No workflow's or job's `permissions:` widens.
5. A test-enforced invariant covers every mise-action step in every
   workflow, the generated `ci-experiment/**` workflows included: a step
   that does not hand mise the token, or that leaves the token readable by
   later steps outside `main`, fails the build-system unit tests. It
   replaces the main-only rule rather than contradicting it.
6. No job's work beyond installing its tools changes: the same tasks run,
   with the same tool versions, matrices and cache keys.

## Acceptance Criteria

- [ ] Given the change's own pull request, when its CI run completes, then
  no job's "Install dependencies" step logs "No MISE_GITHUB_TOKEN provided"
  or "making unauthenticated requests", and none fails with a 403 from
  `api.github.com`.
- [ ] Given each `jdx/mise-action` step in `.github/workflows/*.yml` and in
  the generated ci-experiment workflows, when the invariant test runs, then
  it passes; and given a copy of any workflow with one mise-action step's
  token removed (left empty or made main-only), when the test runs over it,
  then it fails naming that job and step.
- [ ] Given a copy of a workflow in which a step after a mise-action step
  can read `MISE_GITHUB_TOKEN` on a run outside `main`, when the invariant
  test runs over it, then it fails naming that job.
- [ ] Given the change's pull request run, when a step after "Install
  dependencies" prints whether `MISE_GITHUB_TOKEN` is set (a check the plan
  adds, or an equivalent test-asserted workflow property), then it is
  unset or empty.
- [ ] Given every workflow file before and after the change, when their
  `permissions:` blocks at workflow and job level are compared, then none
  grants a scope it did not grant before.
- [ ] Given the change, when `mise run` runs locally, then it exits 0.

## Open Questions

- Should runs on `main` also confine the token to the install step, for a
  single rule everywhere, or keep today's job-long `MISE_GITHUB_TOKEN`? The
  draft keeps `main` unchanged; the plan should confirm nothing on `main`
  relies on the exported copy before deciding.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The built-in `GITHUB_TOKEN`, read-only as it is on fork pull requests,
  authenticates the GitHub API reads mise's `ubi:` backend makes for public
  releases and lifts them onto the authenticated limit. If it did not, a
  different credential would be needed and the scope would change.
- Every tool a job uses is installed in its "Install dependencies" step
  (`install: true`), so withdrawing the token from later steps does not
  send later lazy installs back to unauthenticated requests.

## Technical Notes

- The pinned `jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d`
  takes a `github_token` input defaulting to `${{ github.token }}`; when it
  is non-empty the action sets `MISE_GITHUB_TOKEN` through `$GITHUB_ENV`,
  and when it is empty it logs the "No MISE_GITHUB_TOKEN provided" warning
  seen in the failing runs. The step-level `env:` alternative would scope
  the token to the action's own step, but the action's export still reaches
  later steps unless something clears it; one candidate is a step after
  install that writes an empty `MISE_GITHUB_TOKEN` to `$GITHUB_ENV`, as the
  sign steps already blank it in their own `env:`. The plan chooses.
- `runtime-pin-guard.yml` and the ci-experiment gate job
  (`tasks/ci_experiment/gate_job.py`) leave `github_token` at its default
  today, so they already authenticate; the invariant must state the token
  explicitly or accept the default deliberately, and must cover the exposure
  rule for them too.
- The existing rule and its negative cases live in
  `tests/unit/tasks/rust_cache_rules.py` and
  `tests/unit/tasks/test_rust_cache_workflow.py`
  (`_mise_token_on_every_ref` currently expects a failure).

## Drafting Notes

- Treated the brief's "give every mise-action step the token" as needing to
  respect PP-1039's deliberate main-only decision, which the brief did not
  mention: rather than simply reversing it, the draft requires the token to
  be confined to the install step off `main`. A reviewer who accepts the
  wider exposure could drop requirement 2.
- Chose `task` over `bug`: the unauthenticated installs are a recorded
  design choice whose cost turned out too high, not a defect in code.
- Counted 19 mise-action steps in `.github/workflows/` (18 in `main.yml`,
  1 in `runtime-pin-guard.yml`), not the 21 the brief estimated, plus the
  generated gate job's step.
- Parented under PP-1014, the CI feedback epic; the flaky install is one of
  the untrustworthy signals it targets.

## References

- Evidence: pull request #332, run 51331432786, attempts 1 and 2
- Related: PP-1039 (introduced the main-only token), PP-1024 (recurring
  flakes), PP-1028 (caching what every CI run downloads)
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
