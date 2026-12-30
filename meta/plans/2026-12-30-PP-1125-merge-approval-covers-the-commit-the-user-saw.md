---
type: "plan"
id: "2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw"
title: "A Merge Approval Covers Only the Commit That the User Saw Implementation Plan"
date: "2026-12-30T15:06:13+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1125"
parent: "work-item:PP-1125"
derived_from: ["codebase-research:2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw"]
relates_to: ["plan:2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills"]
tags: ["skills", "orchestration", "land-pr", "approval"]
revision: "bc2d56e2eaeb1930e674f14235b5032122d0098b"
repository: "accelerator"
last_updated: "2026-12-30T15:06:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# A Merge Approval Covers Only the Commit That the User Saw Implementation Plan

## Overview

An approval of a pull request becomes a commit, not `true`. The watch merges
that commit and no other. When the run itself rebases the branch or adds a sync
commit, one script compares the diffs and moves the approval, or ends it and
says why. The work item is
`meta/work/PP-1125-a-merge-approval-covers-only-the-commit-that-the-user-saw.md`,
with 21 criteria.

Paths are relative to `.claude/skills/` unless they start with `meta/`. OW is
`orchestrate-work`, LP is `land-pr`. A is the approved commit, B a later head.

## Current State Analysis

- The record holds `items/<key>/approved: true`. The coordinator writes it by
  prose (`OW/reference/involvement-levels.md:42-54`). No script writes it.
- `awaits_approval` (`OW/scripts/item_status.py:144-153`) is the one reader in
  code. The tick (`run_state.py:380-389`) and the watch
  (`LP/scripts/watch_pr.py:270-277`) both use it. `LP/SKILL.md:209` reads the
  field by prose, "is not `true`".
- The watch merges whatever head it has just read (`watch_pr.py:442-443`), so a
  push from outside the run merges on the old approval.
- `OW/SKILL.md` has 32 bytes left of its 20,000 (`OW/tests/test_documents.py:27`).
- The document test reads exit statuses of one digit only
  (`test_documents.py:368`).
- The three suites hold 531 tests and pass in about 15 seconds. CI does not run
  them; `OW/reference/contributing.md` says how to.

## Desired End State

- `approved` holds `{commit, seen, at, diff}`. `commit` is the commit that the
  approval covers now, and `seen` the one that the user saw. `diff`, a digest,
  is absent when the forge did not give the diff. Every other value is no
  approval.
- A watch of an item that needs an approval ends with 9 when the head is not
  `commit`, and gives `commit` to the forge as the one to match.
- `OW/scripts/approval.py` is the only writer of an approval. It has five
  commands: `question`, `give`, `lapse`, `carry-over` and `status`.
- The three suites pass, and so does the rehearsal of Phase 5.

### Key Discoveries

- **The whole change was built and run in a scratch copy** while this plan was
  written. All 668 tests passed, ruff 0.15.16 reported nothing, and the twelve
  scenarios of the rehearsal held. The listings below are that code. They show
  the expected result; the implementation still goes test first.
- **A pull request's own counts can be out of date.** GitHub said that #391 had
  243 files, while its whole diff had 33. Its stacked base had merged, and
  GitHub counts again only after a push. The first prototype took this for a cut
  diff. The file list of the compare endpoint's JSON answer was right for it.
  Both agreed for the other six open pull requests without binary files
  (read-only checks on 2026-12-30).
- **`gh api` refuses some diffs** because of control characters, from version
  2.97.0 on. Older versions, 2.89.0 of this repository included, do not know the
  option that allows them. So the option is added only after a refusal that
  names it.
- **The comparison works on real pushes.** For #374's rebase nothing differed
  but the sync record. For three of #371's pushes only the description did.
- `except TypeError, ValueError:` without brackets is valid on the pinned Python
  3.14, and is what ruff's formatter writes.

## Decisions

Settled by the coordinator on 2026-12-30, after the research:

- **D1. The parts of a fingerprint are in a file of the run's folder**, one hash
  for each file of the diff. The record holds one digest of them. `state.json`
  and `events.log` stay small.
- **D2. The `similarity index` of a rename does not count.** The item says so
  now.
- **D3. A repeated landing sync writes no new description** while an approval
  stands.
- **D4. The head is read a few times within a minute after a push.** If GitHub
  still shows the old one, nothing changes, and the command says so.
- **D5. The commit that the question named is a `Commit:` line** in the
  questions file.
- **D6. Room is made in `OW/SKILL.md` first**, in a phase of its own, with no
  change of rule. The detail moves to one new file, `OW/reference/landing.md`.
  PP-1117 and PP-1122 add theirs there, and need one line each in `SKILL.md`.
- **D7. Exit status 9 is this item's, and 10 is kept for PP-1117.** The document
  test reads any number of digits.
- **D8. The guard and the carry-over land together**, in one pull request.
- **D9. PP-1117 follows, then PP-1122**, one after another. This plan leaves
  clean places for them and builds nothing of theirs. The order of the checks in
  the watch, for all three: the record (8), the approved head (9), checks and
  conflicts, PP-1117's turn, a fresh read of all of these, PP-1117's staleness
  check (10), the merge with the approved commit.

Decided in this plan, on the same day:

- **D10. `give` reads the commit from the questions file itself.** Nobody copies
  a commit ID by hand, and a question that names none can get no approval.
  *Rejected*: an argument with the commit, which the coordinator would retype.
- **D11. `question` prints what the user is told**, as finished lines. Every
  point under "What the user is told" is then a tested output, and the two
  writers of such a question give the same. *Rejected*: the list in prose, in
  `/land-pr` and again in the brief.
- **D12. A diff is whole when it holds every changed file.** The first check is
  the pull request's own count of files, added and removed lines. When that
  differs, or the commit is no longer the head, the compare endpoint's list of
  files decides. That list holds at most 300, so from 300 on it decides nothing,
  and the diff cannot be compared. *Rejected*: the pull request's counts alone,
  which failed on #391.
- **D13. `lapse` keeps an approval that covers the named head by now.** Between
  a watch's end and this command a carry-over may have moved the approval.
  Ending it would ask the user without need.
- **D14. `lapse` sets the item `ready` only when it is `running` at `L7`.** The
  user may have deferred or paused it meanwhile.
- **D15. `status` replaces the prose that reads the record.** `/land-pr` asks
  the script whether an approval is needed, so the rule is in `item_status.py`
  alone.
- **D16. A command that failed three times is no dead end.** The stage goes on.
  The approval still names the old commit, so the watch ends with 9 and the user
  is asked.
- **D17. A path that the diff holds twice cannot be compared.** Git writes this
  when a file becomes a link. It is rare, and a question is the safe answer.

## What We're NOT Doing

- PP-1117's turn, re-test, staleness check and status 10.
- PP-1122's landing sync, or a pipeline step for the sync commit.
- The pull requests of the journal and of a deferred item's file. Their watches
  run without a record.
- Items that need no approval: their watch merges as today, whoever pushed.
- A merge queue, or a change of the base branch from outside the run.
- A migration of old records. `true` is no approval, and the user is asked.
- A `--repo` option for `approval.py`. `gh` finds the repository from the
  workspace, as for the watch.
- Evaluation cases. These skills have none, and PP-1103 is their live trial.

## Implementation Approach

Five phases, each a commit that leaves the three suites green:

1. Make room, with no change of rule.
2. Define the approval, and have the watch keep to its commit.
3. Record an approval, end it, and ask again.
4. Carry the approval over.
5. Rehearse outside pushes, and close the criteria.

Phase 1 could merge alone. **Phases 2 to 4 may not merge apart from each other**
(D8). After Phase 2 alone, no script could write an approval. After Phase 3
alone, every rebase would cost a question. So the usual rule that each phase can
merge by itself is given up here, on purpose.

In every phase the order is: write the test, see it fail for the reason given,
write the least code that passes it, tidy up. The code follows the listings in
the appendices. No comment is added.

### Where each rule stands

| Rule | One place |
|---|---|
| what is an approval, and when one is needed | `item_status.py` |
| what the watch merges | `watch_pr.py`, `merge_when_allowed` |
| what the same diff is | `diff_fingerprint.py` |
| what gives, moves or ends an approval; what the user is told | `approval.py` |
| when a landing stage withdraws, carries over, describes | "The approval" in `/land-pr` |
| when the coordinator asks, records, ends | `OW/reference/landing.md` |

### Places for the next two items

`merge_when_allowed` ends with three acts: read the record, refuse, merge.
PP-1117 puts its turn, its fresh reading and its staleness check between the
"holding" branch and those three acts, and passes the fresh reading on as `pr`.
The three acts then still come last, so a withdrawal during its check counts.
Nothing of this item has to move. PP-1117 also adds its row to `landing.md`.
PP-1122 replaces the paragraph "A sync commit" in `landing.md`, and uses the
carry-over as it is.

---

## Phase 1: Make Room in the Coordinator's Skill

### Overview

Move text. No rule, script or behaviour changes.

### Changes Required

#### 1. Red: the document tests look in the new file

**File**: `OW/tests/test_documents.py`
**Changes**: Add `LANDING = SKILL / "reference" / "landing.md"`. Four tests read
it in place of `COORDINATOR`: the row for `ready to merge`, the exit-status
table, the row for 8, and the list of documents that end an approval together
with a question. The last one then expects `landing.md` twice. They fail, since
the file does not exist.

#### 2. The new file

**File**: `OW/reference/landing.md`
**Changes**: Three passages move, with their wording:

- "On `approval <key>`" from `OW/SKILL.md` section 5;
- how an approval is recorded and withdrawn, from
  `involvement-levels.md:42-54`;
- the table of exit statuses, from `OW/SKILL.md` section 5.

