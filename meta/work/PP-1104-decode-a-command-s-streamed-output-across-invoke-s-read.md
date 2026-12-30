---
type: "work-item"
id: "PP-1104"
external_id: "PP-1104"
aliases: ["draft-1b79wn"]
title: "Decode a Command's Streamed Output Across Invoke's Read Boundaries"
date: "2026-12-29T17:11:27+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1045", "work-item:PP-1095", "work-item:PP-733", "work-item:PP-1014"]
tags: ["build-system", "ci"]
last_updated: "2026-12-30T10:52:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1104: Decode a Command's Streamed Output Across Invoke's Read Boundaries

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

Invoke reads a command's stdout and stderr in 1000-byte reads and decodes
each read on its own, so a multi-byte UTF-8 character that straddles two
reads turns into U+FFFD replacement characters. Every `context.run` in
`tasks/` is affected, both in the output it streams to the CI log and in
the `result.stdout`/`result.stderr` a task then parses. CI logs, and the
baseline records read from them, carry damaged test names as a result. (The
baseline records are the per-run test inventories PP-1014 and its follow-ups
read from saved copies of CI job logs.)

## Context

- Invoke 3.0.3 (the version `uv.lock` pins) has
  `Runner.read_chunk_size = 1000`, and `Runner.read_proc_output` yields
  `self.decode(data)` for each read, where `decode` is
  `data.decode(self.encoding, "replace")`. No decoder state carries from one
  read to the next. The same generator feeds both the output streamed to
  `out_stream`/`err_stream` (when it is not hidden) and the captured `result.stdout`/`result.stderr`, so both are
  damaged the same way.
- Evidence: in the saved baseline log copy
  `~/.local/share/accelerator/pp-1014-baseline/copies/50716900970/attempt-1/logs/job-156500024292.txt`,
  offset `0x3bb944` holds `EF BF BD` three times where a `→` (U+2192,
  `E2 86 92`) stood in the Vitest test name
  `code-syntax.test.ts > … > .hljs-diff-deleted → var(--tk-ddel)`. Three
  replacement characters for one three-byte character is the signature of a
  split after its first byte: the lone lead byte decodes to one U+FFFD and
  each orphaned continuation byte to one more. Logs of later CI runs still
  hold stray U+FFFD on other lines; which lines, and from which tools, has
  not been surveyed.
- The `test-unit` CI matrix job runs `mise run test:unit`, which includes
  `test:unit:frontend`. That lane runs Vitest through `context.run` without
  `hide`, so invoke decodes Vitest's output before mise prefixes and
  forwards it.
  PP-1045 attributed the U+FFFD it saw on the ubuntu `test-unit` leg to mise
  splitting characters in transport; invoke's per-read decode is where the
  split happens.
- Two places already work around the defect rather than fix it:
  - `tasks/notices.py` `_generated` has cargo-about and license-checker
    write their JSON to a file instead of stdout, and its docstring gives
    invoke's per-chunk decode as the reason.
  - `tasks/shared/ci_timing/runner_reports.py` `runner_report` recognises
    a line by its shape, never by its status glyph alone, and its docstring
    blames mise for splitting a multi-byte glyph.
- A search of `tasks/` for other places that decode streamed bytes one
  chunk at a time found none. The chunked reads in `tasks/shared/hashing.py`
  and `tasks/shared/vendor/` (`fetch.py`, `nodejs.py`, `chromium.py`,
  `npm.py`, `archive.py`) hash or write bytes and never decode them.
  `tasks/shared/build_measurement/log_files.py` `StampedLog.follow` decodes
  a pipe through `io.TextIOWrapper`, which decodes incrementally. Every other
  `.decode(...)` in `tasks/` (for example `samplers.py`,
  `launcher_build_stamp.py`, `build_script_evidence.py`, `gh_api.py`,
  `pin_guard/github_issues.py`, `eval/ask_and_report/turns.py`,
  `ci_timing/log_archive.py`, `ci_timing/run_copy.py`) decodes a whole
  buffer after the read has finished.

## Requirements

Reproduction (invoke 3.0.3 as `uv.lock` pins it, UTF-8 locale, with or
without a pty):

1. Run, through an invoke `Context`, a command whose output puts a
   multi-byte UTF-8 character across a 1000-byte read boundary, for example
   999 ASCII bytes followed by `→` in one write:
   `python3 -c "import sys; sys.stdout.buffer.write(b'a'*999 + '→'.encode())"`.
2. Read the streamed output and `result.stdout`.

Expected: both hold the `→` intact.

Actual: both hold `���` where the `→` stood.

Required behaviour:

- Every task's `context.run` decodes each of a command's output streams
  (stdout and stderr, with or without a pty) with decoder state that carries
  across reads, so a character split between two reads is decoded whole.
- Bytes that are not valid in the stream's encoding still decode as U+FFFD,
  as they do today, and an incomplete sequence left at the end of a stream
  still decodes as U+FFFD rather than being dropped.
- The fix lives in one place that every task in the namespace gets, not
  in each call site.
