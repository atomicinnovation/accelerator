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
last_updated: "2026-12-26T14:45:00+00:00"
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

This plan does three narrow things for the two dev builds,
`build:server:dev` and `build:cli:dev`, wherever they run:

1. When a build script fails with exactly that signature, it takes a
   snapshot of the file's bytes, flushes the page cache on a CI runner, takes
   a second snapshot, writes them to an evidence report, and prints and
   annotates what it did. Every CI job that runs a dev build uploads the
   reports.
2. It then retries that one cargo invocation once. A second result of any
   kind is final.
3. A deterministic test injects a zero-filled build script into a real
   cargo build on macOS and proves the retry fires on the signature and
   nowhere else.

Every other failure still fails, at once. Release builds keep calling
`run_cargo` as they do now.

## Current State Analysis

- Every compiling cargo call goes through `run_cargo`
  (`tasks/shared/cargo.py:85-148`). It runs cargo with `warn=True`, runs
  the cache guard on the result, then raises `UnexpectedExit` unless the
  caller passed `warn`. invoke captures stderr as well as echoing it, so
  cargo's rendered error text is in `result.stderr`. `guard=None` falls
  through to `default_guard()`, which is active on a runner that handed it
  the cache state.
- `build:server:dev` (`tasks/build.py:295-309`) and `build:cli:dev`
  (`tasks/build.py:312-319`) build into `cli/target/debug` through
  `run_cargo`. Both compile and run workspace build scripts in every job,
  because rust-cache does not keep workspace crates. Release builds
  (`server_release` at `tasks/build.py:323-333`, cross-compiles at `:388`,
  fixture-size at `:404`, `:446`) also go through `run_cargo`.
- The dev builds run in three CI jobs: `test-integration`
  (`mise run test:integration`, `main.yml:210`), `test-e2e`
  (`mise run test:e2e`, `:288`) and `test-visual-regression`
  (`mise run test:e2e:visualiser:docker`, `:360`), through the
  dependencies at `mise.toml:186-204, 375-604, 647-663`. All three end
  with "Raise the job's annotations". None uploads an artefact. Locally,
  the bare `mise run` runs them too (`mise.toml:943`).
- The failure text (`meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md:63-67`):

  ```
  error: failed to run custom build command for `accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)`
  Caused by:
    process didn't exit successfully: `…/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build` (exit status: 126)
    --- stderr
    …/build-script-build: …/build-script-build: cannot execute binary file
  ```

- Tasks raise job annotations through `tasks/shared/workflow_annotations.py`:
  on a runner they append to `$RUNNER_TEMP/workflow-annotations`, which the
  job's last step prints; locally they print to stderr. On a runner,
  nothing reaches the step's own log.
- The CI experiment harness refuses to repeat any job with a step whose
  action contains `artifact` (`tasks/ci_experiment/generator.py:260-267`).
  `test_generator.py:80-92` pins `test-integration`, `test-e2e` and
  `test-visual-regression` as repeatable, and `:102-106` pins
  `assemble-runtime` as refused for its artefacts. Adding an upload step
  as things stand would stop E1 and PP-1022 repeating those jobs.
  Repetitions run as one job over an `os × repetition` matrix
  (`tasks/ci_experiment/repetition_job.py`), so a fixed artefact name would
  also collide between repetitions. Expressions in the harness are
  compared after `normalised` (`tasks/ci_experiment/job_token.py:33`).
- `tests/unit/tasks/test_rust_cache_workflow.py` fails on any compiling
  cargo command written as a literal under `tasks/` outside `run_cargo`. It
  follows imported names to `run_cargo`, so a new helper that calls it is
  followed.
- Test helpers already exist for what the tests need:
  `tests/unit/tasks/recording_context.py`, `successive(...)` in
  `tests/unit/tasks/shared/doubles.py:361-373`, `RecordingGuard` in
  `tests/unit/tasks/shared/test_cargo.py:47-56`, the autouse
  `outside_a_ci_cache_job` fixture in `tests/unit/tasks/conftest.py:36-49`,
  and `tests/unit/tasks/workflow_model.py` and `mise_task_graph.py` for
  locating steps and the tasks a step runs.

## Desired End State

Three modules, depending one way:

- `tasks/shared/unexecutable_build_script.py`: the pure value object
  `UnexecutableBuildScript`, which recognises the signature in cargo's
  stderr and nothing else.
- `tasks/shared/build_script_evidence.py`: observation only. Snapshots as
  values (`Snapshot`, `FileEvidence`, `ToolOutput`), a pure
  `render_report` and a `write_report` that never raises.
- `tasks/shared/page_cache.py`: the remedy, `PageCacheFlush`,
  `PurgePageCache`, `Flush` and `FlushOutcome`.
