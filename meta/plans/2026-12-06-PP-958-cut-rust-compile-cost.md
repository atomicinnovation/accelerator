---
type: "plan"
id: "2026-12-06-PP-958-cut-rust-compile-cost"
title: "Cut Rust Compile Cost Implementation Plan"
date: "2026-12-06T10:25:40+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "in-progress"
work_item_id: "work-item:PP-958"
parent: "work-item:PP-958"
derived_from: ["codebase-research:2026-12-06-PP-958-cut-rust-compile-cost"]
relates_to: ["work-item:PP-954", "work-item:PP-959", "work-item:PP-960"]
tags: ["build-system", "performance", "rust", "cargo", "dev-builds", "clippy", "measurement"]
revision: "b6cafdcb2a144ce90aea84b159e96d446f8225fd"
repository: "accelerator"
last_updated: "2026-12-10T17:58:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Cut Rust Compile Cost Implementation Plan

## Overview

A cold `mise run` saturates the CPU. Its stable debug builds of `cli/`
binaries run as up to five separate cargo invocations, plus in-pytest builds,
all queueing on `cli/target/debug/.cargo-lock`. This plan:

1. merges the debug builds that tasks consume into one `cargo build` behind
   one leaf, `build:cli:dev`, which `build_launcher()` also runs, and gives
   every integration lane and eval that runs a debug cli binary an edge to it;
2. lets the hooks lane claim the shim the mise build made, instead of calling
   cargo itself;
3. drops the visualiser's `--all-features` clippy pass, which the workspace
   pass already covers;
4. trials `debug = "line-tables-only"` for dependencies, and adopts it only
   when every targeted cold build with it uses less CPU than every one
   without, and the full cold run does not slow down;
5. measures the whole change against cold records on the same base.

## Progress

Phases 1–6 are implemented and verified, and `mise run` exits 0 at the final
commit. One check stays open: PP-959's launcher check in Phase 6, which needs
a commit in the main workspace.

- **Rebase.** The branch was rebased from 1.24.0-pre.117 onto
  1.24.0-pre.121 (`main` `31a46005`) after Phase 4, so the Phase 1 record
  was retaken on the new base, `zqmsykks` (`9a0a13a2`). Every kept record
  measures that base or this branch on it.
- **Records** under `meta/measurements/`, all cold, devtools, IntelliJ
  closed:

  | Record | Runs | Tree | Units |
  |---|---|---|---|
  | `build_2026-12-10T155755Z_engywook_cold_devtools.json` | 1 | base (Phase 1) | 2041 |
  | `build_2026-12-10T161100Z_engywook_cold_devtools.json` | 3 | base (timing, unit baseline) | 1929, 1929, 1921 |
  | `build_2026-12-10T163440Z_engywook_cold_devtools.json` | 3 | tip, "without" | 1927, 1913, 1913 |
  | `build_2026-12-10T170318Z_engywook_cold_devtools.json` | 3 | setting, "with" | 2316, 1883, 1882 |
  | `build_2026-12-10T173440Z_engywook_cold_devtools.json` | 1 | final (after) | 1883 |

- **Debug-info trial: adopted.** Every targeted build with the setting used
  fewer CPU seconds than every one without (203.91 at most, against 213.10
  at least), and the with median, 449.3 s, stayed under the 488.0 s
  ceiling.
- **Deviations from the plan as written:**
  - The Phase 1 record counted about 112 units of `pup:check` rebuilding
    `cli/.pup` after the rebase, so the base timing record is the unit
    baseline (see "Races between mise tasks").
  - Runs of one record differ by up to 14 units, not the shim's 2, so the
    tolerance was widened rather than records retaken.
  - A fresh after record was taken, because the "with" record's first run
    counted `pup:check`'s catch-up after the `Cargo.toml` change.
  - `tasks/shared/dev_builds.py`'s module docstring is a summary line and a
    body, which ruff's D205 requires, and `test_artefacts.py`'s sentinel is
    `_CargoReachedError`, which N818 requires.
  - In a full run the lanes behind `build:cli:dev` start later, queueing for
    mise's 8 job slots once it ends, so they finish later while the whole
    run's wall-clock is unchanged. The work item's Drafting Notes record the
    figures.

## Current State Analysis

**The debug builds.**
- `tasks/shared/dev_builds.py:55-65` defines `DEV_BUILDS`, one group per
  binary. `cargo_build_command` (`:68-78`) already accepts many binaries.
- `cli_dev` (`tasks/build.py:315-330`) runs one group, chosen by `--group`.
- Eleven leaves run it: `build:cli:dev` and `build:cli:<token>:dev`
  (`mise.toml:231-273`).
- Lanes depend on per-binary leaves (`mise.toml:399-584`). The evals
  `eval:citing-once` and `eval:ask-and-report` also need
  `build:cli:migrate:dev`.
- `test:integration:entrypoint` and `test:integration:skill-invocation`
  depend only on `deps:install:python` (`mise.toml:434-445`). They build the
  launcher in-fixture, so on a cold run they race the leaves for the lock.
- The collaboration, design, linear, jira and shortcut leaves have no
  dependants.
- `SUBBINARIES`, `_LOOPBACK_SEAMED` and `_PACKAGES_NAMED_AFTER_THEIR_DIRECTORY`
  model every dispatched sub-binary. Two other modules use that model:
  - `tasks/eval/toolchain.py:9,18-19` picks binary names out of it;
  - `tests/integration/release_guard/test_release_guard.py:21-26` builds
    every seamed binary from `(LAUNCHER, *SUBBINARIES)`.

  So the model must stay whole, and the dev build selects from it.

**The in-pytest builds** (`tests/support/artefacts.py:68-107`).
- `build_launcher()` runs `--bin accelerator --features
  accelerator/test-loopback`.
- `build_shim()` runs `-p accelerator-verify`, against `CLI_MANIFEST`, a
  second name for `CLI_WORKSPACE_CARGO_TOML`. Nothing else uses
  `CLI_MANIFEST`.
- Both run with `--quiet` and captured output, and memoise per process.
- The shim reaches suites three ways: the `installation_fixtures` plugin's
  `shim_bin` (hooks, entrypoint, skill-invocation, tasks), direct calls in
  the tasks suites (`test_manifest.py`, `test_signing.py`, `test_github.py`),
  and `test_built_artefacts.py`, which tests `build_shim()` itself.
- `claim_task_built` copies whatever sits at `cli/target/debug/<binary>`. A
  stale copy left by a removed leaf is copied as readily as a fresh one.

**What the unit graph shows.** Measured during planning with the research's
method (`cargo +nightly-2026-01-22 build --unit-graph`):

| Selection | Distinct units | Units it needs that the merged build lacks |
|---|---|---|
| merged: launcher, vcs, work, corpus, research, migrate, shim, both loopback features | 501 | — |
| `build_launcher()` today | 471 | 11: the launcher's build-script chain (vergen, vergen-gitcl, time, time-core, deranged, num-conv, powerfmt, `accelerator`'s build script) |
| `build_shim()` today, `-p accelerator-verify` | 2 | 0 |

So `build_launcher()` must run the merged command. If it didn't, it and
`build:cli:dev` would rebuild those 11 units and relink the launcher each
time either one ran. `build_shim()` needs no change of selection: its units
already sit inside the merged build, so after `mise run` it is a no-op
freshness check. Giving it the merged command would make bare
`test:unit:tasks` runs, and CI's unit job, compile about 500 debug units to
get a 2-unit binary.

The shim's two units match only because `accelerator-verify` depends on
`minisign-verify` alone, and no member enables a feature on it. If one did,
the merged resolve and the `-p` resolve would differ, and each build would
relink the shim over the other.

**The measurement race.** `measure:build` counts only units whose
`Compiling` line prints under a mise `[task]` prefix. An in-pytest build
prints nothing. Whichever cargo process takes the lock first compiles the
shared units, and the rest find them fresh. So today's unit totals depend on
whether `build:cli:dev` or the entrypoint lane's `build_launcher()` won.

**Clippy.**
- `tasks/lint/server.py:15-18` runs two passes over the visualiser
  manifest: `--all-features` and default features.
- `tasks/lint/cli.py:5-8` runs `--workspace --all-targets --all-features`,
  which includes the visualiser. The visualiser is a workspace member with
  its own `[lints.clippy]` table, which applies under either invocation.
- No unit test covers either lint task.

**Profiles.**
- `cli/Cargo.toml:298-305` holds `[profile.release]` and
  `[profile.dev.package.minisign-verify] opt-level = 3`.
- `tests/unit/tasks/test_cargo_profiles.py` pins the override.

**Measurement.**
- `measure:build` (`tasks/measure.py:3705-3771`) counts `Compiling`,
  `Checking` and `Documenting` lines under a mise `[task]` prefix.
- `--cache-state cold` deletes `cli/target` and the frontend caches before
  every timed run.
- `--keep` writes the record under `meta/measurements/`. Each run in the
  record holds `unit_totals`, and per task its `units` and
  `lock_wait_seconds`, parsed from cargo's `Blocking waiting for file lock`
  lines with the timestamp and ANSI codes stripped
  (`tasks/shared/build_measurement/timeline.py:307-318,367`).
- Each line of a kept `run-*.log` starts with a timestamp, not the `[task]`
  prefix (`timeline.py:194-195`).
- `measure:compare-builds` prints unit totals only when every run within
  each record agrees on them. For timings it gives a noise verdict:
  `within` when the new median lies inside the previous record's min–max,
  `beyond` otherwise, and unjudged against a single-run record
  (`tasks/shared/build_measurement/comparison.py:152-157`). `--task` adds a
  task's duration. It does not report lock waits.

## Desired End State

- `mise.toml` has one debug cli leaf, `build:cli:dev`. It runs
  `invoke build.cli-dev`, which runs:
  `cargo build --manifest-path <repo>/cli/Cargo.toml --bin accelerator
  --bin accelerator-vcs --bin accelerator-work --bin accelerator-corpus
  --bin accelerator-research --bin accelerator-migrate
  --bin accelerator-verify --features
  accelerator/test-loopback,accelerator-research/test-loopback`.
- Every integration lane and eval that runs a debug cli binary depends on
  `build:cli:dev` alone, the entrypoint and skill-invocation lanes included.
