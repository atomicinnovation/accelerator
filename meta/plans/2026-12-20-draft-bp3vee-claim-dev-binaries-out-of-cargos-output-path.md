---
type: "plan"
id: "2026-12-20-draft-bp3vee-claim-dev-binaries-out-of-cargos-output-path"
title: "Claim Dev Binaries Out of Cargo's Output Path Implementation Plan"
date: "2026-12-20T20:14:26+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-bp3vee"
parent: "work-item:draft-bp3vee"
derived_from: ["codebase-research:2026-12-20-draft-bp3vee-claiming-dev-binaries-from-cargo-output"]
tags: ["build-system", "ci", "flakes"]
revision: "b37a561e86ef6271885ae09e199e882b9769acf0"
repository: "accelerator"
last_updated: "2026-12-20T20:14:26+00:00"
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
  the dev-build refusal and the task-side claim `claim_for_task`.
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

## What We're NOT Doing

- Not claiming `accelerator-visualiser` (`tasks/test/e2e.py:28`,
  `tasks/dev.py:33`): not a dev-build binary.
- Not changing the evals themselves (`tasks/eval/ask_and_report/orchestration.py:150`,
  `tasks/eval/citing_once/runs.py:226`): operator-run, outside the scan.
- Not removing the pytest-driven `cargo build` calls in entrypoint and
  skill-invocation.
- Not adding an override to the hooks test or the eval-fixtures toolchain.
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
delegate to it, and add `claim_for_task`.

### Changes Required

#### 1. Claim core

**File**: `tasks/shared/dev_binary_claims.py` (new)

```python
CLAIM_TIMEOUT_SECONDS = 5.0
_RETRY_INTERVAL_SECONDS = 0.05


class NotBuiltError(Exception):
    def __init__(self, built: Path) -> None:
        super().__init__(f"not built: {built}")


class NotInDevBuildError(Exception):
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


_TASK_CLAIMS = ClaimedBinaries("accelerator-task-claims-")


def claim_for_task(
    binary: str,
    *,
    target_dir: Path = CLI_TARGET_DIR,
    timeout: float = CLAIM_TIMEOUT_SECONDS,
) -> Path:
    try:
        return _TASK_CLAIMS.claim(
            binary, target_dir=target_dir, timeout=timeout
        )
    except (NotBuiltError, NotInDevBuildError) as refused:
        raise Exit(str(refused), code=1) from refused
```

`ClaimedBinaries` creates its `TemporaryDirectory` lazily on the first claim
(importing `tasks` must not create a directory), keeps it for the life of
the process (removed by its finalizer at interpreter exit), refuses names
outside the dev build, and memoises each claim by `(target_dir, binary)` so
repeated `accelerator_env()` calls in one task process return the same path.

#### 2. Pytest-side helpers delegate

**File**: `tests/support/artefacts.py`

- Drop the local `CLAIM_TIMEOUT_SECONDS`; import `CLI_TARGET_DIR` from
  `tasks.shared.paths` instead of re-deriving `REPO_ROOT`/`CLI_TARGET_DIR`
  (keep the names importable, `test_built_artefacts.py` imports
  `CLI_TARGET_DIR`).
- `claim_artefact` calls `copy_through_uplift_gap` and turns `NotBuiltError`
  into `pytest.fail(str(error))`.
- `claim_task_built` calls `require_dev_build` (translating to `pytest.fail`)
  and claims `cargo_output_path(binary)` as `task-built-<binary>`.
- `_cargo_build` claims `cargo_output_path(binary)`.
- New `dev_binary(binary: str, *, override: str) -> Path`: returns
  `Path(os.environ[override])` when the variable is set, otherwise
  `claim_task_built(binary)`.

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
- `claim_for_task("accelerator-research", target_dir=empty, timeout=0.1)`
  raises `Exit` with `code == 1` and message
  `f"not built: {empty / 'debug' / 'accelerator-research'}"` (absolute).
- `claim_for_task("accelerator-visualiser", ...)` raises `Exit` naming
  `_DEV_BUILT`.
