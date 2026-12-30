---
type: "plan"
id: "2026-12-30-PP-1120-append-each-research-log-line-in-one-write"
title: "Append Each Research Log Line in One Write Implementation Plan"
date: "2026-12-30T07:03:56+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1120"
parent: "work-item:PP-1120"
tags: ["research", "flakes", "ci"]
revision: "c388ad431445a8d7552a07888a14e28c39e3aba9"
repository: "accelerator"
last_updated: "2026-12-30T07:06:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Append Each Research Log Line in One Write Implementation Plan

## Overview

`ScratchDir::append_line` writes a line and its newline separately, so two
`accelerator research fetch` processes can join two lines in `requests.log` or
`contention.log`. This plan makes it one write, test first, in one phase.

## Current State Analysis

- `append_line` (`cli/research-adapters/src/scratch.rs:169-180`) opens the log
  in append mode and runs `writeln!(log, "{line}")` on the unbuffered `File`.
  `writeln!` issues one write for the text and one for the newline.
- It has two callers: `FilePacingGate::log_request`
  (`cli/research-adapters/src/pacing.rs:163-168`) and
  `FileContentionLog::record`
  (`cli/research-adapters/src/contention.rs:67`).
- No Rust product code reads either log, so pacing is unaffected. People read
  both, and the `research-topic` skill sends its agent to `contention.log` when
  lock contention recurs. The reader that failed in CI is the test helper
  `Project::service_requests`
  (`cli/research-cli/tests/support/mod.rs:367-376`).
- No test covers `append_line` directly. The callers' tests in
  `cli/research-adapters/tests/` append from one process, so nothing can write
  between the text and its newline, and they pass with the fault present.

## Desired End State

Each call to `append_line` hands the file one buffer that ends in the newline.
A unit test counts the writes and fails if the line is ever split again.

### Key Discoveries:

- In a throwaway program with three processes on macOS, `writeln!` damaged the
  log in 297 of 300 rounds, and one `write_all` in none. A joined line gave the
  CI error, `ParseIntError { kind: PosOverflow }`.
- `FixtureLog::record` (`cli/vcs-test-support/src/fixture_log.rs:92-107`)
  already appends this way, and is the pattern to follow.
- The test below was tried outside the repository. It failed on the `writeln!`
  form, with writes of 13 bytes and 1 byte, and passed on the `write_all` form.

## What We're NOT Doing

- Changing the test clock's log in `cli/research-cli/src/loopback.rs`. It has
  one writer.
- Changing the two callers, the log names or the line formats.
- Loosening the tests' parsing, or adding retries.
- Adding a test that races processes. It would pass or fail by luck.
- Fixing the timing failures of the same tests, which stay with PP-1024.
- Locking the logs, or limiting their size.

## Implementation Approach

`append_line` opens its own `File`, so a test cannot see its writes. Extract
the write into a private function over `impl Write`, with `writeln!` unchanged.
The new test then fails for the right reason before the fix goes in. The
function is named `write_whole_line`, so that the single write reads as
deliberate and is not tidied back to `writeln!`.

## Phase 1: Write each line whole

### Overview

One commit: the extraction, two tests, the fix and a changelog entry.

### Changes Required:

#### 1. Cover what `append_line` does today

**File**: `cli/research-adapters/tests/scratch.rs`
**Changes**: Add a test that must keep passing through every later step. It
passes on today's code.

```rust
#[test]
fn appended_lines_follow_those_already_there_each_on_its_own_line() {
    let scratch = Scratch::new();
    scratch.write("log", "first\n");
    let dir = scratch.dir();

    dir.append_line("log", "second").expect("appended");
    dir.append_line("log", "third").expect("appended");

    assert_eq!(
        scratch.read("log").as_deref(),
        Some("first\nsecond\nthird\n")
    );
}
```

#### 2. Extract the write

**File**: `cli/research-adapters/src/scratch.rs`
**Changes**: Import `Write` by name instead of `Write as _`, move the
`writeln!` unchanged into a private function, and call it from `append_line`.
Behaviour does not change.

```rust
use std::io::Write;
```

```rust
            .and_then(|mut log| write_whole_line(&mut log, line))
```

```rust
fn write_whole_line(log: &mut impl Write, line: &str) -> std::io::Result<()> {
    writeln!(log, "{line}")
}
```

#### 3. Red: one line, one write

