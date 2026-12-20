---
type: "codebase-research"
id: "2026-12-20-draft-bp3vee-claiming-dev-binaries-from-cargo-output"
title: "Claiming dev binaries instead of reading cargo's output path: helpers, readers, lanes, task-side claim and guard"
date: "2026-12-20T20:04:55+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-bp3vee"
parent: "work-item:draft-bp3vee"
topic: "Claiming dev binaries instead of reading cargo's output path: helpers, readers, lanes, task-side claim and guard"
tags: ["research", "codebase", "build-system", "tests-support", "artefacts", "dev-builds", "flakes", "guard"]
revision: "de7fc1db0adce1e8f8f4a195d8fa02f67446fd3f"
repository: "accelerator"
last_updated: "2026-12-20T20:04:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Claiming dev binaries instead of reading cargo's output path: helpers, readers, lanes, task-side claim and guard

**Date**: 2026-12-20T20:04:55+00:00
**Author**: Toby Clemson
**Git Commit**: de7fc1db0adce1e8f8f4a195d8fa02f67446fd3f
**Branch**: none (jj workspace `binary-race`, on `main` plus the work item)
**Repository**: accelerator

## Research Question

For the work item
`meta/work/drafts/draft-bp3vee-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`
(a ready bug, parent epic PP-1014):

- How do `claim_artefact`, `claim_task_built`, `build_launcher` and
  `DEV_BUILD_NAMES` work, and how are they tested, including the
  simulated-gap test?
- Which code under `tests/` and `tasks/test/` reads a bare
  `cli/target/debug/<binary>` path? The work item lists 8.
- How does `accelerator_env` build `ACCELERATOR_BIN` and
  `ACCELERATOR_CORPUS_BIN`?
- How do the research, conformance, hooks, evals and eval-fixtures lanes
  start their binaries?
- Which `tasks/shared/` module could hold a task-side claim, and how would it
  be tested?
- How could a guard test find every bare-path reader, using patterns the
  repository's guard tests already follow?

## Summary

The pytest-side claim is small and self-contained.
`tests/support/artefacts.py` copies with `shutil.copy2` into one
process-lifetime `TemporaryDirectory`. It retries only `FileNotFoundError`,
every 0.05 s, for up to `CLAIM_TIMEOUT_SECONDS = 5.0`, and then calls
`pytest.fail("not built: <path>")`. It has no injection seams: the copy,
clock, sleep and timeout are reachable only by patching.

The work item's inventory of 8 repository-rooted expressions is accurate for
what it lists. The repository holds two further facts that bear on the
item's design:

1. **The guard as specified would report a ninth finding on `main`.**
   `tasks/test/e2e.py:28` is `SERVER_BIN = CLI_TARGET_DIR /
   "debug/accelerator-visualiser"`. It sits in `tasks/test/` and is rooted
   at `CLI_TARGET_DIR`, so it falls inside the guard's scan and pattern. The
   visualiser is not in `DEV_BUILD` (`_SERVER = "visualiser"` is excluded),
   so pytest-driven builds never uplift it. It is outside this bug's trigger,
   but it contradicts the acceptance criterion "exactly these eight
   findings".
2. **The eval-fixtures lane reads cargo's output path, and neither the
   inventory nor the guard covers it.**
   `tests/integration/eval-fixtures/test_reference_corpus.py:29` is
   `TOOLCHAIN = Toolchain.debug(REPO_ROOT)`. It runs `TOOLCHAIN.corpus` (:57)
   and `TOOLCHAIN.research` (:83) in place from `cli/target/debug`. Both are
   `DEV_BUILD` binaries, so the uplift gap applies. The path expression
   `root / "cli/target/debug"` lives in `tasks/eval/toolchain.py:34`, outside
   the guard's scan, and its root there is a parameter. A guard that matches
   only path expressions cannot see this reader.

A task-side claim fits naturally beside `tasks/shared/dev_builds.py` and
`tasks/shared/paths.py`. The dependency between `tests/` and `tasks/` runs
one way only (tests import tasks), so the shared core must live under
`tasks/shared/`. The repository already has the building blocks:

- an injectable `Clock` (`tasks/shared/clock.py`)
- a pinned-semantics polling loop (`tasks/shared/polling.py`)
- the `raise Exit(msg, code=1)` convention, with tests that assert on
  `raised.value.code` and `raised.value.message`

The guard has strong precedents: AST scanning over source text in
`tests/unit/tasks/task_source_scan.py`, and `walk_files` from
`tasks/shared/sources.py`. One precedent is missing: no `.py` fixture
sources exist under `tests/unit/tasks/fixtures/` yet. Such files would be
linted by ruff and collected by pytest if named `test_*`.

## Detailed Findings

### The pytest-side claim helpers (`tests/support/artefacts.py`, 116 lines)

- **Docstring (:1-9).** Cargo unlinks and re-hardlinks
  `cli/target/debug/<bin>` on every build, so "a suite never runs the
  uplifted binary directly: it claims its own copy".