```markdown
# Landing an item

What the coordinator does around the watch of an item's own pull request. Terms
are defined in `glossary.md`.

## The approval of a pull request

It is asked for once, before the watch, when a checkpoint is due there or the
user chose PR review.

1. **On `approval <key>`**, have the question prepared, with the links to the
   pull request and the review deck. Set `needs_user`, `questions` and the
   status `paused` in one `set`, and ask. Go on as "Checkpoints"
   (`involvement-levels.md`) says.
2. **On the go-ahead**, set `items/<key>/approved` to `true` before you let the
   item continue. While that is set, no checkpoint is due after a landing stage.
   `/land-pr` unsets it before it changes anything the user has seen.
3. **When the user withdraws an approval**, or asks you not to merge one pull
   request yet, in one `set`, set the item's `open_decision`, and its `approved`
   to `false`: an interruption between two writes would keep the approval.

## The watch's exit status

For 0, the watch's last line picks the row: the user may have merged.

| Status | Meaning | What you do |
|---|---|---|
| 0, `merged` | merged | Set the item's `next` to `W13` (or `W14`) and its status to `landed`, in one `set`. |
| 0, `ready to merge` | ready | Add a wait until the pull request is merged or closed, with the user as unblocker, set the item `blocked`, then ask the user to merge, by the decision protocol. The wait records this question: set no `open_decision`. On any answer but the merge, remove the wait first. |
| 1, 2, 6 | checks failing, merge refused, changes requested | Dispatch `repair`. |
| 3 | behind or in conflict with its base | Dispatch `update`. |
| 4 | closed | In one `set`, set `open_decision`, the status `blocked` and `approved` to `false`, then ask the user. |
| 5 | timed out | Report the item as slow and start the watch again. |
| 7 | the watch itself failed | Start the watch again once. If it fails again, set `open_decision` and the status `failed` in one `set`, and ask the user, with its last line. |
| 8 | the record withholds the merge | If the item is still `running` at `L7`, set it `ready`. Tick. |
```

#### 3. What stays behind

**File**: `OW/SKILL.md`, section 5

```markdown
1. **On `approval <key>`**, ask the user, as `{skill dir}/reference/landing.md`
   ("The approval of a pull request") says.
```

```markdown
3. **On the watch's exit status**, act on its row in `landing.md` ("The watch's
   exit status").
```

**File**: `OW/reference/involvement-levels.md`. What it says about the level
stays:

```markdown
**The approval of a pull request** is the checkpoint before the watch. How it is
asked for, recorded and withdrawn: `landing.md`. The tick reads the level from
the item's `level`, then from `settings/involvement`: change both, in one `set`,
when the user changes the level. A watch that already runs reads the same fields
before it merges. So when the user raises the level or asks for PR review, write
that at once: the watch ends, and the next tick asks for the approval.
```

