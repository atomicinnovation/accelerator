---
type: "codebase-research"
id: "2026-12-29-PP-1104-invoke-streamed-output-decoding"
title: "How invoke decodes a command's streamed output, and how tasks/ wires invoke"
date: "2026-12-29T17:22:32+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1104"
parent: "work-item:PP-1104"
topic: "How invoke decodes a command's streamed output, and how tasks/ wires invoke"
tags: ["research", "codebase", "build-system", "invoke", "ci"]
revision: "586a8e187f95253ab7ff6c768e1de6171751063b"
repository: "accelerator"
last_updated: "2026-12-29T17:22:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How invoke decodes a command's streamed output, and how tasks/ wires invoke

**Date**: 2026-12-29T17:22:32+00:00
**Author**: Toby Clemson
**Git Commit**: 586a8e187f95253ab7ff6c768e1de6171751063b
**Branch**: stream-decode workspace, on `main@origin` (c5a37b17)
**Repository**: accelerator

## Research Question

For PP-1104: how does invoke's `Runner` decode streamed output per read? How
does `tasks/` wire invoke (`tasks/__init__.py` `ns`, `Context`, `Program`)?
Which existing test patterns cover invoke runners and contexts in
`tests/unit/tasks`? And what are the `notices.py` and `runner_reports.py`
workarounds, and what tests cover them?

## Summary

- **Where the split happens.** Invoke 3.0.3 reads each output stream in
  `read_chunk_size = 1000` byte reads and decodes every read on its own. The
  decoded pieces feed three things: the streamed echo, the capture buffer
  behind `result.stdout`/`result.stderr`, and the watchers. A character that
  straddles a read therefore becomes U+FFFD in all three.
- **Reproduced.** The defect shows locally with no pty and with a real pty
  (`pty=True, fallback=False`).
- **Mise is not the cause.** Two probes through `mise run`, one with
  `--output prefix` and one running two tasks in parallel, carried 280 KB of
  split-prone output with no U+FFFD.
- **A one-place fix works.** A `Local` subclass whose `read_proc_output`
  keeps one incremental decoder per call, flushed with `final=True` at end of
  stream, decodes the boundary input whole. Registered through
  `Collection.configure({"runners": {"local": ...}})`, it reaches the
  `Context` that invoke builds.
- **Nothing in `tasks/` gets in the way.** No module subclasses an invoke
  class, calls `invoke.run`, or builds its own `Context`. The root collection
  has no `configure` call yet.
- **Tests that build `Context()` directly keep invoke's stock `Local`.** That
  covers both the existing tests and new ones. A test that needs the
  namespace's runner has to load `tasks.ns.configuration()` into its
  `Config`, or run a task through invoke's `Program`.

## Detailed Findings

### Invoke's read and decode path (invoke 3.0.3, `.venv/lib/python3.14/site-packages/invoke/`)

- `runners.py:75` sets `Runner.read_chunk_size = 1000`, and `runners.py:109`
  copies it onto the instance.
- The defect is in `runners.py:697-728`, `Runner.read_proc_output(reader)`.
  It loops on `data = reader(self.read_chunk_size)`, stops on falsy data, and
  yields `self.decode(data)` for each read.
- `runners.py:1037-1045`, `Runner.decode`, returns
  `data.decode(self.encoding, "replace")` and keeps no state.
- `runners.py:750-772`, `Runner._handle_output`, consumes each decoded piece
  in this order:
  1. It calls `write_our_output(stream=output, string=data)` when not hidden.
  2. It appends to the capture buffer (`buffer_`).
  3. It calls `self.respond(buffer_)` for watchers.
- `handle_stdout` (`:774`) and `handle_stderr` (`:797`) each run
  `_handle_output` in their own thread, with `read_proc_stdout` and
  `read_proc_stderr` respectively. Each call of `read_proc_output` therefore
  serves exactly one stream, so a decoder created inside the call keeps
  stdout and stderr apart.