- `build_launcher()` runs that same command. `build_shim()` builds the shim
  package alone, from the same model and manifest.
- `claim_task_built` refuses any binary the dev build does not make, and a
  test holds every binary the eval toolchain names to the dev build.
- The hooks lane gets its shim through `claim_task_built`, and a lane-wide
  guard fails any hooks test that builds through `tests.support.artefacts`.
- `lint:server:check` runs one clippy pass, with default features, and a
  test pins that `lint:cli:check` keeps linting the visualiser under
  `--all-features`.
- The dependency debug-info setting is in `cli/Cargo.toml` and pinned in
  `test_cargo_profiles.py` only if the trial's rule adopted it.
- `meta/measurements/` holds:
  - the before record, cold, `--runs 1`, on the base commit, which supplies
    the test counts and collected test IDs;
  - three back-to-back `--runs 3` cold records: the base timing record,
    which is also the unit baseline, the trial's "without" and the trial's
    "with";
  - the after record, cold, `--runs 1`, at the final commit.
- The work item's requirements and acceptance criteria match the shim
  decision, the measurement race and the trial's rule.

The base timing record is taken on the base commit in this same workspace,
so it shares the tip records' path and every cache that cold mode leaves in
place.

Verify the end state with Phase 6:
- the after record compared with the base timing record;
- the base timing record compared with the "without" record;
- a recount of compile configurations (13, against 18);
- the collected test IDs;
- the named feature tests;
- PP-959's no-recompile checks.

### Key Discoveries:

- `cargo_build_command` already joins many binaries and their features
  (`tasks/shared/dev_builds.py:68-78`). The merge changes which binaries form
  the build, not how the command is made.
- `test_release_guard.py:21-26` and `tasks/eval/toolchain.py:9` depend on
  `SUBBINARIES` modelling every sub-binary, so it stays.
- An installation copies the shim to `bin/accelerator-verify-<alias>`
  (`tests/integration/support/installation.py:240-241`), so a claimed shim's
  file name, `task-built-accelerator-verify`, is harmless.
- `test_vcs_detect_hook.py` is the only hooks module that uses
  `new_installation`, and so `shim_bin`. It takes `shim_bin` from the
  `installation_fixtures` plugin, which a `conftest.py` fixture of the same
  name overrides for every test beneath it.
- `build_shim()` calls `_cargo_build` through the `artefacts` module's
  globals, so patching `artefacts._cargo_build` intercepts it even though
  `installation_fixtures` imports `build_shim` by name.
- `_cargo_build` reaches cargo through `artefacts.subprocess.run`, after
  `require("cargo")`. A test that patches both, with the repo's
  `monkeypatch.setattr(module.subprocess, "run", record)` idiom, records the
  argument vector without needing or running cargo.
- `--cache-state cold` deletes only `cli/target` and the visualiser
  frontend's caches (`tasks/measure.py:3730-3736`). Other gitignored state,
  such as `.venv` and `docs-site/node_modules`, persists per workspace, so
  records compare fairly only within one workspace.
- The design-automation lane caches about 325 MB of Playwright trees under
  `cli/target/design-automation-cache/` (`tasks/README.md:1138-1143`), so
  each cold run downloads them again.
- `tasks` is importable from every pytest lane (`pyproject.toml:65-66`,
  `pythonpath = ["."]`), so `tests/support/artefacts.py` can import the dev
  build's command.
- `cargo build --config 'profile.dev.package."*".debug="line-tables-only"'`
  applies the trial's setting to one invocation without editing
  `Cargo.toml`, so with-and-without builds can be interleaved.
- `warm-no-op-tasks.golden.json` is a captured run that "is never edited by
  hand" (`tests/unit/tasks/shared/build_measurement/test_captured_run.py:17`).
  It keeps the old leaf names.
- CI's `check-server` job runs `server:check` alone
  (`.github/workflows/main.yml:240-250`), and `check-cli` runs `cli:check`.
  Both run on every PR, so the `dev-frontend` arms are still linted in CI.
- CI runs every integration lane in one `mise run test:integration` job per
  OS (`.github/workflows/main.yml:128-129`). The lanes share one runner and
  one `cli/target`, and PP-954's 58.8 s hooks lock wait was measured there.
- `test_registration_docs.py` pins each registration point that the
  sub-binary checklist names, through `_NAMED` and `_RESOLVES`.
- `tests/unit/tasks/test_lint.py` has a module-level `ctx` fixture and a
  `_command(ctx)` helper that its `Test<Tool>Task` classes share, and it
  aliases its imports of `tasks.lint` modules.

## What We're NOT Doing

- Building the five dev binaries no task consumes (collaboration, design,
  linear, jira, shortcut). That would add about 41 units.
- Widening `build_shim()`'s selection, or giving the tasks and unit-tasks
  suites a build edge. They keep building the shim in-fixture, so a bare
  `test:unit:tasks` builds only the shim's package.
- Having the entrypoint and skill-invocation lanes claim the shim. They keep
  `build_shim()`, a freshness check behind their new edge, so they still run
  standalone under a bare `uv run pytest`, and entrypoint keeps testing
  `build_shim()` itself.
- Removing the tasks suites' 2-unit shim race structurally. Phase 1, 5 and 6
  recognise it instead (see Implementation Approach).
- Separate target directories. They would end the lock waits, but compile
  the shared graph again.
- Making `measure:build` count the in-pytest or release-guard builds.
- Unifying the visualiser's build and test resolves (V1 and V2).
- Measuring `pup:check`'s `cli/.pup` configuration.
- Finding a lane for the `flow_seam.rs` negative tests that compile out
  under `--all-features`.
- Regenerating the captured `warm-no-op-*.golden*` fixtures.
- Touching `[profile.release]`, `debug-assertions`, or the
  `minisign-verify` override.
- Routing release-guard's argument assembly
  (`test_release_guard.py:37-60`) through `cargo_build_arguments`. It adds a
  release profile, its own target directory and every seamed binary.
  Folding those in is a separate refactor of an integration test.
- Interleaving the full-run records. `measure:compare-builds` compares whole
  records, and each record is one block of runs. The three records are taken
  back to back on a quiet host instead, and the targeted timings that decide
  the trial are interleaved.
- Deciding the debug-info trial on Linux. The work item targets the cold
  local `mise run`, so the decision is taken on the developer host. Linux
  CI is expected to gain at least as much (see Performance Considerations).

## Implementation Approach

Measure first, then make the structural changes, then run the debug-info
trial on top of them, then verify.

Ordering:
- Phases 2 and 3 can merge in either order after Phase 1.
- Phase 4 needs Phase 3. Until Phase 3 lands, no mise build makes the shim
  that Phase 4 claims.
- Phase 3 has to ship whole. If the leaves moved without `build_launcher()`,
  two different commands would relink `cli/target/debug/accelerator`
  against each other.
- Phase 5's "without" record needs Phases 2–4 in place, so the setting is
  the only difference between its two trial records.

Every phase leaves `mise run` green.

Every structural phase starts from a failing test. Some tests pin behaviour
that already holds, so they pass from the start, and each phase names them
as characterisation tests. The one exception to test-first is Phase 5's
build times, which lie in what cargo does, not in what the code says.

**Same base.** Every record is taken on one base commit, with only this
branch's changes on top. If the branch is rebased onto a new trunk between
records, retake the earlier ones on the new base. Trunk changes alter the
unit counts, and a comparison across bases would credit or charge this
branch for them. `measure:compare-builds` does not check bases, so name the
base in each kept record's commit message.

**Reading a record.** Per-run unit totals, summed over the three kinds as
`compare-builds` sums them, and the units the debug-build leaves compiled:

```bash
jq '.runs[] | {
  index,
  total: ([.unit_totals[]] | add),
  dev_leaves: ([.tasks | to_entries[]
    | select(.key | test("^build:cli:.*dev$"))
    | .value.units.compiling] | add)
}' <record>
```

On the before tree `dev_leaves` sums the five racing per-binary leaves that
`default` reaches (`migrate:dev` runs only under the evals); after Phase 3
it is `build:cli:dev` alone.

`dev_leaves` counts `Compiling` lines, not unit-graph units. Build-script
runs print no line, and cargo prints one line per package per invocation,
so the count sits well below the graph's 500 or so, likely in the low to mid
400s. It is a sanity figure, not the race detector.

**Detecting the launcher race.** On the before tree, `build_launcher()` and
the `build:cli:dev` leaf run the identical selection. If the leaf runs
first it compiles at least the `accelerator` binary; if an in-pytest
launcher build ran first, whether before every leaf or after some of them,
the leaf finds everything fresh and compiles nothing. So a run lost the race
exactly when:

```bash
jq '.runs[] | {index, launcher_race_lost: (.tasks["build:cli:dev"].units.compiling == 0)}' <record>
```

After Phase 3 the edge orders `build:cli:dev` before every in-pytest
launcher build, so the leaf cannot lose this race.

Lock waits, per run and task:

```bash
jq -r '.runs[] | .index as $run | .tasks | to_entries[]
  | select(.value.lock_wait_seconds > 0)
  | "\($run) \(.key) \(.value.lock_wait_seconds)"' <record>
```

These see only the waits printed under a `[task]` prefix. The in-pytest
builds run `--quiet` with captured output, so their waits never reach a log.
Those show up only in their lanes' durations.

**The known shim race.** The tasks suites build the shim in-fixture and have
no build edge. When one reaches the lock before `build:cli:dev`, the shim's
units compile silently: `minisign-verify` before Phase 3, and
`minisign-verify` and `accelerator-verify` after it. Before Phase 3 the
entrypoint and skill-invocation lanes' `build_shim()` can win it too. So runs
can differ by up to 2 units, all in `dev_leaves`.

**Races between mise tasks.** Taking the records showed a wider source of
variation. mise tasks sharing `cli/target` race for shared packages, such
as `build:server:dev` and `build:cli:dev`, `lint:server:check` and
`lint:cli:check`, and the two visualiser test lanes. Cargo prints one line
per package per invocation, so a record's runs differ by up to about 15
units. A retake does not narrow that, so records are not retaken for it.
`pup:check` builds into `cli/.pup`, which cold mode keeps, so the first run
after its inputs change counts its catch-up too; each unit record is taken
after `pup:check` has built for the measured tree. The base timing record,
not Phase 1's, is the unit baseline: Phase 1's counted about 112 units of
that catch-up after the rebase.