**File**: `OW/reference/scheduling.md:357-358`. "do as for an item (SKILL.md,
section 5)" becomes "do as for an item (`landing.md`, "The watch's exit
status")". `journal-pr.md:72` stays: it is about how the watch is built.

### Success Criteria

#### Automated Verification

- [ ] The three suites pass:
      `uv run --frozen pytest .claude/skills/orchestrate-work/tests .claude/skills/land-pr/tests .claude/skills/report-progress/tests`
- [ ] The report's suite passes alone:
      `uv run --frozen pytest .claude/skills/report-progress/tests`
- [ ] `OW/SKILL.md` has under 19,000 bytes (18,722 in the scratch copy), so
      about 1,200 are free for the next two items

#### Manual Verification

- [ ] A comparison of the old and new text shows moved text only

---

## Phase 2: The Watch Merges Only the Approved Commit

### Overview

One definition of an approval, for the tick and the watch, and exit status 9.

### Changes Required

#### 1. Red: the forms of an approval in the generated states

**File**: `OW/tests/test_record_invariants.py`
**Changes**: This is the first change of all, as the item asks. `approvals_of`
pairs each demand for an approval with one of seven forms:

```python
COMMIT = "a" * 40
WITHOUT_FINGERPRINT = {"commit": COMMIT, "seen": COMMIT, "at": AT}
WITH_FINGERPRINT = WITHOUT_FINGERPRINT | {"diff": "f" * 64}
VALID_APPROVALS = (WITHOUT_FINGERPRINT, WITH_FINGERPRINT)
LAPSED = WITH_FINGERPRINT | {"head": "b" * 40, "reason": "another head"}
APPROVALS = (
    {},
    {"lapsed_approval": LAPSED},
    {"approved": False},
    {"approved": True},
    {"approved": WITHOUT_FINGERPRINT | {"commit": COMMIT[:7]}},
    {"approved": WITHOUT_FINGERPRINT},
    {"approved": WITH_FINGERPRINT},
)
```

`approval_is_due` uses `record.get("approved") not in VALID_APPROVALS`. Two
rules fail: a watch starts on `true`, and a watch with a commit ends at once.

A record with a `lapsed_approval` needs no new rule. "Every open item has
something that moves it" now runs over it. The form is paired with no other,
since no script reads the field to decide anything.

The states grow from 172,800 to 288,000, and the file's run time from 8 to 14
seconds on the machine of this plan. Up to 25 seconds is accepted. If it takes
longer, pair the forms that are no approval with one demand only.

#### 2. Green: the definition

**File**: `OW/scripts/item_status.py` (Appendix A)
**Changes**: `approval_of` returns a valid approval or nothing. `commit` and
`seen` must be full IDs (40 or 64 lower-case hexadecimal digits) and `at` a
time. `requires_approval` is the condition alone. `awaits_approval` is "required
and none". `commit_to_merge` is the approved commit where one is required, and
otherwise nothing: an item at level 2 with an old approval merges as today.

**Files**: `OW/tests/test_run_state.py`, `OW/tests/test_recovery.py`
**Changes**: The cases that used `True` as an approval use the new form. The
case "only a recorded approval" covers `False`, `None`, `True`, `"true"`, `""`,
a bare ID, an approval without a time, with a time that is none (text and a
number), with a short `commit` and without `seen`. `plan_tick` prints
`approval a` for each, and does not fail.

#### 3. Red, then green: the watch

**File**: `LP/tests/test_watch_pr.py`
**Changes**: `view` takes a head. New tests, each seen to fail first:

| Test | Expects |
|---|---|
| the approved commit is the one merged | `merges == [("17", "merge", A)]` |
| no other head is merged or called ready, with and without `--merge` | 9, one line with both IDs, no merge |
| a push during the watch ends it at the next poll | 9 |
| the record is read again as the last act, with and without `--merge` | another commit: 9; `true` or none: 8 |
| a refused merge is explained by the head | moved: 9; not moved or unreadable: 2 |
| an item that needs no approval merges whatever its head | merges B, although it holds an old approval of A |
| a refusal never blames the head when no approval is needed | 2 |

**File**: `LP/scripts/watch_pr.py` (Appendix A)
**Changes**: `permission_from` reads the record once and gives both answers, so
that 8 and 9 never come from two different records. `refusal_of` says 8 first,
then 9. `merge_when_allowed` repeats both as its last act, also before "ready to
merge", which today comes before the second reading. After a refusal the head is
read again. GitHub's text is not read, since it is not documented.

The line is `head <B> is not the approved commit <A>`.

#### 4. The lists of exit statuses

**File**: `OW/tests/test_documents.py`
**Changes**: The pattern for the constants becomes `(\d+)`. A new test compares
three lists with them: the table, the usage text of `watch_pr.py` and the list
in `/land-pr`. It fails for 9 in each.

**Files**: `watch_pr.py` (usage), `LP/SKILL.md` ("The watch options"),
`OW/reference/landing.md` (the row for 9, Appendix D). The row names the command
of Phase 3.

### Success Criteria

#### Automated Verification

- [ ] The three suites pass
- [ ] `test_record_invariants.py` takes under 25 seconds
- [ ] `grep -n 'is True' .claude/skills/orchestrate-work/scripts/item_status.py`
      finds nothing

---

## Phase 3: Record an Approval, End It, and Ask Again

### Overview

`approval.py` with `question`, `give`, `lapse` and `status`, and the texts of
the guard. `give` records no fingerprint yet.

### Changes Required

#### 1. One write that sets and removes

**File**: `OW/tests/test_run_state.py`, then `OW/scripts/run_state.py`
(Appendix A)
**Changes**: `amend_item(run_dir, key, amend, at)` takes the lock, reads the
record, hands it to `amend`, and writes the answer once. It logs each field that
changed or went. The test: one field is set, one removed, the file holds both
changes, and the log names each.

#### 2. What the forge says

**File**: `OW/tests/test_approval_forge.py`, then `OW/scripts/approval_forge.py`
(Appendix B)
**Changes**: `pull_request` and `comparison`. The tests replace
`subprocess.run`: the fields of a pull request; an unknown commit gives no
comparison; any other failure raises `ForgeError`; the option for control
characters is added only after a refusal that names it.

#### 3. The four commands

**File**: `OW/tests/test_approval.py`, then `OW/scripts/approval.py`
(Appendix B), tracked as executable
**Changes**: The tests run `main` with a stand-in for the forge, and a run folder
under `tmp_path`.

| Command | Tests |
|---|---|
| `give` | holds A when the head is B by now; removes `lapsed_approval`; also during an outage; a questions file with no commit, a short one or two different ones gives no approval and exits with 1; without `--as coordinator` it is refused |
| `lapse` | moves the approval with head and reason, and sets the item `ready`, in one write; a second run changes nothing; an approval of the named head stays (D13); an item that is paused or at another step keeps its status (D14) |
| `status` | `approval needed` for none and for `true`; `approval not needed` at level 2; `approved <A>` |
| `question` | the commit alone for a first question; the extra line for `true`; after a lapse every line, from B when the approval was carried over from A; the branch was rewritten; the forge dropped the commit; control characters in a name or subject are removed |

What `question` prints after a lapse:

```text
Commit: <C>
- Nothing was merged.
- You saw and approved <A> at 2026-03-04T05:06:07+00:00.
- The run then moved your approval to <B>, which had the same diff.
- The approval lapsed at the head <C>: the head is not the approved commit.
- New commit cccccccccccc by Ann: Tidy
- Compare: https://github.com/o/r/compare/<B>..<C>
- Files whose diff differs: a.py.
- The run has not reviewed what is new since then, unless it ran /review-pr on this commit.
```

The line about files comes with Phase 4. Names and subjects are text from
outside. They reach the user as one line each, without control characters. The
link has two dots, so it compares the two commits themselves.

#### 4. The texts of the guard

**Files**: as Appendix D, without the carry-over: `landing.md` (record with
`give`; the row for 9), `glossary.md` (approval, lapse, watch),
`involvement-levels.md`, `briefs.md`, `contributing.md`,
`recovery-and-hand-over.md`, `advance-work-item/templates/questions.md`, and in
`LP/SKILL.md` the first paragraph of "The approval" and its rule 1.
**Tests**: in `test_documents.py`, each seen to fail first:

- no document gives `true` as an approval, and `approved: true` stands only in
  `recovery-and-hand-over.md`;
- an approval is recorded by its script before the item continues;
- both writers of an approval question take the commit from the script;
- the questions template has the `Commit:` line;
- the row for 9 names the command;
- an older run's watches are stopped;
- a brief names `approval.py` by a path that its reader can run.

### Success Criteria

#### Automated Verification

- [ ] The three suites pass, and the report's suite alone
- [ ] `mise run check` passes

#### Manual Verification

- [ ] The question after a lapse reads well to somebody who does not know the
      item

---

## Phase 4: Carry the Approval Over

### Overview

The fingerprint, the command `carry-over`, and its texts.

### Changes Required

#### 1. The fingerprint

**File**: `OW/tests/test_diff_fingerprint.py`, then
`OW/scripts/diff_fingerprint.py` (Appendix B)
**Changes**: A pure module over bytes.

| Group | Cases |
|---|---|
| no difference | line numbers, heading text, object IDs, `similarity index` |
| a difference that names the file | added line, removed line, a space, `\r`, a byte that is not UTF-8, an unchanged line, the mode, the end of the file, another name, a file in one diff only |
| content that looks like a header | `--- a/other` and `+++ b/other` as removed and added lines |
| paths | a mode change only, an empty file with a space in its name, a quoted name, a deleted file |
| cannot be compared | cut inside a line, inside a hunk, before the next file; binary; an unknown header line; no diff at all; one path twice |
| the sync record | left out when both or one of the diffs add or change it; counted when deleted, renamed or given another mode |

How the traps are met: lines are split at `\n` only, on bytes. Each `@@` line
says how many lines follow, so a header is looked for only outside them, and a
cut inside them shows. The mode is taken from the `index` line and the object
IDs are dropped.

#### 2. The diff and its completeness

**File**: `approval_forge.py` and its tests
**Changes**: `diff` returns bytes. 404, 406 and 422 mean that this diff is not to
be had. No connection, 401, 403, 429 and 5xx say nothing about it, and raise
`ForgeError`. A 404 is an unknown commit, because the pull request of the same
repository has just been read. `changed_files` gives the number of listed files,
or nothing from 300 on. A branch name is quoted, since it can hold a slash.

#### 3. The command

**File**: `test_approval.py`, then `approval.py`
**Changes**: `give` now also stores the parts and the digest: the file first,
then the record. The outcomes of `carry-over`:

| Case | Prints | Record |
|---|---|---|
| no approval, or `true`, `false`, a bare ID | `no approval` | as it was, `lapsed_approval` too |
| the approval covers B already | `approved <B>` | as it was, without asking the forge |
| GitHub still shows A after six reads in 50 seconds | exit 1 | as it was |
| the head is a third commit | `lapsed: the commit is not the head` | lapse, with that head |
| no fingerprint; its file lost or changed; a diff binary, refused, cut or not whole, on either side | `lapsed: the diffs cannot be compared (<cause>)` | lapse |
| the diffs differ | `lapsed: the diff differs: <files>` | lapse, with the files |
| the same diff, apart from the tracker's sync record | `approved <B>` | `commit` is B; `seen`, `at` and `diff` stay |
| an outage | exit 1 | as it was |
| the user withdrew the approval meanwhile | exit 1 | as the user left it |

Further tests: a second carry-over, from B to C, still names A as seen; the sync
record of another tracker counts; without a tracker nothing is left out.

The tracker comes from `accelerator config work integration`. If that call
fails, the command fails and changes nothing.

#### 4. The texts of the carry-over

**Files**: the rest of Appendix D: `LP/SKILL.md` (update stage, description
rule, "The carry-over", sync commit), `advance-work-item/SKILL.md`, `landing.md`
("A sync commit"), `glossary.md` (fingerprint, carry-over, sync commit).
**Tests**: the update stage pushes, retargets, carries over and only then
describes, in this order; no stage describes a pull request whose approval
stands.

The base decides the diff, so the command runs after the retarget. The
description comes last, because its file is a commit.

### Success Criteria

#### Automated Verification

- [ ] The three suites pass, and the report's suite alone
- [ ] `mise run check` passes
- [ ] No text mode in the forge's module:
      `grep -n 'text=True' .claude/skills/orchestrate-work/scripts/approval_forge.py`
      finds nothing

#### Manual Verification

- [ ] Read-only, against a real open pull request and a scratch run folder:
      `question` and `give` print its head, and the parts file names its files.
      Neither command writes to GitHub

---

## Phase 5: Rehearse, and Close the Criteria

### Overview

Show, with the real scripts as processes, that an outside push at any moment
merges nothing that the user did not approve. Then tick the criteria.

### Changes Required

#### 1. The rehearsal

In a scratch folder: a copy of `.claude/skills`, the stand-ins for `gh` and
`accelerator` (Appendix C) first on `PATH`, and a driver that makes a run folder
with one item at level 3 and calls the scripts as the documents say. Nothing
reaches GitHub. The stand-in refuses a merge whose commit is not its head, as
GitHub does. Nothing of it is committed.

After each push the driver goes through the whole lapse: the watch ends with 9;
`recover` and a tick start it once more; it ends with 9 again; `lapse`; the tick
prints `approval a`; `question` names the new head; `give`; the watch merges
that head.

| Moment of the outside push | Expected |
|---|---|
| none | A is merged |
| between the question and the answer | `approved` holds A; 9 |
| between the answer and the watch | 9 |
| while the watch waits for checks | 9 at the next poll |
| **between the last check and the merge** | the forge refuses, nothing is merged, 9 |
| between the run's push and `carry-over` | lapse, "the commit is not the head" |
| while `carry-over` reads the diff | the approval covers B, and the watch refuses C |
| after a carry-over | 9; the question starts at B |
| between the lapse and the question | the question names the newest head |

And without an outside push:

| Case | Expected |
|---|---|
| the run stops between its push and `carry-over`, and a watch starts | 9; then `carry-over` moves the approval, `lapse` leaves it, and B is merged |
| an outage at `carry-over` | the record is as it was; the next try works |
| `approved: true` from an older run | 8; `approval a`; the question says that no commit was named |

#### 2. Close

Tick the item's criteria through the work-item skills, with the evidence of the
table in "Criteria and evidence".

### Success Criteria

#### Automated Verification

- [ ] The rehearsal holds in all twelve cases
- [ ] The three suites pass, and the report's suite alone
- [ ] `mise run` passes from end to end

#### Manual Verification

- [ ] Each document under "The texts" in the item was read against the scripts

---

## An Interruption Between Any Two Writes

| Between | What is left | What happens next |
|---|---|---|
| the parts file and the record, in `give` | a file that nothing names | the question is still open; the next `give` replaces the file |
| `give` and `continue` | an approval, and an open question | `recover` prints `ask`, and the user is asked once more, as today |
| the approval withdrawn and the change | no approval | the user is asked again |
| the run's push and the retarget, or the retarget and `carry-over` | the approval on A | the stage resumes and goes on; a watch would refuse B |
| `carry-over` and the end of the stage | the approval on B | the stage resumes; the command prints `approved` without asking the forge |
| the description's commit and the end of the stage | no approval | the question names the head of that moment |
| the watch's end with 9 and `lapse` | the approval on A | at most one more watch, which ends with 9 |
| `lapse` and the question | `lapsed_approval`, item `ready` | the tick prints `approval`; the facts are in the record |
| the questions file and the record | a file, item `ready` | the tick asks for the question again |
| the change in `state.json` and its line in `events.log` | a change without a line | as for every write today; nothing reads the log to decide |

Each change of the record is one write under the lock. `carry-over` and `lapse`
both check the approval again under it.

## Migration Notes

**A run that is under way when this lands.** A watch that already runs keeps the
code it started with. It would still merge on `approved: true`, whatever the
head. So the coordinator of such a run, before anything else:

1. stops every watch and lets each landing stage return;
2. brings its checkout to the new version of the skills;
3. continues with `/orchestrate-work resume <run-id>`. Step 1 of "After a
   restart" holds the rest: `recover` sends the stopped watches back, the tick
   asks once more for each pull request with `approved: true`, and a question
   without a `Commit:` line is prepared again.

No field is converted, and no commit is guessed. `set items/a/approved/commit`
would fail on `true`, but `approval.py` always writes the whole value.

**Going back.** The old code reads the new value as no approval (`is True`), so
it asks again. It merges nothing by mistake.

## Testing Strategy

- **Scripts**: the tests above. The forge is a stand-in in every one.
- **Every record**: `test_record_invariants.py`. The head is in no record, so
  that rule is tested in `test_watch_pr.py`, and `contributing.md` says so.
- **Documents**: `test_documents.py` checks order, names and lists. What prose
  means is checked by reading.
- **Together**: the rehearsal.
- **Live**: PP-1103.

## Performance Considerations

- A diff of 3.5 MB is split in 0.02 seconds. GitHub gave 131 MB in 10 seconds.
- `carry-over` asks GitHub three times at best, and waits at most 50 seconds.
- The watch reads one local file more before "ready to merge", and asks GitHub
  once more after a refused merge.
- The parts of a pull request with 243 files take about 40 KB on disk.

## Risks

- **GitHub's head may lag for more than a minute.** The command then changes
  nothing, the stage runs it again, and in the end the user is asked. No wrong
  merge follows.
- **GitHub may change the form of its diff.** An unknown header line cannot be
  compared, so approvals would lapse. The cause is in the question.
- **From 300 files on, out-of-date counts end an approval without need** (D12).
  They are out of date only until the next push.
- **A pull request with a binary file never keeps its approval over a rebase**,
  as the item settled. Four of the eleven open pull requests hold one.
- **The user may see a larger diff than the one compared**, when GitHub's page
  still counts from an old merge base. The page then shows more, not less.

## Criteria and Evidence

In the item's order.

| Criterion | Phase | Evidence |
|---|---|---|
| 1. the question names A, the head has moved | 3 | `give` tests; rehearsal |
| 2. merges A only, 9 for any other | 2 | watch tests |
| 3. a change during the watch | 2 | watch tests |
| 4. a push after the last check | 2, 5 | watch tests; rehearsal |
| 5. a lapse is recorded | 3 | `lapse` tests; rehearsal |
| 6. an interruption after 9 | 5 | rehearsal |
| 7. `true`, empty, short, no time | 2 | tick and generated-state tests |
| 8. no approval required | 2 | watch tests |
| 9. the generated states | 2 | `test_record_invariants.py` |
| 10. only positions differ | 4 | fingerprint and `carry-over` tests |
| 11. only the sync record differs | 4 | the same |
| 12. any other difference | 4 | the same |
| 13. a lapse after a carry-over | 3, 4 | `question` tests; rehearsal |
| 14. diffs that cannot be compared | 4 | `carry-over` tests |
| 15. not the head; the old head; no approval | 4 | `carry-over` tests |
| 16. an outage | 4 | `carry-over` tests; rehearsal |
| 17. an interruption before the command | 4, 5 | rehearsal |
| 18. `/land-pr` | 4 | document tests; reading |
| 19. the approval question | 3 | `question` and document tests; reading |
| 20. the listed documents | 3, 4 | document tests; reading |
| 21. `mise run check` and the suites | all | their output |

## References

- Work item:
  `meta/work/PP-1125-a-merge-approval-covers-only-the-commit-that-the-user-saw.md`
- Research:
  `meta/research/codebase/2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw.md`
- Earlier plan:
  `meta/plans/2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills.md`
  (D48, D49, D59, D61, D68)

## Appendix A: Changes to Existing Scripts

```diff
--- orchestrate-work/scripts/item_status.py
+++ orchestrate-work/scripts/item_status.py
@@ -1,5 +1,8 @@
 """What a run item's record means for the run."""
 
+import re
+from datetime import datetime
+
 SETTLED = frozenset({"landed", "done"})
 DEFERRED = "deferred"
 WATCH_STEP = "L7"
@@ -11,6 +14,7 @@
 STEPS_A_DEFERRAL_NEEDS = frozenset({"W1", "W1.1", "W2"})
 APPROVAL_LEVEL = 3
 HIGHEST_LEVEL = 5
+COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
 
 
 def is_settled(item: dict[str, object]) -> bool:
@@ -141,11 +145,33 @@
     )
 
 
-def awaits_approval(
+def is_commit_id(value: object) -> bool:
+    return isinstance(value, str) and bool(COMMIT_ID.fullmatch(value))
+
+
+def _is_time(value: object) -> bool:
+    try:
+        datetime.fromisoformat(value)
+    except TypeError, ValueError:
+        return False
+    return True
+
+
+def approval_of(item: dict[str, object]) -> dict[str, object] | None:
+    approval = item.get("approved")
+    if (
+        isinstance(approval, dict)
+        and is_commit_id(approval.get("commit"))
+        and is_commit_id(approval.get("seen"))
+        and _is_time(approval.get("at"))
+    ):
+        return approval
+    return None
+
+
+def requires_approval(
     key: str, item: dict[str, object], settings: dict[str, object]
 ) -> bool:
-    if item.get("approved") is True:
-        return False
     involvement = settings.get("involvement", {})
     level = item.get("level") or involvement.get("items", {}).get(
         key, involvement.get("run", HIGHEST_LEVEL)
@@ -153,6 +179,21 @@
     return bool(settings.get("pr_review")) or level >= APPROVAL_LEVEL
 
 
+def awaits_approval(
+    key: str, item: dict[str, object], settings: dict[str, object]
+) -> bool:
+    return approval_of(item) is None and requires_approval(key, item, settings)
+
+
+def commit_to_merge(
+    key: str, item: dict[str, object], settings: dict[str, object]
+) -> str | None:
+    approval = approval_of(item)
+    if approval is None or not requires_approval(key, item, settings):
+        return None
+    return approval["commit"]
+
+
 def what_ends_the_watch(
     key: str, item: dict[str, object], settings: dict[str, object]
 ) -> str | None:
--- orchestrate-work/scripts/run_state.py
+++ orchestrate-work/scripts/run_state.py
@@ -45,7 +45,7 @@
 import sys
 import tempfile
 import time
-from collections.abc import Iterator, Sequence
+from collections.abc import Callable, Iterator, Sequence
 from contextlib import contextmanager
 from datetime import datetime, timedelta
 from itertools import batched
@@ -227,6 +227,29 @@
             _append(run_dir, at, "run", f"removed items/{key}/{field}")
 
 
+def amend_item(
+    run_dir: Path,
+    key: str,
+    amend: Callable[[dict[str, object]], dict[str, object]],
+    at: str,
+    patience: float = 10,
+) -> None:
+    with _locked(run_dir, patience):
+        state = _load(run_dir)
+        _refuse_unknown_items([key], state)
+        before = state["items"][key]
+        after = amend(dict(before))
+        if after == before:
+            return
+        state["items"][key] = after
+        _write(run_dir, state)
+        for field, value in after.items():
+            if before.get(field, MISSING) != value:
+                _append(run_dir, at, key, f"set {field} = {_compact(value)}")
+        for field in before.keys() - after.keys():
+            _append(run_dir, at, "run", f"removed items/{key}/{field}")
+
+
 def _status_when_continued(
     item: dict[str, object], state: dict[str, object], released: str | None
 ) -> str:
--- land-pr/scripts/watch_pr.py
+++ land-pr/scripts/watch_pr.py
@@ -19,12 +19,14 @@
 required.
 
 With --run, the watch reads the record of the item named by --subject at
-each poll and again just before it merges, and ends once that record no
-longer allows the merge.
+each poll and again just before it merges or says that the pull request is
+ready, and ends once that record no longer allows the merge. When the item
+needs the user's approval, only the approved commit is merged.
 
 Exit status: 0 merged or ready, 1 checks failing, 2 merge refused,
 3 branch needs updating, 4 closed, 5 timed out, 6 changes requested,
-7 the watch itself failed, 8 merge withheld by the item's record.
+7 the watch itself failed, 8 merge withheld by the item's record,
+9 the head is not the approved commit.
 """
 
 import argparse
@@ -44,7 +46,7 @@
     str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"),
 )
 
-from item_status import what_ends_the_watch
+from item_status import commit_to_merge, what_ends_the_watch
 
 MERGED = 0
 READY = 0
@@ -56,6 +58,7 @@
 CHANGES_REQUESTED = 6
 WATCH_ERROR = 7
 WITHHELD = 8
+NOT_THE_APPROVED_COMMIT = 9
 WATCH_FAULTS = (
     OSError,
     subprocess.SubprocessError,
@@ -267,14 +270,22 @@
                 log.write(f"{self.stamp()}\t{self.subject}\t{entry}\n")
 
 
-def what_withholds_the_merge(
-    run_dir: Path, key: str, merging: bool
-) -> str | None:
+@dataclass(frozen=True)
+class Permission:
+    withheld_because: str | None = None
+    approved_commit: str | None = None
+
+
+def permission_from(run_dir: Path, key: str, merging: bool) -> Permission:
     state = json.loads((run_dir / "state.json").read_text())
     settings = state["settings"]
     if merging and settings.get("merge_authority") is not True:
-        return "the run has no merge authority"
-    return what_ends_the_watch(key, state["items"][key], settings)
+        return Permission("the run has no merge authority")
+    item = state["items"][key]
+    return Permission(
+        what_ends_the_watch(key, item, settings),
+        commit_to_merge(key, item, settings),
+    )
 
 
 class Watch:
@@ -317,8 +328,9 @@
         if pr["state"] == "CLOSED":
             self.reporter.say("closed without merging")
             return CLOSED
-        if self.is_withheld():
-            return WITHHELD
+        refusal = self.refusal_of(self.permission(), pr["headRefOid"])
+        if refusal is not None:
+            return refusal
         required = self.required_checks(pr["baseRefName"])
         checks = [Check.from_rollup(e) for e in pr["statusCheckRollup"]]
         blocking = [c for c in checks if required is None or c.name in required]
@@ -333,15 +345,24 @@
         )
         return self.handle_mergeability(pr, blocking, unreported)
 
-    def is_withheld(self) -> bool:
+    def permission(self) -> Permission:
         if self.merge_requested or not self.args.run:
-            return False
-        reason = what_withholds_the_merge(
+            return Permission()
+        return permission_from(
             self.args.run, self.args.subject, merging=self.args.merge
         )
-        if reason:
-            self.reporter.say(f"merge withheld: {reason}")
-        return reason is not None
+
+    def refusal_of(self, permission: Permission, head: str) -> int | None:
+        if permission.withheld_because:
+            self.reporter.say(f"merge withheld: {permission.withheld_because}")
+            return WITHHELD
+        if permission.approved_commit not in {None, head}:
+            self.reporter.say(
+                f"head {head} is not the approved commit "
+                f"{permission.approved_commit}"
+            )
+            return NOT_THE_APPROVED_COMMIT
+        return None
 
     def required_checks(self, base: str) -> set[str] | None:
         if base not in self.required_by_base:
@@ -428,27 +449,47 @@
         return self.merge_when_allowed(pr)
 
     def merge_when_allowed(self, pr: dict) -> int | None:
-        if not self.args.merge:
-            self.reporter.say("ready to merge")
-            return READY
         if self.merge_requested:
             return None
         base = pr["baseRefName"]
-        if self.args.hold_while_busy and self.github.base_busy(base):
+        if (
+            self.args.merge
+            and self.args.hold_while_busy
+            and self.github.base_busy(base)
+        ):
             self.reporter.say(f"holding: {base} has runs in progress")
             return None
-        if self.is_withheld():
-            return WITHHELD
+        permission = self.permission()
+        refusal = self.refusal_of(permission, pr["headRefOid"])
+        if refusal is not None:
+            return refusal
+        if not self.args.merge:
+            self.reporter.say("ready to merge")
+            return READY
+        return self.merge(
+            permission, permission.approved_commit or pr["headRefOid"]
+        )
+
+    def merge(self, permission: Permission, commit: str) -> int | None:
         merged, message = self.github.merge(
-            self.args.pr, self.args.method, pr["headRefOid"]
+            self.args.pr, self.args.method, commit
         )
-        if not merged:
-            reason = message.splitlines()[0] if message else "no reason given"
-            self.reporter.say(f"merge refused: {reason}")
-            return MERGE_REFUSED
-        self.merge_requested = True
-        self.reporter.say("merge requested")
-        return None
+        if merged:
+            self.merge_requested = True
+            self.reporter.say("merge requested")
+            return None
+        refusal = self.refusal_of(permission, self.present_head() or commit)
+        if refusal is not None:
+            return refusal
+        reason = message.splitlines()[0] if message else "no reason given"
+        self.reporter.say(f"merge refused: {reason}")
+        return MERGE_REFUSED
+
+    def present_head(self) -> str | None:
+        try:
+            return self.github.view(self.args.pr)["headRefOid"]
+        except OSError, ValueError, LookupError:
+            return None
 
 
 def _pull_request_number(text: str) -> str:
```

## Appendix B: New Scripts

In Phase 3, `approval.py` leaves out `carry_over` with its helpers, the parts of
the diff in `give`, and the line about files in `question`.
`approval_forge.py` leaves out `diff` and `changed_files`.

### `orchestrate-work/scripts/diff_fingerprint.py`

```python
"""What a pull request's diff changes, whatever a rebase alone changes.

fingerprint_of splits a unified diff at its files. The part of a file keeps
its path, its modes and names, and every added, removed and unchanged line.
"""

import hashlib
import json
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

FILE_START = b"diff --git "
HUNK = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
OBJECT_IDS = re.compile(rb"index [0-9a-f]+\.\.[0-9a-f]+(?: (\d+))?")
SHAPE_LINES = (
    b"old mode ",
    b"new mode ",
    b"new file mode ",
    b"deleted file mode ",
    b"rename from ",
    b"rename to ",
    b"copy from ",
    b"copy to ",
)
CALCULATED_LINES = (b"similarity index ", b"dissimilarity index ")
BINARY_LINES = (b"Binary files ", b"GIT binary patch")
CONTENT_SHAPES = (["mode 100644"], ["new file mode 100644"])

type Part = dict[str, object]


class IncomparableError(ValueError):
    pass


@dataclass
class Fingerprint:
    parts: dict[str, Part] = field(default_factory=dict)
    additions: int = 0
    deletions: int = 0

    @property
    def size(self) -> tuple[int, int, int]:
        return len(self.parts), self.additions, self.deletions


def fingerprint_of(diff: bytes) -> Fingerprint:
    if diff and not diff.endswith(b"\n"):
        raise IncomparableError("the diff is cut short")
    fingerprint = Fingerprint()
    lines = diff.split(b"\n")[:-1]
    starts = _file_starts(lines, fingerprint)
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        _add_file(fingerprint.parts, lines[start:end])
    return fingerprint


def _file_starts(lines: list[bytes], fingerprint: Fingerprint) -> list[int]:
    starts = []
    old = new = 0
    for number, line in enumerate(lines):
        if old or new:
            kind = line[:1]
            if kind not in {b" ", b"+", b"-", b"\\"}:
                raise IncomparableError("the diff is cut short")
            old -= kind in {b" ", b"-"}
            new -= kind in {b" ", b"+"}
            fingerprint.additions += kind == b"+"
            fingerprint.deletions += kind == b"-"
        elif line.startswith(FILE_START):
            starts.append(number)
        elif not starts:
            raise IncomparableError("the answer is not a diff")
        elif hunk := HUNK.match(line):
            old, new = (int(count or 1) for count in hunk.groups())
    if old or new:
        raise IncomparableError("the diff is cut short")
    return starts


def _add_file(parts: dict[str, Part], lines: list[bytes]) -> None:
    body = next(
        (n for n, line in enumerate(lines) if HUNK.match(line)), len(lines)
    )
    header = lines[1:body]
    path = _path_of(lines[0], header)
    part = {"shape": _shape_of(path, header), "lines": _digest(lines[body:])}
    if path in parts:
        raise IncomparableError(f"the diff holds {path} twice")
    parts[path] = part


def _shape_of(path: str, header: list[bytes]) -> list[str]:
    shape = []
    for line in header:
        if line.startswith(BINARY_LINES):
            raise IncomparableError(f"{path} is a binary file")
        if line.startswith(SHAPE_LINES):
            shape.append(_text(line))
        elif ids := OBJECT_IDS.fullmatch(line):
            shape.extend(f"mode {_text(mode)}" for mode in ids.groups() if mode)
        elif not line.startswith((*CALCULATED_LINES, b"--- ", b"+++ ")):
            raise IncomparableError(f"the diff of {path} has an unknown line")
    return shape


def _path_of(start: bytes, header: list[bytes]) -> str:
    for prefix in (b"+++ b/", b'+++ "b/', b"--- a/", b'--- "a/', b"rename to "):
        for line in header:
            if line.startswith(prefix):
                return _text(line.removeprefix(prefix).rstrip(b'\t"'))
    names = start.removeprefix(FILE_START)
    return _text(names[: len(names) // 2].strip(b'"').removeprefix(b"a/"))


def _digest(lines: list[bytes]) -> str:
    kept = (b"@@" if HUNK.match(line) else line for line in lines)
    return hashlib.sha256(b"\n".join(kept)).hexdigest()


def _text(line: bytes) -> str:
    return line.decode("utf-8", "backslashreplace")


def digest_of(parts: Mapping[str, Part]) -> str:
    text = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def differing_paths(
    approved: Mapping[str, Part],
    present: Mapping[str, Part],
    content_ignored: Collection[str] = (),
) -> list[str]:
    before, after = (
        {
            path: part
            for path, part in parts.items()
            if path not in content_ignored
            or part["shape"] not in CONTENT_SHAPES
        }
        for parts in (approved, present)
    )
    return sorted(
        path
        for path in before.keys() | after.keys()
        if before.get(path) != after.get(path)
    )
```

### `orchestrate-work/scripts/approval_forge.py`

```python
"""What GitHub says about a pull request that an approval is about."""

import json
import re
import subprocess
from dataclasses import dataclass
from urllib.parse import quote

from diff_fingerprint import IncomparableError

DIFF = "application/vnd.github.diff"
JSON = "application/vnd.github+json"
ESCAPES_ALLOWED = "--allow-escape-sequences"
FILES_LISTED_AT_MOST = 300
NO_SUCH_COMMIT = 404
ANSWERS_ABOUT_THE_DIFF = {NO_SUCH_COMMIT, 406, 422}
VIEW_FIELDS = "headRefOid,baseRefName,changedFiles,additions,deletions,url"


class ForgeError(OSError):
    pass


class RefusedDiffError(IncomparableError):
    def __init__(self, status: int) -> None:
        super().__init__(f"GitHub does not give the diff (HTTP {status})")
        self.status = status


@dataclass(frozen=True)
class PullRequest:
    head: str
    base: str
    size: tuple[int, int, int]
    url: str


class GitHub:
    def pull_request(self, number: object) -> PullRequest:
        answer = json.loads(
            _output_of(["pr", "view", str(number), "--json", VIEW_FIELDS])
        )
        return PullRequest(
            head=answer["headRefOid"],
            base=answer["baseRefName"],
            size=(
                answer["changedFiles"],
                answer["additions"],
                answer["deletions"],
            ),
            url=answer["url"],
        )

    def diff(self, base: str, commit: str) -> bytes:
        return self._compare(base, commit, DIFF)

    def changed_files(self, base: str, commit: str) -> int | None:
        files = json.loads(self._compare(base, commit, JSON))["files"]
        return len(files) if len(files) < FILES_LISTED_AT_MOST else None

    def comparison(self, old: str, new: str) -> dict | None:
        try:
            return json.loads(self._compare(old, new, JSON))
        except RefusedDiffError as refusal:
            if refusal.status == NO_SUCH_COMMIT:
                return None
            raise

    @staticmethod
    def _compare(old: str, new: str, media_type: str) -> bytes:
        path = f"compare/{quote(old, safe='')}...{new}"
        return _output_of(
            [
                "api",
                "--header",
                f"Accept: {media_type}",
                f"repos/{{owner}}/{{repo}}/{path}",
            ]
        )


def _output_of(arguments: list[str]) -> bytes:
    result = _run(arguments)
    if result.returncode and ESCAPES_ALLOWED.encode() in result.stderr:
        result = _run([*arguments, ESCAPES_ALLOWED])
    if result.returncode:
        raise _error_from(result.stderr.decode(errors="replace").strip())
    return result.stdout


def _run(arguments: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["gh", *arguments], capture_output=True, check=False)


def _error_from(message: str) -> Exception:
    status = re.search(r"\(HTTP (\d{3})\)", message)
    if status and int(status.group(1)) in ANSWERS_ABOUT_THE_DIFF:
        return RefusedDiffError(int(status.group(1)))
    return ForgeError(message or "gh failed and gave no reason")
```

### `orchestrate-work/scripts/approval.py`

```python
#!/usr/bin/env python3
"""Record what a user's approval of an item's pull request covers.

Usage:
  approval.py question RUN_DIR KEY
  approval.py give RUN_DIR KEY --as coordinator [--at ISO]
  approval.py lapse RUN_DIR KEY --head COMMIT --as coordinator [--at ISO]
  approval.py carry-over RUN_DIR KEY COMMIT [--at ISO]
  approval.py status RUN_DIR KEY

question prints what an approval question must give: the line that names its
commit, and what an earlier approval no longer covers. It writes nothing.

give records the user's approval of the commit that the `Commit:` line of the
item's questions file names, whatever the head is by now.

lapse ends an approval after the watch found COMMIT at the head, and sets the
watched item ready.

carry-over moves the approval to COMMIT, which the run has just pushed, when
the pull request's diff is still the approved one. Otherwise the approval
lapses.

status prints `approved COMMIT`, `approval needed` or `approval not needed`.

Exit status: 0 done, and the line printed says what; 1 nothing was changed,
and the command can run again; 2 the command was given wrongly.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from approval_forge import GitHub, PullRequest
from diff_fingerprint import (
    IncomparableError,
    Part,
    differing_paths,
    digest_of,
    fingerprint_of,
)
from item_status import (
    WATCH_STEP,
    approval_of,
    awaits_approval,
    is_commit_id,
    requires_approval,
)
from now import utc_now
from run_state import COORDINATOR, UnknownItemError, amend_item, read

NOT_THE_APPROVED_COMMIT = "the head is not the approved commit"
NOT_THE_HEAD = "the commit is not the head"
DIFFERENT_DIFF = "the diff differs"
NO_COMPARISON = "the diffs cannot be compared"
COMMIT_LINE = re.compile(r"^Commit: (\S+)$", re.MULTILINE)
SYNC_RECORD = ".accelerator/state/integrations/{}/last-sync.json"
SECONDS_BETWEEN_READS = 10
READS_AFTER_A_PUSH = 6
COMMITS_LISTED = 20

type Item = dict[str, object]


class NothingChangedError(Exception):
    pass


def give(run_dir: Path, key: str, at: str, forge: GitHub) -> str:
    item = _item(run_dir, key)
    commit = _commit_named_in(item)
    approval = {"commit": commit, "seen": commit, "at": at}
    without = ""
    try:
        parts = _parts_of(forge, forge.pull_request(item["pr"]), commit)
    except (OSError, ValueError, LookupError) as cause:
        without = f"; it cannot be carried over: {cause}"
    else:
        approval["diff"] = _store_parts(run_dir, key, commit, parts)

    def approved(item: Item) -> Item:
        item.pop("lapsed_approval", None)
        return item | {"approved": approval}

    amend_item(run_dir, key, approved, at)
    return f"approved {commit}{without}"


def _commit_named_in(item: Item) -> str:
    questions = item.get("questions")
    if not questions:
        raise NothingChangedError("the item has no question on file")
    named = set(COMMIT_LINE.findall(Path(questions).read_text()))
    if len(named) != 1 or not is_commit_id(*named):
        raise NothingChangedError(
            f"{questions} does not name one commit: ask the question again"
        )
    return named.pop()


def lapse(run_dir: Path, key: str, head: str, at: str) -> str:
    outcome = "no approval"

    def lapsed(item: Item) -> Item:
        nonlocal outcome
        approval = approval_of(item)
        if approval and approval["commit"] == head:
            outcome = f"the approval covers {head}"
        elif approval:
            outcome = f"lapsed: {NOT_THE_APPROVED_COMMIT}"
            item = _without_approval(item, head, NOT_THE_APPROVED_COMMIT)
        if item["status"] == "running" and item.get("next") == WATCH_STEP:
            item["status"] = "ready"
        return item

    amend_item(run_dir, key, lapsed, at)
    return outcome


def _without_approval(
    item: Item, head: str, reason: str, files: Sequence[str] = ()
) -> Item:
    approval = item.pop("approved")
    lapsed = approval | {"head": head, "reason": reason}
    if files:
        lapsed["files"] = list(files)
    return item | {"lapsed_approval": lapsed}


def carry_over(
    run_dir: Path,
    key: str,
    commit: str,
    at: str,
    forge: GitHub,
    tracker: Callable[[], str],
    wait: Callable[[float], None],
) -> str:
    item = _item(run_dir, key)
    approval = approval_of(item)
    if approval is None:
        return "no approval"
    if approval["commit"] == commit:
        return f"approved {commit}"

    def end(head: str, reason: str, files: Sequence[str] = ()) -> str:
        _replace_approval(
            run_dir,
            key,
            approval,
            lambda item: _without_approval(item, head, reason, files),
            at,
        )
        named = f": {', '.join(files)}" if files else ""
        return f"lapsed: {reason}{named}"

    pull_request = _head_after_a_push(forge, item["pr"], commit, wait)
    head = pull_request.head
    if head == approval["commit"]:
        raise NothingChangedError(f"GitHub still shows {head} as the head")
    if head != commit:
        return end(head, NOT_THE_HEAD)
    try:
        differing = differing_paths(
            _approved_parts(run_dir, key, approval),
            _parts_of(forge, pull_request, commit),
            _sync_records(tracker()),
        )
    except IncomparableError as cause:
        return end(commit, f"{NO_COMPARISON} ({cause})")
    if differing:
        return end(commit, DIFFERENT_DIFF, differing)
    _replace_approval(
        run_dir,
        key,
        approval,
        lambda item: item | {"approved": approval | {"commit": commit}},
        at,
    )
    return f"approved {commit}"


def _head_after_a_push(
    forge: GitHub, number: object, commit: str, wait: Callable[[float], None]
) -> PullRequest:
    pull_request = forge.pull_request(number)
    for _ in range(READS_AFTER_A_PUSH - 1):
        if pull_request.head == commit:
            break
        wait(SECONDS_BETWEEN_READS)
        pull_request = forge.pull_request(number)
    return pull_request


def _replace_approval(
    run_dir: Path,
    key: str,
    expected: Item,
    replace: Callable[[Item], Item],
    at: str,
) -> None:
    def replaced(item: Item) -> Item:
        if item.get("approved") != expected:
            raise NothingChangedError("the approval changed meanwhile")
        return replace(item)

    amend_item(run_dir, key, replaced, at)


def _parts_of(
    forge: GitHub, pull_request: PullRequest, commit: str
) -> dict[str, Part]:
    fingerprint = fingerprint_of(forge.diff(pull_request.base, commit))
    counted_by_the_pull_request = (
        commit == pull_request.head and fingerprint.size == pull_request.size
    )
    if not counted_by_the_pull_request and len(
        fingerprint.parts
    ) != forge.changed_files(pull_request.base, commit):
        raise IncomparableError("GitHub does not give the whole diff")
    return fingerprint.parts


def _parts_file(run_dir: Path, key: str, commit: str) -> Path:
    return run_dir / "items" / key / "approved-diffs" / f"{commit}.json"


def _store_parts(
    run_dir: Path, key: str, commit: str, parts: dict[str, Part]
) -> str:
    file = _parts_file(run_dir, key, commit)
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=file.parent, delete=False
    ) as handle:
        json.dump(parts, handle, indent=2)
    Path(handle.name).replace(file)
    return digest_of(parts)


def _approved_parts(run_dir: Path, key: str, approval: Item) -> dict[str, Part]:
    if "diff" not in approval:
        raise IncomparableError("the approval holds no fingerprint")
    try:
        parts = json.loads(
            _parts_file(run_dir, key, approval["seen"]).read_text()
        )
    except (OSError, ValueError) as error:
        raise IncomparableError("the fingerprint cannot be read") from error
    if digest_of(parts) != approval["diff"]:
        raise IncomparableError("the fingerprint is not the approved one")
    return parts


def _sync_records(tracker: str) -> set[str]:
    return {SYNC_RECORD.format(tracker)} if tracker else set()


def status(run_dir: Path, key: str) -> str:
    item = _item(run_dir, key)
    settings = read(run_dir, "settings")
    if awaits_approval(key, item, settings):
        return "approval needed"
    if not requires_approval(key, item, settings):
        return "approval not needed"
    return f"approved {approval_of(item)['commit']}"


def question(
    run_dir: Path, key: str, forge: GitHub, tracker: Callable[[], str]
) -> list[str]:
    item = _item(run_dir, key)
    pull_request = forge.pull_request(item["pr"])
    lines = [f"Commit: {pull_request.head}"]
    lapsed = item.get("lapsed_approval")
    if lapsed:
        lines += _facts_of_the_lapse(lapsed, pull_request)
        lines += _new_commits(lapsed["commit"], pull_request, forge)
        lines.append(
            _files_that_differ(
                run_dir, key, lapsed, pull_request, forge, tracker
            )
        )
        lines.append(
            "- The run has not reviewed what is new since then, unless it ran "
            "/review-pr on this commit."
        )
    elif item.get("approved") and approval_of(item) is None:
        lines.append(
            "- An earlier approval named no commit, so it does not count."
        )
    return lines


def _facts_of_the_lapse(lapsed: Item, pull_request: PullRequest) -> list[str]:
    facts = [
        "- Nothing was merged.",
        f"- You saw and approved {lapsed['seen']} at {lapsed['at']}.",
    ]
    if lapsed["commit"] != lapsed["seen"]:
        facts.append(
            f"- The run then moved your approval to {lapsed['commit']}, "
            "which had the same diff."
        )
    facts.append(
        f"- The approval lapsed at the head {lapsed['head']}: "
        f"{lapsed['reason']}."
    )
    return facts


def _new_commits(
    covered: str, pull_request: PullRequest, forge: GitHub
) -> list[str]:
    comparison = forge.comparison(covered, pull_request.head)
    if comparison is None:
        return [
            (
                f"- GitHub no longer has {covered}, so the new commits and a "
                "link that compares the two are left out."
            )
        ]
    repository = pull_request.url.partition("/pull/")[0]
    link = f"- Compare: {repository}/compare/{covered}..{pull_request.head}"
    if comparison["status"] == "identical":
        return ["- The head is again the commit that the approval covered."]
    if comparison["status"] != "ahead":
        return ["- The branch was rewritten since then.", link]
    commits = [
        f"- New commit {commit['sha'][:12]} by "
        f"{_one_line(commit['commit']['author']['name'])}: "
        f"{_one_line(commit['commit']['message'])}"
        for commit in comparison["commits"][:COMMITS_LISTED]
    ]
    more = comparison["total_commits"] - len(commits)
    return [*commits, *([f"- And {more} more."] * bool(more)), link]


def _files_that_differ(
    run_dir: Path,
    key: str,
    lapsed: Item,
    pull_request: PullRequest,
    forge: GitHub,
    tracker: Callable[[], str],
) -> str:
    try:
        differing = differing_paths(
            _approved_parts(run_dir, key, lapsed),
            _parts_of(forge, pull_request, pull_request.head),
            _sync_records(tracker()),
        )
    except IncomparableError as cause:
        return f"- Which files differ is left out: {cause}."
    if differing:
        return f"- Files whose diff differs: {', '.join(differing)}."
    return (
        "- The diff is the one you approved, leaving out the content of the "
        "tracker's sync record."
    )


def _one_line(text: str) -> str:
    first = text.partition("\n")[0]
    return "".join(letter for letter in first if letter.isprintable())


def _item(run_dir: Path, key: str) -> Item:
    items = read(run_dir, "items")
    if key not in items:
        raise UnknownItemError(f"no item has the key {key}")
    return items[key]


def configured_tracker() -> str:
    return subprocess.run(
        ["accelerator", "config", "work", "integration"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def _commit_id(text: str) -> str:
    if not is_commit_id(text):
        raise argparse.ArgumentTypeError(f"not a full commit ID: {text}")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Approvals of a run.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("question", "give", "lapse", "carry-over", "status"):
        command = commands.add_parser(name)
        command.add_argument("run_dir", type=Path)
        command.add_argument("key")
    for name in ("give", "lapse"):
        commands.choices[name].add_argument(
            "--as", dest="writer", choices=[COORDINATOR], required=True
        )
    for name in ("give", "lapse", "carry-over"):
        commands.choices[name].add_argument("--at")
    commands.choices["lapse"].add_argument(
        "--head", type=_commit_id, required=True
    )
    commands.choices["carry-over"].add_argument("commit", type=_commit_id)
    return parser


def main(
    argv: Sequence[str] | None = None,
    forge: GitHub | None = None,
    tracker: Callable[[], str] = configured_tracker,
    wait: Callable[[float], None] = time.sleep,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    forge = forge or GitHub()
    place = (args.run_dir, args.key)
    try:
        at = getattr(args, "at", "") or (
            "" if args.command in {"question", "status"} else utc_now()
        )
        commands = {
            "question": lambda: "\n".join(question(*place, forge, tracker)),
            "give": lambda: give(*place, at, forge),
            "lapse": lambda: lapse(*place, args.head, at),
            "carry-over": lambda: carry_over(
                *place, args.commit, at, forge, tracker, wait
            ),
            "status": lambda: status(*place),
        }
        print(commands[args.command]())
    except UnknownItemError as refusal:
        parser.error(str(refusal))
    except (
        NothingChangedError,
        IncomparableError,
        OSError,
        LookupError,
        ValueError,
        subprocess.SubprocessError,
    ) as error:
        print(f"nothing changed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## Appendix C: The Stand-ins of the Rehearsal

`FAKE_GH_WORLD` names a JSON file with `head`, `state`, `checks`, `diffs` (by
commit), `calls`, `merged` and `pushes`. `pushes` maps a moment, such as
`before merge` or `after view`, to the heads that an outside push brings then.
`down` makes every call fail.

```python
#!/usr/bin/env python3
"""A stand-in for gh. world.json holds the forge; `pushes` maps a kind of
call to the head that an outside push brings just before or after it."""
import json, os, re, sys
from pathlib import Path

WORLD = Path(os.environ["FAKE_GH_WORLD"])
world = json.loads(WORLD.read_text())
args = sys.argv[1:]
path = args[-1]
kind = (
    "view" if args[:2] == ["pr", "view"]
    else "merge" if args[:2] == ["pr", "merge"]
    else "diff" if "application/vnd.github.diff" in " ".join(args)
    else "comparison" if "/compare/" in path
    else "rules" if "/rules/" in path else "protection"
)
world["calls"].append(kind)


def push(moment):
    queue = world["pushes"].get(f"{moment} {kind}", [])
    if queue:
        head = queue.pop(0)
        world["head"] = head or world["head"]


def done(text="", code=0, error=""):
    push("after")
    WORLD.write_text(json.dumps(world))
    sys.stdout.write(text)
    sys.stderr.write(error)
    sys.exit(code)


push("before")
if world.get("down"):
    done(code=1, error="error connecting to api.github.com")
if kind == "view":
    diff = world["diffs"].get(world["head"], "")
    count = diff.count("diff --git")
    done(json.dumps({
        "state": world["state"], "mergeStateStatus": "CLEAN",
        "reviewDecision": "", "headRefOid": world["head"],
        "baseRefName": "main", "changedFiles": count,
        "additions": diff.count("\n+n"), "deletions": diff.count("\n-o"),
        "url": "https://github.com/o/r/pull/17",
        "statusCheckRollup": [{
            "name": "build", "conclusion": "SUCCESS",
            "status": "COMPLETED" if world["checks"] else "QUEUED"}],
    }))
if kind == "merge":
    match = args[args.index("--match-head-commit") + 1]
    if match != world["head"]:
        done(code=1, error="Head branch was modified. Review and try again")
    world["state"], world["merged"] = "MERGED", match
    done()
if kind == "diff":
    commit = path.rpartition("...")[2]
    if commit not in world["diffs"]:
        done(code=1, error="gh: Not Found (HTTP 404)")
    done(world["diffs"][commit])
if kind == "comparison":
    old, new = re.search(r"compare/([^.]+)\.\.\.(\w+)", path).groups()
    done(json.dumps({"status": "ahead", "total_commits": 1, "commits": [
        {"sha": new, "commit": {"author": {"name": "Ann"},
                                "message": "Outside push"}}],
        "files": [{}] * world["diffs"].get(new, "").count("diff --git")}))
done("[]") if kind == "rules" else done(
    '{"contexts": ["build"], "checks": []}')
```

```sh
#!/bin/sh
case "$*" in
  "config work integration") echo linear ;;
  *) echo "Current Date/Time (UTC): 2026-03-04T05:06:07+00:00" ;;