- `runners.py:602` builds `stdout = "".join(self.stdout)` for the `Result`,
  so captured output is the concatenation of the already-damaged pieces.
- Under a pty, `Local.read_proc_stdout` (`runners.py:1269-1294`) reads
  `os.read(self.parent_fd, n)` and turns a Linux I/O `OSError` into `None`
  (end of output). Stderr is merged into the pty and `read_proc_stderr` is
  never called. `Local.should_use_pty` (`runners.py:1256-1267`) falls back to
  a pipe, with a warning, when `sys.stdin` has no fileno and `fallback` is
  true. That is the normal case under pytest's capture, so a pty test needs
  `fallback=False`. It also needs `in_stream=False`, so invoke does not try
  to read pytest's stdin.
- `context.py:121`: `Context.run` builds `self.config.runners.local(self)`.
  `config.py:495` sets the default `"runners": {"local": Local}`.
- `executor.py:134-140`: for each call, `Executor` loads
  `self.collection.configuration(call.called_as)` into the config at the
  collection level, then makes the context. That is how
  `ns.configure({"runners": {"local": ...}})` reaches every task run by
  `invoke <task>` (and so by `mise run <task>`).
- `Runner.handle_stdin` (`runners.py:~840-850`) decodes bytes read from the
  local stdin one at a time. No task feeds multi-byte stdin, so this is out
  of scope (PP-1104).

### Probes (run by hand, scratch only)

- Boundary input: one write of `b"a" * 999 + "→".encode()`.
- Stock `Context().run(..., hide=True)` gives `'a���'` at the
  end of `result.stdout`. `pty=True` alone silently falls back. With
  `pty=True, fallback=False, in_stream=False` (stdin from `/dev/null`), the
  result is the same `'a���'`.
- A `Local` subclass that keeps
  `codecs.getincrementaldecoder(self.encoding)("replace")` per
  `read_proc_output` call yields `'aaa→'` when registered via
  `Collection().configure({"runners": {"local": Subclass}})`, with the
  collection's `configuration()` loaded into a `Config`.
- `b"\xe2\x86".decode("utf-8", "replace")` is a single `'�'`. The
  incremental decoder fed `b"a\xe2"`, then `b"\x86"`, then flushed with
  `final=True`, gives `'a�'`. Both agree on a truncated tail.
- Mise: a task printing about 400 lines that each end `→✓`, plus one 200 KB
  line of `y*997 + →` repeats, was run through `mise run --output prefix`
  and then through two such tasks in parallel. Both outputs held
  `EF BF BD` zero times.

### How `tasks/` wires invoke

- `tasks/__init__.py:30` creates the root `ns = Collection()`, and the rest
  of the file only calls `ns.add_collection(...)` (lines 30-124). There is no
  `ns.configure(...)` today. Invoke discovers `ns` when mise runs
  `invoke <task>` (`mise.toml` tasks, for example `run = "invoke
  deps.install-python"`).
- The repository has no `invoke.yaml`, `tasks.yaml` or other invoke config
  file. Nothing in `tasks/` calls `invoke.run`, builds its own `Context()`,
  or subclasses `Local`, `Runner`, `Program`, `Config`, `Executor` or
  `Collection`. The only `invoke.runners` import is `Result`, in
  `tasks/format/scripts.py:4`.
- `tasks/shared/cargo.py:56-77` defines `HumanReadableEcho(io.TextIOBase)`,
  an `out_stream` that receives invoke's decoded pieces. Its `write` splits
  on `"\n"` and keeps a `_partial`, and `finish()` flushes it. Today it sees
  the split glyphs; after the fix it sees whole characters, and its contract
  is unchanged.
- `tasks/shared/cargo.py:85-131` defines `run_cargo(...)`, which passes
  `out_stream=HumanReadableEcho` when it echoes.
- `tasks/test/unit.py:65-77`: `frontend` runs Vitest through `context.run`
  without `hide` and parses `result.stdout` with `vitest_tests_run`.
