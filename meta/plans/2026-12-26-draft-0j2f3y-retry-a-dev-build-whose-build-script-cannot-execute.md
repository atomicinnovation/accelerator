---
type: "plan"
id: "2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute"
title: "Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan"
date: "2026-12-26T13:47:09+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-0j2f3y"
parent: "work-item:draft-0j2f3y"
derived_from: ["codebase-research:2026-12-26-draft-0j2f3y-macos-build-script-exit-126"]
tags: ["build-system", "ci", "flakes", "macos"]
revision: "0c8f5bbbef17fcd07d267fc1c79a465a85cbe83a"
repository: "accelerator"
last_updated: "2026-12-26T18:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan

## Overview

On a macOS runner, `build:server:dev` once failed because cargo ran the
visualiser's freshly linked build script and the kernel refused it as not
an executable (`ENOEXEC`). The shell fallback printed "cannot execute
binary file" and exited 126. The research rules out a corrupt cache entry,
a second cargo on the build directory and any writer in this repository.
What remains fits a runner defect: the file's first page read back as
something other than a Mach-O image, as in two upstream reports of zeroed
pages on virtualised macOS.

The user trimmed the plan on 2026-12-26 (D12). It now does three narrow
things for the two dev builds, `build:server:dev` and `build:cli:dev`,
wherever they run:

1. Recognise exactly that signature in cargo's stderr, pinned against real
   cargo on macOS over a probe crate whose build script is zero-filled.
2. On the signature, print the evidence about the build script to the
   step's log, print one line and raise a warning annotation naming the
   script, then run the same cargo command once more. A second result of
   any kind is final.
3. Record the attribution and the post-merge observation in the work item.

Every other failure still fails, at once. Release builds keep calling
`run_cargo` as they do now. Nothing is uploaded, nothing flushes the page
cache, and the experiment harness is not touched.

## Current State Analysis

- Every compiling cargo call goes through `run_cargo`
  (`tasks/shared/cargo.py:85-148`). It runs cargo with `warn=True`, runs
  the cache guard on the result, then raises `UnexpectedExit` unless the
  caller passed `warn`. invoke captures stderr as well as echoing it, so
  cargo's rendered error text is in `result.stderr`. `guard=None` falls
  through to `default_guard()`, which is active on a runner that handed it
  the cache state.
- `build:server:dev` and `build:cli:dev` (`tasks/build.py:295-319`) build
  into `cli/target/debug` through `run_cargo`. Both compile and run
  workspace build scripts in every job, because rust-cache does not keep
  workspace crates. Release builds (`server_release` and the
  cross-compiles and fixture-size builds) also go through `run_cargo`.
- The dev builds run in `test-integration`, `test-e2e` and
  `test-visual-regression`, and locally in the bare `mise run`.
- The failure text
  (`meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md:63-67`):

  ```
  error: failed to run custom build command for `accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)`
  Caused by:
    process didn't exit successfully: `…/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build` (exit status: 126)
    --- stderr
    …/build-script-build: …/build-script-build: cannot execute binary file
  ```

- Tasks raise job annotations through
  `tasks/shared/workflow_annotations.py`: on a runner they append to
  `$RUNNER_TEMP/workflow-annotations`, which the job's last step prints;
  locally they print to stderr. On a runner nothing reaches the step's own
  log, so the retry prints its own line and the evidence to stderr too.
- `tests/unit/tasks/test_rust_cache_workflow.py` fails on any compiling
  cargo command written as a literal under `tasks/` outside `run_cargo`. It
  follows imported names to `run_cargo`, so a helper that calls it is
  followed.
- Test helpers: `tests/unit/tasks/recording_context.py`, `RecordingGuard`
  in `tests/unit/tasks/shared/test_cargo.py:47-56`, and the autouse
  `outside_a_ci_cache_job` fixture in `tests/unit/tasks/conftest.py:36-49`,
  which points `RUNNER_TEMP` at a temporary directory for every unit test.

## Desired End State

Three modules, depending one way:

- `tasks/shared/unexecutable_build_script.py`: the pure value object
  `UnexecutableBuildScript`, which recognises the signature in cargo's
  stderr and nothing else.
- `tasks/shared/build_script_evidence.py`: observation only.
  `examine_build_script(path) -> BuildScriptEvidence`, and the pure
  `BuildScriptEvidence.rendered()`.
- `tasks/shared/build_script_retry.py`: the effectful sequence,
  `run_cargo_retrying_an_unexecutable_build_script`.

`build:server:dev` and `build:cli:dev` build through the retrying call; a
source-scan test holds every other task to `run_cargo`. A macOS
integration test drives real cargo over a zero-filled build script. The
work item's requirements and acceptance criteria describe this form.

