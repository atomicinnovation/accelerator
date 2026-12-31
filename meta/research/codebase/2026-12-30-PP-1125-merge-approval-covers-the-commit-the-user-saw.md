---
type: "codebase-research"
id: "2026-12-30-PP-1125-merge-approval-covers-the-commit-the-user-saw"
title: "How a merge approval can cover only the commit that the user saw"
date: "2026-12-30T14:44:35+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1125"
parent: "work-item:PP-1125"
relates_to: ["codebase-research:2026-12-30-PP-1109-orchestration-skills-user-feedback"]
topic: "How a merge approval can cover only the commit that the user saw"
tags: ["research", "codebase", "skills", "orchestration", "land-pr", "approval"]
revision: "51a301ba"
repository: "accelerator"
last_updated: "2026-12-30T14:44:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How a merge approval can cover only the commit that the user saw

**Date**: 2026-12-30T14:44:35+00:00
**Author**: Toby Clemson
**Git Commit**: 51a301ba (`main@origin`)
**Branch**: jj workspace `approval-commit` (no bookmark)
**Repository**: accelerator

Paths are relative to `.claude/skills/` unless they start with `meta/`. OW is
`orchestrate-work`, LP is `land-pr`. Line numbers are those of 51a301ba.

## Research Question

PP-1125 wants the run to record the approved commit, to merge no other, and to
carry the approval over only when the run itself moved the pull request to a
commit with the same diff. How do the skills hold an approval today, what must
change, what does GitHub guarantee, and how does this fit with PP-1117 (re-test
before a merge) and PP-1122 (sync just before a merge)?

## Summary

- **The change to the scripts is small in the guard and larger in the
  carry-over.** One function decides what an approval is
  (`awaits_approval`), and one method merges (`merge_when_allowed`). Both are
  already shared by the tick and the watch. No script writes an approval today:
  the coordinator does it by prose.
- **GitHub closes the last gap itself.** `gh pr merge --match-head-commit A`
  sends `expectedHeadOid`, and the forge refuses when the head is not A. Today
  the watch sends the head it has just read. Sending the approved commit is
  enough to make the merge safe; the checks before it only give a clear message.
- **The compare endpoint is the right source for the diff.** It served whole
  diffs of over 100 MB. The pull request's own diff endpoint did not: it refused
  #390 and #391 (more than 20,000 lines).
- **The fingerprint works on real rebases.** For #374's rebase, a prototype
  found one difference in 17 files: the sync record. That is the case the item
  wants to pass.
- **Four traps are not in the item.** `gh` refuses some diffs because of control
  characters; a text-mode read changes line endings; the head on GitHub can lag
  behind a push; and a fingerprint for each file makes the run's record and its
  events log large.
- **`orchestrate-work/SKILL.md` has 32 bytes left.** The exit-status table
  (about 1.3 KB) must move to `reference/` before anything else is added. All
  three items need this.
- **Best order: PP-1125, then PP-1117, then PP-1122**, one after the other. They
  change the same method, the same table and the same landing stages.
- **PP-1122 and PP-1125 disagree in one place.** PP-1122 describes the pull
  request again after a repeated landing sync. That commit ends the approval
  which PP-1125 has just carried over.

## Detailed Findings

### Where the approval is written, read and ended today

**Written as `true`** by the coordinator alone, by prose:
`OW/reference/involvement-levels.md:42-46`. It is one write, and `run_state.py
continue` is a second one. `OW/reference/glossary.md:235-240` gives the form
`items/<key>/approved: true`.

**Read by script** in one place, `awaits_approval`
(`OW/scripts/item_status.py:144-153`, `item.get("approved") is True`). Two
callers use it:

- the tick, `_next_action` (`OW/scripts/run_state.py:380-389`), which prints
  `approval <key>` or `watch <key>`;
- the watch, through `what_ends_the_watch` (`item_status.py:156-169`) and
  `what_withholds_the_merge` (`LP/scripts/watch_pr.py:270-277`). It runs at each
  poll (`:320`) and again just before the merge (`:440`), and ends with 8.

**Read by agents** in two places: `LP/SKILL.md:209` ("is not `true`") and
`involvement-levels.md:45` ("While that is set, no checkpoint is due"). If line
209 is not changed with the script, every landing stage asks again.