---

## Phase 1: Take the before record

### Overview

Take a cold baseline of today's tree on the branch's base commit, and keep
it. It supplies the test counts and the collected test IDs. The wall-clock
and unit baselines come from the base timing record, taken later, back to
back with the trial's records.

Taken first on 1.24.0-pre.117, then retaken on 1.24.0-pre.121 after the
rebase. Its unit total includes `pup:check`'s catch-up after the rebase, so
it is not the unit baseline.

### Changes Required:

#### 1. Cold before record

On the base commit, with no other build running and the usual host
settings:

```bash
mise run measure:build -- --cache-state cold --runs 1 --keep --host-settings devtools
```

Commit the record it writes under `meta/measurements/`, named
`build_<timestamp>_<host>_cold_devtools.json`. Name the base commit in the
commit message.

Keep the run's log directory, `.accelerator-measure/build/<run-id>/`, until
Phase 6. Its `run-1.log` gives the per-lane test counts.

#### 2. Collected test IDs

On the same commit:

```bash
uv run pytest --collect-only -q tests/unit tests/integration | grep '::' > .accelerator-measure/collected-before.txt
```

Keep the file until Phase 6.

### Success Criteria:

#### Automated Verification:

- [x] The record exists and parses:
      `mise run measure:compare-builds -- <record> <record>` exits 0 and
      prints unit-totals lines.

#### Manual Verification:

- [x] The record's `cache_state` is `cold`, and its run recorded no failed
      task. If a task failed, fix the cause or note it, and retake the
      record.
- [x] The run did not lose the launcher race: `build:cli:dev` compiled at
      least one unit (see "Detecting the launcher race" in Implementation
      Approach). If it compiled none, the entrypoint or skill-invocation
      lane's `build_launcher()` compiled launcher units silently, and the
      total is understated. Retake the record.
- [x] Note `dev_leaves`, for Phase 6.
- [x] Record the per-lane test counts from `run-1.log`, for Phase 6. Read
      each lane's summary line under its `[task]` prefix: pytest's
      `N passed`, nextest's `N tests run`, libtest's `test result: ok. N
      passed`, and the node and vitest totals.

---

## Phase 2: Drop the visualiser `--all-features` clippy pass

### Overview

`lint:server:check` lints only the default-feature configuration. The
`dev-frontend` arms stay linted by `lint:cli:check`'s workspace
`--all-features` pass, and a test now pins that pass's shape.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_lint.py`

Add beside the existing `Test<Tool>Task` classes, using the module's `ctx`
fixture and `_command` helper:

```python
from tasks.lint import cli as lint_cli
from tasks.lint import server as lint_server
from tasks.shared.paths import CARGO_TOML


class TestServerClippyTask:
    def test_lints_the_default_feature_configuration_alone(self, ctx):
        lint_server.check(ctx)

        ctx.run.assert_called_once_with(
            f"cargo clippy --manifest-path {CARGO_TOML} --all-targets "
            "-- -D warnings",
            warn=True,
            pty=False,
        )

    def test_a_clippy_finding_fails_the_check(self, ctx):
        ctx.run.return_value = MagicMock(exited=101)

        with pytest.raises(Exit, match="clippy"):
            lint_server.check(ctx)


class TestWorkspaceClippyTask:
    def test_lints_the_visualisers_dev_frontend_arms(self, ctx):
        lint_cli.check(ctx)

        arguments = shlex.split(_command(ctx))
        assert {"--workspace", "--all-features"} <= set(arguments)
        assert "--exclude" not in arguments
```

`test_lints_the_default_feature_configuration_alone` is the red test. It
fails today, because there are two calls. The other two are
characterisation tests. They pass today, and they hold that behaviour
through the change: a finding still fails the check, and the workspace pass
keeps the visualiser under `--all-features`.

#### 2. One pass

**File**: `tasks/lint/server.py`

```python
@task
def check(context: Context) -> None:
    """Lint the visualiser with clippy under its default features.

    The default `embed-dist` configuration compiles the embedded-frontend
    arms of `src/assets.rs`, which `lint:cli:check`'s workspace-wide
    `--all-features` pass compiles out. That pass already lints the
    `dev-frontend` arms.
    """
    result = context.run(
        f"cargo clippy --manifest-path {CARGO_TOML} --all-targets "
        "-- -D warnings",
        warn=True,
        pty=False,
    )
    if result.exited != 0:
        raise Exit("clippy reported findings", code=1)
```

In `fix`'s docstring, replace "surface via `server:check`" with "surface via
`cli:check`".

#### 3. Descriptions and comments

- `mise.toml`, `lint:server:check` description:
  `"Lint the visualiser with clippy under its default features, -D warnings
  (gated on a dist stub, not a full SPA build; lint:cli:check lints its
  dev-frontend arms)"`.
- `mise.toml`, `lint:server:fix` description: change
  `surface via server:check` to `surface via cli:check`.
- `.github/workflows/main.yml:240-243`: change the comment to say that
  `server:check` runs one clippy pass, which is a cold compile.

### Success Criteria:

#### Automated Verification:

- [x] `TestServerClippyTask.test_lints_the_default_feature_configuration_alone`
      fails before the change and passes after it. The other two pass
      throughout:
      `mise run test:unit:tasks --filter "ServerClippy or WorkspaceClippy"`
- [x] `mise run server:check` and `mise run cli:check` pass.
- [x] `mise run build-system:check` passes.
- [x] `mise run` exits 0.

#### Manual Verification:

- [x] Put a deliberate clippy finding inside a
      `#[cfg(feature = "dev-frontend")]` item in the visualiser. Check that
      `mise run cli:check` reports it and `mise run server:check` does not.
      Then revert the finding. This confirms where the coverage now lives.

---

## Phase 3: Merge the debug builds into one `build:cli:dev`

### Overview

One `cargo build` of the seven binaries that tasks run, behind one leaf.
`build_launcher()` runs the same command, and every integration lane and
eval that runs a debug cli binary, including the lanes that build the
launcher in-fixture, depends on the leaf. Claims refuse binaries outside the build, and a test
holds the eval toolchain to it. The work item is amended here, because this
phase makes the shim decision.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_dev_builds.py`

Remove:
- `test_every_dispatched_subbinary_but_the_server_has_a_dev_build`
- `test_the_launcher_build_is_the_launcher_alone`
- `TestCliDevTask.test_runs_the_named_build`
- `TestCliDevTask.test_defaults_to_the_launcher`
- `TestCliDevTask.test_refuses_an_unknown_build_naming_the_known_ones`
- the module's `_SERVER` constant, which only the first of these used

Rewrite `test_one_cargo_build_covers_every_binary_and_feature` and
`test_a_build_without_seams_passes_no_feature_flag` to assert on
`cargo_build_arguments(...)` tuples rather than command strings. The string
form is then pinned once, by `test_the_command_and_the_arguments_are_one_build`,
and a checkout path that needs shell quoting breaks no test.

Widen the parametrisation of `test_each_binary_is_declared_by_its_package`
and `test_a_binary_carries_the_loopback_seam_exactly_when_its_package_has_it`
to `(LAUNCHER, *SUBBINARIES, SHIM)`.

Add:

```python
def test_the_dev_build_holds_every_binary_a_task_runs():
    assert [binary.name for binary in DEV_BUILD] == [
        "accelerator",
        "accelerator-vcs",
        "accelerator-work",
        "accelerator-corpus",
        "accelerator-research",
        "accelerator-migrate",
        "accelerator-verify",
    ]


def test_the_dev_build_is_one_cargo_build_with_its_loopback_seams():
    assert cargo_build_arguments(DEV_BUILD) == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--bin",
        "accelerator",
        "--bin",
        "accelerator-vcs",
        "--bin",
        "accelerator-work",
        "--bin",
        "accelerator-corpus",
        "--bin",
        "accelerator-research",
        "--bin",
        "accelerator-migrate",
        "--bin",
        "accelerator-verify",
        "--features",
        "accelerator/test-loopback,accelerator-research/test-loopback",
    )


def test_the_command_and_the_arguments_are_one_build():
    assert shlex.split(cargo_build_command(DEV_BUILD)) == list(
        cargo_build_arguments(DEV_BUILD)
    )


def test_the_shim_alone_is_its_package_from_the_workspace():
    assert cargo_package_build_arguments(SHIM) == (
        "cargo",
        "build",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "-p",
        "accelerator-verify",
    )


def _minisign_verify_entries(manifest: dict) -> list:
    tables = [
        manifest.get("dependencies", {}),
        manifest.get("build-dependencies", {}),
    ]
    for target in manifest.get("target", {}).values():
        tables += [
            target.get("dependencies", {}),
            target.get("build-dependencies", {}),
        ]
    return [
        table["minisign-verify"]
        for table in tables
        if "minisign-verify" in table
    ]


def _forwarded_features(manifest: dict) -> list[str]:
    return [
        feature
        for features in manifest.get("features", {}).values()
        for feature in features
    ]


def test_the_shim_built_alone_needs_no_unit_beyond_the_dev_build():
    workspace = load_toml(CLI_WORKSPACE_CARGO_TOML)
    assert isinstance(
        workspace["workspace"]["dependencies"]["minisign-verify"], str
    )
    manifests = _manifests_by_package()
    assert set(manifests[SHIM.package]["dependencies"]) == {"minisign-verify"}
    for manifest in manifests.values():
        assert all(
            entry == {"workspace": True}
            for entry in _minisign_verify_entries(manifest)
        )
        assert not any(
            feature.startswith(("minisign-verify/", "minisign-verify?/"))
            for feature in _forwarded_features(manifest)
        )


class TestCliDevTask:
    @pytest.fixture
    def ctx(self, mocker):
        return mocker.MagicMock(spec=Context)

    def test_runs_the_dev_build(self, ctx):
        cli_dev(ctx)
        ctx.run.assert_called_once_with(cargo_build_command(DEV_BUILD))
