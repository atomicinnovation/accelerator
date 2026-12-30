---
type: "work-item"
id: "PP-1120"
external_id: "PP-1120"
aliases: ["draft-gf7a48"]
title: "Concurrent research calls join lines in the request log"
date: "2026-12-30T06:59:14+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1024", "work-item:PP-891"]
tags: ["research", "flakes", "ci"]
last_updated: "2026-12-30T06:59:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1120: Concurrent research calls join lines in the request log

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

`accelerator research fetch` appends each line of a service's
`requests.log` in two writes, the text and then the newline. When two calls
append at the same moment, two timestamps can end up joined on one line,
followed by an empty line. This has failed the macOS unit-test job twice, and
it leaves a log that a person cannot trust. Each line should go out in one
write.

## Context

- **The fault.** `ScratchDir::append_line`
  (`cli/research-adapters/src/scratch.rs`) runs `writeln!(log, "{line}")` on
  an unbuffered `File`. The file is in append mode, so each write lands whole
  at the end, but another process can write between the two.
- **Who is exposed.** Crossref's polite pool, used when a contact address is
  configured, runs up to three calls at once, and each logs its request while
  the others may be logging theirs. A call sends and logs its requests during
  its turn, which it holds through a file lock. arXiv and Crossref's public
  pool grant one turn at a time, so one call at a time writes their request
  logs. The exceptions are a filesystem that cannot lock, and a call that
  fails to open or lock its slot.
- **`contention.log` too.** It is written through the same function when a
  call gives up waiting. Those calls hold no turn, so for every service,
  several calls can write its `contention.log` together.
- **Pacing is unaffected.** No product code reads either log. Pacing keeps
  its state in `pacing-v1`, which is replaced whole under `pacing.lock`. A
  joined line therefore never changes how requests are spaced or how many run
  at once. The logs' readers are people, whom `docs-site` tells to expect one
  line per request, and the tests, which parse every line as a number.
