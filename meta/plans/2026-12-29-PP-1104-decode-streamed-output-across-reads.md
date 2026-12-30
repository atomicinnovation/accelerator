---
type: "plan"
id: "2026-12-29-PP-1104-decode-streamed-output-across-reads"
title: "Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan"
date: "2026-12-29T17:24:56+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1104"
parent: "work-item:PP-1104"
derived_from: ["codebase-research:2026-12-29-PP-1104-invoke-streamed-output-decoding"]
tags: ["build-system", "invoke", "ci"]
revision: "fbc7696aa298935ba19bb3acd1a3584eea0a127c"
repository: "accelerator"
last_updated: "2026-12-29T22:14:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan

## Overview

Invoke 3.0.3 decodes each read of a command's stdout and stderr on its own.
A multi-byte UTF-8 character that falls across two reads therefore becomes
U+FFFD in three places: the streamed output, `result.stdout`/`result.stderr`,
and the watchers. No task uses watchers, so the tests pin the first two; the
watchers read the same decoded pieces.

This plan has three parts:

1. Add a runner that keeps one incremental decoder per stream.
2. Register it once on the root task namespace, so every task gets it.
3. Correct the two docstrings that explained the defect away.

## Current State Analysis

**How invoke decodes and dispatches output:**

- `Runner.read_proc_output` (`invoke/runners.py:697-728`) yields
  `self.decode(data)` for every `reader(self.read_chunk_size)` read.
- `Runner.decode` (`:1037-1045`) is a stateless
  `data.decode(self.encoding, "replace")`.
- `_handle_output` (`:750-772`) sends each piece to the streamed output, the
  capture buffer and the watchers. Each stream has its own thread and its own
  `read_proc_output` call.
- `Context.run` builds `self.config.runners.local(self)` (`context.py:121`).
- `Executor` loads the collection's configuration on each call, merged down
  the collection path (`executor.py:134-140`).

**How `tasks/` uses invoke today:**

- `tasks/__init__.py:30` builds `ns = Collection()` with no `configure` call.
- Nothing in `tasks/` builds its own `Context`, calls `invoke.run`, or
  subclasses an invoke class.

**What hand probes showed:**

- The stock runner damages a split character in every setting tried: with no
  pty, with a real pty, and inside pytest.
- At `read_proc_output`, the scripted reads `b"a\xe2"`, `b"\x86\x92"` come
  out as `["a�", "��"]`.
- A `Local` subclass with an incremental decoder, registered through
  `ns.configure`, gives `→` when a probe task runs through
  `Program(namespace=tasks.ns)`.

**Two pytest traps for pty runs:**

- `Local.should_use_pty` (`runners.py:1256-1267`) silently falls back to a
  pipe when `sys.stdin` has no fileno. A pty run therefore needs
  `fallback=False` and `in_stream=False`.