```

Imports gain
`shlex`, `DEV_BUILD`, `SHIM`, `cargo_build_arguments` and
`cargo_package_build_arguments`. They lose `DEV_BUILDS`,
`DISPATCHED_SUBBINARIES` and `Exit`.

**File**: `tests/unit/tasks/test_artefacts.py` (new, after
`test_guard_commands.py`'s precedent of naming a `tests/support` module's
tests after it)

```python
import shlex

import pytest
from invoke import Context

from tasks.build import cli_dev
from tasks.shared.dev_builds import SHIM, cargo_package_build_arguments
from tests.support import artefacts


class _CargoReached(Exception):
    pass


@pytest.fixture
def no_claims(monkeypatch):
    monkeypatch.setattr(artefacts, "_CLAIMED", {})


@pytest.fixture
def cargo_calls(monkeypatch, no_claims):
    calls = []

    def record(arguments, **_):
        calls.append(arguments)
        raise _CargoReached

    monkeypatch.setattr(artefacts, "require", lambda _: None)
    monkeypatch.setattr(artefacts.subprocess, "run", record)
    return calls


def test_the_in_pytest_launcher_build_is_the_mise_dev_build(
    cargo_calls, mocker
):
    ctx = mocker.MagicMock(spec=Context)
    cli_dev(ctx)

    with pytest.raises(_CargoReached):
        artefacts.build_launcher()

    assert cargo_calls == [
        [*shlex.split(ctx.run.call_args.args[0]), "--quiet"]
    ]


def test_the_in_pytest_shim_build_builds_the_shim_alone(cargo_calls):
    with pytest.raises(_CargoReached):
        artefacts.build_shim()

    assert cargo_calls == [[*cargo_package_build_arguments(SHIM), "--quiet"]]


def test_a_claim_of_a_binary_the_dev_build_does_not_make_fails():
    with pytest.raises(pytest.fail.Exception, match="_DEV_BUILT"):
        artefacts.claim_task_built("accelerator-jira")
```

The fixture replaces only the process boundary and the check that cargo is
installed, so each test exercises the real builder down to the argument
vector it would hand cargo, on any machine.

**File**: `tests/unit/tasks/test_eval_toolchain.py`

```python
def test_every_toolchain_binary_is_one_the_dev_build_makes(
    tmp_path: Path,
) -> None:
    toolchain = Toolchain.debug(tmp_path)
    debug = tmp_path / "cli/target/debug"

    debug_binaries = {
        getattr(toolchain, field.name).name
        for field in fields(Toolchain)
        if getattr(toolchain, field.name).parent == debug
    }
    assert debug_binaries <= DEV_BUILD_NAMES
```

with `from dataclasses import fields` and
`from tasks.shared.dev_builds import DEV_BUILD_NAMES`. Deriving the binaries
from the dataclass's fields means a field added later is covered without
editing the test. This test is the eval toolchain's guard: the toolchain
itself keeps looking its names up in `SUBBINARIES`.

**File**: `tests/unit/tasks/test_mise.py`

Replace `_CLI_DEV_BUILDS` and `_EVAL_CLI_DEV_BUILDS`, and their two
parametrised tests, with:

```python
_DEV_BUILD_LEAF = "build:cli:dev"

# Without this edge a lane runs a stale or missing binary.
_LANES_RUNNING_DEV_BINARIES = {
    "test:integration:conformance",
    "test:integration:design-automation",
    "test:integration:entrypoint",
    "test:integration:evals",
    "test:integration:eval-fixtures",
    "test:integration:hooks",
    "test:integration:research",
    "test:integration:research-exhaustive",
    "test:integration:skill-invocation",
    "test:integration:visualiser",
}

# Kept apart so the lane set classifies exactly the test:integration:* lanes.
_EVALS_RUNNING_DEV_BINARIES = {"eval:ask-and-report", "eval:citing-once"}


@pytest.mark.parametrize(
    "task",
    sorted(_LANES_RUNNING_DEV_BINARIES | _EVALS_RUNNING_DEV_BINARIES),
)
def test_a_task_running_dev_binaries_depends_on_the_dev_build(mise, task):
    assert _cli_dev_builds(mise, task) == {_DEV_BUILD_LEAF}


def test_the_dev_build_leaf_runs_the_dev_build(mise):
    assert mise["tasks"][_DEV_BUILD_LEAF]["run"] == "invoke build.cli-dev"


def test_the_dev_build_is_the_only_cli_dev_leaf(mise):
    leaves = {
        name
        for name in mise["tasks"]
        if name.startswith("build:cli:") and name.endswith(":dev")
    }
    assert leaves == {_DEV_BUILD_LEAF}
```

Then make the vocabulary one piece:
- Rename `_NO_LAUNCHER_NEEDED` to `_LANES_NEEDING_NO_DEV_BUILD`, and move
  `test:integration:entrypoint` and `test:integration:skill-invocation` out
  of it.
- Its comment becomes "Integration tasks that deliberately need no dev
  build, each with a reason. Every test:integration:* task must appear in
  exactly one of the two." The fixture-size comment and reason say "reaches
  no dev binary" instead of "reaches no launcher", and the release-guard
  reason says "apart from the dev build".
- Rename `test_every_integration_task_declares_its_launcher_need` to
  `test_every_integration_lane_declares_whether_it_runs_dev_binaries`.
- Rename `test_the_two_launcher_sets_are_disjoint` to
  `test_the_two_lane_sets_are_disjoint`.
- Rename `test_task_needing_no_launcher_omits_the_build_edge` to
  `test_a_lane_needing_no_dev_build_omits_its_edge`, and change its message
  from "is recorded as needing no prebuilt launcher" to "is recorded as
  needing no dev build".
- Point all three at the renamed sets, and update their assertion message
  strings to name `_LANES_RUNNING_DEV_BINARIES` and
  `_LANES_NEEDING_NO_DEV_BUILD`.

Remove `_LAUNCHER`, `_dev_build_leaf`,
`test_every_dev_build_has_a_leaf_running_it` and
`test_every_cli_dev_leaf_names_a_dev_build`, and drop the `DEV_BUILDS`
import. The two old comments above the removed dicts go with them.

**File**: `tests/unit/tasks/test_registration_docs.py`

Add `"_DEV_BUILT"` to `_NAMED`, and
`("tasks/shared/dev_builds.py", "_DEV_BUILT")` to `_RESOLVES`.

**Which tests go red, and how.**
- `test_dev_builds.py`, `test_artefacts.py` and `test_eval_toolchain.py` go
  red at collection, with an `ImportError`.
- Items 2 and 3 are one green step. `tasks/__init__.py` imports
  `tasks.build`, which imports the `DEV_BUILDS` that item 2 deletes, so
  between the two items no module under `tasks` imports, and every test
  that imports one fails at collection. After item 3 the collection errors
  clear.
- All three `test_artefacts.py` tests then stay red until item 5: today's
  `_cargo_build` orders its arguments differently, and `claim_task_built`
  refuses nothing.
- In `test_mise.py`, the edge tests for the lanes and evals that change
  edges go red, as do `test_the_dev_build_leaf_runs_the_dev_build` and
  `test_the_dev_build_is_the_only_cli_dev_leaf`.
- `test_registration_docs.py`'s new cases go red until items 2 and 7.
- Characterisation tests that pass from the start: the three renamed
  `test_mise.py` tests, and the edge test's cases for
  `test:integration:design-automation` and `test:integration:visualiser`,
  which already depend on `build:cli:dev` alone.
- `test_the_shim_built_alone_needs_no_unit_beyond_the_dev_build` is a
  characterisation test of the manifests. It errors at collection with the
  rest of its module until `SHIM` exists, then passes.

#### 2. The dev build

**File**: `tasks/shared/dev_builds.py`

Keep `DevBinary`, `_subbinary`, `LAUNCHER`, `SUBBINARIES`,
`_LOOPBACK_SEAMED` and `_PACKAGES_NAMED_AFTER_THEIR_DIRECTORY`. Replace
`DEV_BUILDS` and `cargo_build_command` with:

```python
_SUBBINARY_BY_TOKEN = dict(zip(_SUBBINARY_TOKENS, SUBBINARIES, strict=True))

_DEV_BUILT = ("vcs", "work", "corpus", "research", "migrate")

SHIM = DevBinary("accelerator-verify", package="accelerator-verify")

DEV_BUILD: tuple[DevBinary, ...] = (
    LAUNCHER,
    *(_SUBBINARY_BY_TOKEN[token] for token in _DEV_BUILT),
    SHIM,
)

DEV_BUILD_NAMES = frozenset(binary.name for binary in DEV_BUILD)