- `tasks/shared/build_script_retry.py`: the effectful sequence,
  `run_cargo_retrying_an_unexecutable_build_script`, with a `Recovery`
  protocol and its `BuildScriptRecovery`, which holds the flush, the
  evidence directory and the annotations destination.

`build:server:dev` and `build:cli:dev` build through the retrying call; a
source-scan test holds every other task to `run_cargo`. `test-integration`,
`test-e2e` and `test-visual-regression` upload the evidence directory,
named per matrix leg and attempt, ignored when empty, never failing the
job. The experiment harness still repeats all three. A macOS integration
test drives real cargo over an injected zero-filled build script. The work
item's acceptance criteria describe this narrow form.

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
- `annotate(Annotation(Severity.WARNING, …), destination)` writes only to
  the annotations file on a runner, so the retry also prints its own line
  to stderr.

## What We're NOT Doing

- No retry for release builds, cross-compiles, fixture-size, `cargo test`
  in `test:integration:visualiser`, or the pytest-side `build_shim()` and
  `build_launcher()` builds.
- No retry on any other failure, including a build script that exits 126
  by itself, a compile error, a link error, a signal, or "Exec format
  error" from a non-shell spawn.
- No second retry. No `cargo clean` and no change to any file cargo wrote
  under `cli/target/` between attempts: writing to cargo's outputs outside
  its lock would be the very race the research ruled out.
- No serialisation of dev builds, no separate target directory, no Rust pin
  bump.
- No forced reproduction on a GitHub runner, and no stress loop.
- No page-cache flush off CI.

## Implementation Approach

Build from the domain outwards, each phase red first and mergeable alone:

1. The signature as a pure value object, pinned against real cargo on
   macOS.
2. A harness rule that lets a repeated job upload per-leg diagnostics, so
   step 3 cannot break the experiments.
3. Evidence on the signature, wired into the two dev builds and uploaded by
   the three jobs, still failing the task as today.
4. The single retry after the evidence, with the deterministic end-to-end
   tests.
5. The records: the work item's Technical Notes and the post-merge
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
    r"`(?P<path>[^`]*/build/(?P<unit>[^/`]+)-[0-9a-f]+/build-script-build)` "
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
                cls(package=exited["unit"], path=Path(exited["path"]))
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

Fixture text: the failed run's error block with real absolute paths in
place of `…`.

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
`None`. An autouse fixture in the module removes `GITHUB_ACTIONS` and
points `RUNNER_TEMP` at `tmp_path`, so nothing reaches the job's real
annotations file or evidence directory.

Shared helpers in the module:

- `inject_unexecutable_build_script(target) -> bytes` finds the one
  `debug/build/probe-*/build-script-build`, keeps its bytes, and overwrites
  it in place with as many zero bytes (same inode, same mode).
- `restore_build_script(target, original)` writes the kept bytes to a new
  file beside it and renames it over `build-script-build`, so the kernel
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

- [ ] The new unit tests fail before the module exists, then pass:
      `mise run test:unit:tasks --filter unexecutable_build_script`
- [ ] The fidelity tests pass on macOS:
      `mise run test:integration:tasks --filter unexecutable`
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] The fidelity test's captured stderr shows the doubled-path message
      for the injected file.

---

## Phase 2: Let a Repeated Job Upload Its Own Diagnostics

### Overview

Keep the harness's rule that a job handing off artefacts cannot repeat, and
carve out one form: an `actions/upload-artifact` step whose name is unique
to each matrix leg and attempt. Such a step hands nothing to another job
and cannot collide across repetitions.

### Changes Required:

#### 1. The rule

**File**: `tasks/ci_experiment/artifacts.py` (new, beside `job_token.py`
and `cache_actions.py`)

```python
UPLOAD_ARTIFACT_ACTION = "actions/upload-artifact"
NAMES_UNIQUE_TO_A_LEG_AND_ATTEMPT = (
    "${{ strategy.job-index }}",
    "${{ github.run_attempt }}",
)


def uploads_under_a_name_unique_to_its_leg_and_attempt(step: Step) -> bool: ...


def hands_off_an_artifact(step: Step) -> bool:
    return ARTIFACT in (step.action or "") and not (
        uploads_under_a_name_unique_to_its_leg_and_attempt(step)
    )
```

The name check asks whether `normalised(step.inputs.get("name"))`
contains both normalised expressions, so extra runs of whitespace inside
`${{ }}` do not matter. `normalised` keeps its meaning.
`normalised` moves from `job_token.py` to a shared spot in the package
that both modules import. `_why_it_cannot_repeat_alone` in `generator.py`
calls `hands_off_an_artifact`. Any other artefact action, such as
`actions/upload-pages-artifact`, stays refused.

#### 2. Tests (red first)

**File**: `tests/unit/tasks/ci_experiment/test_generator.py`

