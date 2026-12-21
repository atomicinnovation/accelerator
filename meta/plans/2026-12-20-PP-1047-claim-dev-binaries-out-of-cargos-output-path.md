---
type: "plan"
id: "2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path"
title: "Claim Dev Binaries Out of Cargo's Output Path Implementation Plan"
date: "2026-12-20T20:14:26+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1047"
parent: "work-item:PP-1047"
derived_from: ["codebase-research:2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output"]
tags: ["build-system", "ci", "flakes"]
revision: "b37a561e86ef6271885ae09e199e882b9769acf0"
repository: "accelerator"
last_updated: "2026-12-21T00:13:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Claim Dev Binaries Out of Cargo's Output Path Implementation Plan

## Overview

Lanes that run a dev binary straight from `cli/target/debug/<bin>` fail with
"No such file or directory" when a concurrent pytest-driven `cargo build`
uplifts that path. This plan moves the claim's copy-and-retry core into
`tasks/shared/`, adds a task-side claim that the `accelerator_env()` overlay
uses, migrates every reader in the work item's inventory onto a claimed copy,
and adds an AST guard that fails when a new reader appears.

## Current State Analysis

- `tests/support/artefacts.py:45-78` holds the only claim: `claim_artefact`
  retries `shutil.copy2` on `FileNotFoundError` for `CLAIM_TIMEOUT_SECONDS`
  (5.0) then calls `pytest.fail("not built: <path>")`; `claim_task_built`
  refuses names outside `DEV_BUILD_NAMES`. No seam for clock or timeout, and
  no test of the timeout path.
- `tasks/` never imports `tests/`, so a task-side claim needs the core under
  `tasks/shared/`. `tasks/shared/clock.py` provides an injectable `Clock`.
