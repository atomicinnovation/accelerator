---
type: "pr-description"
id: "333"
title: "[PP-1066] Give mise the job token in every CI workflow and withdraw its copy off main"
date: "2026-12-23T22:47:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1066"
parent: "work-item:PP-1066"
relates_to: ["work-item:PP-1039", "work-item:PP-1044", "work-item:PP-1024", "work-item:PP-1028", "work-item:PP-1063"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/333"
pr_number: 333
tags: ["build-system", "ci", "github-actions", "mise-action", "security", "ci-experiment"]
revision: "11cc2ed3856a216e160ecb452f85160718ccf443"
repository: "accelerator"
last_updated: "2026-12-23T23:25:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1066] Give mise the job token in every CI workflow and withdraw its copy off main

## Summary

Pull request runs installed mise's tools without authenticating to
GitHub, because every `jdx/mise-action` step in `main.yml` passed the job
token on `main` only. The two `ubi:` tools (minisign, cosign) then spent
the shared runner IP's 60-an-hour anonymous allowance, and PR runs failed
with 403s from `api.github.com` (run 51331432786 on PR #332).

This PR hands every mise-action step `github_token: ${{ secrets.GITHUB_TOKEN }}`
on every ref: the 18 in `main.yml`, the one in `runtime-pin-guard.yml`,
and the experiment gate's "Install mise". Off `main`, the step straight
after each one withdraws the copy of the token the action exports to
`$GITHUB_ENV`, under `always()`, so no later step can read it, even after
a failed install. On `main` nothing changes. One test-enforced invariant,
over every workflow file and every generated ci-experiment workflow,
replaces PP-1039's main-only rule.

**Accepted exposure (plan D14).** The user explicitly accepted that, off
`main`, the job token is readable inside the mise-action step itself:
`mise install`, the `postinstall` `uv sync` and the evaluation of
`mise env`. Code a pull request changes and that runs there could copy
the token on under another name for the rest of that step.
Same-repository authors already have write access, and fork pull requests
get a read-only token. The withdrawal step guards against accidental
exposure in every later step, the sign steps included, not against
hostile code inside the install. PP-1039's Decision 14 now records this
threat model.

## Changes

### Recognise the withdrawal step

- `tasks/ci_experiment/job_token.py` defines the one recognised
  withdrawal step:

  ```yaml
  - name: Withdraw mise's copy of the job token
    if: always() && github.ref != 'refs/heads/main'
    env:
      MISE_GITHUB_TOKEN: ""
    run: echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"
  ```

  The `run:` is unquoted so `github_env_writes` reads the value as `""`,
  and the condition lives in `if:` because the pin guard forbids `${{` in
  any `run:`.
- `installer_before` steps over exactly one such withdrawal. The CPU-count
  report rule and the experiment generator use it, so every job reads
  install → withdrawal → CPU-count report → runner-speed probe. Any other
  step between them, two withdrawals or a malformed one are still
  refused.

### Hand mise the job token everywhere

- `main.yml`: all 18 mise-action steps take the job token on every ref,
  each followed by the withdrawal step.
- `runtime-pin-guard.yml`: its mise-action step takes the token
  explicitly, followed by the withdrawal step. It runs only on `main`,
  so the withdrawal is always skipped there.
- The experiment gate (`gate_job.py`): "Install mise" takes the token and
  is followed by the withdrawal. "Install the gate's tools", which runs
  `mise install` for uv and python, takes its own
  `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` in its `env:`, so that
  install stays authenticated without the exported copy. `gate_job.py`
  now imports `job_token.py`, so both join the gate closure. Admission
  therefore refuses any experiment whose base predates this change until
  it is rebased onto `main`.
- The generator refuses, with `JobTokenNotWithdrawnError`, an arm whose
  kept job hands mise the job token without withdrawing it. The check
  runs after the CPU-count and probe checks. Arms from before this change
  carry the main-only token, export nothing off main and still generate.

### One invariant over every workflow

- `tests/unit/tasks/job_token_rules.py` and `test_job_token_workflow.py`
  hold every `.github/workflows/*.yml` and every generated experiment
  workflow (13 jobs, their OSes, both cache policies) to the invariant.
  Every mise-action step must hand mise the job token, and the
  recognised withdrawal must follow it. Off `main`, no later step may
  read the exported copy or re-export it under another name. On `main`,
  the copy must not be withdrawn. The mise-action ref and mise `version:`
  must be the audited ones, and no mise config may mention `GITHUB_TOKEN`
  or load `_.source` / `_.file` into `[env]`.
- PP-1039's `MISE_TOKEN_NOT_MAIN_ONLY` and its two fixtures are gone.
  `JOB_TOKEN_BESIDE_SIGNING_SECRET` and the cache guard's main-only
  `GH_TOKEN` are unchanged.
- The gate simulator in `test_gate.py` now models `$GITHUB_ENV` and the
  job token (`runner_expressions.py`). It proves that mise exports the
  token, that the tools step holds its own, and that the gate step sees
  none.

### Records

- PP-1039's plan: D45's mise-action half is marked superseded by PP-1066,
  D44 and D47 point at it, and Decision 14 gains the threat-model note.
  No log entry's decision, alternatives, why or cost is rewritten.
- The PP-1066 work item, its review, the research, the plan and its
  review are included.

## Context

- Work item: `meta/work/PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Plan: `meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Research: `meta/research/codebase/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Supersedes the mise-action half of PP-1039's D45.

**Rate-limit budget.** PR installs now draw on the job token's 1,000
requests an hour per repository, shared with `main`, releases and the
experiment gate. A warm mise cache costs nothing. A fully cold PR run
costs about 75 requests, so break-even is about 13 fully cold PR runs in
one hour. The busiest hour of the last 30 days would have cost about 30.
If the limit binds, the plan's "Rate-limit budget" section gives the
signal, the response and a one-change rollback.

## Testing

- [x] Each phase ran red → green. `mise run test:unit:tasks --filter job_token`
      and `--filter ci_experiment` pass.
- [x] The bare `mise run` exited 0 after Phase 5 and after Phase 6.
- [x] **Permissions and job work unchanged**: a scratch script loaded both
      workflow files from `main@origin` and from this change. It removed
      the mise-action `github_token` inputs, the withdrawal steps and the
      gate tools step's `MISE_GITHUB_TOKEN`, and the documents were equal.
      The same held for 17 rendered experiment workflows (every measured
      job and OS), rendered here and in a throwaway workspace at
      `main@origin`.
- [x] `mise.toml` is unchanged.
- [x] This PR's own run (51457043287): `github_token: ***` in all 15
      mise-action steps that ran, no "No MISE_GITHUB_TOKEN provided" or
      "making unauthenticated requests" line, no 403 from
      `api.github.com`, every withdrawal step ran, and `MISE_GITHUB_TOKEN`
      blank or absent in every later step's `env:`.
- [x] The bare `mise run` exited 0 on the final change.
- [ ] After merge: the first `Main` push run skips every withdrawal step,
      and the next scheduled runtime-pin guard run (never dispatched)
      shows the token and no unauthenticated-request warning.

## Notes for Reviewers

- The fork-PR path is accepted on the work item's assumption: fork runs
  get a read-only job token. No step tests it.
- On `main` the token stays exported for the whole job, as before, so
  PP-1044's sign-step evidence still holds. The sign steps keep their own
  `MISE_GITHUB_TOKEN: ""` blanks.
- Caching mise's downloads (PP-1028) and teaching the merge tooling to
  tell a rate-limit 403 from the old per-IP one (PP-1024) are follow-ups.
