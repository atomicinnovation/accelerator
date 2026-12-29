---
type: "plan"
id: "2026-12-29-PP-1104-decode-streamed-output-across-reads"
title: "Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan"
date: "2026-12-29T17:24:56+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1104"
parent: "work-item:PP-1104"
derived_from: ["codebase-research:2026-12-29-PP-1104-invoke-streamed-output-decoding"]
tags: ["build-system", "invoke", "ci"]
revision: "fbc7696aa298935ba19bb3acd1a3584eea0a127c"
repository: "accelerator"
last_updated: "2026-12-29T17:24:56+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan

## Overview

Invoke 3.0.3 decodes each 1000-byte read of a command's stdout and stderr on
its own. A multi-byte UTF-8 character that straddles two reads therefore
becomes U+FFFD in three places: the streamed output, `result.stdout`/
`result.stderr`, and the watchers. This plan adds a runner that keeps one
incremental decoder per stream and registers it once on the root task
namespace, so every task gets it. It then corrects the two docstrings that
explained the defect away.

## Current State Analysis

- `Runner.read_proc_output` (`invoke/runners.py:697-728`) yields
  `self.decode(data)` for every `reader(self.read_chunk_size)` read.
  `Runner.decode` (`:1037-1045`) is a stateless
  `data.decode(self.encoding, "replace")`. `_handle_output` (`:750-772`)
  sends each piece to the streamed output, to the capture buffer and to the
  watchers. Each stream has its own thread and its own `read_proc_output`
  call.
- `Context.run` builds `self.config.runners.local(self)` (`context.py:121`).
  `Executor` loads the collection's configuration on each call
  (`executor.py:134-140`). `tasks/__init__.py:30` builds `ns = Collection()`
  with no `configure` call, and nothing in `tasks/` builds its own `Context`,
  calls `invoke.run`, or subclasses an invoke class.
- A one-write command of 999 ASCII bytes then `→` ends `result.stdout` with
  `a���`. This happens without a pty and with a real pty
  (`pty=True, fallback=False, in_stream=False`). A `Local` subclass with an
  incremental decoder, registered through `Collection.configure`, gives `→`
  when a task runs through `Program(namespace=tasks.ns)`. Both were probed by
  hand.
- `Local.should_use_pty` (`runners.py:1256-1267`) silently falls back to a
  pipe when `sys.stdin` has no fileno, which is the case under pytest. A pty
  test therefore needs `fallback=False`, and `in_stream=False` keeps invoke
  from reading pytest's stdin.
- Workarounds:
  - The `_generated` docstring in `tasks/notices.py:270-282` blames invoke's
    1000-byte chunked decode.
  - The `runner_report` docstring in
    `tasks/shared/ci_timing/runner_reports.py:384-392` blames mise.
  - In `tests/unit/tasks/shared/ci_timing/test_runner_reports.py:356-375`,
    `test_a_line_whose_status_glyph_was_split_still_names_its_test` names its
    line `split_by_mise`.
  - Probes through `mise run --output prefix` and through parallel mise tasks
    showed that mise passes split-prone output through intact.

## Desired End State

- `context.run` from any task in `tasks.ns` decodes stdout and stderr, with
  or without a pty, with decoder state that carries across reads.
- Invalid bytes still decode to U+FFFD exactly as a whole-buffer
  `decode("utf-8", "replace")` would. A sequence left incomplete at the end of
  a stream becomes one U+FFFD.
- Tests pin the stock runner's defect beside the fix, so the boundary input
  is known to straddle a read. If a future invoke fixes the defect, those
  control tests fail and show that the runner can go.
- Neither docstring gives invoke's chunked decode or mise as a reason, and
  `runner_report`'s docstring says that log copies saved before whole
  decoding carry U+FFFD in place of split glyphs.
- Verify with `mise run test:unit:tasks`, `mise run build-system:check` and
  the bare `mise run`, then the post-merge CI log check under Manual
  Verification.

### Key Discoveries:

- The only seam is `read_proc_output`. Overriding `decode` cannot work
  because it does not know which stream it is decoding
  (`invoke/runners.py:697-728,1037-1045`).
- Pyrefly's strict preset accepts the override only with the signature
  `read_proc_output(self, reader: Callable[[int], bytes | None]) ->
  Generator[str]`. An `Iterator[str]` return is rejected as a bad override.
  Checked against the `.venv` invoke.
