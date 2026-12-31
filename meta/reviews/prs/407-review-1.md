---
type: "pr-review"
id: "407-review-1"
title: "[PP-1125] Merge only the commit that the user approved"
date: "2026-12-31T16:41:08+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:407"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage", "usability"]
review_number: 1
pr_number: 407
tags: ["skills", "orchestration", "land-pr", "approval"]
last_updated: "2026-12-31T16:41:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #407 - [PP-1125] Merge only the commit that the user approved

**Verdict:** COMMENT

**Safe to merge: yes.** I found no way in which a push from outside the run merges on an approval for another commit. The findings are gaps around that guard: a missing test for the decisive flag, an approval that a step can write by hand, a withdrawal that a stale lock can stop, and a question that says too little after a repair. The four major ones should be closed before a run with merge authority relies on this.

Checked: 836 tests of the three suites pass. Of twelve deliberate faults in a scratch copy, nine were caught; one of the other three changes nothing, and two are findings below. The fingerprint was run on the diffs of 45 pull requests of this repository: 44 could be read, and one was refused (PR 370).

### Cross-Cutting Themes
- **The last guard rests on one untested flag** (flagged by: test coverage, correctness)
- **The approval question must carry the whole decision** (flagged by: usability, security): after a repair, a sync commit or a crafted commit text it says less than the user needs.

### Strengths
- ✅ The merge names the approved commit, not the head that was seen, so GitHub refuses any other head. The record is read again as the last act before the merge.
- ✅ A carry-over compares with the diff that the user saw, never with the last carried one, and ends the approval on every doubt: binary, cut, refused, duplicate or empty content.
- ✅ The slow comparison runs outside the lock, and the approval is replaced only if it is still the one that was read.
- ✅ `give` takes only the full commit that the last question names. `true` counts nowhere as an approval.
- ✅ Text from outside is one line without back quotes or direction marks, and no script passes an argument to a shell.

### General and Additional Findings
- 🔵 **Usability**: `recovery-and-hand-over.md` still says to ask again for every approval in an earlier record, because the pull request may have changed. An approval now names its commit, so a crash between `give` and `continue` costs a needless question. `approval.py status` could decide it.
- 🔵 **Security**: a pull request that somebody else merged at another head is reported as `merged` and the item as landed. The user is not told that the merged commit is not the approved one (`watch_pr.py:336`).
- 🔵 **Security**: line numbers and hunk headings are not in the fingerprint. The same lines moved from a job `deploy_docs` to a job `deploy_prod` with the same lines around them gave the same fingerprint. The plan accepts this (D22), and an outside push cannot use it by itself, since the start commit must be the approved one. To keep the heading text would catch many such cases.
- 🔵 **Correctness**: a 404 from the compare endpoint just after the push ends the approval at once, although GitHub has just named that commit as the head. The head is read up to six times, the comparison once (`approval.py:183`).
- 🔵 **Correctness**: two equal `Commit:` lines in one round void a go-ahead (`approval.py:106`). Compare the distinct commits.
- 🔵 **Usability**: "the branch's tip" can mean the local or the fetched tip (`land-pr/SKILL.md:161`), and the commits for `question` come from a step report that this stage writes only later.
- 🔵 **Test Coverage**: no CI lane runs these suites. The rehearsal of Phase 5, and a real refusal of a moved head by GitHub, are still open.

## Inline Comments

### `.claude/skills/land-pr/scripts/watch_pr.py:484` — The flag that binds the merge to the approved commit has no test
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

`GitHub.merge` passes `--match-head-commit <commit>`, and that is the only guard against a push between the last look and the merge. No test runs `GitHub.merge`: every watch test injects a fake. I removed the flag and its value in a scratch copy, and all 766 tests of the two suites still passed.

**Impact**: a later edit can bring back the fault that this PR fixes, with every test green.

**Suggestion**: replace `subprocess.run`, call `GitHub("o/r").merge("17", "merge", APPROVED)`, and assert the exact argument list.

---

