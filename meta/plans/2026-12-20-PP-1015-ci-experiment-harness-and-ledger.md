---
type: "plan"
id: "2026-12-20-PP-1015-ci-experiment-harness-and-ledger"
title: "CI Experiment Harness and Ledger Implementation Plan"
date: "2026-12-20T17:34:29+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1015"
parent: "work-item:PP-1015"
derived_from: ["codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
revision: "5329463c51ca8e9c3a87878b85ba66f77ecddd7e"
repository: "accelerator"
last_updated: "2026-12-20T17:34:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# CI Experiment Harness and Ledger Implementation Plan

## Overview

Build the branch-only CI experiment harness PP-1014's improvement loops run
on: a generator that produces an experiment workflow from an arm's own
`main.yml`, the experiment guard, the in-run budget gate, the push command
that pushes paired arms to `ci-experiment/<slug>/<arm>/<attempt>` branches
within the agent budget and the API-request limit, the quota command that
holds experiment caches within 20 GB, and the experiment ledger under
`meta/measurements/`.

The work item's Requirements, Acceptance Criteria and Drafting Notes are the
specification. This plan does not reopen them. It decides only what they
leave to planning, listed in "Decisions this plan makes", and orders the work
so that the restore-only ubuntu path PP-1043 needs lands first.

## Current State Analysis

- `.github/workflows/main.yml` is the only pipeline workflow. It triggers on
  pushes to `main` and on pull requests (`main.yml:3-11`), so a push to
  `ci-experiment/**` starts nothing today. It uses no anchors, reusable
  workflows or composite actions; jobs are linked only by `needs:` and
  artifacts.
- The jobs with no `needs:` and no artifact hand-off are the twelve
  `ci-passed` inputs (`main.yml:791-803`) plus `check-measure-harness`
  (`main.yml:710`). `ci-passed` needs all of them, `assemble-runtime`
  uploads artifacts (`:853-871`), `smoke-runtime` needs it and uses an
  `include:` matrix (`:888-893`). `prerelease` and `release` deploy to
  `publish` (`:946`, `:1131`); `approve-release`, `build-docs` and
  `deploy-docs` need them transitively.
- Only `test-visual-regression` (20) and `check-measure-harness` (10) set
  `timeout-minutes`.
- Every rust-cache job holds `contents: read, actions: write`;
  `check-build-system`, `check-supply-chain`, `check-visualiser-frontend`,
  `check-docs` and `check-measure-harness` declare no permissions and so take
  the repository default.
- Cache steps: `Swatinem/rust-cache` with `id: rust-cache` and
  `key: ${{ steps.cache-pins.outputs.key }}` (e.g. `main.yml:64-71`);
  `jdx/mise-action` with `cache: true` and sometimes a `cache_key_prefix`
  built from `${{ matrix.os }}` (`:44-55`); one `actions/cache` in
  `test-integration` (`:174-178`). Their restore-only forms are
  `save-if: false`, `cache_save: false` and `actions/cache/restore` at the
  same SHA.
- rust-cache keys and the cargo cache guard both key on `GITHUB_JOB`
  (`tasks/shared/cache_pins.py:180-207`,
  `tasks/shared/cargo_cache_guard.py:64-150`), so an experiment job must keep
  its `main.yml` job id.
- "Report the runner's CPU counts" (`mise run host:cpu-counts`) appears only
  in `test-unit` (`:89-90`) and `test-integration` (`:186-187`).
- Workflow invariants are unit tests reading the real YAML
  (`tests/unit/tasks/test_workflows.py`); the rule-engine precedent is
  `tests/unit/tasks/rust_cache_rules.py` (`Rule` StrEnum, `Finding`,
  `*_findings`, per-rule breakages). Nothing under `tasks/` parses or emits
  workflow YAML; PyYAML 6.0.3 is in the `build` group with stubs in `dev`.
- The only GitHub adapters are `tasks/shared/github_actions_cache.py`
  (`GhRunner` Protocol, `run_gh`) and the pin guard's. Nothing counts runs,
  jobs or API requests. `tests/unit/tasks/stub_gh.py` keys answers on the
  first two argv words, so `gh api <path-with-query>` calls get distinct
  answers.
- `tasks/shared/locking.py:128` gives `held_exclusive_flock`.
  `tests/unit/tasks/shared/build_measurement/repositories.py` builds hermetic
  real jj repositories in tests. jj is pinned at 0.43.0 (`mise.toml:17`),
  which supports `jj git push --named <bookmark>=<revision>`.
- `tests/unit/tasks/test_mise.py:248-359` keeps networked tasks out of the
  `check` and `default` closures.
- `meta/measurements/` is not a configured document type: no validator,
  index or visualiser reads it.

## Desired End State

- `mise run ci-experiment:push --slug <slug> --base <main commit>
  --candidate <revision> --job <job id> --os <os>` pre-checks the guard and
  every budget rule against the live Actions state, counts its own GitHub API
  requests in a record shared by every workspace on the machine, and pushes
  one attempt branch per arm whose commit holds the arm's tree plus
  `.github/workflows/ci-experiment.yml`. Each attempt's run holds one gate
  job and the job under test repeated over an `os × rep` matrix.
- Every run's first job, `experiment-gate`, runs the guard and the budget gate
  from the attempt's own tree, and every job under test needs it.
- `mise run ci-experiment:runs --slug <slug>` lists each attempt's run ID;
  `mise run ci-experiment:quota` trims the experiments' cache prefix to
  20 × 10^9 bytes; `mise run ci-experiment:generate` prints an attempt's
  workflow offline.
- `meta/measurements/PP-1014-experiment-ledger.md` holds the four entry
  templates and, after the live phase, the A/A iteration as its first entry.
- `mise run` exits 0, with the guard, generator, gate, request record, push,
  quota and ledger tests in `test:unit:tasks`, and no networked
  `ci-experiment:*` task in the `check` or `default` closure.

### Key Discoveries

- Cache identity is the job id (`cache_pins.py`, rust-cache's key, the cargo
  guard), so the generator keeps `main.yml`'s job id and puts the
  `<slug> / <arm> / <os> / rep <n>` label in `name:`, built from matrix
  values.
- YAML 1.1 reads `on:` as `True` (`test_workflows.py:622`); `safe_dump`
  would write `true:`. The workflow model reads either key and writes the
  string `on`.
- rust-cache, mise-action and `actions/cache` each restore only within their
  own key prefix, so one step cannot restore `main`'s entries and save under
  the experiments' prefix.
- Release actions in `main.yml` live behind `mise run (pre)release:*`, not
  inline `gh release`/`git tag`; the publish-chain rule and the permission
  and environment bans are what catch the real release jobs.
- `gh api --paginate` makes one call but several requests; the request count
  must see pages, so harness adapters page explicitly.

## What We're NOT Doing

- Computing timings or applying the decision rule (PP-1020).
- Changing `main.yml`, its cache keys or its save behaviour (PP-1017,
  PP-1039), or adding the CPU-count step to every `main.yml` job (PP-1020).
- Moving the existing test-side workflow helpers in `test_workflows.py` and
  `rust_cache_rules.py` into `tasks/`; they stay as they are.
- Supporting `ci-passed`, `assemble-runtime` or `smoke-runtime` as jobs under
  test (see Decisions).
- Deleting old `ci-experiment/**` branches or their runs.
- Constraining direct use of the user's `gh` login or SSH key outside the
  harness, provisioning a dedicated token, or counting other tooling's API
  requests.
- Documenting the improvement loop for agents or verifying unsupervised
  loops (PP-1038, PP-1025, PP-1032, PP-1036).
- Making the ledger a configured document type with frontmatter validation.

## Decisions This Plan Makes

1. **Package layout.** Production code lives in a new package
   `tasks/ci_experiment/`, because the guard and gate run inside the gate job
   and so cannot live in `tests/`. Invoke tasks live in
   `tasks/ci_experiment/commands.py` (the `tasks/vendor/commands.py`
   precedent) and register as the `ci-experiment` collection.
2. **Which jobs the generator supports.** Exactly the jobs that have no
   `needs:`, upload or download no artifacts, and have at most an `os` matrix
   axis with no `include`/`exclude`: the twelve `ci-passed` inputs plus
   `check-measure-harness` (13 jobs). A job in the publishing chain (deploys
   to `publish` or needs, transitively, one that does) is refused with a
   `PublishingJobRefusedError` naming the job and the publishing job it
   reaches. Any other job (`ci-passed`, `assemble-runtime`, `smoke-runtime`)
   is refused with an `UnsupportedJobError` naming the job and the structural
   reason. Reasoning: these three cannot be repeated independently — reps
   would collide on artifact names or need upstream jobs — and the work item
   already scopes the in-suite guard check to "every job it can test". A test
   pins the supported set, so a new `main.yml` job must be classified
   deliberately.
3. **One job under test per experiment.** The fixed name
   `<slug> / <arm> / <os> / rep <n>` must be unique within an experiment;
   two jobs under test on the same OS and rep would collide, and PP-1020
   groups by arm and stratum, which would mix two jobs' timings. An
   experiment therefore names one job and one or more OSes; a hypothesis
   touching several jobs runs one experiment per job (slug
   `<hypothesis>-<job>`).
4. **Opt-in saving.** A saving experiment rewrites every cache step's key
   prefix to `ci-experiment-<slug>-<arm>-` followed by the original prefix
   (rust-cache `prefix-key: ci-experiment-<slug>-<arm>-v0-rust`, mise-action
   `cache_key_prefix: ci-experiment-<slug>-<arm>-<original or mise-v1>`,
   `actions/cache` `key: ci-experiment-<slug>-<arm>-<original key>`), so it
   restores and saves only within its own prefix and starts cold. Reasoning:
   none of rust-cache or mise-action can split restore from save, and a
   saving hypothesis is about save behaviour within its own arm, which a
   per-arm prefix isolates without touching `main`. The restore-only default
   is unchanged.
5. **The experiments' cache prefix** is `ci-experiment-`; the guard's cache
   rule requires every saving step's literal key prefix to start with it.
6. **The gate job's runtime.** `experiment-gate` runs on `ubuntu-latest`
   with `permissions: {contents: read, actions: read}` and
   `timeout-minutes: 10`. It checks out the attempt (`persist-credentials:
   false`), installs only uv and Python through the job under test's pinned
   `jdx/mise-action` with `install_args: uv python` and `cache: false`, and
   runs `uv run --frozen --only-group build python -m
   tasks.ci_experiment.gate`, following `cache_pins`'s module-CLI precedent.
   `GH_TOKEN` is `${{ secrets.GITHUB_TOKEN }}`. The checkout and mise-action
   `uses:` values are copied from the job under test, so the gate adds no new
   action pin. If the pinned mise-action lacks `install_args`, the
   implementation falls back to `install: false` plus a `mise install uv
   python` step.
7. **The gate runs the arm's own copy of the harness.** The gate module is
   read from the attempt's tree, so the base commit must contain
   `tasks/ci_experiment/gate.py` (the push command refuses otherwise, naming
   it), and the push command refuses a candidate whose changes touch
   `tasks/ci_experiment/`, so a candidate cannot weaken its own gate. Live
   runs therefore start from a `main` commit that includes this work.
8. **Experiment workflow identity.** A workflow is an experiment workflow
   when it triggers on push and either one of its branch patterns starts with
   `ci-experiment/` or its push filter admits the branch being guarded (no
   filter, or a glob that matches it). So a candidate that widens `main.yml`'s
   push trigger is itself guarded and fails (it lacks the gate), which is how
   "no experiment branch starts the main pipeline" is enforced for candidates.
9. **Permissions.** The generator writes workflow-level `permissions: {}`
   and job-level `contents: read` on every job under test. The guard's
   `actions: write` rule also fails a job left at the repository default (no
   job-level and no workflow-level `permissions`), because the default may
   grant `actions: write`.
10. **Timeouts.** Each job under test keeps its `main.yml` `timeout-minutes`
    if set, else takes the push command's `--timeout-minutes`, default 60.
    Planned macOS job-hours sum these.
11. **Actions state the gate reads.** Runs created since the start of the
    previous UTC day, plus the `queued` and `in_progress` listings (to catch
    older active runs), all paged explicitly at 100 per page; jobs for every
    active real run and for every experiment run in that window; and, for
    every other in-flight experiment run, its workflow file at its head SHA
    through the contents API, from which its `max-parallel`s and timeouts are
    read with the same `ExperimentRunPlan` the gate uses for itself.
    A run is an experiment run when its `head_branch` starts with
    `ci-experiment/`; every other run is real.
12. **Status mapping.** A run is in flight when its status is `requested`,
    `pending`, `queued`, `waiting` or `in_progress`; "in progress" for the
    three-real-runs pause is `in_progress` only. A job is queued when its
    status is `requested`, `pending` or `queued`; `waiting` (environment
    approval) holds no runner request and does not count. A job's OS comes
    from its runner labels (`macos*` or `ubuntu*`). Other experiment runs'
    unfinished macOS jobs count at their timeout; finished ones at
    `completed_at - started_at`; each counts to the UTC day it started, or
    today if not started.
13. **The shared API-request record** lives at
    `${XDG_STATE_HOME:-~/.local/state}/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`,
    keyed by the GitHub repository parsed from the `origin` remote. Reasoning:
    every jj workspace of the repository (and any clone) resolves the same
    path without reaching into `.jj/repo`'s internals, and tests redirect it
    through `XDG_STATE_HOME`. It holds request timestamps, pruned to the
    rolling hour, read and rewritten under `held_exclusive_flock` on a
    sibling lock file and replaced atomically.
14. **Counting.** Every harness request goes through `CountedGh`, which
    reserves one request in the record before running `gh` and raises
    `ApiRequestLimitReachedError` when the reservation would take the hour's
    count past 1,000. It refuses argv containing `--paginate`. The push
    command's own requests (the pre-check, and in saving mode the quota) all
    precede the push, so a count reaching exactly 1,000 with them pushes and
    one more refuses before pushing. In paired mode the push command does not
    poll after pushing; `ci-experiment:runs` lists run IDs on demand,
    counted.
15. **Attempt commits** are made in a temporary jj workspace
    (`jj workspace add --revision <arm>` in a scratch directory), which writes
    the workflow, describes the commit, pushes it with `jj git push --named
    <branch>=@` over the user's SSH remote, then forgets the workspace. The
    agent's own working copy is never touched. Arm history (attempt numbers
    and rep ranges) is read from the local `ci-experiment/<slug>/<arm>/*`
    bookmarks and each one's pushed workflow, so a rejected attempt's reps
    are never reused.