- Tests that build `Context()` or `Context(Config(...))` directly keep the
  stock `Local` (`tests/unit/tasks/test_notices.py:246-294`,
  `tests/integration/tasks/test_unexecutable_build_script.py:69-96`). That
  is what makes the stock control tests possible, and it leaves
  `test_notices.py`'s ASCII-locale stand-in unaffected.
- `Collection.tasks` is a mutable `Lexicon`. Pytest's
  `monkeypatch.setitem(tasks.ns.tasks, "probe", probe)` adds a probe task for
  one test and removes it afterwards. `Program(namespace=tasks.ns).run(
  ["invoke", "probe"], exit=False)` then runs it exactly as `mise run` does.
  Probed by hand.
- Module naming in `tasks/shared/` uses snake_case domain nouns, and
  overrides carry `typing.override` (`tasks/lint/crate_dependencies.py:126`).

## What We're NOT Doing

- Correcting `meta/measurements/PP-1014-baseline-inventory.md`'s damaged
  ubuntu row or any saved log copy. That correction is a separate change made
  alongside PP-1095, and it should land before or with Phase 2. See the
  work item's Dependencies.
- Editing PP-1045's merged record.
- Changing `notices.py`'s generators back to stdout. They keep writing files.
- Invoke's stdin decoding (`Runner.handle_stdin`).
- Reporting the defect upstream.
- Any change to `HumanReadableEcho` (`tasks/shared/cargo.py:56-77`). It
  receives whole characters after the fix, under the same contract.

## Implementation Approach

The work is strict red-green-refactor, in three phases that each merge on
their own, in order:

1. **Phase 1** builds the runner, driven by behaviour tests that run real
   subprocesses through a `Context` configured with it.
2. **Phase 2** makes it the namespace's runner, driven by a test that runs a
   probe task through invoke's `Program` over `tasks.ns`.
3. **Phase 3** corrects the explanations once they have become false.

The runner is named for what it guarantees, `WholeCharacterRunner`, and lives
in `tasks/shared/streamed_output.py`.

Every test runs commands through one helper module,
`tests/unit/tasks/shared/streamed_output_commands.py`. Its
`a_command_writing(stdout=b"", stderr=b"")` returns a shell command line that
runs `sys.executable -c` with a script. The script writes each payload,
given as `bytes.fromhex(...)`, in one write to its stream and flushes. The
helper's payloads include:

- `STRADDLING_ARROW = b"a" * 999 + "→".encode()`
- `TRUNCATED_ARROW = b"a" * 999 + "→".encode()[:2]`

Tests pass `encoding="utf-8"` to every `run`, so the result does not depend on
the CI runner's locale.

## Phase 1: Decode Each Stream Whole Across Reads

### Overview

Add `WholeCharacterRunner`, a `Local` whose `read_proc_output` decodes each
stream incrementally. This phase merges on its own: nothing uses the runner
yet, and its tests prove its behaviour.

### Changes Required:

#### 1. Tests, written first, one red-green cycle at a time

**File**: `tests/unit/tasks/shared/streamed_output_commands.py` (new)
**Changes**: Add `a_command_writing`, the payload constants, and two context
builders:

- `a_context_running_whole_characters()` builds
  `Context(Config(overrides={"runners": {"local": WholeCharacterRunner},
  "run": {"in_stream": False}}))`.
- `a_stock_context()` builds the same without the `runners` override.

```python
STRADDLING_ARROW = b"a" * 999 + "→".encode()
TRUNCATED_ARROW = b"a" * 999 + "→".encode()[:2]


def a_command_writing(stdout: bytes = b"", stderr: bytes = b"") -> str:
    script = (
        "import sys\n"
        f"sys.stdout.buffer.write(bytes.fromhex('{stdout.hex()}'))\n"
        "sys.stdout.flush()\n"
        f"sys.stderr.buffer.write(bytes.fromhex('{stderr.hex()}'))\n"
        "sys.stderr.flush()\n"
    )
    return shlex.join([sys.executable, "-c", script])
```

**File**: `tests/unit/tasks/shared/test_streamed_output.py` (new)
**Changes**: Add the following tests in this order. Write each one, watch it
fail, then make it pass.

1. **The first red test.** `test_a_character_split_across_two_reads_is_captured_whole`
   runs `a_command_writing(stdout=STRADDLING_ARROW)` with `hide=True` and
   asserts `result.stdout == "a" * 999 + "→"`.
   - Red, first as the import of the not-yet-existing runner fails.
   - Then the minimal step: an empty `class WholeCharacterRunner(Local)`.
     The test now fails on the real defect, with `result.stdout` ending
     `���`.
   - Green: the `read_proc_output` override below.