- Invoke's pty child calls `fcntl.ioctl(sys.stdout.fileno(), TIOCSWINSZ,
  ...)` before it execs (`runners.py:1355-1356`). Under pytest's capture,
  that fileno is a temporary file, so the child exits 1.
  - A probe under pytest failed as written and passed once `sys.stdout` was
    monkeypatched to `sys.__stdout__`. After the fork, fd 1 is the pty slave.

**The existing workarounds:**

- The `_generated` docstring (`tasks/notices.py:270-282`) blames invoke's
  1000-byte chunked decode.
- The `runner_report` docstring
  (`tasks/shared/ci_timing/runner_reports.py:384-392`) blames mise.
- In `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`, the
  Playwright-list test at line 312 and the Vitest test at line 356 both use
  `SPLIT_GLYPH` (two U+FFFD). The Vitest one names its line `split_by_mise`.
- Probes through `mise run --output prefix`, and through parallel mise tasks,
  showed that mise passes split-prone output through intact.

## Desired End State

- `context.run` from any task in `tasks.ns` decodes stdout and stderr with
  decoder state that carries across reads. This holds with or without a pty,
  in the encoding invoke picks, for both root-level and nested tasks.
- Invalid bytes decode exactly as a whole-buffer `decode(encoding,
  "replace")` would.
- A sequence still incomplete at the end of a stream becomes one U+FFFD.
- The runner never yields an empty string.
- Tests pin the stock runner's defect beside the fix:
  - If a future invoke fixes the defect, those control tests fail and show
    that the runner can go.
  - If an invoke upgrade changes `read_proc_output`, the boundary tests fail.
- Neither docstring gives invoke's chunked decode or mise as a reason.
  `runner_report`'s docstring says a saved log copy may carry U+FFFD in place
  of a split glyph.
- `tasks/CLAUDE.md` records that commands run through the task's context,
  which carries the whole-character runner.
- Verified by `mise run test:unit:tasks`, `mise run build-system:check` and
  the bare `mise run`, green on both CI legs, then by the post-merge log
  check.

### Key Discoveries:

- **The only seam is `read_proc_output`.** Overriding `decode` cannot work,
  because `decode` has no per-stream identity. The runner therefore stops
  consulting `decode` for process output; this is accepted
  (`invoke/runners.py:697-728,1037-1045`).
- **Pyrefly's strict preset accepts only one override signature:**
  `read_proc_output(self, reader: Callable[[int], bytes | None]) ->
  Generator[str]`. An `Iterator[str]` return is rejected as a bad override.
  Checked against the `.venv` invoke.
- **Separate writes split the character between reads.** Writing the bytes
  before and after the split as separate writes, with a flush and a pause
  between them, puts the split between two reads whatever invoke's read size
  or the kernel's pipe and pty chunking. A single write of 999 bytes plus `→`
  depends on both, and CI runs ubuntu and macOS. The split still rests on
  timing: a reader thread scheduled more than the pause late would read both
  pieces at once. The boundary tests of record therefore replay fixed reads
  at invoke's seam, and the subprocess runs show each path end to end.
- **Directly built contexts keep the stock runner.** Tests that build
  `Context(Config(...))` themselves keep the stock `Local`
  (`tests/integration/tasks/test_unexecutable_build_script.py:69-96`). That
  makes the stock controls possible and leaves `test_notices.py`'s
  ASCII-locale stand-in unaffected.
- **Probes can run in-process against the real namespace.**
  `Collection.tasks` and `Collection.collections` are mutable `Lexicon`s, so
  `monkeypatch.setitem` can add a probe, or a sub-collection holding one, for
  one test. `Program(namespace=tasks.ns).run([...], exit=False)` then runs it
  in-process, as `mise run` runs tasks. The existing child-interpreter
  pattern (`tests/unit/tasks/shared/test_dev_binary_claims.py:239-262`)
  builds a fresh collection, so it would not exercise `tasks.ns`'s own
  configuration.
- **`Program.run(exit=False)` hides failures.** It swallows
  `UnexpectedExit`, `Exit` and `ParseError` (`invoke/program.py:399-420`), so
  assertions must be exact for a probe that never ran to fail clearly.

## What We're NOT Doing

- **Correcting saved data.** This covers the damaged ubuntu row in
  `meta/measurements/PP-1014-baseline-inventory.md` and any saved log copy.
  That correction is a separate change, made alongside PP-1095, and should
  land before or with Phase 2.
- **Editing PP-1045's merged record.**
- **Changing `notices.py`'s generators back to stdout.**
- **Invoke's stdin decoding** (`Runner.handle_stdin`).
- **Reporting the defect upstream.**
- **Changing the invoke constraint in `pyproject.toml`.** The boundary tests
  guard an upgrade, and a lock bump runs `test:unit:tasks` in CI.
- **Reading a damaged failure glyph as unknown.** `runner_report` counts a
  status that is not the failure glyph as a pass, so a split `✘` in a saved
  copy reads as a pass. That predates this plan and is left for a separate
  item.
- **Changing `HumanReadableEcho`** (`tasks/shared/cargo.py:56-77`). It
  receives whole characters after the fix, under the same contract.

## Implementation Approach

The work follows strict red-green-refactor, in three phases. Each phase
merges on its own, in order:

1. **Phase 1** builds the runner. Subprocess tests drive it, backed by
   deterministic tests at invoke's seam.
2. **Phase 2** makes it the namespace's runner. Probe tasks drive this,
   running through invoke's `Program`.
3. **Phase 3** corrects the explanations once they have become false.

The runner is named for its guarantee, `WholeCharacterRunner`, and lives in
`tasks/shared/streamed_output.py`.

Test support lives in `tests/unit/tasks/shared/split_character_runs.py`:

- `a_command_writing(stdout=(), stderr=())` returns a shell command line that
  runs `sys.executable -c` with a script. For each stream, the script writes
  each given piece, flushes, and sleeps 0.3 s before the next piece.
- Two inputs:
  - `SPLIT_ARROW = (b"before " + "→".encode()[:1], "→".encode()[1:])`
  - `CUT_OFF_ARROW = (b"before " + "→".encode()[:1], "→".encode()[1:2])`
- Two context builders:
  - `a_context_running_whole_characters()` builds
    `Context(Config(overrides={"runners": {"local": WholeCharacterRunner},
    "run": {"in_stream": False}}))`.
  - `a_stock_context()` builds the same without the runner override.
- `a_terminal_stdout(monkeypatch)` gives pty runs a `sys.stdout` backed by
  fd 1.
- `RUN_PATHS`: one table of named run-path cases (captured stdout, streamed
  stdout, captured stderr, a pty), each carrying its run options, how to read
  its captured text and the option its output streams to. The cut-off test
  and the stock subprocess controls are parametrised over the same table.
- `a_runner_replaying(reads, runner=WholeCharacterRunner)` builds a runner on
  `Context()` with `encoding` set to `"utf-8"`, as `run()` would set it, and
  returns its `read_proc_output` over a reader that replays `reads`.

The subprocess tests pass `encoding="utf-8"`. The exception is the one test
that pins honouring a different encoding.

## Phase 1: Decode Each Stream Whole Across Reads

### Overview

Add `WholeCharacterRunner`, a `Local` whose `read_proc_output` decodes each
stream incrementally. The phase merges on its own: nothing uses the runner
yet, and its tests prove its behaviour.

### Changes Required:

#### 1. Test support

**File**: `tests/unit/tasks/shared/split_character_runs.py` (new)
**Changes**: The helpers named above.

```python
SPLIT_ARROW = (b"before " + "→".encode()[:1], "→".encode()[1:])
CUT_OFF_ARROW = (b"before " + "→".encode()[:1], "→".encode()[1:2])


