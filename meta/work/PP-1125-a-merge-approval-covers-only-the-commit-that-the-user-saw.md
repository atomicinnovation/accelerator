---
type: "work-item"
id: "PP-1125"
external_id: "PP-1125"
aliases: ["draft-b2rygq"]
title: "A Merge Approval Covers Only the Commit That the User Saw"
date: "2026-12-30T10:25:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1103"]
blocked_by: ["work-item:PP-1109"]
relates_to: ["work-item:PP-1102", "work-item:PP-1093"]
tags: ["skills", "orchestration"]
last_updated: "2026-12-30T10:25:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1125: A Merge Approval Covers Only the Commit That the User Saw

**Kind**: Story
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the user of an orchestration run, I want my approval of an item's pull
request to cover only the commit that I saw, so that a push from outside the run
never merges on an approval that I gave for something else.

The run records the approved commit, and its watch refuses to merge any other.
The approval carries over only when the run itself moves the pull request to a
new commit whose diff is the same, apart from the content of the tracker's sync
record. Every other new commit needs a new approval.

## Context

The skills `orchestrate-work` and `land-pr`, in `.claude/skills/`, take a set of
work items to merged pull requests. Their terms (run, coordinator, record,
watch, tick, approval, landing stage) are defined in
`.claude/skills/orchestrate-work/reference/glossary.md`.

At involvement level 3 and above, or when the user chose pull-request review,
the user must approve each item's pull request before its watch. In this item,
"an approval is required" means that this condition holds, whether or not the
approval is given. When it is given, the run records only
`items/<key>/approved: true`. The watch script `watch_pr.py` reads the record at
each poll and again just before it merges, and merges when the checks pass.

The run withdraws the approval before it changes the item's own code or
documents. It cannot know of a push from outside the run, by a colleague or by
another session. Today such a push merges without a new question to the user, if
its checks pass. The option `--match-head-commit` does not prevent this: the
watch passes it the pull request's present head, not the approved commit.

The user decided on 2026-12-30 to close this gap in an item of its own. They
rejected two other options:

- building it inside PP-1109's pull request;
- keeping the present behaviour with a written limit.

A project with a tracker may add one more commit just before the merge: the
**sync commit**, which only brings the tracker's sync record up to date. In this
repository every pull request gets one. It comes after the approval, so without
a rule for it the user would be asked twice for every pull request, also in the
end-to-end trial of the skills (PP-1103).

## Requirements

The work has two parts. The **guard** is built first and is safe without the
carry-over: the user is then asked again after every new commit. The
**carry-over** removes the questions that are not needed. Both parts belong to
this item and land in one pull request, never the guard alone: every rebase that
the run makes would then cost the user a question.

### The guard

- **One definition of an approval.** `item_status.py` says what counts as an
  approval, for the tick and the watch alike. The first change of all adds the
  forms of `approved` to `test_record_invariants.py`: absent, `true`, and a
  commit with and without a fingerprint.
- **The record names the commit.** `items/<key>/approved` holds the full ID of
  the approved commit, the time of the approval and, for the carry-over, a
  fingerprint of the pull request's diff. The coordinator writes it with a
  script when the user approves. Any other value, such as `true`, is no
  approval.
  - The approval question names the commit it is about, in a `Commit:` line of
    the questions file. The recorded commit is that one, not the head at the
    moment of the answer. The coordinator names it to the script, which records
    it only when the last question in the file is about the same commit.
  - The parts of the fingerprint are in a file in the run's folder. The record
    holds one digest of them. If the file is lost or does not fit the digest,
    the diffs cannot be compared.
  - If the forge does not give the diff, the approval is recorded without a
    fingerprint.
- **The watch merges no other commit.** When an approval is required, a watch
  with `--run` compares the pull request's head with the approved commit at each
  poll, and again just before it merges.
  - If they differ, it merges nothing, prints one line that names both commits,
    and ends with a new exit status, 9: the head is not the approved commit.
    This holds for every other commit, also one with the same diff.
  - It gives the forge the approved commit as the one to match. If the forge
    refuses the merge, the watch reads the head again. It ends with 9 if the
    head has moved, and with 2 (merge refused), as today, if it has not or if
    the head cannot be read.
  - The check also applies without `--merge`, before the watch says that the
    pull request is ready.
  - Status 8 keeps its meaning. When there is no approval, or it is removed
    during the watch, the watch still ends with 8.
