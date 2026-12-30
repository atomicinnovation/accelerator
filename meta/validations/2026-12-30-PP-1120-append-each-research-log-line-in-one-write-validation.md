---
type: "plan-validation"
id: "2026-12-30-PP-1120-append-each-research-log-line-in-one-write-validation"
title: "Validation Report: Append Each Research Log Line in One Write Implementation Plan"
date: "2026-12-30T11:20:55+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1120-append-each-research-log-line-in-one-write"
tags: ["research", "flakes", "ci"]
last_updated: "2026-12-30T11:20:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Append Each Research Log Line in One Write

### Implementation Status

✓ Phase 1: Write each line whole - Fully implemented

### Automated Verification Results

Run after the rebase onto `main` at `819e8f6a`, unless stated:

✓ The new unit test fails with `writeln!` put back, with writes of 13 bytes and 1 byte, and passes with the fix restored
✓ `mise run test:unit:cli --filter 'package(research-adapters)'`: 302 passed
✓ `mise run test:unit:cli --filter 'binary_id(accelerator-research::fetch_doi) & test(pool)'`: 8 passed
✓ `mise run fix` changes no file, and `mise run check` exits 0, `public-api:check` included, with no snapshot change
✓ The bare `mise run` exited 0 before the rebase. It was not repeated, because the rebase brought in no change under `cli/`

### Code Review Findings

#### Matches Plan:

- `append_line` opens the log in append mode and writes only through `write_whole_line`, which builds the line with its newline and makes one `write_all` call
- `append_line` has two callers, `FilePacingGate::log_request` for `requests.log` and `FileContentionLog::record` for `contention.log`. Both are unchanged, and no other product code writes either log
- Neither caller passes a line that holds a newline
- The tests' strict parsing of `requests.log` is unchanged, and no retry was added
- An error from the write still reaches the caller as a one-line description. The caller reports it and the fetch carries on

#### Deviations from Plan:

None.

#### Potential Issues:

- If the system accepts only part of a line, `write_all` sends the rest in a second write, and another process could write between the two. If that second write fails, the part already written stays, and the next entry follows it on the same line. A throwaway program with a scripted writer showed both. The work item accepts this, and `writeln!` behaved the same way
- An interrupted write that wrote nothing is retried whole, so the line still goes out in one write

### Manual Testing Required:

None. The plan's one manual check, that `append_line` writes only through `write_whole_line`, was made by reading the code.

### Recommendations:

None.