- **CI evidence.** Both failures are on macOS, at
  `research-cli/tests/support/mod.rs:374`, with `a stamp in milliseconds:
  ParseIntError { kind: PosOverflow }`:
  - `polite_pool_calls_start_no_more_than_ten_a_second`, in the `main` run
    52594654357;
  - `each_pool_keeps_to_its_own_limits_when_both_are_busy`, in job
    162967231017 (PR #376). That job stopped at the failure, with 7,687 of
    9,236 tests not run.

  Neither run kept its `requests.log`, so the cause is inferred: the
  reproduction below gives the same error, and both tests read the log of the
  pool that runs three calls at once.

## Requirements

**Reproduction.** A throwaway program started three processes, each opening
one log in append mode and appending a 13-digit timestamp seven times, for
300 rounds on macOS:

| How each line is written        | Rounds with a damaged log | Joined lines |
|---------------------------------|---------------------------|--------------|
| `writeln!(log, "{line}")`       | 297 of 300                | 1,481        |
| One `write_all` of text and newline | 0 of 300              | 0            |

- `writeln!` made two write calls per line, of 13 bytes and 1 byte.
- Parsing a joined line as `u64` gave the CI error exactly:
  `ParseIntError { kind: PosOverflow }`.
- The number of lines was right in every damaged log, because each lost
  newline appears as an empty line. A test that only counts lines cannot see
  the fault.

**Actual behaviour.** Concurrent calls can leave a line holding two or more
timestamps, and empty lines, in `requests.log`, and likewise in
`contention.log`.

**Expected behaviour.** Every line in both logs is one whole entry, however
many calls append at once.

**Change needed.** `ScratchDir::append_line` hands the line and its newline
to the file in a single write.

**Other appends in `cli/`.** Every append to a file was checked:

| Place | Finding |
|-------|---------|
| `research-cli/src/loopback.rs`, the test clock's log | Also uses `writeln!`, but each log has one writer: the tests that set it wait for the call to finish before starting another. No fault today; not changed here |
| `vcs-test-support/src/fixture_log.rs` | Already one `write_all`, for this reason |
| `linear-client`, `jira-client` and `shortcut-client`, `cache.rs` | Named `append_line`, but each replaces the whole file atomically |
| `visualiser/server/src/orchestration/mod.rs`, the bootstrap log | Opened for append as one daemon's output; not a log that several processes add entries to |
| `visualiser/server/src/log.rs`, the server log | One process, writing through one worker thread |
| `vcs-test-support/tests/copy_fidelity.rs` | One test editing its own file |

**Flaky tests that may share this cause.** Four `research-cli` tests are known
to fail now and then on macOS. The first three are in `tests/fetch_doi.rs` and
the last is in `tests/arxiv_pacing.rs`:

| Test | Shares it? |
|------|------------|
| `polite_pool_calls_start_no_more_than_ten_a_second` | Yes, for the `PosOverflow` failure. An earlier failure, 11 starts in a second, was a timing failure and is not this fault |
| `each_pool_keeps_to_its_own_limits_when_both_are_busy` | Yes, for the `PosOverflow` failure, through its polite pool. An earlier failure, a last start 1.014 s after the first, was timing |
| `public_pool_calls_start_without_needless_waits` | No. It reads the log, but the public pool runs one call at a time. Its recorded failures are gaps of 250–500 ms on a slow runner |
| `a_killed_calls_request_still_spaces_the_next` | No. It measures arrivals at the mock server and never reads the log. Its recorded failures are gaps just under 3 s |

`polite_pool_calls_start_without_needless_waits`, also in `fetch_doi.rs`, has
no recorded failure but reads the same polite log, so it is exposed too.

## Acceptance Criteria

- [x] Given a writer that records each write it receives, when the code
      through which `ScratchDir::append_line` writes its line is given that
      writer, then the writer receives exactly one write, holding the line and
      its newline. The test needs no concurrent processes. With today's
      `writeln!` in that code it fails every time, with two writes.
- [x] `ScratchDir::append_line` writes to the log only through that code.
- [x] Given a log that already holds a line, when `ScratchDir::append_line`
      appends another, then the file holds both, each ending in one newline,
      in the order they were appended.
- [x] `requests.log` and `contention.log` are both still written through
      `ScratchDir::append_line`, and its two callers, in `pacing.rs` and
      `contention.rs`, are unchanged, so the names and line formats are too.
- [x] The tests' parsing of `requests.log` stays strict: no test skips or
      repairs a line that is not a number, and no retry is added.

## Open Questions

None.

## Dependencies

- Blocked by: none.
- Blocks: none. PP-1024 lists `fetch_doi` and `arxiv_pacing` among the flakes
  it is to fix. This item removes one cause of the `fetch_doi` failures and
  leaves the timing causes to PP-1024.
- Related: PP-891 brought in the polite pool and its three concurrent calls,
  which are already on `main`. It is background and does not block this item.

## Assumptions

- The project's scratch directory is on a local filesystem, where an
  append-mode write lands whole. A network filesystem may not guarantee this.
- A write the system cuts short, as when the disk is full, can still leave a
  partial line. That is accepted, since logging is best-effort.

## Technical Notes

- `FixtureLog::record` in `cli/vcs-test-support/src/fixture_log.rs` is the
  pattern to follow: build the line with its newline, then one `write_all`.
- Racing real processes would reproduce the fault only by luck, so the test
  counts writes through a `Write` implementation of its own.

## Drafting Notes

- The request was to fix the way the research tool appends to its request
  log. `contention.log` is included because it goes through the same
  function. The test clock's log is left alone because it has one writer.
- A joined line was first suspected of upsetting the pacing of requests. It
  does not, so this item claims no effect on users' request rates.
- Priority is high because one damaged line fails the whole macOS unit-test
  job and stops the tests after it. The effect on users is small.

## References

- Related: PP-1024, PP-891
- CI: run 52594654357; job 162967231017
- User documentation: `docs-site/src/content/docs/research.md`, "Logs"