Verify with `mise run test:unit:tasks`, `mise run test:integration:tasks`
on macOS, `mise run build-system:check` and, finally, `mise run`.

### Key Discoveries:

- `run_cargo` already returns the failed `Result` when called with
  `warn=True` (`tasks/shared/cargo.py:145-148`), so the retry needs no
  change to it, and the guard inspects each attempt.
- `--message-format=json-render-diagnostics` sends JSON messages
  (including `build-script-executed`) to stdout; rendered errors and
  build-script warnings go to stderr.
- Cargo reruns a build script without relinking it when only a
  `rerun-if-env-changed` variable changed, so a test can make cargo execute
  a file it has zero-filled in place. Phase 1 proves this before anything
  relies on it.

## What We're NOT Doing

- No retry for release builds, cross-compiles, fixture-size, `cargo test`
  in `test:integration:visualiser`, or the pytest-side `build_shim()` and
  `build_launcher()` builds.
- No retry on any other failure, including a build script that exits 126
  by itself, a compile error, a link error, a signal, or "Exec format
  error" from a non-shell spawn.
- No second retry. No `cargo clean` and no change to any file cargo wrote
  under `cli/target/` between attempts.
- No page-cache flush (`sudo purge` or otherwise), anywhere (D12).
- No artefact upload in any job, and no change to the experiment harness's
  artefact rule (D12). The evidence is read from the step's log.
- No serialisation of dev builds, no separate target directory, no Rust pin
  bump, no forced reproduction on a runner, no stress loop.

## Implementation Approach

Build from the domain outwards, each phase red first and mergeable alone:

1. The signature as a pure value object, pinned against real cargo on
   macOS.
2. The evidence and the single retry, wired into the two dev builds, with
   the deterministic end-to-end tests.
3. The records: the work item's Technical Notes and the post-merge
   observation.

---

## Phase 1: Recognise an Unexecutable Build Script

### Overview

Model the failure signature and prove that real cargo, on macOS, produces
exactly what the model recognises when a build script's bytes are not an
executable.

### Changes Required:

#### 1. The signature

**File**: `tasks/shared/unexecutable_build_script.py` (new)

```python
_EXIT_126 = re.compile(
    r"process didn't exit successfully: "
    r"`(?P<path>[^`]*/build/(?P<package>[^/`]+)-[0-9a-f]+/build-script-build)` "
    r"\(exit status: 126\)"
)


@dataclasses.dataclass(frozen=True)
class UnexecutableBuildScript:
    package: str
    path: Path

    @classmethod
    def reported_in(cls, cargo_stderr: str) -> UnexecutableBuildScript | None:
        if "failed to run custom build command for `" not in cargo_stderr:
            return None
        return next(
            (
                cls(package=exited["package"], path=Path(exited["path"]))
                for exited in _EXIT_126.finditer(cargo_stderr)
                if _the_shell_could_not_execute(exited["path"], cargo_stderr)
            ),
            None,
        )


def _the_shell_could_not_execute(path: str, cargo_stderr: str) -> bool:
    return f"{path}: {path}: cannot execute binary file" in cargo_stderr