def cargo_build_arguments(
    binaries: Iterable[DevBinary],
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> tuple[str, ...]:
    binaries = tuple(binaries)
    features = [f for binary in binaries for f in binary.features]
    return (
        "cargo",
        "build",
        "--manifest-path",
        str(manifest),
        *(arg for binary in binaries for arg in ("--bin", binary.name)),
        *(("--features", ",".join(features)) if features else ()),
    )


def cargo_build_command(
    binaries: Iterable[DevBinary],
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> str:
    return shlex.join(cargo_build_arguments(binaries, manifest))


def cargo_package_build_arguments(
    binary: DevBinary,
    manifest: Path = CLI_WORKSPACE_CARGO_TOML,
) -> tuple[str, ...]:
    return (
        "cargo",
        "build",
        "--manifest-path",
        str(manifest),
        "-p",
        binary.package,
    )
```

`_DEV_BUILT` follows `_LOOPBACK_SEAMED`'s pattern: a tuple of tokens named
for the property it selects. A token missing from the model fails at import
with a `KeyError`, so the dev build can only select modelled sub-binaries.
`DEV_BUILD_NAMES` is the one membership query: the in-pytest claims and the
eval toolchain's test both ask it, rather than each deriving the set.

Change the module docstring to: `"""The cli/ binaries the build system
models, and the one debug build of them the test lanes and evals run."""`.
Delete the `_LOOPBACK_SEAMED` comment. Its reason, two debug builds
overwriting each other's binary, no longer applies, and
`test_a_binary_carries_the_loopback_seam_exactly_when_its_package_has_it`
enforces the invariant. Drop the now-unused `Mapping` and
`MappingProxyType` imports, and import `shlex`.

#### 3. The task

**File**: `tasks/build.py`

```python
@task
def cli_dev(context: Context) -> None:
    """Build the debug cli binaries the test lanes and evals run.

    One cargo invocation, so they compile in a single parallel pass rather
    than queueing on the target lock.
    """
    context.run(cargo_build_command(DEV_BUILD))
```

The import becomes `DEV_BUILD, cargo_build_command`, and `Exit` goes:
`cli_dev` was its only user in `tasks/build.py`.

#### 4. The leaves and edges

**File**: `mise.toml`
- `build:cli:dev`:
  - `description = "Build the debug cli binaries the test lanes and evals
    run (DEV_BUILD in tasks/shared/dev_builds.py) into cli/target/debug/"`
  - `run = "invoke build.cli-dev"`
- Delete all ten `build:cli:<token>:dev` leaves (`:235-273`).
- Set `depends` on each task in `_LANES_RUNNING_DEV_BINARIES` and
  `_EVALS_RUNNING_DEV_BINARIES`, replacing every `build:cli:*:dev` entry
  with the single `"build:cli:dev"`. Keep their other dependencies, such
  as `build:server:dev` and `deps:install:python`.
- Add `"build:cli:dev"` to `test:integration:entrypoint`'s and
  `test:integration:skill-invocation`'s `depends`, beside
  `deps:install:python`.
- `eval:citing-once` and `eval:ask-and-report` descriptions: change "the
  dev CLI builds" to "the build:cli:dev binaries".
- `test:integration:evals` description: "the built accelerator-work" stays
  accurate.

#### 5. The in-pytest builds and claims

**File**: `tests/support/artefacts.py`

```python
from tasks.shared.dev_builds import (
    DEV_BUILD,
    DEV_BUILD_NAMES,
    LAUNCHER,
    SHIM,
    cargo_build_arguments,
    cargo_package_build_arguments,
)


def claim_task_built(binary: str) -> Path:
    """Claim a binary that build:cli:dev produced before the suite ran.

    Claimed under its own name, because `build_launcher()` memoises its claim
    of `accelerator`: a second copy landing on that path would swap the binary
    under every module already holding it.
    """
    if binary not in DEV_BUILD_NAMES:
        pytest.fail(
            f"{binary} is not in the dev build; add its token to _DEV_BUILT "
            "in tasks/shared/dev_builds.py"
        )
    return claim_artefact(
        CLI_TARGET_DIR / "debug" / binary, f"task-built-{binary}"
    )


def _cargo_build(arguments: Sequence[str], binary: str) -> Path:
    if binary in _CLAIMED:
        return _CLAIMED[binary]
    require("cargo")
    subprocess.run(
        [*arguments, "--quiet"],
        check=True,
        capture_output=True,
        text=True,
    )
    ...


def build_shim() -> Path:
    """Build and return the real `accelerator-verify` shim from `cli/`.

    Builds the shim's package alone, so a suite without the build:cli:dev
    edge does not compile the whole dev build for it.
    """
    return _cargo_build(cargo_package_build_arguments(SHIM), SHIM.name)


def build_launcher() -> Path:
    """Build and return the real launcher from `cli/`.

    Runs `build:cli:dev`'s exact command, so after a mise build it rebuilds
    nothing. A narrower selection would re-resolve the launcher's build
    script and relink it. Built here as well as behind that edge, so a suite
    still runs standalone under a bare `uv run pytest`.
    """
    return _cargo_build(cargo_build_arguments(DEV_BUILD), LAUNCHER.name)
```

The rest of `_cargo_build` (claim, executable check, memo) is unchanged.
`Sequence` comes from `collections.abc`. Remove `CLI_MANIFEST`, which
nothing else uses. Drop the old `build_launcher()` docstring's paragraph
about not adding a `build:cli:dev` edge. With the same command behind both,
the in-pytest build is a freshness check after the edge, so the warning no
longer holds.

A claim refused here fails on every tree, warm or cold. Without the check, a
stale `cli/target/debug` copy left by a removed leaf would be claimed
silently on a developer's machine. Suites that read `cli/target/debug/<bin>`
directly, rather than claiming, bypass it.

#### 6. Stale mentions of the per-binary leaves

Rewrite each sentence that names a `build:cli:<token>:dev` leaf so it names
the single `build:cli:dev` dependency once, in the singular. A token swap
would leave sentences such as "the build:cli:dev and build:cli:dev mise
dependencies":
- `tasks/test/integration.py:173,187,203,223` (the docstrings of
  `conformance`, `evals`, `hooks` and `research`).
- `tests/integration/conformance/test_conformance.py:13`.
- `tests/integration/evals/test_work_skill_eval_contract.py:280`.
- `tests/integration/hooks/test_research_guard_registration.py:67-68`.
- `tests/integration/research/test_profile_invocations.py:64`.
- `tests/integration/research/test_lexer_differential.py:295`.

#### 7. Documentation

**File**: `tasks/README.md`

- **"Debug builds for the test lanes"** (`:535-559`): rewrite the section
  from its intro through the loopback paragraph:
  - `tasks/shared/dev_builds.py` models every dispatched cli binary, for
    release-guard and the evals. From that model it selects `DEV_BUILD`,
    which `build:cli:dev` builds in one `cargo build`. Every integration
    lane and eval that runs one of those binaries depends on the leaf; the
    tasks suites build the shim themselves and carry no edge.
    `_LANES_RUNNING_DEV_BINARIES` and `_EVALS_RUNNING_DEV_BINARIES` in
    `test_mise.py` pin those edges. `claim_task_built` refuses any binary
    outside `DEV_BUILD`, and `test_eval_toolchain.py` holds the evals'
    binaries to it. A suite that runs a debug binary should claim it rather
    than read `cli/target/debug` directly, so the refusal covers it.
  - `build_launcher()` runs the same command, so after the mise build it
    rebuilds nothing. A narrower selection would relink the launcher.
  - `build_shim()` builds the shim's package alone. Its units are a subset
    of the dev build's only while no member enables a feature on
    `minisign-verify`. `test_dev_builds.py` pins that.
  - Entrypoint and skill-invocation carry the edge, so their `build_shim()`
    and `build_launcher()` calls are freshness checks; the calls stay so
    the suites run standalone, and so entrypoint can test `build_shim()`
    itself. The tasks suites have no edge and build the shim in full.
  - Five packages declare `test-loopback`: the launcher, `jira`, `linear`,
    `research` and `shortcut`. The dev build carries the launcher's and
    `research`'s. Release-guard builds every seamed binary to prove that
    the feature's compile guard refuses a release build. Drop the old
    sentence about two builds overwriting each other's binary.
  - Keep the paragraph about the test release key unchanged.
- **Sub-binary checklist point 1** (`:1229-1241`):
  - Replace "**add** its `build:cli:<token>:dev` leaf to `mise.toml`" with
    "if a test lane or eval runs its debug binary, **add** the token to
    `_DEV_BUILT` in `tasks/shared/dev_builds.py`".
  - Keep the `_LOOPBACK_SEAMED` and package-naming instructions: the
    release guard reads them for every sub-binary.
  - Replace "`test_mise.py` and `test_dev_builds.py` name each omission."
    with "`test_dev_builds.py` names a wrong package or seam, and
    `test_eval_toolchain.py` an eval binary missing from `_DEV_BUILT`. A
    claim of a binary missing from `_DEV_BUILT` fails, naming the binary."
    Keep the **[PR]** tag, since CI runs the integration lanes on every PR.
  - Keep the point count unchanged.

#### 8. The work item

**File**: `meta/work/PP-958-cut-rust-compile-cost.md`

- Requirement 2: "Make `build_launcher()` run that same cargo command, so
  after the mise build it is a no-op freshness check, while a bare
  `uv run pytest` still builds what it needs. `build_shim()` keeps its
  `-p accelerator-verify` selection, whose units the merged build already
  holds; behind the `build:cli:dev` edge it is a freshness check too."
- First acceptance criterion: replace "since unit counts do not vary
  between runs" with "since unit counts vary between runs only through the
  tasks suites' in-pytest shim build, by at most the shim's 2 units".
- Second criterion's arithmetic: Requirements 1 and 3 remove five, leaving
  13. The shim's `-p` selection stays a configuration of its own.
- Third acceptance criterion: "the stable debug `cargo build`s of `cli/`
  binaries other than the visualiser and the in-pytest shim, in-pytest
  launcher builds included, all run one command; the in-pytest shim's
  selection holds no unit outside that command's".
- Fourth acceptance criterion: "Given six interleaved cold `cargo build`s
  of the dev build, three with the debug-info setting and three without,
  and cold `measure:build --runs 3` records with and without it on the same
  base and host, when they are compared, then the setting is adopted only
  if every targeted build with it uses fewer CPU seconds than every
  targeted build without, and the with record's median wall-clock is no
  more than 2% above the without record's slowest run. Both records are
  kept under `meta/measurements/`."
- Technical Notes: the note that up to five pytest processes run the shim
  build now says that suites behind the `build:cli:dev` edge find the shim
  fresh, and that the tasks suites, which have no edge, still build it.
- Open Questions: mark the debugger-detail question answered. The loss is
  accepted, and the trial in Phase 5 decides adoption.
- Add a Drafting Notes decision recording why the shim keeps `-p`: its two
  units are already in the merged build, and the full command would make
  `test:unit:tasks` compile the whole dev build.
- Update `last_updated`.

### Success Criteria:

#### Automated Verification:

- [x] The red tests named in item 1 fail before items 2–7, and every test
      passes after:
      `mise run test:unit:tasks --filter "test_dev_builds or test_mise or test_artefacts or test_eval_toolchain or test_registration_docs"`
- [x] The rest of the build-system unit tests pass, the release-guard model
      included: `mise run test:unit:tasks`
- [x] Each lane that changed edges passes:
      `mise run test:integration:hooks`, `test:integration:conformance`,
      `test:integration:eval-fixtures`, `test:integration:evals`,
      `test:integration:research`, `test:integration:research-exhaustive`,
      `test:integration:visualiser`, `test:integration:design-automation`,
      `test:integration:entrypoint`, `test:integration:skill-invocation`
- [x] `mise run check` passes.
- [x] `mise run` exits 0.

#### Manual Verification:

- [x] After `mise run build:cli:dev`, note
      `stat -f %m cli/target/debug/accelerator cli/target/debug/accelerator-verify`
      (`stat -c %Y` on Linux). Run
      `uv run pytest tests/integration/entrypoint -k relocated_root_keeps_only`,
      which reaches both `build_launcher()` and `build_shim()`, then read
      both mtimes again. Both are unchanged. Cargo re-hardlinks an uplifted
      binary to the same output on a fresh build, and writes a new one on a
      relink, so unchanged mtimes show that neither in-pytest build rebuilt
      anything: the launcher's command matches, and the shim's `-p` resolve
      agrees with the merged one.
- [x] After `mise run build:cli:dev`, every binary the evals run exists:
      `uv run python -c "from pathlib import Path; from tasks.eval.toolchain import Toolchain; t = Toolchain.debug(Path.cwd()); print(all(p.exists() for p in (t.launcher, t.corpus, t.research, t.vcs, t.migrate)))"`
      prints `True`.
- [x] `mise tasks | grep 'build:cli:.*:dev'` lists only `build:cli:dev`.
      In a workspace nested in the main checkout, mise also lists the main
      checkout's own leaves; `mise tasks --json` shows this workspace's
      `mise.toml` defines only `build:cli:dev`.

---

## Phase 4: Let the hooks lane claim the mise-built shim

### Overview

Needs Phase 3. The hooks lane depends on `build:cli:dev`, which now builds
the shim. It takes the shim from there instead of calling cargo. Calling
cargo meant queueing on the target lock behind whatever else was compiling:
58.8 s on CI in PP-954's measurement.

### Changes Required:

#### 1. Test first: the lane builds nothing

**File**: `tests/integration/hooks/conftest.py` (new)

```python
import pytest

from tests.support import artefacts


@pytest.fixture(scope="module", autouse=True)
def cargo_is_unreachable():
    def refuse(*_):
        pytest.fail("the hooks lane claims what build:cli:dev built")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(artefacts, "_cargo_build", refuse)
        yield
```

The fixture is module-scoped, so the patch never outlives a hooks module,
even when pytest collects other directories in the same session. It guards
the builds that go through `tests.support.artefacts`, the only way a suite
builds a cli binary.

This fails today. `test_vcs_detect_hook.py`'s `new_installation` reaches
`build_shim()` through the plugin's `shim_bin`, and so reaches cargo.

#### 2. Claim the shim

**File**: `tests/integration/hooks/conftest.py`

```python
@pytest.fixture(scope="module")
def shim_bin() -> Path:
    return artefacts.claim_task_built("accelerator-verify")
```

with `from pathlib import Path`, reusing item 1's module import. A
`conftest.py`
fixture overrides the `installation_fixtures` plugin's fixture of the same
name for every hooks module, so a future hooks module that uses
`new_installation` inherits the claim.

#### 3. Documentation

- **`tasks/README.md`**, "Debug builds for the test lanes": add after the
  entrypoint and skill-invocation bullet: "The hooks lane claims the shim
  instead, overriding `shim_bin` with `claim_task_built(\"accelerator-verify\")`
  in its `conftest.py`, and refuses any build there. A lane that need not run
  standalone can do the same."
- **Work item Technical Notes**: add that the hooks lane claims the
  mise-built shim and builds nothing.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:integration:hooks` fails with "the hooks lane claims
      what build:cli:dev built" before item 2, and passes after it.
- [x] `mise run` exits 0.

---

## Phase 5: Trial lighter debug info for dependencies

### Overview

Measure cold builds without and with
`[profile.dev.package."*"] debug = "line-tables-only"` on one host and one
base. Take three full-run records back to back, so the structural changes
and the setting are each judged against a baseline of the same host state.
Decide the setting on targeted, interleaved builds, with the full run as a
check against slowdown.

The loss, accepted in planning: in a debugger you can no longer inspect
locals and arguments inside non-generic dependency code. Backtraces keep
file and line, and workspace crates keep full debug info, because `"*"`
applies only to non-workspace packages.

### Changes Required:

#### 1. The decision rule, recorded first

Before taking any record, add the rule to the work item's Drafting Notes.
Adopt the setting only when both hold:
- every one of the three targeted cold builds with the setting uses fewer
  user + system CPU seconds than every one of the three without. With no
  real effect, that happens by chance 1 time in 20. CPU seconds are the
  measure because the full `mise run` saturates the CPU, so work saved,
  not a lone build's critical path, is what carries over to it;
- the "with" record's median wall-clock is no more than 2% above the
  "without" record's slowest run. A bare `beyond` verdict would revert a
  setting with no effect 1 time in 5, since with three runs a side the two
  slowest of six runs fall on the "with" side that often by chance.

Any other result reverts it.

#### 2. Three back-to-back records

Commit the tip of Phases 2–4, so it is a named change. Then, in this
workspace, on a quiet host, with the same IDE and indexing state throughout,
take three cold records one after another, with nothing else in between:

1. **Base timing record.** `jj new <base>`, then run
   `mise run measure:build -- --cache-state cold --runs 3 --keep --host-settings devtools`.
   Move the record into `.accelerator-measure/`, which is gitignored, so it
   stays out of the change on the base. Then `jj new <tip>` and move the
   record back into `meta/measurements/`.
2. **"Without" record.** On the tip, run the same command. Commit both
   records as their own change, naming the base, before editing anything
   else, so backing out the setting later cannot take them with it.
3. Then the targeted builds in item 3, the setting in item 4, and the
   "with" record in item 5.

Taking every record in this one workspace means they share its path, its
`.venv`, `docs-site/node_modules` and every other cache that cold mode
leaves in place. A freshly added workspace would pay those installs in its
first run alone.

The base timing record supplies Phase 6's wall-clock baseline. Phase 1's
record stays the unit and test-count baseline. The base timing record is
exempt from the retake rule (see Implementation Approach): record in the
Drafting Notes how many of its runs lost the launcher race, read with the
`launcher_race_lost` query.

Straight after the "without" record, also record:
- `du -sh cli/target/debug`. On macOS, unpacked debug info lives in the
  object files under `deps/`, not in the binary, so the directory size shows
  the setting's effect where `ls -l cli/target/debug/accelerator` would not.
- `ls -l cli/target/debug/accelerator`, for comparison with PP-954's 76 MB.
- the launcher's incremental rebuild time. Run the dev build's command, then
  `touch cli/launcher/src/main.rs`, then the dev build's command again with
  `--timings`. Read the `accelerator` bin unit's duration from
  `cli/target/cargo-timings`. Use the command exactly as Desired End State
  gives it, so the timing covers the binary the lanes run and leaves no
  wrong-feature binary behind.

#### 3. The targeted builds, interleaved

Still on the tip, without the setting in `Cargo.toml`, time six cold builds
of the dev build alone, alternating without and with:

```bash
rm -rf cli/target && /usr/bin/time -l <dev build command>
rm -rf cli/target && /usr/bin/time -l <dev build command> --config 'profile.dev.package."*".debug="line-tables-only"'
```

three times each, in that order. Record each build's user + system CPU
seconds, which the rule decides on, and its wall-clock. Alternating spreads
host drift across both sides.

#### 4. The setting, behind a failing pin

**File**: `tests/unit/tasks/test_cargo_profiles.py`

```python
def test_dependency_debug_info_keeps_only_backtrace_lines():
    manifest = load_toml(CLI_WORKSPACE_CARGO_TOML)

    assert manifest["profile"]["dev"]["package"]["*"]["debug"] == (
        "line-tables-only"
    )
```

**File**: `cli/Cargo.toml`, after the `minisign-verify` override:

```toml
# Debug info for dependencies costs link and hashing time on every debug
# build; file and line in backtraces survive, debugger locals inside
# dependencies do not.
[profile.dev.package."*"]
debug = "line-tables-only"
```

No new line starts with `minisign-verify`, and nothing is added to the
`[profile.release]` slice. The named `minisign-verify` override still wins
its `opt-level`.

#### 5. The "with" record

Commit the setting and its pin as their own change, so the record names the
tree it measures and matches it at start and end. Then run the same
`measure:build` command straight after, on the same quiet host. Record the
same size and rebuild time.

#### 6. The decision

```bash
mise run measure:compare-builds -- <without> <with>
```

Apply the rule from item 1 to the targeted timings and this comparison.

- **Adopted:** keep the setting and the pin. Note the new launcher size and
  `cli/target/debug` size in the commit message. PP-954's speed ratios were
  measured against 76 MB.
- **Reverted:** back out the setting's change, and keep both records
  anyway.

Either way, add the outcome, the three record names, the sizes, the rebuild
times and the six targeted timings to the work item's Drafting Notes.

### Success Criteria:

#### Automated Verification:

- [x] The pin fails before the `Cargo.toml` change and passes after it:
      `mise run test:unit:tasks --filter backtrace_lines`
- [x] `mise run test:unit:tasks --filter "cargo_profiles or VendorShimMarkerDigest"`
      passes. `TestVendorShimMarkerDigest.test_matches_committed_marker` is
      among the selected tests (check with
      `uv run pytest tests/unit/tasks -k VendorShimMarkerDigest --collect-only -q`),
      so the vendored-shim drift marker is unchanged.
- [x] `mise run test:unit:cli --filter "test(development_build)"` passes.
      PP-959's gate still sees debug assertions.
- [x] `mise run` exits 0 with the decided setting in place.

#### Manual Verification:

- [x] The decision rule was in the Drafting Notes before the base timing
      record was taken.
- [x] The three `--runs 3` records are committed under `meta/measurements/`,
      from the same host and base, taken back to back.
- [x] The "without" and "with" records' runs agree on unit totals, or
      differ only by the known shim race (see Implementation Approach).
      Retake one of them only for a wider difference. The base timing record
      is exempt.
- [x] The adopt-or-revert decision follows the rule, and is recorded in the
      work item.

---

## Phase 6: Verify the end state

### Overview

Check every acceptance criterion against the before records and the final
tree.

### Changes Required:

#### 1. The after record

Take a fresh after record at the final commit, once `pup:check` has built
for it. The "with" record's first run counted `pup:check`'s catch-up after
the `Cargo.toml` change, so it does not stand in. (As planned, the decided
trial record would stand in when no build input differs between the commit
it measured and the final commit:

```bash
jj diff --from <measured commit> --to @ --name-only -- cli mise.toml tasks tests/support
```

prints nothing.) At the final commit:

```bash
mise run measure:build -- --cache-state cold --runs 1 --keep --host-settings devtools
```

Commit it, naming the base.

#### 2. Unit totals

```bash
mise run measure:compare-builds -- <base-timing> <after>
```

The after run's `units total` must be lower than every base timing run's.
`compare-builds` omits the unit lines when a record's runs disagree, so read
each run's total with the `jq` command in Implementation Approach.

The changes, in unit-graph terms (the counted lines are fewer, see
Implementation Approach):
- **The debug build:** about 500 units before, 501 after. The shim and
  migrate join the counted build, and the launcher's build-script chain
  merges.
- **Clippy:** dropping the visualiser pass removes about 31 check units, so
  the counted total falls.
- **Determinism:** with the entrypoint and skill-invocation edges, every
  debug unit compiles under `[build:cli:dev]`, except the shim's 2 units
  when the race goes the other way. The margin, about 30 units, exceeds that.

As a sanity check, `dev_leaves`, now `build:cli:dev` alone, should land
between about 15 lines below and 5 above Phase 1's sum. Migrate and the
shim add a few lines. On the before tree, separate leaves can each compile
a build-time variant of a package such as `serde` or `libc`, printing it
twice, where the merged build prints it once. A figure outside that band
calls for a look at the two logs, not a retake.

#### 3. Wall-clock, lane durations and lock waits

```bash
mise run measure:compare-builds -- <base-timing> <without> \
  --task test:integration:hooks --task test:integration:entrypoint \
  --task test:integration:skill-invocation --task test:integration:evals
```

The two records were taken back to back in one workspace, so their lines
carry a noise verdict on one host state. Read them in this order:
- **Whole-run wall-clock** is the headline: it is the cost a developer pays,
  and work moved between tasks cannot change it.
- **Lane durations** need care. On the base, entrypoint and
  skill-invocation compiled or waited for the launcher inside their own
  duration; on the tip that work sits in `build:cli:dev` before they start.
  Their durations fall by construction, and `test:integration:evals`, which
  now waits for seven binaries, may start later. So compare when each named
  lane finished, its `end_seconds`:

  ```bash
  jq '.runs[] | {index, ends: (.tasks | with_entries(
    select(.key | test("^test:integration:(hooks|entrypoint|skill-invocation|evals)$"))
    | .value |= .end_seconds))}' <record>
  ```

  and compare the span of the base's debug-build leaves (the tasks matching
  `^build:cli:.*dev$`, `build:cli:dev` included), from the
  earliest `start_seconds` to the latest `end_seconds`, with the tip's
  `build:cli:dev` duration, so moved work is not read as removed work. A sum
  of the base leaves' durations would count their overlapping lock waits
  more than once.
- **Lock waits** under mise prefixes come from the `jq` command in
  Implementation Approach. The in-pytest waits the change removes never
  reach a log; the lanes' end times are where they show.

Record the verdicts, end times, leaf durations and waits in the work item's
Drafting Notes, whichever way they fall.

#### 4. Compile configurations

Recount the configurations reachable from `default` with the research's
definition (research §4). Expected: 13.
- D: the merged debug build, from `build:cli:dev` and `build_launcher()`.
- D′: `build_shim()`'s `-p accelerator-verify`.
- V1, V2 and V3: the visualiser build and test configurations.
- C2 and C3: the default-feature visualiser clippy pass and the workspace
  clippy pass.
- I1: the instrumented coverage build.
- N1 and N2: the nightly rustdoc and pup checks.
- R1, R2 and R3: the fixture-size release build, and release-guard's build
  and check.

At `26acd815` the count was 18.

#### 5. Unit-graph check of the shim's subset

Re-run the planning comparison. Compute each selection's unit identities as
the research's Method section defines them. Check that
`-p accelerator-verify` has none outside the `DEV_BUILD` selection, and that
`build_launcher()`'s selection equals it.

#### 6. Collected test IDs

```bash
uv run pytest --collect-only -q tests/unit tests/integration | grep '::' > .accelerator-measure/collected-after.txt
diff .accelerator-measure/collected-before.txt .accelerator-measure/collected-after.txt
```

Every ID that disappears must be one of the removals this plan makes on
purpose:
- `test_dev_builds.py`:
  - `test_every_dispatched_subbinary_but_the_server_has_a_dev_build[*]`
  - `test_the_launcher_build_is_the_launcher_alone`
  - `TestCliDevTask::test_runs_the_named_build`
  - `TestCliDevTask::test_defaults_to_the_launcher`
  - `TestCliDevTask::test_refuses_an_unknown_build_naming_the_known_ones`
- `test_mise.py`:
  - `test_a_lane_depends_on_exactly_the_cli_builds_it_runs[*]` and its
    eval counterpart
  - `test_every_dev_build_has_a_leaf_running_it[*]`
  - `test_every_cli_dev_leaf_names_a_dev_build`
  - the old IDs of the three renamed tests

### Success Criteria:

#### Automated Verification:

- [x] `mise run` exits 0 at the final commit.
- [x] The named feature tests run and pass:
  - `mise run test:unit:cli --filter "package(jira-cli) | package(linear-cli) | package(shortcut-cli)"`
    runs the `test-loopback` flow tests.
  - `mise run test:integration:research`
  - `mise run test:unit:cli --filter "package(accelerator) & test(test_release)"`
  - `mise run test:integration:entrypoint --filter relocated_root_keeps_only`
  - `mise run test:unit:cli --filter "package(config) | package(accelerator-migrate)"`
    runs the `test-support` users.
  - `mise run test:integration:visualiser --filter spa_route`
  - `mise run test:unit:visualiser --filter assets::`, whose
    default-feature pass lists `assets::embed_tests` and
    `assets::shipped_frontend_tests` as passed. The filter is a libtest
    substring that also matches `path_normalisation_tests`, so the
    `dev-frontend` pass selects tests too and the lane's no-tests guard
    holds.
  - `mise run lint:cli:check` and `mise run test:unit:cli`

#### Manual Verification:

- [x] Every after run's `units total` is lower than every base timing
      run's, both on the same base.
- [x] The wall-clock and lane-duration verdicts and the lock waits from
      item 3 are in the work item.
- [x] The configuration recount is 13, below 18.
- [x] The collected-ID diff removes only the listed IDs.
- [x] Every non-pytest lane's count (nextest, libtest, node, vitest) in the
      after record's `run-1.log` is at least its Phase 1 count.
- [x] The before and after records both show runs with no failed task.
- [x] PP-959's visualiser check: after a `mise run` that did a real frontend
      build, with no changes since, run
      `CARGO_LOG=cargo::core::compiler::fingerprint=info mise run`. It logs
      no dirty reason under `dist/` for `accelerator-visualiser`, except in
      `pup:check`'s own lane.
- [ ] PP-959's launcher check: from a non-main jj workspace, after a
      `mise run`, commit in the main workspace. Then run
      `CARGO_LOG=cargo::core::compiler::fingerprint=info mise run` again
      with no source changes. Cargo logs no dirty reason for `accelerator`
      that names `.git/HEAD` or a `VERGEN_` variable. As a positive control,
      a release-profile build after the same commit does name `.git/HEAD`.
- [x] `cli/target/debug/accelerator version` prints `unknown` for the git
      SHA and the build timestamp.

---

## Testing Strategy

### Unit Tests:

- `test_lint.py`:
  - one default-feature visualiser pass, and a finding fails the check;
  - the workspace pass keeps `--workspace --all-features` with no exclusion.
- `test_dev_builds.py`:
  - the exact binary list and arguments of `DEV_BUILD`;
  - the command and the arguments are one build;
  - the shim alone is its package from the workspace manifest;
  - no member enables a feature on the shim's only dependency, in any
    dependency table or through a forwarded feature;
  - `cli_dev` runs the one build;
  - every modelled binary, the shim included, is declared by its package
    and carries its seam exactly when its package has one.
- `test_artefacts.py`: `build_launcher()` hands cargo the mise dev build's
  arguments; `build_shim()` hands it the shim alone; a claim outside the dev
  build fails.
- `test_eval_toolchain.py`: every binary the evals run is one the dev build
  makes.
- `test_mise.py`: every integration lane and eval that runs debug binaries
  depends on `build:cli:dev` alone, and it is the only cli dev leaf.
- `test_registration_docs.py`: the checklist names `_DEV_BUILT`, and it
  resolves in its source.
- `test_cargo_profiles.py`: the debug-info pin, only if adopted.

### Integration Tests:

- The hooks lane claims its shim, and its guard fails any test that builds
  through `tests.support.artefacts`.
- The entrypoint and skill-invocation lanes run on a launcher from the
  merged command, behind the `build:cli:dev` edge.
- Release-guard, unchanged, still building every seamed binary.

### Manual Testing Steps:

1. Phase 1's before record and collected IDs, on the base commit.
2. Phase 2's cfg-gated clippy finding: reported by `cli:check`, not by
   `server:check`.
3. Phase 3's mtime check, which shows neither `build_launcher()` nor
   `build_shim()` rebuilds anything after `build:cli:dev`, and the eval
   toolchain's paths.
4. Phase 5's decision rule, three back-to-back records, interleaved targeted
   builds and the decision.
5. Phase 6's comparisons, recount, ID diff and PP-959 rechecks.

## Performance Considerations

- **Expected effect, locally.** About five of the research's 33
  lock-contending invocations go: four per-binary leaves and the hooks
  lane's shim build. The entrypoint and skill-invocation launcher builds
  become freshness checks behind their edge. Expect fewer lock waits for
  the dev-build leaves and those lanes, and about 30 fewer counted units.
  Expect little change in cold local wall-clock. The CPU is saturated, and
  the source research found that most lock waiting reordered work rather
  than adding to it. Phase 6 item 3 records what actually happened.
- **Still contending.** `build:server:dev`, the visualiser `cargo test`
  passes, both clippy passes, nightly `public-api:check`, and the in-pytest
  shim builds of the tasks suites all still share the lock.
- **On CI.** Every integration lane runs in one job per OS, on one runner
  with one `cli/target`. There, the merge removes real lock waits,
  including the hooks lane's 58.8 s. The job now compiles migrate and
  links seven debug binaries before any dependent lane starts, so lanes
  that needed one binary, such as `test:integration:evals`, start a little
  later. Compare the `Run integration tests` step duration on both OS legs
  across a few runs before and after Phase 3. The unit job is unchanged,
  because `build_shim()` keeps its narrow selection.
- **Clippy.** Dropping the visualiser `--all-features` pass removes about
  31 check units, and one cold compile from CI's `check-server` job.
- **Debug info.** The trial's effect on link time is likely smaller on
  macOS, which keeps debug info unpacked (`split-debuginfo = "unpacked"`),
  than on Linux, where it is linked into the binary and rust-cache saves
  and restores it. The decision is taken on the developer host, so a revert
  on macOS may leave a Linux gain unclaimed.
- **Cost of measuring.** Ten cold full runs: one for the before record and
  three for each of the three back-to-back records. An eleventh is needed
  only if a build input changes after Phase 5. That is roughly 75 minutes
  of saturated host, plus six targeted cold builds. The shim-race rule
  keeps a 2-unit difference from forcing a retake, and the base timing
  record is never retaken for its units. Each cold run also downloads the
  design-automation lane's ~325 MB of Playwright trees. If that lane
  finishes near the end of a run, note the network as a source of noise in
  the Drafting Notes.

## Migration Notes

- After Phase 3, `cli/target/debug/accelerator-{collaboration,design,linear,
  jira,shortcut}` are no longer rebuilt. Stale copies may linger in
  existing target directories. `claim_task_built` refuses those names, and
  `test_eval_toolchain.py` keeps the evals from naming them. A suite that
  reads `cli/target/debug/<bin>` directly is not guarded; none reads a
  dropped name today.
- Anyone with a habit of running `mise run build:cli:<token>:dev` uses
  `mise run build:cli:dev` instead.

## References

- Work item: `meta/work/PP-958-cut-rust-compile-cost.md`
- Research: `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- Source research: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- PP-954 plan (shim, `claim_task_built`, the 58.8 s lock wait):
  `meta/plans/2026-11-11-PP-954-bootstrap-test-suites-fast-and-hermetic.md`