16. **Scheduling.** The push command pairs the arms (both attempts pushed in
    one invocation after one pre-check that counts both planned runs) unless
    the job runs on macOS and the macOS limit at push time is 1, in which
    case it alternates single-repetition attempts, baseline first, polling
    each attempt's run until it completes before pushing the next. Default
    `max-parallel` is 2 per arm without macOS and 1 per arm with macOS.
17. **Ledger location and shape.**
    `meta/measurements/PP-1014-experiment-ledger.md`, no frontmatter (the
    folder is unvalidated and a typed link to it would dangle), opening with
    the four entry templates; a unit test pins each template's fields.

## Implementation Approach

Strict red → green → refactor in every phase: each listed test is written
first and seen to fail for the right reason, then the minimum code passes it,
then the code is refactored with the tests green. The domain is modelled
explicitly — `ExperimentBranch`, `Arm`, `ExperimentDesign`,
`RepetitionRange`, `CachePolicy`, `GuardRule`, `ExperimentRunPlan`,
`ActionsState`, `BudgetLimit`, `BudgetBreach`, `ApiRequestRecord`,
`ExperimentCacheEntry` — with ports as `typing.Protocol`s and value objects as
frozen dataclasses, following `tasks/` conventions (pyrefly strict,
`@override`, ruff `ALL`, line width 80). User-facing refusals raise
`invoke.Exit(message, code=1)` naming the rule or limit.