```

All three parts must be present. Every exit-126 line is considered, and
the first whose path also carries the shell's doubled-path message wins,
so a script that exited 126 by itself never matches, and a real occurrence
among other failures is still found. The package comes from the same
path's `build/<package>-<hash>` segment, never from another error block.

#### 2. Unit tests (red first)

**File**: `tests/unit/tasks/shared/test_unexecutable_build_script.py` (new)

Fixture text lives in `tests/support/cargo_build_script_failures.py`, which
both unit suites import: the failed run's error block with real absolute
paths in place of `…`, the near misses, and the stderr real cargo printed
in the fidelity test (tmp path normalised), saved during this phase so
Linux also matches real cargo text.

- `test_the_failed_runs_error_names_the_visualisers_build_script`: package
  `accelerator-visualiser`, path ending
  `build/accelerator-visualiser-810b309f653ba0ba/build-script-build`.
- `test_a_build_script_exiting_126_by_itself_is_not_recognised`.
- `test_a_shell_message_for_another_file_is_not_recognised`.
- `test_another_exit_status_is_not_recognised` (1, 101, 127, and
  `signal: 9, SIGKILL`).
- `test_a_compile_error_is_not_recognised`.
- `test_an_exec_format_error_is_not_recognised` ("could not execute
  process … (never executed)" with "Exec format error (os error 8)").
- `test_a_binary_rather_than_a_build_script_is_not_recognised`.
- `test_the_signature_is_found_among_other_output`.
- `test_the_signature_without_the_custom_build_command_header_is_not_recognised`.
- `test_real_cargos_stderr_for_an_injected_build_script_is_recognised`
  (the saved fixture).
- `test_an_unexecutable_build_script_is_found_after_another_failing_build_script`:
  two failure blocks, the first a script exiting 126 itself, the second
  the signature; the second's package and path are named.

#### 3. Fidelity against real cargo (red first)

**File**: `tests/integration/tasks/test_unexecutable_build_script.py` (new)

Skipped unless `sys.platform == "darwin"`, with the reason that Apple's
`posix_spawnp` is what falls back to `/bin/sh` on `ENOEXEC`. A fixture
writes a probe crate into `tmp_path`: no dependencies, a `build.rs` that
prints `cargo:rerun-if-env-changed=PROBE_RUN` and a `cargo:warning`, and an
empty `src/lib.rs`. Builds pass `CARGO_TARGET_DIR=tmp_path/target` through
`run_cargo`'s `environment`, so they never take the lock on `cli/target`.
They pass an explicit no-op guard (moved from `test_cargo.py`'s
`RecordingGuard` into `tests/support/`, so both suites share it), never
`None`. An autouse fixture in the module points `RUNNER_TEMP` at
`tmp_path`, so nothing reaches the job's real annotations file.

Shared helpers in the module:

- `inject_unexecutable_build_script(probe) -> bytes` finds the build
  script's original, `build_script_build-<hash>` beside the one
  `debug/build/probe-*/build-script-build`, keeps its bytes, and overwrites
  it in place with as many zero bytes (same inode, same mode). Cargo copies
  the original over `build-script-build` (a new inode, link count 1)
  before each run, so zero-filling `build-script-build` itself does not
  last (D13).
- `restore_build_script(probe, executable)` writes the kept bytes to a new
  file beside the original and renames it over the original, so the kernel
  sees a fresh vnode, never a rewritten signed one.

Tests:

- `test_real_cargo_reports_an_injected_build_script_as_unexecutable`:
  build, inject, build again with a new `PROBE_RUN` and `warn=True`; the
  result failed and `UnexecutableBuildScript.reported_in(result.stderr)`
  names the probe's package and the injected path.
- `test_real_cargo_reruns_a_restored_build_script_with_nothing_changed`:
  build, inject, fail, restore, then build again with the same `PROBE_RUN`
  as the failed attempt, exactly as the retry will; it succeeds, its stdout
  has the probe's `build-script-executed` message and its stderr the
  probe's warning. This proves cargo treats a build-script run that failed
  as still to do.

If cargo relinks rather than reruns, macOS reports the file another way,
or the restored file does not run, these tests show it before any later
phase relies on it; stop and revise the plan.

### Success Criteria:

#### Automated Verification:

- [x] The new unit tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter unexecutable_build_script`
- [x] The fidelity tests pass on macOS:
      `mise run test:integration:tasks --filter unexecutable`
- [x] `mise run build-system:check` exits 0

#### Manual Verification:

- [x] The fidelity test's captured stderr shows the doubled-path message
      for the injected file.

---

## Phase 2: Retry the Dev Build Once on the Signature, Printing the Evidence

### Overview

On the signature, print the evidence about the build script and a line
naming it to the step's log, raise a warning annotation, then run the same
cargo command once more. A second result of any kind is final. The
evidence never fails the build and never decides the retry.

### Changes Required:

#### 1. The evidence

**File**: `tasks/shared/build_script_evidence.py` (new)

```python
class ToolOutcome(StrEnum):
    RAN = "ran"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"
    TIMED_OUT = "timed out"


@dataclasses.dataclass(frozen=True)
class ToolOutput:
    tool: str
    outcome: ToolOutcome
    text: str


@dataclasses.dataclass(frozen=True)
class FileStatus:
    size: int
    inode: int
    links: int
    mode: int
    modified: float
    changed: float
    born: float | None

    @classmethod
    def of(cls, status: os.stat_result) -> FileStatus: ...


@dataclasses.dataclass(frozen=True)
class Unreadable:
    reason: str


@dataclasses.dataclass(frozen=True)
class FileEvidence:
    path: Path
    status: FileStatus | Unreadable
    tools: tuple[ToolOutput, ...]


@dataclasses.dataclass(frozen=True)
class BuildScriptEvidence:
    files: tuple[FileEvidence, ...]
    originals_unlisted_because: str | None

    def rendered(self) -> str: ...


def examine_build_script(
    path: Path, *, timeout_seconds: float = 10
) -> BuildScriptEvidence: ...
```

The module knows nothing of the signature: it describes a file and its
hard links, so the dependency points only from the retry to both modules.