- PP-959 plan (no-recompile checks, `development_build` gate):
  `meta/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- PP-960 plan (cold cache state, comparison output):
  `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
- Dev build model: `tasks/shared/dev_builds.py:1-78`
- In-pytest builds: `tests/support/artefacts.py:68-107`
- Release-guard's use of the model: `tests/integration/release_guard/test_release_guard.py:21-26`
- Noise verdict: `tasks/shared/build_measurement/comparison.py:152-157`
- Per-task lock waits: `tasks/shared/build_measurement/timeline.py:307-318,367`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

Entries D1–D9 were logged after Phases 1–6 had landed, since the plan was
implemented before it carried a log; each names the code as it stands at
that point.

### D1: Build the debug cli binaries tasks run in one cargo build, behind one leaf

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep one leaf and one cargo invocation per binary
  - give each build its own target directory, ending the lock waits
- **Why**: the per-binary leaves queued on `cli/target/debug/.cargo-lock`
  during a cold run; separate target directories would compile the shared
  graph again.
- **Cost**: every lane behind the leaf waits for all seven binaries, so a
  lane that needs one, such as `test:integration:evals`, starts later.
- **Enforced at**:
  - `tasks/shared/dev_builds.py` — `DEV_BUILD: tuple[DevBinary, ...] = (`
  - `tasks/build.py` — `context.run(cargo_build_command(DEV_BUILD))`
  - `mise.toml` — `run = "invoke build.cli-dev"`
