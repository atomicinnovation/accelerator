---
type: "plan"
id: "2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"
title: "Give Mise a GitHub Token in Every CI Workflow Implementation Plan"
date: "2026-12-23T14:10:44+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1066"
parent: "work-item:PP-1066"
derived_from: ["codebase-research:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"]
relates_to: ["plan:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
tags: ["build-system", "ci", "github-actions", "mise-action", "security", "ci-experiment"]
revision: "a5c104884bbf560d9d056179250559b52f5b5fcf"
repository: "accelerator"
last_updated: "2026-12-23T14:10:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Give Mise a GitHub Token in Every CI Workflow Implementation Plan

## Overview

Every `jdx/mise-action` step — 18 in `main.yml`, 1 in
`runtime-pin-guard.yml`, and the generated ci-experiment gate's — passes
`github_token: ${{ secrets.GITHUB_TOKEN }}` on every ref, so mise installs
authenticate and pull-request runs stop failing with 403s from
`api.github.com`. Off `main`, a step straight after each mise-action step
withdraws the copy of the token the action exports to `$GITHUB_ENV`, under
`always()`, so no later step can read it, even after a failed install. On
`main` nothing changes. One test-enforced invariant, over every workflow
file and every generated ci-experiment workflow, replaces PP-1039's
main-only rule.

## Current State Analysis

- Every `main.yml` mise-action step passes
  `github_token: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`
  (folded `>-`), e.g. `.github/workflows/main.yml:47-55`. Off `main` the
  input is empty, the action logs "No MISE_GITHUB_TOKEN provided", and the
  two `ubi:` tools install unauthenticated. On run 51331432786 (PR #332)
  that hit the shared runner IP's 60-an-hour limit.
- `tests/unit/tasks/rust_cache_rules.py:112-114, 380-390` defines
  `MISE_TOKEN_NOT_MAIN_ONLY`; it is pinned by two fixtures in
  `tests/unit/tasks/test_rust_cache_workflow.py:213-222, 429-438`
  (`a-mise-action-left-to-its-default-token`,
  `a-mise-action-given-the-token-on-every-ref`).
- `runtime-pin-guard.yml:34-40` and the gate's "Install mise"
  (`tasks/ci_experiment/gate_job.py:57-69`) leave `github_token` at the
  action's default, so they export the token to every later step on every
  ref.
- The gate's mise-action runs with `install: false`; its next step,
  "Install the gate's tools" (`gate_job.py:70-76`), runs `mise install` for
  uv and python, which reaches `api.github.com`. A withdrawal straight
  after "Install mise" would make that install unauthenticated.
- Two checks require the CPU-count report to follow mise-action
  *directly*: `follows_mise_directly`
  (`tests/unit/tasks/cpu_count_report_rules.py:61-62`, used by
  `has_the_right_form` at `:65-71`) and
  `_reports_cpu_counts_once_its_tools_are_installed`
  (`tasks/ci_experiment/generator.py:172-180`). A step between them fails
  both today.
- `JOB_TOKEN_BESIDE_SIGNING_SECRET` (`rust_cache_rules.py:393-418`) keeps
  a sticky "mise exports the token" flag and passes the sign steps on
  their own `MISE_GITHUB_TOKEN: ""` blanks. With the new token spelling the
  flag is still set, and the sign steps still pass; it needs no change.
- The gate simulator in `tests/unit/tasks/ci_experiment/test_gate.py:483-537`
  runs the canonical gate's steps locally but models neither `$GITHUB_ENV`
  nor `${{ secrets.GITHUB_TOKEN }}`; the action model in
  `tests/unit/tasks/ci_experiment/mise_action.py:57` treats `github_token`
  as a literal value.
- PR #332 (PP-1063) is open (`gh pr view 332`: `OPEN`, checked at
  2026-12-23 14:10 UTC). It adds "Probe the runner's speed" after the
  CPU-count report in the same 18 jobs and replaces the generator's
  pairwise check with `_measured_setups(job)`, consecutive
  `(installs, reports, probes)` triples. This plan is written against
  `main` as it is, with Phase 6 to absorb #332.

### Variables the pinned action exports carrying the job token

Read from `jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d`
(`src/index.ts`, `action.yml`):

| Variable | Carries the token | Route |
|---|---|---|
| `MISE_GITHUB_TOKEN` | **yes** — the `github_token` input, when non-empty and not already set in the step's environment (`setEnvVars`, `:246-282`) | `core.exportVariable` → `$GITHUB_ENV` and the action's own `process.env` |
| `MISE_EXPERIMENTAL`, `MISE_LOG_LEVEL`, `MISE_TRUSTED_CONFIG_PATHS`, `MISE_YES` | no | `$GITHUB_ENV` |
| `PATH` additions | no | `core.addPath` |
| `mise env --json` exports (`exportMiseEnv`, `:156-209`) | no — locally with a sentinel token they were `CARGO_HOME`, `GOBIN`, `GOROOT`, `PATH`, `RUSTUP_HOME`, `RUSTUP_TOOLCHAIN`, `VIRTUAL_ENV` | `$GITHUB_ENV` |
| `MISE_WINGS_ENABLED` | no, and only when `wings_enabled` is set (never) | `$GITHUB_ENV` |

No other route: the only output is `cache-hit`, saved state holds only
`PRIMARY_KEY` and `MISE_DIR`, and the action has no post step. So
`MISE_GITHUB_TOKEN` is the one variable to withdraw. The action never calls
`setSecret`; the runner masks `secrets.GITHUB_TOKEN` itself.

### Rate-limit budget

The job token's REST limit is 1,000 requests an hour, per repository.

- **One cold job** makes about 5 authenticated requests, all from the two
  `ubi:` tools (minisign 3, cosign 2). The aqua tools, `jq` and `shfmt`
  download through `mise.lock` URLs on `github.com/.../releases/download`,
  outside the REST limit. A warm mise cache makes none.
- **One pull-request run** executes 15 mise-action jobs (three two-OS
  matrices included): 0 requests warm, about 75 cold. The cache guard
  takes no token off `main`.
- **One `main` push run** executes about 19 mise-action jobs: 0 warm, about
  95 cold, plus about 10 `gh cache list` calls from the cache guard and a
  few from the finalise steps.
- **The busiest hour of the last 30 days** (2026-11-23 to 2026-12-23) was
  2026-11-24 19:00 UTC: 27 `Main` pull-request runs, at most 3 `main`
  pushes. Every mise install that ran in it was a cache hit, so it would
  have cost about 0 from mise plus about 30 from the cache guard: well
  under 1,000.
- **Cold estimate**: had all 27 runs been fully cold, about 27 × 15 × 5 ≈
  2,025 requests, over the limit. Break-even is about 13 fully cold
  pull-request runs in one hour.
- **What makes caches cold**: the mise cache key hashes every `mise*.toml`
  and `mise*.lock`, exact key only. `mise.toml` holds every task, so any
  merge that changes it sends every open pull request's next run cold
  until `main`'s push run saves the new key — the pattern behind the
  incident on PR #332. Merging #332 itself is such a change.
- The gate's own uv/python install makes at least one request per
  experiment attempt (28 experiment pushes in 30 days); the daily pin
  guard a handful. Both are negligible.
- If the limit ever binds, the signal is a 403 or 429 from
  `api.github.com` in an authenticated install or the cache guard; the
  mitigation is PP-1028 (caching mise's downloads).

## Desired End State

- All 19 mise-action steps in `.github/workflows/*.yml`, and the gate's
  "Install mise" in every generated workflow, pass
  `github_token: ${{ secrets.GITHUB_TOKEN }}`.
- Each is followed immediately by:

  ```yaml
  - name: Withdraw mise's copy of the job token
    if: always() && github.ref != 'refs/heads/main'
    env:
      MISE_GITHUB_TOKEN: ""
    run: echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"
  ```

- The gate's "Install the gate's tools" takes its own
  `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
- `tests/unit/tasks/job_token_rules.py` and
  `tests/unit/tasks/test_job_token_workflow.py` enforce the invariant;
  `MISE_TOKEN_NOT_MAIN_ONLY` and its two fixtures are gone.
- The CPU-count rule and the generator accept exactly the recognised
  withdrawal step between mise-action and the report (and, once #332
  lands, before the probe).
- PP-1039's plan records D45's mise-action half as superseded.

Verify with `mise run` (exit 0), then the PR-run log checks in Phase 7.

### Key Discoveries

- `github_env_writes` (`tests/unit/tasks/workflow_model.py:53-65`) reads
  `NAME="` as the value `"`, so the withdrawal writes the unquoted
  `echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"`, which it reads as `""`.
- `test_vendor_pin_guard_workflow.py:83-85` forbids `${{` in any `run:` of
  the pin guard, so the condition lives in `if:` and the `run:` is literal.
- The generator copies step `if:` conditions verbatim
  (`test_generator.py:272-276`), so `main.yml`'s withdrawal steps reach the
  generated workflows, where `github.ref` is never `main`.
- The ci-experiment guard rejects only job-level status checks
  (`guard.py:381-387`), and allows `secrets.GITHUB_TOKEN`
  (`guard.py:43-45`); the gate's new step and own token pass it.
- `rust_cache_findings` is asserted to report exactly one rule per fixture
  (`test_rust_cache_workflow.py:586-596`); the new invariant lives in its
  own module so it cannot disturb that.

## What We're NOT Doing

- Withdrawing the token on `main` (requirement 3); PP-1044's sign-step
  evidence stays valid.
- Changing permissions, tasks, tool versions, matrices or cache keys, or
  `mise.toml`.
- Dispatching `runtime-pin-guard.yml` — a dispatch opens real issues.
- Mining historical cold-run rates for the budget.
- Retiring the merge tooling's re-run on a 403 (PP-1024).
- Caching mise's downloads (PP-1028).
- Changing `JOB_TOKEN_BESIDE_SIGNING_SECRET` or the cache guard's
  main-only `GH_TOKEN` (`GUARD_WITHOUT_JOB_TOKEN`, D45's other half).
- Editing the historical baseline-inventory snapshot under
  `meta/measurements/` that still lists the removed fixture ids.

## Implementation Approach

Build the shared recogniser first, so the checks that pin step order learn
to step over the withdrawal before any workflow carries one (Phase 1).
Then introduce the invariant and the workflow changes one surface at a
time — `main.yml` (Phase 2), `runtime-pin-guard.yml` (Phase 3), the
generated workflows and gate (Phase 4) — each widening the set of
workflows the invariant holds before changing the workflow, so every phase
starts red. Phase 5 updates PP-1039's record; Phase 6 absorbs PR #332 when
it lands; Phase 7 verifies on the change's own PR run.

Each phase leaves `mise run` green and can merge alone. Every phase runs
red → green → refactor: write the failing test, watch it fail for the
stated reason, make it pass with the least code, then tidy.

Domain vocabulary used throughout: the **job token**
(`secrets.GITHUB_TOKEN`), mise's **exported copy** (`MISE_GITHUB_TOKEN` in
`$GITHUB_ENV`), the **withdrawal step** (the work item's clearing step),
**off main** and **on main** runs, and a **failed install**.

## Phase 1: Recognise the withdrawal step, and let the CPU-count report follow it

### Overview

A single recogniser decides whether a step is the withdrawal step in its
exact form. Both CPU-count checks treat "mise-action, then optionally
exactly one withdrawal step" as "its tools are installed". No workflow
changes.

### Changes Required

#### 1. The withdrawal step's canonical form

**File**: `tasks/ci_experiment/job_token.py` (new)

Production code, because the generator and the gate job use it; the test
rules import it as `cpu_count_report_rules.py` already imports
`tasks.ci_experiment.branches`.

```python
from typing import Any

from .workflow import Step

JOB_TOKEN = "${{ secrets.GITHUB_TOKEN }}"
EXPORTED_JOB_TOKEN = "MISE_GITHUB_TOKEN"
WITHDRAWAL_STEP_NAME = "Withdraw mise's copy of the job token"
OFF_MAIN_EVEN_AFTER_A_FAILURE = "always() && github.ref != 'refs/heads/main'"
WITHDRAW_THE_EXPORTED_COPY = f'echo {EXPORTED_JOB_TOKEN}= >> "$GITHUB_ENV"'


def job_token_withdrawal() -> dict[str, Any]:
    return {
        "name": WITHDRAWAL_STEP_NAME,
        "if": OFF_MAIN_EVEN_AFTER_A_FAILURE,
        "env": {EXPORTED_JOB_TOKEN: ""},
        "run": WITHDRAW_THE_EXPORTED_COPY,
    }


def withdraws_the_exported_job_token(step: Step) -> bool:
    return {
        **step.definition,
        "run": step.run_text.strip(),
    } == job_token_withdrawal()
```

**Tests first** — `tests/unit/tasks/ci_experiment/test_job_token.py` (new):

- `test_the_canonical_withdrawal_is_recognised`
- `test_a_withdrawal_written_as_a_block_scalar_is_recognised` (`run` with
  a trailing newline)
- parametrised `test_a_step_out_of_the_withdrawal_form_is_not_recognised`
  over: renamed; `if` without `always()`; `if: always()` (runs on main);
  no own `env:` blank; own `env:` carrying the job token; writing a
  non-empty value; an extra key (`continue-on-error: true`); an unrelated
  `run:` step.

#### 2. The CPU-count rule

**File**: `tests/unit/tasks/cpu_count_report_rules.py`

Replace `follows_mise_directly` with a rule that steps over one
withdrawal:

```python
def follows_mise_once_its_tools_are_installed(
    job: Mapping, step_index: int
) -> bool:
    preceding = list(steps_of(job)[:step_index])
    if preceding and withdraws_the_exported_job_token(Step(preceding[-1])):
        preceding.pop()
    return bool(preceding) and preceding[-1].get("uses", "").startswith(
        MISE_ACTION
    )
```

`has_the_right_form` calls it in place of `follows_mise_directly`.

**Tests first** — `tests/unit/tasks/test_cpu_count_report_workflow.py`:

- `test_a_report_after_mises_withdrawal_step_has_the_right_form`: insert
  `job_token_withdrawal()` between `check-cli`'s mise-action and report;
  `jobs_with_the_wrong_cpu_count_form` is `[]`. Red today.
- Add to `_BAD_CPU_COUNT_FORM_MUTATIONS`, each expecting `["check-cli"]`:
  - `_withdraw_the_token_twice_before_the_report` (two withdrawal steps);
  - `_set_up_the_runner_between_the_withdrawal_and_the_report`
    (withdrawal, then `sudo apt-get install --yes acl`, then report);
  - `_a_withdrawal_that_runs_on_main_before_the_report` (`if: always()`).
- `_set_up_the_runner_between_mise_and_the_report` stays as it is and
  keeps failing.

#### 3. The generator

**File**: `tasks/ci_experiment/generator.py`

```python
def _reports_cpu_counts_once_its_tools_are_installed(job: Job) -> bool:
    return any(
        reports.run_text.strip() == REPORT_CPU_COUNTS
        and reports.condition is None
        and not reports.continues_on_error
        and _tools_installed_before(job.steps, index)
        for index, reports in enumerate(job.steps)
    )


def _tools_installed_before(steps: Sequence[Step], index: int) -> bool:
    preceding = list(steps[:index])
    if preceding and withdraws_the_exported_job_token(preceding[-1]):
        preceding.pop()
    return bool(preceding) and preceding[-1].action == MISE_ACTION
```

Drop the now-unused `itertools` import. `CpuCountsNotReportedError`'s
message ("straight after installing its tools") stays true.

**Tests first** — `tests/unit/tasks/ci_experiment/test_generator.py`:

- `test_a_job_whose_tools_are_installed_and_withdrawn_before_reporting_is_generated`:
  insert the withdrawal into `check-cli` of a copy of `main`; generation
  succeeds and the generated job keeps the withdrawal step between
  mise-action and the report. Red today (`CpuCountsNotReportedError`).
- `test_an_arm_without_the_withdrawal_still_generates` — the live
  `main.yml` before Phase 2 is that arm; after Phase 2 the test removes
  the withdrawal from a copy. Passes from the start; it guards older arms.
- Add to the parametrised refusal test
  (`test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`):
  `_set_up_the_runner_between_the_withdrawal_and_the_report`,
  `_withdraw_the_token_twice_before_reporting`,
  `_withdraw_in_a_form_that_runs_on_main_before_reporting`.
  `_set_up_the_runner_before_reporting` stays.

### Success Criteria

#### Automated Verification

- [ ] New tests fail first, for the stated reason:
      `mise run test:unit:tasks --filter "withdrawal or withdraw"`
- [ ] Build-system unit tests pass: `mise run test:unit:tasks`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `_set_up_the_runner_between_mise_and_the_report` and
      `_set_up_the_runner_before_reporting` are unchanged and still fail.

---

## Phase 2: Hand mise the job token in `main.yml` and withdraw it off main

### Overview

Add the invariant, held over `main.yml`; give all 18 mise-action steps the
job token and a withdrawal step; remove the main-only rule and both its
fixtures.

### Changes Required

#### 1. The invariant

**File**: `tests/unit/tasks/job_token_rules.py` (new)

```python
@unique
class Rule(StrEnum):
    JOB_TOKEN_NOT_HANDED_TO_MISE = (
        "a mise-action step does not pass the job token explicitly"
    )
    JOB_TOKEN_READABLE_OFF_MAIN = (
        "a step after mise-action can read the job token off main without "
        "having been handed it, or passes it on to later steps"
    )
    EXPORTED_COPY_WITHDRAWN_ON_MAIN = (
        "a step withdraws mise-action's exported copy of the job token on "
        "main"
    )


@dataclasses.dataclass(frozen=True)
class Finding:
    rule: Rule
    job: str
    step: str
```

A `Run` value models one way a job can unfold — `on_main` or off, after a
successful or a failed install — and answers `reaches(step)`:

- after a failed install, only a step whose `if:` calls `always()`,
  `failure()` or `cancelled()` runs;
- a `github.ref == 'refs/heads/main'` / `!= 'refs/heads/main'` test in an
  `&&`-only condition is evaluated against the run; any condition with
  `||` or `!` negation is taken as "may run".

The four runs are off/on main × succeeded/failed install.

For each mise-action step:

1. **Token** — `with.github_token`, whitespace-normalised, must equal
   `JOB_TOKEN`; otherwise `JOB_TOKEN_NOT_HANDED_TO_MISE` naming the job and
   the mise-action step.
2. **Exports on this run?** — absent input: yes (the action's default);
   `''`: no; `MAIN_ONLY_JOB_TOKEN` (imported from `rust_cache_rules`, which
   keeps it for the cache guard): only on main; anything else non-empty:
   yes.
3. **Off main** — for each off-main run, walk the later steps up to the
   next mise-action step, skipping steps the run does not reach. A
   reached step is *exposed* when it lacks its own `MISE_GITHUB_TOKEN` in
   `env:` and either the copy is still exported or the job or workflow
   `env:` carries a non-empty `MISE_GITHUB_TOKEN`. A reached step that
   writes `MISE_GITHUB_TOKEN` to `$GITHUB_ENV` (read with
   `github_env_writes`, which resolves `$VAR` through its own `env:`)
   withdraws the copy when the value is empty, and is exposed when it is
   not. Report `JOB_TOKEN_READABLE_OFF_MAIN` once per mise-action step,
   naming the earliest exposed step across both off-main runs.
4. **On main** — for each on-main run where the step exports, report
   `EXPORTED_COPY_WITHDRAWN_ON_MAIN` naming each reached step that writes
   an empty `MISE_GITHUB_TOKEN` to `$GITHUB_ENV`. A step's own `env:`
   blank, as the sign steps carry, is not a withdrawal.

Public surface:

```python
def job_token_findings(workflow: Mapping) -> list[Finding]: ...


def workflows_held_to_the_job_token_rules(directory: Path) -> list[Path]:
    return [directory / "main.yml"]
```

A step is named by its `name`, else its `uses`, else "an unnamed step".

#### 2. Its tests

**File**: `tests/unit/tasks/test_job_token_workflow.py` (new)

- `test_every_held_workflow_hands_mise_the_job_token_and_withdraws_it_off_main`,
  parametrised over `workflows_held_to_the_job_token_rules(WORKFLOWS)`:
  `job_token_findings(...) == []`. **Red** on the main-only spelling (18
  `JOB_TOKEN_NOT_HANDED_TO_MISE` findings).
- `MAIN_FIXTURES`, each a mutation of a deep copy of `main.yml`, asserting
  `job_token_findings(broken) == [Finding(rule, job, step)]`:

  | id | mutation | expected |
  |---|---|---|
  | `main-a-mise-action-handed-an-empty-token` | `test-e2e` `github_token: ""` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, test-e2e, Install dependencies |
  | `main-a-mise-action-handed-the-token-on-main-only` | `check-cli` back to the folded main-only expression | `JOB_TOKEN_NOT_HANDED_TO_MISE`, check-cli, Install dependencies |
  | `main-a-mise-action-without-the-token-input` | delete `check-cli`'s `github_token` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, check-cli, Install dependencies |
  | `main-no-withdrawal` (a) | drop `check-cli`'s withdrawal | `JOB_TOKEN_READABLE_OFF_MAIN`, check-cli, Report the runner's CPU counts |
  | `main-a-step-before-the-withdrawal` (b) | insert `{"name": "Set up the runner", "run": "true"}` between `check-cli`'s mise-action and withdrawal | …, check-cli, Set up the runner |
  | `main-a-withdrawal-skipped-after-a-failed-install` (c) | `check-cli`'s withdrawal `if: github.ref != 'refs/heads/main'`, then insert `{"name": "Print the annotations early", "if": "always()", "run": "true"}` after it | …, check-cli, Print the annotations early |
  | `main-a-withdrawal-without-its-own-blank` (d) | delete the withdrawal's `env:` | …, check-cli, Withdraw mise's copy of the job token |
  | `main-a-withdrawal-writing-a-value` (e) | withdrawal `run: echo MISE_GITHUB_TOKEN=leaked >> "$GITHUB_ENV"` | …, check-cli, Withdraw mise's copy of the job token |
  | `main-a-withdrawal-that-runs-on-main` | withdrawal `if: always()` | `EXPORTED_COPY_WITHDRAWN_ON_MAIN`, check-cli, Withdraw mise's copy of the job token |

- `test_the_sign_steps_own_blanks_are_not_a_withdrawal_on_main`:
  `job_token_findings` on the live `main.yml` reports nothing for
  `prerelease` or `release`, whose sign steps blank the copy in their own
  `env:` only.
- `test_a_step_handed_its_own_token_is_not_exposed`: in a copy of
  `main.yml`, give `check-cli`'s report step its own
  `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` and drop the
  withdrawal; the finding moves to the next step, not the report.
- `test_a_step_skipped_off_main_is_not_exposed`: drop the withdrawal and
  give every later `check-cli` step `if: github.ref == 'refs/heads/main'`;
  no finding.

#### 3. `main.yml`

**File**: `.github/workflows/main.yml`

In each of the 18 jobs (test-unit, test-integration, test-e2e,
test-visual-regression, check-build-system, check-visualiser-server,
check-cli, check-supply-chain, check-architecture, check-attribution,
check-visualiser-frontend, check-measure-harness, check-docs,
assemble-runtime, smoke-runtime, prerelease, release, build-docs):

```yaml
      - name: Install dependencies
        uses: jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          version: "2026.10.8"
          ...

      - name: Withdraw mise's copy of the job token
        if: always() && github.ref != 'refs/heads/main'
        env:
          MISE_GITHUB_TOKEN: ""
        run: echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"

      - name: Report the runner's CPU counts
        run: mise run host:cpu-counts
```

Nothing else in the jobs changes.

#### 4. Remove the main-only rule

The workflow edit turns
`test_the_workflow_and_tasks_break_no_rust_cache_rule` red (18
`MISE_TOKEN_NOT_MAIN_ONLY` findings), which demands the removal:

- `tests/unit/tasks/rust_cache_rules.py`: delete `MISE_TOKEN_NOT_MAIN_ONLY`
  from `Rule`, `_mise_token_findings`, and its call in
  `rust_cache_findings`. `MAIN_ONLY_JOB_TOKEN` and `_is_main_only_job_token`
  stay (cache guard).
- `tests/unit/tasks/test_rust_cache_workflow.py`: delete
  `_mise_token_left_to_its_default`, `_mise_token_on_every_ref`, their two
  `RULE_FIXTURES` params, and `_mise_action_inputs` if nothing else uses it.
- `JOB_TOKEN_BESIDE_SIGNING_SECRET` and its fixtures
  (`the-job-token-beside-the-signing-secret`,
  `mise-actions-token-reaching-the-signing-secret`) stay and keep failing
  as before.

### Success Criteria

#### Automated Verification

- [ ] The held-workflow test and the nine `MAIN_FIXTURES` fail first (the
      positive one on the main-only token; the fixtures until the rules
      exist): `mise run test:unit:tasks --filter job_token`
- [ ] After the workflow edit, `rust_cache` tests fail until the old rule
      is removed, then pass: `mise run test:unit:tasks --filter rust_cache`
- [ ] CPU-count and generator tests pass against the new `main.yml`:
      `mise run test:unit:tasks --filter "cpu_count or generator"`
- [ ] `mise run check` exits 0 (actionlint over the new steps included)
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `rg -c 'jdx/mise-action@' .github/workflows/main.yml` and
      `rg -c "Withdraw mise's copy of the job token" .github/workflows/main.yml`
      both print 18.

---

## Phase 3: The runtime-pin guard

### Overview

Hold every workflow file to the invariant, then give
`runtime-pin-guard.yml` the explicit token and a withdrawal step.

### Changes Required

#### 1. Hold every workflow

**File**: `tests/unit/tasks/job_token_rules.py`

```python
def workflows_held_to_the_job_token_rules(directory: Path) -> list[Path]:
    return workflow_paths(directory)
```

Red: `runtime-pin-guard.yml` reports `JOB_TOKEN_NOT_HANDED_TO_MISE`
(input absent).

**Tests** — `tests/unit/tasks/test_job_token_workflow.py`:

- `test_every_workflow_file_is_held`: the held list equals
  `workflow_paths(WORKFLOWS)` and contains `runtime-pin-guard.yml`.
- `PIN_GUARD_FIXTURES` over a copy of `runtime-pin-guard.yml`, job
  `guard-pins`, step "Install dependencies" unless stated:
  `pin-guard-a-mise-action-handed-an-empty-token`,
  `pin-guard-a-mise-action-handed-the-token-on-main-only`,
  `pin-guard-a-mise-action-without-the-token-input` (all
  `JOB_TOKEN_NOT_HANDED_TO_MISE`), and `pin-guard-no-withdrawal` (a)
  (`JOB_TOKEN_READABLE_OFF_MAIN`, "Guard the vendored runtime pins").

#### 2. The workflow

**File**: `.github/workflows/runtime-pin-guard.yml`

```yaml
      - name: Install dependencies
        uses: jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          version: "2026.10.8"
          install: true
          cache: true
          experimental: true

      - name: Withdraw mise's copy of the job token
        if: always() && github.ref != 'refs/heads/main'
        env:
          MISE_GITHUB_TOKEN: ""
        run: echo MISE_GITHUB_TOKEN= >> "$GITHUB_ENV"
```

Its scheduled runs are on `main`, so there the withdrawal is skipped and
the guard step keeps today's exposure (requirement 3); its `GH_TOKEN` is
unchanged. The `run:` holds no `${{`, as
`test_no_run_interpolates_an_expression` requires.

### Success Criteria

#### Automated Verification

- [ ] The held-workflow test fails on `runtime-pin-guard.yml` first, then
      passes: `mise run test:unit:tasks --filter job_token`
- [ ] Pin-guard workflow tests pass:
      `mise run test:unit:tasks --filter vendor_pin_guard_workflow`
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] None before merge; the post-merge scheduled-run check is in Phase 7.

---

## Phase 4: The generated ci-experiment workflows and the gate

### Overview

Hold the workflow generated for every supported `main.yml` job to the
invariant, then give the gate the explicit token, a withdrawal step, and
its tools step its own token.

### Changes Required

#### 1. Hold the generated workflows

**File**: `tests/unit/tasks/test_job_token_workflow.py`

```python
def _generated_workflows() -> list[tuple[str, dict]]:
    main = Workflow.load(MAIN_WORKFLOW.read_text())
    return [
        (
            f"{job_id}-{os}",
            experiment_workflow(main, _design(job_id, os)).document,
        )
        for job_id in supported_job_ids(main)
        for os in oses_of(main.jobs[job_id])
    ]
```

`_design` builds an `ExperimentDesign` on
`ExperimentBranch("probe", Arm.BASELINE, 1)`, restore-only, as
`test_generator.py` does.

- `test_every_generated_workflow_hands_mise_the_job_token_and_withdraws_it_off_main`,
  parametrised over `_generated_workflows()`. **Red**: the gate's
  "Install mise" has no `github_token`.
- `GENERATED_FIXTURES` over the `check-cli`/`ubuntu-latest` document:

  | id | mutation | expected |
  |---|---|---|
  | `generated-a-gate-mise-action-handed-an-empty-token` | gate "Install mise" `github_token: ""` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, experiment-gate, Install mise |
  | `generated-a-gate-mise-action-handed-the-token-on-main-only` | main-only expression | same |
  | `generated-a-gate-mise-action-without-the-token-input` | input removed | same |
  | `generated-no-withdrawal` (a) | drop `check-cli`'s withdrawal | `JOB_TOKEN_READABLE_OFF_MAIN`, check-cli, the generated name of its CPU-count step |
  | `generated-the-gates-tools-passing-the-token-on` | append `echo "MISE_GITHUB_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"` to "Install the gate's tools" | `JOB_TOKEN_READABLE_OFF_MAIN`, experiment-gate, Install the gate's tools |
  | `generated-the-gate-job-carrying-the-token` | gate job `env: {MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}}` | `JOB_TOKEN_READABLE_OFF_MAIN`, experiment-gate, Run the experiment gate |

  The expected step name for (a) is read from the generated document, not
  hard-coded, because the generator renames steps by repetition.

#### 2. The gate job

**File**: `tasks/ci_experiment/gate_job.py`

- "Install mise": add `"github_token": JOB_TOKEN` to `with`.
- Insert `job_token_withdrawal()` straight after it.
- "Install the gate's tools": `env` becomes
  `{**MISE_TRUSTS_THE_GATE_DIRECTORY, EXPORTED_JOB_TOKEN: JOB_TOKEN}`.

**Tests first** — `tests/unit/tasks/ci_experiment/test_gate_job.py`:

- `test_the_gate_hands_mise_the_job_token`
- `test_the_gate_withdraws_mises_copy_straight_after_installing_mise`
  (the step after "Install mise" satisfies
  `withdraws_the_exported_job_token`)
- `test_the_gates_tools_install_with_their_own_job_token`
- `test_the_gate_runs_on_ubuntu_with_read_only_permissions` stays and
  proves the permissions are unchanged.

**File**: `tests/unit/tasks/fixtures/ci-experiment/compliant.yml` — update
to the new canonical gate; `test_the_compliant_fixture_holds_the_canonical_gate`
goes red until it is.

#### 3. The action model and the gate simulator

**File**: `tests/unit/tasks/ci_experiment/mise_action.py`

`run_of_the_verified_mise_action` resolves an input of exactly
`JOB_TOKEN` to its `job_token` argument, as the runner does. Test first in
`test_gate_job.py`:
`test_the_mise_action_model_resolves_the_job_token_expression`.
`test_the_mise_action_exports_what_the_gate_step_leaves_unset` and
`test_the_mise_action_exports_no_github_token_when_the_job_has_none` keep
passing.

**File**: `tests/unit/tasks/ci_experiment/test_gate.py`

- `Runner.resolved` also resolves `${{ secrets.GITHUB_TOKEN }}` to
  `_the_jobs_token()`.
- `_run_the_steps_before_the_gate` models `$GITHUB_ENV`: each `run:` step
  gets `GITHUB_ENV` pointing at a file under `runner.temp`; after the step
  its `NAME=value` lines are folded into `environ` and the file is
  emptied.
- New test, first: `test_the_gate_runs_without_mises_copy_of_the_job_token`
  — with `GITHUB_TOKEN` set to a sentinel in the test's environment, the
  environment `_run_the_steps_before_the_gate` returns for "Run the
  experiment gate" has `MISE_GITHUB_TOKEN` empty. Uses the existing
  `gate_mise` fixture, so it skips where mise is absent, like its
  neighbours.

### Success Criteria

#### Automated Verification

- [ ] Generated-workflow tests fail on the gate first, then pass:
      `mise run test:unit:tasks --filter job_token`
- [ ] ci-experiment tests pass:
      `mise run test:unit:tasks --filter ci_experiment`
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Render one experiment locally
      (`uv run python -c` over `experiment_workflow`) and read the gate:
      token input, withdrawal, own token on the tools step.

---

## Phase 5: Record the supersession in PP-1039's plan

### Overview

Bring `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
in line with the change (requirement 8). Documentation only.

### Changes Required

- **D45** (`:2705-2726`): status becomes "active for the cache guard;
  mise-action half superseded by PP-1066". Why/Cost say mise-action now
  takes the job token on every ref with the exported copy withdrawn off
  `main`. Remove `MISE_TOKEN_NOT_MAIN_ONLY` from "Enforced at" and
  `[a-mise-action-given-the-token-on-every-ref]` from "Pinned by"; add
  `tests/unit/tasks/job_token_rules.py` — `JOB_TOKEN_NOT_HANDED_TO_MISE = (`
  and the `main-no-withdrawal` fixture as PP-1066's pins.
- **D44** cost (`:2693-2695`): a pull-request run's token now reaches the
  mise-action step (its install, the `postinstall` `uv sync` and the
  evaluation of `mise env`), and no later step.
- **D47** (`:2743-2760`): its "on `main`" wording stays true; add that
  off main the copy is withdrawn before any sign step could run.
- **Decision 14** (`:283-326`): the mise-action paragraph and the threat
  model record that off `main` the token stays readable inside the
  mise-action step itself and is withdrawn for every later step, and that
  on `main` the exposure is unchanged.
- The other lines stating the main-only mise-action spelling or "PR runs
  carry no token": Desired End State (`:100-108`), the Phase 7 rule list
  (`:419`, `:1607-1611`), the fixtures (`:1629-1642`), the workflow change
  (`:1666-1674`), the manual check (`:1723-1727`), `:1805-1806`, and D33
  (`:2484-2496`, which concerns the cache guard's `GH_TOKEN` — keep, but
  say "carries no guard token"). Each gets a short "Superseded for
  mise-action by PP-1066" note rather than a rewrite, since that plan is
  done.

### Success Criteria

#### Automated Verification

- [ ] `accelerator corpus frontmatter validate --file meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
      exits 0
- [ ] `rg -n "MISE_TOKEN_NOT_MAIN_ONLY|given-the-token-on-every-ref" meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
      matches only lines marked superseded

#### Manual Verification

- [ ] Reading D44, D45, D47 and Decision 14, nothing says a pull-request
      run's mise-action step carries no token.

---

## Phase 6: Absorb PR #332 once it lands

### Overview

PR #332 adds "Probe the runner's speed" after the CPU-count report and
checks the generator's `(installs, reports, probes)` triple. Run this phase
as soon as `gh pr view 332 --json state` reports `MERGED`, whichever phase
is under way; if PP-1066 is ready to merge while #332 is still open, merge
without it and leave #332 to step over the withdrawal itself (Decision
Log D7).

### Changes Required

1. `jj git fetch`, then merge: `jj new @ main@origin -m "Merge main after PR #332"`;
   resolve conflicts.
2. **`main.yml`**: each of the 18 jobs reads install → withdrawal → report
   → probe.
3. **Generator** (`tasks/ci_experiment/generator.py`): `_measured_setups`
   yields each `(installs, reports, probes)` where `installs` is the
   mise-action step before the optional withdrawal, so the triple's
   meaning holds:

   ```python
   def _measured_setups(job: Job) -> Iterator[tuple[Step, Step, Step | None]]:
       steps = job.steps
       for index, reports in enumerate(steps):
           if _tools_installed_before(steps, index):
               probes = steps[index + 1] if index + 1 < len(steps) else None
               yield _installer_before(steps, index), reports, probes
   ```

   with `_installer_before` returning the mise-action step found by the
   same walk as `_tools_installed_before`.
4. **Rules**: `cpu_count_report_rules.py` already steps over the
   withdrawal; `runner_speed_probe_rules.probes_straight_after_reporting_cpu_counts`
   pairs only report and probe, so it needs no change — confirm with its
   tests.

**Tests first** (`test_generator.py`): the existing refusal cases from
both PRs, plus
`test_a_job_installing_withdrawing_reporting_and_probing_is_generated`
(passes on the merged `main.yml` once the generator is widened; red after
the merge until then) and
`test_a_step_between_the_withdrawal_and_the_report_is_refused_even_with_a_probe`.
`RunnerSpeedNotProbedError` cases keep failing for a missing or malformed
probe.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "generator or cpu_count or runner_speed or job_token"`
      passes
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] `jj log -r 'main@origin & ::@'` shows the merge; no conflict markers
      remain (`jj st`).
- [ ] Note in the PR description that #332's `mise.toml` change makes the
      next runs cold (budget, above).

---

## Phase 7: Verify on the change's own pull request, and after merge

### Overview

Prove what only real runs can, and run the before/after comparisons.

### Changes Required

None to code. Scratch scripts go in the session scratchpad.

### Success Criteria

#### Automated Verification

- [ ] `mise run` exits 0 on the final change.
- [ ] **Permissions unchanged** and **job work unchanged**: a scratch
      script loads every `.github/workflows/*.yml` from
      `jj file show -r main@origin <path>` and from the working copy,
      removes from both the mise-action `github_token` inputs, any step
      `env:` `MISE_GITHUB_TOKEN` entry, and every withdrawal step, and
      asserts the documents are equal — so jobs, steps, commands, matrices,
      cache-key expressions and `permissions:` blocks match. For the
      generated workflows it does the same for `experiment_workflow` output
      rendered here and in a throwaway workspace at `main@origin`
      (`jj workspace add <scratch>/base -r main@origin`, render with
      `uv run`, then `jj workspace forget`). `jj diff -r main@origin..@ mise.toml`
      prints nothing (until Phase 6 merges #332, whose own `mise.toml`
      change is excluded).

#### Manual Verification

Read-only `gh` calls against the PR's run (a handful of requests):

```bash
branch=$(gh pr view "$PR" --json headRefName --jq .headRefName)
run=$(gh run list --branch "$branch" --workflow Main --limit 1 \
  --json databaseId --jq '.[0].databaseId')
gh run view "$run" --log > "$SCRATCH/pr-run.log"
```

- [ ] **PR-run authentication**: every "Install dependencies" step's
      `with:` listing shows `github_token: ***`;
      `rg -c "No MISE_GITHUB_TOKEN provided|making unauthenticated requests" "$SCRATCH/pr-run.log"`
      finds nothing; `rg "403" "$SCRATCH/pr-run.log"` finds no
      `api.github.com` failure.
- [ ] **PR-run `env:` listing**: in every job, every step from "Withdraw
      mise's copy of the job token" onwards lists `MISE_GITHUB_TOKEN`
      blank or not at all — e.g. `rg -n "MISE_GITHUB_TOKEN:" "$SCRATCH/pr-run.log"`
      shows only `MISE_GITHUB_TOKEN: ` with nothing after it outside the
      mise-action steps.
- [ ] **Runtime-pin guard on `main`** (after merge, never dispatched): the
      next scheduled run's log
      (`gh run list --workflow "Runtime pin guard" --branch main --limit 1`)
      shows `github_token: ***` for its mise-action step, no
      unauthenticated-request warning, no 403, and the withdrawal step
      skipped.
- [ ] The fork-PR path stays accepted on its assumption (work item);
      no step is added to test it.

---

## Testing Strategy

### Unit Tests

- The recogniser: exact form accepted, every near miss rejected.
- The CPU-count rule and generator: one withdrawal stepped over; any other
  step, two withdrawals or a malformed one refused; older arms generate.
- The invariant: zero findings over every workflow file and every
  generated workflow; 9 token fixtures (3 surfaces × 3 mutations);
  confinement fixtures (a)–(e) on `main.yml`, (a) on the pin guard and a
  generated workflow; the on-main fixture; the gate's two pass-it-on
  fixtures; the sign steps' blanks and own-token steps not reported.
- The gate: canonical form, action model, and a simulated run whose gate
  step sees no copy of the token.

### Integration Tests

- The change's own PR run (Phase 7) is the integration test for the 403
  and the `$GITHUB_ENV` / own-`env:` behaviour.

### Manual Testing Steps

1. Read the PR run's logs with `gh` as in Phase 7.
2. After merge, read the next scheduled pin-guard run's log.

## Performance Considerations

The withdrawal step adds a few seconds per job. Authenticated installs
move pull-request runs onto the job token's 1,000-an-hour limit; see the
budget above.

## Migration Notes

Experiment slugs begun from arms before this change carry the main-only
token in their kept job, so they export nothing off main and still
generate (the withdrawal is optional there). Their gate comes from the
current generator and carries the new form.

## References

- Work item: `meta/work/PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Work item review: `meta/reviews/work/PP-1066-give-mise-a-github-token-in-every-ci-workflow-review-1.md`
- Research: `meta/research/codebase/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- PP-1039 plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  (D44 `:2681`, D45 `:2705`, D47 `:2743`, Decision 14 `:283`)
- PR #332 (PP-1063), `tasks/ci_experiment/generator.py` `_measured_setups`
- `tests/unit/tasks/workflow_model.py:53-65` (`github_env_writes`)

## Decision Log

Kept by implement-plan as this plan is implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Step over exactly one recognised withdrawal step before the CPU-count report

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**:
  - allow any one step between mise-action and the report
  - put the withdrawal after the report
- **Why**: the report (and #332's probe) would otherwise read the token
  off main; allowing any step would weaken the existing negative case.
  The generator treats the withdrawal as optional so older arms generate.
- **Cost**: the recogniser is an exact form; restyling the step means
  changing `job_token_withdrawal()`.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `def withdraws_the_exported_job_token(step: Step) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes`,
  `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`

### D2: The gate's tools step takes its own job token

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**:
  - accept an unauthenticated gate install
  - move the install into the mise-action step, which its `mise_toml`
    input cannot do for `working_directory`
- **Why**: the gate installs uv and python after "Install mise", and that
  install reaches `api.github.com`; a step's own token is a deliberate
  use, like its own `GH_TOKEN`, and the gate's token is only
  `contents: read, actions: read`.
- **Cost**: the invariant must tell a step's own token from a passed-on
  one; two fixtures pin the leak routes.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — the tools step's
  `EXPORTED_JOB_TOKEN: JOB_TOKEN`; `tests/unit/tasks/job_token_rules.py` —
  `JOB_TOKEN_READABLE_OFF_MAIN = (`
- **Pinned by**: `[generated-the-gates-tools-passing-the-token-on]`,
  `[generated-the-gate-job-carrying-the-token]`

### D3: Verify the runtime-pin guard on its next scheduled `main` run, never by dispatch

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: dispatch it on the branch with the smallest cap
- **Why**: `--maximum-new-issues` is at least 1 and `--open-issues` is
  hard-coded, so a dispatch can open real issues.
- **Cost**: the off-main path of this workflow is evidenced only by the
  invariant and its fixtures.
- **Enforced at**: Phase 7's manual check
- **Pinned by**: `[pin-guard-no-withdrawal]`

### D4: Rest the rate-limit budget on the warm-cache busiest hour and a cold estimate

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: mine 30 days of logs for the cold-run rate per hour
- **Why**: the busiest hour was all warm (about 30 requests); the cold
  estimate (about 5 per cold job, about 2,025 all cold, break-even about
  13 fully cold PR runs an hour) and the `mise.toml` trigger bound the
  risk, and PP-1028 is the mitigation.
- **Cost**: a burst of cold runs after a `mise.toml` merge could still
  exhaust the limit.
- **Enforced at**: none (recorded evidence)
- **Pinned by**: none

### D5: Remove both fixtures that pinned the main-only token

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: keep `a-mise-action-left-to-its-default-token` under
  the new rule
- **Why**: both pinned `MISE_TOKEN_NOT_MAIN_ONLY`; the new
  `...-without-the-token-input` fixtures cover an absent input.
- **Cost**: the historical baseline-inventory snapshot keeps their ids.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` (rule removed)
- **Pinned by**: `[main-a-mise-action-without-the-token-input]`

### D6: Record the in-step exposure in PP-1039's threat model

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: leave PP-1039's plan as history
- **Why**: off main the token stays readable inside the mise-action step
  — `mise install`, the `postinstall` `uv sync`, `mise env` — which
  requirement 2 accepts but D44/D45 should state.
- **Cost**: edits to a done plan, marked as superseded notes.
- **Enforced at**: Phase 5
- **Pinned by**: none

### D7: Write against `main`, and absorb PR #332 in its own phase

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: wait for #332; base on its branch
- **Why**: #332 was open at planning time (2026-12-23 14:10 UTC) and is
  likely to merge first; a dedicated phase widens the sequence to
  install → optional withdrawal → report → probe with tests. If this
  change merges first, #332 steps over the withdrawal instead.
- **Cost**: conflicts in the same 18 jobs and the generator.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `_measured_setups`
- **Pinned by**:
  `test_a_job_installing_withdrawing_reporting_and_probing_is_generated`

### D8: Strict red-first TDD, domain names, no referential comments

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: none considered
- **Why**: the repository's rules; each phase widens what the invariant
  holds before changing the workflow, so it starts red.
- **Cost**: none.
- **Enforced at**: every phase
- **Pinned by**: none

### D9: Read the PR run's own logs with `gh` for the live checks

- **Decided in**: plan (coordinator)
- **Status**: active
- **Alternatives**: a diagnostic step printing the environment
- **Why**: the run's logs already list each step's `env:` and inputs; a
  new step would change job work.
- **Cost**: a handful of read-only API requests.
- **Enforced at**: Phase 7
- **Pinned by**: none

### D10: Keep the invariant in its own module, separate from the rust-cache rules

- **Decided in**: plan
- **Status**: active
- **Alternatives**: add the rules to `rust_cache_findings`
- **Why**: it spans every workflow file and the generated workflows,
  while `rust_cache_findings` runs over `main.yml` only and asserts one
  rule per fixture.
- **Cost**: two models of mise's export: the sticky flag in
  `JOB_TOKEN_BESIDE_SIGNING_SECRET` and the walk here.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py`
- **Pinned by**: `test_every_held_workflow_hands_mise_the_job_token_and_withdraws_it_off_main`

### D11: Write the withdrawal as an unquoted `echo MISE_GITHUB_TOKEN=`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `echo "MISE_GITHUB_TOKEN=" >> "$GITHUB_ENV"`
- **Why**: `github_env_writes` reads the quoted form's value as `"`; the
  unquoted form is read as empty and is valid shell.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `WITHDRAW_THE_EXPORTED_COPY = f'echo {EXPORTED_JOB_TOKEN}= >> "$GITHUB_ENV"'`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_job_token.py`

### D12: Name the earliest exposed step across the off-main runs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report every exposed step on every run
- **Why**: the work item's fixtures name one step each; without a
  withdrawal, the success path exposes the report and the failure path
  the annotations step, and the first is the useful one.
- **Cost**: a second exposure behind the first is reported only once the
  first is fixed.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py`
- **Pinned by**: `[main-no-withdrawal]`,
  `[main-a-withdrawal-skipped-after-a-failed-install]`