esac
```

## Appendix D: Changes to the Documents

After Phase 1, which is shown there in full.

````diff
--- advance-work-item/SKILL.md
+++ advance-work-item/SKILL.md
@@ -126,6 +126,8 @@
 2. If the branch was pushed before, push it by name. If the item has a pull
    request, retarget it to the default branch with the host's CLI.
 3. Only then unset `items/{item}/stacked_on` with `{run-state} unset`.
+4. If the item has a pull request, run the carry-over that "The approval" in
+   `/land-pr` gives. If the approval lapses, go on: the tick asks for a new one.
 
 Leave `next` as it is. Pass back a conflict you cannot resolve with
 certainty.
--- advance-work-item/templates/questions.md
+++ advance-work-item/templates/questions.md
@@ -2,6 +2,8 @@
 
 Run: {run id}
 Asked: {UTC time from now.py}
+Commit: {only for the approval of a pull request: the full ID that `approval.py
+question` prints; otherwise leave this line out}
 Round: {n}
 Raised by: {the skill, or the event, that raised them}
 
--- land-pr/SKILL.md
+++ land-pr/SKILL.md
@@ -41,13 +41,14 @@
 **Skill directory**: `${CLAUDE_SKILL_DIR}`
 **Run-state script**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/scripts/run_state.py`
 (write only `items/<this item>/…` and the events log; never `settings/`)