**File**: `cli/research-adapters/src/scratch.rs`
**Changes**: Add a unit test module at the end of the file. The test fails with
two writes where one is expected.

```rust
#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use std::io::Write;

    use super::write_whole_line;

    #[derive(Default)]
    struct WriteRecorder {
        writes: Vec<Vec<u8>>,
    }

    impl Write for WriteRecorder {
        fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
            self.writes.push(bytes.to_vec());
            Ok(bytes.len())
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn a_line_and_its_newline_go_out_in_one_write() {
        let mut log = WriteRecorder::default();

        write_whole_line(&mut log, "1798598059379").expect("written");

        assert_eq!(log.writes, [b"1798598059379\n".to_vec()]);
    }
}
```

#### 4. Green: build the line, then write it

**File**: `cli/research-adapters/src/scratch.rs`

```rust
fn write_whole_line(log: &mut impl Write, line: &str) -> std::io::Result<()> {
    log.write_all(format!("{line}\n").as_bytes())
}
```

#### 5. Changelog

**File**: `CHANGELOG.md`
**Changes**: Add an entry under `[Unreleased]`, `### Fixed`:

```markdown
- **Research calls that run at once no longer join lines in their logs.**
  `accelerator research fetch` wrote each line of a service's `requests.log`
  and `contention.log` in two parts, so two calls could leave two entries on
  one line and an empty line after them. Each entry now goes out whole. The
  spacing of requests was never affected.
```

### Success Criteria:

#### Automated Verification:

- [ ] Before step 4, the new unit test fails, showing two writes:
      `mise run test:unit:cli --filter
      'test(a_line_and_its_newline_go_out_in_one_write)'`
- [ ] After step 4, the same command passes.
- [ ] The crate's tests pass:
      `mise run test:unit:cli --filter 'package(research-adapters)'`
- [ ] The tests that failed in CI pass: `mise run test:unit:cli --filter
      'binary_id(accelerator-research::fetch_doi) & test(pool)'`
- [ ] `mise run public-api:check` passes with no snapshot change, because
      `write_whole_line` is private.
- [ ] `jj diff --stat` lists only `scratch.rs`, `tests/scratch.rs` and
      `CHANGELOG.md`, apart from this plan and the work item. So the callers
      and the tests' strict parsing are unchanged.
- [ ] The bare `mise run` exits 0.

#### Manual Verification:

- [ ] In the diff, `append_line` writes to the log only through
      `write_whole_line`.

---

## Testing Strategy

### Unit Tests:

- One line reaches the writer as one write that includes its newline.

### Integration Tests:

- `ScratchDir::append_line` keeps what the file holds and ends each line with
  one newline.
- The existing pacing and contention tests cover both callers.
- The `fetch_doi` pool tests run real concurrent processes. A pass supports the
  fix but does not prove it, because the fault was intermittent. The unit test
  is the proof.

## Performance Considerations

One write per line instead of two, and one small allocation.

## Migration Notes

None. Lines already joined in an existing log stay as they are. No Rust
product code parses them, and a person or agent reading `contention.log` can
still see the reason each line names.

## References

- Original work item:
  `meta/work/PP-1120-concurrent-research-calls-join-lines-in-the-request-log.md`
- Similar implementation: `cli/vcs-test-support/src/fixture_log.rs:92-107`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Append each log line and its newline in one write

- **Decided in**: plan
- **Status**: active
- **Alternatives**: lock the log around `writeln!`; wrap the file in a
  buffered writer
- **Why**: an append-mode write lands whole on a local filesystem, so one
  write is enough and needs no lock.
- **Cost**: one small allocation per line. A network filesystem may still
  join lines.
- **Enforced at**: `cli/research-adapters/src/scratch.rs` —
  `log.write_all(format!("{line}\n").as_bytes())`
- **Pinned by**:
  `cli/research-adapters/src/scratch.rs::a_line_and_its_newline_go_out_in_one_write`

### D2: Count the writes instead of racing processes

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a test that starts several processes and reads the log
- **Why**: a race passes or fails by luck. A recorded write shows the fault
  every time.
- **Cost**: a private function exists so that a test can pass its own writer.
- **Enforced at**: `cli/research-adapters/src/scratch.rs` —
  `fn write_whole_line(log: &mut impl Write, line: &str)`
- **Pinned by**:
  `cli/research-adapters/src/scratch.rs::a_line_and_its_newline_go_out_in_one_write`