### `.claude/skills/orchestrate-work/scripts/item_status.py:161` — A step can still write a valid approval by hand
**Severity**: major | **Confidence**: high | **Lens**: Security

The glossary says that only `approval.py` writes an approval, but `run_state.py set <run dir> items/a/approved '{"commit":B,"seen":B,"at":T}'` succeeds without `--as coordinator`. `approval.py status` then prints `approved B`. The questions file is never checked. I ran this on a scratch record.

**Impact**: a landing agent that is confused, or steered by text in a review comment, can leave an approval that nobody gave. The watch then merges on it. An agent with a shell could also edit the file, so this is a second line of defence, but it is the cheap one.

**Suggestion**: let `run_state.py set` refuse every value of `items/<key>/approved` but `false`, also when a parent path is set. `approval.py` writes through `amend_item` and is not affected. Consider `--as coordinator` for `items/<key>/level` too, since a lower level removes the need for an approval.

---

### `.claude/skills/orchestrate-work/reference/landing.md:27` — A withdrawal that cannot be written leaves the watch free to merge
**Severity**: major | **Confidence**: medium | **Lens**: Correctness

The withdrawal needs the run's lock, but the watch reads the record without it. A process that is killed inside the lock leaves `.lock` behind. On a scratch record in that state, the `set` of this step ended with `TimeoutError` and the approval stayed. A running watch would still merge. The step does not say what to do then, and no document says how a stale lock is cleared.

**Impact**: the user says "do not merge", and the run can still merge.

**Suggestion**: stop the item's watch first, then write the withdrawal, and start no watch until the write has succeeded. Say how to recognise and remove a lock whose owner is gone.

---

### `.claude/skills/orchestrate-work/scripts/approval_question.py:52` — After a repair, the question does not mention the earlier approval
**Severity**: major | **Confidence**: high | **Lens**: Usability

These facts are printed only when the record holds `lapsed_approval`. When the run changes the code itself (`repair`, or a conflict in `update`), `/land-pr` unsets `approved` and nothing keeps the commit. I ran `question --pushed B --reviewed A` on such a record with B as the head: it printed the `Commit:` line and nothing else, not even that B was not reviewed.

**Impact**: the user who approved A is asked about B without being told what changed since. That invites an approval of something they have not looked at.

**Suggestion**: keep the withdrawn approval (for example `approval.py withdraw`, with commit, time and reason) and print the same facts and compare link as after a lapse. Print the "not reviewed" line whenever `--reviewed` is not the head.

---

### `.claude/skills/orchestrate-work/scripts/approval_question.py:128` — The list of differing files leaves out the sync record without saying so
**Severity**: minor | **Confidence**: high | **Lens**: Security

The note that the sync record is not compared appears only when no other file differs. If an outside push changes `a.py` and `last-sync.json`, the question names only `a.py`.

**Suggestion**: print the note in both cases, or compare without the exclusion here. The exclusion is needed to decide a carry-over, not to inform the user.

---

### `.claude/skills/orchestrate-work/scripts/approval_question.py:142` — Text from outside is cut or emptied without a mark
**Severity**: minor | **Confidence**: high | **Lens**: Security

`quoted` drops everything after the first line, all non-printable characters and everything after 200 characters, and shows no sign of it. A commit message that starts with a line break and an author name of zero-width characters gave this line: ``- New commit bbbbbbbbbbbb, which gives its author as ``: `` ``. A subject of two Hangul fillers looks blank too, since `isprintable` accepts them.

**Impact**: whoever pushed can hide what the commit says. The commit itself is still listed, so this hides a text, not a change.

**Suggestion**: use the first line that holds visible text, mark each cut with an ellipsis, and print a fixed text such as `(no readable text)` when nothing is left.

---

### `.claude/skills/orchestrate-work/reference/landing.md:34` — A sync commit is not recorded as the run's own commit
**Severity**: minor | **Confidence**: high | **Lens**: Usability

Whoever makes the sync commit notes the tip, pushes and runs the carry-over, but is not told to name the pushed commit in a step report. A later question takes `--pushed` from the last report, so it names the commit before the sync.