- **A lapsed approval is asked for again.** An approval lapses when the watch
  ends with 9, or when the carry-over command refuses it.
  - After status 9 the coordinator runs a script that records the lapse in one
    write. The script takes the head from the watch's last line, so it needs no
    forge. It moves the approval from `approved` to
    `items/<key>/lapsed_approval`, adds that head and the reason ("the head is
    not the approved commit"), and sets the item `ready`. The next tick then
    prints `approval <key>`, never `watch <key>`.
  - `lapsed_approval` stays until a new approval is recorded, which removes it.
    So the question can still be written after an interruption.
  - After an interruption between status 9 and this write, the approval is still
    in the record, and the tick may start the watch once more. That watch also
    ends with 9 and merges nothing.
  - When the run withdraws an approval for a change of its own, or the user
    takes it back, no approval lapses. A script moves it to `lapsed_approval` as
    well, with who withdrew it and why. The next question names it, what changed
    since, and that nobody has reviewed the new part.
  - After a lapse or a withdrawal, only a question that was asked since can lead
    to a new approval.
- **Records of older runs.** `approved: true` is no approval, so the user is
  asked once more for each such pull request. No commit is guessed for it. A
  tick replaces `true` with a text that says so. A watch that an older version
  started knows only `true`, so it then ends too. This follows the present rule
  that a recovery never takes an approval from an earlier record.
- **What the user is told.** The question after a lapse follows the decision
  protocol. Whoever writes it (the landing stage, or the agent that prepares the
  coordinator's question) reads the head again, and the question is about that
  commit. It also gives:
  - that nothing was merged;
  - the commit they saw and approved, when, and why the approval lapsed, all
    from `lapsed_approval`, and the commit that a carry-over moved it to, if
    any;
  - each commit that is new since then, with its author and subject, or that the
    branch was rewritten;
  - the files whose diff differs, or that the diff is the same;
  - a link that compares the two commits;
  - that the run has not reviewed the new commits, unless it has run
    `/review-pr` on this head.

  After a carry-over from A to B, the commits, the files and the link start at
  B, so that they show only what the approval does not cover. What the forge can
  no longer give, because it has dropped that commit, is left out, and the
  question says so. A question for a record with `approved: true` says that the
  earlier approval named no commit.

  Every approval question also says for which commit the run can vouch, when that
  is not the head or is not known, and lists what came after it. Text from a
  commit or a file name is quoted, since whoever pushed wrote it.
- **Descriptions.** A commit that changes the pull request's description file is
  a new commit like any other. Before the run makes one, it withdraws the
  approval, as for the item's own documents. One from outside the run ends the watch with
  9. This replaces the present rule that a new description keeps the approval.

### The carry-over

- **The approval carries over by script only.** After the run itself pushes a
  rebase or a sync commit, whoever pushed it (a landing stage or the
  coordinator) runs one script command that names the pushed commit and the
  commit that the run started from.
  - The command moves the approval to that commit when the commit is the pull
    request's head and the diff is the same as the approved one. The record
    still holds the commit that the user saw, the time of their answer and the
    fingerprint.
  - The forge can show the old head for a moment after a push. The command then
    reads the head again, a few times within a minute. If the forge still shows
    the old one, the command changes nothing and says so.
  - Otherwise it records a lapse with the same fields as after status 9. The
    head is the one that the forge names. The reason is one of these: the run
    did not start from the approved commit, so it may have taken in a commit
    from outside; the commit is not the head; the diff differs, with the files;
    or the diffs cannot be compared. A landing stage then ends with the approval
    question, as `/land-pr` ("The approval") says. The coordinator sets the item
    `ready`, so the tick asks.
  - When there is no approval, it says so and changes nothing. An existing
    `lapsed_approval` stays as it is.
  - When the forge gives no answer about the diff (no connection, a rate limit,
    a server error), it fails and changes nothing, and is run again. An outage
    is no reason to end an approval.
  - It runs after the push. An interruption between the two leaves the approval
    on the old commit, so the watch refuses the new one.
- **What "the same diff" means.** The diff is the one the pull request shows:
  from the merge base with its base branch to its head. The fingerprint has one
  part for each changed file. It covers the path, the mode, the added and
  removed lines and the unchanged lines shown around them. White space counts.
  - Only what a rebase alone changes is left out: line numbers, the heading text
    after them, the object IDs of the files, and the `similarity index` of a
    rename, which git calculates.
  - The active tracker's sync record,
    `.accelerator/state/integrations/<tracker>/last-sync.json`, is left out when
    one or both of the diffs add it or change its content. Its deletion, rename
    or mode change counts. Without a configured tracker, no file is left out.
  - A diff that the forge cannot give in full has no fingerprint: one with a
    binary file, one that the forge refuses or cuts short, or one of a commit
    that the forge does not know. It cannot be compared, so the approval lapses
    even if nothing has changed. The approval of such a diff still holds for its
    own commit.
- **The sync commit.** The command keeps the approval for a commit that changes
  only the sync record. A commit that also changes another file, such as a work
  item that the sync pulled, ends it. The skills have no step for this commit.
  The coordinator makes it, or has it made, when the project's rules ask for it,
  and `/land-pr` says that the command runs after it. A sync commit from outside
  the run needs a new approval.
- **Conflicts during a rebase.** The present rule stands: the run withdraws
  the approval before it resolves a conflict in the item's own code or
  documents, and asks again, even if the diff comes out the same. A conflict in
  a machine-managed state file that `merge_state_file.py` merges does not end
  it. The command then decides, and leaves only the sync record out of the
  comparison.
- **No new description while an approval stands.** After a rebase or a sync
  commit that kept the approval, the run does not describe the pull request
  again. This also holds for a landing sync that is repeated later.

### The texts

These documents say the same as the scripts:

- the glossary: the approval, the lapse and `lapsed_approval`;
- `/land-pr`: the commit in the question, the carry-over command in the update
  stage, the rule for descriptions and sync commits, and exit status 9;
- the coordinator's landing section, whose detail moves to
  `reference/landing.md`: how an approval is recorded, and what follows status
  9;
- `involvement-levels.md`: what the coordinator records on the go-ahead;
- `briefs.md`: what the question after a lapse gives;
- `recovery-and-hand-over.md`: records with `approved: true`, and a watch that
  an earlier version started;
- `contributing.md`: what always holds for the approved commit and for
  `lapsed_approval`;
- `advance-work-item`: the `Commit:` line in the questions template, and the
  carry-over when a step moves an item with a pull request off a merged base;
- the usage text of `watch_pr.py`: exit status 9.

### Out of scope

- An item for which no approval is required. Its watch merges as it does today,
  whoever pushed.
- The pull requests of the journal and of a deferred item's file, whose watches
  run without a record (settled on 2026-12-30, see Open Questions).
- A new pipeline step for the sync commit.
- A change of the pull request's base branch from outside the run.
- Repositories with a merge queue.

## Acceptance Criteria

The scripts are checked by their tests, with a stand-in for the forge. The
documents are checked by reading, or by a document test. PP-1103 checks the
behaviour in a live run. A is the approved commit and B a later head.

The guard:

- [x] Given an approval question that names A, when the user approves after the
  head has moved to B, then `approved` holds A's full ID and the time, also when
  the forge gives no diff; any `lapsed_approval` is gone, and the watch does not
  merge B.
- [x] Given an item that requires an approval, with A approved and all checks
  passed, when the watch polls and the head is A, then it merges with A as the
  commit to match. When the head is any other commit, also one with the same
  diff as A, then it does not call the merge, prints one line that names both
  commits, and exits with 9, with and without `--merge`.
- [x] Given a watch that waits, when the head or the recorded commit changes so
  that the two differ, then the next poll ends it with 9 and no merge. When the
  approval is removed or replaced by `true`, it ends with 8 and no merge. Both
  also hold when the record changes between the poll and the merge.
- [x] Given that the head moves from A to B after the last check, when the forge
  refuses the merge of A, then nothing is merged, and the watch exits with 9 and
  names both commits. When the forge refuses and the head is still A or cannot
  be read, it exits with 2.
- [x] Given a watch that ended with 9, when the lapse is recorded, then
  `approved` is gone, `lapsed_approval` holds A, its time, any fingerprint, B
  and the reason "the head is not the approved commit", the item is `ready`, and
  the next tick prints `approval <key>` and not `watch <key>`. This also holds
  after `run_state.py recover`.
- [x] Given a run that was interrupted after status 9 and before that write,
  when `run_state.py recover` and the tick run, then at most one more watch
  starts, and it exits with 9 without a merge.
- [x] Given a record whose `approved` is `true`, empty, a shortened commit ID,
  or a commit without a time, when the tick, `recover` and the watch read it,
  then none of them fails, the tick prints `approval <key>`, and the watch exits
  with 8 without a merge.
- [x] Given an item for which no approval is required, when its head changes
  during the watch, then the watch goes on with the new head, merges it when its
  checks pass, gives it as the commit to match, and never exits with 9.
- [x] Given `test_record_invariants.py`, when it runs, then it covers `approved`
  as absent, `true`, and a commit with and without a fingerprint. It shows for
  every record that, when an approval is required, the tick prints `watch <key>`
  only for the last two, and that an item with a `lapsed_approval` always has
  something that moves it, by the test's present rule for every open item.

The carry-over:

- [x] Given A approved and B pushed by the run, when the command runs for B and
  the diffs differ only in line numbers, heading text, object IDs or a rename's
  `similarity index`, then `approved` covers B and still names A as the commit
  that the user saw, with the time of their answer. The watch merges B without a
  question.
- [x] Given A approved and B pushed by the run, when only the content of the
  active tracker's sync record differs, then `approved` covers B in the same
  way: when both diffs hold the file, and when only one of them does. Without a
  configured tracker, the command works and leaves no file out.
- [x] Given A approved and B pushed by the run, when the diffs differ in any of
  these, then the command records a lapse that names the file, `approved` is
  gone, and once the item is `ready` the next tick prints `approval <key>`: an
  added or removed line, white space alone, an unchanged line beside a change, a
  mode or path, the description file, another tracker's sync record, or a
  deletion, rename or mode change of the active tracker's sync record.
- [x] Given an approval that was carried over from A to B, when a push from
  outside brings C and the lapse is recorded, then `lapsed_approval` names A as
  the commit that the user saw, its time, B and C.
- [x] Given that A's or B's diff holds a binary file, is refused or cut short,
  or belongs to a commit that the forge does not know, or that `approved` holds
  no fingerprint for any cause, when the command runs, then it records a lapse
  whose reason is that the diffs cannot be compared, even if nothing changed.
  Before that, the watch merges A as for any approval.
- [x] Given A approved, when the command names B and the head is a third commit,
  then it records a lapse with the reason that the commit is not the head. When
  the run started from another commit than A, then it records a lapse with that
  reason, even if the diff is the same. When the head is still A after a few
  reads within a minute, then the command fails, says so, and the record is as
  it was. Given no approval, when the command runs, then `approved` and any
  `lapsed_approval` are as they were.
- [x] Given no connection to the forge, a rate limit or a server error, when the
  command runs, then it fails, and the record is as it was.
- [x] Given a run that was interrupted after it pushed B and before the command,
  when the run goes on, then B is not merged before the command or a new
  approval covers it.

The texts:

- [x] Given `/land-pr`, when it is read, then:
  - the update stage runs the command after its push, and ends with the approval
    question when the command records a lapse;
  - the approval is withdrawn before a conflict in the item's own code or documents
    is resolved, but not before `merge_state_file.py` merges a state file;
  - a description is not written again after a rebase or a sync commit that kept
    the approval;
  - the command runs after the push of a sync commit that the run makes, only
    the sync record may change in that commit, and any other changed file ends
    the approval.
- [x] Given the instructions for the approval question, when they are read, then
  every such question names its commit; a question after a lapse gives each
  point listed under "What the user is told", and says what is left out when the
  forge has dropped the approved commit; a question for `approved: true` says
  that the earlier approval named no commit; and a question after a withdrawal
  names the earlier approval, who withdrew it and what changed since.
- [x] Given the documents listed under "The texts", when they are read, then
  none of them gives `approved: true` as a valid approval, each says what "The
  texts" lists for it, and each list of the watch's exit statuses includes 9.
- [x] Given the change, when `mise run check` and the skills' tests run as
  `orchestrate-work/reference/contributing.md` says, then both pass.

## Open Questions

None is open.

Settled on 2026-12-30 by the coordinator, the first two as this item
recommended, the others as its research recommended:

- **A commit that changes only the description file ends the approval**, like
  any other new commit. The user decided that any other new commit needs a new
  approval, and the description is a text that they rely on. The cost is one
  more question when the run describes an approved pull request again. The
  rejected option was to leave the file out of the comparison, like the sync
  record: the description could then claim something that the user never read.
- **The pull requests of the journal and of a deferred item's file are out of
  scope.** Their approval stands in the journal, and their watches run without
  `--run`. They hold only documents, and the item stays small. The trial
  (PP-1103) shows whether the gap matters. The rejected option was a watch
  option that names the approved commit, for these two callers: a small change
  to the script, but it adds rules to two more procedures.
- **The parts of a fingerprint are in a file, not in the record.** For a large
  pull request they are about 40 KB, which agents would read with the record.
- **The `similarity index` of a rename does not count**, since git calculates
  it.
- **A repeated landing sync writes no new description** while an approval
  stands. The description's commit would end the approval that the carry-over
  has just kept.
- **A head that the forge shows late ends no approval.** The command reads it
  again, and otherwise changes nothing. The watch still merges no other commit.
- **The guard and the carry-over land together.**

## Dependencies

- Blocked by: PP-1109 (the first round of user feedback). It brings the watch's
  option `--run`, status 8, `item_status.py`, `recovery.py` and
  `test_record_invariants.py`, on which this item builds. The block ends when
  pull request #380 merges, even if PP-1109 itself is still open for a later
  part.
- Blocks: PP-1103 (the end-to-end trial), which must wait for this item. PP-1103
  does not name this item yet. The coordinator adds the link as soon as this
  item has its key.
- If the item is split, the new item is blocked by this one and blocks PP-1103.
- Coordinates with: PP-1093 (a merge helper for sync-state files), which is to
  replace `merge_state_file.py`. Either may land first; the later one brings the
  rule about conflicts in `/land-pr` up to date.
- Builds on: PP-1102 (the skills as a first version), which has merged.
- External: GitHub, through `gh`, which the watch uses already. New here is the
  compare endpoint. Whether GitHub keeps a commit that a
  forced push replaced affects only what the question after a lapse can show.
- Relies on: the accelerator's tracker integration, for the path of the sync
  record and for `accelerator config work integration`. If either changes, the
  comparison changes with it.

## Assumptions

- Unchanged lines beside a change count. If the base changed those lines, the
  user would see a different diff, so they are asked again. If this proves too
  strict, the comparison can leave them out later.
- An approval stays valid when only the base branch moves and the head does not.
  The watch already reports a pull request that is behind or in conflict.
- The sync record holds no code and no text that the user reviews, so its
  content may change without a new approval.

## Technical Notes

- PP-1109's plan holds the decisions that this item builds on:
  - D48: withdraw the approval before a change;
  - D49: the tick asks for a missing approval;
  - D59: never take an approval from an earlier record;
  - D61: the watch reads the record before it merges;
  - D68: test the rules over every record.
- Status 9 is separate from 8 for a reason. On 8 the coordinator only sets the
  item `ready`. The tick cannot see the head, so with the approval still in the
  record it would start the same watch again, without end.
- A fingerprint in the record is safer than a second look at the old commit. A
  stacked item's old base branch may be gone, and the forge does not promise to
  keep a commit that no branch holds.
- GitHub gives the diff between a merge base and a commit through its compare
  endpoint, in the diff media type. This needs no local checkout and no
  particular version control system. On 2026-12-30 it still served commits that
  a forced push had replaced in this repository's pull requests. Its answers
  that day, which the tests' stand-in should copy:
  - a binary file: the line `Binary files … differ`, without content;
  - an unknown commit: `Not Found (HTTP 404)`;
  - a very large diff (124 MB, 7,875 files): given in full. No refusal for size
    was seen. GitHub documents limits for the diff on its pages, and this
    answer went past all of them. A diff that does not hold every changed file
    is cut short. The pull request's own counts can be out of date after its
    base has moved, so a difference from them alone does not show that. The list
    of files in the same endpoint's JSON answer does, up to 300 files.
- The tracker comes from `accelerator config work integration`.
- The carry-over command writes only under `items/`, which a landing stage may
  write. It never creates an approval.

## Drafting Notes

- "The commit that the user saw" is read as the commit that the approval
  question names.
- The user's decision is numbered D38 in the coordinator's own list, which is
  not in the repository. It is not D38 in PP-1109's plan, which is about stacked
  items.
- The rule for the sync commit is the coordinator's direction, not the user's
  own words. It holds only because a script makes the check.
- No parent is set, because PP-1109 has none.

## References

- Related: PP-1093, PP-1102, PP-1103, PP-1109
- Plan:
  `meta/plans/2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills.md`
- Code: `.claude/skills/land-pr/scripts/watch_pr.py`,
  `.claude/skills/land-pr/scripts/merge_state_file.py`, and
  `run_state.py`, `item_status.py` and `recovery.py` in
  `.claude/skills/orchestrate-work/scripts/`
- Tests: `.claude/skills/orchestrate-work/tests/test_record_invariants.py`,
  `.claude/skills/land-pr/tests/test_watch_pr.py`
- Documents: `.claude/skills/land-pr/SKILL.md`,
  `.claude/skills/orchestrate-work/SKILL.md`, and `glossary.md`,
  `involvement-levels.md`, `briefs.md`, `recovery-and-hand-over.md` and
  `contributing.md` in `.claude/skills/orchestrate-work/reference/`