- Readers on `main` (the guard's ten findings):
  - `tests/integration/research/test_lexer_differential.py:40` and
    `tests/integration/research/test_profile_invocations.py:24`: module
    constant `GUARD`, evaluated at import.
  - `tests/integration/hooks/test_research_guard_registration.py:21,22`:
    `BUILT_LAUNCHER` (copied without retry by `_plugin_root`) and
    `BUILT_RESEARCH` (run in place).
  - `tests/integration/conformance/test_conformance.py:76`: `_launcher()`,
    first called at collection through `SCHEMA = _schema()` (:107).
  - `tests/integration/evals/test_work_skill_eval_contract.py:29`: module
    constant `WORK`.
  - `tests/integration/eval-fixtures/test_reference_corpus.py:29`:
    `TOOLCHAIN = Toolchain.debug(REPO_ROOT)`, which runs corpus (:57),
    research (:83) and the launcher (preflight) in place.
  - `tests/unit/tasks/test_ask_and_report_runs.py:14`: same construction, but
    its one user runs only `git` (verified by recording `subprocess.run`); a
    guard finding, not a reader.
  - `tasks/test/helpers.py:35,44`: the overlay's `ACCELERATOR_BIN` and
    `ACCELERATOR_CORPUS_BIN` defaults.
- `tasks/test/e2e.py:28` names `accelerator-visualiser`, which is not in
  `DEV_BUILD_NAMES`; it is outside the guard by rule.
- Unit tests reach the overlay without an override:
  `tests/unit/tasks/test_cargo_and_node_lanes.py:78,87,182` (visualiser lane)
  and `tests/unit/tasks/test_design_automation_runtime_trees.py:52,84,107,
  120,127`. `test:unit:tasks` has no `build:cli:dev` edge, so once the
  overlay claims, these tests must give the overlay a stub override.

## Desired End State

- `tasks/shared/dev_binary_claims.py` owns `CLAIM_TIMEOUT_SECONDS`, the
  mapping from a binary name to cargo's output path, the copy-and-retry core,
  the dev-build refusal, the process-lifetime claim store `ClaimedBinaries`,
  the override rule `overridden_or_claimed` and the task-side claim
  `claim_or_exit`.
- `tests/support/artefacts.py` delegates to it and keeps only the
  `pytest.fail` translation and the cargo-building helpers.
- Every reader resolves its binary through a named lookup that returns the
  override as given or a claimed copy.
- The guard reports nothing on the tree, and `mise run` is green.

Verify with `mise run`, the forced reproduction (Phase 6), and the guard's
real-tree test.

### Key Discoveries

- `artefacts.shutil` is the global `shutil` module, so the simulated-gap test
  keeps working once the patch target names the new module
  (`tests/integration/entrypoint/test_built_artefacts.py:47`).
- invoke's `Program.run` prints an `Exit`'s message and exits with its code,
  without a traceback; a subprocess test can run a one-task `Program` inline
  (`[sys.executable, "-c", script]`, pattern in
  `tests/unit/tasks/shared/test_workflow_annotations.py:71-108`).
- The stdin handshake pattern is `Child` in
  `tests/unit/tasks/shared/shared_fixtures/test_runs.py:42-90`.
- The launcher's `config` subcommand is built in (`cli/launcher/src/main.rs:634`),
  so a claimed launcher copy works for the eval-fixtures preflight; the
  conformance lane's `corpus` dispatch already goes through
  `ACCELERATOR_CORPUS_BIN`.
- AST guard precedents: `tests/unit/tasks/task_source_scan.py`,
  `tests/unit/tasks/rust_cache_rules.py:509-522`; enumeration via
  `tasks/shared/sources.py::walk_files`; a scan floor as in
  `tasks/lint/claude_coupling.py`. 266 `.py` files sit under `tests/` and
  `tasks/test/` today.
- The launcher hashes `current_exe()` into `launcher_id()`
  (`cli/launcher/src/launch/outbound/resolve/retention/mod.rs:16`), so a
  claimed launcher writes runtime-tree version claims under a new id each
  run. Those claims expire by `CLAIM_WINDOW` (`version_claims.rs`), so this
  is expected; the design-automation lane run in Phase 3 confirms it.
- Copies are removed by the `TemporaryDirectory` finalizer at interpreter
  exit; a task process killed by a signal leaves its copies behind, as the
  pytest-side claims already do.

## What We're NOT Doing

- Not claiming `accelerator-visualiser` (`tasks/test/e2e.py:28`,
  `tasks/dev.py:33`): not a dev-build binary.
- Not changing the evals themselves (`tasks/eval/ask_and_report/orchestration.py:150`,
  `tasks/eval/citing_once/runs.py:226`): operator-run, outside the scan.
- Not removing the pytest-driven `cargo build` calls in entrypoint and
  skill-invocation.
- Not adding an override to the hooks test or the eval-fixtures toolchain.
- Not moving `_cargo_build`'s own memo and directory onto
  `ClaimedBinaries`: it builds rather than reads a task-built binary, and is
  outside the reader inventory.
- Not moving the conformance module's collection-time launcher lookup to a
  fixture: under its task the override is always set, and run directly it
  fails collection with the same "not built: " message.

## Implementation Approach

Shared core first, then the guard pinned to today's findings, then one phase
per group of readers. Each reader phase removes its findings from the
guard's pinned set, so every phase is green and mergeable; the last phase
empties the set. For each reader the TDD order is: extract the named lookup
still returning cargo's output path (pure refactor, suite green), write the
new test (red on "outside `cli/target/`"), switch the lookup to the claim
(green).

## Phase 1: Shared claim core and the task-side claim

### Overview

Introduce `tasks/shared/dev_binary_claims.py`, make the pytest helpers
delegate to it, and add `claim_or_exit`.

### Changes Required

#### 1. Claim core

**File**: `tasks/shared/dev_binary_claims.py` (new)

```python
CLAIM_TIMEOUT_SECONDS = 5.0
_RETRY_INTERVAL_SECONDS = 0.05


class ClaimRefusedError(Exception):
    pass


class NotBuiltError(ClaimRefusedError):
    def __init__(self, built: Path) -> None:
        super().__init__(f"not built: {built}")


class NotInDevBuildError(ClaimRefusedError):
    def __init__(self, binary: str) -> None:
        super().__init__(
            f"{binary} is not in the dev build; add its token to _DEV_BUILT "
            "in tasks/shared/dev_builds.py"
        )


def cargo_output_path(binary: str, target_dir: Path = CLI_TARGET_DIR) -> Path:
    return target_dir / "debug" / binary


def require_dev_build(binary: str) -> None:
    if binary not in DEV_BUILD_NAMES:
        raise NotInDevBuildError(binary)


def copy_through_uplift_gap(
    built: Path,
    claimed: Path,
    *,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
    clock: Clock = Clock(),
) -> Path:
    deadline = clock.now() + timeout
    while True:
        try:
            shutil.copy2(built, claimed)
        except FileNotFoundError:
            if clock.now() >= deadline:
                raise NotBuiltError(built) from None
            clock.sleep(_RETRY_INTERVAL_SECONDS)
            continue
        return claimed


class ClaimedBinaries:
    def __init__(self, prefix: str) -> None: ...
    def claim(
        self, binary: str, *, target_dir: Path, timeout: float
    ) -> Path: ...


def overridden_or_claimed(
    binary: str, *, override: str, claim: Callable[[str], Path]
) -> str:
    if override in os.environ:
        return os.environ[override]
    return str(claim(binary))


_TASK_CLAIMS = ClaimedBinaries("accelerator-task-claims-")


def claim_or_exit(
    binary: str,
    *,
    target_dir: Path = CLI_TARGET_DIR,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
) -> Path:
    try:
        return _TASK_CLAIMS.claim(
            binary, target_dir=target_dir, timeout=timeout
        )
    except ClaimRefusedError as refused:
        raise Exit(str(refused), code=1) from refused
```

`ClaimedBinaries` creates its `TemporaryDirectory` lazily on the first claim
(importing `tasks` must not create a directory), keeps it for the life of
the process (removed by its finalizer at interpreter exit), refuses names
outside the dev build, and memoises each claim by `(target_dir, binary)` so
repeated lookups in one process return the same, never-rewritten file. Each
`(target_dir, binary)` key claims into its own `tempfile.mkdtemp`
subdirectory of the store, so two target directories never share a claimed
file, whatever their basenames. The override keeps its raw string: a
relative or empty value reaches the child exactly as set.

#### 2. Pytest-side helpers delegate

**File**: `tests/support/artefacts.py`

- Drop the local `CLAIM_TIMEOUT_SECONDS`; import `CLI_TARGET_DIR` from
  `tasks.shared.paths` instead of re-deriving `REPO_ROOT`/`CLI_TARGET_DIR`
  (keep the names importable, `test_built_artefacts.py` imports
  `CLI_TARGET_DIR`).
- `claim_artefact(built, *, timeout=CLAIM_TIMEOUT_SECONDS)` (its
  `claimed_name` parameter goes: only `claim_task_built` used it; see D6)
  calls `copy_through_uplift_gap` with that timeout and turns `NotBuiltError`
  into `pytest.fail(str(error))`.
- `claim_task_built(binary, *, target_dir=CLI_TARGET_DIR,
  timeout=CLAIM_TIMEOUT_SECONDS)` claims through its own
  `ClaimedBinaries("accelerator-task-built-")`, translating
  `ClaimRefusedError` into `pytest.fail`. Its separate store replaces
  the `task-built-` name prefix, and its memo means every lookup of a binary
  returns the same file, never re-copied while another module holds it.
- `_cargo_build` claims `cargo_output_path(binary)`.
- New `overridden_or_task_built(binary: str, *, override: str) -> Path`:
  `Path(overridden_or_claimed(binary, override=override,
  claim=claim_task_built))`.

**File**: `tests/integration/entrypoint/test_built_artefacts.py` — the
simulated-gap test patches `dev_binary_claims.shutil.copy2`.

#### 3. Claimed-copy assertion for later phases

**File**: `tests/support/claimed_copies.py` (new)

`assert_claimed_copy_of(claimed: Path, binary: str)` asserts
`CLI_TARGET_DIR not in claimed.resolve().parents`, `os.access(claimed,
os.X_OK)`, and byte equality with a fresh `copy_through_uplift_gap` of
`cargo_output_path(binary)` into a temporary directory, so the comparison
itself never reads through the gap.

### Tests (written first)

**File**: `tests/unit/tasks/shared/test_dev_binary_claims.py` (new; all
under `tmp_path`, never the real `cli/target/`)

- `copy_through_uplift_gap` returns the copy after two `FileNotFoundError`
  attempts (patch `shutil.copy2` as the simulated-gap test does), the task-side
  mirror of `test_claiming_retries_while_the_uplift_path_is_absent`.
- With a fake `Clock` that advances, an always-absent source raises
  `NotBuiltError` whose message is `f"not built: {built}"` and the loop sleeps
  only `_RETRY_INTERVAL_SECONDS`.
- `claim_or_exit("accelerator-research", target_dir=empty, timeout=0.1)`
  raises `Exit` with `code == 1` and message
  `f"not built: {empty / 'debug' / 'accelerator-research'}"` (absolute).
- `claim_or_exit("accelerator-visualiser", ...)` raises `Exit` naming
  `_DEV_BUILT`.
- A fresh `ClaimedBinaries` (prefix under a patched `tempfile.tempdir`
  pointing at `tmp_path`) has created no directory before its first claim,
  and exactly one directory with its prefix under `tmp_path` after it.
- Two claims of the same binary and target dir return the same path with
  `shutil.copy2` (spied) called once; the copy is executable and byte-equal
  to the source.
- Claiming one binary name from two target dirs with the same basename
  (`tmp_path / "a" / "target"`, `tmp_path / "b" / "target"`) and different
  bytes returns two paths, each still byte-equal to its own source after
  both claims.
- `overridden_or_claimed` returns the override's raw string (`./accelerator`
  and `""` unchanged) without calling the claim when the variable is set,
  and the claim's result otherwise.
