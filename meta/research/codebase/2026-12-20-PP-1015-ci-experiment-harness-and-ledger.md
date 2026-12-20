---
type: "codebase-research"
id: "2026-12-20-PP-1015-ci-experiment-harness-and-ledger"
title: "CI experiment harness, guard, budget gate, quota command and ledger: what exists to build on"
date: "2026-12-20T17:22:35+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1015"
parent: "work-item:PP-1015"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-11-15-PP-956-parallelise-the-serial-test-suites"]
topic: "CI experiment harness, guard, budget gate, quota command and ledger: what exists to build on"
tags: ["research", "codebase", "build-system", "ci", "github-actions", "experiments", "caching", "rust-cache", "mise-action", "security", "workflows", "invoke", "measurements"]
revision: "0b91f15ad7d884e6c0c300ae41aa8dab68051fca"
repository: "accelerator"
last_updated: "2026-12-20T17:22:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# CI experiment harness, guard, budget gate, quota command and ledger: what exists to build on

**Date**: 2026-12-20 17:22 UTC
**Author**: Toby Clemson
**Git Commit**: 0b91f15ad7d884e6c0c300ae41aa8dab68051fca
**Branch**: none (jj workspace `pp-1015`, detached)
**Repository**: accelerator

## Research Question

For the work item
`meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`, which
covers the CI experiment harness, guard, budget gate, quota command and
ledger, this document answers:

- how the current CI is defined and tested
- how invoke tasks register new commands and their tests
- how GitHub Actions caches are keyed and restored today
- where the release secrets and the `publish` environment are used
- what existing code can be reused for generating a workflow from
  `main.yml`, guarding it, and counting jobs and API requests
- where a ledger under `meta/measurements/` should live, and how meta
  documents get templates and frontmatter validation

The parent epic, PP-1014, and the prior research,
`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`, are
covered as context.

## Summary

- **Extracting jobs is easy.** `main.yml` (about 1,360 lines) is the only
  pipeline workflow. It uses no YAML anchors, reusable workflows or
  composite actions, so every job can be lifted out on its own. The only
  links between jobs are `needs:` and artifact hand-offs.
- **Branch pushes cannot start the main pipeline.** `main.yml` triggers
  only on pushes to `main` and on pull requests, so a push to
  `ci-experiment/**` never starts it, unless a candidate edits those
  triggers. `runtime-pin-guard.yml` runs only on a schedule or by dispatch.
- **Release surface.** It lives entirely in four jobs:
  - `prerelease` and `release`, which deploy to `publish` and are the only
    readers of `ACCELERATOR_RELEASER_SECRET` and
    `ACCELERATOR_RELEASE_SECRET_KEY`
  - `approve-release`, which uses the `release` environment
  - `deploy-docs`, which uses the `github-pages` environment, and
    `build-docs`, which needs `release`
- **Guard precedent.** `tests/unit/tasks/rust_cache_rules.py` has the
  shape the experiment guard needs: a `Rule` StrEnum, a `Finding`, a
  `*_findings(workflow)` function, a clean-run test on the real
  `main.yml`, and parametrised breakages, each of which must report
  exactly its rule. But it lives in `tests/`. The experiment guard must
  also run inside the gate job, so it has to be production code under
  `tasks/`, which needs a YAML library there. PyYAML 6.0.3 is already in
  the `build` group, with `types-pyyaml` stubs for pyrefly.
- **Caches are keyed per job id.** rust-cache keys include the job id, and
  `python -m tasks.shared.cache_pins "$GITHUB_JOB"` rejects job ids it
  does not know. So **an experiment job must keep its `main.yml` job id**
  (for example `test-unit`) to restore `main`'s entries. The
  `<slug> / <arm> / <os> / rep <n>` label then belongs in the job's
  `name:`, built from matrix values. Every cache action already has a
  restore-only form:
  - rust-cache: `save-if: false`
  - pinned `jdx/mise-action`: `cache_save: false`
  - `actions/cache`: its `actions/cache/restore` sub-action