- The two workarounds' docstrings stop giving a reason that no longer
  holds. `notices.py` `_generated` drops its paragraph on invoke's chunked
  decode and gives no other reason for reading a file; the generators keep
  writing to files. `runner_reports.py` `runner_report` no longer blames
  mise, and instead says that log copies saved before the fix carry U+FFFD
  in place of split glyphs. It keeps reading lines by their shape.

Out of scope:

- Correcting the damaged ubuntu entry in
  `meta/measurements/PP-1014-baseline-inventory.md` or any saved log copy.
  That correction is a separate change made alongside PP-1095's baseline
  references work, and sealed copies (saved log copies pinned by a recorded
  digest) stay read-only.
- Editing PP-1045's merged record of the cause.
- Invoke's decoding of a user's keyboard input on stdin
  (`Runner.handle_stdin`), which no task feeds multi-byte input through.
- Reporting or fixing the defect upstream in invoke.

## Acceptance Criteria

The boundary input below is a command that writes the bytes before and
after the split as separate writes, so the `→` is split between two of
invoke's reads.

- [x] Given the boundary input on stdout, when it runs through
  `context.run` with its output captured, then `result.stdout` ends with
  `→` and holds no U+FFFD.
- [x] Given the boundary input on stdout, when it runs through
  `context.run` with its output not hidden and written to a given
  `out_stream`, then the text written to that `out_stream` ends with `→` and
  holds no U+FFFD.
- [x] Given the boundary input on stderr, when it runs through
  `context.run`, then `result.stderr` ends with `→` and holds no U+FFFD.
- [x] Given one command that writes the boundary input on both stdout and
  stderr, when it runs through `context.run`, then `result.stdout` and
  `result.stderr` each end with `→` and hold no U+FFFD.
- [x] Given the boundary input run with `pty=True` and `fallback=False`, so
  that a real pty is used, when it runs, then `result.stdout` ends with `→`
  and holds no U+FFFD.
- [x] Given each of the four boundary cases above run on invoke's stock
  `Local` runner, when it runs, then the observed output ends with
  `\ufffd\ufffd\ufffd`, which shows the input does straddle a read.
- [x] Given a command that writes ASCII bytes ending in `\xe2` as one
  write, then `A`, more ASCII bytes and `\xff\xfe` as a second, when it
  runs through `context.run`, then `result.stdout` equals
  `bytes.decode("utf-8", "replace")` of those bytes.
- [x] Given a command that writes ASCII bytes ending in `\xe2` as one
  write, then `\x86` as a second, and exits, when it runs through
  `context.run`, on stdout, on stderr and with `pty=True, fallback=False`,
  then the captured output and the text written to the matching stream are
  in each case those ASCII bytes followed by exactly one U+FFFD.
- [x] Given a task registered in `tasks.ns` that runs the boundary input
  with no runner argument, when invoke's `Program` runs that task over
  `tasks.ns` as `mise run` does, then `result.stdout` ends with `→`.
- [x] Given a Vitest verbose line whose `✓` status glyph reads
  `\ufffd\ufffd\ufffd`, as in log copies saved before the fix, when
  `runner_report` reads it, then it names the test and counts it as passed,
  as it does for the intact line.
- [x] Neither the `tasks/notices.py` `_generated` docstring nor the
  `tasks/shared/ci_timing/runner_reports.py` `runner_report` docstring
  gives invoke's chunked decode or mise as a reason, and the
  `runner_report` docstring says that log copies saved before the fix carry
  U+FFFD in place of split glyphs.
- [x] Given the first `main` CI run after the fix merges, when the logs of
  both `test-unit` matrix legs (ubuntu and macOS) are fetched, then the
  `code-syntax.test.ts` line for `.hljs-diff-deleted → var(--tk-ddel)`
  holds the `→` intact in each. This corroborates the fix; the boundary
  criteria above are the verification of record, since a given run need not
  put that `→` on a read boundary. Any other U+FFFD found there is recorded
  in a separate work item, not held against this one.
  *Evidence:* run 52715624319, the first on `main` after PR #371 merged
  (commit `5d8825a9`): job 163148386278 (ubuntu, attempt 1) and job
  163172182445 (macOS, attempt 2, since attempt 1 got no runner). In each
  raw log the line holds the `→` (U+2192) intact. Neither log holds any
  U+FFFD or invalid UTF-8, so no separate work item is needed.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none. Baseline inventory and CI-timing records taken from runs
  after the fix read undamaged test names, but no open item waits on that,
  and records taken from earlier runs keep their damage either way.
- The correction of the damaged ubuntu inventory entry, made alongside
  PP-1095, holds whatever this fix does, since it describes a saved pre-fix
  copy. The reverse matters for ordering: once this fix merges, post-fix
  ubuntu runs name `.hljs-diff-deleted → var(--tk-ddel)` intact, so a
  coverage check matching them against an uncorrected inventory would report
  that test missing. The correction should land before or with this fix.
- Coupled to invoke's `Runner.read_proc_output(reader)` and
  `read_chunk_size`, which are internals of the invoke 3.0.3 pin rather than
  a documented extension point. The boundary criteria are behaviour tests
  that run against the pinned invoke, so a pin bump that changes either one
  fails them rather than silently bringing the defect back.