+**Approval script**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/scripts/approval.py`
 **Clock script**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/scripts/now.py`
 **Glossary**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/reference/glossary.md`
 
-**IMPORTANT**: Wherever `{skill dir}`, `{run-state}`, `{now}`, `{run dir}`,
-`{item}` or `{prs directory}` appears below, substitute the resolved
-value. `{item}` is the item's record key, never its work-item ID. Take every
-time from `{now}`.
+**IMPORTANT**: Wherever `{skill dir}`, `{run-state}`, `{approval}`, `{now}`,
+`{run dir}`, `{item}` or `{prs directory}` appears below, substitute the
+resolved value. `{item}` is the item's record key, never its work-item ID. Take
+every time from `{now}`.
 
 You run one landing stage for one item, in its item workspace, then end
 with the result block. The skills you run (`/explore-pr`, `/review-pr`,
@@ -86,6 +87,10 @@
 again and land its file as the project's convention says (`/raise-pr`
 documents it).
 
+The file is a commit like any other, and an approval does not cover it. So while
+an approval stands, no stage describes the pull request again, neither after a
+rebase nor after a sync commit.
+
 ## Decisions
 
 Your brief carries the authority block. Wherever a skill you run would ask
@@ -166,8 +171,10 @@
    merged base, then retarget the pull request to the default branch with the
    host's CLI, and only after that unset `items/{item}/stacked_on` with
    `{run-state} unset`.
-4. Run `/describe-pr <n>` if the change alters what the description says.
-5. Set `next` to `L7` and `status` as "The approval" says.
+4. Run the carry-over for the commit you pushed ("The approval").
+5. If no approval stands now, run `/describe-pr <n>` if the change alters what
+   the description says.
+6. Set `next` to `L7` and `status` as "The approval" says.
 
 ## Stage: repair
 
@@ -195,20 +202,39 @@
 The user approves the pull request before the watch when the authority block
 calls for a checkpoint or the brief says PR review was chosen.
 
-**An approval covers only what the user has seen.** In any stage, unset
-`items/{item}/approved` before you change the item's own code or documents, not
-after it: an interruption must never leave an approval beside a change the user
-has not seen. When you go on from an interrupted attempt, do the same before you
-push a change it left. A rebase that needed no such change, or a new
-description, keeps the approval.
+**An approval covers one commit**, the one that the user saw. In any stage,
+unset `items/{item}/approved` before you change the item's own code or
+documents, the description's file included, not after it: an interruption must
+never leave an approval beside a change the user has not seen. When you go on from an
+interrupted attempt, do the same before you push a change it left. A state file
+that `merge_state_file.py` merges is no such change.
+
+**The carry-over** keeps the approval over a rebase or a sync commit that the
+run pushed. After the push, and after any change of the pull request's base, run
+`{approval} carry-over {run dir} {item} <the full ID of the pushed commit>`. It
+compares the diffs and prints one line:
+
+- `approved <commit>`: the approval covers the pushed commit.
+- `lapsed: <reason>`: the approval has ended, and the user is asked again.
+- `no approval`: there was none to move.
+
+When it exits with 1 it has changed nothing, and says why: run it again, up to
+three times. If it still fails, go on, and say so in the step report. The watch
+does not merge a commit that the approval does not cover.
+
+A sync commit holds nothing but the tracker's sync record. Any other changed
+file, such as a work item that the sync pulled, ends the approval.
 
 `prepare`, `update` and `repair` each end with this, and write `next` and
 `status` last, in one write (`{run-state} set {run dir} items/{item}/next L7
 items/{item}/status <status>`):
 
-1. When the approval is needed and `items/{item}/approved` is not `true`, write
-   it to the questions file as a question of class `checkpoint`, as "Decisions"
-   says, with the links to the pull request and the review deck. Set
+1. When `{approval} status {run dir} {item}` prints `approval needed`, write it
+   to the questions file as a question of class `checkpoint`, as "Decisions"
+   says, with the links to the pull request and the review deck. Take what it
+   must say from `{approval} question {run dir} {item}`, run after your last
+   push: its `Commit:` line goes under `Asked:`, and its other lines, whole and
+   unchanged, under "What led here". Set
    `items/{item}/needs_user '"<one sentence>"'`, `items/{item}/questions
    '"<path>"'` and `status` `paused`. The outcome stays `done`, and the result
    block's `needs-user:` line names the question.
@@ -241,7 +267,8 @@
 per change of state and exits with: 0 merged (or ready, without
 `--merge`), 1 checks failing, 2 merge refused, 3 behind or in conflict
 with its base, 4 closed, 5 timed out, 6 changes requested, 7 the watch
-itself failed, 8 merge withheld because the item's record no longer allows it.
+itself failed, 8 merge withheld because the item's record no longer allows it,
+9 the head is not the approved commit.
 
 ## Record and return
 
--- orchestrate-work/reference/briefs.md
+++ orchestrate-work/reference/briefs.md
@@ -3,9 +3,10 @@
 Terms are defined in `glossary.md`. A brief is all a subagent knows:
 resolve every path to an absolute one and every placeholder to its value
 before sending. Keep briefs short: the skill the subagent loads carries the
-method; the brief carries only this run's facts. `<run_state.py>` and `<now.py>`
-stand for the absolute paths of those two scripts in `{skill dir}/scripts/`: a
-subagent that loads no skill of the run cannot find them by name.
+method; the brief carries only this run's facts. `<run_state.py>`, `<now.py>`
+and `<approval.py>` stand for the absolute paths of those scripts in
+`{skill dir}/scripts/`: a subagent that loads no skill of the run cannot find
+them by name.
 
 Every step brief (a work-item step, a live session, landing a pull
 request) carries this line:
@@ -211,6 +212,16 @@
 <the decision protocol, as above>
 ```
 