- Module naming in `tasks/shared/` uses snake_case domain nouns (`cargo.py`,
  `terminal.py`, `signals.py`, `processes.py`). `@override` from `typing`
  is the convention for overriding methods (`tasks/lint/crate_dependencies.py:126`,
  `tasks/shared/cargo.py`).

### Other per-chunk decode sites in `tasks/`

None. The chunked reads in `tasks/shared/hashing.py:12` and in
`tasks/shared/vendor/` (`fetch.py:50,133`, `nodejs.py:82`, `chromium.py:43`,
`npm.py:188`, `archive.py:207`) hash or write bytes and never decode them.
`tasks/shared/build_measurement/log_files.py:26-35`, `StampedLog.follow`,
decodes a pipe through `io.TextIOWrapper(..., errors="replace",
newline="\n")`, which decodes incrementally. Every other `.decode(...)`
decodes a buffer that has already been read in full:

- `samplers.py:117`
- `launcher_build_stamp.py:154`
- `build_script_evidence.py:184`
- `gh_api.py:52`
- `pin_guard/github_issues.py:55`
- `eval/ask_and_report/turns.py:72`
- `ci_timing/log_archive.py:37`
- `ci_timing/run_copy.py:126,292`
- `baseline_inventory.py:148`
- `calibration_file.py:211`
- `failures.py:140`

### The two workarounds and their tests

- **`tasks/notices.py`.**
  - `_run_cargo_about` (`:223-247`) and `_run_license_checker`
    (`:250-267`) run with `warn=True, pty=False, hide=True` and write JSON
    to a `TemporaryDirectory` file via `--output-file`/`--out`.
  - `_generated` (`:270-282`) reads the file. Its docstring blames invoke's
    1000-byte chunked decode.
  - In `tests/unit/tasks/test_notices.py:246-294`, `TestGeneratorOutput`
    uses a real `Context` subclass, `_StandInGenerator`. It `cat`s a payload
    whose `—` straddles byte 1000 into the named file, with
    `Runner.default_encoding` monkeypatched to `"ascii"`. This pins that the
    file path is read whole. It builds `Context()` directly, so it keeps the
    stock runner and is unaffected by the fix.
  - `TestGeneratorFailures` (`:225-243`) uses `MagicMock(spec=Context)`.
- **`tasks/shared/ci_timing/runner_reports.py`.**
  - `runner_report` (`:384-392`) has a docstring blaming mise for splitting a
    multi-byte glyph.
  - `_VITEST_TEST` (`:316-319`) matches the status as `\S+`, so a damaged
    glyph still matches.
  - `tests/unit/tasks/shared/ci_timing/test_runner_reports.py:46` defines
    `SPLIT_GLYPH = "\N{REPLACEMENT CHARACTER}" * 2`.
  - `TestVitestVerbose.test_a_line_whose_status_glyph_was_split_still_names_its_test`
    (`:342-410`) already pins shape-based reading with a two-U+FFFD glyph. A
    `✓` (`E2 9C 93`) split after its second byte gives two U+FFFD, and
    after its first byte gives three. Its local is named `split_by_mise`,
    which carries the same mis-attribution.

### Test patterns available for the fix

- **Real subprocess through a `Context`.**
  - `Context(Config(overrides={"run": {"in_stream": False}}))` appears in
    `tests/integration/tasks/test_unexecutable_build_script.py:69-96`,
    `tests/integration/tasks/test_release_checkout.py:58-59` and
    `tests/integration/tasks/moving_main.py:252-269`.
  - `test_notices.py` passes `in_stream=False` per call instead.
  - No existing test passes `out_stream` to a real run, or uses a real pty.
- **A task run through invoke's `Program`.**
  `tests/unit/tasks/shared/test_dev_binary_claims.py:239-262` runs
  `Program(namespace=Collection(claim)).run([...])` in a child interpreter
  (`subprocess.run([sys.executable, "-c", script], cwd=REPO_ROOT, ...)`).