- `test_a_job_uploading_an_artifact_named_per_leg_and_attempt_can_repeat`:
  a copy of `main` with such a step added to `test-integration` keeps the
  job in `supported_job_ids`, and the generated workflow keeps the step
  unchanged.
- `test_the_per_leg_name_check_ignores_extra_whitespace_inside_expressions`
  (doubled spaces and a tab, never removed spaces).
- `test_an_upload_not_named_per_leg_and_attempt_cannot_repeat`,
  parametrised over: a fixed name, job index only, attempt only, and no
  name.
- `test_a_job_downloading_an_artifact_cannot_repeat`.
- `test_a_job_using_another_artifact_action_cannot_repeat`
  (`actions/upload-pages-artifact`).
- The existing `STRUCTURAL_REASON` keeps `assemble-runtime` refused, and
  `test_the_supported_jobs_are_those_with_no_upstream_or_hand_off` still
  passes.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail first, then pass:
      `mise run test:unit:tasks --filter test_generator`
- [ ] Every experiment-harness test passes:
      `mise run test:unit:tasks --filter ci_experiment`
- [ ] `mise run build-system:check` exits 0

#### Manual Verification:

- [ ] None.

---

## Phase 3: Capture the Evidence When a Dev Build's Build Script Cannot Execute

### Overview

On the signature, take the evidence, write the report, print and annotate
it, and fail exactly as today. Every job that runs a dev build uploads the
reports. This phase changes no outcome; it makes the next occurrence
informative.

### Changes Required:

#### 1. The evidence

**File**: `tasks/shared/build_script_evidence.py` (new)

```python
EVIDENCE_DIRECTORY_NAME = "unexecutable-build-scripts"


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
class FileEvidence:
    path: Path
    status: os.stat_result | None
    tools: tuple[ToolOutput, ...]


@dataclasses.dataclass(frozen=True)
class Snapshot:
    files: tuple[FileEvidence, ...]


def take_snapshot(script: Path, *, timeout_seconds: float = 10) -> Snapshot: ...


def render_report(
    script: UnexecutableBuildScript,
    first: Snapshot,
    flush: Flush,
    second: Snapshot | None,
) -> str: ...


def write_report(directory: Path, script: UnexecutableBuildScript, report: str) -> Path | None: ...


def evidence_directory(environ: Mapping[str, str]) -> Path: ...
```

- `take_snapshot` covers `build-script-build` and every file in the same
  directory that shares its inode: the original cargo hard-links it from,
  never the `.d` dep-info file beside them. For each it keeps the
  `os.stat_result` (size, inode, link count, mode, mtime, ctime and, where
  the platform has it, birth time) and runs `xxd -l 64`, `file`,
  `otool -h` and `shasum -a 256`, each with the timeout, decoding output
  with `errors="replace"`. A failed stat (any `OSError`) gives status
  `None` with the error's name. `subprocess.TimeoutExpired` gives
  `TIMED_OUT`; a missing executable gives `UNAVAILABLE`; any other
  `OSError` when launching (a tool that is not executable, or one that
  itself reads back as zeros and fails with `ENOEXEC`) and any non-zero
  exit give `FAILED`, with the error or stderr. These are the only errors
  it catches, and together they cover everything the operating system can
  raise here.
- `render_report` is pure: the package and path, the first snapshot, the
  flush's outcome and duration, and the second snapshot if there is one.
- `write_report` creates the directory, writes
  `<package>-<UTC timestamp to the microsecond>-<pid>.txt` with exclusive
  create, adding a counter on a clash, and returns its path. On `OSError`
  it prints the report to stderr and returns `None`.
- `evidence_directory` is `$RUNNER_TEMP/unexecutable-build-scripts` on a
  runner and `CLI_TARGET_DIR / EVIDENCE_DIRECTORY_NAME` otherwise. That
  directory is the repository's, not cargo's: cargo neither reads nor
  writes it.

#### 1a. The page cache

**File**: `tasks/shared/page_cache.py` (new)

```python
class FlushOutcome(StrEnum):
    FLUSHED = "flushed"
    NOT_ON_CI = "not on CI"
    UNAVAILABLE = "unavailable"
    REFUSED = "refused"


@dataclasses.dataclass(frozen=True)
class Flush:
    outcome: FlushOutcome
    seconds: float


class PageCacheFlush(Protocol):
    def flush(self) -> Flush: ...


@dataclasses.dataclass(frozen=True)
class PurgePageCache:
    on_ci: bool
    purge: Path = Path("/usr/sbin/purge")
    timeout_seconds: float = 120

    def flush(self) -> Flush: ...
```

`PurgePageCache.flush` returns `NOT_ON_CI` unless `on_ci`;
`UNAVAILABLE` when `purge` does not exist; otherwise it runs
`sudo -n <purge>` with the timeout: `FLUSHED` on exit 0, `REFUSED` on any
other exit, a timeout or any `OSError` launching `sudo`. It records how
long the purge took.