**Ended:**

| Who | How | Where |
|---|---|---|
| `/land-pr update` | unset, before it resolves a conflict in the item's own files | `LP/SKILL.md:158-159` |
| `/land-pr repair` | unset, before a fix or a response to a review | `LP/SKILL.md:182`, `:186` |
| any landing stage | unset, before a change or before it pushes one an interrupted attempt left | `LP/SKILL.md:198-203` |
| coordinator | unset, after an unstacking | `OW/reference/scheduling.md:371` |
| coordinator | `false`, pull request closed (status 4) | `OW/SKILL.md:273` |
| coordinator | `false`, the user withdraws it | `involvement-levels.md:51-54` |

`LP/SKILL.md:202-203` keeps it over a clean rebase and over a new description.
Both move the head, so under the new rule both end it unless the command carries
it over. The description never can: the coordinator settled that on 2026-12-30.

`recovery.py`, `continue` and `render_progress.py` never touch the field. So a
recovery and a `continue` keep an approval, and would keep a lapse record too.
That is safe, because the watch compares the commit.

### The record: a commit in place of `true`

The form that fits the item and the code:

```json
"approved": {
  "commit": "<the commit it covers, full ID>",
  "seen": "<the commit the user saw, full ID>",
  "at": "<time of the answer>",
  "diff": {"digest": "<sha256>", "parts": "<file in the run directory>"}
}
```

- `commit` and `seen` are equal until a carry-over moves `commit`. `diff` is
  absent when the diff could not be read.
- An approval is valid when `commit` and `seen` are full IDs (40 or 64
  lower-case hexadecimal digits) and `at` is a time. Anything else is no
  approval: `true`, `false`, an empty string, a short ID, an object without a
  time. The reader must not fail on any of them.
- `lapsed_approval` holds the same object plus `head` and `reason` (and `files`
  when the diff differs).

**One definition.** Put a pure function in `item_status.py` that returns the
approved commit, or nothing, and let `awaits_approval` use it. The watch needs a
second one: the commit it must match, which is nothing when no approval is
required. An item at level 2 with an old approval must merge as today.

**Older records.** `approved: true` fails safe with no migration code. The tick
prints `approval <key>`, and a watch that runs ends with 8. The step for older
runs in `OW/reference/recovery-and-hand-over.md:42-46` should say so. Two traps:

- `run_state.py set items/a/approved/commit …` fails with an `AttributeError`
  when `approved` is already `true` or `false`, because `_put`
  (`run_state.py:162-169`) walks into the old value. A script must write the
  whole object.
- `_parse_value` (`run_state.py:503-507`) reads a VALUE as JSON first, so an ID
  of digits only, or one like `12e34`, becomes a number. A script with an
  argument of its own avoids this.

**A script must write it, not `set`.** The value is JSON, and the gating hook
allows no `{` outside the turn that invoked the skill
(`scheduling.md:56-59`). A go-ahead arrives in just such a turn. A command with
plain arguments (`<run dir> <key> <commit>`) passes the hook.

### Four commands

| Command | Caller | Needs the forge | Effect, in one write |
|---|---|---|---|
| record an approval of commit A | coordinator, on the go-ahead | yes, for the diff only | writes `approved`, removes `lapsed_approval` |
| record a lapse, head B from the watch's line | coordinator, after 9 | no | moves `approved` to `lapsed_approval`, sets the item `ready` |
| carry over to commit B | landing stage or coordinator, after a push | yes | moves `commit`, or records a lapse |
| describe the lapse for the question | the agent that writes the question | yes | prints commits, files and link; writes nothing |

The fourth is optional. The item asks for that data in prose, and a script keeps
it exact.

**Where they go.** `OW/scripts/` is the only folder that the rules of both
skills allow (`OW/SKILL.md:12-18`, `LP/SKILL.md:11-16`). `run_state.py` has no
network access today and should keep none, so a new script is better, with the
diff parser as a pure module beside it. `run_state.py` provides `_locked`,
`_load` and `_change` for the single write. `_change` can only set values, so it
needs a way to set and remove in one write. `record` should demand `--as
coordinator`; `carry-over` must work without it, since a landing stage runs it.