- **Nothing counts runs, jobs or API requests today.** The only GitHub
  adapters are `tasks/shared/github_actions_cache.py` (`gh cache
  list/delete`, injectable `GhRunner`) and the pin guard's `gh api
  --paginate` adapter. Both inject a runner through a Protocol, which
  makes a counting decorator around the runner the natural seam for the
  harness's own request ledger. Tests fake `gh` with `StubGh`, a real
  executable on `PATH`.
- **The ledger has no validation constraints.** `meta/measurements/` is
  not a configured doc-type folder, so no validator, index or visualiser
  sees it, and a Markdown ledger there cannot break `mise run`. Its entry
  templates belong inside the ledger. Adding a file to `templates/` breaks
  a visualiser contract test.

## Detailed Findings

### 1. How CI is defined today

**Workflows.** `.github/workflows/` holds only `main.yml` and
`runtime-pin-guard.yml`. There is no `.github/actions/` directory.

**`main.yml` triggers and settings**
- Triggers (`main.yml:3-11`): `push` to `main`, and `pull_request` with
  types opened, reopened and synchronize.
- Workflow concurrency (`main.yml:15-17`): `main-${{ PR number ||
  run_id }}`, cancelling in progress only for pull requests.
- No workflow-level `permissions:` and no workflow-level `env:`.

**`main.yml` jobs**

| Job | Line | Notes |
|---|---|---|
| `test-unit` | 20 | `os` matrix ubuntu/macos, fail-fast false |
| `test-integration` | 105 | same `os` matrix |
| `test-e2e` | 202 | same matrix; `runs-on` maps ubuntu-latest to `ubuntu-24.04` (210) |
| `test-visual-regression` | 269 | `timeout-minutes: 20` |
| `check-build-system` | 330 | |
| `check-visualiser-server` | 355 | |
| `check-cli` | 431 | |
| `check-supply-chain` | 503 | |
| `check-architecture` | 534 | |
| `check-attribution` | 624 | |
| `check-visualiser-frontend` | 688 | |
| `check-measure-harness` | 710 | push-only, `continue-on-error`, `timeout-minutes: 10` |
| `check-docs` | 759 | |
| `ci-passed` ("CI passed") | 786-809 | `if: always()`, `permissions: {}`; runs a jq check over `toJSON(needs.*.result)` |
| `assemble-runtime` | 817 | push-only |
| `smoke-runtime` | 884 | push-only |
| `prerelease` | 924 | push-only; see section 4 |
| `approve-release` | 1084 | push-only; see section 4 |
| `release` | 1114 | push-only; see section 4 |
| `build-docs` | 1304 | needs `release` |
| `deploy-docs` | 1339 | needs `build-docs` |

**Timeouts.** Only two jobs set `timeout-minutes`: visual regression (20)
and the measure harness (10). Every other job inherits GitHub's 360-minute
default. A macOS job-hours budget that counts a planned job "at its
timeout" therefore needs the harness to set a timeout on every experiment
job, as the work item says.

**Permissions.** Every rust-cache job holds `contents: read, actions:
write`: test-unit, test-integration, test-e2e, test-visual-regression,
check-visualiser-server, check-cli, check-architecture,
check-attribution, prerelease and release. `rust_cache_rules.py:310-322`
(`CACHE_DELETION_NOT_PERMITTED`) *requires* this of `main.yml`, so the
experiment generator must strip it rather than inherit it.

**CPU-count report.** A "Report the runner's CPU counts" step running
`mise run host:cpu-counts` appears only in test-unit (`main.yml:89-90`)
and test-integration (186-187). `test_workflows.py:747-776` pins it there.
The harness has to add it to every other job under test.

**Job token.** `secrets.GITHUB_TOKEN` appears mostly in the "main-only"
form ``${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN ||
'' }}``:
- every `jdx/mise-action` `github_token`
- the `GH_TOKEN` step env that feeds the cargo cache guard

On an experiment branch this evaluates to `''`, as it does on pull
requests. The Finalise steps carry it unconditionally (1074, 1252, 1289).

### 2. How CI is tested

All workflow tests are unit tests under `tests/unit/tasks/`. They read the
real YAML with `yaml.safe_load`. None uses fixture workflow files: negative
cases deep-copy the loaded dict and mutate it in Python.

**`tests/unit/tasks/test_workflows.py`**

The `wf` fixture is at lines 132-134. YAML 1.1 reads the `on:` key as the
boolean `True`, so triggers are read as `wf[True]` (622, 802).

Helpers the guard can reuse or move into `tasks/`:

| Helper | Lines | What it does |
|---|---|---|
| `_needs` | 43-46 | normalises `needs:` to a list |
| `_environment_name` | 57-62 | the job's environment name, whether a string or a mapping |
| `_all_steps` | 121-124 | yields `(job, step)` pairs |
| `_reads_a_release_secret` | 166-168 | searches the JSON-dumped job for `secrets.<NAME>` |
| `_step_action` | 308-309 | the step's `uses:` without its ref |
| `_job_run_text` | 494-495 | the job's `run:` text, joined |
| `_push_only_jobs` | 826-836 | fixpoint over transitive `needs`, the shape needed for "needs a job that deploys to `publish`" |

Release-surface constants are at lines 37-40 and 116-118: `LOCK_GROUP`,
`PUBLISH_ENVIRONMENT`, `UNGATED_ENVIRONMENTS`, `SIGN_SECRET`,
`RELEASER_SECRET` and `RELEASE_SECRETS`. The invariant tests cover:
- signing-secret placement (140-186)
- attestation (223-275)
- release topology, with the `_BAD_MUTATIONS` list (288-462)
- nightly isolation (536-651)
- the docs lane (559-611)
- triggers (621-627)
- runtime jobs (662-696)
- CPU reports and caching (762-782)
- the `CI passed` gate, including executing its script with bash
  (801-888)

**Tests that run over every workflow file.** Two tests are parametrised
over every `.github/workflows/*.yml`:
- `test_every_mise_action_installs_the_mise_floor` (717-730)
- `test_every_action_is_pinned_to_a_commit` (733-744): every action must
  be pinned to a full commit SHA

A generated workflow copied from `main.yml` inherits compliance with both.
If a generated workflow were ever committed to `main`, both tests would
cover it automatically.

**Trigger pin.** `test_main_push_trigger_covers_only_main` (621) pins
`main.yml`'s push branches to `["main"]`, so experiments cannot be
triggered by widening `main.yml`. A separate experiment workflow file is
the only route, which matches the design.

**`tests/unit/tasks/test_rust_cache_workflow.py` with
`rust_cache_rules.py`.** This is the rule-engine precedent:
- `Rule(StrEnum)`, whose values are descriptions (79-121)
- `Finding(rule, where)` (124-127)
- `rust_cache_findings(workflow, repository)`, which chains per-rule
  generators (181-204)
- `test_the_workflow_and_tasks_break_no_rule` (582)
- `test_each_fixture_reports_only_the_rule_it_breaks`, parametrised over
  `RULE_FIXTURES` (358-579, test at 586-596)

The acceptance criterion "a fixture that breaks only that rule makes the
guard fail and name the rule" maps directly onto this shape.

**Shared workflow helpers.**
- `tests/unit/tasks/workflow_model.py` provides `steps_of`,
  `index_of_step_using`, `index_of_step_with_id`, `variables_set_by` and
  `github_env_writes`.
- `tests/unit/tasks/mise_task_graph.py` provides `tasks_run_by(job)` and
  `tasks_reached_by(job)` through `mise tasks --json`.

These are test-side today. The ones the in-run guard needs would move to
`tasks/shared/` and be imported back by the tests.

**Other workflow tests.**
- `tests/unit/tasks/shared/test_cache_pins.py` pins that the rust-cache
  jobs equal `RUST_CACHE_JOBS` (230).
- `tests/unit/tasks/test_vendor_pin_guard_workflow.py` covers
  `runtime-pin-guard.yml`.
- actionlint lints every workflow (`tasks/lint/workflows.py:18-27`, part
  of `build-system:check`).

**Fixture conventions.**
- Fixture files live in `tests/unit/tasks/fixtures/<topic>/`, with one
  subdirectory per case where needed, addressed via
  `Path(__file__).parent / "fixtures/..."`.
- There are no workflow YAML fixtures yet. The guard's fixtures would be
  the first, or would follow the in-code mutation style.
- Tests have no `__init__.py` and run in importlib mode, so they import
  helpers as `tests.unit.tasks.<module>`.

### 3. Cache keys and restores today

**`Swatinem/rust-cache`**
- Pinned to `c19371144d…`. The pin is enforced as
  `VERIFIED_RUST_CACHE_COMMIT` (`rust_cache_rules.py:57`).
- Every use has `id: rust-cache` and `key: ${{
  steps.cache-pins.outputs.key }}`.
- No use sets `prefix-key`, `shared-key`, `save-if` or
  `cache-directories`, so every run saves, pull requests included.
- Workspaces vary by job: `cli`, plus `cli -> target/release-guard` in
  test-integration and `cli -> .pup` in check-architecture.

**Key input**
- A `cache-pins` step runs `uv run --frozen --only-group build python -m
  tasks.shared.cache_pins "$GITHUB_JOB" >> "$GITHUB_OUTPUT"`
  (`main.yml:57-62` and in 9 other jobs).
- `tasks/shared/cache_pins.py:192-193` builds the key as `manifest_hash()`
  plus per-job tool pins. `manifest_hash()` is the SHA-256 of canonical
  JSON of `[profile]`, `[patch]` and `[workspace.dependencies]`
  (121-147). The per-job pins are `JOB_PINS` (161-167).
- An unknown job id raises `UnknownRustCacheJobError`, and the step exits
  1 (180-183, 205-207).
- The full prefix rust-cache saves under is `v0-rust-<key>-<job>-<OS>-<arch>-`,
  plus rust-cache's environment hash. `JobCachePrefix` rebuilds it in
  `tasks/shared/cargo_cache_guard.py:64-101`.

So restoring `main`'s entries depends on two things: the experiment job
keeps its `main.yml` job id, and it computes the same key input from the
arm's own tree. A candidate that changes `cli/Cargo.toml`'s profile
sections naturally misses `main`'s cache, which is the honest result.

**`jdx/mise-action`**
- Pinned to `e6a8b397…`, with `cache: true` and a per-job
  `cache_key_prefix` (for example `mise-test-unit-${{ matrix.os }}-v1`,
  `mise-cli-v1`). Jobs without one use the default `mise-v1`.
- Checked against the pinned commit's `action.yml` (lines 46-57), it has
  `cache_save` (default `true`, "if false, action will not write to
  cache"), `cache_key_prefix` and a full `cache_key` override. The
  restore-only form is therefore `cache_save: false`.
- The same `action.yml` has an experimental `wings` input (OIDC-backed
  third-party cache, default `false`). The guard's `id-token: write` ban
  already stops it working.

**`actions/cache`**
- One use, in test-integration (`main.yml:174-178`, v6.1.0 at
  `55cc8345…`):
  - path `cli/target/design-automation-cache`
  - key `design-automation-trees-${{ runner.os }}-${{ runner.arch }}-${{
    hashFiles('pins.toml') }}`
- It has no restore keys and saves by default. The restore-only form is
  `actions/cache/restore` at the same SHA, which also keeps the pinning
  test happy.
- `test_workflows.py:782` pins this step for `main.yml`.

**Cargo cache guard (PP-1039)**
- The guard runs inside every `run_cargo` call
  (`tasks/shared/cargo.py:80-82, 134-157`).
- It reads `ACCELERATOR_RUST_CACHE_HIT`, `ACCELERATOR_RUST_CACHE_KEY`,
  `GITHUB_JOB`, `RUNNER_OS`, `RUNNER_ARCH` and `GITHUB_REF`
  (`CacheState.from_environment`, 104-150).
- Off `main` it only warns. It deletes only on `main` with `GH_TOKEN` set,
  and `GH_TOKEN` is the main-only expression. So in an experiment job it
  is harmless without `actions: write`.
- A job id outside `RUST_CACHE_JOBS` makes it warn "incomplete state" and
  go idle. This is a second reason to keep `main.yml`'s job ids.
- Jobs that run the guard must end with the `if: always()` "Raise the
  job's annotations" step (`rust_cache_rules.py:357-373`).

**Branch scoping and storage**
- GitHub lets a branch run restore entries from the default branch and
  scopes the branch run's own saves to its ref. A restore-only experiment
  therefore reads `main`'s entries without touching them.
- PP-1014's research found 270.7 GB in use against a 250 GB limit, with
  `main` holding 57 GB. Any experiment save adds eviction pressure.

**Prefix tension.** rust-cache restores only within its own `prefix-key`
(default `v0-rust`). An experiment that opts in to saving under an
experiment prefix, for example `prefix-key: ci-experiment-rust`, will
therefore restore from the experiment prefix, not from `main`'s entries.
It cannot both restore `main`'s keys and save under a different prefix in
one rust-cache step. mise-action's `cache_key_prefix` and `actions/cache`'s
`key` behave the same way. This shapes how opt-in saving is defined: see
Open Questions.

### 4. Release secrets and the `publish` environment

**Environments**
- `publish`: `prerelease` (`main.yml:946`) and `release` (1131).
- `release`, an approval gate: `approve-release` (1108).
- `github-pages`: `deploy-docs` (1349).

**Secrets.** No workflow uses `secrets: inherit`.
- `ACCELERATOR_RELEASER_SECRET` is the `private-key` of
  `actions/create-github-app-token`, at lines 974 and 1070 in
  `prerelease` and 1150, 1248 and 1285 in `release`. Each use is paired
  with `vars.ACCELERATOR_RELEASER_CLIENT_ID`.
- `ACCELERATOR_RELEASE_SECRET_KEY` appears only in the env of the Sign
  steps (1049, 1228, 1265).

**Release-indicating permissions**
- `prerelease` and `release`: `id-token`, `contents`, `attestations` and
  `actions: write` (962-966, 1138-1142).
- `deploy-docs`: `pages: write, id-token: write` (1346-1348).

**Signing, tagging and publishing**
- These happen through `mise run prerelease:sign|finalise` and `mise run
  release:sign|finalise`, not inline shell.
- `tasks/release.py:172-180` (`_publish`) runs, in order:
  1. `git tag -a` (`tasks/git.py:85`)
  2. `git push --atomic … HEAD tag` (`tasks/git.py:73-75`)
  3. `gh release create`, `gh release upload` and `gh release edit` (`tasks/github.py:76, 107, 418, 461`)
- Attestation uses `actions/attest-build-provenance` (1054, 1233, 1270).

**What this means for the guard**
- The guard cannot detect releases by grepping step text for `gh release`
  or `git tag`, because those live behind `mise run` task names. Its
  "copies a `main.yml` job that deploys to `publish` or needs one" rule,
  plus the permission and environment bans, are what catch the real
  release jobs.
- A transitive-`needs` closure from the `publish` jobs covers
  `approve-release`, `release`, `build-docs` and `deploy-docs`. The
  `_push_only_jobs` fixpoint is the model.
- The text indicators (`gh release`, `git tag`, `git push`) still catch an
  agent's hand-written step.
- Forbidding `mise run prerelease:*` and `mise run release:*` in run text
  would be a cheap extra indicator.

### 5. Registering invoke tasks and testing them

**Registration**
- `tasks/__init__.py` builds the collection by hand:
  - `ns.add_collection(Collection.from_module(<module>))` (62-76; for
    example `host` at 68)
  - or a hand-built `Collection` (78-120)
- Nothing auto-discovers modules. A new module, for example `tasks/ci.py`
  or `tasks/experiment.py`, needs an import line and a registration line.
- `mise.toml` declares each task with `description`, `depends =
  ["deps:install:python"]` and `run = "invoke <module>.<task>"`. For
  example, `host:cpu-counts` is at `mise.toml:887-890`.
- Options with values need a `usage = '''flag ...'''` block and the
  `${usage_x+--x="$usage_x"}` forwarding form (`tasks/README.md:84-113`).

**Keeping networked tasks out of the local CI mirror**
- `tests/unit/tasks/test_mise.py` keeps networked tasks out of `check` and
  `default` through transitive-closure guards: measure at 248-301, eval at
  304-332, pin guard at 335-359.
- The push, quota and gate-check commands call GitHub, so each needs the
  same exclusion test.
- `tasks/README.md` documents the precedent:
  - "The measure namespace" (676-704)
  - "The runtime pin guard" (1053-1081): dry by default, writes only with
    an explicit flag

**Structure conventions**
- A thin `@task` wraps a testable `*_with(...)` function that takes its
  ports (`tasks/vendor/commands.py:124-163`).
- User-facing failures raise `invoke.Exit(msg, code=1)`.
- Composition roots take `environ: Mapping[str, str]`, through factories
  such as `from_environment` and `for_ci`. Only `cargo.py:82` passes
  `os.environ`.
- Value objects are frozen stdlib dataclasses, with no pydantic outside
  build measurement. `StrEnum` models closed sets and `typing.Protocol`
  models ports.
- pyrefly runs in strict mode over `tasks/**` only, requiring `@override`;
  ruff selects `ALL` with line length 80.

**Running in CI before mise**
- `tasks/shared/cache_pins.py:196-213` is a module CLI (argparse,
  `main(argv)`) that CI runs as `uv run --frozen --only-group build
  python -m tasks.shared.cache_pins`.
- The gate job can follow this precedent: no mise install and no
  `actions: write`. Because PyYAML is in the `build` group, the guard can
  load the workflow there too.

**Tests**
- Unit tests live in `tests/unit/tasks/` (lane `test:unit:tasks`,
  `mise.toml:306-312`, which takes `--filter`) or in
  `tests/unit/tasks/shared/`.
- `tests/unit/tasks/conftest.py:35-51` is the autouse fixture
  `outside_a_ci_cache_job`. It clears the CI cache environment and
  `GH_TOKEN`, and points `RUNNER_TEMP` and `GITHUB_STEP_SUMMARY` at
  `tmp_path`. New CI-environment readers should extend it.

**Test doubles for GitHub**
- `tests/unit/tasks/stub_gh.py` (`StubGh`, fixture `stub_gh`):
  - writes an executable `gh` script first on `PATH`
  - records every call in `calls.jsonl`
  - answers from `answers.json`, keyed on the first two argv words
- So all `gh api …` calls share one answer key, `"api <path>"`. A faked
  Actions API that serves several endpoints (runs, jobs per run) will need
  `StubGh` to key on more of the argv, or a Protocol-level fake instead.
- `FakeEntries` (`tests/unit/tasks/shared/test_cargo_cache_guard.py:109-139`)
  is the Protocol-level precedent.
- `tests/unit/tasks/shared/doubles.py` has `FakeClock` (12) for the
  rolling hour, the UTC day and the 30-minute off-peak window.

### 6. Reusable code for each part of the harness

**Workflow generator**
- Nothing in `tasks/` parses or emits workflow YAML today.
  `tasks/shared/skill_pages.py` is the only production PyYAML user
  (`safe_load` at 73, `safe_dump` at 149 and 198).
- Gotchas when writing with PyYAML:
  - `on:` loads as `True`, and `safe_dump` would write it back as
    `true:`, which GitHub does not read as a trigger. The generator must
    write the key as the string `on`.
  - Comments and `>-` folding are lost, which is harmless in generated
    output.
  - `sort_keys=False` keeps the job and step order.
- Each job is self-contained, so a job can be extracted by copying it and
  then making these changes:
  - drop `needs:` on other `main.yml` jobs
  - restrict the `os` matrix and add a repetition axis
  - set `max-parallel` and `timeout-minutes`
  - set `name:` to `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`,
    computing the OS label from the matrix
  - replace `permissions` with `contents: read`
  - add `needs: <gate job>`
  - insert the CPU-count step
  - rewrite the three cache actions to their restore-only forms
- test-e2e's `runs-on` expression and the `include:` matrix in
  `smoke-runtime` show matrices are not uniform across jobs. The generator
  should handle `include:` or refuse jobs it cannot rewrite.
- The jobs a generator can safely offer are the 13 `CI passed` inputs.
  The push-only release chain is excluded by the guard anyway.

**Guard**
- Move or adapt the rule-engine shape and helpers into `tasks/shared/`:
  - `_environment_name`, `_needs`, `_all_steps`, `_step_action` and the
    `_push_only_jobs` fixpoint
  - from `workflow_model.py`: `index_of_step_using` and `variables_set_by`
- `rust_cache_rules.py` stays as the test-side precedent.
- The secret allow-list rule can scan the JSON-dumped workflow for
  `secrets.<NAME>` and `secrets: inherit`, generalising
  `_reads_a_release_secret`, and allow only `GITHUB_TOKEN`.
- Experiment workflows are identified by their triggers, from `wf[True]`
  pushes to `ci-experiment/**`, whatever the file name. This needs a scan
  of all `.github/workflows/*.yml` in the arm's tree.

**Budget gate and API counting**
- No existing code. Nothing calls `gh run list`, `/actions/runs`, the
  jobs endpoints or `/rate_limit`, and nothing reads `X-RateLimit-*`
  headers.
- The `GhRunner` Protocol in `github_actions_cache.py:23-24` (and
  `pin_guard/github_issues.py:32-33`) is the seam:
  - a counting runner that wraps `run_gh` can record each request in the
    shared rolling-hour record the updated work item now specifies
  - the in-run gate uses the run's `GITHUB_TOKEN` with `actions: read`
- `gh api --paginate` makes several requests per call, so the counter
  must count pages, for example through `--include` or by paging
  explicitly, not calls.

**Quota command**
- `GhActionsCache` (`tasks/shared/github_actions_cache.py:51-98`) lists
  one page of up to 1,000 entries with `--ref refs/heads/main --key
  <prefix> --json id,key,ref`, and deletes by id. It tolerates entries
  that are already gone.
- `CacheEntry` (`tasks/shared/cache_entries.py:9-16`) is `id, key, ref`.
  The quota needs `sizeInBytes` and `lastAccessedAt` (both available from
  `gh cache list --json`), and a listing not filtered to `main`.
- Opt-in experiment saves are scoped to `ci-experiment/...` refs. The
  quota command must therefore list by key prefix across all refs
  (`--key <prefix>`, no `--ref`), sort with `--sort last_accessed_at`,
  and page past 1,000.
- `CacheEntries` (`cache_entries.py:19-24`) is the port to extend or
  mirror.

**Locks and the shared record**
- `tasks/shared/locking.py` (`held_exclusive_flock`) gives the atomic
  update the API-request record needs.
- Repo-local state goes under `.accelerator/tmp/` (`BUILD_LOCKS_DIR`,
  `tasks/shared/paths.py`). That is per workspace, though.
- A record shared by every jj workspace on the machine needs a location
  outside the workspace. Each workspace's `.jj/repo` file points at the
  common `../../../.jj/repo`, which could anchor it. No precedent exists.

**Job naming and CPU count**
- `host:cpu-counts` (`tasks/host.py:15-30`) prints psutil physical and
  logical counts, `os.process_cpu_count()` and Node's
  `availableParallelism()`.
- It needs `mise` installed, so jobs under test get it after
  mise-action. PP-1020 consumes this output.

### 7. The ledger under `meta/measurements/`

**What is there today**
- `meta/measurements/` holds mostly JSON:
  - PP-960 build records named `build_<UTC>_<host>_<cache>_<settings>.json`
    (`MEASUREMENTS_RELATIVE` in `tasks/shared/paths.py:8`)
  - `YYYY-MM-DD-PP-NNN-<slug>.{json,txt}` files
- It holds one Markdown file, `2026-12-18-PP-1039-baseline-arm.md`, which
  has **no frontmatter**: an H1, a preamble, then tables, `<details>`
  blocks and a "Decision-rule verdict (pull request #306)" section at line
  886. It is the closest precedent for an experiment record.
- `tasks/shared/build_measurement/provenance.py:15-30` ignores commits
  that touch only `meta/measurements/` when it picks a build record's
  measured commit. Ledger edits therefore never shift a measurement's
  provenance.

**Not a configured document type**
- `cli/config/src/catalogue.rs` (`PATH_KEYS` 39-76, `DOC_TYPES` 78-93)
  and `cli/corpus/src/doc_type.rs` (`DocTypeKey`, 15 variants) map no type
  to `meta/measurements` or `meta/inventories`.
- So `accelerator corpus frontmatter validate`, with no arguments or with
  `--dir`, skips the folder (`cli/corpus-cli/src/frontmatter.rs:25-41,
  75-115`). The corpus index and the visualiser indexer
  (`cli/visualiser/server/src/indexer.rs:316-345`) never see it.
- No CI job validates `meta/` frontmatter.
- One consequence: a typed link such as `relates_to` cannot point at a
  ledger there, because it would be a dangling reference.

**Templates**
- Templates exist only for the 20 schema types (`templates/*.md`; schema
  in `cli/corpus/src/frontmatter_validation/schema.rs:37`).
- `cli/visualiser/server/tests/compose_contract.rs:87-111` requires
  `templates/*.md` to equal the composed template keys exactly, so adding
  a ledger template there fails that test.
- The work item already puts the four entry templates at the top of the
  ledger document itself, which fits.
- Making the ledger a real type would be a large change: a new
  `DocTypeKey` variant, a config path key, a `SCHEMA` row, a template, and
  updates to the tests that pin 15 variants. Nothing requires it.

**Format precedents**
- `meta/inventories/PP-741-divergences.md` and
  `PP-741-fixture-reconciliation.md` are "ledgers" with frontmatter
  `type: inventory`, which is not a schema type and so is never
  validated.
- The PP-1039 measurement file has no frontmatter at all.

**Proposed path.** Something like
`meta/measurements/PP-1014-experiment-ledger.md`, with no date prefix
because it is a living document. Its run IDs, decisions and post-merge
comparisons sit beside the PP-1039 arm records, which the work item names
as its model.

## Code References

**Workflows**
- `.github/workflows/main.yml:3-17`: triggers and workflow concurrency.
- `.github/workflows/main.yml:44-62`: mise-action with
  `cache_key_prefix`, and the `cache-pins` key step.
- `.github/workflows/main.yml:73-79, 89-103`: hand-over to the cargo
  guard, the CPU-count report and the annotations step.
- `.github/workflows/main.yml:174-178`: the `actions/cache`
  design-automation trees.
- `.github/workflows/main.yml:786-809`: the `ci-passed` gate.
- `.github/workflows/main.yml:924-1083, 1084-1113, 1114-1303, 1304-1359`:
  prerelease, approve-release, release and the docs jobs.

**Tests**
- `tests/unit/tasks/test_workflows.py:43-168, 717-744, 826-836`: helpers,
  the all-workflow tests and the push-only fixpoint.
- `tests/unit/tasks/rust_cache_rules.py:79-204, 310-373, 358-579`: rule
  engine, rules and breakage fixtures.
- `tests/unit/tasks/workflow_model.py`: workflow step helpers.
- `tests/unit/tasks/stub_gh.py` and `tests/unit/tasks/conftest.py:35-71`:
  gh stub and CI-environment isolation.
- `tests/unit/tasks/test_mise.py:248-359`: networked-task exclusion
  guards.

**Production code**
- `tasks/shared/cache_pins.py:121-213`: manifest hash, job pins and the
  module CLI.
- `tasks/shared/cargo_cache_guard.py:37-150, 345-389`: cache prefix,
  state from the environment and composition root.
- `tasks/shared/github_actions_cache.py:23-98` and
  `tasks/shared/cache_entries.py`: gh cache adapter and domain types.
- `tasks/shared/vendor/pin_guard/github_issues.py:32-130`: the
  `gh api --paginate` adapter.
- `tasks/shared/locking.py`: flock helpers.
- `tasks/shared/paths.py:8`: `MEASUREMENTS_RELATIVE`.
- `tasks/host.py:15-30` and `mise.toml:887-890`: `host:cpu-counts`.
- `tasks/__init__.py:29-120`: collection registration.

**Release code**
- `tasks/release.py:172-208` and `tasks/git.py:73-85`: publish, tag, push
  and sign.

**Configuration and corpus**
- `pyproject.toml:25, 49-50`: PyYAML in the build group and the stubs in
  dev.
- `cli/corpus-cli/src/frontmatter.rs:25-115`: frontmatter validation
  scope.
- `cli/visualiser/server/tests/compose_contract.rs:87-111`: the template
  set contract.

## Architecture Insights

- **Rule engines with per-rule breakages** are the house style for
  workflow invariants. The guard should follow it, with the engine
  promoted to `tasks/` so the gate job can run it.
- **Ports and adapters around `gh`.** A `GhRunner` Protocol is injected
  into adapters and faked by `StubGh` or a Protocol fake. Reads go through
  `environ: Mapping`, not `os.environ`. The budget gate, quota command and
  request counter fit this directly.
- **Main-only token expressions** already keep job tokens away from
  non-`main` runs. Experiments inherit that, and the guard's
  `GITHUB_TOKEN` allowance must accept the conditional form.
- **Cache identity is the job id.** The cache-pins CLI, the rust-cache
  key and the cargo guard all key on `GITHUB_JOB`. The generator
  preserves job ids and varies only `name:`.
- **`default` mirrors CI (ADR-0050)**, but networked operator commands
  (measure, pin guard) are kept out of `check` and `default` by tests.
  The harness's push and quota commands belong in that class; only the
  offline guard and generator tests join `mise run`.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`,
  sections 4, 6 and 7:
  - the caching analysis (270.7 GB against a 250 GB limit; rust-cache
    never re-saves an exact hit; it does not hash `cli/Cargo.toml`, which
    PP-1039 fixed)
  - the comparison of ways to run a targeted pipeline, recommending a
    branch-only `ci-experiment/**` workflow and PP-956's paired arms
  - the agent constraints (no `workflow` scope on the `gh` token, so
    pushes go over SSH; release secrets then repository-level, since moved
    by PR #301)
- `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`:
  the decision rule, cache plan, budget, pause rule and ledger contents
  that bind PP-1015.
- `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`,
  its research, validation and PRs #306, #309, #310 and #312: the origin
  of `cache_pins.py`, the cargo cache guard, `rust_cache_rules.py` and
  `meta/measurements/2026-12-18-PP-1039-baseline-arm.md`.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`:
  the local measurement harness and its noise rule.
- `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`:
  the paired-comparison method.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md`: `default`
  mirrors CI.
- ADR-0028, ADR-0033, ADR-0040, ADR-0065 and ADR-0067: the frontmatter
  schema, which does not cover `meta/measurements/`.
- `meta/reviews/work/PP-1015-build-the-ci-experiment-harness-and-ledger-review-1.md`:
  the review of this work item.
- There is no plan or research yet for PP-1020 (CI timing tool), and no
  `meta/prs/301-description.md`. PR #301 is known only from other
  documents.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`

## Open Questions

- **How opt-in saving restores from `main`.** rust-cache,
  `cache_key_prefix` and `actions/cache` keys each restore only within
  their own prefix. An experiment that saves under the experiments'
  prefix therefore cannot also restore `main`'s entries with the same
  step. Options:
  - split restore and save: restore with `main`'s key, then save through
    a separate save step under the experiment prefix (possible for
    `actions/cache`, but not offered by rust-cache or mise-action)
  - accept that a saving experiment restores only from its own prefix
    (cold on the first run)

  Planning decides; it does not change the restore-only default.
- **Where the shared API-request record lives.** It must be shared by
  every jj workspace on the machine. The candidates are the common
  `.jj/repo` directory or a user-level state directory. No precedent
  exists.
- **Request counting through `gh api --paginate`.** Each page is a
  request. The counting runner must observe pages, not calls.
- **`StubGh` keys answers on two argv words.** Faking several Actions
  endpoints needs either a richer stub key or Protocol-level fakes.
- **The in-run gate job's runtime.** It could run via `uv run
  --only-group build python -m …`, following the `cache_pins` precedent
  with no mise install, or via mise-action and `mise run`. The first is
  faster and needs no cache.
- **Which `main.yml` jobs the generator supports.** It should cover the
  13 `CI passed` inputs. Jobs with `include:` matrices or artifact
  dependencies (`smoke-runtime`) are out of scope or refused.
