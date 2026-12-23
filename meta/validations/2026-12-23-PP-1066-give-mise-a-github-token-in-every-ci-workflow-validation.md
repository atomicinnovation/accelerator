---
type: "plan-validation"
id: "2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow-validation"
title: "Validation Report: Give Mise a GitHub Token in Every CI Workflow Implementation Plan"
date: "2026-12-23T23:17:00+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"
tags: ["build-system", "ci", "github-actions", "mise-action", "security", "ci-experiment"]
last_updated: "2026-12-23T23:17:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Give Mise a GitHub Token in Every CI Workflow Implementation Plan

### Implementation Status

✓ Phase 1: Start from `main` with PR #332 - Fully implemented
✓ Phase 2: Recognise the withdrawal step, and let the CPU-count report
  follow it - Fully implemented
✓ Phase 3: Hand mise the job token in `main.yml` and withdraw it off main
  - Fully implemented
✓ Phase 4: The runtime-pin guard - Fully implemented
✓ Phase 5: The generated ci-experiment workflows and the gate - Fully
  implemented
✓ Phase 6: Record the supersession in PP-1039's plan - Fully implemented
✓ Phase 7: Verify on the change's own pull request - Every pre-merge
  check done; the two post-merge checks remain open by design

### Automated Verification Results

✓ The bare `mise run` exits 0 on the final change, with no flaky re-run
  (`test:unit:tasks` 11185 passed, 1 skipped)
✓ PR #333's run 51457043287 succeeded on head `997e8f4a`
✓ Stripped comparison against `main@origin`: `main.yml` and
  `runtime-pin-guard.yml` equal once the token inputs, withdrawal steps
  and the gate tools step's own token are removed; the same for 17
  rendered experiment workflows, rendered here and in a throwaway
  workspace at `main@origin` (forgotten and deleted afterwards)
✓ `jj diff --from main@origin --to @ mise.toml` prints nothing
✓ Every active Decision Log anchor appears on exactly one line of its file
  (D1, D2, D5, D7, D10–D12, D15–D24; the others name no code)
✓ `accelerator corpus frontmatter validate` passes on the plan

### Code Review Findings

#### Matches Plan:

- All 18 `main.yml` and the one `runtime-pin-guard.yml` mise-action steps
  pass `github_token: ${{ secrets.GITHUB_TOKEN }}`, each followed directly
  by the recognised withdrawal step under
  `always() && github.ref != 'refs/heads/main'`.
- The gate's "Install mise" takes the token and is followed by the
  withdrawal; "Install the gate's tools" takes its own
  `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
- `installer_before` steps over exactly one withdrawal for the CPU-count
  rule and the generator; the generator refuses an arm that hands mise
  the token without withdrawing it (`JobTokenNotWithdrawnError`).
- `job_token_rules.py` and `test_job_token_workflow.py` hold every
  workflow file and every generated workflow; `MISE_TOKEN_NOT_MAIN_ONLY`
  and its two fixtures are gone from `tests/`, `tasks/` and
  `.github/`.
- PP-1039's D44, D45, D47 and Decision 14 point at PP-1066 without any
  log entry's decision, alternatives, why or cost being rewritten.

#### Deviations from Plan:

- None beyond those logged as implementation decisions (D14–D24), each
  recorded with its reason in the Decision Log.

#### Potential Issues:

- Pull-request installs now share the job token's 1,000-an-hour limit
  with `main` and releases. The plan's budget puts break-even at about 13
  fully cold PR runs in one hour, and gives the signal, response and a
  one-change rollback.
- Off `main` the token is readable inside the mise-action step itself;
  the user explicitly accepted this (D14).

### PR-Run Evidence

From `gh run view 51457043287 --log`:

- `github_token: ***` in all 15 mise-action steps that ran (the two
  measurement-harness jobs were skipped by their condition).
- No "No MISE_GITHUB_TOKEN provided" or "making unauthenticated requests"
  line; no mention of `api.github.com`; the only `403`/`401` matches are
  test names and nextest counters.
- All 15 withdrawal steps ran. Every `MISE_GITHUB_TOKEN:` env listing in
  the run is blank; the only non-blank mention is the action's own
  `Setting MISE_GITHUB_TOKEN=***`.

### Manual Testing Required:

1. After merge:
  - [ ] In the first `Main` push run on `main`, every "Withdraw mise's
        copy of the job token" step is skipped and the sign steps' `env:`
        listings match a pre-merge `main` run's.
  - [ ] The next scheduled runtime-pin guard run (never dispatched) shows
        `github_token: ***`, no unauthenticated-request warning, no 403,
        and the withdrawal step skipped.

### Recommendations:

- Read the two post-merge runs above once they exist, and tick the
  plan's last two boxes then.
- If a rate-limit 403 appears in an authenticated install, follow the
  plan's "Rate-limit budget" response before re-running.