**Which commit is recorded.** The one that the question names. No field holds it
today, and the questions template has no line for it
(`advance-work-item/templates/questions.md:4` has only `Asked:`). A line
`Commit: <full ID>` there gives the coordinator the value from the file it
already reads. The review deck is built at `L3`, before the fixes of `L5`
(`LP/SKILL.md:124-145`), so it can show an older commit than the question names.

### How the watch learns the head

`GitHub.view` (`watch_pr.py:173`) reads `headRefOid` with the state and the
checks in one `gh pr view` call, so the checks and the head belong together. The
merge then passes that head (`:443`).

The change:

1. In `poll`, after "merged" and "closed", read the record once and decide both
   results from it: 8 first, then 9. Two reads could see two different records.
2. In `merge_when_allowed`, repeat that decision as the last act before the
   merge, with the head from this poll and a fresh record.
3. Without `--merge`, repeat it before "ready to merge" too. Today that branch
   returns before the second check (`:431-433`).
4. Pass the approved commit to `merge`, or the head when no approval is
   required.
5. When the merge is refused, read the head again: 9 if it moved, 2 if it did
   not or cannot be read. Do not parse the refusal text, which GitHub does not
   document.
6. After `merge_requested`, check nothing, as today (`:337`).

The line should name both full IDs, since the lapse command takes the head from
it.

**What GitHub guarantees.** The REST documentation of the merge endpoint calls
`sha` the "SHA that pull request head must match to allow merge", with 409 when
it does not match. `gh` uses GraphQL's `expectedHeadOid`: "OID that the pull
request head ref must match to allow merge; if omitted, no check is performed"
(read from the live schema; `gh` 2.102.0 passes the option through unchanged).
So a merge of any commit but A cannot happen through the watch. It does not
guarantee:

