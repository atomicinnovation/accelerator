---
type: "codebase-research"
id: "2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"
title: "Giving every mise-action step the job token while withdrawing its exported copy off main"
date: "2026-12-23T14:04:58+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1066"
parent: "work-item:PP-1066"
relates_to: ["codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting", "codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
topic: "Giving every mise-action step the job token while withdrawing its exported copy off main"
tags: ["research", "codebase", "build-system", "ci", "github-actions", "mise-action", "security", "workflows", "ci-experiment", "runtime-pin-guard", "rate-limit"]
revision: "f237ac2fec4a632cd47c894043749d1372fd7beb"
repository: "accelerator"
last_updated: "2026-12-23T14:04:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Giving every mise-action step the job token while withdrawing its exported copy off main

**Date**: 2026-12-23 14:04 UTC
**Author**: Toby Clemson
**Git Commit**: f237ac2fec4a632cd47c894043749d1372fd7beb
**Branch**: none (jj workspace `mise-token`, on top of "Review PP-1066 and make it ready")
**Repository**: accelerator

## Research Question

How can every `jdx/mise-action` step (pinned at
`e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d`) receive the built-in
`GITHUB_TOKEN` on every ref, while ensuring that off `main` no later step of
the job can read `MISE_GITHUB_TOKEN`, or any other token-bearing variable
the action exports? The question covers:

- the action's source;
- every mise-action step, in `main.yml`, `runtime-pin-guard.yml` and the
  ci-experiment generator and gate job;
- the existing invariants and PP-1039's decisions D44, D45 and D47;
- the other readers of the job token, and the rate-limit callers;
- `runtime-pin-guard.yml`'s dispatch inputs;
- the rules that pin step positions in `main.yml`;
- how all of this interacts with open PR #332 (PP-1063).

## Summary

The settled approach holds in outline: an explicit token input, plus a
clearing step under `always()` off `main`. The action exports the token
through exactly one variable, and the runner and action behave as the work
item assumes. The work item misses three facts, and two of them change the
plan's scope:

1. **A step straight after mise-action is forbidden today.** Two existing
   checks require the CPU-count report (`mise run host:cpu-counts`) to be
   the step *immediately* after mise-action:
   - the test rule `follows_mise_directly`
     (`tests/unit/tasks/cpu_count_report_rules.py:61-62`);
   - the generator's own refusal, `_reports_cpu_counts_once_its_tools_are_installed`
     (`tasks/ci_experiment/generator.py:172-180`). It raises
     `CpuCountsNotReportedError` for every supported job.

   An existing negative case, `_set_up_the_runner_between_mise_and_the_report`
   (`tests/unit/tasks/test_cpu_count_report_workflow.py:167-171`), inserts
   exactly such a step and expects a failure. PR #332 tightens this further,
   to a consecutive triple of install, report and probe. Moving the clearing
   step below the report would let the report (and #332's probe) read the
   token, which breaks requirement 2. So the plan must teach both CPU-count
   checks, and #332's probe check, to step over exactly the clearing step.
   That is in-scope build-system work, which the item does not mention.
2. **The gate job installs its tools after mise-action, not in it.** Its
   mise-action step runs with `install: false` and `cache: false`. The next
   step, "Install the gate's tools", runs `mise install` for uv and python,
   with no lockfile (`tasks/ci_experiment/gate_job.py:57-76`). A local cold
   run of that install made a request to `api.github.com/repos/astral-sh/uv`.
   A clearing step straight after "Install mise" would send that install
   back to unauthenticated requests. This is the lazy-install re-scope
   trigger the item names, found before the run rather than by it. A narrow
   fix is to give that one step its own
   `MISE_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`. Requirement 2 already
   excludes a step's own deliberate use, and the gate's token is only
   `contents: read, actions: read`. The new invariant must then accept that
   step. Requirement 2 and the gate's canonical form need to say so.
3. **A dispatched pin guard cannot be made to open zero issues.**
   `--maximum-new-issues` must be at least 1
   (`tasks/vendor/commands.py:140-141`), and the workflow hard-codes
   `--open-issues`. Feed-outage issues are uncapped. With more than one new
   finding, the guard opens a "guard tripped" stand-in issue and fails. So
   the "Dispatched guard check" criterion is met only when the guard itself
   is healthy. Dispatching straight after a green scheduled run on `main`
   makes that likely, but not certain.

Two smaller corrections:

- **A second fixture pins `MISE_TOKEN_NOT_MAIN_ONLY`.** It is
  `a-mise-action-left-to-its-default-token`
  (`tests/unit/tasks/test_rust_cache_workflow.py:213-215`, ids around
  `:429-448`). The item's "Old rule removed" criterion names only
  `a-mise-action-given-the-token-on-every-ref`. Both must go. The "input
  removed" token fixture replaces the first.
- **The rate-limit budget fits in practice, but not in the worst case.**
  - A cold install makes 5 authenticated API requests, all from the two
    `ubi:` tools. The aqua tools, pinned in `mise.lock`, make none, and a
    warm cache makes none.
  - In the busiest hour of the last 30 days (27 `Main` runs, 2026-11-24
    19:00 UTC), every mise install that ran was a cache hit.
  - If all 27 runs had been cold, they would have made about 27 × 15 × 5 ≈
    2,025 requests. That is above the 1,000-an-hour limit. The break-even
    point is about 13 fully cold pull-request runs in one hour.
  - The cache key hashes `mise.toml`, which holds every task. So any merge
    that touches `mise.toml` sends every open PR's next run cold. That is
    exactly what happened in the incident on PR #332.

## Detailed Findings

### The pinned action's source (`jdx/mise-action@e6a8b39`)

The source was read with `gh api` at the pinned commit. `action.yml` and
`src/index.ts` were copied into the session scratchpad.

- **Input.** `github_token` has `required: false` and defaults to
  `${{ github.token }}` (`action.yml`).
- **The one export.** In `setEnvVars()` (`src/index.ts:246-282`):

  ```ts
  const set = (k: string, v: string): void => {
    if (!process.env[k]) { core.info(`Setting ${k}=${v}`); core.exportVariable(k, v) }
  }
  ...
  const githubToken = core.getInput('github_token')
  if (githubToken) {
    // Don't use GITHUB_TOKEN, use MISE_GITHUB_TOKEN instead to avoid downstream issues.
    set('MISE_GITHUB_TOKEN', githubToken)
  } else {
    core.warning('No MISE_GITHUB_TOKEN provided. You may hit GitHub API rate limits ...')
  }
  ```

  - `core.exportVariable` appends the variable to `$GITHUB_ENV` and also
    sets it in the action's own `process.env`. That second effect is how
    `mise install`, run later in the same step, gets it. `mise()` passes
    the whole `process.env` to every mise subprocess (`:629-649`).
  - `set` skips the export when `MISE_GITHUB_TOKEN` is already non-empty in
    the step's environment. An empty value set by an earlier clearing step
    does not block a later re-export.
  - The other variables `setEnvVars` exports carry no token:
    `MISE_EXPERIMENTAL`, `MISE_LOG_LEVEL`, `MISE_TRUSTED_CONFIG_PATHS`,
    `MISE_YES`, and the `PATH` additions (`core.addPath`).
- **No other route.**
  - Outputs: only `cache-hit` (`:63`, `:297`).
  - Saved state: only `PRIMARY_KEY` and `MISE_DIR` (`:293-294`).
  - There is no post step. `runs:` has only `main: dist/index.js`, and the
    cache save happens inside the main step (`:99-100`).
  - `setupWings` exports only `MISE_WINGS_ENABLED`, and only when
    `wings_enabled` is true. No step sets it.
- **The `mise env` export.** With the default `env: true`,
  `exportMiseEnv()` (`:156-209`) exports everything `mise env --json`
  prints. Locally, with `MISE_GITHUB_TOKEN=sentinel…`, `mise env --json`
  (mise 2026.10.8, the CI version) printed only `CARGO_HOME`, `GOBIN`,
  `GOROOT`, `PATH`, `RUSTUP_HOME`, `RUSTUP_TOOLCHAIN` and `VIRTUAL_ENV`. The
  sentinel never appeared, and `mise env --redacted --json` printed `{}`.
  `mise.toml`'s `[env]` holds only `_.python.venv`.
- **Answer to the first acceptance criterion.** `MISE_GITHUB_TOKEN` is the
  only variable the action writes to `$GITHUB_ENV` carrying the token.
  Nothing else carries it.
- **Masking.** The action never calls `setSecret` on the token. The runner
  masks `secrets.GITHUB_TOKEN` itself, which is why logs show `***`.

### Every mise-action step

- **`main.yml`: 18 steps, in 18 jobs.**
  - Every step is named "Install dependencies".
  - None has a step-level `if:`.
  - All pass `version: "2026.10.8"`, `install: true`, `cache: true` and
    `experimental: true`, and differ only in `cache_key_prefix`.
  - All pass the folded main-only expression as `github_token`.
  - The step after each is always "Report the runner's CPU counts".
  - Lines (mise-action step / next step): test-unit 43-55/57;
    test-integration 128-138/140; test-e2e 221-230/232;
    test-visual-regression 285-294/296; check-build-system 344-353/355;
    check-visualiser-server 386-399/401; check-cli 464-476/478;
    check-supply-chain 531-541/543; check-architecture 568-578/580;
    check-attribution 665-676/678; check-visualiser-frontend 720-729/731;
    check-measure-harness 768-778/780; check-docs 802-811/813;
    assemble-runtime 863-872/874; smoke-runtime 942-951/953; prerelease
    1030-1039/1041; release 1213-1222/1224; build-docs 1373-1382/1384.
  - A pull-request run executes 15 mise-action jobs, counting the three
    two-OS matrices, as confirmed in run 51303439140. A push to `main` adds
    check-measure-harness, assemble-runtime, smoke-runtime and prerelease.
- **`runtime-pin-guard.yml`: 1 step** (lines 34-40).
  - It has no `github_token` input, so it gets the default token. It
    therefore exports the job token (`issues: write`) to the guard step on
    every ref today.
  - The guard step (42-50) sets its own
    `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
  - `tests/unit/tasks/test_vendor_pin_guard_workflow.py` pins the
    workflow's shape. Its mise-action check (:58-61) looks only at
    `install`. Its "no `run:` contains `${{`" check (:83-85) means a
    clearing step's `run:` must stay expression-free: put the condition in
    `if:` and write a literal `MISE_GITHUB_TOKEN=`.
- **The generated ci-experiment workflows.**
  - `experiment_workflow` (`tasks/ci_experiment/generator.py:118-137`)
    keeps one job and rewrites only these:
    - job-level `if` and `continue-on-error`;
    - triggers (push to `ci-experiment/**`);
    - matrix and repetition;
    - names;
    - `needs: experiment-gate`;
    - cache steps, where the token input is kept;
    - permissions, narrowed to `contents: read`;
    - timeout and key order.
  - Step `if:` conditions and `github.ref` expressions are copied
    unchanged. `test_every_other_step_is_mains_in_order`
    (`tests/unit/tasks/ci_experiment/test_generator.py:272-276`) and
    `test_mise_restores_under_mains_key_and_never_saves` (:247-255) pin this.
  - A clearing step in `main.yml` therefore survives into every generated
    workflow. Its `github.ref != 'refs/heads/main'` condition is always
    true there.
  - No generated workflow is committed. The workflow is rendered into a
    temporary jj workspace and pushed to `ci-experiment/<slug>/<arm>/<attempt>`
    (`push.py:717-724`, `vcs.py:273-288`).
  - Tests render the workflow for every supported job × OS × arm × policy
    (`test_generator.py:_cases` :122-128, `_every_generated_text` :480-501).
    The supported jobs are test-unit, test-integration, test-e2e,
    test-visual-regression and nine check-* jobs (:58-72).
- **The gate job** (`tasks/ci_experiment/gate_job.py:34-87`).
  - It has `permissions: {contents: read, actions: read}`.
  - The "Install mise" step has no `github_token` (default token),
    `install: false`, `cache: false` and `env: false`.
  - "Install the gate's tools" then runs `mise install` for
    `uv = "0.11.6"` and `python = "3.14.4"`, with no lock.
  - "Run the experiment gate" uses `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
  - `guard.py:364-372` requires the gate to equal `canonical_gate_job`
    byte for byte. `REFERENCES_A_SECRET` (`guard.py:43-45`) allows only
    `secrets.GITHUB_TOKEN`.
  - The test model `tests/unit/tasks/ci_experiment/mise_action.py:57-76`
    exports `MISE_GITHUB_TOKEN` when the input is non-empty, and skips keys
    already in the step's env. Its `MODELLED_INPUTS` (:13-23) omits
    `cache_key_prefix` and `experimental`, so it cannot be reused as-is on
    `main.yml`'s steps.
- **Lazy install in the gate.** A local cold `mise install` of the gate's
  config, unauthenticated, made one request to
  `https://api.github.com/repos/astral-sh/uv`. The run did not complete:
  attestation verification failed against the local trust root, so the
  full count is unknown. The remaining version lookups went through
  `mise-versions.jdx.dev`.

### Existing invariants (`tests/unit/tasks/rust_cache_rules.py`)

- **The framework.**
  - `Rule` is a `@unique StrEnum` (:78-121).
  - `Finding(rule, where: str)` (:124-127).
  - `rust_cache_findings` (:181-204) concatenates the rules. The two token
    rules run over every job, not only the cached ones.
  - No test asserts what `Finding.where` says. Naming the job and step, as
    the item requires, is a new pattern.
- **`MISE_TOKEN_NOT_MAIN_ONLY`** (`_mise_token_findings`, :380-390).
  - It finds steps whose `uses` starts with `jdx/mise-action@`.
  - It requires `with.github_token` to equal `MAIN_ONLY_JOB_TOKEN`
    (:41-43) after whitespace normalisation (:239-240, :341-342).
  - It reports the job only.
  - Fixtures: `_mise_token_left_to_its_default` (delete check-cli's input,
    :213-215) and `_mise_token_on_every_ref` (test-e2e's set to
    `${{ secrets.GITHUB_TOKEN }}`, :218-222).
- **`JOB_TOKEN_BESIDE_SIGNING_SECRET`** (`_signing_secret_findings`,
  :393-418).
  - It keeps a per-job flag, `mise_exports_the_token`, which is OR'd with
    `token != ""` at each mise-action step and never cleared.
  - It merges workflow, job and step `env`, and looks only at steps holding
    `ACCELERATOR_RELEASE_SECRET_KEY`.
  - A step blanks the token only through its own
    `env.MISE_GITHUB_TOKEN == ""`.
  - It reports a step when `GH_TOKEN` is present or the token is received,
    naming both job and step.
  - It never parses `$GITHUB_ENV` writes. Because the sign steps run only
    on `main`, where nothing will be withdrawn, the sticky model stays
    right after PP-1066. With `github_token: ${{ secrets.GITHUB_TOKEN }}`,
    `token != ""` still sets the flag, and the sign steps still pass by
    their blanks.
  - Fixtures: `_job_token_beside_the_signing_secret` (:225-229) and
    `_mise_token_reaching_the_signing_secret` (:232-235). Both remain valid.
- **The tests** (`tests/unit/tasks/test_rust_cache_workflow.py`).
  - Fixtures are in-code mutations of the live `main.yml`. The `wf` fixture
    is `yaml.safe_load` of it (:33, :40-42).
  - `RULE_FIXTURES` (:358-579) feeds
    `test_each_fixture_reports_only_the_rule_it_breaks` (:586-596), which
    asserts the set of rules found equals exactly the expected one.
  - `test_the_workflow_and_tasks_break_no_rust_cache_rule` (:582-583)
    expects no findings.
  - A new invariant added to `rust_cache_findings` must therefore not fire
    on any existing fixture. None of them touches steps after mise-action,
    so none should.
- **Reach.** `rust_cache_rules` is imported only by
  `test_rust_cache_workflow.py`. It never runs over
  `runtime-pin-guard.yml` or generated workflows. The new invariant needs
  its own driver over `workflow_paths(.github/workflows)` plus the
  generated workflows.
- **Reusable helpers** (`tests/unit/tasks/workflow_model.py`).
  - `MISE_ACTION` (:6), `steps_of` (:17-18) and `index_of_step_using`
    (:21-29, first match only).
  - `variables_set_by` (:43-50).
  - `github_env_writes(step)` (:53-65). It maps each name written to
    `$GITHUB_ENV` to its value, resolving `$VAR` through the step's env.
    This is what the clearing-step checks (d) and (e) need.
  - `workflow_paths` (:68-89).
  - Existing "main.yml plus experiment workflows" pattern:
    `cpu_count_report_rules.workflows_held_to_the_cpu_count_report`
    (:96-102).
- **Other constraints a clearing step must meet.**
  - `test_workflows.py`: `test_signing_secret_only_in_sign_steps`
    (:157-166), `test_every_action_is_pinned_to_a_commit` (:749-760) and
    `test_every_mise_action_installs_the_mise_floor` (:733-746). A plain
    `run:` step meets all three.
  - `HASHED_VARIABLE_SET_LATE` (rust_cache_rules :243-251) watches only
    the `CARGO`, `CC`, `CFLAGS`, `CXX`, `CMAKE` and `RUST` prefixes, so a
    `MISE_GITHUB_TOKEN` write does not trip it.

### PP-1039 decisions D44, D45 and D47

Source: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`.

- **D44** (:2681-2703), "Grant every cached job `actions: write`, and keep
  it out of the checkout".
  - Its cost line (:2693-2695) says a PR run's token "can delete the run's
    own caches, though nothing there hands it to the guard".
  - After PP-1066, a PR run's mise-action step holds that token. The cost
    text should say the token now reaches the install step off `main`.
- **D45** (:2705-2726), "Hand the job token to the guard and to
  mise-action on `main` only".
  - Enforced at `GUARD_WITHOUT_JOB_TOKEN`, `MISE_TOKEN_NOT_MAIN_ONLY` and
    the expression literal.
  - Pinned by three fixtures, including
    `[a-mise-action-given-the-token-on-every-ref]`.
  - Its cost (:2715-2717) names the anonymous rate limit.
  - The PP-1014 baseline inventory also lists the second fixture,
    `[a-mise-action-left-to-its-default-token]`, which D45 does not cite.
- **D47** (:2743-2760), "Keep the job token out of every step that holds
  the signing secret". Its "Why" says the export happens "on `main`", which
  stays true. No correction is needed beyond the item's check.
- **Other text in the plan stating the main-only spelling or "PR runs
  carry no token".** Requirement 8's sweep should cover these:
  - Desired End State (:100-108);
  - Decision 14 (:283-311), including :302-311 and the threat model at
    :312-326;
  - the Phase 7 rule list (:419, :1607-1611);
  - the fixtures (:1629-1642);
  - the workflow change (:1666-1674);
  - the manual check (:1723-1727);
  - :1805-1806;
  - D33 (:2484-2496: "a pull-request run, which never carries the token").
- **Elsewhere in `meta/`.** `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:155-162`
  and the PR descriptions 309, 310 and 313 record the main-only state as
  history. They need no edit.

### Other readers of the job token after install

- **Cache guard.**
  - The guard picks `GhActionsCache` only when `GH_TOKEN` is truthy
    (`tasks/shared/cargo_cache_guard.py:355-359`). It never reads
    `MISE_GITHUB_TOKEN`.
  - `cargo_command.py:14-16` strips `GH_TOKEN`, `GITHUB_TOKEN` and
    `MISE_GITHUB_TOKEN` before running cargo. `test_deps.py:186-213` does
    the same for tool builds.
  - The 11 guard steps pass the main-only `GH_TOKEN` (`main.yml` 93-97,
    190-194, 260-264, 324-328, 431-435, 506-510, 620-624, 633-637,
    1084-1088, 1273-1277, 1310-1314). These are unchanged.
- **No step relies on the exported copy for its own work.**
  - No `run:` calls `gh` or `curl api.github.com` directly.
  - `prerelease:prepare` and `release:prepare` depend on `github:check-auth`
    (`gh auth status`), and get an explicit `GH_TOKEN`.
  - The finalise steps (1118-1122, 1303-1307, 1340-1344) take
    `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` unconditionally, on push only.
  - The runtime-pin guard and the gate take their own `GH_TOKEN`.
  - The item's assumption holds for these steps.
- **Sign steps** (1093-1097, 1279-1283, 1316-1320). Each blanks
  `MISE_GITHUB_TOKEN` in its own `env:`, and they run only on push.
- **Other actions using the job token by default.**
  `actions/attest-build-provenance`, the Pages actions, and
  `create-github-app-token` (which mints app tokens) are unaffected.
- **Token exposure inside the mise-action step itself.**
  - Off `main`, the token stays readable by everything that step runs from
    pull-request-controlled config: `mise install`, the
    `[hooks] postinstall = "uv sync --only-group build --frozen"` hook
    (`mise.toml:56`), and the evaluation of `mise env`.
  - Requirement 2 accepts this by definition.
  - For same-repository PRs the author already has push access. For fork
    PRs the token is read-only. The D44/D45 threat-model text should still
    record it.

### Rate-limit callers and budget

- **Cold install cost.** A local cold, locked install with mise 2026.10.8
  made these GitHub REST requests:
  - `ubi:jedisct1/minisign@0.12`: 3 requests (`releases/tags/v0.12`, a 404,
    then `releases/tags/0.12`, then the asset via the API).
  - `ubi:sigstore/cosign@3.1.3`: 2 requests (tag, then asset).
  - The aqua tools (actionlint, cargo-deny), `jq` and `shfmt`: none. They
    downloaded from `github.com/.../releases/download` with the
    `mise.lock` URLs, which does not count against the REST limit.
  - Total: about 5 requests per cold job.
- **A warm cache makes none.** In run 51303439140 all 15 PR jobs logged
  "mise cache restored from key".
- **The incident** (run 51331432786, attempt 1, "Run E2E tests
  (macos-latest)"):
  - The step logged "mise cache not found for
    mise-v1-macos-arm64-macos26-2026.10.8-ddbe229…".
  - The very first ubi request got a 403, so the shared runner IP's 60 an
    hour were already spent.
  - PR #332 edits `mise.toml`, so its key hash is new.
- **Why caches go cold.**
  - The cache key hashes every `mise*.toml` and `mise*.lock`
    (`index.ts:15-41`), and the restore is exact-key only, with no
    `restoreKeys` (`:296`).
  - `mise.toml` holds every task, so a task edit sends every job cold.
  - PR runs check out the merge commit, so a `mise.toml` change on `main`
    sends every open PR's next run cold until `main`'s push run saves the
    new key.
- **Volume, from `gh run list`, 2026-11-23 to 2026-12-23.**
  - 507 `Main` pull-request runs, 46 `Main` pushes, 28 `CI experiment`
    pushes and 30 scheduled pin-guard runs.
  - The busiest hour for mise-using workflows was 2026-11-24 19:00 UTC,
    with 27 `Main` PR runs. Many were cancelled by
    `cancel-in-progress`.
  - Every mise install that ran in that hour was a cache hit (0 misses).
  - The next busiest hours had 23 and 18 runs.
  - The busiest hour had at most 3 `main` pushes.
- **Other callers using the job token.**
  - The cache guard makes about 1 `gh cache list` per guarded job on
    `main`, about 10 per `main` run (PP-1039 plan :1942-1944).
  - The release finalise steps.
  - The gate's `gh` calls for each experiment attempt.
  - The daily pin guard's issue listing and creation (`issues: write` job).
- **Budget.**
  - Measured: about 0 from mise in the busiest hour, plus about 30 from the
    guard if 3 `main` pushes landed. Well under 1,000.
  - Worst case, all cold: 27 × 15 × 5 ≈ 2,025. Over the limit.
  - The plan's budget must rest on the measured cold rate, or on the
    pattern that cold runs come from `mise.toml` changes. It cannot rest on
    the run count alone. PP-1028 (caching mise's downloads) is the
    mitigation if it ever binds.

### `runtime-pin-guard.yml` dispatch inputs

- **Triggers and inputs.**
  - Triggers: a daily cron at 06:17, plus `workflow_dispatch`.
  - The dispatch has one input, `maximum-new-issues`: `type: number`,
    `default: 10`, with no validation in the workflow.
  - The step runs `mise run vendor:guard-pins -- --open-issues
    --maximum-new-issues "${MAXIMUM_NEW_ISSUES:-10}"`.
- **The cap.**
  - `tasks/vendor/commands.py:140-141` rejects any value below 1, and
    `test_vendor_pin_guard_task.py:229-231` pins that. The smallest
    accepted value is 1.
  - `--open-issues` is hard-coded, so the workflow never takes the dry-run
    path (`DryRunIssueTracker`, `issues.py:189-210`).
- **Cap semantics** (`issues.py:108-141`, `guard.py:59-78`).
  - Outage issues are opened first and never count towards the cap.
  - Finding drafts exclude markers that already have an open issue.
  - With more drafts than the cap, the guard opens a single "guard
    tripped" issue and fails the run.
- **What this means for the criterion.**
  - A dispatch at cap 1 opens zero issues only when there are no new
    findings and no feed outage.
  - The criterion's "the runtime-pin guard step succeeds" depends on the
    guard's own health, not on PP-1066.
  - Dispatching right after a green scheduled run on `main` makes zero new
    issues likely.
  - Changing the workflow to allow a dry run would change job work, which
    requirement 7 forbids.

### Rules that pin step positions in `main.yml`

- **They break.** These checks fail if a clearing step goes between
  mise-action and the report:
  - `cpu_count_report_rules.follows_mise_directly` and
    `has_the_right_form` (:61-71), applied to `main.yml` and every
    ci-experiment workflow (`test_cpu_count_report_workflow.py:78-82`).
    The negative case `_set_up_the_runner_between_mise_and_the_report`
    (:167-171) expects `["check-cli"]`.
  - `generator._reports_cpu_counts_once_its_tools_are_installed`
    (:172-180), via `_require_testable` (:156-157). This would make every
    supported job refuse to generate. That breaks
    `test_every_generated_workflow_holds_to_the_cpu_count_report`
    (`test_generator.py:504-522`), the refusal test (:455-477), whose
    negatives include `_set_up_the_runner_before_reporting`, and every
    caller of `experiment_workflow(main…)` (`test_actions_state.py:36-41`,
    `test_run_plan.py:37-41`, `push_world.py:144`).
- **They hold.** These checks keep passing:
  - `reports_before_any_other_task` (:39-53), as long as the clearing step
    runs no mise task.
  - The step name "Report the runner's CPU counts" (:85-94).
- **They do not pin positions.**
  - `tasks/shared/ci_timing/`: `WorkflowJob.map_steps` (`workflow.py:209-225`)
    matches API steps to workflow steps by display name, so a new named
    step just maps. A clearing step skipped on `main` still appears in the
    API's step list, as skipped.
  - The baseline inventory and coverage check
    (`tasks/shared/baseline_inventory/checks.py`, `baseline_coverage/`).
    They key checks by command text, and are derived from saved run copies
    rather than the live `main.yml`. `measure:baseline-inventory --check`
    regenerates from those copies. The committed
    `meta/measurements/PP-1014-baseline-inventory*.json` is a historical
    snapshot. Removing the two old fixtures leaves their ids in the snapshot
    without failing anything.
- **The workable shape.**
  - Order: mise-action, then the clearing step, then the CPU-count report.
  - Both CPU-count checks treat "mise-action, optionally followed by
    exactly its clearing step" as "its tools are installed".
  - The negative cases keep failing for any other inserted step.
  - The `CpuCountsNotReportedError` message ("straight after installing
    its tools") still reads true.
  - Recognise the clearing step by its form, not its position: the `if:`,
    the `$GITHUB_ENV` write and the `env:` blank. Share that recogniser
    between the new invariant and the CPU-count checks.

### Interaction with PR #332 (PP-1063, `PP-1063-probe-runner-speed-and-calibrate-classes@origin`)

- **What it changes.**
  - It adds "Probe the runner's speed" (`mise run host:runner-speed`,
    `timeout-minutes: 2`) straight after "Report the runner's CPU counts"
    in the 18 `main.yml` jobs.
  - It replaces the generator's pairwise check with
    `_measured_setups(job)`, the consecutive triples
    `(installs, reports, probes)`.
  - It adds `RunnerSpeedNotProbedError`, with a `begun_before_the_probe`
    variant for slugs begun from older arms.
  - It adds `tests/unit/tasks/runner_speed_probe_rules.py`.
    `probes_straight_after_reporting_cpu_counts` pairs the report with the
    probe only, so a clearing step placed before the report does not affect
    it.
  - It also edits `mise.toml`, adding the `host:runner-speed` and
    `measure:calibrate-speed` tasks.
- **The two changes conflict in the same places.** PP-1066's edits land in
  the triple check (`generator.py`), `cpu_count_report_rules.py`, and the
  first step lines of the same 18 `main.yml` jobs. Whichever lands second
  rebases:
  - If #332 lands first, PP-1066 widens the triple to install, optional
    clearing step, report, probe.
  - If PP-1066 lands first, #332's `_measured_setups` must step over the
    clearing step. Its `begun_before_the_probe` advice already shows how
    the harness handles arms built from older `main.yml`.
- **Old arms.** Accepting the clearing step as optional, rather than
  required, in the generator keeps older arms generating. Experiment slugs
  begun before PP-1066 have the main-only token, so they carry no token,
  which is safe. Enforcement stays in the new invariant test.
- **Rate limit.** Merging #332 itself changes `mise.toml`, so every open
  PR's next run goes cold. It is the very event that triggered the
  incident.

## Code References

- `.github/workflows/main.yml:43-55` — the first mise-action step and its
  main-only `github_token` (repeated in 18 jobs; see the table above)
- `.github/workflows/main.yml:1093-1097, 1279-1283, 1316-1320` — the sign
  steps' `MISE_GITHUB_TOKEN: ""`
- `.github/workflows/runtime-pin-guard.yml:3-11, 34-50` — dispatch input and
  the mise-action and guard steps
- `tasks/ci_experiment/generator.py:75-81, 118-137, 156-157, 172-180` —
  CPU-count adjacency refusal and the rewrite pipeline
- `tasks/ci_experiment/gate_job.py:9, 34-87` — the gate's tools, its
  `install: false` mise-action and its later `mise install`
- `tests/unit/tasks/rust_cache_rules.py:41-43, 112-117, 380-418` — the
  main-only literal and the two token rules
- `tests/unit/tasks/test_rust_cache_workflow.py:213-235, 429-448, 582-596`
  — token fixtures and the fixture test
- `tests/unit/tasks/cpu_count_report_rules.py:39-71, 96-102` — CPU-count
  position rules
- `tests/unit/tasks/test_cpu_count_report_workflow.py:78-82, 167-171,
  230-234`
- `tests/unit/tasks/workflow_model.py:6, 17-65` — reusable workflow helpers
  (`github_env_writes`)
- `tests/unit/tasks/ci_experiment/mise_action.py:13-23, 57-76` — the test
  model of the action's exports
- `tests/unit/tasks/ci_experiment/test_generator.py:58-72, 122-128,
  247-276, 455-522`
- `tasks/vendor/commands.py:124-147` — `--maximum-new-issues` floor of 1
- `tasks/shared/vendor/pin_guard/issues.py:30, 108-141, 189-210` — cap
  semantics and the dry-run tracker
- `tasks/shared/cargo_cache_guard.py:355-359` — the guard reads `GH_TOKEN`
  only
- `tasks/shared/cargo_command.py:14-16` — cargo's environment is stripped
  of all three tokens
- `mise.toml:3-4, 37, 41, 43-56` — `[env]`, the two `ubi:` tools,
  `lockfile = true`, the `postinstall` hook
- `jdx/mise-action@e6a8b39` `src/index.ts:156-209, 246-282, 629-649` and
  `action.yml` (`github_token` default)

## Architecture Insights

- **The ref is the trust boundary.** It is expressed twice in `main.yml`:
  in token inputs (`github.ref == 'refs/heads/main' && … || ''`) and, after
  PP-1066, in a step condition (`always() && github.ref != 'refs/heads/main'`).
  The generator copies step conditions verbatim, and experiment branches
  are never `main`. So the generated workflows always withdraw the token.
- **The repo models the action twice.** Once in `rust_cache_rules`, as a
  sticky export flag, and once in the ci-experiment
  `mise_action.py`, as an exports map. The new invariant needs a third
  view: the step after which the exported copy is withdrawn. Better to
  model "who can read the exported copy" once, and let
  `JOB_TOKEN_BESIDE_SIGNING_SECRET` keep its narrower question.
- **"Tools installed" is a recurring precondition.** The CPU-count rules,
  the generator and PR #332's probe all key off "the step straight after
  mise-action". A single recogniser for "mise-action plus its clearing
  step" keeps the three in step.
- **Fixtures are in-code mutations of live workflows**, pinned with
  `pytest.param(..., id=...)`. The new token and confinement fixtures fit
  that style. The generated-workflow fixtures can mutate a rendered
  `experiment_workflow(...)` document.

## Historical Context

- `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  — D44, D45 and D47, and Decision 14's threat model. It records the
  env-precedence evidence (a step's `env:` blank beats `$GITHUB_ENV`) from
  runs 50531386176, 50553964818 and 50556450134.
- `meta/reviews/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-review-1.md:729-748`
  — the security finding that introduced the main-only token.
- `meta/work/PP-1044-verify-the-cargo-cache-fix-on-later-main-runs-and-releases.md`
  — the outstanding `release` sign-step evidence. It is unaffected, since
  `main` does not change.
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:155-162`
  — the earlier observation that the main-only expression is `''` on
  experiment branches.
- `meta/reviews/prs/322-review-1.md` — noted that the ci-experiment
  `mise_action.py` model once omitted the `MISE_GITHUB_TOKEN` export (now
  modelled).

## Related Research

- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- **The gate job.** Options:
  - (a) give "Install the gate's tools" its own `MISE_GITHUB_TOKEN`, a
    deliberate own use;
  - (b) accept an unauthenticated gate install (one or more requests per
    attempt from a shared Linux IP);
  - (c) move the install into the mise-action step. The action's
    `mise_toml` input writes to the process cwd, not `working_directory`,
    so (c) is not a drop-in.

  Option (a) is the smallest. It needs requirement 2 and the invariant to
  allow a later step's own `MISE_GITHUB_TOKEN`, as they already allow own
  `GH_TOKEN`s.
- **The full cold-install count of the gate's uv and python install.** The
  local probe stopped at attestation verification. A first PR-run of the
  generated gate cannot observe it either, since generated workflows do not
  run on the PR.
- **The CPU-count rules.** Does the plan relax them by recognising the
  clearing step's form (recommended), or by allowing any one step between?
  The latter would weaken the existing negative case.
- **The rate-limit argument.** Is "busiest hour, all mise caches warm,
  plus guard calls" acceptable evidence, given the worst case (all cold)
  is about twice the limit? Or does the plan need the historical cold-run
  rate per hour (the "mise cache not found" lines across the 30 days of
  logs)?
- **The dispatched guard check.** Should it be rephrased as "the guard step
  runs and its `env:` listing is blank, and any failure is the guard's own
  (findings or outages)", given that a cap of 0 is impossible?
