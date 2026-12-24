---
type: "plan"
id: "2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"
title: "Give Mise a GitHub Token in Every CI Workflow Implementation Plan"
date: "2026-12-23T14:10:44+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1066"
parent: "work-item:PP-1066"
derived_from: ["codebase-research:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"]
relates_to: ["plan:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
tags: ["build-system", "ci", "github-actions", "mise-action", "security", "ci-experiment"]
revision: "a5c104884bbf560d9d056179250559b52f5b5fcf"
repository: "accelerator"
last_updated: "2026-12-24T18:22:00+00:00"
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
`always()`, so no later step can read that copy, even after a failed
install, and every checkout declines to leave the token in git's config.
That guards against a later step reaching the token by accident; it does
not isolate the token from hostile code a pull request runs (see D28). On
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
  the generator, whose `_measured_setups` on `main` zips consecutive
  `(installs, reports, probes)` triples and checks each with
  `_reports_cpu_counts_once_its_tools_are_installed(installs, reports)`
  (`tasks/ci_experiment/generator.py` at `main@origin`). A step between
  them fails both today.
- `JOB_TOKEN_BESIDE_SIGNING_SECRET` (`rust_cache_rules.py:393-418`) keeps
  a sticky "mise exports the token" flag and passes the sign steps on
  their own `MISE_GITHUB_TOKEN: ""` blanks. With the new token spelling the
  flag is still set, and the sign steps still pass; it needs no change.
- The gate simulator in `tests/unit/tasks/ci_experiment/test_gate.py:483-537`
  runs the canonical gate's steps locally but models neither `$GITHUB_ENV`
  nor `${{ secrets.GITHUB_TOKEN }}`; the action model in
  `tests/unit/tasks/ci_experiment/mise_action.py:57` treats `github_token`
  as a literal value.
- PR #332 (PP-1063) merged to `main` at 2026-12-23 14:31 UTC, after this
  plan was first drafted. It added "Probe the runner's speed"
  (`mise run host:runner-speed`, `timeout-minutes: 2`) after the CPU-count
  report in the same 18 jobs, the generator's `_measured_setups` triples
  and `RunnerSpeedNotProbedError`, and `tests/unit/tasks/runner_speed_probe_rules.py`.
  Phase 1 moves this change onto that base; every later phase is written
  against it.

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

Two things this audit rests on can change without touching a workflow's
token wiring: the action's ref, and `mise.toml`'s `[env]`, whose values
`exportMiseEnv` re-exports under their own names while the token is in the
action's environment. Today `[env]` holds only `_.python.venv`. The
invariant pins both (Phase 3): a mise-action at a ref or mise `version:`
other than the audited ones is a finding, and no mise config file may
mention `GITHUB_TOKEN` or load `_.source` / `_.file` into `[env]`.

The gate already pins the ref twice: `test_gate_job.py` holds
`VERIFIED_MISE_ACTION_REF` equal to `main.yml`'s, and `mise_action.py`'s
`MISE_ACTION_MODELLED_AT` trips when it moves. Neither names the token
audit, so the invariant gets its own record of it.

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
  incident on PR #332. Merging #332 at 14:31 UTC was such a change, so
  this change's first PR run should follow `main`'s push run for it.
- The gate's own uv/python install makes at least one request per
  experiment attempt (28 experiment pushes in 30 days); the daily pin
  guard a handful. Both are negligible.
- **Who shares the limit**: today pull-request installs spend the runner
  IP's anonymous allowance, apart from the job token's. After this change
  they draw on the same per-repository 1,000 an hour as `main`'s installs,
  the cache guard's `gh cache list`, the finalise steps, `prerelease`,
  `release` and the experiment gate. A cold pull-request burst past
  break-even can therefore fail a `main` push run or a release in the same
  hour, where before only the pull requests failed.
- If the limit ever binds, the signal is a 403 or 429 from
  `api.github.com` reading "API rate limit exceeded" in an authenticated
  install or the cache guard. The response: do not re-run the failed jobs
  until the hourly window resets (a re-run of cold jobs spends the same
  limit again), and pause the merge tooling's automatic re-run on a 403
  for that window, since it cannot tell this 403 from the old per-IP one
  (PP-1024 should learn to); then re-run `main` first. If it recurs
  before PP-1028 (caching mise's downloads) lands, the rollback is one
  change: `main.yml`'s mise-action inputs go back to the main-only
  spelling, and `JOB_TOKEN_NOT_HANDED_TO_MISE` accepts that spelling on
  every mise-action step except the gate's "Install mise" — the rule sees
  documents, not files, and this covers `main.yml`, the kept jobs
  generated from it, and the pin guard, which runs only on `main` — with
  the `…-handed-the-token-on-main-only` fixtures for those surfaces
  removed, logged as a new Decision Log entry. The withdrawal steps
  and every other rule stay, so the rollback is green as it stands.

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
  withdrawal step between mise-action and the report, so every job reads
  install → withdrawal → report → probe.
- PP-1039's plan points D45's mise-action half at this plan as superseded,
  without rewriting any of its Decision Log entries.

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

Start from `main` with PR #332 (Phase 1). Then build the shared
recogniser, so the checks that pin step order learn to step over the
withdrawal before any workflow carries one (Phase 2).
Then introduce the invariant and the workflow changes one surface at a
time — `main.yml` (Phase 3), `runtime-pin-guard.yml` (Phase 4), the
generated workflows and gate (Phase 5) — each widening the set of
workflows the invariant holds before changing the workflow, so every phase
starts red. Phase 6 updates PP-1039's record; Phase 7 verifies on the
change's own PR run.

Each phase leaves `mise run` green and can merge alone. If they ship as
separate pull requests, the first that hands mise the token is Phase 3's:
Phase 1's checks must hold just before it, and Phase 7's PR-run checks
read its run, with the pin-guard and generated-workflow checks following
Phases 4 and 5. Every phase runs
red → green → refactor: write the failing test, watch it fail for the
stated reason, make it pass with the least code, then tidy.

Domain vocabulary used throughout: the **job token**
(`secrets.GITHUB_TOKEN`), mise's **exported copy** (`MISE_GITHUB_TOKEN` in
`$GITHUB_ENV`), the **withdrawal step** (the work item's clearing step),
**off main** and **on main** runs, and a **failed install**.

## Phase 1: Start from `main` with PR #332

### Overview

PR #332 (PP-1063) merged at 2026-12-23 14:31 UTC. Every one of the 18
`main.yml` jobs now reads install → "Report the runner's CPU counts" →
"Probe the runner's speed", and the generator checks consecutive
`(installs, reports, probes)` triples through `_measured_setups`. This
phase moves the change onto that base before any code changes, so every
later phase is written against the sequence it must widen.

### Changes Required

1. `jj git fetch`, then `jj rebase -b @ -d main@origin`, as sibling plans
   pick up `main`; resolve conflicts in the commits they land in.
2. Read the base the later phases change and confirm what they assume:
   - `tasks/ci_experiment/generator.py`: `_measured_setups` zips
     consecutive steps, and `_reports_cpu_counts_once_its_tools_are_installed(installs, reports)`
     takes the pair;
   - `tests/unit/tasks/cpu_count_report_rules.py`: `follows_mise_directly`
     is unchanged;
   - `tests/unit/tasks/runner_speed_probe_rules.py`: the probe rules pair
     only report and probe, and count only `mise run` tasks, so a
     withdrawal step (an `echo`) affects none of them.

No code changes.

### Success Criteria

#### Automated Verification

- [x] `mise run` exits 0 on the rebased base.

#### Manual Verification

- [x] `jj log -r 'main@origin & ::@'` shows `main@origin` as an ancestor;
      no conflicts remain (`jj st`).
- [x] An empty `MISE_GITHUB_TOKEN` behaves as none for mise `2026.10.8`:
      in an environment like CI's later steps,
      `env -u GITHUB_TOKEN -u GH_TOKEN -u GITHUB_API_TOKEN HOME="$SCRATCH/home" MISE_GITHUB_TOKEN= MISE_LOG_LEVEL=debug mise ls-remote "ubi:jedisct1/minisign[exe=minisign]"`
      lists versions and its debug log shows no `Authorization` header,
      while the same with `MISE_GITHUB_TOKEN=sentinel` does show one (keep
      no raw debug log) —
      later steps off main will run with the copy set empty, not unset.
      The on-main sign steps' own blanks are the offline evidence. If it
      does not, stop and report before Phase 3.
- [x] `main`'s push run for the #332 merge has finished, so its new mise
      cache key is saved before this change's first PR run: #332's
      `mise.toml` change sent every cache cold, the budget's worst case.

#### Implementation notes

- `main@origin` had moved on to `0d70dc60` (`Bump version to
  1.24.0-pre.137 [skip ci]`), which has #332 (`1258340c`) as an
  ancestor; the stack was rebased onto it. Only the work-item capture
  commit touched `.accelerator/state/integrations/linear/last-sync.json`;
  its conflict was resolved with the coordinator's three-way JSON merge
  (base `af9ddf00`, ours the original capture commit, theirs
  `main@origin`), which kept `main`'s entries and added only
  `/items/PP-1066`. The descendants resolved with it.
- The first `mise run` on the rebased base failed only in
  `test_mise.py::test_a_pytest_lane_s_filter_example_selects_a_test_in_it`,
  whose `--collect-only` picked up Phase 2's test files written while the
  run was in flight. Those were set aside in their own change and the run
  repeated on a clean working copy: exit 0 (`test:unit:tasks` 11046
  passed, 1 skipped).
- The probe needed `MISE_USE_VERSIONS_HOST=false`: without it
  `ls-remote` lists `ubi:` releases from `mise-versions.jdx.dev` and
  never reaches `api.github.com`, so neither token is sent. mise
  `2026.10.8`'s debug and trace logs print no request headers, so the
  `Authorization` header cannot be read from them; the evidence is the
  response instead. With `MISE_GITHUB_TOKEN=` (empty) the request to
  `api.github.com/repos/jedisct1/minisign/releases` returned `200 OK` and
  listed 12 versions; with `MISE_GITHUB_TOKEN=sentinel` the same request
  returned `401 Unauthorized` ("Bad credentials", with mise's hint that
  the token in `MISE_GITHUB_TOKEN` was rejected). So mise sends a
  non-empty `MISE_GITHUB_TOKEN` and treats an empty one as none. Each run
  used a fresh scratch `HOME`; no raw log was kept.
- `main`'s push run for the #332 merge (51356904161) has finished every
  mise-action job: all succeeded except "Check measurement harness
  (macos-latest)", which was cancelled; only "Approve release" waits on
  its environment. The macOS mise cache key is saved by the other macOS
  jobs of that run.

---

## Phase 2: Recognise the withdrawal step, and let the CPU-count report follow it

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
from collections.abc import Sequence
from typing import Any

from .workflow import MISE_ACTION, Step

JOB_TOKEN = "${{ secrets.GITHUB_TOKEN }}"
MISE_TOKEN_VARIABLE = "MISE_GITHUB_TOKEN"
WITHDRAWAL_STEP_NAME = "Withdraw mise's copy of the job token"
OFF_MAIN_EVEN_AFTER_A_FAILURE = "always() && github.ref != 'refs/heads/main'"
WITHDRAW_THE_EXPORTED_COPY = f'echo {MISE_TOKEN_VARIABLE}= >> "$GITHUB_ENV"'


def job_token_withdrawal() -> dict[str, Any]:
    return {
        "name": WITHDRAWAL_STEP_NAME,
        "if": OFF_MAIN_EVEN_AFTER_A_FAILURE,
        "env": {MISE_TOKEN_VARIABLE: ""},
        "run": WITHDRAW_THE_EXPORTED_COPY,
    }


def withdraws_the_exported_job_token(step: Step) -> bool:
    return {
        **step.definition,
        "run": step.run_text.strip(),
    } == job_token_withdrawal()


def installer_before(steps: Sequence[Step], index: int) -> Step | None:
    if withdraws_the_exported_job_token(steps[index]):
        return None
    previous = index - 1
    if previous >= 0 and withdraws_the_exported_job_token(steps[previous]):
        previous -= 1
    if previous >= 0 and steps[previous].action == MISE_ACTION:
        return steps[previous]
    return None
```

`installer_before` is the one walk "mise-action, then optionally exactly
one withdrawal": the generator's `_measured_setups` and the CPU-count
rule both call it, so they cannot disagree about which jobs have their
tools installed.

**Tests first** — `tests/unit/tasks/ci_experiment/test_job_token.py` (new):

- `test_the_canonical_withdrawal_is_recognised` (red: no module)
- `test_a_withdrawal_written_as_a_block_scalar_is_recognised` (`run` with
  a trailing newline)
- parametrised `test_a_step_out_of_the_withdrawal_form_is_not_recognised`
  over: renamed; `if` without `always()`; `if: always()` (runs on main);
  no own `env:` blank; own `env:` carrying the job token; writing a
  non-empty value; an extra key (`continue-on-error: true`); an unrelated
  `run:` step; a `uses:` step.
- `installer_before`: returns the mise-action for mise → report and for
  mise → withdrawal → report; `None` for mise → withdrawal → withdrawal →
  report, mise → other step → report, a malformed withdrawal, index 0,
  and the withdrawal's own index (the withdrawal is never the step whose
  tools are installed).

#### 2. The CPU-count rule

**File**: `tests/unit/tasks/cpu_count_report_rules.py`

Replace `follows_mise_directly` with a rule that asks the shared walk:

```python
def follows_mise_once_its_tools_are_installed(
    job: Mapping, step_index: int
) -> bool:
    steps = [Step(step) for step in steps_of(job)]
    return installer_before(steps, step_index) is not None
```

`has_the_right_form` calls it in place of `follows_mise_directly`.

**Tests first** — `tests/unit/tasks/test_cpu_count_report_workflow.py`.
The remove-then-build primitives (drop any withdrawal; put
`job_token_withdrawal()` after mise-action) live once in a new test
helper, `tests/unit/tasks/withdrawal_sequences.py`, imported by this file
and `test_generator.py`, and each mutation keeps one name in both.
Every mutation here first removes any withdrawal from `check-cli` and then
builds the exact sequence its name states, so each keeps its meaning
after Phase 3 puts a withdrawal into the live `main.yml`:

- `test_a_report_after_mises_withdrawal_step_has_the_right_form`:
  `check-cli` reads mise → withdrawal → report;
  `jobs_with_the_wrong_cpu_count_form` is `[]`. **Red** today.
- Add to `_BAD_CPU_COUNT_FORM_MUTATIONS`, each expecting `["check-cli"]`
  — guards against an over-broad rule, green from the start:
  - `_withdraw_the_token_twice_before_the_report` (two withdrawal steps);
  - `_set_up_the_runner_between_the_withdrawal_and_the_report`
    (withdrawal, then `sudo apt-get install --yes acl`, then report);
  - `_a_withdrawal_that_runs_on_main_before_the_report` (`if: always()`).
- `_set_up_the_runner_between_mise_and_the_report` keeps its meaning
  (mise → apt → report, no withdrawal) by removing the withdrawal first.

#### 3. The generator

**File**: `tasks/ci_experiment/generator.py`

`_measured_setups` stops zipping consecutive steps and yields, for each
step that has its tools installed before it, the installer found by
`installer_before`, the step itself and the one after it. Because
`installer_before` never answers for the withdrawal itself, every triple
is an installer, a candidate report and its candidate probe:

```python
def _measured_setups(job: Job) -> Iterator[tuple[Step, Step, Step | None]]:
    steps = job.steps
    for index, reports in enumerate(steps):
        installs = installer_before(steps, index)
        if installs is not None:
            probes = steps[index + 1] if index + 1 < len(steps) else None
            yield installs, reports, probes
```

`_reports_cpu_counts_once_its_tools_are_installed(installs, reports)` and
the probe check are unchanged at green: they still judge the triple's
report and probe. Refactor once green: `installs` is now always a
mise-action, so the predicate's `installs.action == MISE_ACTION` clause
can never fail; drop it and the triple's `installs` slot, so
`_measured_setups` yields `(reports, probes)` for each step whose tools
are installed. `CpuCountsNotReportedError`'s
message ("straight after installing its tools") stays true.

**Tests first** — `tests/unit/tasks/ci_experiment/test_generator.py`,
with the same remove-then-build helpers:

- `test_a_job_installing_withdrawing_reporting_and_probing_is_generated`:
  `check-cli` reads mise → withdrawal → report → probe; generation
  succeeds and the generated job keeps that order. **Red** today
  (`CpuCountsNotReportedError`).
- `test_an_arm_without_the_withdrawal_still_generates`: removes any
  withdrawal from a copy. Green from the start; it guards older arms.
- Add to the parametrised refusal test
  (`test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`),
  green from the start as guards:
  `_set_up_the_runner_between_the_withdrawal_and_the_report`,
  `_withdraw_the_token_twice_before_the_report`,
  `_a_withdrawal_that_runs_on_main_before_the_report`.
  `_set_up_the_runner_before_reporting` keeps its meaning by removing the
  withdrawal first.
- `test_a_step_after_the_withdrawal_is_refused_even_with_a_probe`:
  mise → withdrawal → apt → report → probe raises
  `CpuCountsNotReportedError`.
- The `RunnerSpeedNotProbedError` cases (`_drop_the_probe`,
  `_make_the_probe_conditional`, …) also run on mise → withdrawal →
  report → probe. On that sequence they are **red** first: #332's
  generator raises `CpuCountsNotReportedError` before it looks at the
  probe, because no triple qualifies until `_measured_setups` is widened.

`tests/unit/tasks/runner_speed_probe_rules.py` needs no change: it pairs
only report and probe, and the withdrawal runs no `mise` task. Its tests
confirm it.

### Success Criteria

#### Automated Verification

- [x] The red-first tests (the recogniser's and `installer_before`'s, the
      two positive withdrawal-form tests, the probe refusals on the
      withdrawal sequence) fail for the stated reason, and
      the guard mutations pass before and after:
      `mise run test:unit:tasks --filter "job_token or cpu_count or generator"`
- [x] The probe rules and generator probe cases still pass:
      `mise run test:unit:tasks --filter "runner_speed or generator"`
- [x] Build-system unit tests pass: `mise run test:unit:tasks`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] `mise run` exits 0

#### Manual Verification

- [x] `_set_up_the_runner_between_mise_and_the_report` and
      `_set_up_the_runner_before_reporting` still build mise → other
      step → report and still fail.

#### Implementation notes

- Red, in order. With the tests written and no module, all three files
  failed to collect (`ModuleNotFoundError: tasks.ci_experiment.job_token`).
  With `job_token.py` in place, every recogniser and `installer_before`
  case and every guard mutation passed, and exactly nine failed for the
  stated reasons: `test_a_report_after_mises_withdrawal_step_has_the_right_form`
  (`['check-cli'] == []`), and
  `test_a_job_installing_withdrawing_reporting_and_probing_is_generated`
  plus the seven probe refusals on the withdrawal sequence, each raising
  `CpuCountsNotReportedError` before the probe was looked at. The
  CPU-count rule turned the first green, the widened `_measured_setups`
  the other eight (566 passed over `job_token or cpu_count or generator
  or runner_speed`). The refactor then dropped the `installs` slot and the
  `installs.action == MISE_ACTION` clause; the same set stayed green.
- `job_token.py` holds no `JOB_TOKEN` yet: nothing in this phase uses it,
  so it arrives with the first test that does (Phase 3).
- The step builders themselves, not only the remove-then-build
  primitives, live in `tests/unit/tasks/withdrawal_sequences.py` (D15),
  so each new guard mutation is one function under one name in both test
  files. The CPU-count file applies them to `check-cli` through
  `_in_check_cli`, whose ids keep the file's leading underscore. The two
  existing mutations, `_set_up_the_runner_between_mise_and_the_report`
  and `_set_up_the_runner_before_reporting`, keep their names and
  delegate to the shared `set_up_the_runner_between_mise_and_the_report`,
  which removes any withdrawal first; run against the live `main.yml` and
  against one given a withdrawal, it builds Install dependencies → `sudo
  apt-get install --yes acl` → Report the runner's CPU counts.
- The probe refusal test gained an `install` axis, `without_withdrawals`
  and `withdraw_before_the_report`, so every `RunnerSpeedNotProbedError`
  case runs on both install sequences.
- `test_a_step_after_the_withdrawal_is_refused_even_with_a_probe` was not
  added (D16).
- `MISE_TOKEN_VARIABLE` carries `# noqa: S105` (D17).
- The bare `mise run` exited 0 on the finished phase, with no flaky
  re-run (`test:unit:tasks` 11080 passed, 1 skipped).

---

## Phase 3: Hand mise the job token in `main.yml` and withdraw it off main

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
    MISE_ACTION_NOT_AUDITED = (
        "a mise-action step uses a ref whose token exports were not audited"
    )


@dataclasses.dataclass(frozen=True)
class Finding:
    rule: Rule
    job: str
    step: str
```

A `Run` value models one way a job can unfold — `on_main` or off, after a
successful or a failed install — and answers `reaches(step)` with one of
three values, `RUNS`, `MAY_RUN` or `SKIPPED`:

- An `if:` is read with any `${{ … }}` wrapper removed. No `if:` means
  `success()`.
- A condition containing `||`, or a unary `!` (a `!` not followed by
  `=`), is `MAY_RUN` on every run.
- Otherwise the condition is a conjunction of `&&` terms, each valued on
  the run:
  - `always()`: `RUNS`;
  - `success()`: `RUNS` after a succeeded install, `SKIPPED` after a
    failed one;
  - `failure()`: the reverse;
  - `cancelled()`: `SKIPPED` after a succeeded install, `MAY_RUN` after
    a failed one;
  - `github.ref == 'refs/heads/main'` / `!= 'refs/heads/main'`: `RUNS` or
    `SKIPPED` by the run;
  - any other term: `MAY_RUN`.

  A step that calls none of the status functions gets an implicit
  `success()` term. The conjunction is `SKIPPED` if any term is, `RUNS`
  if every term does, and `MAY_RUN` otherwise.

The four runs are off/on main × succeeded/failed install. Uncertainty
always resolves against confinement: a step that runs or may run can be
exposed, but only a step that certainly runs withdraws the copy.

For each mise-action step:

1. **Audited** — its ref must be `TOKEN_EXPORTS_AUDITED_AT` and its
   `with.version` one of `TOKEN_EXPORTS_AUDITED_WITH_MISE`, constants in
   `job_token_rules.py` (test side, so a re-audit never touches the gate
   closure) recording where the export routes were read (`e6a8b39…`, and
   the set of mise versions audited, today `{"2026.10.8"}`); otherwise
   `MISE_ACTION_NOT_AUDITED`. A test holds `TOKEN_EXPORTS_AUDITED_AT ==
   VERIFIED_MISE_ACTION_REF`, as `mise_action.py`'s
   `MISE_ACTION_MODELLED_AT` does, so a bump fails with a message saying to
   re-read the action's export routes first.
2. **Token** — `with.github_token`, whitespace-normalised, must equal
   `JOB_TOKEN`; otherwise `JOB_TOKEN_NOT_HANDED_TO_MISE` naming the job and
   the mise-action step.
3. **Off main** — every mise-action step is taken to export the copy,
   whatever its input. For each off-main run, walk the later steps up to
   the next mise-action step, ignoring steps the run skips. A step that
   runs or may run is *exposed* when:
   - the copy is still exported, or the job or workflow `env:` carries a
     non-empty `MISE_GITHUB_TOKEN`, and the step's own `env:` does not
     set `MISE_GITHUB_TOKEN` to exactly `""` or `JOB_TOKEN`; or
   - it writes `MISE_GITHUB_TOKEN` to `$GITHUB_ENV` with a non-empty value
     (read with `github_env_writes`, which resolves `$VAR` through its own
     `env:`); or its `run:` mentions both `MISE_GITHUB_TOKEN` and
     `GITHUB_ENV` in any form (`${GITHUB_ENV}`, `tee -a`, a heredoc) and
     `github_env_writes` does not read it as writing an empty value —
     what the regex cannot read counts as a re-export; or
   - its own `env:` sets `MISE_GITHUB_TOKEN` to `JOB_TOKEN` and either it
     is a `uses:` step (an action could export it unseen) or its `run:`
     mentions `GITHUB_ENV` or `GITHUB_OUTPUT` in any form — a `run:` step
     handed the token may use it, never pass it on.

   The three routes are three named predicates in the rule module —
   `reads_the_exported_copy`, `re_exports_the_token` and
   `passes_its_own_token_on` — and *exposed* is their disjunction, so
   each `MAIN_FIXTURES` row maps to one route.

   A step that certainly runs and writes an empty `MISE_GITHUB_TOKEN` to
   `$GITHUB_ENV` withdraws the copy. Report `JOB_TOKEN_READABLE_OFF_MAIN`
   once per mise-action step, naming the earliest exposed step across both
   off-main runs.
4. **On main** — report `EXPORTED_COPY_WITHDRAWN_ON_MAIN` for each step
   that runs or may run on either on-main run and writes an empty
   `MISE_GITHUB_TOKEN` to `$GITHUB_ENV`, or whose `run:` mentions both
   names in a form `github_env_writes` cannot read: once per offending
   step per mise-action step, in step order. A step's own `env:` blank, as
   the sign steps carry, is not a withdrawal.

The rules watch mise's copy, so they walk from each mise-action step.
A token a job or the workflow sets in `env:` reaches steps outside any
walk too; that is a deliberate act in the workflow, not mise's export,
and is out of this invariant's scope, as it is today.

Public surface:

```python
def job_token_findings(workflow: Mapping) -> list[Finding]: ...


def mise_configs_reexporting_the_job_token(root: Path) -> list[Path]: ...


def workflows_held_to_the_job_token_rules(directory: Path) -> list[Path]:
    return [directory / "main.yml"]
```

`mise_configs_reexporting_the_job_token` lists every config file mise
loads from the root — `mise*.toml`, `.mise*.toml`, `.config/mise.toml`,
`.config/mise/*.toml`, `.config/mise/conf.d/*.toml`, `mise/config.toml`,
`mise/conf.d/*.toml`, `.mise/config.toml`, tracked files only (`jj file
list`), so a developer's ignored `mise.local.toml` cannot sway it — that
mentions `GITHUB_TOKEN` or whose `[env]` uses `_.source` or `_.file`.

A step is named by `Step(step).name`, as the other rules name it.

#### 2. Its tests

**File**: `tests/unit/tasks/test_job_token_workflow.py` (new)

The fixtures mutate a **compliant base**, not the live file, so each goes
red and green against the rules alone while the held-workflow test drives
the workflow edit. `_compliant(document)` hands every mise-action
`JOB_TOKEN` and puts `job_token_withdrawal()` straight after it unless one
is already there.

- `test_the_compliant_base_has_no_findings`: `_compliant(main.yml)` gives
  `[]`. Red until the rules exist. Phases 4 and 5 add the pin-guard and
  generated bases to its parameters.
- `test_every_held_workflow_hands_mise_the_job_token_and_withdraws_it_off_main`,
  parametrised over `workflows_held_to_the_job_token_rules(WORKFLOWS)`:
  `job_token_findings(...) == []`. **Red** until the workflow edit, with
  36 findings: for each of the 18 mise-action steps, one
  `JOB_TOKEN_NOT_HANDED_TO_MISE` (the main-only spelling) and one
  `JOB_TOKEN_READABLE_OFF_MAIN` naming its report (no withdrawal yet).
- `test_no_mise_config_reexports_the_job_token`:
  `mise_configs_reexporting_the_job_token(REPO_ROOT) == []`, with
  `tmp_path` cases it reports (a `GITHUB_TOKEN` mention, `_.source`,
  `_.file`, the table form `[env._]` `source = …`, each in `mise.toml`
  and `.config/mise/config.toml`) and cases it does not (`_.python.venv`,
  a plain variable). Red until the function exists.
- `test_a_run_values_each_condition_form` — `Run.reaches` over the four
  runs for: no `if:`; `always()`; the canonical condition bare and
  `${{ }}`-wrapped (proving `!=` is not negation); `failure()`;
  `cancelled()`; `github.ref == 'refs/heads/main'`; an `||` condition; a
  unary `!`; `always() && runner.os == 'Linux'`.
- `MAIN_FIXTURES`, run by the parametrised `test_main_fixture`, each a
  mutation of `_compliant(main.yml)`, asserting
  `job_token_findings(broken) == [Finding(rule, job, step), ...]`:

  | id | mutation | expected |
  |---|---|---|
  | `main-a-mise-action-handed-an-empty-token` | `test-e2e` `github_token: ""` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, test-e2e, Install dependencies |
  | `main-a-mise-action-handed-the-token-on-main-only` | `check-cli` back to the folded main-only expression | `JOB_TOKEN_NOT_HANDED_TO_MISE`, check-cli, Install dependencies |
  | `main-a-mise-action-without-the-token-input` | delete `check-cli`'s `github_token` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, check-cli, Install dependencies |
  | `main-a-mise-action-at-another-ref` | `check-cli`'s `uses:` at `jdx/mise-action@v3` | `MISE_ACTION_NOT_AUDITED`, check-cli, Install dependencies |
  | `main-a-mise-action-with-another-mise` | `check-cli`'s `version: "2026.11.1"` | same |
  | `main-an-action-handed-the-token` | after `check-cli`'s withdrawal, insert `{"name": "Use the token", "uses": "actions/github-script@v7", "env": {"MISE_GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}}` | `JOB_TOKEN_READABLE_OFF_MAIN`, check-cli, Use the token |
  | `main-no-withdrawal` (a) | drop `check-cli`'s withdrawal | `JOB_TOKEN_READABLE_OFF_MAIN`, check-cli, Report the runner's CPU counts |
  | `main-a-step-before-the-withdrawal` (b) | insert `{"name": "Set up the runner", "run": "true"}` between `check-cli`'s mise-action and withdrawal | …, check-cli, Set up the runner |
  | `main-a-withdrawal-skipped-after-a-failed-install` (c) | `check-cli`'s withdrawal `if: github.ref != 'refs/heads/main'`, then insert `{"name": "Print the annotations early", "if": "always()", "run": "true"}` after it | …, check-cli, Print the annotations early |
  | `main-a-withdrawal-without-its-own-blank` (d) | delete the withdrawal's `env:` | …, check-cli, Withdraw mise's copy of the job token |
  | `main-a-withdrawal-writing-a-value` (e) | withdrawal `run: echo MISE_GITHUB_TOKEN=leaked >> "$GITHUB_ENV"` | …, check-cli, Withdraw mise's copy of the job token |
  | `main-a-withdrawal-only-after-a-failure` | withdrawal `if: failure() && github.ref != 'refs/heads/main'` | …, check-cli, Report the runner's CPU counts |
  | `main-a-withdrawal-that-may-not-run` | withdrawal `if: always() && github.ref != 'refs/heads/main' && runner.os == 'Linux'` | …, check-cli, Report the runner's CPU counts |
  | `main-a-later-step-re-exporting-the-token` | after `check-cli`'s report, insert `{"name": "Re-export", "env": {"T": "${{ secrets.GITHUB_TOKEN }}"}, "run": "echo MISE_GITHUB_TOKEN=$T >> \"${GITHUB_ENV}\""}` | …, check-cli, Re-export |
  | `main-a-step-re-reading-the-copy` | between `check-cli`'s mise-action and withdrawal, insert a step with own `env: {MISE_GITHUB_TOKEN: ${{ env.MISE_GITHUB_TOKEN }}}` | …, check-cli, that step |
  | `main-the-workflow-carrying-the-token` | top-level `env: {MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}}` | `JOB_TOKEN_READABLE_OFF_MAIN` once for each of the 18 mise-action jobs, in file order, each naming its report step |
  | `main-a-withdrawal-that-runs-on-main` | withdrawal `if: always()` | `EXPORTED_COPY_WITHDRAWN_ON_MAIN`, check-cli, Withdraw mise's copy of the job token (once) |

- The two synthetic-job tests below build every mise-action with
  `_audited_mise_action()` — the audited ref and mise version and
  `github_token: JOB_TOKEN` — so only the walk can produce a finding.
- `test_each_exposure_is_attributed_to_the_nearest_install`: a synthetic
  job with two mise-action steps, the first withdrawn and the second not;
  one finding, on the second's next step.
- `test_the_walk_stops_at_the_next_install`: mise → mise → withdrawal →
  report, each mise-action handed `JOB_TOKEN`, gives `[]`: the second
  mise-action ends the first one's walk rather than being a step it
  exposes.
- `test_the_sign_steps_own_blanks_are_not_a_withdrawal_on_main`: on
  `_compliant(main.yml)` with `prerelease`'s withdrawal removed, nothing
  reports `EXPORTED_COPY_WITHDRAWN_ON_MAIN` for its sign steps, whose
  own-`env:` blanks are not `$GITHUB_ENV` writes.
- `test_a_step_handed_its_own_token_is_not_exposed`: in
  `_compliant(main.yml)`, give `check-cli`'s report step its own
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

      - name: Probe the runner's speed
        run: mise run host:runner-speed
        timeout-minutes: 2
```

Nothing else in the jobs changes; the report and probe are #332's, as
they are on `main`.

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

- [x] The compliant-base test, the `Run` test and each `MAIN_FIXTURES`
      case fail first because the rules do not exist, then pass one by one
      as the rules grow; the held-workflow test stays red on the
      main-only token until the workflow edit:
      `mise run test:unit:tasks --filter job_token`
- [x] After the workflow edit, `rust_cache` tests fail until the old rule
      is removed, then pass: `mise run test:unit:tasks --filter rust_cache`
- [x] CPU-count and generator tests pass against the new `main.yml`:
      `mise run test:unit:tasks --filter "cpu_count or generator"`
- [x] `mise run check` exits 0 (actionlint over the new steps included)
- [x] `mise run` exits 0

#### Manual Verification

- [x] `rg -c 'jdx/mise-action@' .github/workflows/main.yml` and
      `rg -c "Withdraw mise's copy of the job token" .github/workflows/main.yml`
      both print 18.

#### Implementation notes

- Red, in order. With the tests written, the file failed to collect
  (`ImportError: cannot import name 'JOB_TOKEN'`), then
  (`tests.unit.tasks.job_token_rules` missing). With `Rule`, `Run` and
  the audit and token checks in place, the `Run` cases, the compliant base
  and the five token and audit fixtures passed; every walk fixture, the
  two synthetic-job tests, the own-token test and every config case failed.
  The off-main walk turned the walk fixtures green; the on-main rule the
  withdrawal-on-main fixture; the config scan the config cases. The
  held-workflow test stayed red throughout with exactly the 36 findings
  predicted (one `JOB_TOKEN_NOT_HANDED_TO_MISE` and one
  `JOB_TOKEN_READABLE_OFF_MAIN` naming the report, per job) until the
  `main.yml` edit. That edit turned
  `test_the_workflow_and_tasks_break_no_rust_cache_rule` red with 18
  `MISE_TOKEN_NOT_MAIN_ONLY` findings, and every
  `test_each_fixture_reports_only_the_rule_it_breaks` case with it; the
  rule's removal turned them green (636 passed over `job_token or
  rust_cache or cpu_count or generator`).
- The plan's on-main rule, as written, also reported
  `main-a-later-step-re-exporting-the-token`'s `Re-export` step as a
  withdrawal on main, because `github_env_writes` cannot read
  `"${GITHUB_ENV}"`. An unreadable write now counts as a withdrawal on
  main only when an assignment to `MISE_GITHUB_TOKEN` in it may be empty
  (D19), pinned by the new
  `main-a-withdrawal-on-main-the-reader-cannot-parse` fixture (a `tee -a`
  withdrawal confined to main), which failed with the branch disabled.
- The mise config scan honours the root `.gitignore` rather than
  `jj file list` (D18): CI checks out with git and has no jj repository,
  and `tasks/shared/sources.py` already chose a gitignore-honouring walk
  for the same reason.
- `Run.reaches` returns a `Reach` (`RUNS`, `MAY_RUN`, `SKIPPED`); the four
  runs are the module constants `OFF_MAIN_AFTER_AN_INSTALL`,
  `OFF_MAIN_AFTER_A_FAILED_INSTALL`, `ON_MAIN_AFTER_AN_INSTALL` and
  `ON_MAIN_AFTER_A_FAILED_INSTALL`. *Exposed* is `is_exposed`, the
  disjunction of `reads_the_exported_copy`, `re_exports_the_token` and
  `passes_its_own_token_on`.
- The audit pin is
  `test_the_job_token_audit_follows_the_verified_mise_action_ref`, and
  `test_the_workflow_carrying_the_token_reaches_every_mise_job` keeps the
  workflow-env fixture's expected list from going vacuous.
- `JOB_TOKEN` joined `job_token.py` here, with its own `# noqa: S105`
  (D20).
- `mise run check` exited 0, and the bare `mise run` exited 0 with no
  flaky re-run (`test:unit:tasks` 11129 passed, 1 skipped). Both counts
  in `main.yml` are 18. The baseline inventory `--check` against the
  sealed copies still passes.

---

## Phase 4: The runtime-pin guard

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
(input absent) and `JOB_TOKEN_READABLE_OFF_MAIN` naming "Guard the
vendored runtime pins" (no withdrawal). Refactor once green: the function is now only
`workflow_paths`, so the held-workflow test parametrises over
`workflow_paths(WORKFLOWS)` directly and the function goes.

**Tests** — `tests/unit/tasks/test_job_token_workflow.py`:

- `test_every_workflow_file_is_held`: the held-workflow test's
  parameters include both `main.yml` and `runtime-pin-guard.yml` by name,
  so dropping a file from the set fails it, whatever produces the list.
- `PIN_GUARD_FIXTURES`, run by `test_pin_guard_fixture`, over
  `_compliant(runtime-pin-guard.yml)`, job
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

- [x] The held-workflow test fails on `runtime-pin-guard.yml` first, then
      passes: `mise run test:unit:tasks --filter job_token`
- [x] Pin-guard workflow tests pass:
      `mise run test:unit:tasks --filter vendor_pin_guard_workflow`
- [x] `mise run` exits 0

#### Manual Verification

- [x] None before merge; the post-merge scheduled-run check is in Phase 7.

#### Implementation notes

- Red, in order. `test_every_workflow_file_is_held` failed while the held
  set was `main.yml` alone; the compliant pin-guard base and the four
  `PIN_GUARD_FIXTURES` passed from the start, since they mutate a
  compliant copy. Holding every workflow turned the held-workflow test red
  on `runtime-pin-guard.yml` with exactly the two predicted findings:
  `JOB_TOKEN_NOT_HANDED_TO_MISE` on "Install dependencies" and
  `JOB_TOKEN_READABLE_OFF_MAIN` naming "Guard the vendored runtime pins".
  The workflow edit turned it green (95 passed over `job_token or
  vendor_pin_guard_workflow`).
- The refactor removed `workflows_held_to_the_job_token_rules`; the test
  module's `HELD_WORKFLOWS = workflow_paths(WORKFLOWS)` parametrises the
  held-workflow test, and `test_every_workflow_file_is_held` asserts both
  file names are in it.
- `mise run check` exited 0, and the bare `mise run` exited 0 with no
  flaky re-run (`test:unit:tasks` 11136 passed, 1 skipped). The baseline
  inventory `--check` against the sealed copies exited 0.

---

## Phase 5: The generated ci-experiment workflows and the gate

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
            f"{job}-{runner_os}-{policy}",
            experiment_workflow(
                main, _probe_design(job, runner_os, policy)
            ).document,
        )
        for job in supported_job_ids(main)
        for runner_os in oses_of(main.jobs[job])
        for policy in CachePolicy
    ]
```

`_probe_design` builds an `ExperimentDesign` on
`ExperimentBranch("probe", Arm.BASELINE, 1)`, as `test_generator.py`
does. `_generated_workflows()` also ranges over both `CachePolicy` values,
because both cache rewrites rebuild the mise-action step's `with:`.

- `test_every_generated_workflow_hands_mise_the_token_and_withdraws_it`,
  parametrised over `_generated_workflows()`. **Red**: the gate's
  "Install mise" has no `github_token`.
- `GENERATED_FIXTURES`, run by `test_generated_fixture`, over `_compliant`
  of the restore-only
  `check-cli`/`ubuntu-latest` document, with the gate's tools step given
  its own token by the base too:

  | id | mutation | expected |
  |---|---|---|
  | `generated-a-gate-mise-action-handed-an-empty-token` | gate "Install mise" `github_token: ""` | `JOB_TOKEN_NOT_HANDED_TO_MISE`, experiment-gate, Install mise |
  | `generated-a-gate-mise-action-handed-the-token-on-main-only` | main-only expression | same |
  | `generated-a-gate-mise-action-without-the-token-input` | input removed | same |
  | `generated-no-withdrawal` (a) | drop `check-cli`'s withdrawal | `JOB_TOKEN_READABLE_OFF_MAIN`, check-cli, Report the runner's CPU counts |
  | `generated-the-gates-tools-passing-the-token-on` | append `echo "MISE_GITHUB_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"` to "Install the gate's tools" | `JOB_TOKEN_READABLE_OFF_MAIN`, experiment-gate, Install the gate's tools |
  | `generated-the-gates-tools-writing-a-step-output` | append `echo "token=$MISE_GITHUB_TOKEN" >> "${GITHUB_OUTPUT}"` to "Install the gate's tools" | same |
  | `generated-the-gates-tools-re-exporting-under-another-name` | append `echo "GH_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"` to "Install the gate's tools" | same |
  | `generated-the-gate-job-carrying-the-token` | gate job `env: {MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}}` | `JOB_TOKEN_READABLE_OFF_MAIN`, experiment-gate, Run the experiment gate |

  The generator renames only the job by repetition, so step names are
  hard-coded as in the `main-*` fixtures.

#### 2. An arm that hands mise the token must withdraw it

**File**: `tasks/ci_experiment/generator.py`

The withdrawal is optional only for an arm whose kept job does not hand
mise `JOB_TOKEN`, as arms begun before this change do not. A kept job
whose installer passes `JOB_TOKEN` but is not followed by the recognised
withdrawal is refused with a new `JobTokenNotWithdrawnError`
(`ChangeRequiredError`), so experiment branches get the same confinement
as `main.yml`.

**Tests first** — `tests/unit/tasks/ci_experiment/test_generator.py`:
`test_an_arm_handing_mise_the_token_without_withdrawing_it_is_refused`
(red), and `test_an_arm_without_the_withdrawal_still_generates` keeps the
main-only spelling on its kept job so it stays green.

#### 3. The gate job

**File**: `tasks/ci_experiment/gate_job.py`

- "Install mise": add `"github_token": JOB_TOKEN` to `with`.
- Insert `job_token_withdrawal()` straight after it.
- "Install the gate's tools": `env` becomes
  `{**MISE_TRUSTS_THE_GATE_DIRECTORY, MISE_TOKEN_VARIABLE: JOB_TOKEN}`.
- Refactor: "Run the experiment gate"'s literal
  `"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}"` becomes `JOB_TOKEN` too.

**Tests first** — `tests/unit/tasks/ci_experiment/test_gate_closure.py`:
add `"job_token"` to `EXPECTED_CLOSURE`, so
`test_the_gate_reaches_exactly_the_expected_modules` goes red until
`gate_job.py` imports it. `job_token.py` imports only `.workflow`,
`typing` and `collections.abc`, so
`test_the_gate_imports_only_the_standard_library_and_yaml` still holds.

Then `tests/unit/tasks/ci_experiment/test_gate_job.py`:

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

#### 4. The gate simulator

The runner, not the action, resolves expressions, so the action model in
`tests/unit/tasks/ci_experiment/mise_action.py` stays literal: it receives
inputs already resolved, as the real action does.

**File**: `tests/unit/tasks/ci_experiment/runner_expressions.py` (new)

The runner's expressions get one home: `test_gate.py`'s `_in_runner`
moves here, and `as_the_runner_hands_it(step, runner) -> Step` resolves
every string of a step — `runner.temp`, `github.workspace` and now
`JOB_TOKEN` to `runner.job_token` — in one walk, replacing
`_on_the_runner`. Both harnesses below import it; `mise_action.py` stays
a pure action model.

**File**: `tests/unit/tasks/ci_experiment/test_gate_job.py`

`_gate_run_of_the_mise_action` passes the step through
`as_the_runner_hands_it` with a runner carrying `job_token` before
calling the model;
without that, `test_the_mise_action_exports_what_the_gate_step_leaves_unset`
goes red on the literal expression once the gate passes it.
`test_the_mise_action_exports_no_github_token_when_the_job_has_none` keeps
passing.

**File**: `tests/unit/tasks/ci_experiment/test_gate.py`

- `Runner` gains a `job_token: str` field, set where runners are built
  from `_the_jobs_token()`, so the token a simulated run uses is visible
  on the value. Steps are resolved with `as_the_runner_hands_it(step,
  runner)`, and `_run_the_mise_action` passes
  `runner.job_token` to the model. A step's own `MISE_GITHUB_TOKEN: JOB_TOKEN` that resolves to an empty
  token is left out of its environment — never a literal `""` blank, and
  never what `$GITHUB_ENV` folds in — since a real job always
  has a token; that keeps the network-reaching neighbours, such as
  `test_uv_resolves_through_the_gate_shims`, running as they do today
  where `GITHUB_TOKEN` is unset. Later steps see the folded `""` rather
  than an unset variable, which Phase 1's probe shows mise treats alike.
- The walk is extracted as `_steps_before_the_gate(...) ->
  Iterator[tuple[Step, dict[str, str]]]`, yielding each step with the
  environment it ran with; `_run_the_steps_before_the_gate` takes the
  gate step's from it. Inside the walk, each `run:` step gets
  `GITHUB_ENV` pointing at a file under `runner.temp`; after the step its
  `NAME=value` lines are folded into the environment and the file is
  emptied. It does not evaluate `if:`, so it models an off-main run, the
  only kind an experiment branch has.
- New test, first: `test_the_gate_runs_without_mises_copy_of_the_job_token`.
  It builds the runner with a sentinel `job_token`, calls
  `_already_installed(GATE_TOOLS, gate_mise, runner.home)` first as its
  neighbours do so no install reaches the network, and reads
  `_steps_before_the_gate`. It asserts, in one run: "Install the gate's
  tools" runs with `MISE_GITHUB_TOKEN` equal to the sentinel, and "Run the
  experiment gate" runs with it present and equal to `""`, while the
  environment "Install mise" left behind held the sentinel. Uses the existing `gate_mise` fixture, so
  it skips where mise is absent.

### Success Criteria

#### Automated Verification

- [x] Generated-workflow tests fail on the gate first, then pass:
      `mise run test:unit:tasks --filter job_token`
- [x] ci-experiment tests pass:
      `mise run test:unit:tasks --filter ci_experiment`
- [x] `mise run` exits 0

#### Manual Verification

- [x] Render one experiment locally with
      `mise run ci-experiment:generate -- --slug probe --arm baseline --attempt 1 --job check-cli --os ubuntu-latest`
      and read the gate: token input, withdrawal, own token on the tools
      step.

#### Implementation notes

- Red, in order. Holding the generated workflows turned
  `test_every_generated_workflow_hands_mise_the_token_and_withdraws_it`
  red on all 34 (13 jobs, their OSes, both cache policies), each with the
  gate's `JOB_TOKEN_NOT_HANDED_TO_MISE` on "Install mise" and
  `JOB_TOKEN_READABLE_OFF_MAIN` on "Install the gate's tools". The
  compliant generated base and seven of the eight `GENERATED_FIXTURES`
  passed from the start, since they mutate a compliant copy.
- `generated-the-gates-tools-re-exporting-under-another-name` failed with
  an extra `EXPORTED_COPY_WITHDRAWN_ON_MAIN`: `echo
  "GH_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"` names the copy and
  `GITHUB_ENV`, so the on-main rule took it for a withdrawal it could not
  read. Reading the copy through `$MISE_GITHUB_TOKEN` or
  `${MISE_GITHUB_TOKEN}` no longer counts as naming it there (D22);
  `re_exports_the_token` still counts it, so the off-main finding stands.
- `test_an_arm_handing_mise_the_token_without_withdrawing_it_is_refused`
  failed to collect (`JobTokenNotWithdrawnError` missing), and with the
  class in place but its `raise` disabled it failed on generation
  succeeding. The refusal runs after the CPU-count and probe checks
  (D21), so their refusal cases, which drop the withdrawal from a kept
  job handed the token, still raise their own errors.
  `test_every_refusal_class_is_exercised_by_the_exit_code_test` demanded
  an instance of the new class in `test_commands.py`.
- The closure test went red on the missing `job_token` module, and the
  three new `test_gate_job.py` tests on the gate as it was; the gate edit
  turned them green. It turned the compliant-fixture test, every guard
  test reading `compliant.yml`, the gate simulator tests (the withdrawal
  had no `$GITHUB_ENV` to write to) and both mise-action export tests
  (the literal expression) red, as the plan said.
- The guard breakages `the gate tools install moved to step {position}`
  now move it to 3 (before "Install mise") and 6 (after the gate step):
  with the withdrawal at 4, the old 5 was the tools step's own place.
- `Runner` moved into `runner_expressions.py` with `in_runner` and
  `as_the_runner_hands_it`, and gained `job_token` (D23), so
  `test_gate_job.py` builds the same runner the simulator uses.
- `_steps_before_the_gate` yields the mise-action step with the
  environment it ran `mise install` with, its exports folded in (D24):
  that is the environment "Install mise" left behind. The new
  `test_the_gate_runs_without_mises_copy_of_the_job_token` failed first
  on `Runner` having no `job_token`, and, with the gate's withdrawal
  removed, on the gate step seeing the sentinel instead of `""`.
- The rendered `check-cli` experiment's gate carries the token input, the
  withdrawal straight after "Install mise", and the tools step's own
  `MISE_GITHUB_TOKEN`; its kept job carries `main.yml`'s token and
  withdrawal.
- `mise run check` exited 0. `test_uv_resolves_through_the_gate_shims`
  skips here, as before, because the sandbox cannot reach
  `tuf-repo-cdn.sigstore.dev`.
- The bare `mise run` exited 0 with no flaky re-run (`test:unit:tasks`
  11185 passed, 1 skipped).

---

## Phase 6: Record the supersession in PP-1039's plan

### Overview

Bring `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
in line with the change (requirement 8). Documentation only. Its Decision
Log is append-only: no entry's decision, alternatives, why or cost is
edited; only statuses and the anchors that followed moved code change.

### Changes Required

- **D45** (`:2705-2726`): status becomes "mise-action half superseded by
  PP-1066 (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`);
  active for the cache guard". Remove the `MISE_TOKEN_NOT_MAIN_ONLY`
  anchor from "Enforced at" and `[a-mise-action-given-the-token-on-every-ref]`
  from "Pinned by", since that code is deleted; the cache-guard anchors
  stay. Decision, alternatives, why and cost are untouched.
- **D44** (`:2681`) and **D47** (`:2743`): status gains "see PP-1066 for
  pull-request runs' mise-action token" — nothing else changes.
- **Decision 14** (`:283-326`), a plan section rather than a log entry,
  gains a "Superseded for mise-action by PP-1066" note recording the
  threat model: off `main` the token stays readable inside the
  mise-action step itself (`mise install`, the `postinstall` `uv sync`,
  the evaluation of `mise env`), so code a pull request changes and that
  runs there can copy it on under another name; the user explicitly
  accepted this (D14), because same-repository authors already have
  write access and fork pull requests get a read-only token. The withdrawal guards against
  accidental exposure in every later step, sign steps included, not
  against hostile code inside the install; on `main` the exposure is
  unchanged.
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

- [x] `accelerator corpus frontmatter validate --file meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
      exits 0
- [x] `rg -n "MISE_TOKEN_NOT_MAIN_ONLY|given-the-token-on-every-ref" meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
      matches only lines under a "Superseded for mise-action by PP-1066"
      note or inside a log entry whose status points at PP-1066, and no
      "Enforced at" or "Pinned by" line

#### Manual Verification

- [x] Reading D44, D45, D47 and Decision 14, every claim that a
      pull-request run's mise-action step carries no token is reached by a
      pointer to PP-1066, and `jj diff` on that file touches no log
      entry's decision, alternatives, why or cost.

#### Implementation notes

- The line numbers above had drifted; each passage was found by its text.
- D45's status reads "mise-action half superseded by PP-1066 (…); active
  for the cache guard"; its `MISE_TOKEN_NOT_MAIN_ONLY` anchor and the
  `a-mise-action-given-the-token-on-every-ref` pin are gone, and its
  cache-guard anchors and pins stay. D44 and D47 gained the pointer in
  their status.
- D33 is a log entry, so its why was left as written; its status instead
  says a pull-request run carries no guard token, though since PP-1066
  its mise-action step carries the job token.
- Decision 14 gained the note with the threat model. The Desired End
  State, the Phase 7 rule list and rule (i)'s neighbour, its fixtures, its
  workflow change, its success-criteria results and deviations, the
  manual check and Phase 8 step 2 each gained a short "Superseded for
  mise-action by PP-1066" note beside the passage, not a rewrite.
- The `rg` matches left are each in a passage carrying that note (the
  rule list and rule (i)'s description carry it straight after the
  match, the fixtures sentence inline); none is in a log entry, an
  "Enforced at" or a "Pinned by" line. `jj diff` on the file changes, in
  the log, only the four statuses and D45's two removed lines.
- The bare `mise run` exited 0 on the finished phase with no flaky re-run
  (`test:unit:tasks` 11185 passed, 1 skipped).

---

## Phase 7: Verify on the change's own pull request, and after merge

### Overview

Prove what only real runs can, and run the before/after comparisons.

### Changes Required

None to code. Scratch scripts go in the session scratchpad.

### Success Criteria

#### Automated Verification

- [x] `mise run` exits 0 on the final change.
- [x] **Permissions unchanged** and **job work unchanged**: a scratch
      script loads every `.github/workflows/*.yml` from
      `jj file show -r main@origin <path>` and from the working copy,
      removes from both the mise-action `github_token` inputs, every
      withdrawal step, and the gate tools step's new `MISE_GITHUB_TOKEN`
      entry — no other step-level `MISE_GITHUB_TOKEN`, so the sign steps'
      blanks stay in the comparison — and
      asserts the documents are equal — so jobs, steps, commands, matrices,
      cache-key expressions and `permissions:` blocks match. For the
      generated workflows it does the same for
      `mise run ci-experiment:generate -- …` output rendered here and in a
      throwaway workspace at `main@origin`
      (`jj workspace add --name pp-1066-base <scratch>/base -r main@origin`,
      render with the same task, then `jj workspace forget pp-1066-base`
      and delete the directory). `jj diff --from main@origin --to @ mise.toml`
      prints nothing.

#### Manual Verification

Read-only `gh` calls against the PR's run (a handful of requests):

```bash
branch=$(gh pr view "$PR" --json headRefName --jq .headRefName)
run=$(gh run list --branch "$branch" --workflow Main --limit 1 \
  --json databaseId --jq '.[0].databaseId')
gh run view "$run" --log > "$SCRATCH/pr-run.log"
```

- [x] **PR-run authentication**: every "Install dependencies" step's
      `with:` listing shows `github_token: ***`;
      `rg -c "No MISE_GITHUB_TOKEN provided|making unauthenticated requests" "$SCRATCH/pr-run.log"`
      finds nothing; `rg "403" "$SCRATCH/pr-run.log"` finds no
      `api.github.com` failure.
- [x] **PR-run `env:` listing**: in every job, every step from "Withdraw
      mise's copy of the job token" onwards lists `MISE_GITHUB_TOKEN`
      blank or not at all — e.g. `rg -n "MISE_GITHUB_TOKEN:" "$SCRATCH/pr-run.log"`
      shows only `MISE_GITHUB_TOKEN: ` with nothing after it outside the
      mise-action steps.
- [x] **An empty copy behaves as none**: later steps now run mise with
      `MISE_GITHUB_TOKEN` set empty rather than unset;
      `rg -n "401|Bad credentials" "$SCRATCH/pr-run.log"` finds nothing in
      any step after a withdrawal.
- [x] **`Main` on `main`** (after merge): in the first `Main` push run,
      every "Withdraw mise's copy of the job token" step is skipped and the
      sign steps' `env:` listings match a pre-merge `main` run's.
      Met by `main` run 51522550007 (PR #333's merge): all 23 jobs with a
      mise-action step showed `github_token: ***`, the withdrawal step was
      skipped in all 23, and later steps kept `MISE_GITHUB_TOKEN: ***`. The
      sign step's own blank was unchanged, there was no
      unauthenticated-request warning and no `api.github.com` 403, and
      "Create prerelease" and the cache guard succeeded.
- [x] **Runtime-pin guard on `main`** (after merge, never dispatched): the
      next scheduled run's log
      (`gh run list --workflow "Runtime pin guard" --branch main --limit 1`)
      shows `github_token: ***` for its mise-action step, no
      unauthenticated-request warning, no 403, and the withdrawal step
      skipped.
      Met by scheduled run 51599311981 on `main` at 2026-12-24T13:56Z:
      `github_token: ***`, the withdrawal step skipped, and "Guard the
      vendored runtime pins" succeeded with no 403.
- [x] The fork-PR path stays accepted on its assumption (work item);
      no step is added to test it.

#### Implementation notes

- `main@origin` had not moved since Phase 1 (`jj git fetch`: nothing
  changed), so no rebase was needed. The bare `mise run` exited 0 on the
  final change with no flaky re-run (`test:unit:tasks` 11185 passed, 1
  skipped).
- The stripped comparison found `main.yml` and `runtime-pin-guard.yml`
  equal to `main@origin`'s. The same held for 17 rendered experiment
  workflows, one per measured job and OS (`--slug probe --arm baseline
  --attempt 1`), rendered here and in the throwaway `pp-1066-base`
  workspace, which was then forgotten and deleted; unstripped, the
  renders differ. `jj diff --from main@origin --to @ mise.toml` printed
  nothing.
- PR #333's run 51457043287 succeeded. Its log shows `github_token: ***`
  in all 15 mise-action steps that ran (the two measurement-harness jobs
  were skipped), no "No MISE_GITHUB_TOKEN provided" or "making
  unauthenticated requests" line, and no mention of `api.github.com`; the
  only `403`, `401` lines are test names and counters. All 15 withdrawal
  steps ran, and every `MISE_GITHUB_TOKEN:` env listing in the run is
  blank: the only non-blank mention is the action's own
  `Setting MISE_GITHUB_TOKEN=***`.
- The two post-merge checks stay open: the first `Main` push run on
  `main`, and the next scheduled runtime-pin guard run, which is never
  dispatched.

---

## Testing Strategy

### Unit Tests

- The recogniser and `installer_before`: exact form accepted, every near
  miss rejected.
- The CPU-count rule and generator: one withdrawal stepped over; any other
  step, two withdrawals or a malformed one refused; older arms generate.
- The invariant: zero findings over a compliant base, every workflow file
  and every generated workflow under both cache policies; `Run.reaches`
  over every condition form; 9 token fixtures (3 surfaces × 3 mutations)
  and the audited ref and mise version fixtures; an action handed the
  token; confinement fixtures (a)–(e), a withdrawal
  only after a failure, one that may not run, a step re-reading the copy
  and the workflow carrying the token, on `main.yml`; (a) on the pin guard
  and a generated workflow; the on-main fixture; the gate's three
  pass-it-on fixtures; attribution to the nearest install; the sign steps'
  blanks and own-token steps not reported; no mise config re-exporting the
  token.
- The gate: canonical form, and a simulated run in which mise exports the
  token, the tools step holds its own, and the gate step sees none.
- The CPU-count rule, the generator and #332's probe checks over install →
  withdrawal → report → probe.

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

`gate_job.py` imports `job_token.py`, so both join the gate closure, and
admission refuses with `HarnessDiffersError` any experiment whose base
predates this change until it is rebased onto `main`. The recogniser
shares the module rather than splitting off, because it is defined as
equality with `job_token_withdrawal()`: any change to the recognised form
is a change to the gate's step anyway.

## References

- Work item: `meta/work/PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Work item review: `meta/reviews/work/PP-1066-give-mise-a-github-token-in-every-ci-workflow-review-1.md`
- Research: `meta/research/codebase/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- PP-1039 plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  (D44 `:2681`, D45 `:2705`, D47 `:2743`, Decision 14 `:283`)
- PR #332 (PP-1063, merged 2026-12-23 14:31 UTC),
  `tasks/ci_experiment/generator.py` `_measured_setups`,
  `tests/unit/tasks/runner_speed_probe_rules.py`
- `tests/unit/tasks/workflow_model.py:53-65` (`github_env_writes`)

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Step over exactly one recognised withdrawal step before the CPU-count report

- **Decided in**: plan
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
  `def installer_before(steps: Sequence[Step], index: int) -> Step | None:`
- **Pinned by**:
  `tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes`,
  `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`

### D2: The gate's tools step takes its own job token

- **Decided in**: plan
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
  one; four fixtures pin the leak routes.
- **Enforced at**:
  - `tasks/ci_experiment/gate_job.py` — `MISE_TOKEN_VARIABLE: JOB_TOKEN`
  - `tests/unit/tasks/job_token_rules.py` — `JOB_TOKEN_READABLE_OFF_MAIN = (`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gates-tools-passing-the-token-on]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gates-tools-writing-a-step-output]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gates-tools-re-exporting-under-another-name]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gate-job-carrying-the-token]`

### D3: Verify the runtime-pin guard on its next scheduled `main` run, never by dispatch

- **Decided in**: plan
- **Status**: active
- **Alternatives**: dispatch it on the branch with the smallest cap
- **Why**: `--maximum-new-issues` is at least 1 and `--open-issues` is
  hard-coded, so a dispatch can open real issues.
- **Cost**: the off-main path of this workflow is evidenced only by the
  invariant and its fixtures.
- **Enforced at**: none in code; Phase 7's manual check reads the
  scheduled run instead
- **Pinned by**: `tests/unit/tasks/test_job_token_workflow.py::test_pin_guard_fixture[pin-guard-no-withdrawal]`

### D4: Rest the rate-limit budget on the warm-cache busiest hour and a cold estimate

- **Decided in**: plan
- **Status**: active
- **Alternatives**: mine 30 days of logs for the cold-run rate per hour
- **Why**: the busiest hour was all warm (about 30 requests); the cold
  estimate (about 5 per cold job, about 2,025 all cold, break-even about
  13 fully cold PR runs an hour) and the `mise.toml` trigger bound the
  risk, and PP-1028 is the mitigation.
- **Cost**: a burst of cold runs after a `mise.toml` merge could still
  exhaust the limit, and since the limit is per repository, that burst
  fails `main`'s installs and cache guard, `prerelease`, `release` and
  the experiment gate in the same hour, not only the pull requests. The
  response and rollback are in the budget above.
- **Enforced at**: none (recorded evidence)
- **Pinned by**: none

### D5: Remove both fixtures that pinned the main-only token

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `a-mise-action-left-to-its-default-token` under
  the new rule
- **Why**: both pinned `MISE_TOKEN_NOT_MAIN_ONLY`; the new
  `...-without-the-token-input` fixtures cover an absent input.
- **Cost**: the historical baseline-inventory snapshot keeps their ids.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `JOB_TOKEN_NOT_HANDED_TO_MISE = (`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-mise-action-without-the-token-input]`

### D6: Record the in-step exposure in PP-1039's threat model

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave PP-1039's plan as history
- **Why**: off main the token stays readable inside the mise-action step
  — `mise install`, the `postinstall` `uv sync`, `mise env` — which
  requirement 2 accepts but D44/D45 should state.
- **Cost**: edits to a done plan: a note on its Decision 14 and status
  pointers on D44, D45 and D47, whose decision, why and cost stay as
  written, since its log is append-only.
- **Enforced at**: none in code; Phase 6
- **Pinned by**: none

### D7: Write against `main`, and absorb PR #332 in its own phase

- **Decided in**: plan
- **Status**: superseded by D13
- **Alternatives**: wait for #332; base on its branch
- **Why**: #332 was open at planning time (2026-12-23 14:10 UTC) and is
  likely to merge first; a dedicated phase widens the sequence to
  install → optional withdrawal → report → probe with tests. If this
  change merges first, #332 steps over the withdrawal instead.
- **Cost**: conflicts in the same 18 jobs and the generator.
- **Enforced at**: `tasks/ci_experiment/generator.py` —
  `def _measured_setups(job: Job) -> Iterator[tuple[Step, Step | None]]:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_installing_withdrawing_reporting_and_probing_is_generated`

### D8: Strict red-first TDD, domain names, no referential comments

- **Decided in**: plan
- **Status**: active
- **Alternatives**: none considered
- **Why**: the repository's rules; each phase widens what the invariant
  holds before changing the workflow, so it starts red.
- **Cost**: none.
- **Enforced at**: none in code; every phase's red-first criteria
- **Pinned by**: none

### D9: Read the PR run's own logs with `gh` for the live checks

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a diagnostic step printing the environment
- **Why**: the run's logs already list each step's `env:` and inputs; a
  new step would change job work.
- **Cost**: a handful of read-only API requests.
- **Enforced at**: none in code; Phase 7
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
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `def job_token_findings(workflow: Mapping) -> list[Finding]:`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_every_held_workflow_hands_mise_the_job_token_and_withdraws_it_off_main`

### D11: Write the withdrawal as an unquoted `echo MISE_GITHUB_TOKEN=`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `echo "MISE_GITHUB_TOKEN=" >> "$GITHUB_ENV"`
- **Why**: `github_env_writes` reads the quoted form's value as `"`; the
  unquoted form is read as empty and is valid shell.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `WITHDRAW_THE_EXPORTED_COPY = f'echo {MISE_TOKEN_VARIABLE}= >> "$GITHUB_ENV"'`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_job_token.py::test_the_canonical_withdrawal_is_recognised`

### D12: Name the earliest exposed step across the off-main runs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report every exposed step on every run
- **Why**: the work item's fixtures name one step each; without a
  withdrawal, the success path exposes the report and the failure path
  the annotations step, and the first is the useful one.
- **Cost**: a second exposure behind the first is reported only once the
  first is fixed.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `JOB_TOKEN_READABLE_OFF_MAIN = (`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-no-withdrawal]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-withdrawal-skipped-after-a-failed-install]`

### D13: Start from `main` with PR #332, in a phase of its own before any code changes

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D7
- **Alternatives**:
  - keep absorbing #332 in a late phase, as D7 chose
  - fold the rebase into the recogniser phase
- **Why**: #332 merged at 2026-12-23 14:31 UTC, so it is certain to be on
  the base. Starting from it lets the recogniser phase widen
  `_measured_setups` directly, so install → withdrawal → report → probe
  is written once rather than twice, and no merge-order guard is needed.
- **Cost**: the first phase changes no code; it only rebases and confirms
  the base is green.
- **Enforced at**: none in code; Phase 1
- **Pinned by**: none

### D14: Accept that the job token is readable inside the mise-action step off main

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - keep the main-only token and live with the unauthenticated limit
  - install the tools in a step that carries no pull-request code
- **Why**: the user explicitly accepted that, off `main`, code running
  inside the mise-action step itself (the `postinstall` `uv sync`, the
  evaluation of `mise env`) can read the job token. Same-repository pull
  request authors already have write access, and fork pull requests get
  a read-only token; the withdrawal step guards every later step.
- **Cost**: code a pull request changes and that runs inside the
  mise-action step can copy the token on under another name for the rest
  of that step.
- **Enforced at**: none in code; requirement 2 of the work item and
  Phase 6's note on PP-1039's Decision 14 record it
- **Pinned by**: none

### D15: Share the withdrawal step sequences between the CPU-count and generator tests

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: share only the remove-then-build primitives and write
  each mutation in both test files, as the plan described
- **Why**: one function per sequence keeps the two files' mutations under
  one name and one meaning, with nothing to drift apart.
- **Cost**: the CPU-count file needs a small adapter, `_in_check_cli`, to
  apply a steps-level builder to its jobs-level mutations.
- **Enforced at**: `tests/unit/tasks/withdrawal_sequences.py` —
  `def between_mise_and_the_report(steps: Steps, *between: dict) -> None:`
- **Pinned by**:
  `tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes`,
  `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`

### D16: Leave out a separate generator test for a step after the withdrawal

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add
  `test_a_step_after_the_withdrawal_is_refused_even_with_a_probe`, as the
  plan listed
- **Why**: the refusal case
  `set_up_the_runner_between_the_withdrawal_and_the_report` already builds
  mise → withdrawal → apt → report → probe from `main.yml`, whose
  `check-cli` keeps its probe, and asserts `CpuCountsNotReportedError`;
  a second test would repeat it.
- **Cost**: none.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `if earlier and withdraws_the_exported_job_token(earlier[-1]):`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused[set_up_the_runner_between_the_withdrawal_and_the_report]`

### D17: Suppress S105 on the token variable's name rather than rename it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a name without "token", which ruff's S105 heuristic
  would not flag
- **Why**: `MISE_TOKEN_VARIABLE` names what it holds, the plan's later
  phases use it, and the repository already suppresses S105 the same way
  on names and labels that are not credentials (`tasks/signing.py`,
  `tasks/ci_experiment/guard.py`).
- **Cost**: one suppression comment.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `# noqa: S105 — a variable name, not a credential`
- **Pinned by**: none (`mise run lint:build-system:check`)

### D18: Find the mise configs through the root `.gitignore`, not `jj file list`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list tracked files with `jj file list`, as the plan
  said
- **Why**: CI checks out with git and has no jj repository, and `git
  ls-files` is blind inside a jj workspace; `tasks/shared/sources.py`
  already honours the root `.gitignore` for the same reason, which keeps a
  developer's ignored `mise.local.toml` out.
- **Cost**: an untracked config that the root `.gitignore` does not
  ignore is scanned too, and a nested `.gitignore` is not honoured.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `def _mise_configs_not_ignored(root: Path) -> list[Path]:`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_an_ignored_mise_config_is_not_reported`

### D19: On main, count an unreadable write as a withdrawal only when it may write an empty copy

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - count every write `github_env_writes` cannot read as a withdrawal on
    main, as the plan said
  - expect both findings in `main-a-later-step-re-exporting-the-token`
- **Why**: a step writing `MISE_GITHUB_TOKEN=$T` to `"${GITHUB_ENV}"`
  hands the token on; reporting it as a withdrawal on main is a false
  finding. Uncertainty still counts against the step: a write whose
  assignment is empty, quoted empty, or not spelled out at all is
  reported.
- **Cost**: the rule reads assignments with one more regex beside
  `github_env_writes`.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `def may_write_an_empty_copy(step: Step) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-later-step-re-exporting-the-token]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-withdrawal-on-main-the-reader-cannot-parse]`

### D20: Suppress S105 on the job token expression rather than rename it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a name without "token"
- **Why**: `JOB_TOKEN` is the plan's domain name for
  `secrets.GITHUB_TOKEN`; the value is an expression the runner resolves,
  not a credential, as D17 found for the variable name.
- **Cost**: one suppression comment.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `# noqa: S105 — an expression the runner resolves`
- **Pinned by**: none (`mise run lint:build-system:check`)

### D21: Refuse an arm that hands mise the job token without withdrawing it, after the measurement checks

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - insert the withdrawal into the kept job while generating
  - refuse before the CPU-count and probe checks
- **Why**: experiment branches get the confinement `main.yml` has, while
  arms begun before this change, whose kept job hands mise only the
  main-only token, still generate. Checking last keeps each measurement
  refusal meaning what it says when an arm breaks both.
- **Cost**: an arm missing both its probe and its withdrawal learns of the
  withdrawal only after fixing the probe.
- **Enforced at**:
  - `tasks/ci_experiment/generator.py` —
    `class JobTokenNotWithdrawnError(ChangeRequiredError):`
  - `tasks/ci_experiment/job_token.py` —
    `def hands_mise_the_job_token(step: Step) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_generator.py::test_an_arm_handing_mise_the_token_without_withdrawing_it_is_refused`,
  `tests/unit/tasks/ci_experiment/test_generator.py::test_an_arm_without_the_withdrawal_still_generates`

### D22: On main, reading the exported copy is not naming it for a withdrawal

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: expect both findings in
  `generated-the-gates-tools-re-exporting-under-another-name`
- **Why**: `echo "GH_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"` hands the
  token on under another name; it cannot clear the copy, so reporting it
  as a withdrawal on main is a false finding. Any other mention of the
  copy beside `GITHUB_ENV` still counts against the step, as D19 chose.
- **Cost**: one more regex beside `github_env_writes`.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `def _names_the_copy_beyond_reading_it(step: Step) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gates-tools-re-exporting-under-another-name]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-withdrawal-on-main-the-reader-cannot-parse]`

### D23: Keep the simulated runner with the runner's expressions, and leave out a step's own token when the job has none

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - keep `Runner` in `test_gate.py` and pass `as_the_runner_hands_it`
    only the values it resolves
  - resolve a missing job token to a literal `""` blank
- **Why**: `test_gate_job.py` and the gate simulator resolve steps the
  same way, so they share one `Runner`. A real job always has a token;
  locally, where `GITHUB_TOKEN` is unset, leaving the entry out keeps the
  network-reaching neighbours installing as they did before.
- **Cost**: `test_gate_job.py` builds a runner whose `home` it never uses.
- **Enforced at**: `tests/unit/tasks/ci_experiment/runner_expressions.py` —
  `def _without_the_missing_job_token(`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_runs_without_mises_copy_of_the_job_token`,
  `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_mise_action_exports_no_github_token_when_the_job_has_none`

### D24: The simulated mise-action step ran with its own exports

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: yield the environment before the action ran
- **Why**: the action exports `MISE_GITHUB_TOKEN` into its own process
  before running `mise install`, so the environment it ran with, and left
  behind for the next step, holds the copy the withdrawal clears; the
  simulator's run steps fold what they write to `$GITHUB_ENV` into the
  environment after they run.
- **Cost**: the mise-action's yielded environment differs in kind from a
  run step's, which is the one it was handed.
- **Enforced at**: `tests/unit/tasks/ci_experiment/test_gate.py` —
  `environ |= _written_to(github_env)`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_runs_without_mises_copy_of_the_job_token`

### D25: Refuse an arm by whether its mise step exports a token off main, not by the token's spelling

- **Decided in**: PR review
- **Status**: active; supersedes D21's predicate, keeps its placement
- **Alternatives**:
  - accept only `${{ secrets.GITHUB_TOKEN }}` and the main-only expression
    as `github_token` values, and refuse every other
  - run `job_token_findings` over each generated workflow at generation
    time
- **Why**: D21 refused only an install handed exactly
  `${{ secrets.GITHUB_TOKEN }}`, so an arm that left `github_token` out
  (the action then uses `${{ github.token }}`), wrote
  `${{ github.token }}`, or wrote the secret without its inner spaces
  exported the job token on its attempt branch and still generated. Now
  every mise-action step exports a token off `main` unless its input is
  blank or the main-only expression, and each such step needs the
  withdrawal straight after it. The generator and the invariant read the
  same `exports_a_token_off_main` and `hands_mise_the_job_token`.
- **Cost**: a slug begun from arms whose mise step leaves the input out is
  refused on its next push and must start again under a new slug.
- **Enforced at**: `tasks/ci_experiment/job_token.py` —
  `def exports_a_token_off_main(step: Step) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_generator.py::test_an_arm_leaving_mise_a_token_off_main_without_withdrawing_it_is_refused`,
  `tests/unit/tasks/ci_experiment/test_job_token.py::test_mise_exports_a_token_off_main_unless_handed_none_there`,
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-mise-action-handed-the-token-on-main-only-and-not-withdrawn]`

### D26: Count a checkout that persists its credentials as leaving the job token to every later step off main

- **Decided in**: PR review
- **Status**: active
- **Alternatives**:
  - hold only the jobs that run mise-action to `persist-credentials: false`
  - leave the three pull-request jobs as they were, since the exposure
    predates this change
- **Why**: `actions/checkout` writes the job token into `.git/config` as an
  extra header unless told not to, so in `check-build-system`,
  `check-supply-chain` and `check-visualiser-frontend` every step after the
  withdrawal could still read the token from disk. No later step in any
  job needs git credentials: the measure harness fetches only between
  local stores, and the repository is public, so a clone or fetch works
  anonymously. Every checkout in `main.yml` now sets
  `persist-credentials: false`; the release job's already did, and it
  pushes with a token it mints later.
- **Cost**: a future step that does need git credentials must take a token
  of its own, the way the release job's push does.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `def _checkouts_leaving_the_job_token_in_git_config(`
- **Pinned by**:
  `tests/unit/tasks/test_job_token_workflow.py::test_main_fixture[main-a-checkout-persisting-credentials-by-default]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_pin_guard_fixture[pin-guard-a-checkout-persisting-credentials]`,
  `tests/unit/tasks/test_job_token_workflow.py::test_generated_fixture[generated-the-gates-checkout-persisting-credentials]`

### D27: Ask whether mise installed a step's tools in a measured-setup module, apart from the token

- **Decided in**: PR review
- **Status**: active; moves D1's walk, which is otherwise unchanged
- **Alternatives**:
  - keep `installer_before` in `job_token.py`, returning the install
  - put the walk beside `Step` in `workflow.py`
- **Why**: "is this step set up by a mise install, optionally followed by
  one withdrawal?" is a question about the shape of a measured setup, not
  about the job token, and both callers only asked whether an install was
  there. `workflow.py` cannot import the withdrawal without a cycle, so
  the walk lives in `measured_setup.py` as a boolean, and `job_token.py`
  supplies only the withdrawal it steps over.
- **Cost**: one more module in the gate's copied package.
- **Enforced at**: `tasks/ci_experiment/measured_setup.py` —
  `def has_its_tools_installed_by_mise(steps: Sequence[Step], index: int) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_measured_setup.py::test_a_step_without_mise_just_before_it_lacks_its_tools`,
  `tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes`

### D28: The invariant guards against accidental exposure, not hostile code

- **Decided in**: PR review
- **Status**: active; narrows the wording, not the controls
- **Alternatives**: describe the withdrawal as keeping the token from every
  later step
- **Why**: the invariant shows that no later step off `main` reads
  mise's exported copy, inherits the token from the workflow or job, has
  it passed on, or finds it in git's config after a checkout. It cannot
  show that no later step can read the token at all: on GitHub-hosted
  runners a step has passwordless `sudo` and can read the runner worker's
  memory, and code a pull request changes can run inside the mise-action
  step (D14). That fits the threat D14 accepts: same-repository authors
  already hold write access and fork pull requests get a read-only token.
- **Cost**: none in code; the rule texts, this plan's overview and the PR
  description say what is guarded.
- **Enforced at**: `tests/unit/tasks/job_token_rules.py` —
  `class Rule(StrEnum):`
- **Pinned by**: none