2. `test_a_character_split_across_two_reads_is_streamed_whole` runs the same
   command with `hide=False`, `out_stream=io.StringIO()`, and asserts the
   stream's value. This goes green on arrival, which pins the streamed path
   the fix already covers.
3. `test_a_character_split_across_two_reads_of_stderr_is_captured_whole`
   asserts `result.stderr`.
4. `test_stdout_and_stderr_each_keep_their_own_split_character` writes
   `b"a"*999+"→"` to stdout and `b"b"*999+"→"` to stderr, and asserts both
   results. Green here proves the decoder sits per stream, so a shared
   decoder would fail it.
5. `test_a_character_split_across_two_pty_reads_is_captured_whole` uses
   `pty=True, fallback=False`.
6. `test_invalid_bytes_decode_as_a_whole_buffer_decode_would` uses a
   payload of `b"a"*999 + b"\xe2" + b"A" + b"a"*2000 + b"\xff\xfe"`. It
   asserts that `result.stdout` equals `payload.decode("utf-8", "replace")`.
   This pins that replacement semantics are kept; stock invoke happens to
   agree on this input.
7. `test_a_character_cut_off_by_the_end_of_the_stream_is_one_replacement`
   is parametrised over stdout, stderr and the pty. It writes
   `TRUNCATED_ARROW` and asserts that the captured result and the
   `out_stream`/`err_stream` text both equal `"a" * 999 + "�"`.
   - Red against a decoder without the final flush: the held-back bytes are
     dropped, so the output ends at the 999 `a`.
   - Green with the flush.
8. `test_the_stock_runner_breaks_a_character_split_across_two_reads` is
   parametrised over:
   - captured stdout
   - streamed stdout
   - captured stderr
   - a pty

   Each case runs `STRADDLING_ARROW` through `a_stock_context()` and asserts
   that the observed text ends `"a���"`. A further case runs
   `TRUNCATED_ARROW` and asserts it ends `"a��"`. These pin that
   the inputs really straddle a read.

#### 2. The runner

**File**: `tasks/shared/streamed_output.py` (new)
**Changes**: The minimal code that turns the tests green.

```python
import codecs
from collections.abc import Callable, Generator
from typing import override

from invoke.runners import Local


class WholeCharacterRunner(Local):
    """Run commands locally, decoding each output stream whole across reads."""

    @override
    def read_proc_output(
        self, reader: Callable[[int], bytes | None]
    ) -> Generator[str]:
        decoder = codecs.getincrementaldecoder(self.encoding)("replace")
        while chunk := reader(self.read_chunk_size):
            yield decoder.decode(chunk)
        if tail := decoder.decode(b"", final=True):
            yield tail
```

Refactor step: keep the loop as written. It needs no comment, because the
decoder's name and `final=True` carry the intent.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests pass: `mise run test:unit:tasks --filter "streamed_output or stock_runner"`
- [ ] The whole tasks suite passes: `mise run test:unit:tasks`
- [ ] Format, lint and types pass: `mise run build-system:check`
- [ ] Before each green step, the test named for it was seen failing for the
  stated reason (the import, then `���`, then the dropped
  tail).

#### Manual Verification:

- [ ] `tasks/shared/streamed_output.py` holds no comment, and its docstring
  states the guarantee rather than the mechanism.

---

## Phase 2: Every Task Runs Commands Through the Whole-Character Runner

### Overview

Register `WholeCharacterRunner` as `runners.local` on `tasks.ns`, driven by a
test that runs a task the way `mise run` does.

### Changes Required:

#### 1. Test first

**File**: `tests/unit/tasks/test_task_namespace_runner.py` (new)
**Changes**:
`test_a_task_in_the_namespace_captures_a_split_character_whole`:

- Define an `@task` probe that runs `a_command_writing(stdout=
  STRADDLING_ARROW)` with `hide=True, in_stream=False, encoding="utf-8"` and
  records `result.stdout`.
- Add it with `monkeypatch.setitem(tasks.ns.tasks, "probe", probe)`.
- Run `Program(namespace=tasks.ns).run(["invoke", "probe"], exit=False)`.
- Assert that the recorded output ends with `"→"`.

Red: before registration the recorded output ends `���`.

#### 2. Registration

**File**: `tasks/__init__.py`
**Changes**: After `ns = Collection()`, add:

```python
ns.configure({"runners": {"local": WholeCharacterRunner}})
```

Import it from `tasks.shared.streamed_output`.