def a_command_writing(
    stdout: Sequence[bytes] = (), stderr: Sequence[bytes] = ()
) -> str:
    script = "import sys, time\n" + "".join(
        f"sys.{stream}.buffer.write(bytes.fromhex('{piece.hex()}'))\n"
        f"sys.{stream}.flush()\n"
        "time.sleep(0.3)\n"
        for stream, pieces in (("stdout", stdout), ("stderr", stderr))
        for piece in pieces
    )
    return shlex.join([sys.executable, "-c", script])


def a_terminal_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdout", sys.__stdout__)
```

`a_terminal_stdout` carries the one comment this plan keeps. It explains that
invoke's pty child sizes its window through `sys.stdout.fileno()`, which
pytest's capture replaces with a file. That is an external constraint, and
no name can convey it.

#### 2. Tests, written first, one red-green cycle at a time

**File**: `tests/unit/tasks/shared/test_streamed_output.py` (new)
**Changes**: Add the tests below in this order. Write each test, watch it
fail for the stated reason, then make it pass with the least code. Tests that
pass on arrival are named as such: they pin behaviour that an earlier green
step already gave.

1. **First red test.**
   `test_a_character_split_across_two_reads_is_captured_whole` runs
   `a_command_writing(stdout=SPLIT_ARROW)` with `hide=True` and asserts
   `result.stdout == "before →"`.
   - **Red:** first because the runner does not exist yet, so the import
     fails.
   - **Minimal step:** an empty `class WholeCharacterRunner(Local)`. The test
     is now red on the real defect, `"before ���"`.
   - **Green:** the decoding loop below, without the end-of-stream flush and
     without the empty-text guard.
2. `test_a_character_split_across_two_reads_is_streamed_whole` runs with
   `hide=False, out_stream=io.StringIO()` and asserts the stream's value.
   Green on arrival; it pins the streamed path.
3. `test_a_character_split_across_two_reads_of_stderr_is_captured_whole`
   asserts `result.stderr`. Green on arrival.
4. `test_a_character_split_across_two_pty_reads_is_captured_whole` calls
   `a_terminal_stdout(monkeypatch)` and runs with `pty=True, fallback=False`.
   Green on arrival.
5. `test_a_character_cut_off_by_the_end_of_the_stream_is_one_replacement`
   is parametrised over `RUN_PATHS`. Each case writes `CUT_OFF_ARROW` and asserts that the
   captured text and the streamed text both equal `"before �"`.
   - **Red:** the flush-less loop drops the held-back bytes, so the text is
     `"before "`.
   - **Green:** add an unguarded `yield decoder.decode(b"", final=True)`.
6. `test_a_read_holding_only_part_of_a_character_yields_no_text` works at
   invoke's seam. Through `a_runner_replaying([b"\xe2", b"\x86", b"\x92",
   b""])` it asserts the yielded pieces are exactly `["→"]`.
   - **Red:** the loop yields `["", "", "→", ""]`.
   - **Green:** guard both the per-read yield and the tail with `if text :=`.
7. `test_each_stream_keeps_its_own_partial_character` also works at the
   seam. It interleaves `next()` over two generators taken from one runner,
   replaying `[b"a\xe2", b"\x86\x92", b""]` and `[b"b\xe2", b"\x9c\x93",
   b""]`, and asserts `"a→"` and `"b✓"`. Green on arrival. It guards against
   moving the decoder onto the instance, which would make it fail
   deterministically.
8. `test_invalid_bytes_decode_as_a_whole_buffer_decode_would` uses the
   pieces `(b"before \xe2", b"A after \xff\xfe")` and asserts
   `result.stdout == b"before \xe2A after \xff\xfe".decode("utf-8",
   "replace")`. Green on arrival; it pins that replacement semantics are
   kept.
9. `test_output_is_decoded_in_the_encoding_the_run_names` writes
   `(b"caf", b"\xe9")` with `encoding="latin-1"` and asserts `"café"`. Green
   on arrival; it pins that the runner decodes with `self.encoding`, not a
   fixed codec.
10. `test_the_stock_runner_breaks_a_character_split_across_two_reads` is
    the control of record. Through `a_runner_replaying([b"before \xe2",
    b"\x86\x92", b""], runner=Local)` it asserts the joined text is
    `"before ���"`. It fails only if invoke itself starts decoding across
    reads.
11. `test_the_stock_runner_breaks_a_split_character_on_every_run_path` is
    parametrised over `RUN_PATHS`. Each case runs `SPLIT_ARROW` through
    `a_stock_context()` and asserts `"before ���"`, and a companion asserts
    `"before ��"` for `CUT_OFF_ARROW`. These corroborate that the
    subprocess inputs really are split. If one fails while test 10 passes, a
    slow reader merged the two reads: lengthen the pause rather than
    conclude that invoke changed.

#### 3. The runner

**File**: `tasks/shared/streamed_output.py` (new)
**Changes**: The code the tests above demand.

```python
"""The runner every task's commands stream their output through."""