#### 2. The sequence on the signature

**File**: `tasks/shared/build_script_retry.py` (new)

```python
@dataclasses.dataclass(frozen=True)
class Evidence:
    report: Path | None
    flush: Flush


class Recovery(Protocol):
    annotations: Path | None

    def gather_evidence(self, script: UnexecutableBuildScript) -> Evidence: ...


@dataclasses.dataclass(frozen=True)
class BuildScriptRecovery:
    page_cache: PageCacheFlush
    evidence: Path
    annotations: Path | None

    @classmethod
    def for_environment(cls, environ: Mapping[str, str]) -> Recovery: ...

    def gather_evidence(self, script: UnexecutableBuildScript) -> Evidence: ...


def run_cargo_retrying_an_unexecutable_build_script(
    context: Context,
    command: CargoCommand,
    *,
    recovery: Recovery | None = None,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    pty: bool = False,
    hide: bool | str | None = None,
    guard: CacheGuard | None = None,
) -> Result:
    result = run_cargo(
        context,
        command,
        environment=environment,
        cwd=cwd,
        pty=pty,
        hide=hide,
        guard=guard,
        warn=True,
    )
    if result.ok:
        return result
    script = UnexecutableBuildScript.reported_in(result.stderr)
    if script is not None:
        recovery = recovery or BuildScriptRecovery.for_environment(os.environ)
        _report_the_failure(recovery, script, recovery.gather_evidence(script))
    raise UnexpectedExit(result)
```

- `for_environment` builds a `PurgePageCache` whose `on_ci` is
  `environ.get("GITHUB_ACTIONS") == "true"`, `evidence_directory(environ)` and `annotations_file(environ)`, so a
  developer's machine is never purged, even with cached sudo credentials.
- `gather_evidence` runs the sequence in order: snapshot, flush, a second
  snapshot only when `FLUSHED`, render, write. Each step is total, and the
  sequence also catches `OSError` at its edge as a last line, recording
  the stage that failed, so it never raises.