- `examine_build_script` covers `build-script-build` and its original,
  every `build_script_build-*` file in the same directory except the `.d`
  dep-info file. Cargo copies the original over `build-script-build`
  before each run, so they share no inode (D13). For each it keeps the
  `os.stat_result` (size, inode, link count, mode, mtime, ctime and, where
  the platform has it, birth time) and runs `xxd -l 64`, `file`,
  `otool -h` and `shasum -a 256`, each with the timeout, decoding output
  with `errors="replace"`. Each tool is resolved once with `shutil.which`
  and launched by absolute path, so a tool that cannot be launched is
  reported, never silently replaced by a later `PATH` entry.
- A failed directory listing records its reason and falls back to the
  script alone. A failed stat (any `OSError`) gives `Unreadable` with the
  error. A tool `shutil.which` cannot find gives `UNAVAILABLE`;
  `subprocess.TimeoutExpired` gives `TIMED_OUT`; an `OSError` when
  launching (for example a zero-byte executable, `ENOEXEC`) and any
  non-zero exit give `FAILED`, with the error or stderr.
- `rendered` is pure: per file its path, then either size, inode, link
  count, mode and timestamps or the unreadable reason, then each tool's
  outcome and output.

#### 2. The retry

**File**: `tasks/shared/build_script_retry.py` (new)

```python
RETRY_ANNOTATION_TITLE = "Retried a build whose build script could not execute"

PERSISTED_ANNOTATION_TITLE = (
    "A build script still could not execute after the retry"
)

Examination = Callable[[Path], BuildScriptEvidence]


def run_cargo_retrying_an_unexecutable_build_script(
    context: Context,
    command: CargoCommand,
    *,
    examination: Examination = examine_build_script,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    hide: bool | str | None = None,
    guard: CacheGuard | None = None,
) -> Result:
    def attempt() -> Result:
        return run_cargo(
            context,
            command,
            environment=environment,
            cwd=cwd,
            hide=hide,
            guard=guard,
            warn=True,
        )

    first = attempt()
    if first.ok:
        return first
    script = UnexecutableBuildScript.reported_in(first.stderr)
    if script is None:
        raise UnexpectedExit(first)
    _announce_the_retry(script, examination)
    second = attempt()
    if second.ok:
        return second
    if UnexecutableBuildScript.reported_in(second.stderr) is not None:
        _report_that_it_persisted(script)
    raise UnexpectedExit(second)
```

