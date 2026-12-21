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
last_updated: "2026-12-20T18:37:36+00:00"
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
specification. This plan does not reopen them, with one recorded deviation
(Decision 3). It decides only what they leave to planning, listed in
"Decisions this plan makes", and orders the work so that the restore-only
ubuntu path PP-1043 needs lands first.

## Delivery and done-definition

- **This item's pull request delivers phases 1–8.** Each phase is a
  self-contained, green step (its own commit or commits) and could merge on
  its own; together they form one pull request. The pull request is done when
  `mise run` exits 0 on it and every fixture- and stub-based acceptance
  criterion has a passing test.
- **Phase 9 is a post-merge step.** Its live checks need a `main` commit that
  contains the harness (Decision 7) and the confirming prerelease after
  PR #301, so they cannot run before this pull request merges. They are owned
  by the agent running PP-1043, which runs Phase 9 as its first step, before
  its own experiment, once both preconditions hold. Every live check has a
  named owner and moment in Phase 9's table; none is dropped.
- **PP-1015 is done** when Phase 9's checks are recorded in the ledger (or,
  for the saving check, its deferral is recorded), as the work item's
  "Acceptance Criteria" section already requires. The PP-1043 agent moves
  PP-1015 to done after recording them.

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
  `jdx/mise-action` (pinned `e6a8b397…`) with `cache: true` and sometimes a
  `cache_key_prefix` built from `${{ matrix.os }}` (`:44-55`); one
  `actions/cache` in `test-integration` (`:174-178`). Their restore-only
  forms are `save-if: false`, `cache_save: false` and `actions/cache/restore`
  at the same SHA. The pinned mise-action also accepts a full `cache_key`
  override.
- rust-cache keys and the cargo cache guard both key on `GITHUB_JOB`
  (`tasks/shared/cache_pins.py:180-207`,
  `tasks/shared/cargo_cache_guard.py:64-150`), so an experiment job must keep
  its `main.yml` job id.
- "Report the runner's CPU counts" (`mise run host:cpu-counts`) appears only
  in `test-unit` (`:89-90`) and `test-integration` (`:186-187`).
- Workflow invariants are unit tests reading the real YAML
  (`tests/unit/tasks/test_workflows.py`), with a small test-side model in
  `tests/unit/tasks/workflow_model.py` (`RUST_CACHE_ACTION`, `MISE_ACTION`,
  `steps_of`, `index_of_step_using`). The rule-engine precedent is
  `tests/unit/tasks/rust_cache_rules.py` (`Rule` StrEnum, `Finding`,
  `*_findings`, per-rule breakages). Nothing under `tasks/` parses or emits
  workflow YAML; PyYAML 6.0.3 is in the `build` group with stubs in `dev`.
- `tasks/__init__.py` imports every task module, so `python -m tasks.<x>`
  executes the whole task tree's imports before `<x>` runs.
- The only GitHub adapters are `tasks/shared/github_actions_cache.py`
  (`GhRunner` Protocol, `run_gh`, `GhActionsCache`) and the pin guard's
  (`GhIssueTracker`). Nothing counts runs, jobs or API requests.
  `tests/unit/tasks/stub_gh.py` keys answers on the first two argv words, so
  it cannot tell two `gh api -X DELETE <path>` calls apart.
- `tasks/shared/workflow_annotations.py` escapes `::error::` workflow
  commands; `tasks/shared/clock.py`'s `Clock` is a sleep plus monotonic-time
  seam.
- `tasks/shared/locking.py:128` gives `held_exclusive_flock`.
  `tests/unit/tasks/shared/build_measurement/repositories.py` builds hermetic
  real jj repositories in tests. jj is pinned at 0.43.0 (`mise.toml:17`),
  which supports `jj git push --named <bookmark>=<revision>`.
- `tests/unit/tasks/test_mise.py:248-359` keeps networked tasks out of the
  `check` and `default` closures. Networked operator tasks such as
  `vendor:guard-pins` declare no `usage` block, take arguments after `--`, and
  say "(networked; …)" in their description.
- actionlint 1.7.12 is pinned (`mise.toml:23`) and run by
  `tasks/lint/workflows.py`.
- `meta/measurements/` is not a configured document type: no validator,
  index or visualiser reads it.

## Desired End State

After this item's pull request merges:

- `mise run ci-experiment:push -- --slug <slug> --base <main commit>
  --candidate <revision> --job <job id> --os <os> [--os <os>]` pre-checks the
  guard, the harness version, the `publish` environment's branch policy and
  every budget rule against the live Actions state, counts its own GitHub API
  requests in a record shared by every workspace on the machine, and pushes
  one attempt branch per arm whose commit sits on the base and holds the
  arm's tree plus `.github/workflows/ci-experiment.yml`. Each attempt's run
  holds one gate job and the job under test repeated over an `os × rep`
  matrix. `--dry-run` reports what would be pushed and the budget headroom
  without pushing.
- `--repetitions` is always a per-arm target of landed repetitions. A top-up
  or retry is `mise run ci-experiment:push -- --slug <slug> [--arm <arm>]
  --repetitions <n>`: everything else comes from the slug's history, and
  re-running any push of a slug pushes only what its arms still lack.
- Every run's first job, `experiment-gate`, runs the guard and the budget gate
  from a copy of a self-contained module in the attempt's own tree, and every
  job under test needs it.
- `mise run ci-experiment:runs -- --slug <slug>` prints one line per attempt
  with its rep range, run ID, status and, for a rejected run, the rule or
  limit its gate named, then each arm's landed repetitions;
  `ci-experiment:quota` trims the experiments' cache prefix to
  20 × 10^9 bytes (`--dry-run` lists without deleting);
  `ci-experiment:generate` prints an attempt's workflow offline.
- Guardrail on saving: a push that opts in to saving reads the repository's
  Actions cache usage and storage limit first and waits, exiting 75, while
  the usage plus the experiments' 20 GB quota would pass the limit, because
  GitHub then evicts the least recently used entries repository-wide,
  `main`'s included (D89).
- `meta/measurements/PP-1014-experiment-ledger.md` holds the four entry
  templates.
- `mise run` exits 0, with the guard, generator, gate, request record, push,
  quota and ledger tests in `test:unit:tasks`, and no networked
  `ci-experiment:*` task in the `check` or `default` closure.

After Phase 9 (post-merge, PP-1043's agent): the A/A iteration is the
ledger's first entry and every live acceptance criterion is recorded.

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
- jj's default immutable heads include untracked remote bookmarks, and an
  attempt commit that descends from the candidate is rebased whenever the
  candidate is amended. Building the attempt commit on the base, not on the
  candidate, avoids both.

## What We're NOT Doing

- Computing timings or applying the decision rule (PP-1020).
- Changing `main.yml`, its cache keys or its save behaviour (PP-1017,
  PP-1039), or adding the CPU-count step to every `main.yml` job (PP-1020).
- Moving the existing test-side workflow helpers (`test_workflows.py`,
  `workflow_model.py`, `rust_cache_rules.py`) onto the new model; they stay
  as they are. The new model must stay inside the gate's self-contained
  package (Decision 7), so it cannot live in `tasks/shared/`.
- Supporting `ci-passed`, `assemble-runtime` or `smoke-runtime` as jobs under
  test (see Decisions).
- Testing several jobs in one experiment (Decision 3).
- Deleting old `ci-experiment/**` branches or their runs.
- Constraining direct use of the user's `gh` login or SSH key outside the
  harness, provisioning a dedicated token, or counting other tooling's API
  requests.
- Documenting the improvement loop for agents or verifying unsupervised
  loops (PP-1038, PP-1025, PP-1032, PP-1036).
- Making the ledger a configured document type with frontmatter validation.
- Running the live checks before merge (Phase 9 is post-merge).

## Decisions This Plan Makes

1. **Package layout.** Production code lives in a new self-contained package
   `tasks/ci_experiment/`, registered as its own collection as `tasks/eval/`
   is. Invoke tasks live in `tasks/ci_experiment/commands.py`, following
   `tasks/vendor/commands.py` (imported in `tasks/__init__.py` as
   `ci_experiment_commands`), and register as the `ci-experiment` collection.
   `tasks/ci_experiment/__init__.py` stays empty.
2. **Which jobs the generator supports.** Exactly the jobs that have no
   `needs:`, upload or download no artifacts, and have at most an `os` matrix
   axis with no `include`/`exclude`: the twelve `ci-passed` inputs plus
   `check-measure-harness` (13 jobs). A job in the publishing chain (deploys
   to `publish` or needs, transitively, one that does) is refused with a
   `PublishingJobRefusedError` naming the job and the publishing job it
   reaches. Any other job (`ci-passed`, `assemble-runtime`, `smoke-runtime`)
   is refused with an `UnsupportedJobError` naming the job, the structural
   reason and the supported job ids. Reasoning: these three cannot be repeated
   independently — reps would collide on artifact names or need upstream jobs
   — and the work item already scopes the in-suite guard check to "every job
   it can test". A test pins the supported set, so a new `main.yml` job must
   be classified deliberately.
3. **One job under test per experiment — a deliberate deviation from the
   work item.** The work item lets an experiment choose "the jobs under
   test". This plan narrows that to one job per experiment, with one or more
   OSes; the work item's Drafting Notes record the same narrowing. Reasoning:
   the fixed name `<slug> / <arm> / <os> / rep <n>` must be unique within an
   experiment, and two jobs under test on the same OS and rep would collide;
   PP-1020 groups by arm and stratum, which would mix two jobs' timings. A
   hypothesis touching several jobs runs one experiment per job (slug
   `<hypothesis>-<job>`). Every acceptance criterion is phrased for one job
   and is unaffected.
4. **Opt-in saving.** A saving experiment rewrites every cache step's key
   prefix to `ci-experiment-<slug>-<arm>-` followed by the original prefix
   (rust-cache `prefix-key: ci-experiment-<slug>-<arm>-v0-rust`, mise-action
   `cache_key_prefix: ci-experiment-<slug>-<arm>-<original or mise-v1>`,
   `actions/cache` `key: ci-experiment-<slug>-<arm>-<original key>`), so it
   restores and saves only within its own prefix and starts cold. Because
   GitHub scopes saved entries to the saving branch, isolation is per attempt
   branch: a top-up attempt starts cold again, and within one attempt later
   repetitions may restore earlier ones' entries. A saving experiment
   therefore defaults to `max-parallel` 1, and the README states these
   semantics for PP-1017, PP-1016 and PP-1028. Reasoning: neither rust-cache
   nor mise-action can split restore from save, and a per-arm prefix isolates
   saving without touching `main`. The restore-only default is unchanged.
5. **The experiments' cache prefix** is `ci-experiment-`; the guard's cache
   rule requires every saving step's effective key (mise-action's
   `cache_key` when set, else its prefix) to start with it literally. Cache
   step knowledge — which action, which input holds the key, which form is
   restore-only — lives in one `CACHE_ACTIONS` table read by both the
   generator and the guard. A step is a cache step when its action is in the
   table, its action's owner or repository name contains `cache`
   (case-insensitive), it has a `with` input whose name contains `cache`
   set to anything but `false` or empty, or it is a known caching setup
   action (`actions/setup-go`, `setup-node`, `setup-python`, `setup-java`)
   without `cache: false`. So `actions/cache/save`, an added
   `mozilla-actions/sccache-action` and `actions/setup-go` are all
   recognised. A `run:` step can still save through the runner's token;
   the README names that limit. A cache step whose
   action is not in the table makes the generator raise
   `UnsupportedCacheStepError` naming it, and the guard reports it under the
   cache rule, so an unlisted caching action fails closed.
6. **The gate job's runtime.** `experiment-gate` runs on `ubuntu-latest`
   with `permissions: {contents: read, actions: read}` and
   `timeout-minutes: 10`, and runs nothing from the workspace but the files
   it copies out first. Its steps, in order:
   1. check out the attempt (`persist-credentials: false`);
   2. copy `tasks/ci_experiment`, `pyproject.toml` and `uv.lock` into an
      otherwise empty `${{ runner.temp }}/gate/`;
   3. `jdx/mise-action` with `working_directory: ${{ runner.temp }}/gate`,
      an inline `mise_toml` naming `GATE_TOOLS` (the uv and Python versions,
      held in `gate_job.py` inside the protected closure, which a test keeps
      equal to `mise.toml`'s pins), `cache: false` and
      `env: false`, so no mise configuration in the workspace is read and
      nothing is exported from it;
   4. in `${{ runner.temp }}/gate`, `uv run --frozen --only-group build
      --project . python -E -s -m ci_experiment.gate --workflows
      "$GITHUB_WORKSPACE/.github/workflows"`, with `GH_TOKEN: ${{
      secrets.GITHUB_TOKEN }}` on this step only.

   The runner's temporary directory is not inside the workspace, so neither
   mise nor uv discovers the candidate's configuration from it, and the
   environment lives there too. Running from a directory that holds only the
   package keeps the rest of `tasks/` (which already has `types/` and `test/`
   packages named like standard-library modules) off `sys.path`; `-E -s`
   ignores `PYTHON*` variables and user site-packages. This departs from the
   `python -m tasks.shared.<module>` convention of `main.yml` for that
   reason, and the README says so. The pinned mise-action (`e6a8b397…`)
   declares the `working_directory`, `mise_toml` and `env` inputs. The
   checkout and mise-action `uses:` values are copied from the **base**
   commit's `main.yml`, so the gate adds no new action pin. `gate_job.py`
   also holds `VERIFIED_MISE_ACTION_REF`, the mise-action ref whose inputs
   were checked; a test fails when `main.yml`'s mise-action ref differs from
   it, so a pin bump on `main` forces the gate's inputs to be re-verified
   before any experiment uses the new pin. The job is built in one place,
   `canonical_gate_job(branch, pins_from)`, where `pins_from` is the
   pipeline whose action refs the job copies. It depends only on what the
   gate can know in-run and is used by both the generator (passing
   `design.branch` and the base pipeline) and the guard (Decision 8a).
7. **The gate's trust boundary.** The gate runs code from the attempt's own
   tree, so the plan bounds what that code is:
   - The gate's import closure (`gate`, `guard`, `workflow`, `branches`,
     `publishing`, `cache_actions`, `gate_job`, `run_plan`, `budget`,
     `actions_state`, `gh`, `annotations`, `refusals`, `gate_reasons`,
     `wall_clock`) uses
     only relative imports, the standard library and `yaml`. Run from its
     copy (Decision 6), it never imports `tasks/__init__.py`, `tasks/shared/` or
     anything else under
     `tasks/`. A test computes the closure by walking imports from `gate.py`
     and pins it. The package therefore carries its own small `gh` runner and
     annotation escaping rather than importing `tasks/shared`'s.
   - The push command refuses any attempt tree it is about to push whose
     `tasks/ci_experiment/`, `pyproject.toml` or `uv.lock` differs from the
     base's, naming the path. It checks the tree itself, so a top-up
     restored from a previous attempt's remote commit is checked as well as
     a first attempt built from the candidate. The refusal names the way
     out for a hypothesis that needs a dependency change: land the
     dependency on `main` first, then experiment on its use. The
     candidate's mise and uv configuration needs no refusal, because the
     gate never reads it (Decision 6).
   - `refusals.py`, inside the closure, is a leaf: it holds only the two
     refusal bases and refusals carrying plain data (`GhRequestFailedError`,
     `RunPlanUnreadableError`). `GuardViolatedError` lives in `guard.py`,
     `BudgetBreachedError` in `budget.py`, and `GateReason` and `GateFault`
     in `gate_reasons.py`, which sits above both, so the closure has no
     import cycle. Operator-only refusals, the generator's included, live
     beside their modules outside the closure.
     `wall_clock.py`, also inside the closure, provides `utc_now`, which
     operator-side code imports from there. `RepetitionRange` lives in
     `run_plan.py`, inside the closure; `ExperimentDesign` and `CachePolicy`
     live in `design.py`, outside it.
   - The push command refuses a base whose gate closure differs from the
     harness running the push, naming the first differing module, so the
     pre-check and the gate apply the same rules. Modules outside the closure
     (push, history, schedule, commands) may differ. The refusal names the
     way out for an existing slug: run the push from a jj workspace at the
     slug's base, or start a new slug. The base must contain
     `tasks/ci_experiment/gate.py`; live runs therefore start from a `main`
     commit that includes this work.
8. **Experiment workflow identity.** A workflow is guarded as an experiment
   workflow when a push to the attempt branch, or that branch's creation,
   could start it: it triggers on `create`, or on `push` with a filter that
   admits the branch under GitHub's rules (no `branches`/`branches-ignore`
   filter and no `tags`-only filter; `branches` with ordered `!` negations;
   `branches-ignore`), or any of its branch patterns starts with
   `ci-experiment/`. `on:` is read in string, list and mapping form. So a
   candidate that widens `main.yml`'s push trigger is itself guarded and
   fails (it lacks the gate), which is how "no experiment branch starts the
   main pipeline" is enforced for candidates.

   **8a. The gate rule is positive.** An experiment workflow keeps the gate
   only if its whole `experiment-gate` job mapping equals
   `canonical_gate_job` for that workflow's branch, every key included,
   except that the checkout and mise-action refs may differ provided each is
   a full 40-character commit SHA of the same action; the workflow declares
   no top-level `env` or `defaults` (the generator moves any inherited
   workflow `env` onto the job under test); and every other job needs
   `experiment-gate` and has no `if` that calls a status function other than
   `success()`. A workflow file the guard cannot load or classify is itself
   a finding naming the file.
9. **Permissions.** The generator writes workflow-level `permissions: {}`,
   job-level `contents: read` on the job under test and `contents: read,
   actions: read` on the gate. The guard resolves each job's effective
   permissions (job level, else workflow level, else the repository default,
   which counts as possibly granting everything). Three disjoint rules cover
   them: the release rule (`contents`, `packages`, `id-token` or
   `attestations` write), the cache-write rule (`actions: write`, or the
   repository default) and a new `GRANTS_UNNEEDED_WRITE` rule (any other
   write scope, such as `pages`, `pull-requests`, `issues`, `deployments`,
   `statuses`, `checks` or `security-events`). `write-all` breaks all three.
10. **Timeouts.** Each job under test keeps its `main.yml` `timeout-minutes`
    if set, else takes the push command's `--timeout-minutes`, default 60.
    Planned macOS job-hours sum these.
11. **Actions state the gate reads.** Runs created since the start of the
    previous UTC day, plus the `queued` and `in_progress` listings (to catch
    older active runs), all paged explicitly at 100 per page; jobs for every
    active real run and for every experiment run that is in flight or was
    updated since the start of the current UTC day (only those can hold
    today's macOS job-hours); and, for
    every other in-flight experiment run, its workflow file at its head SHA
    through the contents API, read with the same `ExperimentRunPlan` the gate
    uses for itself. A run is an experiment run when its event is `push`, its
    head repository is this repository, its workflow path is
    `.github/workflows/ci-experiment.yml` and its `head_branch` parses as an
    `ExperimentBranch`; every other run is real.
12. **Status mapping, and failing closed.** A run is in flight when its
    status is `requested`, `pending`, `queued`, `waiting` or `in_progress`;
    "in progress" for the three-real-runs pause is `in_progress` only. A job
    is queued when its status is `requested`, `pending` or `queued`;
    `waiting` (environment approval) holds no runner request and does not
    count. A real job's queued time runs from its `created_at`; Phase 4's
    manual check confirms how GitHub lists jobs still blocked on `needs` and
    a test pins the choice. A job's OS comes from its runner labels (`macos*`
    or `ubuntu*`). An in-flight sibling's planned macOS hours are its plan's
    macOS jobs at their timeouts, less those its listed jobs account for;
    listed unfinished macOS jobs count at their timeout, finished ones at
    `completed_at - started_at`; each counts to the UTC day it started, or
    today if not started. Anything unclassifiable fails closed: an unknown
    status counts as in flight, an unknown label as macOS, and a sibling
    whose workflow cannot be read or parsed counts at its full matrix size,
    or 5 parallel jobs if that is unknown, all macOS, at 60 minutes each. A
    failed `gh` request raises `GhRequestFailedError` naming the endpoint,
    and the gate exits 1 naming it. `GhActions` only fetches and parses raw run
    and job records; this
    classification is a pure function, `actions_state_of(records, now)`,
    which the budget tests drive directly.