- `_report_the_failure` prints one line to stderr ("build script of
  <package> could not execute; evidence: <report or 'printed above'>;
  page cache: <outcome>") and raises a warning annotation titled "Build
  script could not execute" with the same facts. The annotation catches
  `OSError` and falls back to the printed line alone.
- The keyword options mirror `run_cargo`'s, typed the same, and pass
  straight through. `warn` is deliberately absent; the call decides it.

**File**: `tasks/build.py`
**Changes**: `server_dev` and `cli_dev` call
`run_cargo_retrying_an_unexecutable_build_script` in place of `run_cargo`.
No other task changes.

#### 3. The uploads

**File**: `.github/workflows/main.yml`
**Changes**: in `test-integration`, `test-e2e` and
`test-visual-regression`, between the step that runs the tests and "Raise
the job's annotations":

```yaml
      - name: Upload the evidence of any unexecutable build script
        if: always()
        continue-on-error: true
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2
        with:
          name: unexecutable-build-scripts-${{ github.job }}-${{ strategy.job-index }}-${{ github.run_attempt }}
          path: ${{ runner.temp }}/unexecutable-build-scripts
          if-no-files-found: ignore
          retention-days: 90
```

#### 4. Tests (red first)

**File**: `tests/unit/tasks/conftest.py`
**Changes**: the autouse `outside_a_ci_cache_job` fixture also removes
`GITHUB_ACTIONS`. A new autouse fixture, `no_real_build_script_recovery`,
replaces `BuildScriptRecovery.for_environment` with a factory returning a
`RecordingRecovery` double that satisfies `Recovery` (records the scripts
it was asked about and returns a fixed `Evidence`), and yields it, so
task-level tests never run real tools or a purge. A marker lets a test opt
out.

**File**: `tests/unit/tasks/recording_context.py`
**Changes**: add `RecordingContext.replaying(*results)`, built on the
`successive` idiom, which fails loudly when called more often than it has
results. The existing constructor is unchanged.

**File**: `tests/unit/tasks/shared/test_build_script_evidence.py` (new)

Tool stubs first on `PATH` print known output and record their argv, so
the tests pin structure and arguments on both operating systems.

- `test_a_snapshot_covers_the_script_and_its_linked_original`: same inode,
  link count 2, and each tool given its expected arguments (`-l 64`,
  `-h`, `-a 256`).
- `test_a_missing_tool_is_unavailable`, `test_a_failing_tool_is_failed_with_its_stderr`,
  `test_a_tool_that_overruns_is_timed_out` (a stub that blocks reading a
  fifo nobody writes, with a timeout of a fraction of a second, so no
  sleep).
- `test_a_vanished_script_is_recorded_as_missing`.
- `test_a_tool_that_cannot_be_launched_is_failed` (a stub without the
  executable bit, and a stub of zero bytes).
- `test_undecodable_tool_output_is_kept_with_replacements`.
- `test_the_dep_info_file_beside_the_script_is_left_out`.
- `test_the_report_names_the_flush_outcome_and_holds_a_second_snapshot_only_when_flushed`
  (render over values, parametrised over the outcomes).
- `test_a_report_is_written_into_a_directory_it_creates`.
- `test_two_reports_in_one_process_never_overwrite_each_other`.
- `test_a_report_that_cannot_be_written_is_printed_instead`.
**File**: `tests/unit/tasks/shared/test_page_cache.py` (new)

- `test_the_flush_is_not_attempted_off_ci`, `…_unavailable_without_purge`,
  `…_refused_when_sudo_fails`, `…_refused_when_sudo_cannot_be_launched`,
  `…_refused_when_purge_overruns`, `…_flushed_when_purge_succeeds`: over a
  stub `purge` and a stub `sudo` whose argv must start `-n`.
- `test_the_evidence_goes_under_the_runners_temp_on_a_runner_and_cli_target_locally`.

**File**: `tests/unit/tasks/shared/test_build_script_retry.py` (new)

- `test_gathering_evidence_snapshots_flushes_and_snapshots_again_in_order`:
  a recording flush and snapshot order.
- `test_a_build_that_succeeds_gathers_nothing`.
- `test_a_build_failing_on_the_signature_gathers_evidence_reports_it_and_fails`:
  one cargo call, one recorded script, one stderr line and one annotation
  naming the report and the flush outcome, then `UnexpectedExit` with
  cargo's result.
- `test_a_build_failing_otherwise_gathers_nothing_and_fails`
  (parametrised over Phase 1's near misses).
- `test_an_annotation_that_cannot_be_written_still_fails_with_cargos_result`.
- `test_the_options_reach_run_cargo` (environment, cwd, guard, hide).
- `test_evidence_that_raises_still_fails_with_cargos_result`: a recovery
  whose snapshot step raises `OSError` is caught at the edge of
  `gather_evidence`, which then reports it as unavailable.
- `test_the_recovery_for_the_environment_purges_only_on_ci`: calls the
  real `for_environment` (the test opts out of the autouse double) with no
  `GITHUB_ACTIONS`, with `"false"` and with `"true"`, asserting `on_ci` and
  that the evidence and annotations paths match `evidence_directory` and
  `annotations_file`.

**File**: `tests/unit/tasks/test_build.py`

- `test_the_dev_builds_gather_evidence_of_an_unexecutable_build_script`:
  `server_dev` and `cli_dev` over a replaying context; the
  `RecordingRecovery` saw the script.
- `test_release_builds_gather_no_evidence_of_an_unexecutable_build_script`:
  `server_release` over the same context makes one call and raises, and
  the recovery saw nothing.
- `test_only_the_dev_builds_retry_an_unexecutable_build_script`: a source
  scan of `tasks/` finds the retrying call referred to by exactly
  `server_dev` and `cli_dev`.

**File**: `tests/unit/tasks/test_build_script_evidence_workflow.py` (new)

- `test_every_job_running_a_dev_build_uploads_the_evidence`: for each job
  whose `mise run` steps reach `build:server:dev` or `build:cli:dev`
  (found through `mise_task_graph.tasks_run_by_step`), an upload step
  follows the test step, runs `if: always()` with
  `continue-on-error: true`, uploads `${{ runner.temp }}/` plus
  `EVIDENCE_DIRECTORY_NAME`, ignores an empty directory, is named per leg
  and attempt, and precedes "Raise the job's annotations". The set found is
  exactly `test-integration`, `test-e2e` and `test-visual-regression`.
- `test_the_jobs_running_a_dev_build_can_still_be_repeated`.

### Success Criteria:

#### Automated Verification:

- [ ] Each new test fails first, then passes:
      `mise run test:unit:tasks --filter "evidence or page_cache or retry or test_build"`
- [ ] `tests/unit/tasks/test_rust_cache_workflow.py` still finds the guard
      behind `build:server:dev` and `build:cli:dev`:
      `mise run test:unit:tasks --filter test_rust_cache_workflow`
- [ ] `mise run check` exits 0

#### Manual Verification:

- [ ] On a pull-request run, the three jobs succeed with no evidence
      artefact and no new log lines or annotations.

---

## Phase 4: Retry the Dev Build Once on the Signature

### Overview

After the evidence, run the same cargo command once more. A second result
of any kind is final.

### Changes Required:

#### 1. The retry

**File**: `tasks/shared/build_script_retry.py`

```python
def run_cargo_retrying_an_unexecutable_build_script(
    context: Context,
    command: CargoCommand,
    *,
    recovery: Recovery | None = None,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    pty: bool = False,
    hide: bool | str | None = None,
    guard: CacheGuard | None = None,
) -> Result:
    def attempt(*, warn: bool) -> Result:
        return run_cargo(
            context,
            command,
            environment=environment,
            cwd=cwd,
            pty=pty,
            hide=hide,
            guard=guard,
            warn=warn,
        )

    result = attempt(warn=True)
    if result.ok:
        return result
    script = UnexecutableBuildScript.reported_in(result.stderr)
    if script is None:
        raise UnexpectedExit(result)
    recovery = recovery or BuildScriptRecovery.for_environment(os.environ)
    _announce_the_retry(recovery, script, recovery.gather_evidence(script))
    return attempt(warn=False)
```

The stderr line and the annotation now say "Retried a build whose build
script could not execute", with the package, the path, the report and the
flush outcome. The retry reruns the same file, which cargo still holds
fresh, so it can succeed only if the bytes now read back as an executable;
the flush between the attempts is what makes that likely for the defect
the research found. If the damage is on disk, the second attempt fails
with the same signature and the task fails, with the evidence.

#### 2. Unit tests (red first)

**File**: `tests/unit/tasks/shared/test_build_script_retry.py`

- `test_a_build_failing_on_the_signature_is_retried_once_and_succeeds`:
  two identical cargo argvs, one recorded script, one stderr line and one
  annotation titled "Retried a build whose build script could not execute"
  naming the package, path, report and flush outcome.
- `test_a_retry_that_fails_again_on_the_signature_fails`: exactly two
  calls, one recorded script, one annotation, `UnexpectedExit` carrying the
  second result.
- `test_a_retry_that_fails_otherwise_fails`: the same with a compile error
  the second time.
- `test_a_build_failing_otherwise_is_never_retried` (parametrised): one
  call.
- `test_the_cache_guard_inspects_both_attempts`.
- `test_evidence_that_cannot_be_written_still_gives_exactly_one_retry`.
- `test_evidence_that_raises_still_gives_exactly_one_retry`.
- Phase 3's "gathers evidence … and fails" test becomes the retry form.

**File**: `tests/unit/tasks/test_build.py`

- `test_the_dev_builds_retry_an_unexecutable_build_script_once`.
- `test_release_builds_never_retry`: `server_release` over a context that
  replays the signature makes one call and raises.

#### 3. The deterministic test against real cargo (red first)

**File**: `tests/integration/tasks/test_unexecutable_build_script.py`

Phase 1's probe crate, injection and restore, with a counting `Context`
subclass and a `BuildScriptRecovery` whose evidence directory and
annotations file are in `tmp_path` and whose page cache is a double. No
sleeps and no wall-clock waits: each step follows the last.

- `test_a_build_script_that_reads_back_valid_after_the_flush_is_retried_and_runs`:
  the double's `flush` calls `restore_build_script` and returns
  `FLUSHED`, modelling zeros that a purge clears. The call returns a
  successful result after exactly two cargo runs; its stdout has the
  probe's `build-script-executed` message and its stderr the probe's
  warning; the one report shows zeros in the first snapshot and a Mach-O
  header in the second; the annotations file holds the retry warning.
- `test_a_build_script_still_invalid_after_the_flush_fails_after_one_retry`:
  the double returns `FLUSHED` and changes nothing. `UnexpectedExit` after
  exactly two runs, with the signature in its stderr.
- `test_a_build_script_that_exits_126_itself_is_never_retried`: the
  probe's `build.rs` calls `std::process::exit(126)`. One run, no report,
  no annotation.
- `test_a_build_script_that_fails_to_compile_is_never_retried`. One run,
  no report, no annotation.

On the baseline (before this phase), the first test fails on its
behavioural assertion: the call raises after one run. Record that output
in the work item's Technical Notes.

#### 4. Documentation

**File**: `tasks/README.md`
**Changes**:

- Under "Compiling cargo calls", one sentence: the dev builds wrap
  `run_cargo` in `run_cargo_retrying_an_unexecutable_build_script`, and
  `test_build.py` holds every other task to `run_cargo`.
- Under "Debug builds for the test lanes", one paragraph: the retry runs
  once, only when a build script fails with exit status 126 and the shell's
  "cannot execute binary file" message for that file; before it, the task
  writes an evidence report that the three jobs upload, and on CI flushes
  the page cache; release builds never retry. How to find occurrences: the
  artefacts named `unexecutable-build-scripts-*` and the annotation title.

**File**: `tasks/CLAUDE.md`
**Changes**: extend the `run_cargo` bullet with the same one-sentence
exception for the dev builds.

### Success Criteria:

#### Automated Verification:

- [ ] The new unit tests fail first, then pass:
      `mise run test:unit:tasks --filter "retry or test_build"`
- [ ] The deterministic tests fail first (one run, then raise), then pass,
      on macOS: `mise run test:integration:tasks --filter unexecutable`
- [ ] `mise run check` exits 0
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] On the pull request's macOS `test-integration` leg, the test report
      lists the deterministic tests as passed, not skipped, and the job
      shows no retry annotation; record the run ID.
- [ ] The `tasks` lane on macOS takes no measurably longer than on `main`.

---

## Phase 5: Record the Attribution and the Observation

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
  occurrence's run ID with its evidence artefact and what the bytes showed
  before and after the flush.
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
- Evidence: snapshot values, tool outcomes (ran, failed, unavailable,
  timed out), a vanished file, rendering per flush outcome, writing,
  collision, unwritable directory, and the flush's gate, argv and outcomes.
- The retrying call: success, signature then success, signature twice,
  signature then another failure, another failure alone, the guard on both
  attempts, failures to write evidence or annotations, option pass-through.
- Tasks: dev builds use the retry; release builds and every other task do
  not.
- The workflow: the upload step's shape and position in every job that
  runs a dev build, and those jobs still repeatable.

### Integration Tests:

- macOS, real cargo, probe crate: signature fidelity; a restored script
  runs; retry succeeds when the flush clears the injected zeros; fails
  after one retry when it does not; never retries a script that exits 126
  itself or fails to compile.

### Manual Testing Steps:

1. On a Mac, run `mise run test:integration:tasks --filter unexecutable`
   and read one evidence report the tests leave in `tmp_path`.
2. Confirm a pull-request run of the three jobs uploads nothing and
   annotates nothing new.

## Performance Considerations

The normal path adds one stderr scan per failed dev build and nothing per
successful one. Each upload step finds no files and finishes in about a
second. The probe crate's builds take a few seconds in the macOS `tasks`
lane. On an occurrence, the purge flushes the whole runner's page cache
and may slow concurrent lanes for some seconds; the report records how long
it took.

## Migration Notes

None. Removing the retry later is a two-line change in `tasks/build.py`.

## References

- Work item: `meta/work/drafts/draft-0j2f3y-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos.md`
- Review: `meta/reviews/work/draft-0j2f3y-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos-review-1.md`
- Research: `meta/research/codebase/2026-12-26-draft-0j2f3y-macos-build-script-exit-126.md`
- Evidence: `meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`
- `tasks/shared/cargo.py:85-148`, `tasks/build.py:295-333`,
  `tasks/ci_experiment/generator.py:260-267`,
  `tasks/ci_experiment/job_token.py:33`,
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
- **Enforced at**: `tasks/shared/unexecutable_build_script.py` —
  `UnexecutableBuildScript.reported_in`; `tasks/shared/build_script_retry.py` —
  `run_cargo_retrying_an_unexecutable_build_script`
- **Pinned by**: `test_unexecutable_build_script.py`,
  `test_build_script_retry.py`, the integration tests

### D3: Only the two dev builds retry, in every job that runs them

- **Decided in**: coordinator guidance (do not change the release path)
- **Status**: active
- **Alternatives**:
  - put the retry inside `run_cargo` for every build;
  - retry `build:server:dev` alone;
  - retry only in `test-integration`.
- **Why**: the dev builds are where workspace build scripts are linked and
  run in every job that tests. `build:cli:dev` has the same exposure and
  takes the protection with one changed call. Making the retry depend on
  the job would add a job-awareness the tasks do not have; instead every
  job that runs a dev build uploads the evidence. Release builds keep
  failing hard.
- **Cost**: pytest-side builds (`build_shim()`, `build_launcher()`) and the
  visualiser lane's `cargo test` stay unprotected.
- **Enforced at**: `tasks/build.py` — `server_dev`, `cli_dev`
- **Pinned by**: `test_only_the_dev_builds_retry_an_unexecutable_build_script`,
  `test_release_builds_never_retry`,
  `test_every_job_running_a_dev_build_uploads_the_evidence`

### D4: Flush the page cache between attempts on CI; never alter cargo's outputs

- **Decided in**: planning
- **Status**: active
- **Alternatives**:
  - delete the build script or `cargo clean -p` the package so cargo
    relinks;
  - retry with no flush;
  - flush locally too.
- **Why**: changing cargo's outputs outside its lock would create the very
  race the research ruled out, and `cargo clean` would discard work a
  concurrent build may be using. The upstream reports clear the zeros with
  `purge`. The flush is part of the retry's sequence, explicit in
  `gather_evidence`, so it cannot silently disappear with the evidence.
  It runs only where `GITHUB_ACTIONS` is `true`, so a developer's machine
  is never purged with cached sudo credentials.
- **Cost**: damage that is on disk, not in the page cache, still fails
  after the retry. A purge flushes the whole runner's cache and can slow
  concurrent lanes for some seconds. Locally the retry runs without a
  flush.
- **Enforced at**: `tasks/shared/page_cache.py` — `PurgePageCache`;
  `tasks/shared/build_script_retry.py` —
  `BuildScriptRecovery.for_environment`, `BuildScriptRecovery.gather_evidence`
- **Pinned by**: `test_page_cache.py::test_the_flush_*`,
  `test_the_recovery_for_the_environment_purges_only_on_ci`,
  `test_gathering_evidence_snapshots_flushes_and_snapshots_again_in_order`,
  `test_a_build_script_still_invalid_after_the_flush_fails_after_one_retry`

### D5: Gate on the signature, not the operating system

- **Decided in**: planning
- **Status**: active
- **Alternatives**: retry on macOS only.
- **Why**: the signature is specific to the shell's `ENOEXEC` fallback on
  that file. On Linux the same failure would print other text and not be
  retried; an OS check would add a branch without adding safety.
- **Cost**: none known; D9 treats a Linux occurrence as a reason to
  revisit.
- **Enforced at**: `run_cargo_retrying_an_unexecutable_build_script`
- **Pinned by**: the unit tests, which run on both OSes

### D6: Refine the harness's artefact rule rather than drop the uploads

- **Decided in**: planning, on finding that any artefact step makes a job
  unrepeatable
- **Status**: active
- **Alternatives**:
  - print the evidence to the log only;
  - have the generator strip the upload steps from experiments.
- **Why**: most macOS jobs run as experiment repetitions, so that is where
  evidence is likeliest to appear. An `actions/upload-artifact` step named
  per matrix leg and attempt hands nothing to another job and cannot
  collide. Every other artefact action stays refused.
- **Cost**: a small change to the experiment harness.
- **Enforced at**: `tasks/ci_experiment/artifacts.py` —
  `hands_off_an_artifact`
- **Pinned by**: `test_generator.py::test_a_job_uploading_an_artifact_named_per_leg_and_attempt_can_repeat`,
  `::test_an_upload_not_named_per_leg_and_attempt_cannot_repeat`,
  `::test_a_job_using_another_artifact_action_cannot_repeat`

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
- **Enforced at**: `tests/integration/tasks/test_unexecutable_build_script.py`
- **Pinned by**: itself

### D8: Evidence and retry never fail anything themselves

- **Decided in**: planning
- **Status**: active
- **Alternatives**: let a failure to capture evidence fail the build.
- **Why**: the evidence exists to explain a failure, so it must never
  replace cargo's result or decide whether the retry happens. Snapshots,
  the flush, the report, the annotation and the upload step each fall back
  to something weaker (a recorded outcome, the printed report, the printed
  line, `continue-on-error`).
- **Cost**: an occurrence whose evidence could not be written leaves only
  the job log.
- **Enforced at**: `build_script_evidence.py`, `build_script_retry.py`,
  the upload steps
- **Pinned by**: `test_a_report_that_cannot_be_written_is_printed_instead`,
  `test_a_tool_that_cannot_be_launched_is_failed`,
  `test_evidence_that_raises_still_gives_exactly_one_retry`,
  `test_an_annotation_that_cannot_be_written_still_fails_with_cargos_result`,
  `test_evidence_that_cannot_be_written_still_gives_exactly_one_retry`,
  `test_every_job_running_a_dev_build_uploads_the_evidence`

### D9: When to revisit the retry

- **Decided in**: planning
- **Status**: active
- **Alternatives**: keep the retry indefinitely.
- **Why**: a recovered occurrence is a green job with a warning, so the
  retry could hide a wrong attribution. Any of these sends the item back
  to the parent's owner to remove or rethink the retry: an occurrence on
  Linux; an occurrence whose evidence shows the damage persisting after
  the flush; the signature on both attempts in one job; or more than three
  recovered occurrences in any 30 days. Occurrences are found by the
  artefact name prefix `unexecutable-build-scripts-` and the annotation
  title.
- **Cost**: someone has to look; Phase 5 makes that part of closing the
  item.
- **Enforced at**: the work item's Technical Notes
- **Pinned by**: none

### D10: No tooling gate

- **Decided in**: planning, per the work item's Dependencies
- **Status**: active
- **Alternatives**: route the change through the experiment harness.
- **Why**: a job that never hits the signature runs the same builds; each
  upload step adds about a second and the probe tests a few seconds.
- **Cost**: none, unless the lane's duration grows measurably, which
  Phase 4 checks.
- **Enforced at**: Phase 4's manual check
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
  Blocking the save would add workflow logic for a case not yet seen.
- **Cost**: a damaged entry could cost some failed jobs before it is
  replaced.
- **Enforced at**: none
- **Pinned by**: none