import codecs
from collections.abc import Callable, Generator
from typing import override

from invoke.runners import Local


class WholeCharacterRunner(Local):
    """Run commands locally without splitting a character of their output."""

    @override
    def read_proc_output(
        self, reader: Callable[[int], bytes | None]
    ) -> Generator[str]:
        decoder = codecs.getincrementaldecoder(self.encoding)("replace")
        while chunk := reader(self.read_chunk_size):
            if text := decoder.decode(chunk):
                yield text
        if tail := decoder.decode(b"", final=True):
            yield tail
```

Refactor step: the code needs no comment. The decoder's name and
`final=True` carry the intent.

### Success Criteria:

#### Automated Verification:

- [x] The new tests pass: `mise run test:unit:tasks --filter "streamed_output"`
- [x] The whole tasks suite passes: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [ ] Phase 1's CI is green on both the ubuntu and macOS `test-unit` legs
- [x] Each red step was seen failing for its stated reason, before its
  green:
  - the import
  - `"before ���"`
  - the dropped tail
  - the empty yields

#### Manual Verification:

- [x] `tasks/shared/streamed_output.py` holds no comment, and its docstrings
  state the guarantee

---

## Phase 2: Every Task Runs Commands Through the Whole-Character Runner

### Overview

Register `WholeCharacterRunner` as `runners.local` on `tasks.ns`. Probe tasks
drive the change, running the way `mise run` does. The phase also records the
convention in `tasks/CLAUDE.md`, which holds the build system's other rules
of this kind.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_task_namespace_runner.py` (new)
**Changes**: Add
`test_a_task_in_the_namespace_captures_a_split_character_whole`.

- **Where the probe sits.** The test is parametrised over two placements:
  - At the root: `monkeypatch.setitem(tasks.ns.tasks, "probe", probe)`, run
    as `["invoke", "probe"]`.
  - In a throwaway sub-collection: `monkeypatch.setitem(tasks.ns.collections,
    "split-probe", Collection("split-probe", probe))`, run as
    `["invoke", "split-probe.probe"]`.
- **What the probe does.** It runs `a_command_writing(stdout=SPLIT_ARROW)`
  with `hide=True, in_stream=False`. It leaves the encoding to invoke, so the
  ambient locale on each CI leg is exercised. It appends `result.stdout` to a
  list.
- **How it is run.** A second parameter runs `Program` over `tasks.ns`
  itself and over `Collection.from_module(tasks)`, the copy invoke's CLI
  builds when `mise run` calls `invoke <task>`. That pins that the copy keeps
  the root configuration.
