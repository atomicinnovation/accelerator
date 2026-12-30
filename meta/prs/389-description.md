---
type: "pr-description"
id: "389"
title: "[PP-1120] Write each research log line in one write"
date: "2026-12-30T11:22:41+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1120"
parent: "work-item:PP-1120"
relates_to: ["work-item:PP-1024", "work-item:PP-891"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/389"
pr_number: 389
tags: ["research", "flakes", "ci"]
revision: "7c19a287535f420e7dc671305cd687fabaf2b1f6"
repository: "accelerator"
last_updated: "2026-12-30T13:00:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1120] Write each research log line in one write

## Summary

`accelerator research fetch` wrote each line of a service's `requests.log` and
`contention.log` in two parts, the text and then the newline. Two calls running
at once could leave two timestamps on one line, with an empty line after them.
This failed the macOS unit-test job twice. Each line now goes out in one write.

## Changes

- `ScratchDir::append_line` (`cli/research-adapters/src/scratch.rs`) writes
  through a new private function, `write_whole_line`. It builds the line with
  its newline and makes one `write_all` call.
- A unit test gives that function a writer that records each write, and expects
  exactly one.
- A second test checks that appended lines follow those already in the file,
  each on its own line.
- `CHANGELOG.md` has an entry under Fixed.

The rest is records: the work item, its plan, their reviews, the validation
report and the Linear sync state.

## Context

- Work item: `meta/work/PP-1120-concurrent-research-calls-join-lines-in-the-request-log.md`
- Plan: `meta/plans/2026-12-30-PP-1120-append-each-research-log-line-in-one-write.md`
- Validation: `meta/validations/2026-12-30-PP-1120-append-each-research-log-line-in-one-write-validation.md`

Both CI failures were a `PosOverflow` when a test read a joined timestamp. The
cause is inferred, because neither run kept its log. A throwaway program with
three processes gave the same error: the old form damaged 297 of 300 logs, and
the new form none.

No product code reads either log, so the spacing of requests was never
affected.

## Testing

Run on macOS after the rebase onto #385, unless stated:

- [x] With the old `writeln!` put back, the new unit test fails with two
      writes. This was tried before the rebase. With the fix it passes.
- [x] `mise run test:unit:cli --filter 'package(research-adapters)'`: 302
      passed.
- [x] The eight `fetch_doi` pool tests pass, including the two that failed in
      CI. They run real concurrent calls, but the fault was intermittent, so
      the unit test is the proof.
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the
      top of the stack, #390, which holds this PR's commits. Only the stack's
      PR descriptions changed after that run.

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389,
  #383, #387 and #390 are stacked in this order on #384. This PR sits on #385
  and holds the commits below it until they merge. #390 is merged with a merge
  commit, which brings all eight to `main`.
- **Short writes.** If the system accepts only part of a line, as when the disk
  is full, `write_all` sends the rest in a second write. A line can then still
  be split or left partial. The work item accepts this, because logging is
  best-effort. An error is still reported and the fetch carries on, as before.
- **Network filesystems.** One write lands whole on a local filesystem. A
  network filesystem may not guarantee that.
- **Other flakes stay.** The timing failures of the same tests are a separate
  cause, and remain with PP-1024.