+For the approval of a pull request, add:
+
+```
+Links: <the pull request>, <the review deck, or none>
+Run <approval.py> question <run dir> <key> last, just before you write. Put its
+`Commit:` line under `Asked:`, and its other lines, whole and unchanged, under
+"What led here". If it fails, write no question and return failed: no approval
+can be recorded for a question that names no commit.
+```
+
 ## Unstacking an item
 
 For an item that stays in the run while an item below it is deferred.
--- orchestrate-work/reference/contributing.md
+++ orchestrate-work/reference/contributing.md
@@ -17,8 +17,8 @@
 - **One vocabulary.** Use the terms in `glossary.md`; add a term there
   before using it anywhere else.
 - **One definition of what a record means.** `scripts/item_status.py` says what
-  an item's record means for the run: settled, deferred, closed, waited for, or
-  overtaken by its deferral. `run_state.py`, `recovery.py` and
+  an item's record means for the run: settled, deferred, closed, waited for,
+  approved, or overtaken by its deferral. `run_state.py`, `recovery.py` and
   `report-progress`'s `render_progress.py` all import it, the last from its own
   location. Never keep a second set of statuses.
 - **A rule about the record belongs in a script.** `run_state.py tick`,
@@ -34,9 +34,12 @@
      from `tick` or `recover`, a wait, a question, or a dependency that can
      still land.
   3. No watch starts or goes on while the item is on hold, a decision about it