Phases 1–6 make the restore-only ubuntu path complete and can merge as one or
several pull requests; once on `main` (and after the confirming prerelease),
PP-1043 can run. Phases 7–8 add macOS alternation, the quota and opt-in
saving. Phase 9 is the live verification, run only after the user has merged
the earlier phases. Every phase is additive tooling that changes no existing
workflow, so each merges on its own.

---

## Phase 1: Workflow model and experiment guard

### Overview

The guard as production code, proven on fixtures: every rule has a compliant
baseline and breakages that each report exactly one rule.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_guard.py`,
`tests/unit/tasks/ci_experiment/test_workflow.py`,
`tests/unit/tasks/ci_experiment/test_branches.py`,
`tests/unit/tasks/fixtures/ci-experiment/compliant.yml`,
`tests/unit/tasks/fixtures/ci-experiment/pipeline.yml`

- `compliant.yml`: a hand-written experiment workflow (push to
  `ci-experiment/**`, workflow `permissions: {}`, an `experiment-gate` job
  running the gate command, one job under test needing it with each of the
  three cache actions in restore-only form).
- `pipeline.yml`: a small `main.yml` stand-in with a plain job, a job with
  `environment: publish`, one needing it, and one needing that.
- `test_workflow.py`: loading reads `on` whether YAML gave `True` or `"on"`;
  dumping writes the key `on`, keeps job and step order, and round-trips.
- `test_branches.py`: `ExperimentBranch` renders and parses
  `ci-experiment/<slug>/<arm>/<attempt>`, rejects bad slugs, arms other than
  `baseline`/`candidate`, and attempts below 1; GitHub branch-filter globs
  (`*` stops at `/`, `**` does not) admit and refuse branches as GitHub does.
- `test_guard.py`, following `rust_cache_rules.py`'s shape:
  - `compliant.yml` breaks no rule.
  - `GUARD_BREAKAGES`: named mutations of the compliant workflow, each
    asserted to report exactly its rule:
    - release: `contents: write`, `packages: write`, `id-token: write`,
      `attestations: write`, a `gh release create` step, a `git tag -a`
      step, a `git push` step, a `mise run release:sign` step, a copied
      `prerelease` job, a job needing a publishing-chain job id from
      `pipeline.yml`
    - environment: string form and mapping form
    - secret: `secrets.OTHER`, `secrets['X']`, `secrets: inherit`;
      `secrets.GITHUB_TOKEN` alone, and inside the main-only expression,
      passes
    - cache-write permission: `actions: write` on a job, `write-all` on a job,
      `write-all` at workflow level, a job with no permissions at either
      level
    - cache: a saving `Swatinem/rust-cache`, `jdx/mise-action` and
      `actions/cache` each under a key outside `ci-experiment-`, and a saving
      step whose key starts with an expression; each one's restore-only form,
      and each one's saving form under a `ci-experiment-` prefix, passes
    - trigger: `pull_request`, `workflow_dispatch`, `schedule`, push with no
      branch filter, push to `main` as well
    - gate: no `experiment-gate` job; a job under test without `needs:
      experiment-gate`; a job under test needing it with `if: always()`; a
      gate job that does not run the gate command
  - Given a secret or environment added to a fixture copy of `pipeline.yml`
    and a workflow referencing it, the guard fails naming the secret or
    environment rule, with no guard change.
  - `experiment_workflows(directory, branch)` treats a file of any name that
    triggers on `ci-experiment/**` as an experiment workflow, and also one
    whose push trigger admits the branch (no filter), but not `main.yml`'s
    real triggers.

#### 2. Production code

**Files**: `tasks/ci_experiment/__init__.py`, `tasks/ci_experiment/workflow.py`,
`tasks/ci_experiment/branches.py`, `tasks/ci_experiment/publishing.py`,
`tasks/ci_experiment/guard.py`

- `workflow.py`: `Workflow` and `Job`/`Step` views over the loaded mapping
  (`needs`, `environment_name`, `permissions`, `steps`, `action` without its
  ref, `run_text`, `condition`), `Workflow.load(text)`, `Workflow.dump()`
  with a literal-block representer for multi-line strings.
- `branches.py`: `Arm` (StrEnum), `ExperimentBranch`,
  `EXPERIMENT_BRANCH_ROOT = "ci-experiment/"`, `branch_filter_admits`.
- `publishing.py`: `PublishingChain.of(pipeline)` — the jobs deploying to
  `publish` and every job needing one, by fixpoint over `needs`, as
  `_push_only_jobs` does.
- `guard.py`:

```python
class GuardRule(StrEnum):
    RELEASES = "releases, publishes, signs or tags"
    DECLARES_AN_ENVIRONMENT = "declares an environment"
    REFERENCES_A_SECRET = "references a secret other than GITHUB_TOKEN"
    CAN_WRITE_OTHER_CACHES = (
        "grants actions: write or write-all, or leaves the token at the "
        "repository default"
    )
    SAVES_OUTSIDE_THE_PREFIX = (
        "saves a cache under a key outside the experiments' prefix"
    )
    TRIGGERS_BEYOND_EXPERIMENT_PUSHES = (
        "triggers on anything but pushes to ci-experiment/**"
    )
    BYPASSES_THE_GATE = "lacks the gate job or lets a job start without it"


@dataclass(frozen=True)
class GuardFinding:
    rule: GuardRule
    where: str


def guard_findings(
    workflow: Workflow, pipeline: Workflow
) -> list[GuardFinding]: ...


def experiment_workflows(
    directory: Path, branch: ExperimentBranch
) -> list[tuple[Path, Workflow]]: ...
```

  with `EXPERIMENT_CACHE_PREFIX = "ci-experiment-"`,
  `GATE_JOB_ID = "experiment-gate"` and
  `GATE_COMMAND = "python -m tasks.ci_experiment.gate"`.

#### 3. Refactor

Extract shared traversal (`Job.steps`, secret scanning) once the rules are
green; keep each rule a small generator of findings.

### Success Criteria

#### Automated Verification

- [ ] Guard tests pass: `mise run test:unit:tasks --filter "ci_experiment"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] Temporarily dropping one rule's check makes its breakage test fail
      (and only that one), then restore it.
- [ ] `python -c` loading `compliant.yml` through `Workflow.load` and
      dumping it shows a top-level `on:` key.

---

## Phase 2: Restore-only generator, the guard in the test suite, and the guard-only gate

### Overview

Produce an attempt's experiment workflow from an arm's `main.yml`, prove the
output passes the guard for every supported job and restores with `main`'s
keys, and give the gate job a module to run (guard only, for now).

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_generator.py`,
`tests/unit/tasks/ci_experiment/test_gate.py`,
`tests/unit/tasks/ci_experiment/test_commands.py`

- The supported set is exactly the 13 jobs of Decision 2; for every job of
  the real `main.yml` the generator either produces a workflow or refuses,
  and every other job is refused: publishing-chain jobs with
  `PublishingJobRefusedError` naming the job and what it reaches; `ci-passed`,
  `assemble-runtime` and `smoke-runtime` with `UnsupportedJobError` naming
  the reason.
- For every supported job and each of its OSes, the generated workflow
  passes `guard_findings` against the real `main.yml`.
- For every supported job: the job id is unchanged; `runs-on`, `env`, and
  every cache step's key inputs (rust-cache `key`, `workspaces`, absent
  `prefix-key`/`shared-key`; mise-action `cache_key_prefix`/`cache_key`;
  `actions/cache` `path`, `key`, `restore-keys`) equal `main.yml`'s; the
  matrix `os` values are `main.yml`'s own strings; rust-cache carries
  `save-if: false`, mise-action `cache_save: false`, `actions/cache` becomes
  `actions/cache/restore` at the same SHA.
- With no repetitions given, the matrix `rep` axis is `[1, 2, 3, 4, 5]`; a
  `RepetitionRange` starting at 8 gives `[8, ...]`.
- Every job declares `timeout-minutes` (the `main.yml` value if set, else the
  design's); `strategy.fail-fast` is false and `max-parallel` is the design's.
- The job under test is named
  `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}`, the gate
  `<slug> / <arm> / gate / attempt <a>`; the job under test needs
  `experiment-gate`.
- A job lacking the CPU-count step gains one directly after its mise-action
  step; `test-unit`, which has it, still has exactly one.
- Workflow `permissions: {}`; job under test `contents: read`; gate
  `contents: read, actions: read`; triggers are push to `ci-experiment/**`
  only; `run-name` is `<slug> / <arm> / attempt <a>`.
- Asking for an OS the job does not run on raises `UnsupportedOsError`
  naming the job and its OSes.
- A pipeline fixture whose job under test has a changed step yields that
  step in the generated job (the candidate measures its own definition).
- `test_gate.py`: `main(["--workflows", dir])` with `GITHUB_REF_NAME` set to
  an attempt branch exits 0 for a compliant tree and 1 for a violating one,
  printing a `::error::` line naming each rule.
- `test_commands.py`: `generate` prints the workflow for given flags and
  exits 1 naming a refused job.

#### 2. Production code

**Files**: `tasks/ci_experiment/design.py`, `tasks/ci_experiment/generator.py`,
`tasks/ci_experiment/gate.py`, `tasks/ci_experiment/commands.py`,
`tasks/__init__.py`, `mise.toml`

```python
@dataclass(frozen=True)
class ExperimentDesign:
    branch: ExperimentBranch
    job_id: str
    oses: tuple[str, ...]
    repetitions: RepetitionRange
    max_parallel: int
    timeout_minutes: int
    cache_policy: CachePolicy


def experiment_workflow(
    pipeline: Workflow, design: ExperimentDesign
) -> Workflow: ...
```

- `CachePolicy` is a StrEnum with `RESTORE_ONLY` only in this phase.
- `gate.py`: an argparse `main(argv)` and `__main__` guard, reading
  `GITHUB_REF_NAME` through an `environ: Mapping[str, str]` parameter,
  guarding every experiment workflow in `--workflows` (default
  `.github/workflows`) against that directory's `main.yml`.
- `commands.py`: `@task generate(context, slug, arm, attempt, job, os,
  repetitions=5, first_rep=1, max_parallel=2, timeout_minutes=60)` wrapping
  a testable `generate_with(...)`; reads `.github/workflows/main.yml` from
  the working copy.
- Register `Collection.from_module(ci_experiment_commands,
  name="ci-experiment")` in `tasks/__init__.py`; add
  `[tasks."ci-experiment:generate"]` with a `usage` block and
  `${usage_x+--x="$usage_x"}` forwarding.

#### 3. Refactor

Keep the generator a pipeline of named rewrites (`keep_only_job`,
`repeat_over`, `name_by_repetition`, `gate_behind`, `restore_only_caches`,
`report_cpu_counts`, `narrow_permissions`, `bound_by_timeout`).

### Success Criteria

#### Automated Verification

- [ ] Generator, gate and command tests pass:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] `mise run ci-experiment:generate --slug probe --arm baseline
      --attempt 1 --job check-cli --os ubuntu-latest > <scratch>/x.yml`
      then `actionlint <scratch>/x.yml` reports nothing.
- [ ] Asking `generate` for `release` exits 1 naming `release` and
      `publish`.

---

## Phase 3: Experiment ledger

### Overview

The ledger document with its four entry templates.

### Changes Required

#### 1. Test first

**File**: `tests/unit/tasks/test_experiment_ledger.py`

Asserts `meta/measurements/PP-1014-experiment-ledger.md` exists and that its
templates section has one template per kind, each naming its fields:

- Iteration: loop/stage, hypothesis, predicted saving, falsifier, experiment
  slug, base commit, run IDs per arm, decision, measured saving, pull request,
  post-merge comparison, status (complete once the decision and, if merged,
  the post-merge comparison are recorded).
- Gate change: gate, what replaces it, baseline tests its replacements cover.
- Closure below target: stage or loop, target, achieved, shortfall.
- Abandoned child: work item, reason, user decision.

#### 2. Document

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

An H1, a short preamble saying what the ledger records and that PP-1020's
tool supplies comparisons, a "Templates" section with the four templates as
fenced Markdown blocks, then empty "Iterations", "Gate changes", "Closures
below target" and "Abandoned children" sections.

### Success Criteria

#### Automated Verification

- [ ] Ledger test passes: `mise run test:unit:tasks --filter "ledger"`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] Each template's fields match the work item's Requirements list for its
      kind.

---

## Phase 4: Budget gate

### Overview

The budget rules as a pure domain function, the Actions-state adapter, and
the gate module running guard then budget before any job under test.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_budget.py`,
`tests/unit/tasks/ci_experiment/test_run_plan.py`,
`tests/unit/tasks/ci_experiment/test_actions_state.py`,
`tests/unit/tasks/ci_experiment/test_gate.py` (extended)

- `test_run_plan.py`: `ExperimentRunPlan.of(workflow)` reads, for the job
  under test, its OS counts, `max-parallel` and timeout; contribution is
  `min(max_parallel, size)` in all and `min(max_parallel, macOS count)` for
  macOS; planned macOS job-hours equal the sum of planned macOS jobs'
  timeouts; the gate job contributes nothing.
- `test_budget.py`, on simulated `ActionsState`s and a fixed `now`, each limit
  at its boundary (admitted) and just past it (refused, naming only that
  limit):
  - macOS concurrency 1, and 2 when off-peak; off-peak flips at exactly 30
    minutes since the last real run was active
  - 5 concurrent experiment jobs, including a queued sibling run's
    `max-parallel`; two queued ubuntu runs of `max-parallel` 2 admitted
    together, a third of 2 refused
  - 24 runs per UTC day counting rejected runs and the run itself, with runs
    either side of midnight
  - 2 in flight, queued included
  - 4 macOS job-hours: used hours plus a planned job's timeout at exactly 4
    and one minute past; job-hours attributed to the UTC day the job started
    either side of midnight; unfinished sibling macOS jobs at their timeout
  - pauses: a real job queued exactly 3 minutes (admitted) and 3 minutes 1
    second (refused); a real macOS job queued; a real macOS job running; 2
    and 3 real runs in progress
  - a state within every limit admits; `waiting` real runs are ignored
- `test_actions_state.py` with `StubGh` answers keyed on `api <path>`: pages
  until a short page; classifies experiment and real runs by `head_branch`;
  maps labels to OS; fetches jobs and in-flight siblings' workflow files at
  their head SHA; excludes the gate's own run ID from siblings.
- `test_gate.py`: with a stubbed Actions API, a breaching state exits 1 with
  `::error::` naming the limit; a guard breach exits 1 without reading the
  Actions API; a quiet state exits 0.

#### 2. Production code

**Files**: `tasks/ci_experiment/run_plan.py`, `tasks/ci_experiment/budget.py`,
`tasks/ci_experiment/actions_state.py`, `tasks/ci_experiment/gate.py`

```python
class BudgetLimit(StrEnum):
    MACOS_CONCURRENCY = "at most 1 macOS experiment job at a time, 2 off-peak"
    EXPERIMENT_CONCURRENCY = "at most 5 concurrent experiment jobs"
    DAILY_RUNS = "at most 24 experiment runs a day"
    RUNS_IN_FLIGHT = "at most 2 experiment runs in flight"
    DAILY_MACOS_JOB_HOURS = "at most 4 macOS job-hours a day"
    REAL_JOB_QUEUED = "a real run has a job queued for over 3 minutes"
    REAL_MACOS_JOB = "a real run has a macOS job queued or running"
    BUSY_PIPELINE = "3 or more real runs are in progress"


@dataclass(frozen=True)
class BudgetBreach:
    limit: BudgetLimit
    detail: str


class BudgetGate:
    def __init__(self, budget: Budget = Budget()) -> None: ...

    def breaches(
        self,
        state: ActionsState,
        planned: Sequence[ExperimentRunPlan],
        now: datetime,
    ) -> list[BudgetBreach]: ...
```

- `Budget` holds the numbers as named fields with the epic's values.
- `GitHubActions(repository, run: GhRunner)` builds `ActionsState` per
  Decisions 11–12, paging explicitly.
- `gate.py` now reads `GITHUB_REPOSITORY` and `GITHUB_RUN_ID`, runs the
  guard, then evaluates the budget with its own plan as the only planned run
  and the Actions state excluding itself.

#### 3. Refactor

Give each limit its own small method on `BudgetGate`; keep time arithmetic in
a `UtcDay` value.

### Success Criteria

#### Automated Verification

- [ ] Budget, plan, adapter and gate tests pass:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] With the user's `gh` login, running the adapter once from a Python
      shell against the real repository returns a plausible state (real runs
      present, no experiment runs), and the request count matches the pages
      fetched.

---

## Phase 5: Shared API-request record

### Overview

The rolling-hour count of the harness's own requests, shared by every
workspace on the machine.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_api_requests.py`,
`tests/unit/tasks/conftest.py`

- `conftest.py`: an autouse fixture pointing `XDG_STATE_HOME` at a temporary
  directory.
- The record's path is
  `$XDG_STATE_HOME/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`,
  falling back to `~/.local/state`.
- With 999 recorded, one reservation succeeds; with 1,000, it raises
  `ApiRequestLimitReachedError` naming the API-request limit and records
  nothing.
- Requests older than one hour drop out exactly at the hour.
- Two processes, each from its own working directory, reserving 200 times at
  once leave exactly 400 recorded.
- `CountedGh` reserves before running `gh`, not at all when the limit is
  reached, and rejects argv containing `--paginate`.
- `GitHubRepository.from_remote_url` parses SSH and HTTPS GitHub URLs.

#### 2. Production code

**Files**: `tasks/ci_experiment/api_requests.py`,
`tasks/ci_experiment/github_repository.py`

```python
class ApiRequestRecord:
    def __init__(
        self,
        path: Path,
        *,
        limit: int = 1000,
        now: Callable[[], float] = time.time,
    ) -> None: ...

    def reserve(self) -> None: ...

    def count(self) -> int: ...


class CountedGh:
    def __init__(
        self, record: ApiRequestRecord, run: GhRunner = run_gh
    ) -> None: ...

    def __call__(self, argv: list[str]) -> str: ...
```

### Success Criteria

#### Automated Verification

- [ ] Record tests pass:
      `mise run test:unit:tasks --filter "api_requests or github_repository"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] Running a reservation from two jj workspaces of this repository
      updates the same file under `~/.local/state/accelerator/ci-experiment/`.

---

## Phase 6: Push command for paired arms, top-ups and retries

### Overview

The restore-only path end to end: pre-check, attempt commits, pushes, and run
listing. After this phase merges, PP-1043 can run on ubuntu.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_push.py`,
`tests/unit/tasks/ci_experiment/test_vcs.py`,
`tests/unit/tasks/test_mise.py`

- `test_push.py`, with Protocol fakes for the repository (`FakeExperiments`)
  and the Actions API (`FakeActions`), and a real `ApiRequestRecord` in
  `tmp_path`:
  - one job, one OS, 5 repetitions: two attempts pushed, one per arm, each
    workflow holding the gate and 5 repetitions of that job and nothing
    else; both pushed after a single pre-check that counted both planned
    runs; default `max-parallel` 2
  - the candidate's attempt carries the candidate's changed job step; the
    baseline's the original
  - a guard violation in an arm's tree (for example another experiment
    workflow there) exits 1 naming the rule and pushes nothing
  - each breaching state exits 1 naming the limit and pushes nothing
  - with recorded requests plus the pre-check's reaching exactly 1,000 it
    pushes; one more and it exits 1 naming the API-request limit, pushing
    nothing
  - a top-up (`--arm candidate`, 2 repetitions) after attempts covering reps
    1–5 and a rejected attempt covering 6–10 pushes attempt 3 with reps
    11–12 on the same arm tree, and pushes nothing for the baseline
  - refusals naming their cause: base not on `main@origin`; candidate not
    descending from base; candidate touching `tasks/ci_experiment/`; base
    without `tasks/ci_experiment/gate.py`; a publishing-chain job
  - `runs` lists each attempt branch's run ID, counting one request per
    attempt
- `test_vcs.py`, with a hermetic real jj repository and a bare git
  `origin` (the `repositories.py` helpers): `push_attempt` creates a branch
  whose commit's parent is the arm revision and whose tree is the arm's plus
  `.github/workflows/ci-experiment.yml`; the caller's working copy is
  unchanged; the temporary workspace is forgotten; `attempts(slug, arm)`
  returns pushed attempts with their rep ranges; `file_at`, `is_on_main`,
  `descends_from` and `paths_changed` answer correctly.
- `test_mise.py`: `ci-experiment:push`, `ci-experiment:runs` and
  `ci-experiment:quota` (once it exists) are reached by their own tasks and
  absent from the `check` and `default` closures, following the pin-guard
  test.

#### 2. Production code

**Files**: `tasks/ci_experiment/vcs.py`, `tasks/ci_experiment/push.py`,
`tasks/ci_experiment/commands.py`, `mise.toml`, `tasks/README.md`

```python
class ExperimentRepository(Protocol):
    def origin(self) -> GitHubRepository: ...
    def file_at(self, revision: str, path: str) -> str | None: ...
    def workflows_at(self, revision: str) -> dict[str, str]: ...
    def is_on_main(self, revision: str) -> bool: ...
    def descends_from(self, revision: str, ancestor: str) -> bool: ...
    def paths_changed(self, base: str, revision: str) -> list[str]: ...
    def attempts(self, slug: str, arm: Arm) -> list[PushedAttempt]: ...
    def push_attempt(
        self, branch: ExperimentBranch, arm_revision: str, workflow: str
    ) -> None: ...
```

- `JjExperimentRepository` implements it per Decision 15.
- `push.py`: `ExperimentRequest` (slug, base, candidate, job, OSes,
  repetitions, max-parallel, timeout, arms to push) and
  `push_experiment(request, repository, actions, record)`: validate arms,
  design each attempt from the arm's history, generate, guard every
  experiment workflow in each attempt tree, read the Actions state, check the
  budget with every planned run, then push.
- `commands.py`: `push` and `runs` tasks over `push_with(...)` and
  `runs_with(...)`, composing `CountedGh`, `GitHubActions` and
  `JjExperimentRepository` from `os.environ` at the task edge only.
- `mise.toml`: `ci-experiment:push` and `ci-experiment:runs` with `usage`
  blocks.
- `tasks/README.md`: a "The CI experiment harness" section — what each
  command does, that pushes use the user's SSH key and `gh` login, that
  agents drive experiments only through `ci-experiment:push`, the budget,
  the request record's location, and that the networked commands are kept
  out of `check` and `default`.

#### 3. Refactor

Separate arm validation, attempt design and admission into named steps of
`push_experiment`; keep jj argv construction inside `JjExperimentRepository`.

### Success Criteria

#### Automated Verification

- [ ] Push, vcs and mise tests pass:
      `mise run test:unit:tasks --filter "ci_experiment or test_mise"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] `mise run ci-experiment:push --help` documents every flag.
- [ ] A dry check against the real repository: running the push command with
      a base commit that predates this work refuses naming the missing gate
      module, pushes nothing, and its requests appear in the record.

---

## Phase 7: macOS alternation

### Overview

Under the one-macOS-job limit, push single-repetition attempts alternating
the arms, each after the previous one's run has finished.

### Changes Required

#### 1. Tests first

**File**: `tests/unit/tasks/ci_experiment/test_push.py` (extended)

- A macOS experiment of 5 repetitions per arm, outside off-peak, against
  `FakeActions` that reports each run in progress for two polls then
  completed: 10 single-repetition attempts pushed, baseline then candidate
  alternating, reps 1–5 per arm, each pushed only after the previous run
  completed, with a `FakeClock` recording the polling interval.
- Off-peak, the same request pairs the arms with `max-parallel` 1 each.
- With runs that stay in progress, every poll is added to the record; when
  the next poll would pass 1,000 the command exits 1 naming the API-request
  limit, pushes no further attempt, and leaves earlier attempts' branches in
  place.
- A pre-check breach before a later attempt exits 1 naming the limit, with
  earlier attempts left running.

#### 2. Production code

**File**: `tasks/ci_experiment/push.py`

`PairedSchedule` and `AlternatingSchedule` chosen per Decision 16;
`GitHubActions.run_for(branch)` and `run_status(run_id)`; polling through an
injected `Clock` (`tasks/shared/clock.py`) at a 30-second interval.

### Success Criteria

#### Automated Verification

- [ ] Push tests pass: `mise run test:unit:tasks --filter "test_push"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] Reading `AlternatingSchedule`, no two consecutive pushes belong to the
      same arm, and every push follows a completed status read.

---

## Phase 8: Quota command and opt-in saving

### Overview

Trim the experiments' cache prefix to 20 × 10^9 bytes, and let an experiment
opt in to saving under its own prefix.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_cache_quota.py`,
`tests/unit/tasks/ci_experiment/test_generator.py` (extended),
`tests/unit/tasks/ci_experiment/test_push.py` (extended)

- `entries_to_evict`: over 20 GB, the least recently used go first until the
  total is within 20 × 10^9; at exactly 20 × 10^9 nothing; equal last use,
  oldest created first; entries outside `ci-experiment-` are never chosen
  even if listed.
- `GitHubExperimentCaches` with `StubGh`: lists
  `repos/<r>/actions/caches?key=ci-experiment-&per_page=100&page=<n>` until
  a short page, deletes by id through `gh api -X DELETE`, tolerates an entry
  already gone; each page and deletion is one counted request.
- `quota` command: prints what it deleted and the prefix's total after.
- Generator with `CachePolicy.SAVE_UNDER_PREFIX`: every cache step saves
  under `ci-experiment-<slug>-<arm>-…` per Decision 4, and the workflow passes
  the guard; the restore-only default is unchanged.
- Push with `--save-caches` and a faked listing over 20 GB trims before
  pushing; a restore-only push makes no quota request.

#### 2. Production code

**Files**: `tasks/ci_experiment/cache_quota.py`,
`tasks/ci_experiment/generator.py`, `tasks/ci_experiment/push.py`,
`tasks/ci_experiment/commands.py`, `mise.toml`, `tasks/README.md`

```python
QUOTA_BYTES = 20 * 10**9


@dataclass(frozen=True)
class ExperimentCacheEntry:
    id: int
    key: str
    size_in_bytes: int
    last_accessed_at: datetime
    created_at: datetime


def entries_to_evict(
    entries: Sequence[ExperimentCacheEntry], quota: int = QUOTA_BYTES
) -> list[ExperimentCacheEntry]: ...
```

`run_gh` and `GhRunner` are reused from `tasks/shared/github_actions_cache.py`.
`ci-experiment:quota` is added to `mise.toml` and the README section.

### Success Criteria

#### Automated Verification

- [ ] Quota, generator and push tests pass:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [ ] The networked-task exclusion covers `ci-experiment:quota`:
      `mise run test:unit:tasks --filter "test_mise"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full local CI mirror passes: `mise run`

#### Manual Verification

- [ ] `mise run ci-experiment:quota` against the real repository lists the
      prefix (expected empty), deletes nothing, and records its requests.

---

## Phase 9: Live verification and the A/A iteration

### Overview

Run the live acceptance criteria. Preconditions, all outside the agent: the
user has merged phases 1–6 (and 7–8 for the saving check) to `main`, and the
confirming prerelease after PR #301 has completed. Every push goes through
`ci-experiment:push` except the two deliberate direct pushes below, which use
`jj git push --named` to an attempt branch. Nothing here merges, pushes to
`main`, approves an environment or runs a release job.

### Steps

1. **A/A on ubuntu.** Pick a `main` commit containing the harness as base and
   candidate. Before pushing, confirm with `gh cache list --ref
   refs/heads/main --key v0-rust` that `check-cli` has a `main` entry
   matching its current key. Run
   `mise run ci-experiment:push --slug aa-check-cli --base <c> --candidate
   <c> --job check-cli --os ubuntu-latest` (5 repetitions, `max-parallel` 2).
2. **Shape and overlap.** With `gh api` on each run's jobs, check: one gate
   job and 5 repetitions per run and no other job; no `Main` run on either
   branch; the arms overlap in time (neither arm's last repetition finishes
   before the other's first starts); the number of experiment jobs in
   progress never exceeds 5.
3. **Names and CPU counts.** Every job matches the name formats, no two
   share a name, and each repetition's log contains the CPU-count report.
4. **Restore without save.** Each repetition's log shows rust-cache and
   mise-action restoring a listed `main` key, and `gh cache list` shows no
   entry on either attempt's ref.
5. **Top-up.** `ci-experiment:push --slug aa-check-cli --arm candidate
   --repetitions 1 ...` pushes attempt 2 with rep 6; the baseline is not
   re-run.
6. **Changed step.** A 1-repetition experiment on `check-build-system` whose
   candidate adds a marker step to that job in `main.yml`: the candidate's
   log shows the marker, the baseline's does not.
7. **Direct push with `actions: write`.** Generate a workflow, grant
   `actions: write` to the job under test, push it directly: the gate job
   fails naming the cache-write rule and every repetition is skipped.
8. **Direct push during a real macOS job.** While a pull-request run (for
   example PP-1015's own) has a macOS job queued or running, push a
   generated attempt directly: the gate fails naming the real-macOS pause and
   every repetition is skipped.
9. **Ledger.** Record the A/A run IDs per arm as the ledger's first
   iteration, decision pending PP-1020's comparison.
10. **Opt-in saving (conditional).** Only if the user has raised the Actions
    budget: a saving experiment's entries all carry `ci-experiment-` keys,
    then `ci-experiment:quota` leaves the prefix within 20 GB. Otherwise
    record in the ledger that this live check moves to the first of PP-1017,
    PP-1016 and PP-1028 to opt in to saving.

### Success Criteria

#### Automated Verification

- [ ] Full local CI mirror passes after the ledger entry: `mise run`

#### Manual Verification

- [ ] Steps 1–9 each observed as described, with run IDs noted in the
      ledger entry.
- [ ] Step 10 done, or its deferral recorded.

---

## Testing Strategy

### Unit Tests

- Guard: per-rule breakages each naming exactly one rule; compliant fixture;
  restore-only forms; identification by trigger; additions to a pipeline
  fixture caught with no guard change.
- Generator: supported and refused sets; guard-clean output for every
  supported job and OS; cache key inputs equal `main.yml`'s; naming,
  timeouts, permissions, CPU report, rep ranges.
- Budget: every limit at and just past its boundary, UTC midnight, queued
  siblings' `max-parallel`.
- Request record: rolling hour, exact limit, concurrent processes.
- Push: paired, top-up, retry numbering, refusals, API limit at and past
  1,000, macOS alternation and polling, saving with quota.
- Quota: eviction order, exact quota, ties, prefix isolation.

### Integration Tests

- `test_vcs.py` with real jj and a bare git remote.
- Gate module CLI with `StubGh` on `PATH`.

### Manual Testing Steps

1. `ci-experiment:generate` output passes `actionlint`.
2. The live steps of Phase 9.

## Performance Considerations

- The gate job adds about a minute per run (checkout, uv and Python install,
  a few API pages) and contributes nothing to concurrency.
- A pre-check costs roughly 3 listing pages plus one jobs request per active
  real run and per experiment run in the window, plus one contents request per
  in-flight sibling: tens of requests against a 1,000-an-hour budget.
- Alternation polls every 30 seconds, about 120 requests an hour at most.

## Migration Notes

None: nothing existing changes. Live runs need a `main` base commit that
contains `tasks/ci_experiment/`.

## References

- Work item: `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`
- Codebase research:
  `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- Epic: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Rule-engine precedent: `tests/unit/tasks/rust_cache_rules.py:79-204`
- Workflow helpers: `tests/unit/tasks/test_workflows.py:43-168, 826-836`
- gh adapter: `tasks/shared/github_actions_cache.py:23-98`
- Module CLI precedent: `tasks/shared/cache_pins.py:196-213`
- Locks: `tasks/shared/locking.py:128-135`
- Networked-task exclusion: `tests/unit/tasks/test_mise.py:335-359`
- jj test repositories: `tests/unit/tasks/shared/build_measurement/repositories.py`