- **The probe's own options.** It passes `pty=False` explicitly, so a
  personal invoke config setting `run.pty` cannot turn it into a pty run
  under pytest's capture.
- **The assertion.** After `Program(namespace=...).run(argv, exit=False)`,
  assert `recorded == ["before →"]`. This fails clearly if the
  probe never ran, ran twice or lost a character.
- **Red** before registration, with `["before ���"]`.

#### 2. Registration

**File**: `tasks/__init__.py`
**Changes**: Import `WholeCharacterRunner` from `tasks.shared.streamed_output`,
and after `ns = Collection()` add:

```python
ns.configure({"runners": {"local": WholeCharacterRunner}})
```

#### 3. A guard on the convention

**File**: `tests/unit/tasks/test_task_namespace_runner.py`
**Changes**: Add `test_no_task_module_builds_its_own_context_or_calls_invoke_run`.
It parses every module under `tasks/` with `ast`, in the style of
`tests/unit/tasks/task_source_scan.py`, and asserts that none calls
`Context(` or `invoke.run`, or imports `run` from `invoke`. It is green on
arrival, and it fails the day a helper would bypass the namespace's runner.

#### 4. The convention

**File**: `tasks/CLAUDE.md`
**Changes**: Add a bullet beside the `run_cargo` rule. It says three things:

- Commands run through the task's `context`. Its runner, registered on
  `tasks.ns`, never splits a character of their output.
- Code in `tasks/` never builds a `Context` or calls `invoke.run`.
- Collection-level configuration has invoke's lowest precedence, so a
  personal invoke config that sets `runners` overrides it.

### Success Criteria:

#### Automated Verification:

- [x] The namespace test passes: `mise run test:unit:tasks --filter "task_namespace_runner"`
- [x] The whole tasks suite passes: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [x] The full local CI mirror is green: `mise run`

#### Manual Verification:

- [x] `mise run test:unit:frontend` shows Vitest's `✓` marks intact, and the
  `→` in `.hljs-diff-deleted → var(--tk-ddel)` intact too

---

## Phase 3: Explanations Stop Blaming a Defect That No Longer Exists

### Overview

Correct the two docstrings. Make the shape-reading tests name where their
damaged lines really come from. Cover both ways a `✓` can split, for both
formats that read a status glyph.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`
**Changes**:

- Replace `SPLIT_GLYPH` with two constants: `GLYPH_SPLIT_AFTER_TWO_BYTES`
  (two U+FFFD) and `GLYPH_SPLIT_AFTER_ONE_BYTE` (three U+FFFD).
- Parametrise both
  `test_a_line_whose_status_glyph_was_split_still_names_its_test` tests over
  the two constants: the Playwright-list one at line 312 and the Vitest one at
  line 356.
- Rename the Vitest local `split_by_mise` to `saved_with_a_split_glyph`.

The one-byte cases pass on arrival, because both formats match the status as
`\S+`. They are characterisation tests that pin what the docstring promises,
not red tests.

#### 2. Docstrings

**File**: `tasks/shared/ci_timing/runner_reports.py`
**Changes**: Replace the final sentence of the `runner_report` docstring:

```python
    """Read the tests a runner names as having run, and the count it reports.

    A retried test's attempts collapse to the test; a skipped test is not
    named. A line is recognised by its shape, never by its status glyph
    alone: a saved log copy may carry U+FFFD in place of a split glyph.
    """
```

**File**: `tasks/notices.py`
**Changes**: Reduce the `_generated` docstring to its summary line:

```python
    """Read a generator's JSON whole from the file it wrote."""