- **Imports.** The module imports `CargoCommand` (:20) and, from
  `tasks.shared.dev_builds`, `DEV_BUILD`, `DEV_BUILD_NAMES`, `LAUNCHER`,
  `SHIM`, `dev_build_command` and `package_build_command` (:21-28).
- **Roots.** It defines its own `REPO_ROOT = Path(__file__).resolve().parents[2]`
  (:31) and `CLI_TARGET_DIR = REPO_ROOT / "cli/target"` (:32). It does not
  import the identical constants in `tasks/shared/paths.py:10,21`.
- **Timeout.** `CLAIM_TIMEOUT_SECONDS = 5.0` (:37). The comment at :34-36
  says the gap lasts milliseconds.
- **Lifetime.** `_ARTEFACTS = tempfile.TemporaryDirectory(prefix="accelerator-artefacts-")`
  (:41) is created at import, one per process. Nothing registers it with
  `atexit` and no fixture owns it. Cleanup relies on `TemporaryDirectory`'s
  `weakref.finalize` at interpreter exit. `_CLAIMED` (:42) memoises builds.
- **`claim_artefact(built, claimed_name=None)` (:45-61).**
  - The destination is `_ARTEFACTS / (claimed_name or built.name)`.
  - The deadline is `time.monotonic() + CLAIM_TIMEOUT_SECONDS`.
  - The loop calls `shutil.copy2(built, claimed)`. On `FileNotFoundError` it
    calls `pytest.fail(f"not built: {built}")` once past the deadline, and
    otherwise sleeps 0.05 s and retries. Other exceptions propagate.
  - It copies again on every call, overwriting the previous copy.
- **`claim_task_built(binary)` (:64-78).**
  - A name not in `DEV_BUILD_NAMES` triggers
    `pytest.fail("… is not in the dev build; add its token to _DEV_BUILT in tasks/shared/dev_builds.py")`.
  - Otherwise it calls
    `claim_artefact(CLI_TARGET_DIR / "debug" / binary, f"task-built-{binary}")`.
  - It never runs cargo. The prefix keeps it from overwriting
    `build_launcher`'s `accelerator` copy.
- **`_cargo_build(command, binary)` (:81-95)**, in order:
  1. Returns the memoised claim if there is one.
  2. Calls `require("cargo")`.
  3. Runs `subprocess.run([*command.argv(), "--quiet"], check=True, …)`.
  4. Calls `claim_artefact(CLI_TARGET_DIR / "debug" / binary)`.
  5. Fails with "not executable: …" unless the copy is executable.
  6. Memoises the claim.
- **Build helpers.**
  - `build_launcher()` (:107-115) is
    `_cargo_build(dev_build_command(DEV_BUILD), "accelerator")`. That is
    `build:cli:dev`'s exact build, so it relinks nothing, but cargo still
    uplifts. This build is the trigger of the bug.
  - `build_shim()` (:98-104) builds `-p accelerator-verify`.

**`tasks/shared/dev_builds.py`** defines:

- the `DevBinary(name, package, loopback_seam)` dataclass
- `LAUNCHER`, `SUBBINARIES` (every dispatched sub-binary except `_SERVER = "visualiser"`) and `SHIM`
- `_DEV_BUILT = ("vcs", "work", "corpus", "research", "migrate")`
- `DEV_BUILD = (LAUNCHER, *dev-built, SHIM)` (:61-65)
- `DEV_BUILD_NAMES` (:67)
- `dev_build_command` and `package_build_command`

All four of this bug's binaries are in `DEV_BUILD_NAMES`. The visualiser is
not.

**Importers of `dev_builds`:**

- `tasks/build.py:15` (`build:cli:dev`)
- `tasks/eval/toolchain.py:9`
- `tests/support/artefacts.py`
- `tests/integration/release_guard/test_release_guard.py:21`
- `tests/unit/tasks/test_dev_builds.py`
- `tests/unit/tasks/test_artefacts.py`
- `tests/unit/tasks/test_eval_toolchain.py:9`, which asserts at :67 that the
  evals' binaries are a subset of `DEV_BUILD_NAMES`

### How the helpers are tested

`tests/integration/entrypoint/test_built_artefacts.py` runs in lane
`test:integration:entrypoint`, which is `uv run pytest tests/integration/entrypoint -v`
with no xdist.

- `test_a_built_shim_is_claimed_out_of_cargos_uplift_path` (:18-25) runs a
  real `build_shim()` and asserts `CLI_TARGET_DIR not in shim.parents`, that
  the copy is executable, and its usage message.