- Subprocess: an inline script runs a one-task invoke `Program` whose task
  claims from an empty target dir with `timeout=0.1`; the exit code is
  non-zero, stderr contains "not built: ", and stderr has no
  "Traceback (most recent call last)".
- Subprocess: a task claims from a populated tmp target dir, runs
  `context.run(f"test -x {claimed}")`, then raises `Exit(code=1)` unless the
  claimed path still exists; the test asserts exit code 0.
- Subprocess (`Child` handshake): a script claims, prints the claimed path,
  blocks on stdin; the test asserts the path exists, closes stdin, waits,
  and asserts the path is gone.

**File**: `tests/unit/tasks/test_artefacts.py` — add a timeout test:
`claim_artefact(absent, timeout=0.1)` fails with `pytest.fail.Exception`
matching `not built: <absent>`; `claim_task_built("accelerator-research",
target_dir=empty, timeout=0.1)` fails the same way, naming
`empty / "debug" / "accelerator-research"`. The memo behind
`claim_task_built` is the `ClaimedBinaries` memo tested above.

### Success Criteria

#### Automated Verification

- [x] New tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter dev_binary_claims`
- [x] `mise run test:unit:tasks --filter artefacts`
- [x] `mise run test:integration:entrypoint --filter uplift`
- [x] `mise run build-system:check`

#### Manual Verification

- [x] `rg -n "CLAIM_TIMEOUT_SECONDS =" tasks tests` shows one definition.

---

## Phase 2: The cargo-output reader guard

### Overview

An AST guard over `tests/` and `tasks/test/` reports every expression naming
cargo's output path for a dev-build binary and every
`Toolchain.debug(<repository root>)` call. Its real-tree test pins today's
ten findings, so the guard lands green and each later phase shrinks the set.

### Changes Required

**File**: `tests/unit/tasks/cargo_output_readers.py` (new)

```python
@dataclasses.dataclass(frozen=True)
class CargoOutputReader:
    path: str
    line: int


def cargo_output_readers(
    source: str,
    path: str,
    dev_build_names: frozenset[str] = DEV_BUILD_NAMES,
) -> list[CargoOutputReader]: ...