**Impact**: when the sync commit ends the approval, the question waits about 50 seconds for the old commit to be the head. It then warns that the head can hold commits from somebody else, although the run pushed it.

**Suggestion**: have the maker write the pushed commit to a step report as the run's own.

---

### `.claude/skills/advance-work-item/SKILL.md:125` — The branch's tip is noted before any fetch
**Severity**: minor | **Confidence**: medium | **Lens**: Security

`/land-pr` ("Stage: update") says to fetch and then to note the tip. This step notes the tip first and names no fetch. In jj a later fetch can advance the bookmark, so an outside commit gets into the rebase while `--from` still names the approved commit. Only the diff comparison is then left, and it does not see the sync record's content, a commit with its revert, or a hunk that moved to an identical place.

The step also lacks the rule to run a failed carry-over up to three times, so one short outage costs a question.

**Suggestion**: use the order and the retry rule of `/land-pr`.

---

### `.claude/skills/orchestrate-work/scripts/run_state.py:238` — The lock around an approval change has no test
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I replaced `with _locked(...)` in `amend_item` by `if True:` in a scratch copy, and all 766 tests passed. Without the lock a carry-over could overwrite a withdrawal that is written at the same moment.

**Suggestion**: hold the lock, call `amend_item(..., patience=0.05)`, and expect `TimeoutError` and an unchanged record.

---

### `.claude/skills/orchestrate-work/reference/involvement-levels.md:39` — The coordinator's table contradicts this exception
**Severity**: minor | **Confidence**: high | **Lens**: Usability

This text says that a landing stage which returns `ready` without a question is no case for a pause. The `done` row in section 4 of `orchestrate-work/SKILL.md` (line 232) still says: "If a checkpoint is due and the item is not `paused`, set it `paused` before any tick." At level 3 the step before the watch is a checkpoint.

**Impact**: a coordinator that follows the table alone pauses an item whose approval was carried over, and asks a question that this PR is meant to save.

**Suggestion**: add the exception to that row.

## Per-Lens Results

### Security

**Summary**: The central guard holds. The gaps are an approval written by hand, a start commit noted before the fetch, and outside text that is cut without a mark.

**Comments**:
- `.claude/skills/orchestrate-work/scripts/item_status.py:161` — A step can still write a valid approval by hand (major, high)
- `.claude/skills/orchestrate-work/scripts/approval_question.py:128` — The list of differing files leaves out the sync record without saying so (minor, high)
- `.claude/skills/orchestrate-work/scripts/approval_question.py:142` — Text from outside is cut or emptied without a mark (minor, high)
- `.claude/skills/advance-work-item/SKILL.md:125` — The branch's tip is noted before any fetch (minor, medium)

### Correctness

**Summary**: No path merges a commit other than the recorded one. The remaining cases, apart from a withdrawal stopped by a stale lock, cost the user a needless question.

**Comments**:
- `.claude/skills/orchestrate-work/reference/landing.md:27` — A withdrawal that cannot be written leaves the watch free to merge (major, medium)

### Test Coverage

**Summary**: Most conditions fail a test when inverted. The match flag of the merge and the lock of `amend_item` do not.

**Comments**:
- `.claude/skills/land-pr/scripts/watch_pr.py:484` — The flag that binds the merge to the approved commit has no test (major, high)
- `.claude/skills/orchestrate-work/scripts/run_state.py:238` — The lock around an approval change has no test (minor, high)

### Usability

**Summary**: An agent that follows the texts asks when it must. The question says too little after a repair, and one table contradicts an exception.

**Comments**:
- `.claude/skills/orchestrate-work/scripts/approval_question.py:52` — After a repair, the question does not mention the earlier approval (major, high)
- `.claude/skills/orchestrate-work/reference/landing.md:34` — A sync commit is not recorded as the run's own commit (minor, high)
- `.claude/skills/orchestrate-work/reference/involvement-levels.md:39` — The coordinator's table contradicts this exception (minor, high)