- Two `claim_for_task` calls for the same binary and target dir return the
  same path; the copy is executable and byte-equal to the source.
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
`claim_artefact` of an absent path with `CLAIM_TIMEOUT_SECONDS` patched to a
short value fails with `pytest.fail.Exception` matching `not built: `.

### Success Criteria

#### Automated Verification

- [ ] New tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter dev_binary_claims`
- [ ] `mise run test:unit:tasks --filter artefacts`
- [ ] `mise run test:integration:entrypoint --filter uplift`
- [ ] `mise run build-system:check`

#### Manual Verification

- [ ] `rg -n "CLAIM_TIMEOUT_SECONDS =" tasks tests` shows one definition.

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

- **Repository roots** and their base paths: `REPO_ROOT` and `repo_root()`
  (`""`), `CLI_DIR` (`"cli"`), `CLI_TARGET_DIR` (`"cli/target"`). A local
  alias is a simple `name = <root or rooted path>` assignment in the same
  function or module, and carries the segments of its value.
- **Path forms**: a left-associated `/` chain whose leftmost operand is a
  root and whose other operands are string constants; `os.path.join(root,
  *constants)`; an f-string beginning with a formatted root followed by
  constant text. Segments are joined and split on `/`.
- **Finding**: the resolved relative path ends in
  `target/debug/<name>` with `name` in `dev_build_names`. Only the full
  expression is reported, at its starting line (`node.lineno`).
- **Toolchain**: a call `Toolchain.debug(<root or alias>)` is a finding at
  the call's line.
- **Exempt paths**: `tests/support/artefacts.py` and anything under
  `tests/unit/tasks/fixtures/` report nothing.
- `cargo_output_readers_in` walks `walk_files(repo, "tests")` and
  `walk_files(repo, "tasks/test")`, reads `.py` files only, and raises if
  fewer than 200 files were scanned (scope discovery broken).

**Files**: `tests/unit/tasks/fixtures/cargo-output-readers/*.source` (new;
neutral suffix, so ruff and pytest ignore them): one file per form
(`string_literal`, `slash_joined`, `segment_joined`, `os_path_join`,
`f_string`, `local_alias`, `toolchain_debug`), each with one expression per
repository root name on known lines; `other_roots.source` (`tmp_path`, a
parameter `root`, a `/workspace/` literal); `non_dev_build.source`
(`CLI_TARGET_DIR / "debug/accelerator-visualiser"`).

### Tests (written first)

**File**: `tests/unit/tasks/test_cargo_output_readers.py` (new)

- Each form fixture, under a nominal path such as
  `tests/integration/example/test_x.py`, reports exactly its expected lines.
- Each form fixture reports nothing under nominal path
  `tests/support/artefacts.py` or `tests/unit/tasks/fixtures/x.py`.
- `other_roots.source` reports nothing.
- `non_dev_build.source` reports nothing by default, and reports its line
  when `dev_build_names=DEV_BUILD_NAMES | {"accelerator-visualiser"}`.
- Real tree: `set(cargo_output_readers_in(REPO_ROOT)) == UNMIGRATED_READERS`,
  where `UNMIGRATED_READERS` is the ten findings listed under Current State.
  A second assertion: `tasks/test/e2e.py` is absent from the findings.
- Fail closed: a repo with too few files raises.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter cargo_output_readers`
- [ ] `mise run build-system:check` (fixtures not linted; no `.py` files
      added under fixtures)

#### Manual Verification

- [ ] Temporarily remove one entry from `UNMIGRATED_READERS`: the real-tree
      test fails naming it. Restore.

---

## Phase 3: The overlay and the conformance lane

### Overview

`accelerator_env()` claims through `claim_for_task`; the conformance test's
`_launcher()` claims when no override is set.

### Changes Required

**File**: `tasks/test/helpers.py`

```python
def _overridden_or_claimed(variable: str, binary: str) -> str:
    if variable in os.environ:
        return os.environ[variable]
    return str(claim_for_task(binary))
```

`ACCELERATOR_BIN` uses `_overridden_or_claimed("ACCELERATOR_BIN",
"accelerator")`; with `corpus_bin`, `ACCELERATOR_CORPUS_BIN` uses
`"accelerator-corpus"`. Update the docstring: the binaries are claimed copies
of what `build:cli:dev` built.

**File**: `tests/integration/conformance/test_conformance.py`

`_launcher()` returns `str(dev_binary("accelerator", override="ACCELERATOR_BIN"))`.

**Files**: `tests/unit/tasks/test_cargo_and_node_lanes.py`,
`tests/unit/tasks/test_design_automation_runtime_trees.py` — a module
autouse fixture sets `ACCELERATOR_BIN` to a stub path, so the unit lane never
claims; existing assertions keep their meaning.

**File**: `tests/unit/tasks/test_cargo_output_readers.py` — remove
`tasks/test/helpers.py:35`, `:44` and `test_conformance.py:76` from
`UNMIGRATED_READERS`.

### Tests (written first)

- `tests/unit/tasks/test_test_helpers.py` (new): with `ACCELERATOR_BIN` and
  `ACCELERATOR_CORPUS_BIN` set to stubs, `accelerator_env(corpus_bin=True)`
  returns them as given and `claim_for_task` (spied with `mocker`) is not
  called.
- `tests/integration/conformance/test_claimed_binaries.py` (new; runs in the
  conformance lane, which has the `build:cli:dev` edge): with both variables
  deleted via `monkeypatch`, `accelerator_env(corpus_bin=True)` returns
  `ACCELERATOR_BIN` and `ACCELERATOR_CORPUS_BIN` that each pass
  `assert_claimed_copy_of`. With `ACCELERATOR_BIN` deleted, `_launcher()`
  (imported from the conformance module) passes `assert_claimed_copy_of`;
  with it set to a stub, `_launcher()` returns the stub and
  `claim_task_built` is not called.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks`
- [ ] `mise run test:integration:conformance`
- [ ] `mise run test:integration:design-automation`
- [ ] `mise run test:integration:visualiser`
- [ ] `mise run build-system:check`

#### Manual Verification

- [ ] Forced reproduction for conformance (Phase 6, steps for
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
    return dev_binary(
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

`work_binary()` returns `dev_binary("accelerator-work",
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

- [ ] `mise run test:integration:research`
- [ ] `mise run test:integration:research-exhaustive`
- [ ] `mise run test:integration:hooks`
- [ ] `mise run test:integration:evals`
- [ ] `mise run test:unit:tasks --filter cargo_output_readers`
- [ ] `mise run build-system:check`

#### Manual Verification

- [ ] Forced reproduction for research (Phase 6): every failing test reports
      "not built: <absolute cargo output path>", and `--durations=0` shows the
      first test's setup takes at least 5 seconds.

---

## Phase 5: The eval-fixtures toolchain

### Overview

`Toolchain` gains a claimed construction; the eval-fixtures suite uses it;
the ask-and-report unit test stops rooting a toolchain at the repository.

### Changes Required

**File**: `tasks/eval/toolchain.py`

```python
@classmethod
def claimed(
    cls, plugin_root: Path, claim: Callable[[str], Path]
) -> Toolchain:
    return cls(
        plugin_root=plugin_root,
        bootstrap=plugin_root / "bin" / LAUNCHER.name,
        launcher=claim(LAUNCHER.name),
        corpus=claim(_subbinary("accelerator-corpus")),
        research=claim(_subbinary("accelerator-research")),
        vcs=claim(_subbinary("accelerator-vcs")),
        migrate=claim(_subbinary("accelerator-migrate")),
    )
```

`debug(root)` becomes `cls.claimed(root, lambda name: root /
"cli/target/debug" / name)`, keeping its behaviour for the evals.

**File**: `tests/integration/eval-fixtures/test_reference_corpus.py`

`reference_toolchain()` returns `Toolchain.claimed(REPO_ROOT,
claim_task_built)`; a module fixture `toolchain` replaces `TOOLCHAIN` in the
tests at :57, :83, :107, :116, :184 and :297.

**File**: `tests/unit/tasks/test_ask_and_report_runs.py`

Drop module `TOOLCHAIN`; the one test builds `Toolchain.debug(tmp_path)`.

**File**: `tests/unit/tasks/test_cargo_output_readers.py` — remove the two
remaining findings; `UNMIGRATED_READERS` is now empty.

### Tests (written first)

- `tests/unit/tasks/test_eval_toolchain.py`: `Toolchain.claimed(root,
  claim)` with a recording fake claim takes every binary from the claim, in
  dev-build names only, and keeps `bootstrap` at `root/bin/accelerator`.
- `test_reference_corpus.py`: `reference_toolchain()`'s `launcher`, `corpus`
  and `research` each pass `assert_claimed_copy_of`.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "eval_toolchain or ask_and_report_runs or cargo_output_readers"`
- [ ] `mise run test:integration:eval-fixtures`
- [ ] `mise run build-system:check`

#### Manual Verification

- [ ] None beyond the above.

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
  in `tasks/shared/dev_binary_claims.py`; tasks claim with `claim_for_task`
  (the overlay does so); suites use `claim_task_built` or `dev_binary`; the
  guard in `tests/unit/tasks/test_cargo_output_readers.py` enforces it for
  dev-build binaries.
- Record in the work item's implementation notes: the stress counts, the
  smoke runs and any reruns.
- Record in PP-1024's Requirements whether its "lexer-differential control"
  and "entrypoint cold cache" flakes were this failure, per the work item's
  evidence rule.

### Success Criteria

#### Automated Verification

- [ ] `mise run check`
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] Forced reproduction (research): `mise run build:cli:dev`; move
      `cli/target/debug/accelerator-research` aside; `uv run pytest
      tests/integration/research --durations=0`; every failure reads "not
      built: <absolute path>", the first setup is at least 5 s, no "No such
      file or directory"; move it back.
- [ ] Forced reproduction (conformance), once with `accelerator-corpus` and
      once with `accelerator` aside: `uv run invoke
      test.integration.conformance` prints one "not built: " message, exits
      non-zero, no traceback, no test runs.
- [ ] Stress (evidence only): loop `mise run build:cli:dev` in one shell,
      alternate the research and conformance runs in another up to 320
      times; record runs and "No such file or directory" counts.
- [ ] Three bare `mise run`s on a busy machine with no "No such file or
      directory" for a `cli/target/debug/` binary (up to six runs; record
      lanes that caused reruns).

---

## Testing Strategy

### Unit Tests

- Claim core: retry through the gap, timeout message, refusal, memoisation,
  `Exit` translation, process-lifetime directory (subprocess).
- Guard: every form at every root, exempt paths, other roots, the dev-build
  scope rule and its extension, the scan floor, the real tree.
- Overrides used as given without claiming.

### Integration Tests

- Each reader's lookup returns a claimed, executable, byte-identical copy,
  in the lane that already depends on `build:cli:dev`.

### Manual Testing Steps

See Phase 6.

## Performance Considerations

Each claim copies a debug binary (tens of MB) once per lookup scope: once per
task process for the overlay, once per module for research, evals and
eval-fixtures, once per test for the hooks lookups. This is the same cost
`claim_task_built` already pays in the hooks lane.

## Migration Notes

None. Overrides keep their meaning; `Toolchain.debug` keeps its behaviour.

## References

- Work item: `meta/work/drafts/draft-bp3vee-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`
- Research: `meta/research/codebase/2026-12-20-draft-bp3vee-claiming-dev-binaries-from-cargo-output.md`
- Existing claim: `tests/support/artefacts.py:45-78`
- Simulated-gap test: `tests/integration/entrypoint/test_built_artefacts.py:32-52`
- Guard precedents: `tests/unit/tasks/task_source_scan.py`,
  `tests/unit/tasks/rust_cache_rules.py:509-522`, `tasks/lint/claude_coupling.py`
