---
type: "pr-review"
id: "407-review-2"
title: "[PP-1125] Merge only the commit that the user approved"
date: "2026-12-31T17:45:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:407"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "security", "test-coverage", "usability"]
review_number: 2
pr_number: 407
tags: ["skills", "orchestration", "land-pr", "approval"]
last_updated: "2026-12-31T17:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #407 - [PP-1125] Merge only the commit that the user approved (second review)

**Verdict:** COMMENT

**Safe to merge: yes.** This review judges only the fixes for the first review (`dfacedf7` to `d5911ddb`). The scripts and documents of the three skills are the same at the present head, `ec229984`. I found no way to merge a commit that the user did not approve. One fix is incomplete: a withdrawal during the merge call can be reported as done while the merge still happens. Close that before a run with merge authority relies on it; reversing two steps in a text removes most of it.

Checked: 883 tests of the three suites pass. Of thirteen deliberate faults in a scratch copy, twelve were caught; the other is a finding below.

### Strengths
- ✅ While the watch runs, a withdrawal waits for GitHub's answer. All changes to an existing `state.json` take the lock, and it ends with a killed process.
- ✅ No approval came in through `run_state.py`: a parent path, a part of the value, a doubled slash, a new item, a list, two changes in one call, `unset` and `init` were all refused.
- ✅ `give` after a completed `withdraw` or a lapse needs a new question.
- ✅ The question names the earlier approval, why it ended, the new commits, the changed files and what nobody reviewed. Outside text is labelled, and marked when cut.

### General Findings
- 🔵 **Test Coverage**: no test fails when the 60-second limit of `gh pr merge` is removed (`watch_pr.py:233`). Without it, a hanging `gh` holds the record for ever.
- 🔵 **Correctness**: `run_state.py set items/<key>/approved false` still works and keeps the questions file, so `give` accepts the old question again. No text tells anybody to do this now. `unset` has the same effect.
- 🔵 **Correctness**: scripts of an older checkout and this lock do not see each other. The plan names this cost, but no text says to stop old watches before the update.

## Inline Comments

### `.claude/skills/orchestrate-work/reference/landing.md:28` — Stopping the watch first frees the lock while the merge still runs
**Severity**: major | **Confidence**: high | **Lens**: Correctness

The lock now makes a withdrawal wait until GitHub has answered. But this step stops the watch first, and `gh` does not inherit the lock. If the watch is stopped during its merge call, the lock is free at once and `gh` can carry on.

I ran this with a `gh` that takes four seconds. After SIGTERM and after SIGKILL to the watch, `withdraw` printed `withdrawn: <commit>` with exit status 0, and the merge finished four seconds later. Without the stop, `withdraw` waited and returned only after the merge. A stop that also ends `gh` has a smaller gap: a request that was already sent can still merge.

**Impact**: the user can be told that the approval is withdrawn while the pull request still merges. A check for a merge right after the withdrawal can come too early, and no watch is left to see it. No commit merges that the user did not approve. The window is the length of one merge call.

**Suggestion**: run `withdraw` first and stop the watch only if that keeps failing; a watch that still runs then ends with 8. Also pass the lock's descriptor to `gh pr merge` (`pass_fds`), so that a killed watch keeps the record locked until `gh` ends. I tried that on the scratch copy, and the withdrawal then waited for the merge. After the 60-second limit, or a kill of both, the outcome is unknown: read the pull request again before telling the user.

---

### `.claude/skills/orchestrate-work/reference/landing.md:59` — A closed pull request is recorded as if the user took the approval back
**Severity**: minor | **Confidence**: high | **Lens**: Usability

`withdraw --open-decision` always records `withdrawn_by: the user`. This row uses it when somebody closed the pull request. If it is reopened, the question says "You then took that approval back", which is not true. I ran it, and it printed that line.

**Suggestion**: record who withdrew separately from the open decision, and print the reason here.

---

### `.claude/skills/land-pr/scripts/watch_pr.py:514` — A line is reported inside the lock, by a command without a time limit
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

`say` calls `accelerator corpus metadata derive` for the time when `--events` is given, as the watch command in `orchestrate-work` does. That call has no limit, and here it runs while the whole run's record is locked. With an `accelerator` that hangs, `withdraw` ended with `another process is changing the run's record`. The same holds for a refusal inside the lock.

**Suggestion**: decide inside the lock and report after it, or give the call a limit.

---

### `.claude/skills/orchestrate-work/scripts/approval.py:100` — `give` does not look again at the question when it writes
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

`give` checks the question, then asks GitHub for the diff, which can take more than 20 seconds with its retries, and then writes the approval without a second check. I withdrew the approval in between: `withdraw` succeeded, and `give` then wrote the approval back and removed `lapsed_approval`. The open decision stays and holds the merge until it is removed. After that, the item can merge without a new question.

**Suggestion**: inside `approved`, refuse when the item's `questions`, `approved` or `lapsed_approval` changed since they were read.