- **Pinned by**:
  - `tests/unit/tasks/test_dev_builds.py::test_the_dev_build_is_one_cargo_build_with_its_loopback_seams`
  - `tests/unit/tasks/test_mise.py::test_the_dev_build_is_the_only_cli_dev_leaf`

### D2: Select the dev build from the whole sub-binary model, leaving out binaries no task runs

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - build every dispatched sub-binary, collaboration, design, linear, jira
    and shortcut included
  - replace the model with the dev build's own list
- **Why**: the five left out have no dependants and would add about 41
  units; release-guard and the eval toolchain read `SUBBINARIES` as the
  model of every sub-binary, so it stays whole.
- **Cost**: stale debug copies of the five can linger in existing target
  directories, and a suite that reads `cli/target/debug` directly rather
  than claiming is not guarded against them.
- **Enforced at**: `tasks/shared/dev_builds.py` — `_DEV_BUILT = ("vcs", "work", "corpus", "research", "migrate")`
- **Pinned by**: `tests/unit/tasks/test_dev_builds.py::test_the_dev_build_holds_every_binary_a_task_runs`

### D3: Run the dev build's exact command for the in-pytest launcher build

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `build_launcher()`'s launcher-only selection
- **Why**: the narrower selection needs 11 build-script units the merged
  build resolves differently, so the two would relink the launcher over
  each other; with one command the in-pytest build is a freshness check.