- `test_a_claimed_shim_is_stable_across_calls` (:28-29) checks memoisation.
- `test_claiming_retries_while_the_uplift_path_is_absent(mocker, tmp_path)`
  (:32-52) is the simulated-gap test. It:
  1. writes `tmp_path/"artefact"` (`b"payload"`, mode 0o755)
  2. patches `artefacts.shutil.copy2` with `side_effect=vanishing`, which
     raises `FileNotFoundError` on attempts 1 and 2 and then delegates to the
     real copy
  3. asserts the content and that there were 3 attempts

  Because `artefacts.shutil` is the global `shutil` module, the patch is
  process-wide for the duration of the test. The real 0.05 s sleeps run.

`tests/unit/tasks/test_artefacts.py` runs in lane `test:unit:tasks`.

- Fixtures:
  - `no_claims` (:14-16) clears `_CLAIMED`.
  - `cargo_calls` (:19-29) stubs `require` and `subprocess.run`.
- Tests:
  - :32-45 pins `build_launcher`'s argv to `cli_dev`'s.
  - :48-52 pins the shim's argv.
  - :55-57 is the only refusal test:
    `pytest.raises(pytest.fail.Exception, match="_DEV_BUILT")` on
    `claim_task_built("accelerator-jira")`.

**Gaps.** No test covers `claim_artefact`'s timeout path or the
"not built: <path>" message. Nothing patches `time.monotonic` or
`CLAIM_TIMEOUT_SECONDS`.

**Call sites.**

- `claim_artefact`: only `test_built_artefacts.py:49`, plus its uses inside
  `artefacts.py`.
- `claim_task_built`:
  - `tests/integration/hooks/conftest.py:20` (`shim_bin`, claiming
    `accelerator-verify`). The same conftest has an autouse fixture,
    `cargo_is_unreachable` (:8-15), that makes `_cargo_build` fail.
  - `tests/integration/hooks/test_vcs_detect_hook.py:82,108`
    (`accelerator-vcs`, `accelerator`).