-     is open, an approval is due, or its next step is another one.
+     is open, an approval is due, or its next step is another one. No watch
+     merges a head that is not the approved commit, where one is required:
+     `test_watch_pr.py` tests that, since no record holds the head.
   4. A wait or a question ends with its cause: each is recorded in one place,
-     and what ends it removes that record.
+     and what ends it removes that record. A new approval removes the
+     `lapsed_approval` that its question was about.
   5. The report says `moving` only when something moves, and `finished` only
      when nothing is left to do.
 
--- orchestrate-work/reference/glossary.md
+++ orchestrate-work/reference/glossary.md
@@ -233,11 +233,26 @@
   user's go-ahead is needed (for example after the plan review at level 3).
   See "Checkpoints" in `involvement-levels.md`.
 - **Go-ahead** — the user's decision that ends a checkpoint. The go-ahead for a
-  pull request is its **approval**, held as `items/<key>/approved: true`. It
-  covers only what the user has seen: "The approval" in `/land-pr` says which
-  changes end it. The tick prints `approval <key>` in place of `watch <key>`
-  while it is missing and the level (3 or above) or the choice of PR review
-  calls for it.
+  pull request is its approval.
+- **Approval** — the user's go-ahead for one commit of a pull request, the one
+  that the question named. `items/<key>/approved` holds that commit (`seen`),
+  the time of the answer (`at`), the commit it covers now (`commit`) and, when
+  the forge gave the diff, its fingerprint (`diff`). Any other value, such as
+  `true`, is no approval. Only `approval.py` writes one. The tick prints
+  `approval <key>` in place of `watch <key>` while it is missing and the level
+  (3 or above) or the choice of PR review calls for it.
+- **Fingerprint** — what a pull request's diff changes, without what a rebase
+  alone changes. The record holds one digest of it. Its parts, one for each
+  file, are in `<run directory>/items/<key>/approved-diffs/`.
+- **Carry-over** — `approval.py carry-over`, which moves an approval to a commit
+  that the run itself has pushed, when the pull request's diff is still the
+  approved one.
+- **Lapse** — the end of an approval because the pull request moved to a commit
+  that it does not cover. The approval is kept as `items/<key>/lapsed_approval`,
+  with the head and the reason, until the user gives a new one. An approval that
+  the run unsets before a change of its own is withdrawn, and does not lapse.
+- **Sync commit** — a commit that only brings the tracker's sync record up to
+  date.
 
 ## Decision protocol
 