```

### Success Criteria:

#### Automated Verification:

- [x] The runner report tests pass: `mise run test:unit:tasks --filter "status_glyph_was_split"`
- [x] Neither docstring blames invoke's reads or mise:
  `grep -rnE "1000-byte|mise can split" tasks/` returns nothing
- [x] The full local CI mirror is green: `mise run`

#### Manual Verification:

- [ ] After the merge, check the first `main` CI run's logs:
  1. Fetch the raw logs of both `test-unit` legs, for example with
     `gh api repos/<repo>/actions/jobs/<id>/logs`.
  2. Confirm that the `code-syntax.test.ts` line for
     `.hljs-diff-deleted → var(--tk-ddel)` holds `E2 86 92`. This only
     corroborates the fix; the boundary tests are the verification of record.
  3. Record any other `EF BF BD` found in a new work item.

---

## Testing Strategy

### Unit Tests:

- **Real subprocesses.** Each command writes the two halves of a character
  as separate writes and runs through a `Context` that uses the runner. The
  cases cover:
  - captured output
  - streamed output
  - stderr
  - a real pty
  - a cut-off tail
  - invalid bytes
  - a named encoding
- **Deterministic replays at invoke's seam**, for per-stream state and for
  the rule that no empty string is yielded.
- **Stock-runner controls**, showing that each input really is split.
- **Probe tasks through invoke's `Program` over `tasks.ns`**, at the root and
  nested.
- **`runner_report`** reading both two- and three-replacement glyphs, for
  Vitest and for Playwright.

### Integration Tests:

- None new. The bare `mise run` exercises every lane through the registered
  runner.

### Manual Testing Steps:

1. Run `mise run test:unit:frontend` and check that the `✓` marks and the
   title's `→` are intact.
2. After the merge, check the CI logs as described in Phase 3.

## Performance Considerations

- **Decoding cost:** an incremental decoder adds negligible work per read.
- **Output delay:** it holds back at most three bytes of an incomplete
  character until the next read. Streamed output can therefore appear a few
  bytes later than today, but never a whole line later.
- **Test time:** the new tests pause about 0.3 s per piece written, which
  adds a few seconds to `test:unit:tasks` in total.

## Migration Notes

None. Saved and sealed log copies stay as they are. Readers keep matching by
shape, so copies saved before the fix stay readable.

## Deviation From the Work Item's Wording

PP-1104's criteria describe the boundary input as "one write" of 999 ASCII
bytes then `→`. That input only straddles a read because of invoke's
`read_chunk_size` and the kernel's chunking, and the review showed this to be
unsafe across two operating systems.

The plan instead writes the two halves of the character as two writes with a
pause between them. The character is still split between two reads, which is
what the criteria test, and the stock controls show it. On 2026-12-29 the
user decided to amend the criterion's wording to match.

## References

- Work item: `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
- Research: `meta/research/codebase/2026-12-29-PP-1104-invoke-streamed-output-decoding.md`
- Review: `meta/reviews/plans/2026-12-29-PP-1104-decode-streamed-output-across-reads-review-1.md`
- Real-subprocess `Context` in tests: `tests/integration/tasks/test_unexecutable_build_script.py:69-96`
- Child-interpreter `Program` pattern this plan departs from: `tests/unit/tasks/shared/test_dev_binary_claims.py:239-262`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Decode each stream incrementally in `read_proc_output`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - override `Runner.decode`, which has no per-stream identity
  - change `read_chunk_size`, which only moves the boundary
- **Why**: `read_proc_output` is the one seam invoke calls once per
  stream, so a decoder local to the call keeps stdout's and stderr's partial
  characters apart.
- **Cost**: the runner no longer consults `decode` for process output, and
  it is coupled to an undocumented internal of the invoke pin.
- **Enforced at**: `tasks/shared/streamed_output.py` —
  `decoder = codecs.getincrementaldecoder(self.encoding)("replace")`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_streamed_output.py::test_a_character_split_across_two_reads_is_captured_whole`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_each_stream_keeps_its_own_partial_character`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_invalid_bytes_decode_as_a_whole_buffer_decode_would`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_output_is_decoded_in_the_encoding_the_run_names`

### D2: Split the character between reads with two writes and a pause

- **Decided in**: plan
- **Status**: active
- **Alternatives**: one write of 999 ASCII bytes then `→`, as the work
  item's criteria word it
- **Why**: separate flushed writes with a pause split the character
  between reads whatever invoke's read size or the kernel's pipe and pty
  chunking, on both CI operating systems.
- **Cost**: the split rests on timing; a reader scheduled more than the
  pause late would read both pieces at once, so the tests of record replay
  fixed reads at invoke's seam, and each piece adds 0.3 s.