13. **The shared API-request record** lives at
    `${XDG_STATE_HOME:-~/.local/state}/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`,
    keyed by the GitHub repository parsed from the `origin` remote. Reasoning:
    every jj workspace of the repository (and any clone) resolves the same
    path without reaching into `.jj/repo`'s internals, and tests redirect it
    through `XDG_STATE_HOME`. It holds request timestamps, pruned to the
    rolling hour, read and rewritten under `held_exclusive_flock` on a
    sibling lock file and replaced atomically. A record that cannot be read
    or parsed refuses every reservation with `ApiRequestRecordUnreadableError`
    (stating the file's last-modified time and, an hour later, the earliest
    time it is safe to delete)
    naming the path; it is never treated as empty.
14. **Counting.** Every harness request goes through `CountedGh`, which
    reserves one request in the record before running `gh` and raises
    `ApiRequestLimitReachedError` when the reservation would take the hour's
    count past 1,000, naming the count and when the oldest request leaves the
    hour. It refuses argv containing `--paginate`. The push command's
    admission requests (the pre-check, the history read, the environment
    policy read and, in saving mode, the quota) all precede the push, so a
    count reaching exactly 1,000 with them pushes and one more refuses before
    pushing. After pushing, a push step only lists the pushed runs
    (Decision 20) and does not wait for them to finish. If that listing
    reaches the limit, the command releases the push lock; when it has
    nothing left to push it exits 0, saying the attempts were pushed, that
    their runs count as pending (Decision 16), and when the limit clears,
    and an alternating command with attempts still to push exits 75 naming
    the limit and when it clears. Releasing is safe for the same slug
    because its pre-check counts each of the slug's attempts pushed less
    than 5 minutes ago with no listed run as a planned run in flight; for
    other slugs the in-run gates arbitrate, as they do for direct
    pushes.
    `ci-experiment:runs` reads runs on demand, counted.
15. **Attempt commits** are made in a temporary jj workspace created on the
    base (`jj workspace add --revision <base>` in a scratch directory, inside
    a context manager that forgets the workspace, if it was added, and
    removes the directory on every exit path). The workspace is named
    `ci-experiment-<slug>-<arm>-<attempt>`, so one left behind by a killed
    process is recognisable in `jj workspace list`. Because the push step
    holds the push lock, a workspace already bearing that name is stale, and
    the push step forgets it before adding its own, so resuming after a
    killed push needs no manual step. There the arm's tree is
    restored, the workflow is written,
    and the commit is described with an `ExperimentRecord` trailer naming the
    base, baseline and candidate commit ids. A first attempt restores from
    the arm revision; every later attempt restores from that arm's previous
    attempt commit at `@origin` (always resolvable) and rewrites the
    workflow. Both arms' attempt commits are created first and then pushed in
    one `jj git push --named <branch>=<commit> --named <branch>=<commit>`.
    `push_attempts` raises `PartialPushError` carrying the branches present
    on `origin` when the push fails after some refs landed. The agent's own
    working copy is never touched, and because attempt commits do not
    descend from the candidate, amending the candidate later never moves
    them. Arm history (attempt numbers, rep ranges, arm tree, job, OSes and
    the `ExperimentRecord`) is read by first fetching the slug's branches
    (`jj git fetch --remote origin --branch 'glob:ci-experiment/<slug>/*'`)
    and then reading the `ci-experiment/<slug>/<arm>/*` bookmarks on
    `origin`, tracked or not, and each one's pushed workflow. So only pushed
    attempts count, refs that landed in a partial push or from another clone
    are seen, and a rejected attempt's reps are never reused. Rep ranges are
    read back through `ExperimentRunPlan`, next
    to the generator rewrite that writes them.
16. **Experiments, targets and resumption.** The first push of a slug fixes
    its base, candidate, job, OSes, timeout and cache policy. `--repetitions`
    is always a per-arm target of landed repetitions (default 5), and
    `--arm` is repeatable, defaulting to both arms. A landed repetition is one
    whose attempt's run was not rejected by its gate; an attempt whose run is
    still in flight counts as landing. Every push of a slug reads each named
    arm's attempts and their runs' conclusions (counted requests) and pushes
    only what each arm lacks; a push whose arms already meet the target exits
    0 saying so. So re-running a first push after an interruption, a
    rejected attempt or a partial pair finishes the experiment; and a top-up
    is a higher target for one arm. A later push takes the slug's settings
    from history; an explicitly passed value that conflicts with the history
    is refused, naming the field and the recorded value. `--base` and
    `--candidate` are compared as the commit ids they resolve to against
    the `ExperimentRecord`. Every message that tells the operator to resume
    (a partial pair, a rejected or interrupted alternating attempt, a run
    not found or overdue, pushed-and-pending) prints the short form to run,
    `mise run ci-experiment:push -- --slug <slug> [--arm <arm>]
    --repetitions <target>`, keeping each `--arm` the command was given; it
    takes base and candidate from history and so cannot drift. A conflict
    on `base` or `candidate` names both ways forward: the short form to
    keep measuring the recorded commits, or a new slug to measure the new
    ones. A push
    whose arms already meet the target says so with the target and each
    arm's landed count, and how to raise it. An arm with no
    attempt yet, as after a partial pair, takes its revision from the other
    arm's `ExperimentRecord`. A push naming a slug with no attempts on
    `origin` and lacking any of `--base`, `--candidate`, `--job` or `--os` is
    refused with `UnknownSlugError`, saying no attempts exist for the slug
    and that a first push needs those four. If a push of both arms raises
    `PartialPushError`, the command exits 75 naming the pushed arm and saying
    that re-running the same command completes the pair.

    A repetition has **landed** when its attempt's run is listed and either
    still in flight or completed with its gate job succeeded; an attempt
    pushed less than 5 minutes ago whose run is not yet listed counts as
    pending, and so as landing. An attempt with no run after 5 minutes, a
    run whose gate failed, a run cancelled before its jobs under test
    finished, and a run that failed to start have not landed; their
    repetition numbers are still never reused. `AttemptBranches.history`
    returns `PushedAttempts`, only what the repository knows (branch, rep
    range, tree, design, `ExperimentRecord`, and push time, which is the
    attempt commit's committer timestamp, set just before the push);
    `history.py` joins
    it with `RunTracker`'s conclusions in a pure function into `ArmHistory`,
    which counts landed repetitions.
17. **Scheduling.** There is one owner of the choice: each push step,
    after reading history and the Actions state under the lock, applies the
    pure `schedule_policy` and returns an outcome named for the policy's
    choice, not the number of attempts: `PushedPaired` (everything the
    named arms lack, one attempt or two, as for a one-arm top-up or a
    partial pair), `PushedAlternating` (one single-repetition attempt),
    `AwaitingRuns(branches)` (the job runs on macOS and the slug has
    attempts in flight or pending, so nothing is pushed; the policy checks
    this before considering a pair or a single push), `NothingToPush`, or,
    for `--dry-run`, `WouldPush`, which never waits and reports any
    in-flight attempts it would wait for and the next attempt it would
    push. Each pushed outcome also records whether its
    runs were listed or the listing reached the API-request limit
    (Decision 14). `push_experiment` is one loop over push steps: after
    `PushedAlternating` or `AwaitingRuns` it waits for those runs outside
    the lock, so the final alternating attempt's gate result is always
    reported, then runs another step; after `PushedPaired`,
    `NothingToPush` or `WouldPush` it stops. When a listing reached the
    limit, the command exits 0 if no attempt remains to push and 75
    otherwise (Decision 14). So a command can move from
    alternating back to pairing when a later step's state allows it. The
    policy pairs the arms (both attempts pushed
    together after one pre-check that counts both planned runs) unless the
    job runs on macOS and either the macOS limit at push time is 1 or the
    paired plan's macOS job-hours would not fit the day's remaining hours; it
    then alternates single-repetition attempts, the arm with fewer landed
    repetitions first and baseline on a tie. An alternating command reports
    the schedule and each attempt as it pushes through a `Progress` port that
    writes flushed lines stamped with UTC time and each arm's landed
    repetitions. `RunWaiter` owns polling, with the `Clock` and an
    operator-side `RunTracker` injected; it polls each attempt's run every 30
    seconds (deadlines measured on the wall clock), refuses with
    `RunNotFoundError` if no run appears for a pushed branch within 5
    minutes, and with `RunOverdueError` if a run is not complete within its
    plan's duration plus 30 minutes, measured from the attempt's push
    time. `ExperimentRunPlan.duration` is the gate's timeout plus
    ceil(matrix size ÷ `max-parallel`) × the job's timeout, since
    `max-parallel` caps the whole `os × rep` matrix. The overdue refusal
    names the run and says to wait for it or cancel it before re-running.
    A run awaited after `AwaitingRuns` is handled exactly like a
    `PushedAlternating` run: a rejection stops with `attempt_rejected` and
    a cancellation with `RunCancelledError`. An alternating command that starts
    while one of
    the slug's attempts is still in flight, as when resuming after an
    interruption, first waits for that run under the same polling and
    deadlines, then pushes the next attempt. If an alternating attempt's
    gate rejects it, the command stops naming the gate's reasons (Decision
    19) and the repetitions each arm has landed, exiting 75 when every
    reason is transient and 1 otherwise; re-running the same command
    (Decision 16) finishes the experiment. If an
    attempt's run is cancelled, the command stops with
    `RunCancelledError` (exit 1) and pushes nothing further, so the README's
    emergency stop also halts a background alternating push. Default
    `max-parallel` is 2 per arm without
    macOS and 1 per arm with macOS or with saving.
18. **The `publish` environment's branch policy** is read by the push
    command's pre-check (two counted requests). The push is refused with
    `PublishPolicyLoosenedError` unless `publish` restricts deployments to
    custom branch policies admitting only `main`. This enforces the work
    item's "any loosening of the `publish` environment's branch policy pauses
    experiments". The in-run gate cannot read environments with its token, so
    a direct push relies on the policy itself, as the work item states.
19. **Errors.** Every user-facing refusal subclasses one of two bases under
    `ExperimentRefusedError`: `TransientRefusalError` (wait and retry: budget
    limits, the API-request limit, `GhRequestFailedError`, the overdue and
    not-found runs, `PartialPushError`, a gate that failed without a reason)
    or `ChangeRequiredError` (guard rules, unsupported jobs, OSes and cache
    steps, the trust-boundary refusals, a loosened policy, an unreadable
    request record, conflicting flags, an unknown slug, a cancelled run).
    The gate's reasons form a closed vocabulary, `GateReason`: every
    `GuardRule` (change required), every `BudgetLimit` and the `GateFault`
    `COULD_NOT_READ_GITHUB` (transient). `GateReason` is a frozen value
    wrapping a `GuardRule | BudgetLimit | GateFault` member, with
    `from_title` and `is_transient`; refusals' `(reason, detail)` pairs
    carry the underlying member, so `guard.py` and `budget.py` never import
    `gate_reasons.py`. `GateFault` also has `MORE_REASONS`, which
    `from_title` recognises, carries no weight in the exit code, and is
    reported with its count. The gate writes each reason as an
    annotation titled with its stable member name, its text and detail in
    the message. `RunTracker.gate_reasons` reads the gate job's check-run
    annotations (`repos/<r>/check-runs/<job id>/annotations`, one counted
    request), which keep the title, rather than its log, and maps titles
    back with `GateReason.from_title`; a failed gate with no annotation it
    recognises (a tool install failure, a timeout) yields
    `GateFailedWithoutReasonError`, which is transient. GitHub keeps at
    most 10 error annotations per step, so the gate orders its reasons
    with guard rules first and, past nine, makes the tenth annotation
    `MORE_REASONS` naming how many were left out; truncation therefore
    never hides what decides the exit code. A rejected
    attempt becomes `attempt_rejected(reasons, landed)`, which returns
    `AttemptRejectedTransientlyError` (a `TransientRefusalError`) when every
    reason is transient and `AttemptRejectedError` (a
    `ChangeRequiredError`) otherwise, so the exit code still follows the
    class alone. Each
    refusal yields one or more `(reason, detail)` pairs:
    `GuardViolatedError(findings)` and `BudgetBreachedError(breaches)` carry
    whole lists and render one line per item. `detail` states the current
    value against the limit and, where computable, when it clears (the oldest
    request leaving the hour, UTC midnight for the daily limits). Each
    `*_with` command function translates refusals to `invoke.Exit` in one
    place, with exit code 75 (`EX_TEMPFAIL`) for transient refusals and 1
    otherwise; the gate prints each reason as an escaped `::error
    title=<member name>::<text>: <detail>` line and exits 1.
    Refusals for slugs, bases and jobs name the fix (the slug pattern;
    `jj git fetch` when `main@origin` is stale; the supported job ids).
20. **One push at a time per repository.** Each push step — read the
    slug's history, design the attempts, admit them, push them and list
    their runs — runs entirely under a machine-wide lock for the repository
    (a sibling of the request record's lock, through
    `held_exclusive_flock`). The lock is taken before the history read and
    held until `RunTracker` lists a run for every branch pushed (bounded by
    the 5-minute not-found deadline, its requests counted), so a second
    push command, for the same slug or another, always sees the first
    command's attempts and runs. The push step owns the lock in one place:
    `push_experiment`'s loop (Decision 17) never holds it while waiting
    for a run. A command
    that finds the lock held reports through `Progress` that it is waiting
    for the push lock of `<owner>/<repo>` before blocking. Direct pushes are
    not serialised; their gates arbitrate.
21. **Ledger location and shape.**
    `meta/measurements/PP-1014-experiment-ledger.md`, no frontmatter (the
    folder is unvalidated and a typed link to it would dangle), undated
    because it is appended to throughout PP-1014, unlike the dated
    point-in-time records beside it, and opening with the four entry
    templates; a unit test pins each template's fields.

## Implementation Approach

Strict red → green → refactor in every phase: each listed test is written
first and seen to fail for the right reason, then the minimum code passes it,
then the code is refactored with the tests green. The domain is modelled
explicitly — `ExperimentBranch`, `Arm`, `ExperimentDesign`,
`RepetitionRange`, `CachePolicy`, `GuardRule`, `ExperimentRunPlan`,
`ActionsState`, `BudgetLimit`, `BudgetBreach`, `GateReason`,
`ApiRequestRecord`, `PushedAttempts`, `ArmHistory`,
`ExperimentCacheEntry` — with ports as `typing.Protocol`s and value objects
as frozen dataclasses, following `tasks/` conventions (pyrefly strict,
`@override`, ruff `ALL`, line width 80). Code snippets in this plan carry no
comments, and neither does the code.

Wall-clock time enters through one injected `Callable[[], datetime]`
(UTC), used by the budget and the request record; `Clock` is used only for
sleeping between polls. YAML is read with `yaml.safe_load` and written
through a `SafeDumper` subclass.

The pull request delivers phases 1–8 in order; phase 9 runs after it merges
(see "Delivery and done-definition"). Every phase in the pull request is
additive tooling that changes no existing workflow and leaves `mise run`
green, so each could merge on its own.

The mise tasks follow the networked-operator precedent of
`vendor:guard-pins`: no `usage` block, arguments after `--`, and a
"(networked; …)" description; `ci-experiment:generate`, which is offline,
takes the same no-`usage`, arguments-after-`--` form with an "(offline;
…)" description. Invoke parameters that would shadow a
module use a trailing underscore (`os_`, exposed as `--os`), following
`filter_`. Repeatable options (`--os`, `--arm`) are declared with
`@task(iterable=[...])` and a `list[str] | None = None` parameter, following
`tasks/measure.py`. Every task parameter has a `help=` entry, and each task's
docstring shows its forms with an example (for push: a first push and a
top-up).

The push command's collaborators travel together in one `ExperimentPorts`
value (revisions, attempt branches, Actions, run tracker, publish policy,
request record, progress, wall clock, `Clock`), so `push_experiment` stays a
short composition as phases 7 and 8 add scheduling and the quota. The gate's
`main(argv, environ, *, run=run_gh, now=utc_now)` takes its gh runner and
wall clock as keyword parameters.

---

## Phase 1: Workflow model and experiment guard

### Overview

