---
type: "work-item"
id: "draft-1b79wn"
title: "Decode a Command's Streamed Output Across Invoke's Read Boundaries"
date: "2026-12-29T17:11:27+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1045", "work-item:PP-1095"]
tags: ["build-system", "ci"]
last_updated: "2026-12-29T17:11:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-1b79wn: Decode a Command's Streamed Output Across Invoke's Read Boundaries

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Invoke reads a command's stdout and stderr in 1000-byte reads and decodes
each read on its own, so a multi-byte UTF-8 character that straddles two
reads turns into U+FFFD replacement characters. Every `context.run` in
`tasks/` is affected, both in what it echoes to the CI log and in the
`result.stdout`/`result.stderr` a task then parses. CI logs, and the
baseline records read from them, carry damaged test names as a result.

## Context

- Invoke 3.0.3 (the version `uv.lock` pins) has
  `Runner.read_chunk_size = 1000`, and `Runner.read_proc_output` yields
  `self.decode(data)` for each read, where `decode` is
  `data.decode(self.encoding, "replace")`. No decoder state carries from one
  read to the next. The same generator feeds the echo to `out_stream`/
  `err_stream` and the captured `result.stdout`/`result.stderr`, so both are
  damaged the same way.
- Evidence: in the saved baseline log copy
  `~/.local/share/accelerator/pp-1014-baseline/copies/50716900970/attempt-1/logs/job-156500024292.txt`,
  offset `0x3bb944` holds `EF BF BD` three times where a `→` (U+2192,
  `E2 86 92`) stood in the Vitest test name
  `code-syntax.test.ts > … > .hljs-diff-deleted → var(--tk-ddel)`. Three
  replacement characters for one three-byte character is the signature of a
  split after its first byte: the lone lead byte decodes to one U+FFFD and
  each orphaned continuation byte to one more. Fresh CI runs still show stray
  U+FFFD elsewhere.
- `test:unit:frontend` runs Vitest through `context.run` without `hide`,
  so invoke decodes Vitest's output before mise prefixes and forwards it.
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

Reproduction:

1. Run, through an invoke `Context`, a command whose output puts a
   multi-byte UTF-8 character across a 1000-byte read boundary, for example
   999 ASCII bytes followed by `→`.
2. Read the echoed output and `result.stdout`.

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
  holds: `notices.py` no longer cites invoke's chunked decode, and
  `runner_reports.py` no longer blames mise. `runner_report` keeps reading
  lines by their shape, since saved and sealed CI log copies taken before
  the fix still carry U+FFFD.

Out of scope:

- Correcting the damaged baseline inventory entry or any saved log copy;
  PP-1095's work records that correction, and sealed copies stay read-only.
- Editing PP-1045's merged record of the cause.
- Invoke's decoding of a user's keyboard input on stdin
  (`Runner.handle_stdin`), which no task feeds multi-byte input through.
- Reporting or fixing the defect upstream in invoke.

## Acceptance Criteria

- [ ] Given a command that writes, in one write, 999 ASCII bytes then `→`
  on stdout, so that the `→` straddles invoke's first 1000-byte read and its
  second, when a task runs it through `context.run` with its output
  captured, then
  `result.stdout` ends with `→` and holds no U+FFFD.
- [ ] Given the same command, when a task runs it through `context.run`
  with its output echoed, then the echoed text holds `→` and no U+FFFD.
- [ ] Given the same command writing to stderr instead, when it runs, then
  `result.stderr` holds `→` and no U+FFFD.
- [ ] Given the same command run with `pty=True`, when it runs, then
  `result.stdout` holds `→` and no U+FFFD.
- [ ] Given a command whose output holds a byte sequence that is invalid
  UTF-8 mid-stream, when it runs, then each invalid sequence decodes to
  U+FFFD exactly as `bytes.decode("utf-8", "replace")` would decode the
  whole output.
- [ ] Given a command whose output ends partway through a multi-byte
  character, when it runs, then the output ends with one U+FFFD.
- [ ] Given the task namespace `tasks.ns`, when a task's `Context` runs a
  local command, then it uses the incremental decoding, with no call site
  opting in.
- [ ] The docstrings of `tasks/notices.py` `_generated` and
  `tasks/shared/ci_timing/runner_reports.py` `runner_report` no longer give
  invoke's chunked decode or mise as a reason, and `runner_report` still
  reads a line by its shape.
- [ ] Given the first `main` CI run after the fix merges, when the log of
  each `test-unit` matrix leg (ubuntu and macOS) is fetched, then neither
  holds an `EF BF BD` byte sequence.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: none.

## Assumptions

- The streams' encoding is the one invoke already picks
  (`Runner.encoding`, UTF-8 on the CI runners and on macOS); the fix keeps
  that choice and only makes its decoding incremental.
- No tool in the `test-unit` job emits U+FFFD in its own output, so its
  absence from the post-merge log is a fair check of the fix. The three
  unit tests under `tests/unit/tasks/` that hold a `�` carry it in an
  assertion's expected value, not in a test name, so a passing run never
  prints it.
- Every task reaches commands through the `Context` invoke builds from
  `tasks.ns`: no module in `tasks/` calls `invoke.run`, builds its own
  `Context()` or constructs a runner, so configuring the runner on the root
  collection covers every call site.
- The defect reproduces deterministically: a one-write command of 999 ASCII
  bytes then `→` yields `a\ufffd\ufffd\ufffd` at the end of
  `result.stdout` under invoke 3.0.3, both with and without a pty, and a
  `Local` subclass with an incremental decoder, registered through
  `Collection.configure({"runners": {"local": ...}})`, yields `→`
  (probed by hand while stress-testing).

## Technical Notes

- Invoke's runner is replaceable through configuration: a `Local` subclass
  registered as `runners.local` on the root collection (`ns.configure`)
  reaches every task's `Context`. Overriding `read_proc_output` to keep a
  `codecs.getincrementaldecoder(self.encoding)("replace")` per stream, and
  flushing it with `final=True` when the reader returns nothing, keeps
  invoke's echo, capture and watcher handling unchanged. Each call of
  `read_proc_output` serves one stream, so one decoder per call keeps
  stdout and stderr apart.
- Lowering `read_chunk_size` or raising it does not fix the defect; it only
  moves the boundary.
- An incremental decoder holds back up to three bytes of an incomplete
  character until the next read, so an echoed line can appear a few bytes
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
- Read the "every other place in `tasks/`" search as covering code that
  decodes bytes as they stream in; whole-buffer decodes after a read has
  finished cannot split a character and are listed only to show they were
  checked.

## References

- Related: PP-1045 (recorded the U+FFFD on the ubuntu `test-unit` leg),
  PP-1095 (baseline references; records the damaged inventory entry's
  correction), PP-733 (the attribution artefact whose generators write to
  files)
- Evidence: `~/.local/share/accelerator/pp-1014-baseline/copies/50716900970/attempt-1/logs/job-156500024292.txt`
  at offset `0x3bb944`
- Code: `tasks/notices.py`, `tasks/shared/ci_timing/runner_reports.py`,
  `tasks/__init__.py`, invoke 3.0.3 `invoke/runners.py`
  (`Runner.read_proc_output`, `Runner.decode`)