def cargo_output_readers_in(repo: Path) -> list[CargoOutputReader]: ...
```

Rules:

- **Repository roots** and their base paths: `REPO_ROOT`, `_REPO_ROOT`,
  `REPO`, `_REPO` and `repo_root()` (`""`), `CLI_DIR` (`"cli"`), `CLI_TARGET_DIR` (`"cli/target"`). A local
  alias is a simple `name = <root or rooted path>` assignment in the same
  function or module, and carries the segments of its value.
- **Path forms**: a left-associated `/` chain whose leftmost operand is a
  root and whose other operands are string constants; `os.path.join(root,
  *constants)`; an f-string beginning with a formatted root followed by
  constant text. Segments are joined and split on `/`. The fixtures name
  the `/` chain by its operand shape: `string_literal` is one constant
  holding the whole rest of the path (`REPO_ROOT /
  "cli/target/debug/accelerator"`), `slash_joined` is several multi-segment
  constants (`REPO_ROOT / "cli/target" / "debug/accelerator"`), and
  `segment_joined` is one segment per constant.
- **Not findings**: a rootless literal (`"cli/target/debug/accelerator"`,
  as at `tests/integration/entrypoint/test_accelerator_entrypoint.py:448`),
  and a chain with a non-constant operand (`CLI_TARGET_DIR / "debug" /
  LAUNCHER.name`).
- **Finding**: the resolved relative path ends in
  `target/debug/<name>` with `name` in `dev_build_names`. Only the full
  expression is reported, at its starting line (`node.lineno`).
- **Toolchain**: a call `Toolchain.debug(<root or alias>)` is a finding at
  the call's line.
- **Output-path mapping**: any reference to the name `cargo_output_path` is
  a finding at its line, so the mapping is never a way round the claim.
- **Exempt paths**: `tests/support/artefacts.py`,
  `tests/support/claimed_copies.py` and anything under
  `tests/unit/tasks/fixtures/` report nothing.
- `cargo_output_readers_in` walks `walk_files(repo, "tests")` and
  `walk_files(repo, "tasks/test")`, reads `.py` files only, and raises if
  fewer than 200 files were scanned (scope discovery broken).

**Files**: `tests/unit/tasks/fixtures/cargo-output-readers/*.source` (new;
neutral suffix, so ruff and pytest ignore them): one file per form
(`string_literal`, `slash_joined`, `segment_joined`, `os_path_join`,
`f_string`, `local_alias`, `toolchain_debug`), each with one expression per
repository root name on known lines (`local_alias` also holds an alias of
a rooted path, `debug = CLI_TARGET_DIR / "debug"`, at module and function
scope, and a use of an alias bound only in a sibling function, which
reports nothing; `slash_joined` also holds a chain nested in `str(...)`,
reported once); `output_path_mapping.source` (a call
`cargo_output_path("accelerator")` and a bare reference passed as an
argument); `other_roots.source` (`tmp_path`, a parameter `root`, a
`/workspace/` literal, a rootless literal, a `LAUNCHER.name` operand);
`non_dev_build.source` (`CLI_TARGET_DIR / "debug/accelerator-visualiser"`).

### Tests (written first)

**File**: `tests/unit/tasks/test_cargo_output_readers.py` (new)

- Each form fixture, under a nominal path such as
  `tests/integration/example/test_x.py`, reports exactly its expected lines,
  compared as sorted lists so a double report fails.
- `output_path_mapping.source` reports both lines.
- Each form fixture and `output_path_mapping.source` report nothing under
  nominal paths `tests/support/artefacts.py`,
  `tests/support/claimed_copies.py` or `tests/unit/tasks/fixtures/x.py`.
- `other_roots.source` reports nothing.
- `non_dev_build.source` reports nothing by default, and reports its line
  when `dev_build_names=DEV_BUILD_NAMES | {"accelerator-visualiser"}`.
- Real tree: `sorted(cargo_output_readers_in(REPO_ROOT)) ==
  sorted(UNMIGRATED_READERS)`, where `UNMIGRATED_READERS` is the ten
  findings listed under Current State.
  A second assertion: `tasks/test/e2e.py` is absent from the findings.
- Fail closed: a repo with too few files raises.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter cargo_output_readers`
- [x] `mise run build-system:check` (fixtures not linted; no `.py` files
      added under fixtures)

#### Manual Verification

- [x] Temporarily remove one entry from `UNMIGRATED_READERS`: the real-tree
      test fails naming it. Restore.

---

## Phase 3: The overlay and the conformance lane

### Overview

`accelerator_env()` claims through `claim_or_exit`; the conformance test's
`_launcher()` claims when no override is set.

### Changes Required

**File**: `tasks/test/helpers.py`

`ACCELERATOR_BIN` is `overridden_or_claimed("accelerator",
override="ACCELERATOR_BIN", claim=claim_or_exit)`; with `corpus_bin`,
`ACCELERATOR_CORPUS_BIN` is the same for `"accelerator-corpus"`. Update the docstring: the binaries are claimed copies
of what `build:cli:dev` built.

**File**: `tests/integration/conformance/test_conformance.py`

`_launcher()` returns `overridden_or_claimed("accelerator",
override="ACCELERATOR_BIN", claim=claim_task_built)`, keeping a raw
override string.

**File**: `tests/unit/tasks/conftest.py` — a lane-wide autouse fixture
`overlay_binaries_stubbed` sets `ACCELERATOR_BIN` and
`ACCELERATOR_CORPUS_BIN` to stub paths under `tmp_path`, beside
`outside_a_ci_cache_job`, so no unit test claims from the live
`cli/target/`. Existing assertions in `test_cargo_and_node_lanes.py` and
`test_design_automation_runtime_trees.py` keep their meaning; a test that
exercises the claim deletes the variables itself.

**File**: `tests/unit/tasks/test_cargo_output_readers.py` — remove
`tasks/test/helpers.py:35`, `:44` and `test_conformance.py:76` from
`UNMIGRATED_READERS`.

### Tests (written first)

- `tests/unit/tasks/test_accelerator_env.py` (new): with the lane-wide
  stubs in place, `accelerator_env(corpus_bin=True)` returns them as given
  and `claim_or_exit` (spied with `mocker`) is not called.
- `tests/integration/conformance/test_claimed_binaries.py` (new; runs in the
  conformance lane, which has the `build:cli:dev` edge): with both variables
  deleted via `monkeypatch`, `accelerator_env(corpus_bin=True)` returns
  `ACCELERATOR_BIN` and `ACCELERATOR_CORPUS_BIN` that each pass
  `assert_claimed_copy_of`.
- In `test_conformance.py` itself, so the module is never imported twice:
  with `ACCELERATOR_BIN` deleted, `_launcher()` passes
  `assert_claimed_copy_of`; with it set to a stub, `_launcher()` returns the
  stub and `claim_task_built` is not called.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks`
- [x] `mise run test:integration:conformance`
- [x] `mise run test:integration:design-automation`
- [x] `mise run test:integration:visualiser`
- [x] `mise run build-system:check`

#### Manual Verification

- [x] Forced reproduction for conformance (Phase 6, steps for
      `accelerator-corpus` and `accelerator`): one "not built: " line, a
      non-zero exit, no traceback, no "No such file or directory".

---

## Phase 4: Research, hooks and evals readers

### Overview

Each pytest-side reader gets a named lookup and a fixture.

### Changes Required

**Files**: `tests/integration/research/test_lexer_differential.py`,
`tests/integration/research/test_profile_invocations.py`

```python
def research_guard() -> Path:
    return overridden_or_task_built(
        "accelerator-research", override="ACCELERATOR_RESEARCH_BIN"
    )


@pytest.fixture(scope="module")
def guard() -> Path:
    return research_guard()
```

Remove module constant `GUARD`; the code that ran `GUARD` (the harness at
:219 and :62) takes the fixture's path. The `is_file()` assertions (:294,
:71) go, since the claim itself fails with "not built: ".

**File**: `tests/integration/hooks/test_research_guard_registration.py`

Replace `BUILT_LAUNCHER`/`BUILT_RESEARCH` with lookups `built_launcher()` and
`built_research()` returning `claim_task_built("accelerator")` and
`claim_task_built("accelerator-research")`, plus fixtures. `_plugin_root`
copies from the claimed launcher; tests pass the claimed research binary as
`research_bin`. No override is added.

**File**: `tests/integration/evals/test_work_skill_eval_contract.py`

`work_binary()` returns `overridden_or_task_built("accelerator-work",
override="ACCELERATOR_WORK_BIN")`, with a module fixture replacing `WORK`;
the existence assertion at :280 goes.

**File**: `tests/unit/tasks/test_cargo_output_readers.py` — remove the five
findings for these modules from `UNMIGRATED_READERS`.

### Tests (written first, after the extract-lookup refactor)

In each module, with the override deleted via `monkeypatch`:
`assert_claimed_copy_of(research_guard(), "accelerator-research")` (both
research modules), `assert_claimed_copy_of(built_launcher(), "accelerator")`
and `(built_research(), "accelerator-research")` (hooks),
`assert_claimed_copy_of(work_binary(), "accelerator-work")` (evals). With the
override set to a stub (research modules and evals): the lookup returns the
stub and `claim_task_built` is not called.

### Success Criteria

#### Automated Verification

- [x] `mise run test:integration:research`
- [x] `mise run test:integration:research-exhaustive`
- [x] `mise run test:integration:hooks`
- [x] `mise run test:integration:evals`
- [x] `mise run test:unit:tasks --filter cargo_output_readers`
- [x] `mise run build-system:check`

#### Manual Verification

- [x] Forced reproduction for research (Phase 6): every failing test reports
      "not built: <absolute cargo output path>", and `--durations=0` shows the
      first test's setup takes at least 5 seconds.

---

## Phase 5: The eval-fixtures toolchain

### Overview

`Toolchain` gains a construction from a resolver; the eval-fixtures suite uses it;
the ask-and-report unit test stops rooting a toolchain at the repository.

### Changes Required

**File**: `tasks/eval/toolchain.py`

```python
@classmethod
def resolved(
    cls, plugin_root: Path, resolve: Callable[[str], Path]
) -> Toolchain:
    return cls(
        plugin_root=plugin_root,
        bootstrap=plugin_root / "bin" / LAUNCHER.name,
        launcher=resolve(LAUNCHER.name),
        corpus=resolve(_subbinary("accelerator-corpus")),
        research=resolve(_subbinary("accelerator-research")),
        vcs=resolve(_subbinary("accelerator-vcs")),
        migrate=resolve(_subbinary("accelerator-migrate")),
    )
```

`debug(root)` becomes `cls.resolved(root, lambda name:
cargo_output_path(name, root / "cli/target"))`, keeping its behaviour for
the evals; the output-path layout lives only in `dev_binary_claims`.

**File**: `tests/integration/eval-fixtures/test_reference_corpus.py`

`reference_toolchain()` returns `Toolchain.resolved(REPO_ROOT,
claim_task_built)`; a module fixture `toolchain` replaces `TOOLCHAIN` in the
tests at :57, :83, :107, :116, :184 and :297.

**File**: `tests/unit/tasks/test_ask_and_report_runs.py`

Drop module `TOOLCHAIN`; the one test builds `Toolchain.debug(tmp_path)`.

**File**: `tests/unit/tasks/test_cargo_output_readers.py` — remove the two
remaining findings; `UNMIGRATED_READERS` is now empty.

### Tests (written first)

- `tests/unit/tasks/test_eval_toolchain.py`: `Toolchain.resolved(root,
  resolve)` with a recording fake takes every binary from it, in dev-build
  names only, and keeps `bootstrap` at `root/bin/accelerator`;
  `Toolchain.debug(root)` still places every binary under
  `root/cli/target/debug`.
- `test_reference_corpus.py`: `reference_toolchain()`'s `launcher`, `corpus`
  and `research` each pass `assert_claimed_copy_of`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "eval_toolchain or ask_and_report_runs or cargo_output_readers"`
- [x] `mise run test:integration:eval-fixtures`
- [x] `mise run build-system:check`

#### Manual Verification

- [x] None beyond the above.

---

## Phase 6: Close the guard, document, and prove the fix

### Overview

The guard asserts no findings; README states the mechanism; the forced
reproduction, stress run and three bare `mise run`s are recorded.

### Changes Required

- `tests/unit/tasks/test_cargo_output_readers.py`: delete
  `UNMIGRATED_READERS`; the real-tree assertion is
  `cargo_output_readers_in(REPO_ROOT) == []`.
- `tasks/README.md` "Debug builds for the test lanes": the claim core lives
  in `tasks/shared/dev_binary_claims.py`; tasks claim with `claim_or_exit`
  (the overlay does so); suites use `claim_task_built` or
  `overridden_or_task_built`; the guard in `tests/unit/tasks/test_cargo_output_readers.py` enforces it for
  dev-build binaries.
- Record in the work item's implementation notes: the stress counts, the
  smoke runs and any reruns.
- Record in PP-1024's Requirements whether its "lexer-differential control"
  and "entrypoint cold cache" flakes were this failure, per the work item's
  evidence rule.

### Success Criteria

#### Automated Verification

- [x] `mise run check`
- [x] `mise run` exits 0.

#### Manual Verification

- [x] Forced reproduction (research): `mise run build:cli:dev`; move
      `cli/target/debug/accelerator-research` aside; `uv run pytest
      tests/integration/research --durations=0`; every failure reads "not
      built: <absolute path>", the first setup is at least 5 s, no "No such
      file or directory"; move it back.
- [x] Forced reproduction (conformance), once with `accelerator-corpus` and
      once with `accelerator` aside: `uv run invoke
      test.integration.conformance` prints one "not built: " message, exits
      non-zero, no traceback, no test runs.
- [x] Stress (evidence only): loop `mise run build:cli:dev` in one shell,
      alternate the research and conformance runs in another up to 320
      times; record runs and "No such file or directory" counts.
- [x] Three bare `mise run`s on a busy machine with no "No such file or
      directory" for a `cli/target/debug/` binary (up to six runs; record
      lanes that caused reruns).

---

## Testing Strategy

### Unit Tests

- Claim core: retry through the gap, timeout message, refusal, memoisation
  (one copy per key), lazy store creation, isolation between target
  directories, `Exit` translation, process-lifetime directory (subprocess).
- Guard: every form at every root, references to `cargo_output_path`,
  exempt paths, other roots and non-findings, the dev-build scope rule and
  its extension, the scan floor, the real tree.
- Overrides used as given without claiming.

### Integration Tests

- Each reader's lookup returns a claimed, executable, byte-identical copy,
  in the lane that already depends on `build:cli:dev`.

### Manual Testing Steps

See Phase 6.

## Performance Considerations

Each binary is copied (tens of MB) at most once per process: the overlay's
claims are memoised per task process and `claim_task_built`'s per pytest
process, so repeated lookups in the hooks, research, evals and eval-fixtures
modules reuse the first copy.

## Migration Notes

None. Overrides keep their meaning; `Toolchain.debug` keeps its behaviour.

## References

- Work item: `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`
- Research: `meta/research/codebase/2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output.md`
- Existing claim: `tests/support/artefacts.py:45-78`
- Simulated-gap test: `tests/integration/entrypoint/test_built_artefacts.py:32-52`
- Guard precedents: `tests/unit/tasks/task_source_scan.py`,
  `tests/unit/tasks/rust_cache_rules.py:509-522`, `tasks/lint/claude_coupling.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Keep the copy-and-retry claim core under `tasks/shared/`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a second copy of the retry loop on the task side, beside
  the pytest one in `tests/support/artefacts.py`
- **Why**: `tasks/` never imports `tests/`, and one loop keeps one timeout
  and one "not built: " message for both sides.
- **Cost**: the pytest helpers depend on a build-system module for their core.
- **Enforced at**:
  - `tasks/shared/dev_binary_claims.py` — `def copy_through_uplift_gap(`
  - `tests/support/artefacts.py` — `return _ARTEFACTS.claim_built(built, timeout=timeout)`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestCopyThroughUpliftGap::test_a_source_absent_for_a_moment_is_still_copied`
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestCopyThroughUpliftGap::test_a_source_never_built_is_reported_once_the_timeout_passes`

### D2: Claim each binary once per process, per target directory, lazily

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - copy on every lookup
  - one flat directory of claims named by binary
- **Why**: a re-copy would rewrite a file another module may be running;
  separate subdirectories keep two target directories with one basename
  apart; a lazy store means importing `tasks` creates no directory.
- **Cost**: a binary rebuilt mid-process is not seen until the next process.
- **Enforced at**: `tasks/shared/dev_binary_claims.py` — `if built not in self._claimed:`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestClaimedBinaries::test_a_binary_is_copied_once_however_often_it_is_claimed`
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestClaimedBinaries::test_target_directories_sharing_a_basename_never_share_a_claim`
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestClaimedBinaries::test_the_store_is_created_on_the_first_claim`

### D3: An override is used as its raw string, never claimed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: resolve the override to an absolute path, or claim a copy
  of it too
- **Why**: an override names a binary the caller controls; a relative or
  empty value must reach the child exactly as set.
- **Cost**: an override pointing into `cli/target/debug/` keeps the race.
- **Enforced at**: `tasks/shared/dev_binary_claims.py` — `def overridden_or_claimed(`
- **Pinned by**: `tests/unit/tasks/shared/test_dev_binary_claims.py::TestOverriddenOrClaimed::test_a_set_override_is_used_exactly_as_given`

### D4: A refused task-side claim exits with code 1 and its message alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let `NotBuiltError` propagate as a traceback
- **Why**: invoke prints an `Exit`'s message without a traceback, so the
  lane reports one "not built: <path>" line.
- **Cost**: none beyond the translation.
- **Enforced at**: `tasks/shared/dev_binary_claims.py` — `raise Exit(str(refused), code=1) from refused`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestClaimOrExit::test_a_binary_never_built_exits_naming_cargos_output_path`
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestTheTaskSideClaim::test_a_task_claiming_an_unbuilt_binary_exits_without_a_traceback`

### D5: `claim_task_built` keeps its own claim store

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep claiming into the shared artefacts directory under a
  `task-built-` name prefix
- **Why**: its own store and memo replace the prefix that kept a task-built
  launcher apart from `build_launcher()`'s claim of the same name.
- **Cost**: one more temporary directory per pytest process.
- **Enforced at**: `tests/support/artefacts.py` — `_TASK_BUILT = ClaimedBinaries("accelerator-task-built-")`
- **Pinned by**: `tests/unit/tasks/test_artefacts.py::test_a_claim_of_a_task_built_binary_never_built_fails_naming_it`

### D6: Drop `claim_artefact`'s `claimed_name` parameter

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep it, as the plan's signature did
- **Why**: `claim_task_built` was its only user, and it now claims through
  its own store, so the parameter would be dead.
- **Cost**: a caller wanting two claims of one built path under different
  names must add it back.
- **Enforced at**: `tests/support/artefacts.py` — `built: Path, *, timeout: float = CLAIM_TIMEOUT_SECONDS`
- **Pinned by**: `tests/integration/entrypoint/test_built_artefacts.py::test_claiming_retries_while_the_uplift_path_is_absent`

### D7: The real clock is a module-level default

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `clock: Clock | None = None`, resolved in the body
- **Why**: ruff's B008 forbids a call in an argument default; a module-level
  `Clock()` keeps the seam's type non-optional.
- **Cost**: none.
- **Enforced at**: `tasks/shared/dev_binary_claims.py` — `clock: Clock = _REAL_TIME,`
- **Pinned by**: `tests/unit/tasks/shared/test_dev_binary_claims.py::TestCopyThroughUpliftGap::test_a_source_never_built_is_reported_once_the_timeout_passes`

### D8: The guard fails closed below 200 scanned Python sources

- **Decided in**: plan
- **Status**: active
- **Alternatives**: trust the walk, so an emptied scan reads as a clean tree
- **Why**: a broken scope discovery would otherwise pass the real-tree
  assertion silently.
- **Cost**: a large deletion under `tests/` must lower the floor.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `if len(sources) < _MINIMUM_SCANNED:`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_a_scan_that_finds_too_few_sources_fails_rather_than_passing`

### D9: The claim helpers and the guard's fixtures are exempt from the guard

- **Decided in**: plan
- **Status**: active
- **Alternatives**: an inline suppression marker on each exempt line
- **Why**: the helpers are where cargo's output path is meant to be named,
  and the fixtures exist to name it.
- **Cost**: anything added to those two modules goes unchecked.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `if path in _CLAIM_HELPERS or path.startswith(_GUARD_FIXTURES):`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_the_claim_helpers_and_guard_fixtures_are_exempt`

### D10: Only a constructed path is a reader, reported once at its outermost expression

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - also report each use of a name bound to a binary's path
  - report every sub-expression that names the path
- **Why**: a name bound to the path is reported where it is bound, so
  reporting its uses would multiply one reader into many (the hooks module
  would report six lines rather than the two the plan pins); the
  outermost expression keeps one finding per written path.
- **Cost**: the uses of a bound name are not listed; a reviewer migrating a
  reader finds them from its binding.
- **Enforced at**:
  - `tests/unit/tasks/cargo_output_readers.py` — `or self._may_be_a_dev_build_binary(_constructed_path(node, aliases))`
  - `tests/unit/tasks/cargo_output_readers.py` — `case ast.expr() if self._is_reader(node, aliases):`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`
  - `tests/unit/tasks/test_cargo_output_readers.py::test_the_tree_holds_no_reader_of_cargos_output_path`

### D11: Aliases follow Python's scoping

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one flat set of aliases per module
- **Why**: a parameter or a sibling function's local that reuses an alias's
  name is not the repository, and a class body's names are not visible to
  its methods; a flat set would report them.
- **Cost**: the guard carries a small scope model.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `def _without_parameters(`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_output_readers.py::test_paths_rooted_elsewhere_or_rebound_away_are_not_readers`
  - `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D12: Roots are recognised as attributes too, and `Toolchain.debug` by keyword

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: bare names and a positional argument only, as the plan's
  rules list
- **Why**: `paths.REPO_ROOT`, `paths.repo_root()` and
  `Toolchain.debug(root=REPO_ROOT)` name the same path and would otherwise
  be a way round the guard.
- **Cost**: an unrelated attribute named like a root is treated as one.
- **Enforced at**:
  - `tests/unit/tasks/cargo_output_readers.py` — `case ast.Name(id=name) | ast.Attribute(attr=name) if (`
  - `tests/unit/tasks/cargo_output_readers.py` — `for argument in (*arguments, *(k.value for k in keywords))`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D13: A reference to `cargo_output_path` is a reader; its import is not

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: also report the `import` line
- **Why**: an imported name that is never used is ruff's to report; any use
  is a `Name` or an attribute, which the guard reports.
- **Cost**: none.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `return name == _OUTPUT_PATH_MAPPING`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D14: The test-lane overlay claims its binaries through the task-side claim

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep handing the suites cargo's output path
- **Why**: a suite run from the overlay's path fails with "No such file or
  directory" whenever a concurrent build uplifts it; a refused claim exits
  with one "not built: " line before the suite starts.
- **Cost**: each task process copies the launcher (and the corpus binary when
  asked) once.
- **Enforced at**: `tasks/test/helpers.py` — `claim: Callable[[str], Path] = claim_or_exit,`
- **Pinned by**:
  - `tests/integration/conformance/test_claimed_binaries.py::test_the_overlay_hands_over_claimed_copies_of_the_dev_build`
  - `tests/unit/tasks/test_accelerator_env.py::test_the_overlay_hands_over_overridden_binaries_without_claiming`

### D15: The unit lane stubs the overlay's binaries for every test

- **Decided in**: plan
- **Status**: active
- **Alternatives**: stub them only in the tests that reach the overlay
- **Why**: `test:unit:tasks` has no `build:cli:dev` edge, so a unit test that
  reached the claim would read the live `cli/target/`; a lane-wide stub keeps
  every present and future caller off it.
- **Cost**: a unit test that exercises the claim must delete the variables
  itself.
- **Enforced at**: `tests/unit/tasks/conftest.py` — `def overlay_binaries_stubbed(`
- **Pinned by**: `tests/unit/tasks/test_accelerator_env.py::test_the_overlay_hands_over_overridden_binaries_without_claiming`

### D16: The conformance launcher keeps the override's raw string

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `overridden_or_task_built`, which returns a `Path`
- **Why**: the launcher is handed to `subprocess.run` as a string, and a
  `Path` would turn an empty override into `.`; the claim is looked up on the
  `artefacts` module so a test can replace it.
- **Cost**: the module names `overridden_or_claimed` and `claim_task_built`
  separately rather than through the one helper the other suites use.
- **Enforced at**: `tests/integration/conformance/test_conformance.py` — `claim=artefacts.claim_task_built,`
- **Pinned by**:
  - `tests/integration/conformance/test_conformance.py::test_without_an_override_the_launcher_is_a_claimed_copy`
  - `tests/integration/conformance/test_conformance.py::test_an_overridden_launcher_is_used_without_claiming`

### D17: The research and evals suites claim their binary unless overridden

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep reading cargo's output path as the module constant's
  default, guarded by an existence assertion
- **Why**: a binary run in place fails with "No such file or directory"
  whenever a concurrent build uplifts it; a claim waits through the gap, and
  a binary never built fails with "not built: <path>", so the existence
  assertions go.
- **Cost**: each pytest process copies the research guard or the work binary
  once.
- **Enforced at**:
  - `tests/support/artefacts.py` — `"accelerator-research", override="ACCELERATOR_RESEARCH_BIN"`
  - `tests/integration/evals/test_work_skill_eval_contract.py` — `"accelerator-work", override="ACCELERATOR_WORK_BIN"`
- **Pinned by**:
  - `tests/integration/research/test_profile_invocations.py::test_without_an_override_the_guard_is_a_claimed_copy`
  - `tests/integration/research/test_profile_invocations.py::test_an_overridden_guard_is_used_without_claiming`
  - `tests/integration/evals/test_work_skill_eval_contract.py::test_without_an_override_the_work_binary_is_a_claimed_copy`
  - `tests/integration/evals/test_work_skill_eval_contract.py::test_an_overridden_work_binary_is_used_without_claiming`

### D18: The hooks suite always claims, with no override

- **Decided in**: plan
- **Status**: active
- **Alternatives**: honour `ACCELERATOR_BIN` and `ACCELERATOR_RESEARCH_BIN`
  as the research and evals suites do
- **Why**: the suite never had an override, and its launcher must be a
  dev build the bootstrap admits from a temporary plugin root's
  `cli/target/`; adding one would widen what it tests.
- **Cost**: the suite cannot be pointed at another build.
- **Enforced at**:
  - `tests/integration/hooks/test_research_guard_registration.py` — `return claim_task_built("accelerator")`
  - `tests/integration/hooks/test_research_guard_registration.py` — `return claim_task_built("accelerator-research")`
- **Pinned by**:
  - `tests/integration/hooks/test_research_guard_registration.py::test_the_launcher_is_a_claimed_copy`
  - `tests/integration/hooks/test_research_guard_registration.py::test_the_research_guard_is_a_claimed_copy`

### D19: A toolchain is built from a resolver; `debug` resolves to cargo's output path

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a second constructor that repeats each binary's field
  with claimed paths, or a toolchain that claims for itself
- **Why**: one construction keeps the binary-to-field mapping in one place,
  and the caller chooses whether a binary is claimed; the output-path layout
  lives only in `dev_binary_claims`.
- **Cost**: the evals still run `Toolchain.debug`, so an operator-run eval
  keeps the race.
- **Enforced at**:
  - `tasks/eval/toolchain.py` — `def resolved(`
  - `tasks/eval/toolchain.py` — `root, lambda binary: cargo_output_path(binary, root / "cli/target")`
- **Pinned by**:
  - `tests/unit/tasks/test_eval_toolchain.py::test_a_resolved_toolchain_takes_every_binary_from_its_resolver`
  - `tests/unit/tasks/test_eval_toolchain.py::test_the_toolchain_is_the_workspace_s_debug_builds`

### D20: The eval-fixtures suite always claims its toolchain, with no override

- **Decided in**: plan
- **Status**: active
- **Alternatives**: honour the `ACCELERATOR_*_BIN` overrides as the research
  and evals suites do
- **Why**: the suite never had an override, and it pre-flights the working
  tree's own dev build; adding one would widen what it tests.
- **Cost**: the suite cannot be pointed at another build, and each pytest
  process copies five binaries once.
- **Enforced at**: `tests/integration/eval-fixtures/test_reference_corpus.py` — `return Toolchain.resolved(REPO_ROOT, claim_task_built)`
- **Pinned by**: `tests/integration/eval-fixtures/test_reference_corpus.py::test_the_reference_toolchain_runs_claimed_copies_of_the_dev_build`

### D21: The ask-and-report unit test roots its toolchain at a temporary directory

- **Decided in**: plan
- **Status**: active
- **Alternatives**: claim the toolchain, as the eval-fixtures suite does
- **Why**: its one user runs only `git`, so no binary is read, and the unit
  lane has no `build:cli:dev` edge to claim from.
- **Cost**: a future test there that runs a toolchain binary must claim it.
- **Enforced at**: `tests/unit/tasks/test_ask_and_report_runs.py` — `on_disk, REPO_ROOT, Toolchain.debug(tmp_path)`
- **Pinned by**: `tests/unit/tasks/test_ask_and_report_runs.py::test_only_errored_sessions_are_planned_again_and_none_moves_yet`

### D22: The guard holds the tree to no readers at all

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep a list of tolerated readers, empty for now
- **Why**: with every reader migrated, an allowlist would only be a way to
  add a reader back without a reviewed change to the guard's own test.
- **Cost**: a reader that must read cargo's output path in place has to
  become a claim helper and join the exempt paths.
- **Enforced at**: `tests/unit/tasks/test_cargo_output_readers.py` — `assert cargo_output_readers_in(REPO_ROOT) == []`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_the_tree_holds_no_reader_of_cargos_output_path`

### D23: The guard fails closed on a binary name known only at run time

- **Decided in**: review
- **Status**: active
- **Alternatives**: report only a literal dev-build name, as D10's rules did
- **Why**: the readers this tree actually had built the name at run time
  (`CLI_TARGET_DIR / "debug" / LAUNCHER.name`, a loop over binary names), so
  a literal-only guard would stay green while one came back.
- **Cost**: a rooted path into `cli/target/debug/` naming a non-dev binary
  through a variable is reported too, and must be written as a literal or
  claimed.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `and (binary in self._dev_build_names or _RUNTIME_VALUE in binary)`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D24: A run-time segment before `target/debug` keeps a path out of scope

- **Decided in**: review
- **Status**: active
- **Alternatives**: report any path whose last directories are
  `target/debug`, whatever precedes them
- **Why**: `REPO_ROOT / workspace / "cli/target/debug/…"` names some other
  checkout's output, not this one's.
- **Cost**: a path that reaches this checkout's output through a run-time
  segment is not reported.
- **Enforced at**: `tests/unit/tasks/cargo_output_readers.py` — `and not any(_RUNTIME_VALUE in segment for segment in directory)`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_paths_rooted_elsewhere_or_rebound_away_are_not_readers`

### D25: Roots are recognised by structure from `__file__`, and pathlib forms unwrapped

- **Decided in**: review
- **Status**: active
- **Alternatives**: extend the list of root names
- **Why**: `Path(__file__).resolve().parents[n]` is how most suites find the
  repository, and its alias names vary; resolving it against the scanned
  module's own path needs no list. `Path(...)`, `.joinpath(...)`, `str(...)`
  and concatenation spell the same paths.
- **Cost**: a root reached any other way (`os.path.dirname(__file__)`) is
  still missed.
- **Enforced at**:
  - `tests/unit/tasks/cargo_output_readers.py` — `module.body, _aliases_in(module.body, {_THIS_MODULE: path})`
  - `tests/unit/tasks/cargo_output_readers.py` — `def _converted_or_ascended_path(`
- **Pinned by**: `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D26: A rebinding drops an alias only for what follows it in the same block

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - never drop an alias (the old rule)
  - let the last binding in the scope decide for every use
- **Why**: `root = tmp_path` must stop `root` counting as the repository,
  but a root bound on one branch of an `if`, or later in a loop, must still
  count where it may reach; failing closed there costs only a rare false
  report.
- **Cost**: a name rooted on one branch is treated as rooted after the
  branch even where the other branch rebinds it.
- **Enforced at**:
  - `tests/unit/tasks/cargo_output_readers.py` — `aliases = _rebound_by(statement, aliases)`
  - `tests/unit/tasks/cargo_output_readers.py` — `aliases = _aliases_in([statement], aliases)`
- **Pinned by**:
  - `tests/unit/tasks/test_cargo_output_readers.py::test_paths_rooted_elsewhere_or_rebound_away_are_not_readers`
  - `tests/unit/tasks/test_cargo_output_readers.py::test_every_form_of_cargos_output_path_is_reported_once_at_its_line`

### D27: A claim records its source and digest, and a claimed copy is checked against them

- **Decided in**: review
- **Status**: active
- **Alternatives**: compare the claim with a fresh copy of cargo's current
  output
- **Why**: a claim is cached for the process, so cargo may relink its output
  with other bytes before the check runs; comparing with the record taken at
  copy time cannot fail that way, and still catches a claim of the wrong
  binary or one changed since.
- **Cost**: each claim hashes the copy once, and a copy made in another
  process cannot be checked.
- **Enforced at**: `tasks/shared/dev_binary_claims.py` — `_PROVENANCE[claimed] = Provenance(built, digest_of(claimed))`
- **Pinned by**:
  - `tests/unit/tasks/test_claimed_copies.py::test_a_claim_still_holds_after_cargo_relinks_its_output`
  - `tests/unit/tasks/shared/test_dev_binary_claims.py::TestCopyThroughUpliftGap::test_a_copy_records_where_it_came_from_and_what_it_held`

### D28: `claim_artefact` claims through a `ClaimedBinaries` store

- **Decided in**: review
- **Status**: active
- **Alternatives**: one shared flat directory, overwritten on each claim
- **Why**: a flat directory let a later claim of the same name replace a
  binary another module was running.
- **Cost**: none beyond one directory per claim.
- **Enforced at**: `tests/support/artefacts.py` — `_ARTEFACTS = ClaimedBinaries("accelerator-artefacts-")`
- **Pinned by**: `tests/unit/tasks/test_artefacts.py::test_artefacts_sharing_a_name_are_claimed_without_overwriting_each_other`

### D29: The overlay takes its claim as a parameter

- **Decided in**: review
- **Status**: active
- **Alternatives**: a target-directory parameter, or patching the module
- **Why**: a unit test can then run the real task-side claim against a
  temporary target directory, so the claiming branch and its exit are tested
  while the lane-wide stub stays.
- **Cost**: one parameter only tests pass.
- **Enforced at**: `tasks/test/helpers.py` — `claim: Callable[[str], Path] = claim_or_exit,`
- **Pinned by**:
  - `tests/unit/tasks/test_accelerator_env.py::test_the_corpus_binary_is_claimed_only_when_asked_for`
  - `tests/unit/tasks/test_accelerator_env.py::test_a_launcher_never_built_exits_naming_cargos_output_path`

### D30: The research suites share one `research_guard()`

- **Decided in**: review
- **Status**: active
- **Alternatives**: give each dev-build binary its override variable on the
  binary model and move every named lookup into `tests/support/`
- **Why**: the two research modules held identical lookups and identical
  override tests; one shared lookup is tested once. The wider move would
  touch `Toolchain.session_env` and every suite for no behaviour change.
- **Cost**: the binary-to-override mapping is still written in each suite.
- **Enforced at**: `tests/support/artefacts.py` — `def research_guard() -> Path:`
- **Pinned by**: `tests/integration/research/test_profile_invocations.py::test_without_an_override_the_guard_is_a_claimed_copy`