## Assumptions

- The streams' encoding is the one invoke already picks
  (`Runner.encoding`, UTF-8 on the CI runners and on macOS); the fix keeps
  that choice and only makes its decoding incremental.
- The `→` in the pinned `code-syntax.test.ts` line comes only from the
  Vitest test title, so its arriving intact reflects the decode. The three
  unit tests under `tests/unit/tasks/` that hold a `�` carry it in an
  assertion's expected value, not in a test name, so a passing run never
  prints it.
- Every task reaches commands through the `Context` invoke builds from
  `tasks.ns`: no module in `tasks/` calls `invoke.run`, builds its own
  `Context()` or constructs a runner, so configuring the runner on the root
  collection covers every call site.
- The defect reproduces deterministically: a one-write command of 999 ASCII
  bytes then `→` yields `a\ufffd\ufffd\ufffd` at the end of
  `result.stdout` under invoke 3.0.3, both with no pty and with a real pty
  (`pty=True, fallback=False`), and a
  `Local` subclass with an incremental decoder, registered through
  `Collection.configure({"runners": {"local": ...}})`, yields `→`
  (probed by hand while stress-testing).

## Technical Notes

- Invoke's runner is replaceable through configuration: a `Local` subclass
  registered as `runners.local` on the root collection (`ns.configure`)
  reaches every task's `Context`. Overriding `read_proc_output` to keep a
  `codecs.getincrementaldecoder(self.encoding)("replace")` per stream, and
  flushing it with `final=True` when the reader returns nothing, keeps
  invoke's streaming, capture and watcher handling unchanged. No task uses
  invoke watchers, so that is left without a criterion. Each call of
  `read_proc_output` serves one stream, so one decoder per call keeps
  stdout and stderr apart.
- Lowering `read_chunk_size` or raising it does not fix the defect; it only
  moves the boundary.
- An incremental decoder holds back up to three bytes of an incomplete
  character until the next read, so streamed output can appear a few bytes
  later than today; it never holds a whole line back.
- Python's UTF-8 decoder replaces a truncated sequence at the end of input
  with one U+FFFD (`b"\xe2\x86"` decodes to `"\ufffd"`), and the
  incremental decoder flushed with `final=True` does the same, which is what
  the end-of-stream criterion pins.

## Drafting Notes

- Took the priority as high: the defect damages test names in CI logs that
  the baseline inventory and CI timing readers consume, and it has already
  damaged one recorded entry.
- Kept `notices.py`'s write-to-file approach and changed only its stated
  reason; a generator writing its JSON to a file stays sound once the decode
  is fixed, so removing it is not needed to fix the bug.
- Kept the reproduction under Requirements, as the work item template
  places a bug's reproduction there.
- Read the "every other place in `tasks/`" search as covering code that
  decodes bytes as they stream in; whole-buffer decodes after a read has
  finished cannot split a character and are listed only to show they were
  checked.

- 2026-12-29: the user decided to leave PP-1045's merged record untouched;
  this item records the true cause and links back to PP-1045.
- 2026-12-29: the user decided that the correction of the damaged inventory
  entry, made alongside PP-1095, lands before or with this fix, the
  coordinator sequencing the merges; it stays in Dependencies.
- 2026-12-29: the user decided to word the boundary input as writing the
  bytes before and after the split as separate writes, since one write only
  straddles a read through invoke's read size and the kernel's chunking.
- 2026-12-29: the user decided to add the `tasks/CLAUDE.md` rule that every
  command runs through the task's `context`.
- 2026-12-29: answering PR #371's review, the user decided to narrow that
  rule to commands run through invoke: they go through the task's
  `context`, code never builds its own `Context` or calls `invoke.run`, and
  direct `subprocess` use stays allowed.
- 2026-12-29: following the user's decision on the boundary input, the
  coordinator reworded the invalid-bytes and cut-off criteria the same way,
  as writing the bytes before and after the split as separate writes.
- 2026-12-29: following the user's decision on the boundary input, the
  coordinator reworded the both-streams criterion the same way, as one
  command writing the boundary input on both stdout and stderr.
- 2026-12-29: answering PR #371's review, the user decided to bound invoke
  as `invoke>=3.0.3,<4`: the floor is the locked version the fix was tested
  against, the ceiling the next major, since the fix overrides invoke's
  internal `Runner.read_proc_output`.

## References

- Related: PP-1045 (recorded the U+FFFD on the ubuntu `test-unit` leg),
  PP-1014 (the baseline log copies), PP-1095 (baseline references; the
  damaged inventory entry's correction is recorded alongside it), PP-733 (the attribution artefact whose generators write to
  files)
- Evidence: `~/.local/share/accelerator/pp-1014-baseline/copies/50716900970/attempt-1/logs/job-156500024292.txt`
  at offset `0x3bb944`
- Code: `tasks/notices.py`, `tasks/shared/ci_timing/runner_reports.py`,
  `tasks/__init__.py`, invoke 3.0.3 `invoke/runners.py`
  (`Runner.read_proc_output`, `Runner.decode`)