### Success Criteria:

#### Automated Verification:

- [ ] The namespace test passes: `mise run test:unit:tasks --filter "task_namespace_runner"`
- [ ] The whole tasks suite passes: `mise run test:unit:tasks`
- [ ] Format, lint and types pass: `mise run build-system:check`
- [ ] The full local CI mirror is green: `mise run`

#### Manual Verification:

- [ ] Run `mise run test:unit:frontend`. The terminal output prints Vitest's
  `✓` marks and the `→` in `.hljs-diff-deleted → var(--tk-ddel)` intact.

---

## Phase 3: Explanations Stop Blaming a Defect That No Longer Exists

### Overview

Correct the two docstrings. Make the shape-reading test name the real
provenance and cover both ways a `✓` can split.

### Changes Required:

#### 1. Test first

**File**: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`
**Changes**:

- Rename `SPLIT_GLYPH` to `GLYPH_SPLIT_AFTER_TWO_BYTES`, and add
  `GLYPH_SPLIT_AFTER_ONE_BYTE = "\N{REPLACEMENT CHARACTER}" * 3`.
- Parametrise
  `test_a_line_whose_status_glyph_was_split_still_names_its_test` over both.
- Rename its local `split_by_mise` to `saved_before_whole_decoding`.
- The existing nextest use at line 320 keeps `GLYPH_SPLIT_AFTER_TWO_BYTES`.

The three-replacement case passes on arrival, because `_VITEST_TEST` matches
the status as `\S+`. That pins the behaviour the docstring promises, so it is
a characterisation test rather than a red one.

#### 2. Docstrings

**File**: `tasks/shared/ci_timing/runner_reports.py`
**Changes**: Replace the final sentence of the `runner_report` docstring:

```python
    """Read the tests a runner names as having run, and the count it reports.

    A retried test's attempts collapse to the test; a skipped test is not
    named. A line is recognised by its shape, never by its status glyph
    alone: log copies saved before output was decoded whole across reads
    carry U+FFFD in place of a split glyph.
    """
```

**File**: `tasks/notices.py`
**Changes**: Reduce the `_generated` docstring to its summary line:

```python
    """Read a generator's JSON whole from the file it wrote."""
```

### Success Criteria:

#### Automated Verification:

- [ ] Runner report tests pass: `mise run test:unit:tasks --filter "runner_report or vitest"`
- [ ] No docstring in `tasks/` blames the split on invoke's reads or on
  mise. This search returns nothing:
  `grep -rnE "1000-byte|mise can split" tasks/`
- [ ] The full local CI mirror is green: `mise run`

#### Manual Verification:

- [ ] Find the first `main` CI run after the merge, and fetch the logs of
  both `test-unit` legs with `gh api repos/<repo>/actions/jobs/<id>/logs`.
  The `code-syntax.test.ts` line for `.hljs-diff-deleted → var(--tk-ddel)`
  must hold `E2 86 92`. This corroborates the fix; the boundary tests are the
  verification of record. Any other `EF BF BD` found goes into a new work
  item.

---

## Testing Strategy

### Unit Tests:

- Real subprocesses run through a `Context` configured with the runner,
  covering:
  - captured, streamed, stderr, both streams together, and a real pty
  - invalid bytes and a truncated tail
  - the same inputs through the stock runner, as controls
- A probe task runs through invoke's `Program` over `tasks.ns`, the way
  `mise run` runs tasks.
- `runner_report` reads both two- and three-replacement glyphs.

### Integration Tests:

- None new. The bare `mise run` exercises every lane through the registered
  runner.

### Manual Testing Steps:

1. `mise run test:unit:frontend`: the `✓` marks and the title's `→` appear
   intact.
2. After merge, check the post-merge CI log as Phase 3 describes.

## Performance Considerations

An incremental decoder adds per-read work that is negligible next to the
subprocess I/O. It holds back at most three bytes of an incomplete character
until the next read, so streamed output can arrive a few bytes later than
today. It never holds a whole line back.

## Migration Notes

None. Saved and sealed log copies stay as they are. Readers keep matching by
shape, so pre-fix copies stay readable.

## References

- Work item: `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
- Research: `meta/research/codebase/2026-12-29-PP-1104-invoke-streamed-output-decoding.md`
- Pattern for a real-subprocess `Context` in tests: `tests/integration/tasks/test_unexecutable_build_script.py:69-96`
- Pattern for running a task through `Program`: `tests/unit/tasks/shared/test_dev_binary_claims.py:239-262`