- `_announce_the_retry` prints the rendered evidence to stderr, then one
  line ("Retrying: the build script of <package> could not execute:
  <path>"), then raises a warning annotation titled
  `RETRY_ANNOTATION_TITLE` naming the package and path, to
  `annotations_file(os.environ)`. The examination and its rendering run
  inside one `except Exception` that prints "evidence unavailable:
  <error>" instead: the evidence must never decide the retry (D8). Writing
  an annotation catches `OSError` and leaves the printed line alone.
- `_report_that_it_persisted` raises an error annotation titled
  `PERSISTED_ANNOTATION_TITLE`, so the revisit trigger in D9 is visible on
  the job without reading its log.
- The keyword options are the subset of `run_cargo`'s the dev builds
  need, typed the same. `pty` is left out because a pty merges cargo's
  stderr into stdout, where the signature would never be seen; `inherited`
  and `warn` are left out because the call decides them.
- The cache guard inspects each attempt independently. A guard verdict on
  the first attempt (`Exit` for a stale cache entry) ends the call before
  the signature is looked for, so a stale cache always wins over the
  retry.
- The dev builds now reach `annotate`, so the workflow rule in
  `tests/unit/tasks/rust_cache_rules.py` requires every job that runs
  them to end with the step that prints the annotations file. The three
  jobs already do; `test_rust_cache_workflow` pins it.
- The retry reruns the same file, which cargo still holds fresh, so it
  succeeds only if the bytes now read back as an executable. If the
  damage persists, the second attempt fails with the same signature and
  the task fails, with the evidence in the log.

**File**: `tasks/build.py`
**Changes**: `server_dev` and `cli_dev` call
`run_cargo_retrying_an_unexecutable_build_script` in place of `run_cargo`.
No other task changes.

#### 3. Unit tests (red first)

**File**: `tests/unit/tasks/recording_context.py`
**Changes**: add `RecordingContext.replaying(*results)`, which returns the
results in turn and fails loudly when called more often than it has
results. The existing constructor is unchanged.

**File**: `tests/unit/tasks/shared/test_build_script_evidence.py` (new)

`PATH` is replaced by a directory of tool stubs that print known output
and record their argv, so the tests pin structure and arguments on both
operating systems and never reach a real tool.

- `test_the_evidence_covers_the_script_and_its_original`: both files, and
  each tool given its expected arguments (`-l 64`, `-h`, `-a 256`).
- `test_the_dep_info_file_beside_the_script_is_left_out`.
- `test_a_missing_tool_is_unavailable`,
  `test_a_failing_tool_is_failed_with_its_stderr`,
  `test_a_tool_that_overruns_is_timed_out` (a stub that `exec`s into a
  blocking read of a fifo nobody writes, so killing it closes the pipes,
  with a timeout of a fraction of a second, so no sleep).
- `test_a_tool_that_cannot_be_launched_is_failed` (an executable stub of
  zero bytes), and `test_a_tool_without_the_executable_bit_is_unavailable`.
- `test_a_vanished_script_is_recorded_as_unreadable`.
- `test_a_vanished_build_directory_is_recorded_not_raised`.
- `test_undecodable_tool_output_is_kept_with_replacements`.
- `test_the_rendered_evidence_shows_each_files_facts`, over constructed
  values: a file with a birth time, one without, an unreadable file, and
  one tool in each `ToolOutcome`.

**File**: `tests/unit/tasks/shared/test_build_script_retry.py` (new)

A recording examination returns fixed evidence and records the scripts it
was asked about.

- `test_a_build_that_succeeds_is_run_once_and_examines_nothing`.
- `test_a_build_failing_on_the_signature_is_retried_once_and_succeeds`:
  two identical cargo argvs, one examined script, the rendered evidence
  and one retry line on stderr, and one annotation titled
  `RETRY_ANNOTATION_TITLE` naming the package and path.
- `test_a_retry_that_fails_again_on_the_signature_fails`: exactly two
  calls, one examination, the retry warning and one error annotation
  titled `PERSISTED_ANNOTATION_TITLE`, `UnexpectedExit` carrying the
  second result.
- `test_a_retry_that_fails_otherwise_fails`: the same with a compile error
  the second time, and no persisted annotation.
- `test_a_build_failing_otherwise_is_never_retried` (parametrised over
  Phase 1's near misses): one call, no examination, `UnexpectedExit`
  carrying cargo's result.
- `test_the_cache_guard_inspects_both_attempts`.
- `test_a_cache_guard_stop_on_the_first_attempt_is_not_retried`: a guard
  raising `StaleCacheEntryError` over the signature gives `Exit`, one
  call, no examination.
- `test_the_options_reach_run_cargo` (environment, cwd, guard, hide).
- `test_an_annotation_that_cannot_be_written_still_gives_exactly_one_retry`.
- `test_an_examination_that_raises_still_gives_exactly_one_retry`.
- `test_the_examination_defaults_to_examining_the_build_script`: with no
  examination given, the printed evidence names the script.

**File**: `tests/unit/tasks/test_build.py`

- `test_the_dev_builds_retry_an_unexecutable_build_script_once`:
  `server_dev` and `cli_dev` over a replaying context (signature, then
  success) make two calls.
- `test_release_builds_never_retry`: `server_release` over a context that
  replays the signature makes one call and raises.
- `test_only_the_dev_builds_retry_an_unexecutable_build_script`: over
  `tests/unit/tasks/task_call_graph.py`, the set of tasks that reach
  `run_cargo_retrying_an_unexecutable_build_script`, through helpers too,
  is exactly `server_dev` and `cli_dev`.

#### 4. The deterministic test against real cargo (red first)

**File**: `tests/integration/tasks/test_unexecutable_build_script.py`

Phase 1's probe crate, injection and restore, with a counting `Context`
subclass. No sleeps and no wall-clock waits: each step follows the last.

- `test_a_build_script_that_reads_back_valid_on_the_retry_runs`: the
  examination examines for real, then calls `restore_build_script`,
  modelling bytes that read back valid on the next exec. The call returns
  a successful result after exactly two cargo runs; its stdout has the
  probe's `build-script-executed` message and its stderr the probe's
  warning; the printed evidence shows zeros from `xxd`; the annotations
  file holds the retry warning.
- `test_a_build_script_still_invalid_on_the_retry_fails_after_one_retry`:
  the real examination changes nothing. `UnexpectedExit` after exactly two
  runs, with the signature in its stderr.
- `test_a_build_script_failing_for_itself_is_never_retried`, parametrised
  over a `build.rs` that calls `std::process::exit(126)` and one that does
  not compile. One run, no evidence, no annotation.

The integration tests are written first, against a
`run_cargo_retrying_an_unexecutable_build_script` that only calls
`run_cargo`. On that baseline the first test fails on its behavioural
assertion: the call raises after one run. Record that output in the work
item's Technical Notes, then drive the retry in with the unit tests.

#### 5. Documentation

**File**: `tasks/README.md`
**Changes**:

- Under "Compiling cargo calls", one sentence: the dev builds wrap
  `run_cargo` in `run_cargo_retrying_an_unexecutable_build_script`, and
  `test_build.py` holds every other task to `run_cargo`.
- Under "Debug builds for the test lanes", one paragraph: the retry runs
  once, only when a build script fails with exit status 126 and the shell's
  "cannot execute binary file" message for that file; before it, the task
  prints the evidence about the script to the step's log; release builds
  never retry. Occurrences are found by the annotation title and the
  "Retrying:" line.

**File**: `tasks/CLAUDE.md`
**Changes**: extend the `run_cargo` bullet with the same one-sentence
exception for the dev builds.

### Success Criteria:

#### Automated Verification:

- [x] The new unit tests fail first, then pass:
      `mise run test:unit:tasks --filter "evidence or retry or test_build"`
- [x] The deterministic tests fail first (one run, then raise), then pass,
      on macOS: `mise run test:integration:tasks --filter unexecutable`
- [x] `tests/unit/tasks/test_rust_cache_workflow.py` still finds the guard
      behind `build:server:dev` and `build:cli:dev`:
      `mise run test:unit:tasks --filter test_rust_cache_workflow`
- [x] `mise run build-system:check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] On the pull request's macOS `test-integration` leg, the test report
      lists the deterministic tests as passed, not skipped, and the job
      shows no retry annotation; record the run ID.

---

## Phase 3: Record the Attribution and the Observation

### Overview

Fill in the work item's records. No code.

### Changes Required:

#### 1. Technical Notes

**File**: the work item

- Root cause attributed to the runner, with the research's evidence and
  the upstream reports; hypotheses 1, 2 and 3 ruled out, with the reason
  for each.
- Linux not in scope, with the reason.
- The deterministic tests' names, the lane, the baseline failure output
  and the macOS CI run ID showing them passed.
- After merge: the qualifying macOS run IDs as they accumulate, and any
  occurrence's run ID with what the evidence in its log showed.
- Whether any exit condition in D9 was met.

### Success Criteria:

#### Automated Verification:

- [ ] `accelerator corpus frontmatter validate --file <work item>` exits 0

#### Manual Verification:

- [ ] The acceptance criteria are each met or recorded as accumulating.

---

## Testing Strategy

### Unit Tests:

- The signature: the real failure text, and every near miss, including a
  second failure block.
- Evidence: values per file, tool outcomes (ran, failed, unavailable,
  timed out), a vanished file, the dep-info file left out, rendering.
- The retrying call: success, signature then success, signature twice,
  signature then another failure, another failure alone, the guard on both
  attempts, an unwritable annotation, option pass-through.
- Tasks: dev builds use the retry; release builds and every other task do
  not.

### Integration Tests:

- macOS, real cargo, probe crate: signature fidelity; a restored script
  reruns; the retry succeeds when the bytes read back valid; fails after
  one retry when they do not; never retries a script that exits 126 itself
  or fails to compile.

### Manual Testing Steps:

1. On a Mac, run `mise run test:integration:tasks --filter unexecutable`
   and read the evidence the retry test prints.
2. Confirm a pull-request run of the three jobs prints nothing new and
   annotates nothing new.

## Performance Considerations

The normal path adds one stderr scan per failed dev build and nothing per
successful one. The probe crate's builds take a few seconds in the macOS
`tasks` lane.

## Migration Notes

None. Removing the retry later is a two-line change in `tasks/build.py`.

## References

- Work item: `meta/work/drafts/draft-0j2f3y-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos.md`
- Review: `meta/reviews/work/draft-0j2f3y-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos-review-1.md`
- Research: `meta/research/codebase/2026-12-26-draft-0j2f3y-macos-build-script-exit-126.md`
- Evidence: `meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`
- `tasks/shared/cargo.py:85-148`, `tasks/build.py:295-333`,
  `tasks/shared/workflow_annotations.py`

## Decision Log

Kept by implement-plan as this plan is implemented: each choice a reasonable
engineer could have made differently. Not a phase. Entries are append-only;
a changed decision is a new entry that supersedes the old.

### D1: Attribute the root cause to the runner and work around it

- **Decided in**: coordinator guidance at the decision point, on the
  research
- **Status**: active
- **Alternatives**:
  - keep investigating until an occurrence is captured;
  - serialise the dev builds or give the visualiser its own target
    directory.
- **Why**: the research rules out every cause in this repository, and the
  exec failure fits zeroed pages on virtualised macOS. Serialising would
  change the jobs' duration and address a race the evidence does not show.
- **Cost**: the attribution rests on elimination and upstream reports until
  an occurrence's evidence confirms it; D9 says when to revisit it.
- **Enforced at**: the work item's Technical Notes
- **Pinned by**: none

### D2: Retry only on the full signature, once

- **Decided in**: planning
- **Status**: active
- **Alternatives**:
  - retry on exit status 126 alone;
  - retry any failed dev build;
  - retry up to a count.
- **Why**: requiring the shell's doubled-path message for the reported
  build script ties the retry to `ENOEXEC` on that file. A script that
  exits 126 itself, or any other failure, is real and must fail. A second
  failure means the damage persists, so further retries would only hide
  it. If the signature coincides with a real error elsewhere in the same
  build, the retry surfaces that error and fails.
- **Cost**: an occurrence on a binary other than a build script is not
  covered.
- **Enforced at**:
  - `tasks/shared/unexecutable_build_script.py` —
    `def reported_in(cls, cargo_stderr: str) -> UnexecutableBuildScript | None:`
  - `tasks/shared/build_script_retry.py` —
    `def run_cargo_retrying_an_unexecutable_build_script(`
- **Pinned by**: `test_unexecutable_build_script.py`,
  `test_build_script_retry.py`, the integration tests

### D3: Only the two dev builds retry, in every job that runs them

- **Decided in**: coordinator guidance (do not change the release path)
- **Status**: active, amended by D12 (no uploads)
- **Alternatives**:
  - put the retry inside `run_cargo` for every build;
  - retry `build:server:dev` alone;
  - retry only in `test-integration`.
- **Why**: the dev builds are where workspace build scripts are linked and
  run in every job that tests. `build:cli:dev` has the same exposure and
  takes the protection with one changed call. Making the retry depend on
  the job would add a job-awareness the tasks do not have; the evidence is
  printed to the log of whichever job retried. Release builds keep failing
  hard.
- **Cost**: pytest-side builds (`build_shim()`, `build_launcher()`) and the
  visualiser lane's `cargo test` stay unprotected.
- **Enforced at**:
  - `tasks/build.py` — `("--no-default-features", "--features", "dev-frontend"),`
  - `tasks/build.py` — `context, dev_build_command(DEV_BUILD)`
- **Pinned by**: `test_only_the_dev_builds_retry_an_unexecutable_build_script`,
  `test_release_builds_never_retry`

### D4: Flush the page cache between attempts on CI; never alter cargo's outputs

- **Decided in**: planning
- **Status**: superseded by D12 (no flush); "never alter cargo's outputs"
  stays
- **Alternatives**:
  - delete the build script or `cargo clean -p` the package so cargo
    relinks;
  - retry with no flush;
  - flush locally too.
- **Why**: changing cargo's outputs outside its lock would create the very
  race the research ruled out, and `cargo clean` would discard work a
  concurrent build may be using. The upstream reports clear the zeros with
  `purge`.
- **Cost**: superseded.
- **Enforced at**: none
- **Pinned by**: none

### D5: Gate on the signature, not the operating system

- **Decided in**: planning
- **Status**: active
- **Alternatives**: retry on macOS only.
- **Why**: the signature is specific to the shell's `ENOEXEC` fallback on
  that file. On Linux the same failure would print other text and not be
  retried; an OS check would add a branch without adding safety.
- **Cost**: none known; D9 treats a Linux occurrence as a reason to
  revisit.
- **Enforced at**: `tasks/shared/build_script_retry.py` —
  `script = UnexecutableBuildScript.reported_in(first.stderr)`
- **Pinned by**: the unit tests, which run on both OSes

### D6: Refine the harness's artefact rule rather than drop the uploads

- **Decided in**: planning, on finding that any artefact step makes a job
  unrepeatable
- **Status**: superseded by D12 (no uploads, harness unchanged)
- **Alternatives**:
  - print the evidence to the log only;
  - have the generator strip the upload steps from experiments.
- **Why**: most macOS jobs run as experiment repetitions, so that is where
  evidence is likeliest to appear.
- **Cost**: superseded.
- **Enforced at**: none
- **Pinned by**: none

### D7: Real cargo over an injected zero-filled build script, macOS only

- **Decided in**: planning
- **Status**: active
- **Alternatives**: a cargo stand-in that replays recorded text.
- **Why**: real cargo and the real kernel prove the signature the code
  matches is the one the defect produces. A `rerun-if-env-changed` nonce
  makes cargo execute the injected file without relinking it, with no
  timing. Restoring by rename gives the kernel a fresh vnode, so code
  signing cannot confuse the success case.
- **Cost**: skipped on Linux, where the unit tests still run.
- **Enforced at**: `tests/integration/tasks/test_unexecutable_build_script.py` —
  `pytestmark = pytest.mark.skipif(`
- **Pinned by**: itself

### D8: Evidence and retry never fail anything themselves

- **Decided in**: planning
- **Status**: active, amended by D12 (no report file, no upload)
- **Alternatives**: let a failure to capture evidence fail the build.
- **Why**: the evidence exists to explain a failure, so it must never
  replace cargo's result or decide whether the retry happens. Each tool
  falls back to a recorded outcome, a failed stat to a recorded reason, and
  the annotation to the printed line.
- **Cost**: an occurrence whose annotation could not be written leaves only
  the step's log.
- **Enforced at**:
  - `tasks/shared/build_script_evidence.py` — `def examine_build_script(`
  - `tasks/shared/build_script_retry.py` —
    `except Exception as error:  # noqa: BLE001`
- **Pinned by**: `test_a_tool_that_cannot_be_launched_is_failed`,
  `test_a_vanished_script_is_recorded_as_unreadable`,
  `test_a_vanished_build_directory_is_recorded_not_raised`,
  `test_an_examination_that_raises_still_gives_exactly_one_retry`,
  `test_an_annotation_that_cannot_be_written_still_gives_exactly_one_retry`

### D9: When to revisit the retry

- **Decided in**: planning
- **Status**: active, amended by D12 (occurrences found in logs)
- **Alternatives**: keep the retry indefinitely.
- **Why**: a recovered occurrence is a green job with a warning, so the
  retry could hide a wrong attribution. Any of these sends the item back
  to the parent's owner to remove or rethink the retry: an occurrence on
  Linux; the signature on both attempts in one job; or more than three
  recovered occurrences in any 30 days. Occurrences are found by the
  annotation titles and the "Retrying:" line in the step's log; the
  signature on both attempts raises its own error annotation.
- **Cost**: someone has to look; Phase 3 makes that part of closing the
  item.
- **Enforced at**: the work item's Technical Notes
- **Pinned by**: none

### D10: No tooling gate

- **Decided in**: planning, per the work item's Dependencies
- **Status**: active
- **Alternatives**: route the change through the experiment harness.
- **Why**: a job that never hits the signature runs the same builds; the
  probe tests add a few seconds to the macOS `tasks` lane.
- **Cost**: none, unless the lane's duration grows measurably.
- **Enforced at**: none
- **Pinned by**: none

### D11: A recovered run may save a cache written on a faulty runner

- **Decided in**: planning, on the safety review
- **Status**: active
- **Alternatives**: block the cache save after a retry.
- **Why**: on `main` with a cache miss, a recovered job lets rust-cache
  save artefacts the same defect might have damaged. Workspace crates are
  never cached, a damaged third-party build script would fail later jobs
  with the same signature (retried, then failing on a second hit per D9),
  and the cache guard and cache keys already let a bad entry be replaced.
- **Cost**: a damaged entry could cost some failed jobs before it is
  replaced.
- **Enforced at**: none
- **Pinned by**: none

### D12: Trim to the matcher, the retry and evidence printed to the log

- **Decided in**: user decision, 2026-12-26
- **Status**: active
- **Alternatives**: the reviewed plan, with a page-cache flush between
  attempts, evidence reports uploaded as artefacts by three jobs, and an
  exception in the experiment harness's artefact rule to keep those jobs
  repeatable.
- **Why**: the user chose the smaller change. The evidence printed to the
  step's log (first bytes, `file`, `otool -h`, hash, size, inode, link
  count, timestamps) is enough to tell zeroed bytes from a valid image,
  and logs are where occurrences are read. Dropping the flush removes the
  `sudo purge` on runners; dropping the uploads leaves the harness and the
  workflow untouched.
- **Cost**: without a flush the retry succeeds only if the bytes read back
  valid on their own; damage that persists fails the task after one retry,
  with the evidence in the log. The log is kept for 90 days, as long as an
  artefact would have been.
- **Enforced at**:
  - `tasks/shared/build_script_retry.py` — `def _announce_the_retry(`
  - `tasks/shared/build_script_evidence.py` —
    `TOOLS: tuple[tuple[str, ...], ...] = (`
- **Pinned by**: `test_build_script_retry.py`,
  `test_build_script_evidence.py`

### D13: Inject into, and examine, the build script's original by name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - zero-fill `build-script-build` itself, as the plan said;
  - find the original as the file sharing `build-script-build`'s inode.
- **Why**: real cargo 1.90 on macOS copies `build_script_build-<hash>`
  over `build-script-build` (a new inode, link count 1) before each run of
  a dirty build script. Zero-filling `build-script-build` was undone by
  that copy and the build succeeded; zero-filling the original reproduced
  the exact signature. No file shares the script's inode, so the evidence
  finds the original by name.
- **Cost**: the tests depend on cargo's naming of the original
  (`build_script_build-<hash>` beside a `.d` file); a rename upstream
  fails the fidelity tests, which is where it should show.
- **Enforced at**:
  - `tests/integration/tasks/test_unexecutable_build_script.py` —
    `def the_probes_build_script_original(probe: Path) -> Path:`
- **Pinned by**:
  `test_real_cargo_reports_an_injected_build_script_as_unexecutable`,
  `test_real_cargo_reruns_a_restored_build_script_with_nothing_changed`