@@ -337,7 +352,8 @@
 - **Watch** — `watch_pr.py` running in the background on one pull request,
   printing one line per change of state. The watch of an item's own pull request
   ends once the item's record no longer allows the merge: another next step, a
-  hold, an open decision, or an approval that is due and not given.
+  hold, an open decision, or an approval that is due and not given. Where an
+  approval is required, it merges only the approved commit.
 - **Required check** — a check the base branch's protection or rulesets
   require, as the forge reports them. Only required checks block a merge;
   a failure of any other check (an **optional check**) is reported once,
--- orchestrate-work/reference/involvement-levels.md
+++ orchestrate-work/reference/involvement-levels.md
@@ -27,7 +27,8 @@
   dispatches the next step before the user has answered. The outcome stays
   `done`.
 - **The coordinator** puts that question to the user. On the go-ahead it writes
-  the journal entry, and then lets the item continue with `run_state.py continue
+  the journal entry, records an approval with the script that `landing.md` names,
+  and then lets the item continue with `run_state.py continue
   <run dir> <key> --as coordinator`, which also ends the question. When the user
   asks for changes, it writes them to the answers file, sets `next` back to the
   step (to `repair` for a pull request), and goes on as with the answer to a
--- orchestrate-work/reference/landing.md
+++ orchestrate-work/reference/landing.md
@@ -9,16 +9,24 @@
 user chose PR review.
 
 1. **On `approval <key>`**, have the question prepared, with the links to the
-   pull request and the review deck. Set `needs_user`, `questions` and the
+   pull request and the review deck (`briefs.md`, "Preparing a decision"). It
+   names the commit that it is about. Set `needs_user`, `questions` and the
    status `paused` in one `set`, and ask. Go on as "Checkpoints"
    (`involvement-levels.md`) says.
-2. **On the go-ahead**, set `items/<key>/approved` to `true` before you let the
-   item continue. While that is set, no checkpoint is due after a landing stage.
-   `/land-pr` unsets it before it changes anything the user has seen.
+2. **On the go-ahead**, run `{skill dir}/scripts/approval.py give {run dir}
+   <key> --as coordinator` before you let the item continue. It records the
+   commit that the question names, whatever the head is by now. Never write an
+   approval any other way. When it exits with 1 it recorded none, and says why:
+   have the question prepared again. While an approval stands, no checkpoint is
+   due after a landing stage. "The approval" in `/land-pr` says what ends it.
 3. **When the user withdraws an approval**, or asks you not to merge one pull
    request yet, in one `set`, set the item's `open_decision`, and its `approved`
    to `false`: an interruption between two writes would keep the approval.
 
+**A sync commit** that the project's rules ask for comes between the approval and
+the watch. Have it made and pushed before you start the watch. "The approval" in
+`/land-pr` says what it may hold, and which command then keeps the approval.
+
 ## The watch's exit status
 
 For 0, the watch's last line picks the row: the user may have merged.
@@ -33,3 +41,4 @@
 | 5 | timed out | Report the item as slow and start the watch again. |
 | 7 | the watch itself failed | Start the watch again once. If it fails again, set `open_decision` and the status `failed` in one `set`, and ask the user, with its last line. |
 | 8 | the record withholds the merge | If the item is still `running` at `L7`, set it `ready`. Tick. |
+| 9 | the head is not the approved commit | Run `{skill dir}/scripts/approval.py lapse {run dir} <key> --head <the head that the watch's last line names> --as coordinator`. It ends the approval and sets the item `ready`, in one write. Tick. |
--- orchestrate-work/reference/recovery-and-hand-over.md
+++ orchestrate-work/reference/recovery-and-hand-over.md
@@ -43,7 +43,10 @@
    `work_item` to the record key on every record that has none, unless its key
    is run-local; move a question of your own from `needs_user` to
    `open_decision`; and set `next` to `repair` on an item that is `failed` at
-   `L7`.
+   `L7`. Stop each watch that still runs, since it keeps the rules it started
+   with, and do not name its item as `--live` below. An `approved: true` names
+   no commit and is no approval: leave it, and the tick asks the user once more.
+   Have a question for an approval that has no `Commit:` line prepared again.
 2. Settle what only the journal holds ("Open obligations", below).
 3. Run `run_state.py recover <run dir> --as coordinator`, with `--live <key>`
    for each item whose agent or watch still runs, so that no item has two agents
--- orchestrate-work/reference/scheduling.md
+++ orchestrate-work/reference/scheduling.md
@@ -354,8 +354,8 @@
    or a base that moved, dispatch the same brief again, with the number and the
    watch's last line. Never use `/land-pr update` or `repair` here: both set the
    item `ready` for its watch, and the run could then merge the item the user
-   deferred. For any other end of the watch, do as for an item (SKILL.md,
-   section 5), but ask the user in place of setting the item's status.
+   deferred. For any other end of the watch, do as for an item (`landing.md`,
+   "The watch's exit status"), but ask the user in place of setting the item's status.
 5. When it has merged, name it in a journal entry, and remove the workspace it
    was made in. The file is landed.
 
````