- `build_launcher`:
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py:80`
  - `tests/integration/skill-invocation/test_skill_invocation_conformance.py:81`

`tasks/README.md:606-633` ("Debug builds for the test lanes") already states
the policy: "A suite that runs a debug binary should claim it rather than
read `cli/target/debug` directly". No mechanism enforces it.

### Reader inventory: verification against the source tree

The work item lists 8 repository-rooted expressions. All 8 are confirmed at
the listed start lines:

| # | Location | Expression | Override | Evaluated |
|---|---|---|---|---|
| 1 | `tests/integration/research/test_lexer_differential.py:40` | `REPO_ROOT / "cli/target/debug/accelerator-research"` inside `GUARD = Path(os.environ.get("ACCELERATOR_RESEARCH_BIN", …))` (:37-42) | `ACCELERATOR_RESEARCH_BIN` | import (module constant) |
| 2 | `tests/integration/research/test_profile_invocations.py:24` | same `GUARD` shape (:21-26) | `ACCELERATOR_RESEARCH_BIN` | import |
| 3 | `tests/integration/hooks/test_research_guard_registration.py:21` | `BUILT_LAUNCHER = REPO_ROOT / "cli/target/debug/accelerator"` | none | import |
| 4 | same file :22 | `BUILT_RESEARCH = REPO_ROOT / "cli/target/debug/accelerator-research"` | none | import |
| 5 | `tests/integration/conformance/test_conformance.py:76` | `os.environ.get("ACCELERATOR_BIN", str(REPO_ROOT / "cli/target/debug/accelerator"))` in `_launcher()` (:74-77) | `ACCELERATOR_BIN` | per call, but effectively at collection (see below) |
| 6 | `tests/integration/evals/test_work_skill_eval_contract.py:29` | `WORK = Path(os.environ.get("ACCELERATOR_WORK_BIN", REPO_ROOT / "cli/target/debug/accelerator-work"))` (:27-31) | `ACCELERATOR_WORK_BIN` | import |
| 7 | `tasks/test/helpers.py:35` | `str(repo / "cli" / "target" / "debug" / "accelerator")`, where `repo = repo_root()` (:34) | `ACCELERATOR_BIN` | per call (task time) |
| 8 | `tasks/test/helpers.py:44` | `repo / "cli" / "target" / "debug" / "accelerator-corpus"` (:43-45) | `ACCELERATOR_CORPUS_BIN` | per call |

Each test file defines its own module-local
`REPO_ROOT = Path(__file__).resolve().parents[3]`: test_lexer_differential
:35, test_profile_invocations :20, test_research_guard_registration :19,
test_conformance :28, test_work_skill_eval_contract :26. The research and
evals defaults are `Path`s passed to `os.environ.get`. The conformance
default is a `str`.

**Hooks test details (`test_research_guard_registration.py`).**

- `_plugin_root(tmp_path)` (:64-89) asserts `built.is_file()` for both
  constants (:65-69).
- It copies `BUILT_LAUNCHER` with `shutil.copy2` to
  `root / "cli/target/debug/accelerator"` (:86-88), with no retry.
- `BUILT_RESEARCH` is never copied. It is passed as `research_bin`
  (:148, :156) and exported as `ACCELERATOR_RESEARCH_BIN` (:109), so the
  launcher executes it in place from cargo's output path.
- `_run_guard` strips every `ACCELERATOR_*` variable from the environment
  (:98-112). This is consistent with the item's "the hooks test has no
  override".

**The conformance test runs the launcher during collection.**
`_schema_banks()` (:80-92, `@functools.cache`) runs
`[_launcher(), "corpus", "frontmatter", "print-schema"]`, and
`SCHEMA = _schema()` (:107) is module level. Under
`invoke test.integration.conformance` the overlay has already claimed the
binary and set `ACCELERATOR_BIN`, so this is harmless after the fix. Run
directly under pytest, though, the conformance lookup runs at import. The
item requires fixture-time lookup only for the research suite.

**Additional repository-rooted readers (not in the inventory):**

- `tasks/test/e2e.py:28`: `SERVER_BIN = CLI_TARGET_DIR / "debug/accelerator-visualiser"`.
  - It is in the guard's scan scope (`tasks/test/`) and rooted at a named
    repository root, so the specified guard would report it.
  - Uses: :60 (exported as `ACCELERATOR_VISUALISER_BIN`), :164-166 (an
    existence check) and :189 (`run_against_host_server`).
  - `tests/unit/tasks/test_e2e_visualiser.py:15` pins
    `env["ACCELERATOR_VISUALISER_BIN"] == str(SERVER_BIN)`.
  - The visualiser is built by `build:server:dev`, is not in `DEV_BUILD`,
    and cannot pass `claim_task_built`'s refusal.
- `tasks/dev.py:33`: `_SERVER_BIN = CLI_TARGET_DIR / "debug/accelerator-visualiser"`.
  It is outside `tasks/test/`, so the guard does not scan it.
- `tasks/shared/paths.py:22`: `CLI_INSTRUMENTED_BUILD_DIR = CLI_TARGET_DIR / "llvm-cov-target" / "debug"`.
  This is a different target directory, outside the scan.
- `tasks/eval/toolchain.py:34`: `Toolchain.debug(root)` builds
  `root / "cli/target/debug"`, then the launcher, corpus, research, vcs and
  migrate paths. Its callers with a real repository root are:
  - `tests/integration/eval-fixtures/test_reference_corpus.py:29`, which
    executes corpus (:57) and research (:83) in place. This is a live reader
    of two `DEV_BUILD` binaries.
  - `tests/unit/tasks/test_ask_and_report_runs.py:14`, which passes
    `TOOLCHAIN` to `runs.errored_sessions` (:288). Whether this executes a
    binary was not established.
  - `tasks/eval/ask_and_report/orchestration.py:150` and
    `tasks/eval/citing_once/runs.py:226`, which are the evals themselves
    (operator-run).

  `Toolchain.session_env()` replaces existing `ACCELERATOR_*_BIN` overrides
  on purpose (docstring at :48-49).

**Non-repository-rooted matches.** These are function parameters, `tmp_path`
or `/workspace/` literals:

- `test_accelerator_entrypoint.py:448,601,623`
- `test_research_guard_registration.py:86,107`
- `tests/unit/tasks/shared_fixture_doubles.py:16-17`
- `test_instrumented_build.py`, `test_rust.py`, `test_eval_toolchain.py`,
  `shared/test_sources.py`, `test_claude_coupling.py` and
  `shared/build_measurement/test_workspace.py`

**Other matches:**

- Docstring prose: `artefacts.py:3`, `test_built_artefacts.py:3` and
  `test_research_guard_registration.py:6`.
- `test_accelerator_entrypoint.py:448` is a bare relative default,
  `rel: str = "cli/target/debug/accelerator"`, with no root at all.
- No `os.path.join` involving `target` exists anywhere.

### How `accelerator_env` builds the overlay (`tasks/test/helpers.py`)

- **Signature (:9-49).** `def accelerator_env(*, corpus_bin: bool = False) -> dict[str, str]`.
  It returns a fresh dictionary and never mutates `os.environ` (docstring
  :13-17).
- **Root.** It uses the module's own `repo_root()` (:5-6,
  `Path(__file__).resolve().parents[2]`), not `tasks.shared.paths`.
- **Values.**
  - `ACCELERATOR_BIN = os.environ.get("ACCELERATOR_BIN", default_bin)` (:37)
  - `ACCELERATOR_PLUGIN_ROOT` defaults to the repository root (:38-40)
  - With `corpus_bin`, `ACCELERATOR_CORPUS_BIN` follows the same pattern
    (:42-48)

  Overrides are therefore already respected, so the item's "used as given"
  rule only has to be kept.
- **Callers:**
  - `integration.conformance` (`corpus_bin=True`)
  - `integration.visualiser` (`env=accelerator_env()`, :67)
  - `_ensured_runtime_trees` for design-automation (:345-371), which runs
    `<ACCELERATOR_BIN> cache ensure driver browser`
- **Tests.**
  - No dedicated unit test exists.
  - `tests/unit/tasks/test_design_automation_runtime_trees.py:66-73`
    monkeypatches `ACCELERATOR_BIN=/dev/launcher` and asserts the env
    contains `accelerator_env().items()`. That indirectly covers the
    override.
  - `tests/unit/tasks/test_cargo_and_node_lanes.py:77-91` calls
    `integration.visualiser` with a mocked `Context`, but does not check the
    env.
  - No unit test calls `integration.conformance`.

After the fix, the visualiser and design-automation lanes would also claim
`accelerator` through the overlay. The work item says these tasks need no
change of their own. The design-automation test at :73 compares against a
second `accelerator_env()` call, so it relies on the overlay being
deterministic across calls. With a claim, two calls must return the same
claimed path, either memoised or with the same name and directory.

### How the lanes start their binaries (`tasks/test/integration.py`, `mise.toml`)

`run_pytest_lane` (`tasks/test/filters.py:82-96`) calls
`context.run(command_line(...), **_environment(env))`.

| Lane | Task | Command | Overlay | mise depends |
|---|---|---|---|---|
| research | :242-256 | `uv run pytest tests/integration/research -v` | none | `build:cli:dev` (mise.toml:517-523) |
| conformance | :195-207 | direct `context.run("uv run pytest tests/integration/conformance -v", env=accelerator_env(corpus_bin=True))`, no filter | yes | `build:cli:dev` (:415-418) |
| hooks | :224-236 | `uv run pytest tests/integration/hooks -v` | none | `build:cli:dev` (:509-515) |
| evals | :210-221 | `uv run pytest tests/integration/evals -v` | none | `build:cli:dev` (:407-413) |
| eval-fixtures | :150-158 | `uv run pytest tests/integration/eval-fixtures -v` | none; binaries come from `Toolchain.debug` | `build:cli:dev` (:420-426) |
| entrypoint | :112-124 | pytest; calls `build_launcher()` | none | `deps:install:python`, `build:cli:dev` |
| skill-invocation | :144-147 | pytest; calls `build_launcher()` | none | `deps:install:python`, `build:cli:dev` |
| visualiser | :36-68 | cargo test via `run_libtest_lane` | `accelerator_env()` | `build:server:dev`, `build:cli:dev` |
| design-automation | :397-464 | launcher `cache ensure`, then `node --test` | `accelerator_env()` | `build:cli:dev` |

- **Concurrency.** `test:integration` (mise.toml:552-569) is a
  depends-only roll-up ("in parallel"). `default` (:867-869) depends on
  builds, checks and `test`. `mise.toml [settings]` sets no `jobs`.
- **Edge guard.** `tests/unit/tasks/test_mise.py:66-80`
  (`_LANES_RUNNING_DEV_BINARIES`) together with
  `test_a_task_running_dev_binaries_depends_on_the_dev_build` (:171-172)
  pins the `build:cli:dev` edge for each of these lanes.
- **Where the gap comes from.** By the time any of these lanes starts, the
  mise-level build has finished. The only builds that can still overlap are
  the pytest-driven `build_launcher()` calls in entrypoint and
  skill-invocation (and `build_shim()` in the tasks suites).

### Where a task-side claim could live, and how to test it

**Direction of imports.** `tests/support/` imports `tasks.*`:

- `artefacts.py`, `measured_effect.py`, `mise.py` and `stub_gated_tasks.py`
  all do.
- `tasks/` never imports `tests`.
- `pyproject.toml:64-67` sets `pythonpath = ["."]` and importlib mode.

So the copy-and-retry core, `CLAIM_TIMEOUT_SECONDS` and the mapping from a
name to cargo's output path must go under `tasks/shared/`.
`tests/support/artefacts.py` then delegates to it and keeps the
`pytest.fail` translation. This mirrors how `tasks/shared/cargo.py:157`
translates a domain error with `raise Exit(str(stale), code=1) from stale`.

**Candidate homes:**

- **A new module beside `dev_builds.py`**, for example
  `tasks/shared/claimed_builds.py` (name to be chosen in domain language).
  It can:
  - import `CLI_TARGET_DIR` from `tasks/shared/paths.py:21`
  - import `DEV_BUILD_NAMES` from `dev_builds`
  - use `Clock` from `tasks/shared/clock.py`
    (`Clock(sleep=time.sleep, now=time.monotonic)`) as the injectable
    sleep/now seam

  `tasks/shared/polling.py::wait_for_file` shows the repository's style for
  pinned loop semantics with an injected clock. It polls for existence,
  though, not copy-with-retry, so it cannot be reused directly: a copy can
  still race after an existence check.
- **Extending `dev_builds.py` itself.** It already owns "the debug build the
  test lanes and evals run" (its docstring), but it is a pure model module
  with no I/O today.

**Shape implied by the work item.** The module takes `target_dir` (default
`CLI_TARGET_DIR`) and `timeout` (default `CLAIM_TIMEOUT_SECONDS`) as
parameters, and callers name a binary. The pytest side wraps a domain
exception in `pytest.fail`. The task side wraps it in
`Exit(f"not built: {path}", code=1)`. The current copy seam is the
module-level `shutil.copy2`, which the existing simulated-gap test patches
via `artefacts.shutil`. If the core moves, that test's patch target moves
with it. Because `shutil` is the global module, the patch keeps working from
whichever module calls `shutil.copy2`.

**Temporary-directory lifetime.** Invoke runs tasks in-process, so a
module-level `TemporaryDirectory` in the task process outlives every
`context.run` child. That is the same mechanism `artefacts.py` relies on,
and it is cleaned by the finalizer at interpreter exit. Nothing in the
repository uses `atexit` today.

**Testing precedents** (lane `test:unit:tasks`, tests in
`tests/unit/tasks/shared/test_<module>.py` or `tests/unit/tasks/test_<module>.py`):

- **Exit assertions.**
  `with pytest.raises(Exit) as raised: …; assert raised.value.code == 1; assert raised.value.message == …`
  (`tests/unit/tasks/shared/test_cargo.py:266-273`). The `.code == 1` form
  also appears in `test_cargo_and_node_lanes.py:130`, `test_pytest_lanes.py:105`
  and `test_measure.py:3956`.
- **Context doubles.** `tests/unit/tasks/recording_context.py`
  (`RecordingContext`, an invoke `MockContext` with `.calls` and `.argvs`),
  and `mocker.MagicMock(spec=Context)` with `run.side_effect`
  (`test_stub_gated_tasks_hold_the_exchange_lock.py:62-97`).
- **Subprocess children.** No test runs an invoke task in a subprocess and
  asserts on its exit code or on a missing traceback. The closest patterns
  are:
  - `[sys.executable, "-c", script, …]` with `cwd=REPO_ROOT`
    (`tests/unit/tasks/shared/test_workflow_annotations.py:71-108`,
    `test_cargo_cache_guard.py:708-743`)
  - the `Child` handshake class in
    `tests/unit/tasks/shared/shared_fixtures/test_runs.py:42-90`, which runs
    an inline script, handshakes over stdout with `select`, then kills it.
    This matches the item's "prints the claimed path and then waits on
    stdin" criterion.
  - `subprocess.run(["mise", "run", …])` with
    `assert result.returncode == 0, result.stdout + result.stderr`
    (`tests/integration/tasks/test_mise_freshness.py`)
- **Concurrency rule.** Probes stay in `tmp_path` and never touch the live
  tree, because `test:unit:tasks` runs alongside the lint lanes (stated in
  `test_claude_coupling.py:3-5`). This matches the item's "no test touches
  the real `cli/target/`".

### How a guard could find every bare-path reader

**Existing guard shapes:**

- **Regex line scanners with an allowlist, a floor and fail-closed checks.**
  - `tasks/lint/claude_coupling.py` uses `walk_files`, an `_FILES` tuple
    checked by `_require_file`, `_MIN_SCANNED = 200`, which raises
    "scope discovery is broken", and findings of the form
    `f"{rel}:{number}:{line}"`. It is tested in `test_claude_coupling.py`
    with classes `TestFlagging`, `TestScopeBoundaries`, `TestFailClosed` and
    `TestRealTree`.
  - `tasks/lint/store_duplication.py` keeps an `ALLOWLIST` frozenset of
    repo-relative paths, each with a reason.
- **AST scanners over source text.**
  - `tests/unit/tasks/task_source_scan.py` provides
    `environment_assignments(source)` and
    `cargo_invocations(source) -> list[CargoInvocation(text, line)]`. Both
    use `ast.parse` and `ast.walk` and exclude docstrings and f-string parts.
    They are tested in `test_task_source_scan.py` with inline
    `textwrap.dedent` strings in `pytest.param(..., id=…)`, asserting `.line`.
  - `tests/unit/tasks/rust_cache_rules.py::_cargo_calls_outside_the_helper`
    (:509-522) walks `(root/"tasks").rglob("*.py")`, exempts
    `CARGO_HELPER = Path("tasks/shared/cargo.py")`, and yields
    `Finding(rule, f"{relative}:{line} …")`. The real-tree assertion is
    `rust_cache_findings(...) == []` (`test_rust_cache_workflow.py:582-583`).
  - `tests/unit/tasks/shared/build_measurement/test_imports.py` is a compact
    AST import-layering guard.
- **Enumeration.**
  - `tasks/shared/sources.py::walk_files(repo, subtree=None, prune=…)`
    (:72) yields repo-relative paths, honours `.gitignore` and prunes build
    output.
  - `git ls-files` is deliberately avoided because it is blind inside a jj
    workspace (`sources.py:8-12`).

**What the bare-path guard needs beyond these precedents:**

- **Matching the expression forms in the inventory.** An AST approach
  handles all the required forms:
  - multi-segment string literals joined by `/`: `REPO_ROOT / "cli/target/debug/x"`
  - per-segment `/` chains: `repo / "cli" / "target" / "debug" / "x"`
  - `CLI_TARGET_DIR / "debug/x"`
  - `os.path.join`
  - f-strings
  - local aliases (`repo = repo_root()`)

  The approach: walk `BinOp(Div)` chains and `Call(os.path.join)`, flatten
  them to a root name plus literal segments, normalise the joined text, and
  test whether it contains `target/debug` (or, for a `CLI_TARGET_DIR` root,
  starts with `debug`). Resolving aliases means tracking simple `Name = <root
  expr>` assignments in the same scope. The line to report is the
  expression's start line, `node.lineno`. This matches the item's
  expectation of `test_lexer_differential.py:40` (the inner expression)
  rather than :37 (the `GUARD = Path(` line).
- **Reporting.** `Finding`-style `path:line` strings, compared as a set in
  the real-tree test.
- **Fixtures.** No `.py` fixture sources exist under
  `tests/unit/tasks/fixtures/` today. Every existing AST scanner test inlines
  its source. The item requires fixture files, passed to the guard as text
  with a nominal path. If those files end in `.py`:
  - ruff would lint and format them. `pyproject.toml` excludes only
    `workspaces`, and pyrefly excludes `tests/`.
  - pytest would collect any named `test_*.py`.
  - the guard's own repository scan would see them. The item handles this
    with its allowlist for `tests/unit/tasks/fixtures/`.

  A non-`.py` suffix, or fixture names that avoid `test_` and are valid,
  ruff-clean Python, avoids the first two problems.
- **Scope interaction.**
  - `tasks/test/e2e.py:28` is inside the scan and rooted at
    `CLI_TARGET_DIR`, so the guard reports it unless the visualiser is
    excluded: by allowlist, by limiting matches to `DEV_BUILD_NAMES`, or by
    claiming it too.
  - `Toolchain.debug(REPO_ROOT)` hides the path behind a call, so the
    eval-fixtures reader escapes an expression-only guard.

## Code References

- `tests/support/artefacts.py:1-9`: docstring on the uplift gap
- `tests/support/artefacts.py:31-42`: roots, `CLAIM_TIMEOUT_SECONDS`, process `TemporaryDirectory`, `_CLAIMED`
- `tests/support/artefacts.py:45-61`: `claim_artefact` copy-and-retry, `pytest.fail("not built: …")`
- `tests/support/artefacts.py:64-78`: `claim_task_built` and its `DEV_BUILD_NAMES` refusal
- `tests/support/artefacts.py:81-115`: `_cargo_build`, `build_shim`, `build_launcher`
- `tasks/shared/dev_builds.py:15,57,61-67`: `_SERVER` exclusion, `_DEV_BUILT`, `DEV_BUILD`, `DEV_BUILD_NAMES`
- `tasks/shared/paths.py:10,18,21,22`: `REPO_ROOT`, `CLI_DIR`, `CLI_TARGET_DIR`, `CLI_INSTRUMENTED_BUILD_DIR`
- `tasks/shared/clock.py`: injectable `Clock(sleep, now)`
- `tasks/shared/polling.py`: `wait_for_file`, a pinned-semantics poll with an injected clock
- `tasks/shared/sources.py:47,72`: `repo_root()`, `walk_files`
- `tasks/test/helpers.py:5-49`: `repo_root`, `accelerator_env` (lines 35 and 44 are readers)
- `tasks/test/integration.py:36-68,112-158,195-256,345-371`: lane tasks
- `tasks/test/filters.py:82-96`: `run_pytest_lane`
- `tasks/test/e2e.py:28`: `SERVER_BIN`, a ninth in-scope repository-rooted `target/debug` expression
- `tasks/eval/toolchain.py:33-43`: `Toolchain.debug(root)`, which builds `root / "cli/target/debug"`
- `tests/integration/eval-fixtures/test_reference_corpus.py:29,57,83`: eval-fixtures runs corpus and research in place
- `tests/integration/entrypoint/test_built_artefacts.py:32-52`: simulated-gap test
- `tests/unit/tasks/test_artefacts.py:14-57`: build-argv pins and the refusal test
- `tests/integration/hooks/conftest.py:8-20`: hooks lane refuses builds and claims the shim
- `tests/integration/hooks/test_research_guard_registration.py:19-22,64-112`: unmigrated hooks reader
- `tests/integration/conformance/test_conformance.py:74-107`: `_launcher()`, with the schema computed at collection
- `tests/unit/tasks/test_mise.py:66-80,171-172`: lanes running dev binaries depend on `build:cli:dev`
- `tests/unit/tasks/test_design_automation_runtime_trees.py:66-73`: only test touching `accelerator_env`
- `tests/unit/tasks/task_source_scan.py`, `tests/unit/tasks/rust_cache_rules.py:509-522`: AST guard precedents
- `tasks/lint/claude_coupling.py:36-142`: regex guard with floor, fail-closed checks and allowlist
- `tests/unit/tasks/shared/test_cargo.py:266-273`: `Exit` code and message assertions
- `tests/unit/tasks/shared/shared_fixtures/test_runs.py:42-90`: child-process handshake pattern
- `tasks/README.md:606-633`: "should claim it rather than read `cli/target/debug` directly"

## Architecture Insights

- **One-way dependency.** `tests/support` imports from `tasks/shared`, never
  the reverse. Shared build-system logic belongs in `tasks/shared/`, and the
  pytest helpers adapt it to pytest's failure vocabulary. The new claim core
  follows the same layering as `dev_builds` and `cargo_command`.
- **Duplicated roots.** `REPO_ROOT` and `CLI_TARGET_DIR` exist in
  `tasks/shared/paths.py`. They are re-derived in `tests/support/artefacts.py`,
  in `tasks/test/helpers.py` (as `repo_root()`) and in roughly 60 test
  modules. Moving the name-to-path mapping into `tasks/shared` and having
  callers name a binary removes the place where readers compose the path
  themselves.
- **Policy without enforcement.** The README states the claim policy, and
  `test_mise.py` enforces the build edge. Nothing enforces the claim itself,
  which is the gap the guard closes.
- **Override semantics differ.** `accelerator_env` and the test-module
  defaults respect existing `ACCELERATOR_*_BIN` variables.
  `Toolchain.session_env` deliberately replaces them.
- **Error translation.** The repository keeps the failure vocabulary at the
  edge (`pytest.fail` in tests, `Exit(code=1)` in tasks) and raises domain
  errors in shared code (`cargo.py:157`).

## Historical Context

- `meta/work/PP-954-make-the-bootstrap-test-suites-fast-and-hermetic.md`,
  `meta/research/codebase/2026-11-10-PP-954-bootstrap-test-suites-fast-and-hermetic.md`
  and `meta/plans/2026-11-11-PP-954-bootstrap-test-suites-fast-and-hermetic.md`
  introduced `claim_artefact` and `claim_task_built`.
- `meta/plans/2026-12-06-PP-958-cut-rust-compile-cost.md` and its
  research/validation discuss `dev_builds.py` and `DEV_BUILD` at length.
- `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  covers the `tasks/shared` cargo modules (`cargo.py`, `cargo_command.py`,
  `cargo_cache_guard.py`) and the AST cargo-call guard.
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` is the
  parent epic's research and lists the flakes PP-1024 names.
- `meta/reviews/work/draft-bp3vee-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail-review-1.md`
  is the review of this work item.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` records the
  invoke-based `tasks/` structure.

## Related Research

- `meta/research/codebase/2026-11-10-PP-954-bootstrap-test-suites-fast-and-hermetic.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

1. **`tasks/test/e2e.py:28` (visualiser `SERVER_BIN`).** The specified guard
   reports it on `main`, so the "exactly eight findings" criterion fails as
   written. The options are:
   - allowlist it with a reason: the visualiser is built by
     `build:server:dev`, is not in `DEV_BUILD`, and no pytest-driven build
     uplifts it
   - restrict the guard to `DEV_BUILD_NAMES` binaries
   - expand the inventory to nine and claim it, which would require a claim
     path outside `claim_task_built`'s `DEV_BUILD_NAMES` refusal
2. **The eval-fixtures lane.**
   `tests/integration/eval-fixtures/test_reference_corpus.py:29` runs
   `accelerator-corpus` and `accelerator-research` from cargo's output path
   via `Toolchain.debug(REPO_ROOT)`. It is exposed to the same gap, but it is
   not in the inventory and an expression-only guard cannot detect it,
   because the path is built in `tasks/eval/toolchain.py`. Should it be
   migrated, for example by giving `Toolchain` a claimed constructor, and
   should the guard also flag `Toolchain.debug(<repository root>)` calls?
   `tests/unit/tasks/test_ask_and_report_runs.py:14` uses the same
   construction. Whether it executes the binaries was not established.
3. **Determinism of `accelerator_env()`.**
   `test_design_automation_runtime_trees.py:73` compares the task's env
   against a second `accelerator_env()` call, with `ACCELERATOR_BIN`
   overridden. With overrides set, the claim is skipped, so that test is
   unaffected. Without overrides, repeated overlay calls in one process
   should return the same claimed path (memoised), as `build_launcher`
   does.
4. **Fixture file format for the guard's unit tests.** `.py` fixtures under
   `tests/unit/tasks/fixtures/` would be ruff-linted and formatted, and
   pytest-collected if named `test_*`. There is no precedent for `.py`
   fixture sources. A neutral suffix or ruff-clean, non-`test_` names would
   avoid both.
5. **No timeout test exists for `claim_artefact`.** The task-side tests
   specified in the item would be the first tests of the timeout path. The
   shared core's `timeout` parameter makes them possible without patching
   the clock.
