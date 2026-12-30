---
type: "pr-review"
id: "389-review-1"
title: "[PP-1120] Write each research log line in one write"
date: "2026-12-30T11:37:41+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:389"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 389
tags: ["research", "flakes", "ci"]
last_updated: "2026-12-30T11:37:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #389 - [PP-1120] Write each research log line in one write

**Verdict:** COMMENT

The fix is correct and as small as it can be. Both logs are written only through `ScratchDir::append_line`, which now makes one `write_all` call on a file opened in append mode. I found no fault in the code or its tests. Two suggestions concern wording only, and neither needs to hold up the merge. The macOS jobs were still queued when this was written. They matter most, because both recorded failures were on macOS.

### Strengths

- ✅ One write on every path. `requests.log` and `contention.log` each have one writer in product code, and both go through `write_whole_line`. No caller passes a line that holds a newline.
- ✅ Concurrent appends cannot overwrite each other on a local filesystem, because the file is opened with `append(true)`. In a throwaway test, three threads appended through separate opens for 300 rounds. The old `writeln!` damaged 289 logs; the fix damaged none.
- ✅ The tests catch the fault. With `writeln!` put back, the new unit test fails with two writes. If `append_line` stops using the helper, the crate does not compile, because the helper is then unused. If the append flag is dropped, the new file test and three existing tests fail.
- ✅ Errors behave as the work item says. A short write is completed by a second write, an interrupted write is retried whole, and a full disk or a zero-length write is returned as an error. Both callers report the error and carry on.
- ✅ The readers agree. The tests still parse every line strictly, no product code reads either log, and the format in `docs-site` is unchanged.
- ✅ Both quoted CI failures show the `PosOverflow` error at the line the work item gives.

### General Findings

- 🔵 **Test Coverage** (suggestion, no action needed): no test covers `append_line` when the write fails or is short. That gap is older than this PR, and the behaviour is that of the standard `write_all`.

## Inline Comments

### `CHANGELOG.md:1412` — "Goes out whole" promises slightly more than the code does
**Severity**: suggestion | **Confidence**: high | **Lens**: Documentation

"Each entry now goes out whole" has no exception. The work item and the PR description both accept one: if the system takes only part of a line, as when the disk is full, `write_all` sends the rest in a second write, and another call can write between the two. A network filesystem may not keep even a single write whole.

**Impact**: small. A reader who later finds a split line would think the fix had failed.

**Suggestion**: say what the code does, for example "Each entry now goes out in one write."

---

### `meta/work/PP-1120-concurrent-research-calls-join-lines-in-the-request-log.md:46` — A second case also lets calls log without a turn's lock
**Severity**: suggestion | **Confidence**: high | **Lens**: Documentation

"The one exception is a filesystem that cannot lock" leaves out a case. `FilePacingGate::try_serve` also gives an unlocked turn when a single call fails to open or lock its slot file, for example when it has run out of file descriptors. `docs-site/src/content/docs/research.md` names both: "on a filesystem without working `flock` or after a per-call lock error".

**Impact**: none on the fix, which covers every caller. Only the account of who was exposed is slightly narrow.

**Suggestion**: "The exceptions are a filesystem that cannot lock, and a call that fails to open or lock its slot."

## Per-Lens Results

### Correctness

**Summary**: The single write and the append flag together close the gap for both logs. Short, interrupted and failed writes behave as the work item says.

**Comments**: none.

### Test Coverage

**Summary**: The unit test is deterministic and fails without the fix. Dropping the append flag or bypassing the helper is also caught. The PR's own runs were repeated in a separate copy: the 302 tests of `research-adapters` and the eight `fetch_doi` pool tests pass.

**General Findings**: a failed or short write in `append_line` has no test (suggestion; older than this PR).

### Code Quality

**Summary**: One private function with a clear name, following `FixtureLog::record`. No public interface changes and no comments were needed.

**Comments**: none.

### Documentation

**Summary**: The documents match the code, apart from two small wording points. The claims about CI, test counts and the rebase were checked and hold. The Linear sync state adds only the PP-1120 entry.

**Comments**: the two inline comments above.