- **Enforced at**: `tests/unit/tasks/shared/split_character_runs.py` —
  `"time.sleep(0.3)\n"`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_a_character_split_across_two_reads_is_captured_whole`

### D3: Leave `read_proc_output` without `@override`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - mark it `@override`, as the plan's sketch does, and suppress pyrefly's
    `bad-override`
  - stop replacing `invoke.*` imports with `Any` in pyrefly's configuration
- **Why**: pyrefly treats every `invoke.*` import as `Any`, so it sees no
  parent `read_proc_output` and rejects the decorator as a bad override;
  the decorator could never be checked against invoke here.
- **Cost**: a rename of invoke's method would not be caught by the type
  checker; the replay tests at the seam catch it instead.
- **Enforced at**: `tasks/shared/streamed_output.py` —
  `def read_proc_output(`
- **Pinned by**: `mise run types:build-system:check`

### D4: Flush the decoder when the stream ends

- **Decided in**: plan
- **Status**: active
- **Alternatives**: drop the bytes of a character the stream cut off
- **Why**: a whole-buffer `decode(encoding, "replace")` turns a sequence
  still incomplete at the end into one U+FFFD, and output must not lose
  bytes silently.
- **Cost**: none beyond one more decode call per stream.
- **Enforced at**: `tasks/shared/streamed_output.py` — `final=True`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_a_character_cut_off_by_the_end_of_the_stream_is_one_replacement`

### D5: Each run path observes both its captured and its streamed text

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: four run paths, with captured and streamed stdout as
  separate cases, as the plan's table lists them
- **Why**: every path runs unhidden into its own stream, so one stdout case
  shows both the captured and the streamed text, as the work item's
  end-of-stream criterion asks for each of stdout, stderr and a pty.
- **Cost**: none; the captured and streamed stdout paths stay covered.
- **Enforced at**: `tests/unit/tasks/shared/split_character_runs.py` —
  `class RunOutput:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_a_character_cut_off_by_the_end_of_the_stream_is_one_replacement`

### D6: Never yield an empty piece of text

- **Decided in**: plan
- **Status**: active
- **Alternatives**: yield whatever each decode returns, as invoke's stock
  runner does
- **Why**: a read holding only part of a character decodes to nothing, and
  an empty piece would reach the streamed output, the capture buffer and
  the watchers as a write of nothing.
- **Cost**: none.
- **Enforced at**: `tasks/shared/streamed_output.py` —
  `if text := decoder.decode(chunk):`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_a_read_holding_only_part_of_a_character_yields_no_text`

### D7: Pin the stock runner's defect beside the fix

- **Decided in**: plan
- **Status**: active
- **Alternatives**: test only the runner, trusting that the inputs split a
  character
- **Why**: the replayed control fails the day invoke decodes across reads
  itself, which says the runner can go; the subprocess controls show each
  input really is split between two reads.
- **Cost**: the subprocess controls rest on the pause between writes; one
  failing while the replayed control passes means a slow reader merged two
  reads, not that invoke changed.
- **Enforced at**: `tests/unit/tasks/shared/split_character_runs.py` —
  `def a_stock_context() -> Context:`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_character_split_across_two_reads`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_split_character_on_every_run_path`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_cut_off_character_on_every_run_path`

### D8: Register the runner once, on the root task namespace

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - pass `runner=` at each `context.run` call site
  - build a configured `Context` in a shared helper
- **Why**: invoke merges a collection's configuration down the collection
  path and keeps it in the copy `Collection.from_module` builds for its CLI,
  so one `ns.configure` reaches every task, at the root and nested, with no
  call site to forget.
- **Cost**: collection-level configuration has invoke's lowest precedence,
  so a personal invoke config that sets `runners` replaces the runner.
- **Enforced at**: `tasks/__init__.py` —
  `ns.configure({"runners": {"local": WholeCharacterRunner}})`
- **Pinned by**:
  `tests/unit/tasks/test_task_namespace_runner.py::test_a_task_in_the_namespace_captures_a_split_character_whole`

### D9: Guard the namespace's runner with a scan of `tasks/`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on the namespace test and review alone
- **Why**: a `Context` built in a task module, or a call of `invoke.run`,
  silently runs on invoke's stock runner; only a scan of the source fails
  the day a helper would bypass the namespace's runner.
- **Cost**: the scan reads call shapes, so a `Context` reached under
  another name would pass it.
- **Enforced at**: `tests/unit/tasks/test_task_namespace_runner.py` —
  `def runner_bypasses(module: Path) -> Iterator[str]:`
- **Pinned by**:
  `tests/unit/tasks/test_task_namespace_runner.py::test_no_task_module_builds_its_own_context_or_calls_invoke_run`

### D10: Record the runner rule in `tasks/CLAUDE.md`

- **Decided in**: plan; on 2026-12-29 the user decided to add the bullet as
  planned, and later on 2026-12-29 the user decided, answering PR #371's
  review, to narrow it to commands run through invoke: they go through the
  task's `context`, code never builds its own `Context` or calls
  `invoke.run`, and direct `subprocess` use stays allowed
- **Status**: active
- **Alternatives**: leave `tasks/CLAUDE.md` unchanged and rely on the
  namespace test
- **Why**: without the rule a future helper that builds its own `Context`
  silently regains the defect, and the build system's other rules of this
  kind, such as `run_cargo`, are recorded there.
- **Cost**: one more rule to keep true; a test reads it for the names it
  states.
- **Enforced at**: `tasks/CLAUDE.md` —
  `never splits a character of the command's output`
- **Pinned by**:
  `tests/unit/tasks/test_task_namespace_runner.py::test_the_build_system_rules_name_the_runner_commands_run_through`

### D11: Leave PP-1045's merged record of the cause untouched

- **Decided in**: on 2026-12-29 the user decided
- **Status**: active
- **Alternatives**: amend PP-1045's "Reading CI logs" note to name invoke
- **Why**: a merged, done work item is a historical record; PP-1104
  records the true cause and links back to PP-1045.
- **Cost**: PP-1045 read alone still blames mise.
- **Enforced at**:
  `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
  — `Editing PP-1045's merged record of the cause.`
- **Pinned by**: none; a record, not code

### D12: Land the inventory correction before or with this fix

- **Decided in**: on 2026-12-29 the user decided
- **Status**: active
- **Alternatives**: land this fix first and accept one baseline entry
  reading as missing until the correction lands
- **Why**: post-fix ubuntu runs name `.hljs-diff-deleted → var(--tk-ddel)`
  intact, so a coverage check against the uncorrected inventory would
  report that test missing; the coordinator sequences the merges.
- **Cost**: this fix's merge waits on the correction's.
- **Enforced at**:
  `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
  — `The correction should land before or with this fix.`
- **Pinned by**: none; a merge ordering, not code

### D13: Word the boundary input as separate writes either side of the split

- **Decided in**: on 2026-12-29 the user decided
- **Status**: active
- **Alternatives**: keep the literal one-write input beside the split
  writes, accepting possible flakiness on ubuntu ptys
- **Why**: the criteria test a character split between two reads, which
  one write gives only through invoke's read size and the kernel's
  chunking; the item's wording now matches the input D2 chose.
- **Cost**: the criteria that still spell out 999 ASCII bytes are read by
  the same intent rather than reworded.
- **Enforced at**:
  `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
  — `after the split as separate writes, so the`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_split_character_on_every_run_path`

### D14: Pin both ways a split status glyph reads in a saved copy

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the one two-replacement case per format
- **Why**: a three-byte glyph split after its first byte reads as three
  U+FFFD and after its second as two, and log copies saved before the fix
  hold the first shape; the docstring promises both are read by shape.
- **Cost**: two more characterisation cases, green on arrival.
- **Enforced at**: `tests/unit/tasks/shared/ci_timing/test_runner_reports.py`
  — `GLYPH_SPLIT_AFTER_ONE_BYTE = "\N{REPLACEMENT CHARACTER}" * 3`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_runner_reports.py::TestVitestVerbose::test_a_line_whose_status_glyph_was_split_still_names_its_test`

### D15: Run one command splitting a character on both streams end to end

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the replay at invoke's seam alone, as the plan's
  test list does
- **Why**: the work item's criteria ask for one command writing to both
  streams through `context.run`, and for the stock runner breaking it; the
  replay shows the decoders kept apart but runs no command.
- **Cost**: one more pair of subprocess runs, about 1.2 s each.
- **Enforced at**: `tests/unit/tasks/shared/test_streamed_output.py` —
  `def test_one_command_splitting_a_character_on_both_streams_keeps_each_whole():`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_streamed_output.py::test_one_command_splitting_a_character_on_both_streams_keeps_each_whole`
  - `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_character_split_on_both_streams`

### D16: Bound invoke to its tested major version

- **Decided in**: review; on 2026-12-29 the user decided, answering PR
  #371's review, to declare `invoke>=3.0.3,<4`
- **Status**: active
- **Alternatives**:
  - keep `invoke>=2.2.1` with no upper bound and rely on the boundary tests
    to fail a bump
  - pin invoke exactly
- **Why**: the runner overrides invoke's internal `Runner.read_proc_output`,
  so the floor is the locked version the fix was tested against and the
  ceiling is the next major, where that internal may change.
- **Cost**: moving to invoke 4 takes a deliberate edit of the bound.
- **Enforced at**: `pyproject.toml` — `"invoke>=3.0.3,<4",`
- **Pinned by**:
  `tests/unit/tasks/shared/test_streamed_output.py::test_the_stock_runner_breaks_a_character_split_across_two_reads`