- anything about the base, which may have moved (PP-1117's subject);
- anything about a merge that somebody else makes. A watch that finds the pull
  request merged reports 0, whichever commit it was;
- the same with a merge queue. `gh` then only adds the pull request to the
  queue. The item leaves this out, and this repository has none.

**The head can lag.** GitHub does not say that a read straight after a push
shows the new head. If the carry-over command reads too early, it records a
lapse with "the commit is not the head", and the user is asked without need. It
should read again for a short time before it decides. I did not see a lag; this
is a precaution.

### The fingerprint

**Source: the compare endpoint, in the diff media type**
(`repos/{owner}/{repo}/compare/<base branch>...<commit>`). It starts at the
merge base, as the pull request's page does. Read-only checks on 2026-12-30:

| Case | Compare endpoint | Pull request's diff endpoint |
|---|---|---|
| #393, #380, #379, #371, #378, #366, #358, #388 | whole | the same bytes |
| #390 (213 files, 38,378 lines) | whole, 2.9 MB | refused, HTTP 406, "exceeded the maximum number of lines (20000)" |
| #391 (243 files, 49,979 lines) | whole, 3.5 MB | refused, HTTP 406 |
| a range of 1,395 to 7,988 files, 23 to 131 MB | whole, in 2 to 10 seconds | not tried |
| an unknown commit | `Not Found (HTTP 404)` | — |

GitHub's documentation gives limits for a diff on its pages: 20,000 lines, 1 MB
in all, 500 KB for a file and 300 files. The compare answer in the diff form
went past all four. The documentation does not promise that, so the completeness
check below stays.

**The JSON form of the same endpoint is no substitute.** It lists at most 300
files, and leaves out the `patch` of large ones: the sync record in every pull
request that had it, and up to several small files in #390.

**One part for each file.** Split at the lines that start a file. Keep the path,
the modes, the rename lines, and every added, removed and unchanged line. Drop
the numbers and the text of the `@@` lines, and the two object IDs of the
`index` line. That line also carries the mode when the mode does not change, so
it must be cut, not dropped.

**Traps:**

- **Control characters.** From version 2.97.0 on, `gh api` refuses an answer
  with terminal escape sequences: "pass --allow-escape-sequences to output it
  anyway". 2.102.0 refused all four large ranges for this. 2.83.1 and 2.92.0 do
  not know the option and fail on it. The repository pins 2.89.0, but the shell
  here found 2.102.0. So call without the option, and repeat with it on that
  refusal.
- **Bytes, not text.** The watch reads `gh` with `text=True`. That turns `\r\n`
  into `\n`, so a change of line endings, which must count, disappears. It also
  fails on a file that is not UTF-8, which one range contained. Read bytes, and
  split only at `\n`: Python's `splitlines` also splits at other characters.
- **A line of content can look like a header.** Count the lines that each `@@`
  line announces, and read a header only outside them. The same count shows a
  diff that was cut inside a file.
- **A diff that lacks whole files** shows only in the number of files. For the
  head, compare with `changedFiles` of the pull request. For a commit that is no
  longer the head, only the JSON list helps, and only below 300 files. Without
  either, record no fingerprint.
- **Renames.** Git finds a rename by likeness. A rebase can change the
  `similarity index` of a rename whose content did not change in the pull
  request. The item's list of what is left out does not name that line. I
  recommend to leave it out, since it is calculated. A rename that is found on
  one side only shows as a different diff, which ends the approval. That is
  safe.
- **Binary files** show as `Binary files … differ`, with nothing to compare. The
  item gives such a diff no fingerprint, so its approval never carries over. The
  repository has few binary files.

**The sync record** is one line of about 360 KB, so its part of the diff is
about 720 KB in every pull request that has it. The comparison leaves the
content out before it hashes. A sync record that is deleted, renamed or given
another mode still counts.

**Tried on real pushes** with a prototype of 40 lines in a scratch folder,
against the base that each pull request merged into:

| Forced push | Files | Files whose part differs |
|---|---|---|
| #374, 9f38a532 to 83a16542 | 18, 17 | the sync record only |
| #371, c5209ce1 to a9d6826d | 22, 21 | the sync record, the description |
| #371, 7ffe3d71 to 17dc1773 | 21, 22 | the sync record, the description |
| #371, 17dc1773 to d45d4903 | 22, 22 | the sync record, the description |
| #371, a9d6826d to 7ffe3d71 | 21, 21 | two test files, the description |
| #368 (two), #367, #380 | 36 to 97 | 10 to 72, changes of content |

So the comparison does what the item wants. It also shows the price of the
settled decision on descriptions: in all four pushes of #371 the description
changed, so each would have ended the approval. The rule "no new description
after a kept approval" is what makes the carry-over useful.

**Size of the record.** A map from path to a full SHA-256 is about 29 KB for
#391, 26 KB for #390, and 2 to 8 KB for smaller ones. In `state.json` that has
two costs. `_change` writes each new value whole to `events.log`
(`run_state.py:158`), and agents read a whole record, or all of `items`, by
instruction (`OW/reference/briefs.md:45`, `:206`, `:303`). I recommend one
digest in the record, and the map in a file under `items/<key>/`, named after
the commit and written before the record. If the file is missing, the diffs
cannot be compared.

### The carry-over command

1. Read the record. No approval: say so, change nothing.
2. Read the pull request: head, base branch, number of files. A failure here
   changes nothing.
3. The named commit is not the head, also after a few more reads: lapse.
4. No fingerprint in the record: lapse, "the diffs cannot be compared".
5. Read the compare diff of the named commit. 404, 406 or 422, a binary file or
   an incomplete diff: lapse, same reason. No connection, 401, 403, 429 or a
   5xx: fail, change nothing. A 404 means an unknown commit only because step 2
   has just read the same repository.
6. Leave out the sync record of the active tracker (`accelerator config work
   integration`; empty means none). Compare. The same: set `commit`. Different:
   lapse, with the files.

Under the lock, check that `approved` is still the value from step 1, since the
user may have withdrawn it while the command waited for the forge.

`/land-pr update` then reads: rebase, resolve, checks, push, retarget, **carry
over**, and only when the approval did not survive, describe. Today "describe"
is step 4, before the approval step. Retargeting must come before the command,
since the base branch decides the diff.

`advance-work-item/SKILL.md:120-131` also rebases and pushes an item off a
merged base, with no word on the approval. It matters only for an item that has
a pull request and was sent back to a `W` step. The watch would refuse it, so it
is safe, but the text should name the command.

### The invariants and their test

`OW/tests/test_record_invariants.py` builds 172,800 states (half of them at
`L7`) and runs in about 12 seconds. `approvals_of` (`:83-90`) gives `approved`
three forms: absent, `False` and `True`.

- **Its own rule is wrong for the new form.** `approval_is_due` (`:173-179`)
  uses `not record.get("approved")`. `True` would count as an approval there and
  not in the code, so the test fails, as it should. But an object with a short
  ID would count too. The rule must name the valid forms.
- **Without new forms it would stop testing the main case.** With only the three
  old ones, no item at level 3 ever reaches `watch a`.
- **Forms to add:** a commit with a fingerprint, a commit without one, and one
  malformed object. With `False` and `True` that is six: 259,200 states, about
  18 seconds. `lapsed_approval` need not multiply them all: pair it with the
  absent and the valid form, since no other field reads it.

| Invariant (`OW/reference/contributing.md:28-51`) | Needs |
|---|---|
| 1. a running step gets one agent | nothing |
| 2. every open item has something that moves it | states with `lapsed_approval`; the tick's `approval` line covers them |
| 3. no watch starts or goes on while the merge must wait | the new forms; the text adds "or the head is not the approved commit", tested in `test_watch_pr.py`, since no record holds the head |
| 4. a question ends with its cause | the text adds: a new approval removes `lapsed_approval` |
| 5. the report says `moving` only when something moves | the new forms, no change of code |

**Other tests to change:** `test_run_state.py` (the case `approved` near line
437, and one near 584), `test_recovery.py:51-64`, and `test_documents.py`: the
exit table (`:366`), the withdrawals (`:298-311`) and the two statements that
set `open_decision` with `approved` (`:662-681`). In `test_watch_pr.py` the head
is one constant (`:5`, `:27`), so `view` needs a head argument, and no test
there holds an approval at all.

**There are no eval cases** for `orchestrate-work`, `land-pr`,
`advance-work-item` or `report-progress`. Under `.claude/skills/` only
`explore-pr` has them. The document tests, and PP-1103's trial, do that work
here.

All 531 tests of the three suites pass at 51a301ba.

### The texts, and the space for them

Only one file has a limit: `OW/SKILL.md` must stay under 20,000 bytes
(`test_documents.py:27`, `:57`). It has 19,967, so 32 bytes are free. A row for
status 9 needs about 150.

| File | Bytes now | Limit | Change |
|---|---|---|---|
| `OW/SKILL.md` | 19,967 | under 20,000 | on `approval`: the commit in the question; the row for 9; how an approval is recorded |
| `LP/SKILL.md` | 12,906 | none | "Stage: update", "Stage: repair", "The approval" (`:195-215`), the exit list (`:239-244`), the description rule (`:80-87`) |
| `OW/reference/glossary.md` | 21,428 | none | Go-ahead (`:235-240`), Watch (`:337-340`), new: lapse, carry-over, sync commit |
| `OW/reference/involvement-levels.md` | 9,805 | none | `:42-54` |
| `OW/reference/briefs.md` | 13,225 | none | "Preparing a decision": the commit, and the points after a lapse |
| `OW/reference/recovery-and-hand-over.md` | 8,263 | none | `:42-46` older records; `:51-52`; `:61-63` |
| `OW/reference/contributing.md` | 4,042 | none | invariants 3 and 4; the item does not list it |
| `OW/reference/scheduling.md` | 22,682 | none | `:371` unset the lapse with the approval; the item does not list it |
| `advance-work-item/templates/questions.md` | 1,903 | none | a `Commit:` line; the item does not list it |
| `advance-work-item/SKILL.md` | 13,336 | none | `:120-131`; the item does not list it |
| `watch_pr.py` docstring | — | — | the exit list (`:25-27`) |

**Make the space first.** Section 5 of `OW/SKILL.md` is 2.7 KB, of which the
exit-status table is 1.3 KB. Move the table to a new `OW/reference/landing.md`
and leave one sentence. That frees about 1.1 KB, enough for this item, but
PP-1117 and PP-1122 add prose to the same section, so moving all of "On the
watch's exit status" and "How an approval is recorded" there is better. The
tests that read the table through `COORDINATOR` then read the new file. The
glossary's rule of one definition stays: the table exists once.

### Where the three items meet

All three change `Watch.merge_when_allowed` or what surrounds it, section 5 of
`OW/SKILL.md`, the stages of `/land-pr`, the glossary and `briefs.md`.

**1. The last moments before the merge (PP-1125 and PP-1117).** Both items want
to be the last check. They fit in this order:

1. everything that today allows the merge, with 8 and 9 at the poll;
2. PP-1117 takes the turn, and reads the pull request again;
3. PP-1117's staleness check, which reads the forge several times;
4. PP-1125's record and commit, read again;
5. the merge, with the approved commit.

PP-1125's check must be the later of the two: PP-1117's takes seconds, in which
the user can withdraw. PP-1117's check stays valid meanwhile, because the turn
keeps other merges of the run away. Status 9 must give up the turn, which
PP-1117's rule for every ending already covers.

**2. Exit statuses.** PP-1125 names 9. PP-1117 names none, so *stale* becomes
10. The document test reads one digit only (`(\d)$`, `test_documents.py:368`).
It would not see a constant 10: a missing row for it would pass, and a present
row would fail. PP-1125 should widen the pattern.

**3. A re-test moves the head (PP-1117 needs PP-1125).** PP-1117 says that a
re-test does not ask for the approval again, because `update` keeps it. After
PP-1125's guard that is no longer true by itself. Only the carry-over makes it
true. If the guard landed alone, each re-test would cost the user a question. So
the carry-over must be on `main` before or with PP-1117. PP-1117's text also
says that the watch takes no run directory. That is out of date: PP-1109 added
`--run`, and `--subject` is the record key.

**4. The landing sync (PP-1122 changes PP-1125's premise).** PP-1125 says that
every pull request here gets a sync commit after the approval. After PP-1122 it
comes before the approval, in `L5.1` of `prepare`. A sync commit after the
approval then happens only in `update` or `repair`, when the preview reports a
change. The carry-over is needed for exactly that commit, and for each rebase
that merges the sync record. PP-1125's sentence that the coordinator makes the
commit then goes.

**5. The conflict between PP-1122 and PP-1125.** PP-1122 lets `update` make the
landing sync again "in the same way": the sync's commit, then `/describe-pr`,
whose file is a commit too, then one push. PP-1125 ends the approval for a
changed description. So the repeated sync would end an approval that it should
keep. Recommended rule: while an approval stands, `update` pushes the rebase and
the sync's commit, runs the carry-over command, and describes only when the
approval lapsed. `repair` has already unset the approval, so nothing changes
there. When the sync also changed the item's file, the command names that file
and records the lapse.

**6. `merge_state_file.py`.** PP-1122 changes its layout and its rule for the
item's own entry. PP-1125 leaves the file's content out, so it needs nothing
from that. Both rest on the same statement: a conflict that this script merges
does not unset the approval.

**7. New fields of the record.** `lapsed_approval` (PP-1125), the count of
re-tests (PP-1117), `landing_sync`, `correction_due` and the `tracker_state`
fields (PP-1122). Each must join `test_record_invariants.py` without multiplying
all others, or the test becomes slow. PP-1122 also removes `W13` from that test
and from `item_status.py`.

**8. Pull requests that wait for the user's merge.** PP-1117 starts their watch
again when another item lands. If somebody pushed meanwhile, that watch ends
with
9. PP-1117's list says "any other way: do not merge yet". The new request is
   then PP-1125's question after a lapse.

| | Needs from the others | Gives the others |
|---|---|---|
| PP-1125 | nothing | the approved commit, the order before the merge, the carry-over command, space in section 5, a test that sees status 10 |
| PP-1117 | the carry-over (PP-1125), else more questions | the turn, and a rule for a watch that starts again |
| PP-1122 | the carry-over for a repeated landing sync; the plugin release with PP-1115 | a sync before the approval, so fewer commits after it; a cleaner state file |

### The best order

**PP-1125, then PP-1117, then PP-1122**, each on `main` before the next is
built.

- PP-1125 first: it needs nothing, it closes a gap through which unseen code
  can merge, and both others rely on its command.
- PP-1117 second: it extends the same method while it is fresh, and it is not
  blocked.
- PP-1122 last: it is the largest, it also changes `W13` everywhere, and it
  waits for a release with PP-1115. That item's file is not on `main` yet.
- PP-1122 can take PP-1117's place if PP-1115 is released early. Neither of them
  needs the other.
- Do not build them side by side. The plans can be written at the same time, if
  each states the order before the merge as above.

Within PP-1125: first the move of the table to `reference/`, with no change of
meaning; then the forms in `test_record_invariants.py` with the definition in
`item_status.py`; the watch; the commands that record and lapse; the texts of
the guard; then the fingerprint, the carry-over and its texts. **The guard must
not merge alone**: `update` would then end every approval. The item already asks
for one pull request.

## Code References

- `OW/scripts/item_status.py:144-169` - what an approval is, what ends a watch
- `OW/scripts/run_state.py:144-169` - one write, and its line in the events log
- `OW/scripts/run_state.py:203-240` - `continue`, which keeps an approval
- `OW/scripts/run_state.py:380-389` - `approval`, `watch` or `update` in the
  tick
- `LP/scripts/watch_pr.py:173-222` - the head is read, the merge is asked for
- `LP/scripts/watch_pr.py:270-277`, `:336-345` - the record withholds the merge
- `LP/scripts/watch_pr.py:430-451` - the one place that merges
- `LP/SKILL.md:151-215` - `update`, `repair` and the rules of the approval
- `OW/SKILL.md:240-280` - landing, and the exit-status table
- `OW/tests/test_record_invariants.py:83-90`, `:173-189` - the forms, and the
  test's own rule
- `explore-pr/scripts/build.py:3033` - `commit_patch`, the nearest thing to a
  fingerprint here. It leaves out unchanged lines, so it does not fit.

## Architecture Insights

- **Decide in one place, from one read.** The tick, the watch and the report
  share `item_status.py`. The head is not part of the record, so the comparison
  belongs to the watch, and the validity of the approval to `item_status.py`.
- **The forge makes the last check.** Everything before the merge can be out of
  date by a moment. Only the commit sent with the merge cannot.
- **A refusal costs a question, a wrong pass costs a bad merge.** Each unclear
  case of the comparison ends the approval. The one exception is an outage,
  which says nothing about the commit.

## Historical Context

- `meta/plans/2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills.md`
  - D48 (withdraw before a change), D49 (the tick asks), D59 (never from an
  earlier record), D60 (no merge queue), D61 (the watch reads the record), D68
  (test over every record)
- `meta/reviews/prs/367-review-1.md`, `380-review-1.md`, `380-review-3.md` -
  earlier findings about the moment of the merge
- `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
  - why a pull request need not be up to date with `main`

## Related Research

- `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`

External sources, read on 2026-12-30:

- [Merge a pull
  request](https://docs.github.com/en/rest/pulls/pulls?apiVersion=2022-11-28)
- [Compare two
  commits](https://docs.github.com/en/rest/commits/commits?apiVersion=2022-11-28)
- [Repository
  limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits)
- [`gh pr merge`](https://cli.github.com/manual/gh_pr_merge)

## Open Questions

For the plan. None needs the user.

1. **Where does the map of the fingerprint live?** (a) In the record, as the
   item says: simple, but up to about 29 KB in the record and again in the
   events log. (b) A digest in the record and the map in a file of the run
   directory. Recommended: (b). The item's criteria hold with it.
2. **Does the `similarity index` of a rename count?** (a) No, since git
   calculates it. (b) Yes, by the item's exact words. Recommended: (a), with a
   line in the item.
3. **What does a repeated landing sync do to the description?** (a) No new
   description while the approval stands. (b) Describe, and ask again.
   Recommended: (a), and PP-1122's item says so.
4. **How long does the carry-over command wait for the new head?** (a) Not at
   all. (b) A few reads within about a minute. Recommended: (b).
5. **Where does the coordinator read the commit that the question names?** (a) A
   `Commit:` line in the questions file. (b) A field in the record. Recommended:
   (a). It is one place, and the coordinator reads that file anyway.
6. **What moves out of `OW/SKILL.md`?** (a) The table only. (b) The table and
   how an approval is recorded. Recommended: (b), since two more items follow.

Not checked: the wording of GitHub's refusal when the head has moved, and
whether a read straight after a push can show the old head. Both would need a
push or a merge.