- **Cost**: a bare `uv run pytest` of a launcher suite compiles all seven
  binaries, about 500 units, where it compiled 471.
- **Enforced at**: `tests/support/artefacts.py` — `return _cargo_build(cargo_build_arguments(DEV_BUILD), LAUNCHER.name)`
- **Pinned by**: `tests/unit/tasks/test_artefacts.py::test_the_in_pytest_launcher_build_is_the_mise_dev_build`

### D4: Keep the in-pytest shim build to the shim's package alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: run the dev build's command for the shim too
- **Why**: the shim's two units already sit inside the merged build, and
  the full command would make bare `test:unit:tasks` runs and CI's unit
  job compile about 500 units for a 2-unit binary.
- **Cost**: the subset holds only while no member enables a feature on
  `minisign-verify`; and the tasks suites, which have no build edge, can
  still win a 2-unit race for the lock that `measure:build` cannot see.
- **Enforced at**: `tests/support/artefacts.py` — `return _cargo_build(cargo_package_build_arguments(SHIM), SHIM.name)`
- **Pinned by**:
  - `tests/unit/tasks/test_artefacts.py::test_the_in_pytest_shim_build_builds_the_shim_alone`
  - `tests/unit/tasks/test_dev_builds.py::test_the_shim_built_alone_needs_no_unit_beyond_the_dev_build`

### D5: Give every lane and eval that runs a debug cli binary an edge to the dev build, keeping in-fixture builds in entrypoint and skill-invocation

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leave entrypoint and skill-invocation building in-fixture with no
    edge
  - have entrypoint and skill-invocation claim the binaries instead of
    building them
- **Why**: without the edge those lanes raced the leaf for the lock, so a
  record's unit total depended on who won; keeping their builds lets them
  run standalone, and lets entrypoint test `build_shim()` itself.
- **Cost**: their in-fixture builds still take the lock briefly for a
  freshness check.
- **Enforced at**:
  - `mise.toml` — `[tasks."test:integration:entrypoint"]`
  - `mise.toml` — `[tasks."test:integration:skill-invocation"]`
- **Pinned by**: `tests/unit/tasks/test_mise.py::test_a_task_running_dev_binaries_depends_on_the_dev_build`

### D6: Refuse a claim of any binary the dev build does not make

- **Decided in**: plan
- **Status**: active
- **Alternatives**: claim whatever sits at `cli/target/debug/<binary>`
- **Why**: a stale copy left by a removed leaf would otherwise be claimed
  silently on a developer's machine.
- **Cost**: a lane that needs a new binary fails until its token joins
  `_DEV_BUILT`.
- **Enforced at**: `tests/support/artefacts.py` — `if binary not in DEV_BUILD_NAMES:`
- **Pinned by**:
  - `tests/unit/tasks/test_artefacts.py::test_a_claim_of_a_binary_the_dev_build_does_not_make_fails`
  - `tests/unit/tasks/test_eval_toolchain.py::test_every_toolchain_binary_is_one_the_dev_build_makes`

### D7: Let the hooks lane claim the mise-built shim and refuse any build

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the hooks lane's in-fixture `build_shim()`, a
  freshness check behind its edge
- **Why**: a freshness check still queues on the target lock behind
  whatever else compiles, 58.8 s on CI in PP-954's measurement.
- **Cost**: the hooks lane no longer runs standalone under a bare
  `uv run pytest` on a tree where `build:cli:dev` has not run.
- **Enforced at**:
  - `tests/integration/hooks/conftest.py` — `return artefacts.claim_task_built("accelerator-verify")`
  - `tests/integration/hooks/conftest.py` — `patch.setattr(artefacts, "_cargo_build", refuse)`
- **Pinned by**: `tests/integration/hooks/test_vcs_detect_hook.py::test_launcher_dispatch_smoke_on_a_plain_non_repo_dir`

### D8: Lint the visualiser under its default features alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the visualiser's own `--all-features` clippy pass
- **Why**: `lint:cli:check`'s workspace `--all-features` pass already
  lints the `dev-frontend` arms, so the second pass cost about 31 check
  units and a cold compile in CI's `check-server` job for nothing.
- **Cost**: `server:check` run alone no longer reports a finding in a
  `dev-frontend` arm; only `cli:check` does.
- **Enforced at**: `tasks/lint/server.py` — `f"cargo clippy --manifest-path {CARGO_TOML} --all-targets "`
- **Pinned by**:
  - `tests/unit/tasks/test_lint.py::TestServerClippyTask::test_lints_the_default_feature_configuration_alone`
  - `tests/unit/tasks/test_lint.py::TestWorkspaceClippyTask::test_lints_the_visualisers_dev_frontend_arms`

### D9: Adopt line-tables-only debug info for dependencies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: revert to full dependency debug info, as the plan's
  rule required for any other result
- **Why**: the trial met the plan's rule: every targeted cold build with
  the setting used fewer CPU seconds than every one without (203.91 at
  most, against 213.10 at least), and the with record's median wall-clock,
  449.3 s, stayed under the 488.0 s ceiling.
- **Cost**: a debugger can no longer inspect locals and arguments inside
  non-generic dependency code; backtraces keep file and line.
- **Enforced at**: `cli/Cargo.toml` — `[profile.dev.package."*"]`
- **Pinned by**: `tests/unit/tasks/test_cargo_profiles.py::test_dependency_debug_info_keeps_only_backtrace_lines`