- **Namespace lookups.** `tests/unit/tasks/mise_task_graph.py:36-40` and
  `tests/unit/tasks/test_workflows.py:914-918` look tasks up by name, as in
  `tasks.ns[name].body`.
- **Conftest.** `tests/unit/tasks/conftest.py` has autouse fixtures for CI
  environment variables, overlay binaries and the frontend dist. None of them
  touches subprocesses or ptys, and no test skips on a missing tty.

## Code References

- `.venv/lib/python3.14/site-packages/invoke/runners.py:75,697-728,750-772,1037-1045,1256-1294`:
  read size, the per-read decode, the output fan-out, `decode`, the pty
  fallback and pty reads.
- `.venv/lib/python3.14/site-packages/invoke/context.py:121`: the runner is
  built from `config.runners.local`.
- `.venv/lib/python3.14/site-packages/invoke/executor.py:134-140`: the
  collection configuration is loaded per call.
- `tasks/__init__.py:30`: the root `ns`.
- `tasks/notices.py:270-282`: `_generated` and its docstring.
- `tasks/shared/ci_timing/runner_reports.py:316-319,384-392`: the Vitest
  shape regex and the `runner_report` docstring.
- `tasks/shared/cargo.py:56-131`: `HumanReadableEcho` and `run_cargo`.
- `tasks/test/unit.py:65-77`: the frontend lane that parses Vitest stdout.
- `tests/unit/tasks/test_notices.py:246-294`: the straddling-payload stand-in.
- `tests/unit/tasks/shared/ci_timing/test_runner_reports.py:46,342-410`:
  `SPLIT_GLYPH` and the damaged-glyph test.
- `tests/unit/tasks/shared/test_dev_binary_claims.py:239-262`: a `Program`
  run in a child interpreter.

## Architecture Insights

- Invoke's single seam for decoding is `Runner.read_proc_output`. Echo,
  capture and watchers all consume its output, so fixing the decode there
  fixes all three and leaves `_handle_output` alone. Overriding `decode`
  instead cannot work: `decode` has no per-stream identity, and stdout and
  stderr are decoded in separate threads.
- Configuration is invoke's supported way to swap the runner
  (`runners.local`). The root collection's configuration is the natural
  single place, and it matches the item's requirement that no call site opts
  in.
- Because tests that build `Context()` keep the stock runner, the stock
  behaviour stays easy to observe. That suits the item's control criterion
  (stock `Local` shows `���`).

## Historical Context

- `meta/plans/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md` (about
  lines 825-829) records a Vitest `✓` that arrived as two U+FFFD in the
  aggregate `mise run` log and attributes it to "mise's task-prefixing
  writer". The probes above show mise passes such output intact. Vitest runs
  under invoke there, so invoke's per-read decode is the consistent
  explanation.
- `meta/validations/2026-12-20-PP-1045-ci-cpu-count-and-test-identities-validation.md`
  (about line 127) and `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`
  (about lines 1163 and 2560) carry the "read lines by shape" rule forward.
- `meta/plans/2026-08-31-PP-733-third-party-attribution-artefact.md` decided
  that the generators write to files.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` is the task-runner
  decision (mise provisions, invoke implements). No ADR covers custom invoke
  runners or configuration.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-08-31-PP-733-third-party-attribution-artefact.md`

## Open Questions

- How should a test exercise `tasks.ns`'s runner through invoke's `Program`
  without adding a permanent task? Options:
  - Add a probe task to `tasks.ns.tasks` temporarily with pytest's
    `monkeypatch.setitem`, then call `Program(namespace=tasks.ns).run([...],
    exit=False)`.
  - Run `Program` in a child interpreter over a collection that has the
    probe task and `tasks.ns`'s configuration.
  - Load `tasks.ns.configuration()` into a `Config` directly. This mirrors
    `Executor` but skips `Program`.