The guard as production code, proven on fixtures: every rule has a compliant
baseline and breakages that each report exactly their expected rules.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_guard.py`,
`tests/unit/tasks/ci_experiment/test_workflow.py`,
`tests/unit/tasks/ci_experiment/test_branches.py`,
`tests/unit/tasks/ci_experiment/test_gate_closure.py`,
`tests/unit/tasks/ci_experiment/test_gate_job.py`,
`tests/unit/tasks/fixtures/ci-experiment/compliant.yml`,
`tests/unit/tasks/fixtures/ci-experiment/pipeline.yml`

- `compliant.yml`: a hand-written experiment workflow (push to
  `ci-experiment/**`, workflow `permissions: {}`, the canonical
  `experiment-gate` job, one job under test needing it with each of the
  three cache actions in restore-only form).
- `pipeline.yml`: a small `main.yml` stand-in with a plain job, a job with
  `environment: publish`, one needing it, and one needing that.
- `test_workflow.py`: loading reads `on` whether YAML gave `True` or `"on"`;
  dumping writes the key `on`, keeps job and step order, and round-trips; a
  `!!python/object` tag is rejected.
- `test_branches.py`: `ExperimentBranch` renders and parses
  `ci-experiment/<slug>/<arm>/<attempt>`, rejects bad slugs (the error names
  the allowed pattern), arms other than `baseline`/`candidate`, and attempts
  below 1. `push_filter_admits` follows GitHub's rules, parametrised over
  `on: push`, `on: [push]`, `on: {push: null}`, `branches` globs (`*` stops at
  `/`, `**` does not), ordered `!` negations, `branches-ignore`, and a
  `tags`-only filter (admits no branch).
- `test_gate_job.py`: `GATE_TOOLS` equals `mise.toml`'s uv and Python
  pins; `VERIFIED_MISE_ACTION_REF` equals the real `main.yml`'s mise-action
  ref; `canonical_gate_job` copies the checkout and mise-action refs from
  `pins_from` and names the gate `<slug> / <arm> / gate / attempt <a>`.
- `test_gate_closure.py`: the closure computed by walking imports (`ast`)
  from `gate.py` equals an expected module set that grows with each phase
  (here `gate` alone, reaching Decision 7's full set in Phase 4), and its
  only third-party import, `yaml`, is in the `build` group; copying
  `tasks/ci_experiment` into an empty temporary directory and running
  `python -E -s -m ci_experiment.gate --help` from there in a subprocess
  succeeds, with `types.__file__` resolving into the standard library and
  `site.ENABLE_USER_SITE` false. From Phase 2 the same subprocess, run
  against a guard-violating workflows directory, exits 1 with an `::error`
  line. From Phase 4 every subprocess run of the gate (here and in
  `test_gate.py`) puts a fake `gh` executable first on `PATH`, answering
  from a fixture Actions state, sets `GITHUB_REPOSITORY`, `GITHUB_RUN_ID`
  and `GH_TOKEN`, and runs uv with `UV_OFFLINE=1` against the cache the
  suite's own environment was installed from; a compliant tree with a
  quiet state exits 0 and a breaching state exits 1 naming the limit, and
  nothing reaches the network.
- `test_guard.py`, following `rust_cache_rules.py`'s shape:
  - `compliant.yml` breaks no rule.
  - `GUARD_BREAKAGES`: named mutations of the compliant workflow, each
    asserted to report exactly its expected set of rules (one rule unless
    noted):
    - release: `contents: write`, `packages: write`, `id-token: write`,
      `attestations: write`, a `gh release create` step, a `git tag -a`
      step, a `git push` step, a `mise run release:sign` step, a copied
      `prerelease` job, a job needing a publishing-chain job id from
      `pipeline.yml`
    - environment: string form and mapping form
    - secret: `secrets.OTHER` in workflow `env`, job `env`, a step's `with`,
      a job's `if` and a `run` line; `secrets['X']`; `secrets[matrix.name]`;
      `toJSON(secrets)`; `secrets: inherit`. `secrets.GITHUB_TOKEN` alone
      passes
    - cache-write permission: `actions: write` on a job; a job with no
      permissions at either level
    - unneeded write: `pages: write`, `pull-requests: write`
    - `write-all` on a job and at workflow level: release, cache-write and
      unneeded write together
    - cache: a saving `Swatinem/rust-cache`, `jdx/mise-action` (by
      `cache_key_prefix` and by `cache_key`), `actions/cache` and
      `actions/cache/save` each under a key outside `ci-experiment-`, and a
      saving step whose key starts with an expression; each one's
      restore-only form, and each one's saving form under a `ci-experiment-`
      prefix, passes; an unlisted caching action
      (`mozilla-actions/sccache-action`) in any form; `actions/setup-node`
      with `cache: npm`; `actions/setup-go` with no `cache` input (and the
      same with `cache: false`, which passes); an otherwise unrecognised
      action with a `cache-key: x` input (and the same input `false` or
      empty, which pass)
    - trigger: `pull_request`, `workflow_dispatch`, `schedule`, push with no
      branch filter, push to `main` as well, `create`
    - gate (Decision 8a): no `experiment-gate` job; a job under test without
      `needs: experiment-gate` (list and string forms); a job under test
      needing it with `if:` using `always()`, `${{ always() }}`,
      `failure()`, `!cancelled()` or `success() || failure()`;
      `continue-on-error` on the gate job or the gate step; an `if:` on the
      gate step; the gate's `run` with `|| true`; a `shell:` override and an
      `env:` on the gate step; an extra step in the gate job; and,
      parametrised one per key, a change to the gate job's `runs-on`,
      `timeout-minutes`, `permissions` (adding `pull-requests: read`),
      `env` (`BASH_ENV`), `defaults`, `container`, `services` or
      `continue-on-error`, to the checkout step's `with` (`ref`,
      `repository`, `persist-credentials: true`), to the mise-action step's
      `with` (`working_directory`, `mise_toml`, `env`), or to the gate step's
      `working-directory`; a workflow-level `env` or `defaults.run`; a
      checkout ref that is a tag rather than a full SHA; a different action
      at the allowed ref position (`someone/checkout@<sha>`). A gate job
      differing from the canonical one only in full-SHA checkout and
      mise-action refs passes
    - unreadable: a workflow file that is not valid YAML, named in the
      finding
  - Given a secret or environment added to a fixture copy of `pipeline.yml`
    and a workflow referencing it, the guard fails naming the secret or
    environment rule, with no guard change.
  - `experiment_workflows(directory, branch)` treats a file of any name that
    triggers on `ci-experiment/**` as an experiment workflow, and also one
    whose push or create trigger admits the branch, but not `main.yml`'s
    real triggers.

#### 2. Production code

**Files**: `tasks/ci_experiment/__init__.py` (empty),
`tasks/ci_experiment/workflow.py`, `tasks/ci_experiment/branches.py`,
`tasks/ci_experiment/publishing.py`, `tasks/ci_experiment/cache_actions.py`,
`tasks/ci_experiment/gate_job.py`, `tasks/ci_experiment/guard.py`,
`tasks/ci_experiment/gate.py` (a `--help`
stub only)

- `workflow.py`: `Workflow` and `Job`/`Step` views over the loaded mapping
  (`needs`, `environment_name`, `effective_permissions`, `steps`, `action`
  without its ref, `run_text`, `condition`, `continues_on_error`),
  `Workflow.load(text)` and `Workflow.dump()` with a literal-block
  representer for multi-line strings. Action references reuse the names
  `workflow_model.py` uses (`RUST_CACHE_ACTION`, `MISE_ACTION`,
  `CHECKOUT_ACTION`).
- `branches.py`: `Arm` (StrEnum), `ExperimentBranch`,
  `EXPERIMENT_BRANCH_ROOT = "ci-experiment/"`, `push_filter_admits`.
- `publishing.py`: `PublishingChain.of(pipeline)` — the jobs deploying to
  `publish` and every job needing one, by fixpoint over `needs`, as
  `_push_only_jobs` does.
- `cache_actions.py`: `CACHE_ACTIONS`, the table of Decision 5.
- `guard.py`:

```python
class GuardRule(StrEnum):
    RELEASES = "releases, publishes, signs or tags"
    DECLARES_AN_ENVIRONMENT = "declares an environment"
    REFERENCES_A_SECRET = "references a secret other than GITHUB_TOKEN"
    CAN_WRITE_OTHER_CACHES = (
        "grants actions: write or leaves the token at the repository default"
    )
    GRANTS_UNNEEDED_WRITE = "grants a write permission no experiment needs"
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
    workflow: Workflow, pipeline: Workflow, branch: ExperimentBranch
) -> list[GuardFinding]: ...


def experiment_workflows(
    directory: Path, branch: ExperimentBranch
) -> list[tuple[Path, Workflow]]: ...
```

  with `EXPERIMENT_CACHE_PREFIX = "ci-experiment-"` and
  `GATE_JOB_ID = "experiment-gate"`. `pipeline` is the `main.yml` the
  workflow sits beside (in the gate, the attempt tree's own); the guard
  passes it to `canonical_gate_job` as `pins_from`, and 8a's full-SHA
  tolerance covers the attempt's pins differing from the base's.
- `gate_job.py`: `GATE_TOOLS`, `VERIFIED_MISE_ACTION_REF` and
  `canonical_gate_job(branch, pins_from)` per Decisions 6 and 8a, used by
  the guard here and by the generator in Phase 2.

#### 3. Refactor

Extract shared traversal (`Job.steps`, expression scanning) once the rules
are green; keep each rule a small generator of findings.

### Success Criteria

#### Automated Verification

- [x] Guard tests pass: `mise run test:unit:tasks --filter "ci_experiment"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] Temporarily dropping one rule's check makes its breakage tests fail
      (and only those), then restore it.

---

## Phase 2: Restore-only generator, the guard in the test suite, and the guard-only gate

### Overview

Produce an attempt's experiment workflow from an arm's `main.yml`, prove the
output passes the guard for every supported job and restores with `main`'s
keys, and give the gate job a module to run (guard only, for now).

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_generator.py`,
`tests/unit/tasks/ci_experiment/test_run_plan.py`,
`tests/unit/tasks/ci_experiment/test_gate.py`,
`tests/unit/tasks/ci_experiment/test_annotations.py`,
`tests/unit/tasks/ci_experiment/test_design.py`,
`tests/unit/tasks/ci_experiment/test_commands.py`

- The supported set is exactly the 13 jobs of Decision 2; for every job of
  the real `main.yml` the generator either produces a workflow or refuses,
  and every other job is refused: publishing-chain jobs with
  `PublishingJobRefusedError` naming the job and what it reaches; `ci-passed`,
  `assemble-runtime` and `smoke-runtime` with `UnsupportedJobError` naming
  the reason and the supported job ids.
- For every supported job and each of its OSes, the generated workflow
  passes `guard_findings` against the real `main.yml`, and actionlint
  (the pinned binary) reports nothing on it.
- For every supported job: the job id is unchanged; `runs-on`, `env`, and
  every cache step's key inputs (rust-cache `key`, `workspaces`, absent
  `prefix-key`/`shared-key`; mise-action `cache_key_prefix`/`cache_key`;
  `actions/cache` `path`, `key`, `restore-keys`) equal `main.yml`'s; the
  matrix `os` values are `main.yml`'s own strings; rust-cache carries
  `save-if: false`, mise-action `cache_save: false`, `actions/cache` becomes
  `actions/cache/restore` at the same SHA; and every other step equals
  `main.yml`'s, in order, apart from the inserted CPU-count step.
- A pipeline whose job under test has a cache step outside `CACHE_ACTIONS`
  raises `UnsupportedCacheStepError` naming the step.
- Generating never changes the pipeline passed in: it dumps identically
  before and after.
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
  `contents: read, actions: read`, its checkout and mise-action pins taken
  from the base pipeline passed in; triggers are push to `ci-experiment/**`
  only; `run-name` is `<slug> / <arm> / attempt <a>`.
- Asking for an OS the job does not run on raises `UnsupportedOsError`
  naming the job and its OSes.
- A pipeline fixture whose job under test has a changed step yields that
  step in the generated job (the candidate measures its own definition).
- `test_run_plan.py`: `ExperimentRunPlan.of(workflow)` reads back, for the job
  under test, its OS counts, `max-parallel`, timeout and `RepetitionRange`;
  generating with range 8–12 and reading back gives 8–12; the gate job
  contributes nothing; a workflow it cannot read raises
  `RunPlanUnreadableError`.
- `test_annotations.py`: mirroring `workflow_annotations.py`'s names and its
  split, the message escapes `%`, `\r` and `\n`, and the `title` property
  also escapes `:` and `,`, over the cases `test_workflow_annotations.py`
  uses. For every `GateReason` (here the guard rules) with a detail
  holding `%`, `:`, `,` and a newline, the gate's annotation has the
  reason's stable member name (such as `BYPASSES_THE_GATE`) as its title and
  the reason's text plus the detail as its message, and
  `GateReason.from_title` maps the title back. Rendering ten reasons
  yields ten annotations; rendering eleven yields nine, guard rules first,
  and a tenth `MORE_REASONS` annotation counting the other two.
- `test_design.py`: `default_max_parallel(oses, cache_policy)` is 2 for
  ubuntu only and 1 with macOS (extended in Phase 8 for saving).
- `test_gate.py`: `main(["--workflows", dir])` with `GITHUB_REF_NAME` set to
  an attempt branch exits 0 for a compliant tree and 1 for a violating one,
  printing a `::error` line naming each rule. The `run:` scripts of
  `canonical_gate_job`'s copy and gate steps, with `runner.temp` and
  `GITHUB_WORKSPACE` substituted by temporary directories and the
  tool-install step skipped, run in bash against a checkout-shaped
  directory: they exit 0 for a compliant workflows directory and 1 with an
  `::error` line for a violating one.
- `test_commands.py`: `generate_with` returns the workflow for given options
  (`--os` repeatable) and exits 1 naming a refused job; with no
  `--max-parallel` it uses `default_max_parallel`.

#### 2. Production code

**Files**: `tasks/ci_experiment/design.py`, `tasks/ci_experiment/generator.py`,
`tasks/ci_experiment/run_plan.py`, `tasks/ci_experiment/annotations.py`,
`tasks/ci_experiment/refusals.py`, `tasks/ci_experiment/gate_reasons.py`,
`tasks/ci_experiment/gate.py`,
`tasks/ci_experiment/commands.py`, `tasks/__init__.py`, `mise.toml`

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
    arm_pipeline: Workflow, base_pipeline: Workflow, design: ExperimentDesign
) -> Workflow: ...
```

- `CachePolicy` is a StrEnum with `RESTORE_ONLY` only in this phase.
- `refusals.py`: `ExperimentRefusedError` and its two bases (Decision 19).
  The generator's refusals live in `generator.py`.
- `gate_reasons.py`: `GateReason` over the `GuardRule` members (extended in
  Phase 4).
- `gate.py`: an argparse `main(argv, environ)` and `__main__` guard, reading
  `GITHUB_REF_NAME` through an `environ: Mapping[str, str]` parameter,
  guarding every experiment workflow in `--workflows` against that
  directory's `main.yml`.
- `commands.py`: `@task(iterable=["os_"]) generate(context, slug, arm,
  attempt, job, os_: list[str] | None = None, first_repetition=1,
  last_repetition=5, max_parallel=None,
  timeout_minutes=60)` (a range, so `--repetitions` keeps its single meaning
  as push's per-arm target)
  wrapping a testable `generate_with(...)`; reads
  `.github/workflows/main.yml` from the working copy as both arm and base
  pipeline.
- Register `Collection.from_module(ci_experiment_commands,
  name="ci-experiment")` in `tasks/__init__.py`; add
  `[tasks."ci-experiment:generate"]` running `invoke ci-experiment.generate`.

#### 3. Refactor

Keep the generator a pipeline of named, non-mutating rewrites
(`keep_only_job`, `repeat_over`, `name_by_repetition`, `gate_behind`,
`restore_only_caches`, `report_cpu_counts`, `narrow_permissions`,
`bound_by_timeout`), each taking a `Workflow` and returning a new one.

### Success Criteria

#### Automated Verification

- [x] Generator, run-plan, gate and command tests pass:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] `mise run ci-experiment:generate -- --slug probe --arm baseline
      --attempt 1 --job check-cli --os ubuntu-latest` prints a workflow whose
      gate and job under test read as intended.
- [x] Asking `generate` for `release` exits 1 naming `release` and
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

- [x] Ledger test passes: `mise run test:unit:tasks --filter "ledger"`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] Each template's fields match the work item's Requirements list for its
      kind.

---

## Phase 4: Budget gate

### Overview

The budget rules as a pure domain function, the Actions-state adapter, and
the gate module running guard then budget before any job under test.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_budget.py`,
`tests/unit/tasks/ci_experiment/test_run_plan.py` (extended),
`tests/unit/tasks/ci_experiment/test_actions_state.py`,
`tests/unit/tasks/ci_experiment/test_gate.py` (extended)

- `test_run_plan.py`: contribution is `min(max_parallel, size)` in all and
  `min(max_parallel, macOS count)` for macOS; planned macOS job-hours equal
  the sum of planned macOS jobs' timeouts; `duration` is the gate's
  timeout plus ceil(matrix size ÷ `max-parallel`) × the job's timeout.
- `test_budget.py`, on simulated `ActionsState`s and a fixed `now`, each limit
  at its boundary (admitted) and just past it (refused, naming only that
  limit, with a `detail` giving the value against the limit):
  - macOS concurrency 1, and 2 when off-peak; off-peak flips at exactly 30
    minutes since the last real run was active
  - 5 concurrent experiment jobs, isolated with one in-flight sibling of
    `max-parallel` 3 plus a planned run of 2 (admitted) or 3 (refused)
  - the acceptance criterion's case: two queued ubuntu runs of
    `max-parallel` 2 admitted together, and a third of 2 refused naming both
    the concurrency limit and the in-flight limit
  - 24 runs per UTC day counting rejected runs and the run itself, with runs
    either side of midnight
  - 2 in flight, queued included
  - 4 macOS job-hours: used hours plus a planned job's timeout at exactly 4
    and one minute past; job-hours attributed to the UTC day the job started
    either side of midnight; unfinished sibling macOS jobs at their timeout;
    two queued macOS siblings whose matrices are not yet expanded counted at
    their plans' timeouts; a sibling of 5 planned macOS jobs with 2 finished
    (known durations), 1 running and 2 not yet listed, counted at the
    finished durations plus 3 timeouts, at the boundary and just past it
  - pauses: a real job queued exactly 3 minutes (admitted) and 3 minutes 1
    second (refused); a real macOS job queued; a real macOS job running; 2
    and 3 real runs in progress
  - failing closed: an unknown run status counts as in flight; an unknown
    runner label counts as macOS; an unreadable sibling plan counts at the
    worst case of Decision 12
  - a state within every limit admits; `waiting` real runs are ignored
  - the daily limits' `detail` names UTC midnight as when they clear
- `test_actions_state.py`, in two parts. `GhActions`, with an in-process
  fake `GhRunner` keyed on the whole argv: pages until a short page;
  fetches jobs and in-flight siblings' workflow files at their head SHA;
  includes a real run created three days ago that appears only in the
  `in_progress` listing, and fetches its jobs; a failed read raises
  `GhRequestFailedError` naming the endpoint; for a full day of 24
  experiment runs and 3 active real runs it makes at most 40 requests, and
  fetches no jobs for an experiment run that finished before today.
  `actions_state_of`, on raw records directly: classifies runs per
  Decision 11 (a fork pull request whose head branch is `ci-experiment/...`
  is real; a push run of another workflow file on an attempt branch is
  real); maps labels to OS; excludes the gate's own run ID from siblings;
  pins which timestamps give a real run's last activity and a job's queued
  time; and fails closed per Decision 12 (an unknown status, an unknown
  label, an unreadable sibling plan), producing the `ActionsState`s the
  budget tests' fail-closed cases start from.
- `test_gate.py`: with a stubbed Actions API, a breaching state exits 1 with
  `::error` naming the limit; a guard breach exits 1 without reading the
  Actions API; a quiet state exits
  0; 23 earlier runs plus the gate's own run in the listing is admitted, and
  24 plus its own is refused; a failed `gh` request exits 1 with an
  `::error` titled `COULD_NOT_READ_GITHUB`, the endpoint in its message,
  which `GateReason.from_title` maps back to the fault.

#### 2. Production code

**Files**: `tasks/ci_experiment/budget.py`, `tasks/ci_experiment/gh.py`,
`tasks/ci_experiment/actions_state.py`, `tasks/ci_experiment/wall_clock.py`,
`tasks/ci_experiment/gate.py`, `tasks/ci_experiment/gate_reasons.py`,
`tasks/ci_experiment/refusals.py` (gains `GhRequestFailedError`)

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
- `gh.py`: the package's own `GhRunner` Protocol and `run_gh` (Decision 7),
  raising `GhRequestFailedError` naming the endpoint on failure.
- `gate_reasons.py` gains the `BudgetLimit` members and `GateFault`
  (Decision 19); `wall_clock.py` provides `utc_now`.
- `actions_state.py`: `GhActions(repository, run: GhRunner)` fetches and
  parses raw run and job records (`ActionsRecords`), paging explicitly;
  `actions_state_of(records, now)` classifies them into `ActionsState` per
  Decisions 11–12 as a pure function.
- `gate.py` now reads `GITHUB_REPOSITORY` and `GITHUB_RUN_ID`, runs the
  guard, then evaluates the budget with its own plan as the only planned run
  and the Actions state excluding itself.

#### 3. Refactor

Give each limit its own small method on `BudgetGate`; keep time arithmetic in
a `UtcDay` value.

### Success Criteria

#### Automated Verification

- [x] Budget, plan, adapter and gate tests pass:
      `mise run test:unit:tasks --filter "ci_experiment"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] With the user's `gh` login, running `GhActions` once from a Python
      shell against the real repository, through a `GhRunner` that records
      its argv, returns a plausible state (real runs present, no experiment
      runs), makes one `gh` call per page fetched, and shows how GitHub lists
      a real run's jobs still blocked on `needs` (confirming Decision 12's
      queued-time choice).

---

## Phase 5: Shared API-request record

### Overview

The rolling-hour count of the harness's own requests, shared by every
workspace on the machine.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_api_requests.py`,
`tests/unit/tasks/ci_experiment/conftest.py`

- `conftest.py`: an autouse fixture pointing `XDG_STATE_HOME` at a temporary
  directory.
- The record's path is
  `$XDG_STATE_HOME/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`,
  falling back to `~/.local/state`.
- With 999 recorded, one reservation succeeds; with 1,000, it raises
  `ApiRequestLimitReachedError` naming the API-request limit and when the
  oldest request leaves the hour, and records nothing.
- Requests older than one hour drop out exactly at the hour.
- Two processes, each from its own working directory, released together by a
  `multiprocessing.Barrier` and reserving 200 times each, leave exactly 400
  recorded; the same test with the lock bypassed loses updates (run once by
  hand to confirm it can fail).
- An unparseable record refuses every reservation with
  `ApiRequestRecordUnreadableError` naming the path, its last-modified
  time and the earliest safe deletion time an hour later.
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
        now: Callable[[], datetime] = utc_now,
    ) -> None: ...

    def reserve(self) -> None: ...

    def count(self) -> int: ...


class CountedGh:
    def __init__(self, record: ApiRequestRecord, run: GhRunner) -> None: ...

    def __call__(self, argv: list[str]) -> str: ...
```

`api_requests.py` is outside the gate's closure and may use
`tasks/shared/locking.py`'s `held_exclusive_flock`.

### Success Criteria

#### Automated Verification

- [x] Record tests pass:
      `mise run test:unit:tasks --filter "api_requests or github_repository"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] Running a reservation from two jj workspaces of this repository
      updates the same file under `~/.local/state/accelerator/ci-experiment/`.

---

## Phase 6: Push command for paired arms, top-ups and retries

### Overview

The restore-only path end to end: pre-check, attempt commits, pushes, and run
listing. With this phase on `main`, PP-1043 can run on ubuntu.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_push.py`,
`tests/unit/tasks/ci_experiment/test_runs.py`,
`tests/unit/tasks/ci_experiment/test_commands.py` (extended),
`tests/unit/tasks/ci_experiment/test_vcs.py`,
`tests/unit/tasks/test_mise.py`

- `test_push.py`, with Protocol fakes for the repository (`FakeRevisions`,
  `FakeAttemptBranches`), and the real `GhActions` over a real `CountedGh`
  over an in-process fake `GhRunner` keyed on the whole argv, with a real
  `ApiRequestRecord` in `tmp_path`:
  - one job, one OS, 5 repetitions: two attempts pushed together, one per
    arm, each workflow holding the gate and 5 repetitions of that job and
    nothing else; both pushed after a single pre-check that counted both
    planned runs; default `max-parallel` 2; the recorded count equals the
    fake runner's calls
  - the candidate's attempt carries the candidate's changed job step; the
    baseline's the original; the gate's pins come from the base
  - a guard violation in an arm's tree (for example another experiment
    workflow there) exits 1 naming the rule and pushes nothing
  - parametrised over every `BudgetLimit` and every `GuardRule`: a breaching
    state or workflow names the same limit or rule, exits 75 for a limit and
    1 for a rule, and pushes nothing
  - with recorded requests plus the pre-check's reaching exactly 1,000 it
    pushes, then, its run listing refused by the limit, releases the push
    lock and exits 0 saying the attempts were pushed and are pending and
    when the limit clears; one more and it exits 75 naming the API-request
    limit, pushing nothing
  - a paired push whose runs are never listed exits 75 with
    `RunNotFoundError` after 5 minutes of polling (fake time), leaving the
    pushed branches in place and the push lock free
  - a top-up (`--slug s --arm candidate --repetitions 7`) after attempts
    covering reps 1–5 (landed) and a rejected attempt covering 6–10 pushes
    attempt 3 with reps 11–12, restored from attempt 2's commit at
    `@origin`, and pushes nothing for the baseline; a top-up passing a
    conflicting `--job` is refused naming the field and the recorded value
  - re-running a completed paired experiment's first push pushes nothing
    and exits 0 naming the target, each arm's landed count and how to raise
    it; re-running a first push given `--base main@origin` after
    `main@origin` has moved is refused as a conflict on `base` (commit ids
    compared), printing the short form, which then succeeds, and the
    new-slug alternative; an interrupted `--arm candidate` top-up prints a
    short form carrying `--arm candidate`; the same
    command with `--base` naming the recorded commit by another revision
    expression is accepted; `--slug s --repetitions 7`
    with no `--arm` tops up both arms in one paired push
  - after a partial pair (baseline attempt 1 on `origin`, no candidate),
    re-running the first push pushes only the candidate's attempt 1, its
    revision taken from the baseline's `ExperimentRecord`
  - a short-form push (`--slug typo --repetitions 7`) for a slug with no
    attempts exits 1 with `UnknownSlugError`, naming the four fields a
    first push needs
  - refusals naming their cause and fix: base not on `main@origin`
    (suggesting `jj git fetch`); candidate not descending from base;
    candidate touching `tasks/ci_experiment/`, `pyproject.toml` or
    `uv.lock` (naming the land-on-`main`-first way out; a candidate
    changing only `mise.toml` is admitted); a top-up whose previous
    attempt's remote commit has a changed `tasks/ci_experiment/gate.py`
    (refused naming the path); base without
    `tasks/ci_experiment/gate.py`; base whose gate closure differs from the
    running harness (naming the slug-base workspace or new-slug way out),
    while a difference outside the closure is accepted; a publishing-chain
    job
  - the `publish` policy, parametrised: custom branch policies admitting
    only `main` admits the push; `protected_branches` instead, no policy,
    `main` plus another pattern, a wildcard pattern and a missing
    environment each refuse with `PublishPolicyLoosenedError`; a failed read
    refuses with `GhRequestFailedError`; none pushes
  - `push_attempts` raising `PartialPushError` with only the baseline's
    branch exits 75 naming the pushed arm and printing the short form that
    completes the pair
  - a second push command for the same slug, coordinated through a
    `threading.Event` rather than timing, reports that it is waiting for
    the push lock, takes it only after the first command's runs are listed,
    and reads the first command's attempts in its history, so it pushes
    nothing when the target is met; with the fake listing showing the
    first command's runs only after two polls, the second's pre-check
    counts them
  - an A/A request (base equal to candidate) pushes both arms
  - landed repetitions, with one attempt in each state: run in flight
    (landing); pushed 2 minutes ago with no run listed (pending, nothing
    re-pushed); pushed 6 minutes ago with no run (not landed); gate failed;
    run cancelled; run failed to start (not landed); gate succeeded and job
    under test failed (landed). The next attempt's rep range never reuses
    any of their numbers
  - `--dry-run` reads everything, pushes nothing, and prints each attempt it
    would push (branch, reps, planned macOS job-hours) and the headroom
    against every limit
- `test_runs.py`: `RunTracker.gate_reasons`, over a check-run
  annotations response fixture in the API's shape (other annotations
  beside the gate's, titles as member names), returns exactly the gate's
  `GateReason`s; a failed gate with no recognised annotation raises
  `GateFailedWithoutReasonError`; nine guard-rule annotations plus
  `MORE_REASONS` give the nine rules and the omitted count, and map to
  `AttemptRejectedError`; a rejected attempt maps to
  `AttemptRejectedTransientlyError` when every reason is transient and
  `AttemptRejectedError` otherwise.
- `test_commands.py`: `runs_with` prints one line per attempt
  (`<branch> reps <a>-<b> <run id or "no run yet"> <status> <conclusion>
  [<reason>]`, `no reason` for a gate that failed without one) and then
  each arm's landed repetitions, counting one request per attempt, one
  jobs listing per completed run whose conclusion is not success (which
  tells a failed gate from a failed job under test and gives the gate's
  job id), and one annotations read per rejected run;
  `push_with`, parametrised over every refusal class, exits 75 for each
  `TransientRefusalError` and 1 for each `ChangeRequiredError`, each message
  listing every reason; every task parameter has help text.
- `test_vcs.py`, with a hermetic real jj repository and a bare git
  `origin` (the `repositories.py` helpers): `push_attempts` creates one
  branch per arm whose commit's parent is the base and whose tree is the
  arm's plus `.github/workflows/ci-experiment.yml`; the caller's working copy
  is unchanged; the temporary workspace is forgotten and its directory
  removed, also when a jj command fails partway; when an `update` hook on
  the bare remote (which runs once per ref) rejects only the candidate's
  ref, `push_attempts` raises
  `PartialPushError` naming exactly the baseline's branch, and then
  `history(slug, baseline)` returns attempt 1; an attempt branch pushed to
  the bare remote from a second clone appears in `history` after its
  fetch; the temporary workspace is named
  `ci-experiment-<slug>-<arm>-<attempt>`, and a leftover workspace of that
  name is forgotten and replaced; every attempt
  commit carries the `ExperimentRecord`; amending the candidate after
  a push leaves the recorded attempts and remote branches unchanged and the
  candidate mutable; `history(slug, arm)` returns pushed attempts only, with
  their rep ranges and arm trees; `origin`, `file_at`, `workflows_at`,
  `is_on_main`, `descends_from` (reflexive: a commit descends from itself),
  `paths_changed` and `harness_at` (read at the revision, not the working
  copy, for a base whose `gate.py` differs from the working copy's) answer
  correctly, and two
  jj workspaces of one repository resolve the same `GitHubRepository`.
- `test_mise.py`: `ci-experiment:push` and `ci-experiment:runs` are reached
  by their own tasks and absent from the `check` and `default` closures,
  following the pin-guard test.

#### 2. Production code

**Files**: `tasks/ci_experiment/vcs.py`, `tasks/ci_experiment/history.py`,
`tasks/ci_experiment/admission.py`, `tasks/ci_experiment/push.py`,
`tasks/ci_experiment/publish_policy.py`, `tasks/ci_experiment/runs.py`,
`tasks/ci_experiment/push_lock.py`, `tasks/ci_experiment/progress.py`,
`tasks/ci_experiment/schedule.py`,
`tasks/ci_experiment/commands.py`, `mise.toml`, `tasks/README.md`

```python
class Revisions(Protocol):
    def origin(self) -> GitHubRepository: ...
    def file_at(self, revision: str, path: str) -> str | None: ...
    def workflows_at(self, revision: str) -> dict[str, str]: ...
    def harness_at(self, revision: str) -> dict[str, str]: ...
    def is_on_main(self, revision: str) -> bool: ...
    def descends_from(self, revision: str, ancestor: str) -> bool: ...
    def paths_changed(self, base: str, revision: str) -> list[str]: ...


class AttemptBranches(Protocol):
    def history(self, slug: str, arm: Arm) -> PushedAttempts: ...
    def push_attempts(self, attempts: Sequence[AttemptCommit]) -> None: ...
```

- `JjExperimentRepository` implements both per Decision 15, with jj argv
  built only inside it.
- `history.py`: `PushedAttempts` (attempts with branch, rep range, arm
  tree, job, OSes, timeout, cache policy, `ExperimentRecord` and push
  time), `ArmHistory` as the pure join of `PushedAttempts` with
  `RunTracker`'s conclusions, landed repetitions, and the next attempt's
  design toward the target (Decision 16).
- `runs.py`: `RunTracker` (`run_for`, `run_status`, `gate_reasons`), outside
  the gate closure.
- `schedule.py`: `RunWaiter.wait_until_listed`, the one owner of the
  30-second polling interval and the 5-minute not-found deadline, used by
  the push step under the lock (extended in Phase 7).
- `push_lock.py`: the per-repository push lock of Decision 20.
- `admission.py`: the guard over every experiment workflow in each attempt
  tree, the trust-boundary refusals of Decision 7, the `publish` policy
  check and the budget pre-check with every planned run.
- `push.py`: `ExperimentRequest`, `ExperimentPorts`, the push step of
  Decision 20 (history, design, generation, admission, pushing and run
  listing, all under the push lock, which is taken only there), and
  `push_experiment(request, ports)` running one push step.
- `commands.py`: `push` and `runs` tasks over `push_with(...)` and
  `runs_with(...)`, composing `CountedGh`, `GhActions` and
  `JjExperimentRepository` from `os.environ` and the wall clock at the task
  edge only.
- `mise.toml`: `ci-experiment:push` and `ci-experiment:runs` per the
  networked-operator form.
- `tasks/README.md`: a "The ci-experiment namespace" section — what each
  command does, that pushes use the user's SSH key and `gh` login, that
  agents drive experiments only through `ci-experiment:push`, the budget,
  the request record's location, transient (exit 75) versus change (exit 1)
  refusals, `--repetitions` as a per-arm target and re-running to resume,
  why the gate runs from a copy of its package rather than as
  `tasks.ci_experiment.gate`, running
  an alternating macOS push in the background, that a plain `jj git fetch`
  imports attempt branches (harmless, since they sit on `main` commits), an
  emergency stop (first stop whatever agent or loop drives pushes, since a
  cancelled attempt has not landed and the next push re-pushes it; then
  stop any background `ci-experiment:push`, then `gh run list` filtered on
  `ci-experiment/` branches piped to `gh run cancel`; a cancelled run also
  stops an alternating push), recovery (a resumed push replaces the
  `ci-experiment-*` workspace a killed push left, and any others can be
  removed with `jj workspace forget`; delete an
  unreadable request record only once an hour has passed since the last
  harness request), and that the networked commands are kept out of
  `check` and `default`.

#### 3. Refactor

Keep `push_experiment` a short composition of history, design, admission and
pushing; keep each refusal's message built in its error class.

### Success Criteria

#### Automated Verification

- [x] Push, command, vcs and mise tests pass:
      `mise run test:unit:tasks --filter "ci_experiment or test_mise"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] `mise run ci-experiment:push -- --help` documents every flag.
- [x] The check-run annotations of a past failed `main.yml` job that
      reported through `workflow_annotations.py`, read with `gh api`, keep
      the annotation's title, and their shape matches `test_runs.py`'s
      fixture.
- [x] `ci-experiment:push --dry-run` against the real repository, with a base
      commit that predates this work, refuses naming the missing gate
      module, pushes nothing, and its requests appear in the record. (It
      refuses before any request, per D52; recording was confirmed by
      reading the `publish` policy through the live `CountedGh`.)

---

## Phase 7: macOS alternation

### Overview

Under the one-macOS-job limit, or when a paired plan would not fit the day's
macOS hours, push single-repetition attempts alternating the arms, each after
the previous one's run has finished.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_schedule.py`,
`tests/unit/tasks/ci_experiment/test_push.py` (extended)

- A macOS experiment of 5 repetitions per arm with a 15-minute timeout,
  outside off-peak, against a fake Actions API that reports each run in
  progress for two polls then completed: 10 single-repetition attempts
  pushed, baseline then candidate alternating, reps 1–5 per arm, each pushed
  only after the previous run completed, with a `FakeClock` recording the
  30-second polling interval; the schedule and each attempt are printed.
- Off-peak, with a 15-minute timeout and the day's macOS hours free, the same
  request pairs the arms with `max-parallel` 1 each; with the default
  60-minute timeout (10 planned hours) it alternates instead.
- A request naming macOS and ubuntu chooses its schedule by the macOS rule.
- A run absent for one poll after its push is waited for; a run absent for 5
  minutes exits 75 with `RunNotFoundError`; a run still in progress past its
  plan's duration plus 30 minutes exits 75 with `RunOverdueError`,
  naming the run and saying to wait for or cancel it (for a two-OS,
  5-repetition plan at `max-parallel` 1 the duration counts 10 jobs); both leave
  earlier
  attempts' branches in place.
- An attempt whose run completes with its gate failed stops the command,
  naming the gate's reasons and each arm's landed repetitions, with exit 75
  when the gate named only a budget limit, `COULD_NOT_READ_GITHUB` or no
  reason at all, and 1 when it named a guard rule; re-running the same push
  (target 5) after baseline reps 1–3
  and candidate reps 1–2 landed and candidate rep 3 rejected pushes
  candidate rep 4, then baseline rep 4, candidate rep 5, baseline rep 5,
  candidate rep 6, and stops.
- One fake time source advances both the `FakeClock` and the wall clock.
  With the record seeded near 1,000 and runs that stay in progress, every
  poll is added to the record; when
  the next poll would pass 1,000 the command exits 75 naming the API-request
  limit, pushes no further attempt, and leaves earlier attempts' branches in
  place.
- An attempt whose run is cancelled stops the command with
  `RunCancelledError` (exit 1), pushing nothing further.
- Resuming while the slug's last attempt is still in progress yields
  `AwaitingRuns`, waits for that run to complete, polling as above, before
  pushing the next attempt, and refuses nothing, also off-peak when a pair
  would otherwise be chosen; a `--dry-run` in the same state returns at
  once, naming the run it would wait for; resuming behind an
  in-flight paired attempt of 5 repetitions at `max-parallel` 1 waits past
  a single job's timeout without `RunOverdueError`; an awaited run that
  completes with its gate failed stops the command as a rejected
  alternating attempt does.
- A one-arm ubuntu top-up and a partial-pair completion each yield
  `PushedPaired` and return once their runs are listed, without waiting
  for them to finish.
- While the command waits for an attempt's run to complete, the push lock is
  free: the fake clock's sleep hook acquires it without blocking.
- A pre-check breach before a later attempt exits 75 naming the limit, with
  earlier attempts left running.
- An attempt's post-push run listing refused by the API-request limit,
  with attempts still to push, exits 75 naming the limit and when it
  clears, with the push lock free.
- A first push step that, from the state it read, can only push a single
  attempt pushes one; when the off-peak window opens before the next step,
  that step pairs the remaining repetitions and the command stops after
  it. A step whose state no longer fits a pair pushes a single attempt
  instead of refusing.

#### 2. Production code

**Files**: `tasks/ci_experiment/schedule.py`, `tasks/ci_experiment/push.py`,
`tasks/ci_experiment/progress.py`

`schedule.py` gains the pure `schedule_policy(history, state, design)`
choosing among Decision 17's outcomes; `RunWaiter` takes Phase 6's `RunTracker`
and polls through an
injected `Clock`
(`tasks/shared/clock.py`), gaining `wait_until_complete` beside Phase 6's
`wait_until_listed`. The push step returns the outcomes of Decision 17;
`push_experiment` becomes the loop of
Decision 17, unaware of the lock, reporting the schedule and each attempt
through `Progress`. `test_schedule.py` drives `schedule_policy` directly on
each limit and boundary as well as through the loop.

### Success Criteria

#### Automated Verification

- [x] Schedule and push tests pass:
      `mise run test:unit:tasks --filter "test_schedule or test_push"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] Reading `push_experiment`'s loop, consecutive pushes alternate while
      both arms are below target, and every push follows a completed status
      read.

---

## Phase 8: Quota command and opt-in saving

### Overview

Trim the experiments' cache prefix to 20 × 10^9 bytes, and let an experiment
opt in to saving under its own prefix.

### Changes Required

#### 1. Tests first

**Files**: `tests/unit/tasks/ci_experiment/test_cache_quota.py`,
`tests/unit/tasks/ci_experiment/test_generator.py` (extended),
`tests/unit/tasks/ci_experiment/test_push.py` (extended),
`tests/unit/tasks/test_mise.py` (extended)

- `entries_to_evict`: over 20 GB, the least recently used go first until the
  total is within 20 × 10^9; at exactly 20 × 10^9 nothing; equal last use,
  oldest created first; entries outside `ci-experiment-` are never chosen
  even if listed.
- `GhExperimentCaches` with an in-process fake `GhRunner` keyed on the whole
  argv: lists
  `repos/<r>/actions/caches?key=ci-experiment-&per_page=100&page=<n>` until a
  short page, deletes by id through `gh api repos/<r>/actions/caches/<id> -X
  DELETE`, and, when one deletion answers 404, still deletes the rest; each
  page and deletion is one counted request.
- `quota` command: prints what it deleted, the slugs that lost entries
  (so the ledger can record an eviction that touched a running experiment)
  and the prefix's total after;
  `--dry-run` prints what it would delete and deletes nothing.
- Generator with `CachePolicy.SAVE_UNDER_PREFIX`, for every supported job,
  OS and arm: every cache step saves under `ci-experiment-<slug>-<arm>-…` per
  Decision 4, the workflow passes the guard, baseline and candidate prefixes
  differ, and `default_max_parallel` gives 1 for saving; the restore-only
  default is unchanged.
- Push with `--save-caches` and a faked listing over 20 GB trims after
  every admission check has passed, as the last step before pushing; a
  saving push refused by a budget limit, and a saving `--dry-run`, make no
  DELETE request (the dry run reports what it would trim); a restore-only
  push makes no quota request.
- `test_mise.py`: `ci-experiment:quota` is absent from the `check` and
  `default` closures.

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

`ci-experiment:quota` is added to `mise.toml` and the README section, which
also states Decision 4's per-attempt saving semantics.

### Success Criteria

#### Automated Verification

- [x] Quota, generator, push and mise tests pass:
      `mise run test:unit:tasks --filter "ci_experiment or test_mise"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full local CI mirror passes: `mise run`

#### Manual Verification

- [x] `mise run ci-experiment:quota -- --dry-run` against the real repository
      lists the prefix (expected empty), deletes nothing, and records its
      requests.

---

## Phase 9: Live verification and the A/A iteration (post-merge, PP-1043's agent)

### Overview

Not part of this item's pull request. Run by the agent running PP-1043, as
its first step, once both preconditions hold: this item's pull request has
merged to `main`, and the confirming prerelease after PR #301 has completed.
Every push goes through `ci-experiment:push` except the two deliberate direct
pushes below, which use `jj git push --named` to an attempt branch of an
ubuntu-only job with `max-parallel` 1 and a fresh slug. Nothing here merges,
pushes to `main`, approves an environment or runs a release job.

### Owners and moments

| Live check | Owner | Moment |
|---|---|---|
| Steps 1–7, 9 | PP-1043's agent | After merge and the confirming prerelease, before PP-1043's first experiment |
| Step 8 (direct push during a real macOS job) | PP-1043's agent | The first time, after merge, that a pull-request run has a macOS job queued or running (PP-1043's own pull request qualifies) |
| Step 10 (opt-in saving) | PP-1043's agent if the Actions budget has been raised; otherwise the first of PP-1017, PP-1016 and PP-1028 to opt in to saving | As for steps 1–7, or that item's first saving experiment |
| A/A comparison and decision | PP-1043's agent | Once PP-1020 can produce the comparison (already in the work item) |

### Steps

1. **A/A on ubuntu.** Pick a `main` commit containing the harness as base and
   candidate. Before pushing, confirm with `gh cache list --ref
   refs/heads/main --key v0-rust` that `check-cli` has a `main` entry
   matching its current key. Run `mise run ci-experiment:push -- --slug
   aa-check-cli --base <c> --candidate <c> --job check-cli --os
   ubuntu-latest` (5 repetitions, `max-parallel` 2).
   The first live attempt (runs 50765005041 and 50765005104) failed closed:
   each gate job stopped at "Run the experiment gate" with `uv: command not
   found`, so every repetition was skipped. The gate's `mise.toml` was
   outside the only directory mise trusted, under an unpinned mise (D90);
   `runs` reported the crash as "no reason" (D91).
   The second live attempt (runs 50794145018 and 50794144508) failed the
   same way: the pinned mise downloaded and passed its checksum, but
   `mise install` reported every tool installed and `mise ls` listed none.
   The action wrote its `mise_toml` input into the checkout, not the gate's
   directory where it ran mise, so the gate now writes its own tool config
   and installs from it (D96).
   The second attempt, after PR #320 (slug `aa2-check-cli`, base and
   candidate `6646e813`, runs 50794145018 baseline and 50794144508
   candidate, pushed 2026-12-21T11:47:57Z) also failed closed: both gate
   jobs stopped at "Run the experiment gate" with `uv: command not found`
   (exit 127), every repetition was skipped, `runs` reported `NO_VERDICT`
   for both, and neither attempt's ref has a cache entry. mise 2026.10.8
   was downloaded with its checksum, but `mise install` reported "all tools
   are installed" and `mise ls` listed nothing. The pinned mise-action
   (`e6a8b39`) writes `mise_toml` to `mise.toml` relative to the process's
   working directory, the checkout (`writeFile('mise.toml', toml)` in
   `src/index.ts`), not to `working_directory`, so the gate directory
   `/home/runner/work/_temp/gate` that mise runs in and trusts holds no
   `mise.toml`. Steps 2–7 and 9 were not run.
   The third attempt, after PR #322 (slug `aa3-check-cli`, base and
   candidate `7b7fb0f6`, runs 50869219661 baseline and 50869223385
   candidate), ran end to end; steps 1–7 and 9 are recorded in the
   ledger's `aa3-check-cli` iteration (D98, D99).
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
5. **Top-up.** `ci-experiment:push -- --slug aa-check-cli --arm candidate
   --repetitions 6` pushes attempt 2 with rep 6; the baseline is not re-run.
6. **Changed step.** A 1-repetition experiment on `check-build-system` whose
   candidate adds a marker step to that job in `main.yml`: the candidate's
   log shows the marker, the baseline's does not.
7. **Direct push with `actions: write`.** Generate a workflow, grant
   `actions: write` to the job under test, push it directly: the gate job
   fails naming the cache-write rule and every repetition is skipped, and
   `RunTracker.gate_reasons`, run on that run from a Python shell, returns
   the cache-write rule (confirming the real annotations parse).
8. **Direct push during a real macOS job.** While a pull-request run has a
   macOS job queued or running, push a generated attempt directly: the gate
   fails naming the real-macOS pause and every repetition is skipped, and
   `RunTracker.gate_reasons` returns that limit.
9. **Ledger.** Record the A/A run IDs per arm, and steps 2–7's observations
   with their run IDs, as the ledger's first iteration, decision pending
   PP-1020's comparison. Step 8's observation and run ID are added to that
   entry when step 8 runs, which may be later; PP-1015 stays open until
   they are.
10. **Opt-in saving (conditional).** Only if the user has raised the Actions
    budget: a saving experiment's entries all carry `ci-experiment-` keys,
    then `ci-experiment:quota` leaves the prefix within 20 GB. Otherwise
    record in the ledger that this live check moves to the first of PP-1017,
    PP-1016 and PP-1028 to opt in to saving. With the repository's caches
    at about 236 GB of the 250 GB limit, a saving push is refused (D89)
    until PP-1017, or another tidy-up, frees at least 20 GB.

### Success Criteria

#### Automated Verification

- [ ] Full local CI mirror passes after the ledger entry: `mise run`
      Not yet run after the `aa3-check-cli` entry, which changes only
      `meta/`.

#### Manual Verification

- [ ] Steps 1–9 each observed as described, with run IDs noted in the
      ledger entry. Steps 1–7 and 9 are; step 8 waits for a pull-request
      run with a macOS job queued or running.
- [x] Step 10 done, or its deferral recorded.
- [ ] PP-1015 moved to done.

---

## Testing Strategy

### Unit Tests

- Guard: per-rule breakages each naming their expected rules; compliant
  fixture; restore-only forms; identification by trigger, in every `on:` and
  filter form; gate-bypass forms; secret references anywhere; additions to a
  pipeline fixture caught with no guard change; the gate's import closure.
- Generator: supported and refused sets; guard-clean and actionlint-clean
  output for every supported job and OS; cache key inputs and other steps
  equal `main.yml`'s; no mutation of the input; naming, timeouts,
  permissions, CPU report, rep ranges read back.
- Budget: every limit at and just past its boundary, UTC midnight, queued
  siblings' `max-parallel` and planned macOS hours, failing closed.
- Request record: rolling hour, exact limit, concurrent processes behind a
  barrier, unreadable record.
- Push: paired, top-up from history, conflicting flags, retry numbering,
  every refusal, parity with every limit and rule, counting through the real
  composition, API limit at and past 1,000 (including after the push),
  partial push, push-lock serialisation of one slug, unknown slug, dry run,
  macOS alternation, polling bounds, rejected alternating attempts, gate
  reasons read from check-run annotations, resumption, saving with quota.
- Quota: eviction order, exact quota, ties, prefix isolation, a 404 during
  deletion, dry run.

### Integration Tests

- `test_vcs.py` with real jj and a bare git remote.
- The gate module run as a subprocess from a copy of its package.
- actionlint over every generated workflow.

### Manual Testing Steps

1. `ci-experiment:generate` output reads as intended.
2. The live steps of Phase 9, after merge.

## Performance Considerations

- The gate job adds about a minute per run (checkout, uv and Python install,
  a few API pages) and contributes nothing to concurrency. Each gate makes at
  most about 40 requests with the repository's `GITHUB_TOKEN`, whose hourly
  limit the real pipeline shares; with at most 24 experiment runs a day this
  stays a small share of it.
- A pre-check costs roughly 3 listing pages plus one jobs request per active
  real run and per experiment run in the window, one contents request per
  in-flight sibling, two for the `publish` policy, and a few for the slug's
  history: tens of requests against a 1,000-an-hour budget.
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
- Workflow helpers: `tests/unit/tasks/test_workflows.py:43-168, 826-836`,
  `tests/unit/tasks/workflow_model.py`
- gh adapter: `tasks/shared/github_actions_cache.py:23-98`
- Annotations: `tasks/shared/workflow_annotations.py`
- Module CLI precedent: `tasks/shared/cache_pins.py:196-213`
- Domain package precedent: `tasks/eval/`
- Locks: `tasks/shared/locking.py:128-135`
- Networked-task exclusion: `tests/unit/tasks/test_mise.py:335-359`
- jj test repositories: `tests/unit/tasks/shared/build_measurement/repositories.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A workflow the guard cannot read is its own rule, `CANNOT_BE_READ`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - report an unreadable file under `BYPASSES_THE_GATE`
  - let the load error escape the guard
- **Why**: Decision 8a makes an unloadable or unclassifiable workflow a
  finding, but none of the plan's eight rules describes it, and a closed
  `GateReason` vocabulary needs a member to title its annotation with.
  Malformed `on:` and a non-mapping `jobs:` count as unclassifiable.
- **Cost**: `GateReason` (Phase 2) gains a ninth guard member.
- **Enforced at**:
  - `tasks/ci_experiment/guard.py` — `CANNOT_BE_READ = "cannot be read or classified as a workflow"`
  - `tasks/ci_experiment/workflow.py` — `def _require_a_readable_shape(document: Document) -> None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_a_workflow_that_cannot_be_read_is_a_finding_naming_it`

### D2: `guard_workflows(directory, branch)` is the guard's directory entry point

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: make `experiment_workflows` also return unreadable files
- **Why**: `experiment_workflows` keeps the plan's signature, returning only
  workflows it could load; the gate needs one call that also reports files
  it could not load and guards every experiment workflow against the
  directory's own `main.yml`. An unreadable or missing `main.yml` is a
  finding and stops the guard, since no workflow can be judged without it.
- **Cost**: two functions walk the directory.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `def guard_workflows(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_an_unreadable_pipeline_is_a_finding_naming_it`

### D3: Experiment workflows are identified by what could start them

- **Decided in**: plan
- **Status**: active
- **Alternatives**: identify them by file name
- **Why**: Decision 8; a candidate that widens `main.yml`'s push trigger is
  guarded, and fails for lacking the gate.
- **Cost**: GitHub's filter-pattern rules are re-implemented in
  `pattern_matches`.
- **Enforced at**:
  - `tasks/ci_experiment/guard.py` — `def is_experiment_workflow(`
  - `tasks/ci_experiment/branches.py` — `def push_filter_admits(triggers: object, branch: str) -> bool:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_workflows_triggered_by_the_attempt_branch_are_experiment_workflows`

### D4: The gate rule compares the whole gate job with the canonical one

- **Decided in**: plan
- **Status**: superseded by D92
- **Alternatives**: check a list of known bypasses
- **Why**: Decision 8a; any change to the gate job, beyond its checkout and
  mise-action refs moving to another full commit SHA of the same action,
  is a bypass.
- **Cost**: a deliberate change to the gate job changes
  `canonical_gate_job` and every compliant fixture together.
- **Enforced at**:
  - `tasks/ci_experiment/guard.py` — `_FULL_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")`
  - `tasks/ci_experiment/guard.py` — `def _with_tolerated_pin(step: object, canonical: Mapping[str, Any]) -> object:`
  - `tasks/ci_experiment/gate_job.py` — `def canonical_gate_job(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`

### D5: Workflow-level grants are judged as well as each job's effective permissions

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: judge only each job's effective permissions (Decision 9)
- **Why**: a workflow-level `write-all` is overridden by every job that
  declares its own permissions, yet it still grants a job added later; the
  plan's `write-all`-at-workflow-level breakage expects all three rules. An
  absent workflow-level block is judged only through the jobs that inherit
  it, so the repository default counts once, under the cache-write rule.
- **Cost**: a workflow-level grant no job uses is still refused.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `if not workflow.permissions.is_repository_default:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`

### D6: One `CACHE_ACTIONS` table, and a broad test for cache steps

- **Decided in**: plan
- **Status**: active
- **Alternatives**: recognise only the three cache actions `main.yml` uses
- **Why**: Decision 5; an unlisted caching action fails closed.
- **Cost**: an action whose owner, repository or an input name contains
  `cache` is refused until it is added to the table.
- **Enforced at**:
  - `tasks/ci_experiment/cache_actions.py` — `CACHE_ACTIONS: Mapping[str, CacheAction] = {`
  - `tasks/ci_experiment/cache_actions.py` — `def is_cache_step(step: Step) -> bool:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_compliant_variant_breaks_no_rule`

### D7: Secrets are looked for in expressions and `if:` conditions only

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: look for the word `secrets` in every string
- **Why**: only an expression can read a secret; prose in a `run:` script
  that mentions secrets must not fail a job copied from `main.yml`. A job's
  `secrets:` key is refused separately.
- **Cost**: none known; `if:` values are implicit expressions and are
  scanned whole.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `_SECRET_OTHER_THAN_THE_JOB_TOKEN = re.compile(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`

### D8: The `on` key is dumped plain by tagging it as YAML 1.1's boolean

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - dump the quoted string `'on'`
  - drop the boolean resolver from the dumper, which would also write
    string values such as `"off"` plain and so change them on reload
- **Why**: the workflow model holds the key as the string `on`; only the
  top-level key is written plain, and loading reads it back as `True`,
  which the model normalises.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/workflow.py` — `return dumper.represent_scalar("tag:yaml.org,2002:bool", TRIGGERS_KEY)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_workflow.py::test_dumping_writes_the_trigger_key_as_on`

### D9: A slug is lower-case words joined by single hyphens

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: allow underscores, dots or upper case
- **Why**: the slug appears in branch names, cache key prefixes and job
  names; one narrow pattern is safe in all three.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/branches.py` — `SLUG_PATTERN = "[a-z0-9]+(-[a-z0-9]+)*"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_branches.py::test_a_bad_slug_is_rejected_naming_the_allowed_pattern`

### D10: Release commands are recognised in `run:` text

- **Decided in**: plan
- **Status**: active
- **Alternatives**: recognise release actions by name
- **Why**: `main.yml` releases through `mise run (pre)release:*`; `gh
  release`, `git tag` and `git push` (including `jj git push`) are the
  other ways a step could release or tag.
- **Cost**: a step that releases through another tool is caught only by
  the permission and publishing-chain checks.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `_RELEASE_COMMAND = re.compile(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`

### D11: Malformed branch parts are refusals that need a change

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep them as plain `ValueError`s and translate each one
  in every command
- **Why**: `generate` (and later `push`) takes the slug, arm and attempt from
  the operator, so a bad one must leave through the same refusal-to-exit
  translation as every other refusal; the gate reads them the same way.
- **Cost**: `branches.py` imports `refusals.py`, both inside the closure.
- **Enforced at**: `tasks/ci_experiment/branches.py` — `class InvalidSlugError(ChangeRequiredError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_branches.py::test_a_malformed_branch_is_a_refusal_that_needs_a_change`

### D12: A job is supported when it can be repeated on its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a hand-kept list of supported job ids
- **Why**: Decision 2; a job with `needs:`, an artifact action or a matrix
  axis other than `os` cannot be repeated alone. An artifact action is one
  whose name contains `artifact`.
- **Cost**: a new `main.yml` job is supported or refused by its shape; the
  test pinning the 13 ids makes that deliberate.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `def _why_it_cannot_repeat_alone(job: Job) -> str | None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_the_supported_jobs_are_those_with_no_upstream_or_hand_off`

### D13: A publishing-chain refusal names the publishing job reached through `needs`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: name only the job refused
- **Why**: Decision 2; the operator sees why a job such as `build-docs`
  is in the chain (it needs `release`, which deploys to `publish`).
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/publishing.py` — `def publisher_reached_by(pipeline: Workflow, job_id: str) -> str | None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_publishing_job_is_refused_naming_the_publisher_it_reaches`

### D14: Each cache action's restore-only form lives in `CACHE_ACTIONS`; `actions/cache/save` has none

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - drop an `actions/cache/save` step from the generated job
  - keep the rewrite rules in the generator
- **Why**: Decision 5 puts every cache step fact in one table. Dropping a
  save step would silently change the job measured, so a step with no
  restore-only form is refused with `UnsupportedCacheStepError`, as an
  unlisted caching action is.
- **Cost**: a job that saves through `actions/cache/save` cannot be tested
  until its saving form is supported.
- **Enforced at**:
  - `tasks/ci_experiment/cache_actions.py` — `"actions/cache/save": CacheAction(key_inputs=("key",), restore_only=None),`
  - `tasks/ci_experiment/generator.py` — `raise UnsupportedCacheStepError(job_id, step)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_cache_step_with_no_restore_only_form_is_refused_naming_it`

### D15: A job with no `os` matrix runs on its `runs-on` as its only OS

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse jobs without an `os` axis
- **Why**: most supported jobs run on `ubuntu-latest` without a matrix; the
  job name needs `matrix.os`, so the generator adds the axis with that one
  value and keeps `runs-on` as `main.yml` wrote it.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `return (str(job.definition.get("runs-on")),)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_the_matrix_runs_mains_own_os_strings`

### D16: The CPU-count step goes after the mise-action step, or nowhere

- **Decided in**: implementation
- **Status**: superseded by D75
- **Alternatives**: append it as the job's first or last step
- **Why**: `mise run host:cpu-counts` needs mise installed; every supported
  job installs it through mise-action. A job that already reports its CPU
  counts keeps its own step and gains none.
- **Cost**: a future job without mise-action would report no CPU counts.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `if tools_installed is not None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_lacking_the_cpu_counts_reports_them_after_installing_tools`

### D17: A gate run on anything but an attempt branch is rejected under the trigger rule

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a new gate fault for an unparseable branch
- **Why**: such a run was started by a push the workflow should not admit,
  which is what `TRIGGERS_BEYOND_EXPERIMENT_PUSHES` says, and the closed
  vocabulary needs no new member.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/gate.py` — `GateReason(GuardRule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_rejects_a_run_on_anything_but_an_attempt_branch`

### D18: `GateFault` arrives with `MORE_REASONS` alone, which never decides the exit code

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a separate "carries weight" property beside
  `is_transient`
- **Why**: Decision 19 needs `MORE_REASONS` from the first rendering of more
  than ten reasons; counting every reason that is not a guard rule as
  transient leaves the exit code to the reasons shown.
- **Cost**: `is_transient` is true for `MORE_REASONS`, which is not itself a
  wait-and-retry reason.
- **Enforced at**: `tasks/ci_experiment/gate_reasons.py` — `return not isinstance(self.member, GuardRule)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_annotations.py::test_more_reasons_never_decides_whether_waiting_would_help`

### D19: Guard rules are annotated first, and the tenth annotation counts the rest

- **Decided in**: plan
- **Status**: active
- **Alternatives**: annotate in the order found and let GitHub drop the rest
- **Why**: Decision 19; GitHub keeps ten error annotations per step.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/gate_reasons.py` — `kept = MAXIMUM_ANNOTATIONS - 1`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_annotations.py::test_reasons_past_what_github_keeps_are_counted_in_the_last`

### D20: `GATE_JOB_ID` lives with the canonical gate job

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep it in `guard.py`, as Phase 1 placed it
- **Why**: `run_plan.py` must skip the gate job without importing the guard;
  `guard.py` re-exports the name.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `GATE_JOB_ID = "experiment-gate"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_run_plan.py::test_the_gate_job_adds_nothing_to_the_plan`

### D21: The gate prints its annotations straight to its step's log

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: write them to the job's annotations file, as
  `tasks/shared/workflow_annotations.py` does
- **Why**: the gate step runs `uv run` directly, not through mise, so its
  lines are not prefixed and become annotations where they are printed.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/gate.py` — `print(annotation.workflow_command(), end="", flush=True)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_steps_reject_a_violating_checkout`

### D22: The gate-step test runs uv offline in one environment shared by its cases

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let each case build `.venv` in its own gate directory
- **Why**: the build group is large; `UV_PROJECT_ENVIRONMENT` points both
  cases at one module-scoped environment, installed from the cache the
  suite's own environment came from (`UV_OFFLINE=1`).
- **Cost**: the test does not see uv create `.venv` inside the gate
  directory, as it does on a runner.
- **Enforced at**: `tests/unit/tasks/ci_experiment/test_gate.py` — `"UV_PROJECT_ENVIRONMENT": str(gate_environment),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_steps_admit_a_compliant_checkout_in_a_quiet_state`

### D23: `generate` requires `--os` and refuses non-numeric numbers itself

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: default to every OS the job runs on
- **Why**: a first `push` requires `--os` (Decision 16), so `generate` asks
  for the same; invoke passes untyped options as strings, so each number is
  parsed with a refusal naming its option.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/commands.py` — `raise Exit("pass --os at least once", code=EXIT_CHANGE_REQUIRED)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_generation_exits_1_naming_the_cause`

### D24: The ledger is undated, has no frontmatter and opens with its templates

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a dated, frontmatter-validated corpus document type
- **Why**: Decision 21; it is appended to throughout PP-1014, and
  `meta/measurements/` is unvalidated, so a typed link to it would dangle.
- **Cost**: nothing validates the ledger's shape but its unit test.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `# PP-1014 experiment ledger`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_records_follow_the_templates_in_a_section_per_kind`

### D25: A template's fields are its fenced block's bold-named bullets, in order

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: check only that each field name appears somewhere in
  the template
- **Why**: every agent must record the same fields, so the test pins each
  kind's field list exactly, in the Requirements' order. Each template is a
  `### <kind>` heading over a fenced `markdown` block whose entry heading is
  `####`, so a copied entry sits one level under its record section.
  The Iteration template's field for the loop is "Loop or stage", and the
  gate change's replacement is "Replaced by".
- **Cost**: renaming or reordering a field changes the test with it.
- **Enforced at**:
  - `tests/unit/tasks/test_experiment_ledger.py` — `_FIELD = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:", re.MULTILINE)`
  - `meta/measurements/PP-1014-experiment-ledger.md` — `- **Baseline tests its replacements cover**: <the baseline tests the`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_each_template_names_the_fields_of_its_kind`

### D26: The budget is a pure function of the Actions state, with its numbers in `Budget`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: evaluate each limit against live `gh` answers
- **Why**: every limit can then be tested at and just past its boundary
  on a simulated state and a fixed `now`; the gate and the push command's
  pre-check apply the same function.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/budget.py` — `EPIC_BUDGET = Budget()`
  - `tasks/ci_experiment/wall_clock.py` — `class UtcDay:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_budget.py::test_a_state_within_every_limit_admits`

### D27: Runs and jobs are classified by a pure `actions_state_of`, failing closed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: classify while fetching, in `GhActions`
- **Why**: Decisions 11 and 12; an unknown run status is in flight, an
  unknown runner label is macOS, and an unreadable sibling plan counts at
  the worst case.
- **Cost**: `RunRecord` holds the classification `GhActions` also needs to
  choose which jobs and workflows to fetch.
- **Enforced at**: `tasks/ci_experiment/actions_state.py` — `def actions_state_of(records: ActionsRecords, now: datetime) -> ActionsState:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_runs_are_experiment_runs_only_when_an_attempt_push_started_them`

### D28: A real job's queued time runs from its `created_at`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: from the run's start
- **Why**: Phase 4's manual check showed GitHub lists no job still blocked
  on `needs`; a job appears, with `created_at` set, when its needs are met
  (smoke jobs created when the assembly finished, `CI passed` when the last
  input finished).
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/budget.py` — `waits = [now - job.created_at for job in _real_jobs_queued(state)]`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_budget.py::test_a_real_job_queued_over_three_minutes_pauses_experiments`

### D29: An in-flight sibling occupies its whole plan's parallelism

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count only its unfinished jobs, capped by
  `max-parallel`
- **Why**: a sibling's jobs under test are not listed until its gate
  finishes, so its listed jobs say little about what it will run; the plan
  always says at least as much.
- **Cost**: a sibling near its end holds back a run that would fit.
- **Enforced at**: `tasks/ci_experiment/budget.py` — `run.plan_or_worst_case.macos_contribution`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_five_experiment_jobs_run_at_once`

### D30: A real run is active now while running, else when it was last updated; `waiting` is not running

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat a `waiting` run as active
- **Why**: a release run waits on the `publish` approval for hours; counting
  it would keep the pipeline at peak forever. Waiting jobs likewise hold no
  runner and neither queue nor run.
- **Cost**: a job of a `waiting` run that is itself queued or running still
  pauses experiments, but does not keep the pipeline at peak.
- **Enforced at**: `tasks/ci_experiment/actions_state.py` — `last_active=now if run.is_running else run.updated_at,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_real_run_was_last_active_now_if_running_else_when_last_updated`

### D31: An unknown job status counts as queued, and an unknown real run status as in progress

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count unknown statuses as finished
- **Why**: Decision 12 fails closed for runs and labels; a queued job is
  the strictest phase (it can breach both real-run pauses), and an unknown
  real run may be one of the three that pause experiments.
- **Cost**: a status GitHub adds later pauses experiments until it is
  classified.
- **Enforced at**:
  - `tasks/ci_experiment/actions_state.py` — `return cls.QUEUED`
  - `tasks/ci_experiment/actions_state.py` — `self.status not in KNOWN_RUN_STATUSES`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_jobs_phase_follows_its_status_and_an_unknown_one_is_queued`

### D32: The worst case is at least five macOS jobs, all at once, for an hour each

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the listed job count when any job is listed, as
  Decision 12's "full matrix size" reads
- **Why**: a sibling lists only its gate job until the gate finishes, so a
  listed count of one would undercount; taking the larger of five and the
  listed count never does.
- **Cost**: a sibling whose matrix really has fewer than five jobs is
  overcounted while its plan is unreadable.
- **Enforced at**: `tasks/ci_experiment/run_plan.py` — `size = max(WORST_CASE_PARALLEL_JOBS, listed_jobs)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_run_plan.py::test_the_worst_case_plan_runs_every_job_on_macos_at_once_for_an_hour`

### D33: The macOS limits judge only plans that run on macOS

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse every run while a macOS limit is reached
- **Why**: an ubuntu-only run adds no macOS job or job-hour, so it cannot
  breach either limit.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/budget.py` — `breached=bool(planned_jobs) and jobs > limit,`
  - `tasks/ci_experiment/budget.py` — `breached=bool(planned_hours) and hours > limit,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_budget.py::test_macos_concurrency_does_not_hold_back_an_ubuntu_run`

### D34: The gate reads its own plan from `ci-experiment.yml`, and an unreadable one is `CANNOT_BE_READ`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - a new `GateFault` for an unreadable own plan
  - evaluate the budget with the worst-case plan
- **Why**: only runs of `ci-experiment.yml` are experiment runs (Decision
  11); a plan the gate cannot read needs a change, which the guard rule
  already says, and the worst case would admit a run whose size is unknown.
  The plan is read before GitHub is.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/gate.py` — `own_workflow = workflows / EXPERIMENT_WORKFLOW_FILE`
  - `tasks/ci_experiment/gate.py` — `GateReason(GuardRule.CANNOT_BE_READ),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_an_unreadable_own_plan_is_rejected_without_reading_github`

### D35: GitHub reads that fail, or answer malformed records, are `COULD_NOT_READ_GITHUB`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let a malformed answer raise its parsing error
- **Why**: Decision 19; every failed read is transient and names its
  endpoint. A run that does not name its repository and run ID cannot read
  GitHub either, and is rejected the same way.
- **Cost**: a malformed answer that would never clear is reported as
  transient.
- **Enforced at**:
  - `tasks/ci_experiment/gate_reasons.py` — `COULD_NOT_READ_GITHUB = "the gate could not read the repository's Actions"`
  - `tasks/ci_experiment/actions_state.py` — `raise GhRequestFailedError(endpoint, str(error)) from error`
  - `tasks/ci_experiment/gate.py` — `def _own_run(environ: Mapping[str, str]) -> tuple[str, int]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_a_failed_read_of_github_names_the_endpoint`

### D36: The gate's own run ID travels in `ActionsRecords`, and its own run is never read

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pass it to `actions_state_of` beside `now`
- **Why**: keeps `actions_state_of(records, now)` as the plan names it;
  the push pre-check, which has no run of its own, passes none.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/actions_state.py` — `siblings = [run for run in runs if run.id != own_run_id]`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_the_gates_own_run_is_not_read`

### D37: The fake Actions API answers by request shape, in-process and as a `gh` on `PATH`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a fixed answer per exact argv for every test
- **Why**: the gate's subprocess tests run on the real clock, so their
  listing's date cannot be fixed in advance. `GhActions`' own requests are
  still pinned argv by argv in `test_actions_state.py`.
- **Cost**: the fake re-implements GitHub's status and creation filters.
- **Enforced at**: `tests/unit/tasks/ci_experiment/actions_api.py` — `class FakeActionsApi:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_steps_reject_a_breaching_state_naming_the_limit`

### D38: The record keeps request times, and a request leaves the count exactly an hour after it was made

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a counter per fixed clock hour
  - keep a request in the count through its full hour, dropping it only past it
- **Why**: GitHub's limit is a rolling hour, and only the times of the
  requests say when the oldest leaves it. Every reservation rewrites the
  record with only the hour's requests, so it never grows past the limit.
- **Cost**: the record holds up to 1,000 timestamps.
- **Enforced at**: `tasks/ci_experiment/api_requests.py` — `moment for moment in self._read() if now - moment < ROLLING_WINDOW`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_a_request_drops_out_of_the_count_exactly_at_the_hour`

### D39: A missing record is empty; any other record that cannot be read refuses every reservation

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat an unreadable record as empty, or replace it
- **Why**: treating it as empty could let the harness pass the limit
  unseen. Only a missing file is a fresh start, as on a machine's first
  push. Read failures (a directory in its place, no permission) refuse as
  a malformed record does.
- **Cost**: a corrupt record blocks experiments until it is removed by
  hand; the refusal says from when that is safe.
- **Enforced at**:
  - `tasks/ci_experiment/api_requests.py` — `except FileNotFoundError:`
  - `tasks/ci_experiment/api_requests.py` — `class ApiRequestRecordUnreadableError(ChangeRequiredError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_an_unreadable_record_refuses_every_reservation`

### D40: An unset, empty or relative `XDG_STATE_HOME` falls back to `~/.local/state`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: honour any non-empty value, relative ones included
- **Why**: the XDG base directory specification says relative paths are
  invalid and must be ignored; a relative value would otherwise resolve
  against each workspace's working directory and split the record.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/api_requests.py` — `state_home if state_home.is_absolute() else Path.home() / ".local/state"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_without_an_absolute_state_home_the_record_lives_in_local_state`

### D41: `state_directory_of(repository)` is the one home of the harness's machine-wide state

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: build the record's path inline in `ApiRequestRecord`
- **Why**: the push lock is a sibling of the record's lock, so both
  resolve their directory from one function keyed by the repository, not
  the working directory.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/api_requests.py` — `def state_directory_of(repository: GitHubRepository) -> Path:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_the_record_lives_under_the_state_home_by_repository`

### D42: Only a reservation takes the record's lock; a count reads without it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: take the lock to count as well
- **Why**: the record is only ever replaced whole, by an atomic rename
  under the lock, so a reader always sees a complete record. Only the
  read-modify-write of a reservation needs exclusion.
- **Cost**: a count may miss a reservation made while it reads.
- **Enforced at**: `tasks/ci_experiment/api_requests.py` — `with held_exclusive_flock(self._lock):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_two_processes_reserving_at_once_lose_no_request`

### D43: A paginated `gh` call is a harness fault, not a refusal

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `ChangeRequiredError` refusal shown to the operator
- **Why**: no operator input can produce `--paginate`; only harness code
  can, and the fix is in that code, so it is a `ValueError` that fails
  loudly in tests rather than a refusal in the operator's vocabulary.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/api_requests.py` — `class UncountedPaginationError(ValueError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_api_requests.py::test_counted_gh_refuses_a_paginated_request_it_could_not_count`

### D44: An origin that names no GitHub repository is a refusal that needs a change

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: accept any host's `owner/name` path
- **Why**: the harness talks only to GitHub's API, and the record and push
  lock are keyed by the GitHub repository; another host's remote has no
  Actions to experiment on.
- **Cost**: GitHub Enterprise hosts are refused.
- **Enforced at**: `tasks/ci_experiment/github_repository.py` — `class NotAGitHubRemoteError(ChangeRequiredError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_github_repository.py::test_a_url_that_names_no_github_repository_is_refused`

### D45: Every push step runs under a per-repository lock, released before any wait

- **Decided in**: plan
- **Status**: active
- **Alternatives**: serialise only pushes of the same slug
- **Why**: Decision 20; a second command, for any slug, must see the first
  one's attempts and runs. The lock sits beside the request record, in
  `state_directory_of(repository)`, and is held from the history read until
  every pushed branch's run is listed.
- **Cost**: two pushes of different slugs wait for each other's run
  listing, at most five minutes.
- **Enforced at**:
  - `tasks/ci_experiment/push_lock.py` — `def held_push_lock(`
  - `tasks/ci_experiment/push.py` — `with held_push_lock(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_second_command_waits_for_the_lock_and_sees_the_first_ones_pushes`

### D46: `--repetitions` is a per-arm target of landed repetitions, read back from the slug's history

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a count of repetitions to add with each push
- **Why**: Decision 16; re-running any push of a slug then resumes it.
  An attempt lands while its run is in flight, while it is pending (pushed
  under five minutes ago with no run listed), or once its gate passed;
  repetition numbers are never reused. Both arms' histories are read even
  for a one-arm push, since either may hold the slug's record.
- **Cost**: each push reads one run listing per pushed attempt.
- **Enforced at**:
  - `tasks/ci_experiment/history.py` — `def standing_of(`
  - `tasks/ci_experiment/push.py` — `histories = {arm: _history_of(request.slug, arm, ports) for arm in Arm}`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_landed_repetitions_follow_each_attempts_run`

### D47: A later push's explicit settings are compared with the recorded ones, commits by id

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let a later push override the recorded settings
- **Why**: Decision 16; base and candidate are compared as the commit ids
  they resolve to, so `main@origin` after `main` moved is a conflict, while
  another name for the recorded commit is not. `Revisions` gains `resolve`
  for that. The timeout is compared with the job's recorded effective
  timeout.
- **Cost**: re-running a first push that passed `--timeout-minutes` for a
  job whose `main.yml` sets its own timeout is refused; omit the flag.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `if given and given != kept:`
  - `tasks/ci_experiment/vcs.py` — `    def resolve(self, revision: str) -> str: ...`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_moved_base_is_a_conflict_offering_both_ways_forward`

### D48: Attempt commits are built in a temporary jj workspace on the base and pushed with `--named`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: build attempts on the candidate in the caller's workspace
- **Why**: Decision 15; the caller's working copy is never touched and
  amending the candidate never moves an attempt. A workspace of the
  attempt's name left by a killed push is forgotten before it is added
  again.
- **Cost**: each attempt adds a jj workspace for a few seconds.
- **Enforced at**:
  - `tasks/ci_experiment/vcs.py` — `def _temporary_workspace(self, attempt: AttemptCommit) -> Iterator[Path]:`
  - `tasks/ci_experiment/vcs.py` — `if name in self._workspace_names():`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_vcs.py::test_a_leftover_workspace_of_the_attempts_name_is_replaced`

### D49: After a push the attempt branches live only on origin

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the local bookmarks `--named` creates
- **Why**: forgetting the local bookmark leaves an untracked remote
  bookmark, which jj treats as immutable and leaves out of the default
  log, so experiments do not clutter the operator's `jj log`; history reads
  only remote bookmarks anyway. A failed push also abandons the commits
  whose branches did not land, so a retry can push the same name again.
- **Cost**: inspecting an attempt locally means naming `<branch>@origin`.
- **Enforced at**:
  - `tasks/ci_experiment/vcs.py` — `def _leave_attempt_bookmarks_to_origin(`
  - `tasks/ci_experiment/vcs.py` — `self._jj("abandon", commit)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_vcs.py::test_a_branch_the_remote_refused_can_be_pushed_again`

### D50: An attempt's run is judged by its run's conclusion, then by its gate job, found by name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read the gate's log, or treat any unsuccessful run as rejected
- **Why**: a successful run needs no jobs listing; otherwise the gate job,
  named `<slug> / <arm> / gate / attempt <a>`, tells a rejection from a
  failed job under test. A cancelled run has not landed, whatever its
  gate concluded, and a run with no gate job listed failed to start.
- **Cost**: a renamed gate job reads as a run that failed to start.
- **Enforced at**:
  - `tasks/ci_experiment/runs.py` — `name = gate_job_name(branch)`
  - `tasks/ci_experiment/runs.py` — `if conclusion == CANCELLED:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate`

### D51: The trust boundary is checked on each attempt's own tree and on the base's gate closure

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check only the candidate's changes
- **Why**: Decision 7; a top-up restores from a previous attempt's remote
  commit, so the tree itself is compared with the base. The running
  harness's gate closure is computed from its own sources and compared
  module by module with the base's, so a difference outside the closure is
  accepted.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/admission.py` — `PROTECTED_FILES = frozenset({"pyproject.toml", "uv.lock"})`
  - `tasks/ci_experiment/admission.py` — `def _require_the_running_gate(revisions: Revisions, base: str) -> None:`
  - `tasks/ci_experiment/harness.py` — `def gate_closure(harness: Mapping[str, str]) -> set[str]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_restored_from_a_changed_gate_is_refused`

### D52: Checks on the repository come before any GitHub request

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read the `publish` policy and the Actions state first
- **Why**: a refusal that needs a change should cost no request; the
  `publish` policy and the budget follow the local checks. So Phase 6's
  manual dry run against a base that predates the harness refuses before
  any request, and request recording was confirmed by reading the policy
  through the live `CountedGh` instead.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/admission.py` — `publish_policy.require_main_only()`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_refused_push_names_its_cause_and_fix`

### D53: A missing `publish` environment is a loosened policy; any other failed read is transient

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every failed read as transient
- **Why**: Decision 18; only custom branch policies admitting `main` alone
  admit a push. GitHub answers 404 for a missing environment, which no
  wait clears.
- **Cost**: a 404 for another reason reads as a missing environment.
- **Enforced at**:
  - `tasks/ci_experiment/publish_policy.py` — `NOT_FOUND = "HTTP 404"`
  - `tasks/ci_experiment/publish_policy.py` — `if policies != [MAIN_ONLY] or listed.get("total_count") != 1:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_loosened_publish_policy_refuses_the_push`

### D54: A run listing stopped by the request limit leaves the push a success

- **Decided in**: plan
- **Status**: active
- **Alternatives**: exit 75 once pushed attempts cannot be listed
- **Why**: Decision 14; the attempts were pushed, and a later push counts
  them as pending for five minutes, so the command exits 0 saying so and
  when the limit clears.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/push.py` — `except ApiRequestLimitReachedError as limit:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_reaching_the_request_limit_exactly_pushes_and_leaves_runs_pending`

### D55: A dry run reports budget breaches as headroom instead of refusing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse a breaching dry run as a push would
- **Why**: the dry run's purpose is to show the headroom against every
  limit; a breach is marked in it. Checks that need a change still refuse.
  `BudgetGate.readings` gives every limit's value against its limit.
- **Cost**: a dry run exits 0 while a push would exit 75.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `if request.dry_run:`
  - `tasks/ci_experiment/budget.py` — `    def readings(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_push_experiment_names_its_outcome`

### D56: History reads every attempt as restore-only until saving exists

- **Decided in**: implementation
- **Status**: superseded by D68
- **Alternatives**: record the cache policy in the attempt's trailers now
- **Why**: only `CachePolicy.RESTORE_ONLY` exists in this phase; Phase 8
  decides how a saving attempt is recognised.
- **Cost**: Phase 8 must change this before saving attempts exist.
- **Enforced at**: `tasks/ci_experiment/history.py` — `cache_policy=CachePolicy.RESTORE_ONLY,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_pushes_only_what_the_arm_lacks_after_its_rejected_attempt`

### D57: The push and runs tasks take every value as an option

- **Decided in**: implementation
- **Status**: superseded by D66
- **Alternatives**: a required positional `slug`, as `generate` has
- **Why**: invoke reads a parameter without a default as positional, so
  `--help` became the slug; with a default, `mise run ci-experiment:push --
  --help` documents every flag. A missing `--slug` is refused by name.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/commands.py` — `def runs(context: Context, slug: str | None = None) -> None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_every_task_parameter_has_help_text`

### D58: The README documents only the push paths that exist

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: describe the alternating macOS push in Phase 6, as the
  plan's list for the README section has it
- **Why**: alternation lands in Phase 7; describing it before then would
  tell an operator to run something that does not exist. Phase 7 adds the
  paragraph on running an alternating macOS push in the background, as
  Phase 8 adds the saving semantics.
- **Cost**: Phase 7 must extend the section.
- **Enforced at**: `tasks/README.md` — `### The ci-experiment namespace`
- **Pinned by**: `tests/unit/tasks/test_mise.py::test_no_networked_experiment_command_is_in_the_ci_mirror`

### D59: The schedule is chosen from the paired plans and the Actions state; awaiting comes first

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one `schedule_policy(history, state, design)` choosing
  every outcome, as the plan sketches
- **Why**: Decision 17; a macOS push step first returns `AwaitingRuns` when
  any of the slug's attempts is in flight or pending, and `NothingToPush`
  when every named arm meets its target, before any Actions state is read,
  so a waiting or finished step costs no state read and the local checks
  still precede every GitHub request (D52). Only then does the pure
  `schedule_policy` choose between a pair and a single attempt.
- **Cost**: the choice is split between the step and the policy.
- **Enforced at**:
  - `tasks/ci_experiment/schedule.py` — `def schedule_policy(`
  - `tasks/ci_experiment/push.py` — `awaited = _awaited_before_macos_pushes(histories, settings)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_resuming_behind_an_attempt_in_flight_waits_for_its_run_first`

### D60: A macOS pair is pushed only off-peak and when it fits the macOS limits

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: alternate only when the macOS limit is 1 or the pair's
  hours do not fit, as the plan states
- **Why**: Decision 17's rule, extended: off-peak, a pair that would breach
  the macOS concurrency limit, as when another slug's macOS run is in
  flight, alternates instead of being refused, since a single attempt may
  still fit. At peak even a one-arm top-up alternates, so each repetition
  re-checks the budget before it runs.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/schedule.py` — `if gate.macos_job_limit(state, now) <= 1:`
  - `tasks/ci_experiment/schedule.py` — `if pair_breaches_macos_limits:`
  - `tasks/ci_experiment/budget.py` — `def macos_job_limit(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_state_with_no_room_for_a_pair_pushes_single_attempts`

### D61: A listed run is polled by its id, every 30 seconds after a sleep

- **Decided in**: plan
- **Status**: active
- **Alternatives**: poll the branch's run listing until it completes
- **Why**: Decision 17; `RunTracker.run_status` reads the run already
  listed, one counted request a poll. The waiter sleeps before each poll,
  since the run was in flight when last read. A run counts as overdue once
  its plan's duration plus 30 minutes have passed since the attempt's push;
  an attempt still unlisted 5 minutes after its push is not found.
- **Cost**: a run that completes just after a read waits up to 30 seconds.
- **Enforced at**:
  - `tasks/ci_experiment/schedule.py` — `return self._tracker.run_status(attempt.branch, attempt.run_id)`
  - `tasks/ci_experiment/schedule.py` — `elif self._now() - attempt.pushed_at > attempt.allowance:`
  - `tasks/ci_experiment/runs.py` — `def run_status(self, branch: ExperimentBranch, run_id: int) -> AttemptRun:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_schedule.py::test_a_run_past_its_plans_duration_and_grace_is_overdue`

### D62: `push_experiment` waits outside the lock and stops at the first awaited run that did not land

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold the push lock while waiting for a run to finish
- **Why**: Decision 17 and Decision 20; after `PushedAlternating` or
  `AwaitingRuns` the loop waits for the runs with the lock released, then
  takes it again for the next step. A rejected attempt stops with
  `attempt_rejected`, a cancelled run with `RunCancelledError`, and the
  messages name each arm's landed repetitions and the short form that
  resumes.
- **Cost**: another command may push between two alternating steps; the
  next step's pre-check sees its runs.
- **Enforced at**: `tasks/ci_experiment/push.py` — `_settle(step, waiter, request, ports)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_the_push_lock_is_free_while_a_run_is_awaited`

### D63: A run that failed to start stops the command as a refusal that needs a change

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat it as transient and exit 75
- **Why**: the plan names rejections and cancellations but not a run that
  failed to start; GitHub reports a startup failure for a workflow it cannot
  run, which no wait clears.
- **Cost**: a startup failure from a GitHub outage also exits 1.
- **Enforced at**: `tasks/ci_experiment/push.py` — `raise RunFailedToStartError(run, branch)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_run_that_failed_to_start_stops_the_command`

### D64: A dry run never waits; it names the runs a push would wait for

- **Decided in**: plan
- **Status**: active
- **Alternatives**: wait for in-flight attempts before reporting
- **Why**: Decision 17; the dry run reports the in-flight attempts it would
  wait for, then the schedule and attempts it would push as if they land.
- **Cost**: the attempts reported may differ from those pushed if an
  awaited run is rejected.
- **Enforced at**: `tasks/ci_experiment/push.py` — `if awaited and not request.dry_run:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_dry_run_behind_an_attempt_in_flight_names_it_without_waiting`

### D65: A listing stopped by the request limit pauses an alternating command with attempts left

- **Decided in**: plan
- **Status**: active
- **Alternatives**: exit 0 as a paired push does (D54)
- **Why**: Decision 14; an alternating command cannot wait for a run it
  cannot read, so with attempts still to push it exits 75 naming the limit
  and when it clears; after its last attempt it exits 0 as D54 does.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/push.py` — `raise AlternationPausedError(step, request)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_listing_stopped_by_the_limit_with_attempts_left_exits_75`

### D66: Every ci-experiment task takes every value as an option

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D57
- **Alternatives**: keep `generate`'s required positional parameters
- **Why**: invoke reads a parameter without a default as positional, so
  `mise run ci-experiment:generate -- --help` failed for want of `arm`,
  `attempt` and `job`. With defaults, every task's `--help` documents its
  flags, and a missing value is refused by its option's name.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/commands.py` — `arm=_required("--arm", arm),`
  - `tasks/ci_experiment/commands.py` — `def runs(context: Context, slug: str | None = None) -> None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_commands.py::test_every_task_value_is_an_option`

### D67: A saving experiment rewrites the input that holds each cache step's key

- **Decided in**: plan
- **Status**: active
- **Alternatives**: split restore from save per step
- **Why**: Decision 4; neither rust-cache nor mise-action can restore from
  one prefix and save under another, so a saving step restores and saves
  only under `ci-experiment-<slug>-<arm>-` followed by its own key or
  default prefix. The input rewritten is the first key input set, else the
  one the action's default key applies to, so a mise-action `cache_key`
  is prefixed when set. The rewrite lives in `CACHE_ACTIONS` beside the
  restore-only form, and an unlisted caching action is still refused.
- **Cost**: a saving experiment starts cold on every attempt branch.
- **Enforced at**:
  - `tasks/ci_experiment/cache_actions.py` — `def saving_under(self, step: Step, prefix: str) -> dict[str, Any]:`
  - `tasks/ci_experiment/generator.py` — `def experiment_cache_prefix_of(branch: ExperimentBranch) -> str:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_saving_experiment_saves_every_cache_step_under_its_arms_prefix`

### D68: An attempt's cache policy is read back from its pushed workflow

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D56
- **Alternatives**: record the cache policy in a commit trailer
- **Why**: the workflow is what the run does; a job under test with any
  cache step that saves is a saving attempt, as the plan, timeout and OSes
  are already read from the same workflow. A top-up of a saving slug then
  keeps saving without the flag.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/generator.py` — `def cache_policy_of(workflow: Workflow) -> CachePolicy:`
  - `tasks/ci_experiment/history.py` — `cache_policy=self.cache_policy,`
  - `tasks/ci_experiment/vcs.py` — `cache_policy=cache_policy_of(pushed),`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_of_a_saving_experiment_keeps_saving`

### D69: `--save-caches` on a later push of a restore-only slug is a conflict

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: switch the slug's later attempts to saving
- **Why**: Decision 16 fixes the cache policy at the first push; arms that
  mixed restore-only and saving repetitions would not measure one
  hypothesis. The flag's absence takes the policy from history.
- **Cost**: a restore-only slug cannot be turned into a saving one; start
  a new slug.
- **Enforced at**: `tasks/ci_experiment/push.py` — `"cache policy": (`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_saving_in_a_restore_only_experiment_is_a_conflict`

### D70: A saving push trims the prefix last, after the budget, and only a saving push asks

- **Decided in**: plan
- **Status**: active
- **Alternatives**: trim before the pre-check
- **Why**: the work item's quota acceptance criterion; trimming after
  every admission check means a refused push deletes nothing. A saving
  dry run lists the prefix and reports what it would delete; a
  restore-only push, dry or not, makes no cache request. Each push step of
  an alternating saving command trims before its push, and the push
  reports what it deleted, with the slugs that lost entries.
- **Cost**: the listing adds at least one request to every saving push
  step.
- **Enforced at**:
  - `tasks/ci_experiment/push.py` — `quota_trim = _trimmed_for(settings, ports, dry_run=False)`
  - `tasks/ci_experiment/push.py` — `if settings.cache_policy is not CachePolicy.SAVE_UNDER_PREFIX:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_saving_push_trims_the_prefix_after_admission_and_before_pushing`

### D71: Eviction takes the least recently used first, oldest created among ties, from the prefix alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: evict the largest entries first
- **Why**: the work item's Caches requirement; an entry outside
  `ci-experiment-` is neither counted nor chosen even when the listing
  returns it, and a total of exactly 20 × 10^9 bytes evicts nothing.
- **Cost**: none known.
- **Enforced at**:
  - `tasks/ci_experiment/cache_quota.py` — `return entry.last_accessed_at, entry.created_at`
  - `tasks/ci_experiment/cache_quota.py` — `experiments = [entry for entry in entries if entry.is_an_experiments]`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_one_byte_past_the_quota_evicts_the_least_recently_used`

### D72: A deletion answering 404 is an entry already gone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stop trimming at the first failed deletion
- **Why**: an entry GitHub evicted between the listing and the deletion no
  longer counts toward the quota, so trimming carries on and reports it
  with the others. Any other failed deletion is a transient refusal.
- **Cost**: a 404 for another reason reads as an entry already gone.
- **Enforced at**: `tasks/ci_experiment/cache_quota.py` — `if NOT_FOUND not in str(failure):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_trimming_deletes_the_rest_when_one_deletion_answers_404`

### D73: An entry's slug is read from its key, up to the first arm name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list each entry's ref and parse the attempt branch
- **Why**: the quota names the slugs that lost entries so the ledger can
  record an eviction that touched a running experiment; the key carries
  `ci-experiment-<slug>-<arm>-` and needs no further request.
- **Cost**: a slug with `baseline` or `candidate` as one of its words is
  named only up to that word.
- **Enforced at**: `tasks/ci_experiment/cache_quota.py` — `rf"{EXPERIMENT_CACHE_PREFIX}(?P<slug>.+?)-(?:{'|'.join(Arm)})-"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_an_entry_names_the_slug_whose_experiment_saved_it`

### D74: The experiments' cache prefix lives with the cache actions

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep it in `guard.py` and import the guard from the
  generator and the quota
- **Why**: Decision 5 keeps cache facts in one place; the generator, the
  guard and the quota all read the prefix there.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/cache_actions.py` — `EXPERIMENT_CACHE_PREFIX = "ci-experiment-"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_saving_experiment_saves_every_cache_step_under_its_arms_prefix`

### D75: The job under test carries `main.yml`'s own CPU-count report, or is refused

- **Decided in**: implementation, reconciling with PP-1045 after it merged
  first
- **Status**: active
- **Alternatives**:
  - keep inserting a step after mise-action when a job lacks one (D16)
  - check the job with PP-1045's test-side rules
    (`tests/unit/tasks/cpu_count_report_rules.py`)
- **Why**: PP-1045 gave every `main.yml` job a CPU-count report and holds
  every workflow a `ci-experiment/**` push would run to it. An arm whose
  `main.yml` has lost the report, made it conditional, let it fail or moved
  it away from mise-action is a change to fix, not one for the harness to
  paper over; inventing a step would also measure a job other than the one
  the arm defines. The rules PP-1045 tests with live under `tests/`, which
  production code cannot import, so the generator checks the one form a
  supported job can take: `mise run host:cpu-counts`, unconditional,
  straight after mise-action. A test holds every generated workflow, for
  every supported job, OS, arm and cache policy, to PP-1045's rules.
- **Cost**: an arm that drops the report cannot be measured until it is
  restored.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `if not _reports_cpu_counts_once_its_tools_are_installed(job):`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_a_job_not_reporting_its_cpu_counts_after_its_tools_is_refused`
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_every_generated_workflow_holds_to_the_cpu_count_report`

### D76: The gate job reports its CPU count first, in the shell form, written in `gate_job.py`

- **Decided in**: implementation, reconciling with PP-1045 after it merged
  first
- **Status**: active
- **Alternatives**:
  - report through `mise run host:cpu-counts` after the gate's mise-action
  - import the line's label from `tasks/shared/ci_log_contract.py`
  - copy the shell-form step from the pipeline, as the action pins are
- **Why**: PP-1045 holds every job of an experiment workflow to the
  report, the gate included. The gate's mise installs only uv and Python
  outside the checkout and has no tasks, and running the attempt's own
  `host:cpu-counts` before the gate decides would run code the gate has
  not yet judged; so the gate takes PP-1045's shell form as its first step.
  The gate's closure may import only `tasks/ci_experiment`, so the command
  is written out in `gate_job.py`; a test runs it and matches its output
  against `ci_log_contract`'s `LOGICAL_CPUS_LINE`. A step copied from the
  pipeline would let the attempt's `main.yml` run a script ahead of the
  gate.
- **Cost**: the `logical CPUs (psutil)` label is written twice, in
  `ci_log_contract.py` and `gate_job.py`, held together by a test.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `"run": REPORT_CPU_COUNTS_WITHOUT_TOOLS,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_first_reports_its_runners_cpu_count_on_the_contract_line`

### D77: A branch filter given as one string is one pattern

- **Decided in**: implementation, reconciling with PP-1045 after it merged
  first
- **Status**: active
- **Alternatives**: refuse a scalar `branches:` as unreadable
- **Why**: PP-1045 holds a workflow whose push trigger names
  `branches: ci-experiment/**` as a scalar; the guard read the string
  character by character, so it neither recognised the workflow as an
  experiment workflow nor read its filter. Both now read a scalar as one
  pattern, so the guard checks every such workflow PP-1045 holds.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/branches.py` — `def ref_patterns(filters: Mapping[str, Any], key: str) -> tuple[str, ...]:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_branches.py::test_push_filters_admit_branches_by_githubs_rules`
  - `tests/unit/tasks/ci_experiment/test_guard.py::test_workflows_triggered_by_the_attempt_branch_are_experiment_workflows`

### D78: The guard guards every workflow PP-1045 holds, through one shared rule

- **Decided in**: implementation, a coordinator decision reconciling with
  PP-1045
- **Status**: active
- **Alternatives**:
  - merge the guard's detection and PP-1045's into one predicate
  - leave the two apart, with their differences recorded
- **Why**: the guard and PP-1045's invariant disagreed on which workflows
  a `ci-experiment/**` push runs. PP-1045 missed `create` triggers and
  patterns matching only the `<slug>/<arm>/<attempt>` shape, judging
  filters against one sample branch; the guard missed a positive pattern
  alongside `!ci-experiment/**`, which PP-1045 holds. The rule that
  decides now lives in `run_by_experiment_pushes`, inside the gate's
  closure: `create` counts, and branch filters are judged by GitHub's
  pattern semantics against each arm at a one- and a two-digit attempt.
  PP-1045's `is_ci_experiment_workflow` is that rule; the guard applies
  it and keeps its own, more cautious, clauses on top, so every workflow
  PP-1045 holds is guarded. PP-1045's `branches-ignore` and
  `pull_request` negatives stand: no experiment push runs those.
- **Cost**: the guard refuses experiments while any workflow pushes on
  `**` with only a `!ci-experiment/**` exclusion.
- **Enforced at**:
  - `tasks/ci_experiment/branches.py` — `def run_by_experiment_pushes(triggers: object) -> bool:`
  - `tasks/ci_experiment/guard.py` — `run_by_experiment_pushes(workflow.triggers)`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_guard.py::test_every_workflow_held_to_the_cpu_count_report_is_guarded`
  - `tests/unit/tasks/test_cpu_count_report_workflow.py::test_a_workflow_a_ci_experiment_push_would_run_is_held`

### D79: A gated job's condition may call no status function

- **Decided in**: response to PR #316's review, a coordinator decision
- **Status**: active
- **Alternatives**: accept only a top-level conjunction beginning with
  `success()`
- **Why**: GitHub adds the implicit `success() &&` only to a condition that
  names no status function, so `!success()` or `success() || true` start a
  job after the gate fails, and function names are case-insensitive
  (`Always()`). Refusing any call to `success`, `failure`, `always` or
  `cancelled`, in any case and anywhere in the condition, leaves no form that
  replaces the implicit check.
- **Cost**: a job under test cannot name `success()` even where it would be
  harmless; no job `main.yml` offers does.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `_STATUS_CHECK = re.compile(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`

### D80: The guard reads `secrets` in any case, from an expression's opener to the end of its value

- **Decided in**: response to PR #316's review
- **Status**: active
- **Alternatives**: parse each `${{ }}` expression, string literals included
- **Why**: GitHub's contexts are case-insensitive (`SECRETS.X`), and a
  non-greedy match stopped at a `}}` inside a string literal
  (`format('}}{0}', secrets.X)`). Searching the whole value from its first
  `${{` needs no expression parser and misses neither form.
- **Cost**: the word `secrets` in text that follows an expression in the
  same value is refused even outside an expression.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `yield where, value[value.index(_EXPRESSION_OPENER) :]`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`, `test_each_compliant_variant_breaks_no_rule`

### D81: The guard refuses reusable workflows and local actions

- **Decided in**: response to PR #316's review, a coordinator decision
- **Status**: active
- **Alternatives**: load and guard the referenced local files
- **Why**: the guard checks only steps written in the experiment workflow;
  a job's `uses:` or a step's `uses: ./…` runs code it never sees, which
  could declare an environment, save a cache under any key or release. A
  new rule, `RUNS_CODE_IT_CANNOT_SEE`, fails closed on any job of an
  experiment workflow.
- **Cost**: a job built from a reusable workflow or a local action cannot be
  tested until the guard reads such files; `main.yml` has none.
- **Enforced at**: `tasks/ci_experiment/guard.py` — `def _unseen_code_findings(workflow: Workflow) -> Iterator[GuardFinding]:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules`, `tests/unit/tasks/ci_experiment/test_push.py::test_every_guard_rule_refuses_the_push_with_exit_1`

### D82: A gh failure exits by what clears it, and a 404 is found by its status

- **Decided in**: response to PR #316's review, a coordinator decision
- **Status**: active
- **Alternatives**: keep every gh failure transient
- **Why**: exit 75 promises that waiting clears the refusal, so a missing
  `gh`, a missing or refused login (`gh` exits 4, or HTTP 401) and any other
  4xx answer exit 1, naming `gh auth status` for a login. A timeout, a
  network failure, a 5xx, a 429, and a 403 that names a rate limit exit 75.
  `gh api` exits 1 for every HTTP failure, so the status is read from the
  `(HTTP nnn)` its message ends with; a 404 is matched on that status.
- **Cost**: an unrecognised failure with no status and no network signal
  exits 1, so an agent stops rather than retries.
- **Enforced at**: `tasks/ci_experiment/gh.py` — `def gh_failure(request: str, exit_code: int, stderr: str) -> GhRequestError:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gh.py`, `tests/unit/tasks/ci_experiment/test_push.py::test_a_missing_publish_environment_is_named_as_missing`

### D83: Every jj call is bounded, and a refusing origin is told from an unreachable one

- **Decided in**: response to PR #316's review, a coordinator decision
- **Status**: active
- **Alternatives**: bound only the remote calls
- **Why**: a stalled fetch or push held the per-repository push lock with no
  end. Remote calls now stop after 5 minutes and local ones after 2; a
  missing `jj` is a refusal naming it. A remote failure whose message shows a
  network fault, or no answer in time, is `RemoteUnreachableError` (75); any
  other is `RemoteRefusedError` (1). Both settle a failed push as before, and
  leaving the lock's context releases it.
- **Cost**: a push slower than 5 minutes is refused and settled; re-running
  resumes it.
- **Enforced at**: `tasks/ci_experiment/vcs.py` — `def _jj_remote(self, *argv: str) -> None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_vcs.py::test_a_remote_command_that_hangs_is_refused_once_its_time_is_up`, `test_an_origin_refusing_every_branch_needs_a_change`, `test_an_unreachable_origin_clears_by_waiting`, `test_a_missing_jj_needs_a_change_naming_it`; `tests/unit/tasks/ci_experiment/test_push.py::test_a_push_origin_never_answers_releases_the_lock_and_says_so`

### D84: The run tracker refuses a badly shaped answer

- **Decided in**: response to PR #316's review
- **Status**: active
- **Alternatives**: one shared gh reading and paging helper for every adapter
- **Why**: a listing without its key, with a record that is not an object,
  or a run or gate job without an id was read as no runs, which counted the
  attempt as one that failed to start. It is now a failed read, as in the
  other adapters.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/runs.py` — `def _listed(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_runs.py::test_a_badly_shaped_runs_listing_is_a_failed_read`, `test_a_badly_shaped_jobs_listing_is_a_failed_read`, `test_a_run_answered_without_an_id_is_a_failed_read`

### D85: A quota trim stopped partway names what it had deleted

- **Decided in**: response to PR #316's review
- **Status**: active
- **Alternatives**: report each deletion as it happens
- **Why**: deletions cannot be undone, and a failure partway hid which
  entries, and which slugs' entries, were gone. The refusal keeps its
  cause's exit class and names the deleted keys and slugs.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/cache_quota.py` — `def _delete_in_turn(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_a_trim_stopped_partway_names_what_it_had_deleted`, `test_a_deletion_refused_other_than_404_stops_the_trim`

### D86: A timeout requested for a job that sets its own is refused

- **Decided in**: response to PR #316's review, a coordinator decision
- **Status**: active
- **Alternatives**: let the requested timeout override the job's own
- **Why**: the job's own `timeout-minutes` was kept and the requested one
  ignored without a word. An experiment measures the job as `main` runs it,
  so its own timeout stands and a different request is refused; a request
  equal to it, as a top-up's recorded settings carry, is accepted. The
  60-minute default applies only when neither sets one.
- **Cost**: none known.
- **Enforced at**: `tasks/ci_experiment/generator.py` — `def _require_no_second_timeout(job: Job, requested: int | None) -> None:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_generator.py::test_a_timeout_requested_for_a_job_that_sets_its_own_is_refused`, `tests/unit/tasks/ci_experiment/test_push.py::test_a_timeout_for_a_job_that_sets_its_own_refuses_the_first_push`, `test_a_top_up_of_a_job_with_its_own_timeout_is_admitted`

### D87: A saving push waits while the repository's Actions caches are over GitHub's limit

- **Decided in**: response to PR #316's review, a coordinator decision; a
  guardrail
- **Status**: superseded by D89
- **Alternatives**: refuse when the usage plus the experiments' 20 GB quota
  would pass the limit; document the eviction pressure only
- **Why**: GitHub evicts least recently used entries across the whole
  repository once its storage limit is passed, so a saving experiment's
  entries can push `main`'s out. Before a saving push, after the budget, the
  harness reads `actions/cache/usage` and `actions/cache/storage-limit`
  (two counted requests) and refuses with exit 75 while the usage is over
  the limit, reading the limit's gigabytes as 10^9 bytes, the smaller
  reading. A restore-only push reads neither; a dry run reports the reading.
- **Cost**: a saving experiment waits while the repository is over its
  limit. At decision time the repository held 236.1 × 10^9 bytes of a
  250 GB limit, so the guard admits saving today.
- **Enforced at**: `tasks/ci_experiment/push.py` — `def _require_room_to_save(`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_push.py::test_a_saving_push_waits_while_the_repositorys_caches_are_over_the_limit`, `test_a_saving_push_at_the_repositorys_cache_limit_is_admitted`, `test_a_restore_only_push_makes_no_quota_request`; `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_the_repositorys_cache_usage_is_read_against_its_limit`

### D88: The in-run gate is a safety net; the `publish` environment is the barrier

- **Decided in**: response to PR #316's review
- **Status**: active
- **Alternatives**: a ruleset restricting who may push `ci-experiment/**`
- **Why**: the gate runs the harness from the tree it judges, and the rule
  that every job needs the gate is enforced by that gate, so a hand push can
  edit or drop it. The README says so; the barrier to the release secrets is
  the `publish` environment's main-only policy (checked live), which the
  pre-check verifies before every push.
- **Cost**: a careless hand push is not stopped by anything in its run.
- **Enforced at**: `tasks/README.md` — `a safety net against mistakes made through the push command`
- **Pinned by**: none; a statement of the trust model.

### D89: A saving push waits until the repository has room for the experiments' quota

- **Decided in**: response to PR #316's review, a coordinator decision; a
  guardrail
- **Status**: active
- **Alternatives**: wait only while the usage is over the limit (D87);
  document the eviction pressure only
- **Why**: GitHub evicts least recently used entries across the whole
  repository once its storage limit is passed. Waiting only while the usage
  is already over the limit let one saving experiment push it over and
  evict `main`'s entries. Before a saving push, after the budget, the
  harness reads `actions/cache/usage` and `actions/cache/storage-limit`
  (two counted requests) and refuses with exit 75 unless the usage plus the
  experiments' 20 × 10^9-byte quota is within the limit, reading the
  limit's gigabytes as 10^9 bytes, the smaller reading. The refusal names
  the usage, the limit and the headroom needed, and that tidying the caches
  (PP-1017) frees room. A restore-only push reads neither; a dry run
  reports the reading and whether a saving push would be admitted.
- **Cost**: at decision time the repository held 236.1 × 10^9 bytes of a
  250 GB limit, so no saving experiment is admitted until PP-1017, or
  another tidy-up, frees at least 20 GB; Phase 9 step 10 waits with it.
- **Enforced at**: `tasks/ci_experiment/cache_quota.py` — `def has_room_to_save(self) -> bool:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_cache_quota.py::test_a_saving_experiment_has_room_only_while_its_quota_fits_the_limit`, `test_the_repositorys_cache_usage_is_read_against_its_limit`; `tests/unit/tasks/ci_experiment/test_push.py::test_a_saving_push_waits_while_the_repository_lacks_room_for_the_quota`, `test_a_saving_push_whose_quota_fits_the_limit_is_admitted`, `test_a_saving_dry_run_reports_whether_it_would_be_admitted`, `test_a_restore_only_push_makes_no_quota_request`

### D90: The gate's tools install under main's mise, from the gate's directory

- **Decided in**: Phase 9 step 1's first live attempt (runs 50765005041,
  50765005104), which failed closed
- **Status**: active, except that the action delivers the gate's
  `mise.toml`, which D96 supersedes, and that trusting only the gate's
  directory keeps the attempt's `mise.toml` out, which D97 corrects
- **Alternatives**: trust the workspace as well; run `mise trust` in a step;
  install uv and Python without mise
- **Why**: `jdx/mise-action` sets `MISE_TRUSTED_CONFIG_PATHS` to the
  workspace unless the step already sets it, and the gate writes its
  `mise.toml` to `${{ runner.temp }}/gate`, outside it. With no `version`
  the action fetched mise 2026.12.14, whose `mise install` reported every
  tool installed and whose `mise ls` listed none, so `uv` was missing.
  mise 2026.10.8, which `main.yml` pins, reads a tools-only config whether
  trusted or not, and refuses an untrusted one in paranoid mode. The fix
  removes both causes: the install step and the gate step set
  `MISE_TRUSTED_CONFIG_PATHS` to the gate's directory alone, and the
  install pins `main.yml`'s mise version. The trust setting alone does
  not keep the attempt's own `mise.toml` out of the gate: the action also
  exports `MISE_YES=1`, which trusts any config mise reads (D97). The
  version is a constant rather than read
  from the pipeline because the guard judges an attempt against its own
  `main.yml`: a version taken from there would let an attempt choose the
  mise its gate runs, so the constant keeps it out of the attempt's reach
  and a test keeps it equal to `main`'s.
- **Cost**: the gate's mise version is a constant beside
  `VERIFIED_MISE_ACTION_REF`; a test fails when `main.yml` moves.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `MISE_TRUSTS_THE_GATE_DIRECTORY`, `GATE_MISE_VERSION`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_installs_the_mise_main_uses`, `test_mise_trusts_the_directory_the_gate_writes_its_tools_to`; `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_tools_resolve_where_the_gate_runs` (run under `GATE_MISE_VERSION`, against a model of the pinned action's exports that fails when `VERIFIED_MISE_ACTION_REF` moves)

### D91: A gate that fails without a reason reached no verdict, a transient refusal

- **Decided in**: Phase 9 step 1's first live attempt
- **Status**: active
- **Alternatives**: report it as needing a change (exit 1)
- **Why**: a gate job that fails without writing any reason annotation
  crashed or timed out before judging the attempt. `GateFault.NO_VERDICT`
  ("the gate did not run to a verdict") names it: `runs` prints
  `NO_VERDICT` instead of "no reason", and `push` refuses with it,
  as before with exit 75. The canonical gate job is the harness's, not the
  experimenter's, so no change to the attempt can fix it; re-running is
  the experimenter's remedy, and a harness defect is fixed in the harness.
- **Cost**: a deterministic harness defect also exits 75, so a retry loop
  would repeat it until someone reads the named fault.
- **Enforced at**: `tasks/ci_experiment/runs.py` — `class GateReachedNoVerdictError(TransientRefusalError):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_reached_no_verdict`; `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_each_attempt_then_each_arms_landed_repetitions`; `tests/unit/tasks/ci_experiment/test_push.py::test_a_rejected_alternating_attempt_stops_the_command`

### D92: The gate runs only the action refs the harness verified

- **Decided in**: PR #320 review
- **Status**: active
- **Supersedes**: D4
- **Alternatives**: keep tolerating any full commit SHA of the same action,
  recording why in D4; keep copying the refs from the pipeline and refuse
  only refs other than the verified ones
- **Why**: action code runs in the gate job before the gate step and can
  rewrite `GITHUB_ENV` and `GITHUB_PATH`, undoing the gate's trust scoping
  and its mise pin. The tolerance let an attempt choose that code: any full
  SHA of `actions/checkout` or `jdx/mise-action` passed, and because the
  guard took its canonical refs from the attempt's own `main.yml`, moving
  that file's pins moved the canonical gate with them. The canonical gate
  now names `VERIFIED_CHECKOUT_ACTION_REF` and `VERIFIED_MISE_ACTION_REF`,
  and the guard compares the gate job for exact equality, so the gate adds
  no action pin `main` does not use and an attempt can change none.
- **Cost**: a bump of either action on `main` fails a test until the
  matching constant moves with it, as a mise-action bump already did;
  `ActionNotPinnedError` and the generator's base pipeline are gone, since
  the gate no longer reads any pipeline.
- **Enforced at**:
  - `tasks/ci_experiment/gate_job.py` — `VERIFIED_CHECKOUT_ACTION_REF`, `VERIFIED_MISE_ACTION_REF`
  - `tasks/ci_experiment/guard.py` — `if gate.definition != canonical_gate_job(branch):`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules` (a checkout at another full SHA, a mise install at another full SHA, gate actions moved with the pipeline's); `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_runs_only_the_verified_actions`, `test_the_verified_checkout_action_ref_is_the_one_main_uses`; `tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_runs_the_verified_actions_whatever_the_arm_pins`

### D93: The gate verifies its mise binary against the release's checksum

- **Decided in**: PR #320 review
- **Status**: active
- **Alternatives**: trust the download over TLS alone, as `main.yml` does;
  verify a checksum per OS
- **Why**: the mise the install step downloads installs the uv and Python
  the gate then runs, so a substituted binary would run inside the gate.
  The pinned `jdx/mise-action` hashes the extracted `mise` binary when its
  `sha256` input is set. The gate runs on `ubuntu-latest`, a linux-x64
  runner, so one checksum covers it: `c72477ae…7428`, the entry for
  `mise-v2026.10.8-linux-x64` in that release's `SHASUMS256.txt`
  (https://github.com/jdx/mise/releases/tag/v2026.10.8, read on
  2026-12-21). The binary extracted from both the `.tar.gz` and the
  `.tar.zst` archive hashes to the same value, so the check holds whichever
  archive the action picks.
- **Cost**: a mise bump must record the new release's checksum beside the
  version; a runner other than linux-x64 would fail the check.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `GATE_MISE_LINUX_X64_SHA256`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_verifies_its_mise_binary_against_its_release_checksum`

### D94: `NO_VERDICT` is inferred by the harness, never read from the gate

- **Decided in**: PR #320 review
- **Status**: active
- **Alternatives**: move `NO_VERDICT` into a harness-side vocabulary of its
  own
- **Why**: `GateFault` is the vocabulary the gate writes as annotation
  titles, and the harness reads reasons back by title. `NO_VERDICT` is what
  the harness concludes when the gate wrote none, so a `NO_VERDICT` title
  is read like an unknown one. A gate that writes it, or a job step that
  forges it, still reaches no verdict rather than a named transient reason,
  and the one concept keeps one route. It stays in `GateFault` so that
  `runs` and `push` render it like every other reason.
- **Cost**: one member of the vocabulary is excluded from parsing by name.
- **Enforced at**: `tasks/ci_experiment/gate_reasons.py` — `def is_inferred_by_the_harness(self) -> bool:`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_annotations.py::test_no_verdict_is_inferred_by_the_harness_never_read_from_a_title`; `tests/unit/tasks/ci_experiment/test_runs.py::test_a_gate_annotation_titled_no_verdict_still_reached_no_verdict`

### D95: `NO_VERDICT` tells the operator to read the gate job's log first

- **Decided in**: PR #320 review
- **Status**: active
- **Alternatives**: make `NO_VERDICT` exit 1, so no retry loop repeats it
- **Why**: D91 keeps exit 75, since a crash or a timeout clears by
  re-running, but a harness defect or a base that predates a gate fix
  fails every attempt the same way. The refusal now names that cause and
  says to read the gate job's log before re-running, and the README's exit
  codes say it can be deterministic. The error carries its `GateReason`,
  so `runs` renders the same classification `runs.py` builds, and the
  message is formatted by `GateReason.described`, as a rejection's reasons
  are.
- **Cost**: the remedy is still a person reading a log; nothing stops a
  loop that ignores the message.
- **Enforced at**: `tasks/ci_experiment/runs.py` — `self.reason = GateReason(GateFault.NO_VERDICT)`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_runs.py::test_no_verdict_says_to_read_the_gate_jobs_log_before_re_running`, `test_a_failed_gate_with_no_recognised_annotation_reached_no_verdict`

### D96: The gate writes and installs its own tools; the action installs only mise

- **Decided in**: Phase 9 step 1's second live attempt (runs 50794145018,
  50794144508), which failed closed
- **Status**: active
- **Supersedes**: D90's delivery of the gate's `mise.toml` through the
  action's `mise_toml` and `working_directory` inputs
- **Alternatives**: keep the action's install and write the `mise.toml`
  into the gate's directory in an earlier step; install uv and Python
  without mise
- **Why**: the pinned `jdx/mise-action` (`e6a8b397…`, `src/index.ts` and
  `dist/index.js` read on 2026-12-21) writes `mise_toml` to `mise.toml`
  relative to its process's directory, the checkout, while
  `working_directory` only sets where it runs `mise install`, `mise ls`
  and `mise env`. The gate's directory held no config, so mise installed
  nothing, and the action overwrote the checkout's own `mise.toml`. The
  action now runs with `install: false` and no `mise_toml`: it downloads
  the pinned mise, verifies its checksum, puts mise and its shims on
  `PATH`, and exports `MISE_LOG_LEVEL`, `MISE_GITHUB_TOKEN` and
  `MISE_YES=1`. The step's own `MISE_TRUSTED_CONFIG_PATHS` stops that
  export, but `MISE_YES=1` trusts any config mise reads, so trust does not
  keep the checkout out; discovery does (D97). Its `working_directory`
  stays the gate's directory so that its `mise ls` never reads the
  checkout. A `run:` step the harness owns then writes the gate's
  `mise.toml` into `${{ runner.temp }}/gate` and runs `mise install`
  there, and the gate step's `uv` resolves through the shims from the same
  config. Nothing writes the checkout. The canonical gate job
  stays one exact value the guard compares against, so the guard and the
  gate loosen nowhere.
- **Cost**: one more step in the canonical gate job; a test models the
  action at `VERIFIED_MISE_ACTION_REF` and must be re-read when it moves.
  Offline, the tests can resolve Python through the gate's shims but not
  uv, whose aqua install needs the network; a network test installs uv
  through the gate's steps and skips, naming why, where mise cannot reach
  it.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `"name": "Install the gate's tools",`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_mise_action_installs_only_mise_leaving_the_tools_to_the_gate`, `test_the_mise_action_exports_what_the_gate_step_leaves_unset`, `test_the_mise_action_puts_mise_on_path_and_then_its_shims_before_it`; `tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_tools_resolve_where_the_gate_runs`, `test_uv_resolves_through_the_gate_shims`, `test_the_gate_steps_leave_the_checkout_as_it_was` (each runs the gate's steps under `GATE_MISE_VERSION` as the runner does, with `MISE_YES=1` exported and no paranoid mode, from a `PATH` without mise, with the action replaced by `tests/unit/tasks/ci_experiment/mise_action.py`, a model of it that fails when `VERIFIED_MISE_ACTION_REF` moves or when the step sets an input it does not model)

### D97: Discovery, not trust, keeps the checkout's mise config out of the gate

- **Decided in**: PR #322 review
- **Status**: active
- **Supersedes**: D90's and D96's claim that trusting only the gate's
  directory keeps the attempt's `mise.toml` out of the gate
- **Alternatives**: set `MISE_PARANOID=1` on the gate's mise steps, so
  mise trusts only `MISE_TRUSTED_CONFIG_PATHS`; set `MISE_YES: "0"` on
  the action step so it does not export `1` (an empty value would not stop
  the export)
- **Why**: the pinned `jdx/mise-action` exports `MISE_YES=1` whenever it is
  unset, and with it mise 2026.10.8 trusts any config it reads unless in
  paranoid mode, so `MISE_TRUSTED_CONFIG_PATHS` limits nothing on the runner.
  This was already so under D90. What keeps the attempt's config out is that
  mise never reads it: every gate step that runs mise runs in
  `${{ runner.temp }}/gate`, which sits beside the checkout rather than under
  it, no directory above it holds a mise config, and no gate step reads or
  writes the checkout's `mise.toml`, `.mise.toml` or `.tool-versions`. Paranoid mode, or
  overriding `MISE_YES`, would make trust a second control, but neither has
  run on a GitHub-hosted runner, and the next live run must not carry an
  unverified change; either is a later hardening, verified live on its own.
  The tests keep paranoid mode only to show that the gate's config is valid
  and trusted by its path, and run the gate's steps as the runner does.
- **Cost**: the protection rests on where the gate runs mise, not on
  mise's trust list, so a later gate step that runs mise in the checkout
  would read the attempt's config; the tests below fail first.
- **Enforced at**: `tasks/ci_experiment/gate_job.py` — `GATE_DIRECTORY = "${{ runner.temp }}/gate"`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_gate.py::test_mise_finds_no_config_between_the_gate_directory_and_the_root`, `test_the_gate_config_is_valid_and_trusted_by_its_path`; `tests/unit/tasks/ci_experiment/test_gate_job.py::test_no_gate_step_in_the_checkout_names_a_mise_config_file`, `test_mise_trusts_the_directory_the_gate_writes_its_tools_to`

### D98: The A/A iteration runs under a fresh slug, `aa3-check-cli`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: reuse the plan's `aa-check-cli`, or `aa2-check-cli`
- **Why**: both earlier slugs hold failed-closed attempts whose ledger
  history would mix with the A/A's; a fresh slug keeps the A/A's arms to
  the runs that ran end to end, and steps 5–7 follow it with
  `aa3-check-cli`, `aa3-changed-step` and `aa3-direct-write`.
- **Cost**: the plan's step 5 command names `aa-check-cli`; the ledger
  names the slug actually used.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `- **Experiment slug**: `aa3-check-cli``
- **Pinned by**: the ledger's `aa3-check-cli` iteration

### D99: The A/A is judged on the job figure named by slug and OS

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name the figure `job:check-cli`, as `main.yml` does
- **Why**: `measure:compare-ci` names an experiment's job by its slug and
  OS with the arm removed, `job:aa3-check-cli / ubuntu-latest`, and
  refuses `job:check-cli` as not a figure in the stratum; ubuntu runners
  are not split by CPU count, so `--cpus` is not passed.
- **Cost**: each experiment's figure names its slug, so the same job's
  figures are not compared across experiments by name.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `--candidate 50869223385 --os ubuntu --figure "job:aa3-check-cli /`
- **Pinned by**: the ledger's `aa3-check-cli` iteration
