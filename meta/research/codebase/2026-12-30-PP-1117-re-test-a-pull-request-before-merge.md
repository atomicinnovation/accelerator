---
type: "codebase-research"
id: "2026-12-30-PP-1117-re-test-a-pull-request-before-merge"
title: "Re-testing a pull request before its merge when another item of the run has merged"
date: "2026-12-30T14:45:02+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1117"
parent: "work-item:PP-1117"
relates_to: ["codebase-research:2026-12-30-PP-1109-orchestration-skills-user-feedback"]
topic: "Re-testing a pull request before its merge when another item of the run has merged"
tags: ["research", "codebase", "skills", "orchestration", "land-pr", "ci", "github"]
revision: "51a301ba21ea71e911c7c4b5f09e3559b9ef3f31"
repository: "accelerator"
last_updated: "2027-01-01T16:50:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
 # Re-testing a pull request before its merge when another item of the run has
merged

**Date**: 2026-12-30T14:45:02+00:00
**Author**: Toby Clemson
**Git Commit**: 51a301ba21ea71e911c7c4b5f09e3559b9ef3f31 (`main`), on which the
item's own commits sit
**Branch**: none yet; workspace `retest-before-merge`
**Repository**: accelerator

Paths under `orchestrate-work/`, `land-pr/`, `advance-work-item/` and
`report-progress/` are in `.claude/skills/`. A permalink is
`https://github.com/atomicinnovation/accelerator/blob/51a301ba21ea71e911c7c4b5f09e3559b9ef3f31/<path>#L<line>`.

## Update of 2027-01-01, after PP-1125 merged

The findings below describe `main` at `51a301ba`. Checked again at `002ccfc3`:

- **Room.** `orchestrate-work/SKILL.md` has 18,900 bytes, so 1,099 are free, not
  32. The exit-status table and the approval rules are in
  `orchestrate-work/reference/landing.md`. Open question 7 is settled.
- **Exit statuses.** 9 is taken, and the document tests now read two digits. The
  trap described below is gone.
- **The watch** judges a pull request in `judge` and merges in
  `merge_when_allowed`. It holds a lock on the run directory from its last
  reading of the record until GitHub has answered the merge. The run's lock is
  no directory any more: it is an `flock` that the system releases. So the turn
  needs a lock file of its own beside it.
- **The approval** is a commit. `update` moves it with `approval.py carry-over`
  when the diff is unchanged.
- **The evidence.** #371 at `a9d6826d9e` and #374 share two files, not one:
  `task_source_scan.py` and its test, `test_task_source_scan.py`.
- **The coordinator accepted** the recommendations of open questions 1 to 6.

The line numbers below are those of the older commit.

## Research question

PP-1117 lets the watch of a pull request refuse to merge when another item of
the run has merged since its checks ran and changed the same files. How can the
run know that, when is a re-test needed, and what does it cost? Should the
skills also offer the way eleven pull requests were merged through one on
2026-12-30? Which texts change, and how much room do they have? Where does the
item meet PP-1125 (an approval covers one commit) and PP-1122 (sync just before
the merge), and in which order should the three be built?

## Summary

- **Nothing in the run knows today that `main` moved**, unless GitHub reports a
  conflict. `main` does not require up-to-date branches and has no merge queue.
- **GitHub does not say through its API which base a run tested.** The run's
  creation time, compared with the merge time of the other pull request, is the
  workable signal. It has two small gaps that the item does not cover (below).
- **The item's rule is sound and cheap**: re-test only for a merge of the same
  run, after the CI run was created, that shares a path. On 30 December it would
  have asked for a re-test of 6 of the 10 later pull requests in the stack.
- **In this repository it will seldom fire until PP-1118 lands.** Every item's
  pull request changes `last-sync.json`, a file of one line. So each merge puts
  every other such pull request in conflict, and `update` re-tests it already.
- **The eleven-in-one merge is worth offering, as an item of its own.** It
  replaced at least ten more CI runs by one. It is a change of scheduling, not
  of the watch: today's rules forbid it at three places.
- **The coordinator's SKILL.md has 32 bytes left** under its tested limit. All
  three items add to its section 5. Whichever is built first must move that
  section's detail to a reference file.
- **Best order: PP-1125, PP-1117, PP-1122.** Build them one after another.

## Detailed findings

### How the run knows that main moved

The watch asks GitHub for one view of the pull request at each poll
(`land-pr/scripts/watch_pr.py:80-83`): state, merge state, review decision,
head, base name and checks. None of these says that the base moved.

- `BEHIND` is handled (`watch_pr.py:403-405`), but GitHub reports it only when
  the base requires up-to-date branches. The ruleset of `main` has
  `strict_required_status_checks_policy: false`, so it never appears here.
- `DIRTY` is handled (`watch_pr.py:406-408`). It shows only a textual conflict.
- `merge_when_allowed` (`watch_pr.py:430-451`) is the one place that merges or
  reports ready. `--match-head-commit` protects the head, not the base.

What GitHub offers, checked on 2026-12-30 with read-only calls:

| Source | What it says | Use |
|---|---|---|
| The run's `created_at` | Stays the same when jobs are re-run; `run_started_at` changes (run 52755491610: created 13:02:24, third attempt started 13:51:09). A re-run uses the same merge commit. | **Yes**, with the other's `mergedAt`. |
| The checkout line in a job's log | `Merge 7d033d77… into 819e8f6a…`: the exact base. | Exact, but it reads a log and depends on the checkout action. |
| The first parent of the test merge commit (`merge_commit_sha` of an open pull request) | The base at the last time GitHub made that commit. For #375 it did not move in five hours, though `main` moved twice. | Not safe: GitHub does not promise when it makes a new one. A new one without a new run would hide a stale result. |
| `pull_requests[].base.sha` of the run | Wrong: run 52771506971 (#391) named `819e8f6a`, though its test merge has `51a301ba` as parent. | **No.** |

The checks of a `pull_request` run test a merge of the head into the base, not
the head alone ([GitHub: events that trigger workflows][events]). For #390 the
tested merge `e9da19b4`, the head and the final merge commit all have the tree
`72ddb3ce…`. So what CI tested is exactly what `main` got.

**Gap 1: a few seconds before the run.** GitHub makes the test merge about two
or three seconds before it creates the run: 14:36:08 and 14:36:11 for #391,
09:02:24 and 09:02:26 for #375, 13:02:22 and 13:02:24 for #390. A merge between
the two is not in the test, yet it is earlier than the run. The item counts only
merges "at or after" the creation. A margin of a minute closes this. Its price
is a rare re-test that was not needed.

**Gap 2: an item that was stacked.** `update` rebases onto the latest `main`,
runs the project's checks, pushes, and only then points the pull request at
`main` (`land-pr/SKILL.md:156-168`). The workflow runs on `opened`, `reopened`
and `synchronize` (`.github/workflows/main.yml:7-11`), not on a change of base.
So the run may test the head merged into the *old* base. Then it covers `main`
only as it was at the rebase, and the project's checks run between the rebase
and the push. A merge in that time is before the run's creation and is missed.
If the host deletes the merged branch and moves the pull request to `main`
first, the gap does not arise. This repository has `delete_branch_on_merge` on,
but the order is not guaranteed.

### Up-to-date branches and the merge queue

- **Required up-to-date branches.** One setting (`strict`). The watch copes with
  it already, through status 3. Every merge then sends every other open pull
  request back for a full run. This is the "every merge" row of the item's
  table: 6 re-tests in 45 merges, and more in a run that lands many at once. It
  also applies to people outside the run.
- **Merge queue.** GitHub tests each group merged with what is ahead of it, and
  drops the one that fails ([GitHub: managing a merge queue][queue]). The
  workflow would need the `merge_group` trigger. Its group size does not combine
  builds ("Merge limits do not combine `merge_group` builds"), so each queued
  pull request still costs a run on top of its own. It gives correctness, not
  fewer runs. The user decided against it (PP-1014,
  `meta/work/PP-1014-*.md:233-235`), and `mergeQueue` for `main` is `null`.

The item excludes both. Nothing found here speaks for changing that.

### When a re-test is needed, and when not

Needed: the pull request of another item of the run merged into the same base,
at or after the creation of the run that supplies the required checks, and at
least one path that counts is changed by both.

Not needed:

- the merge was in the tested base (it came before the test merge);
- no shared path, or only ignored ones (`meta/`, `.accelerator/state/`);
- the base requires no check, so no result is at stake;
- the pull request is behind or in conflict: `update` runs anyway, and with it a
  new CI run;
- the head already contains the other merge. This is the top of a stack: its own
  run tested both together.

What stays open by choice: two changes that share no file can still clash. Only
the run on `main` finds that, after the merge. The project accepts the same risk
for lock drift (`tasks/README.md:504-507`).

**Evidence from the eleven.** Counting each pull request's own changes outside
`meta/` and `.accelerator/state/`, these later ones share a file with an earlier
one: #384, #380, #385, #383, #387 and #390 (6 of 10). The shared files are
`tasks/README.md` (in four of the eleven), `mise.toml`,
`tests/unit/tasks/test_workflows.py`, and three texts of the skills. The one
shared test module is the kind of clash the item was written for.
`tasks/README.md` is the kind that costs a run for little.

**The sync record hides the check for now.** All eleven changed
`.accelerator/state/integrations/linear/last-sync.json`. It is a single line, so
any two such pull requests conflict after the first merge. The watch reports 3,
and `update` brings a new run, before the staleness check is ever reached. The
check starts to matter when PP-1118 gives each item a record of its own, for
items without a tracker, and in projects without this file.

### What a re-test costs

Three macOS jobs per pull request run, about a dozen on Linux, and
`cancel-in-progress` for a new push to the same pull request
(`.github/workflows/main.yml:15-17`).

- **macOS time of a run whose three jobs all got a runner and succeeded**: 35 to
  56 minutes, mostly 37 to 41.
- **From start to finish**: #371's last run took 37 minutes, #383's 71.
- **When runners are scarce**: for the pull request runs created from 04:00 to
  14:36 on 30 December, 44 macOS jobs ended without a runner after waiting 15 to
  48 minutes. Counted by job creation from 08:30 to 12:30 it is 31 lost, 26 that
  ran, and the rest cancelled by a newer push. The coordinator's own count was
  34 of 62 in four hours. The window differs, the picture is the same: more jobs
  were lost than ran.
- GitHub's message was "The job was not acquired by Runner of type hosted even
  after multiple attempts".

A lost job shows as `cancelled`. The watch reruns a cancelled *required* check
by itself (`watch_pr.py:76`, `:389-390`). Here the only required check is `CI
passed`, which then reports `failure`. So a lost runner ends the watch with 1
and dispatches `repair`, unless a transient pattern matches. Each re-test this
item adds is exposed to that. It is not part of this item (see "What belongs
elsewhere").

The limit of two re-tests therefore means about 80 minutes of macOS time per
item, and on a bad day several hours of waiting.

### The merge through one pull request (#390)

What happened, from GitHub and the pull requests' descriptions:

- The stack, lowest first: #381, #382, #384, #388, #386, #380, #385, #389, #383,
  #387, #390. The local history confirms that each head contains the one before
  it. All targeted `main` the whole time.
- At 13:02 the upper eight were pushed again as one stack. Eight CI runs started
  in the same two seconds. Those of the lower seven were cancelled about three
  minutes later, and #384's too.
- The run of #390 needed three attempts, because macOS jobs got no runner in the
  first two. It passed at 14:29. #390 merged at 14:31:31 with a merge commit.
- GitHub marked the other ten as merged two seconds later, at 14:31:33, with the
  same merge commit and no actor. This is GitHub's "indirect merge".
- `main` got one CI run in place of eleven.

What it saved: merged one by one, each merge would have put all the others in
conflict through the sync record. That is at least ten more full runs, strictly
one after another: some seven hours with free runners. The stack took 89 minutes
from the push to the merge, bad runners included.

**Should the skills offer it? Yes, but not by default, and as an item of its
own.** Offer it when several reviewed items wait to land together, and either
runners are scarce or the items share files. The user agrees to it, because it
changes what a merge of one pull request means.

What it needs:

1. **Each head contains the one before**, and the lowest contains the latest
   `main`. This is checked just before the merge, not only when the stack is
   built. A push to a lower branch in between breaks it: that pull request then
   stays open, and its new commit is left out.
2. **Every pull request targets `main`.** GitHub marks one as merged only when
   its head can be reached from its *own* base branch. The skills' stacked item
   targets the branch below, so it would have to be pointed at `main` first.
3. **A merge commit.** A squash or a rebase makes new commits, and the lower
   pull requests would stay open.
4. **One watch, on the top, that reads the record of every item in the stack.**
   Today a watch reads one (`watch_pr.py:270-277`). A hold, an open decision or
   a missing approval of any lower item must stop the merge.
5. **Every approval, at the head in the stack.** Each head changes when the
   stack is built.
6. **The runs of the lower ones cancelled**, or they take the runners that the
   top needs. Cancelling a run is an action on the host that the skills do not
   take today. It belongs in the set-up interview or under the hard limits.
7. **One entry per item in the sync record.** Each branch keeps the entries from
   below and adds only its own, as #388's description says.
8. **Records after the merge**: for each item, ask GitHub whether it shows as
   merged, then set it `landed`. The answer comes seconds late.

Its risks:

- **The host's rules are not applied to the lower ones.** GitHub: pull requests
  merged indirectly are marked as merged "even if branch protection rules on
  that pull request were not satisfied" ([GitHub: about pull request
  merges][indirect]). A requested change on a lower one would not stop the
  merge. The skills would have to check it.
- **One failure holds all.** Lost runners in one run held up eleven items for an
  hour and a half. A real failure does not say which item caused it.
- **A larger step for `main`**: one run and one prerelease for eleven changes,
  so a fault there is harder to place, and a revert of the merge takes all of
  them.
- **The pull request pages mislead.** Because they target `main`, #390 shows 213
  files and 348 commits. Review happens before stacking, or against the head
  below.
- **What was reviewed is not the head that merges.** Building the stack rewrites
  each branch.

Today's rules forbid it, which is why it is not a small addition:

- a stacked item's watch waits until its base has merged
  (`orchestrate-work/scripts/item_status.py:124-125`, and
  `test_record_invariants.py:321`, "no step after preparation starts before its
  base allows it");
- a merged base sends the item to `update` first
  (`orchestrate-work/scripts/run_state.py:385-386`);
- only one item belongs to a watch.

### What belongs in PP-1117 and what does not

In PP-1117, as written: the staleness check, turns, the limit of two re-tests,
the watches started again for the user's merges, and the texts.

Another item each, not added here:

- **Landing several items through the top of one stack** (above). It touches
  PP-1117 at one point only: at the re-test limit it could become a fourth
  answer. That is a later change.
- **A lost runner behind one summary check.** The watch cannot tell a lost
  runner from a failure when only `CI passed` is required. A pattern in the
  project's `transient_log` may be enough, but the failed log of `CI passed`
  holds only the results of the other jobs, so this needs its own look.
- **Counting merges from outside the run**: the item already says so, and the
  question is with the user.

### Points where the item meets rules that main now has

`main` did not make the item's design wrong. These need an answer in the plan:

- **Started again for the user's merge.** After "ready" the item is `blocked`,
  with a wait (`orchestrate-work/SKILL.md:270`). A watch with `--run` ends with
  8 at once unless the item is `running` (`item_status.py:159-160`). So the
  coordinator sets it `running` first. That takes a place in the parallelism
  budget (`run_state.py:260-274`). On "ready" the item goes back to `blocked`
  under the *same* wait, without a second question; the row for "ready" says the
  opposite today.
- **The question at the limit** is the coordinator's own, so it is an
  `open_decision`, set before asking. While it stands no watch starts, which is
  what the item wants.
- **"Pause the item"** uses `paused`. Today that word means a checkpoint that
  waits for the user (`glossary.md:129`). `recover` would ask about it after
  each restart (`recovery.py:37-38`).
- **"Merge it as it stands"** needs a mark in the record, so that no later
  landing starts the watch again. None exists.
- **An unreadable run state.** The item says: say so and try again. `main` ends
  the watch with 7, and a test holds that
  (`land-pr/tests/test_watch_pr.py:694-700`). The record is read earlier in each
  poll than the staleness check would be, so 7 would come first.
- **The turn.** The run's own lock is a directory that a killed process leaves
  behind (`run_state.py:486-500`). It cannot serve. `fcntl.flock` on a file in
  the run directory is released by the system. It must be tried without
  blocking, once per poll, because the time limit is tested only between polls
  (`watch_pr.py:297-306`).
- **The repair brief** carries only the last line of the new watch
  (`briefs.md:114`). The stale line is in the events log, or must be kept with
  the count.

### The generated-state test

`orchestrate-work/tests/test_record_invariants.py` builds every combination of
status, step, hold, question, wait, approval and base. `contributing.md:27-42`
says that a new field goes there first. The re-test count does not decide what
may be watched if the coordinator asks through `open_decision`: then the count
needs only a store-and-read test, and no new dimension. If the script itself
refuses a third re-test, the count becomes a dimension, and `merge_must_wait`
(`:182-189`) changes. The first way is smaller. The paused and "as it stands"
states do add cases.

### Texts to change, and their room

Only one file has a tested size limit: `orchestrate-work/SKILL.md`, below
20,000 bytes (`tests/test_documents.py:27`, `:57-62`). The others have none.

| File | Bytes now | Room | What changes for PP-1117 |
|---|---|---|---|
| `orchestrate-work/SKILL.md` | 19,967 | **32** | Section 5: the new status, the count, the watches started again |
| `land-pr/SKILL.md` | 12,906 | no limit | Watch options, exit statuses (`:239-244`), reasons for `update` (`:151-154`) |
| `orchestrate-work/reference/glossary.md` | 21,428 | no limit | Staleness check, related pull requests; the entry "Watch" |
| `orchestrate-work/reference/briefs.md` | 13,225 | no limit | Landing brief: the merges and shared paths of a re-test |
| `orchestrate-work/reference/recovery-and-hand-over.md` | 8,263 | no limit | What a recovered item with a count or a pause does |
| `orchestrate-work/reference/scheduling.md` | 22,682 | no limit | Only if stacking is mentioned |
| `orchestrate-work/reference/contributing.md` | 4,042 | no limit | Rule 3, if a new state stops a watch |
| `land-pr/scripts/watch_pr.py` | 17,220 | no limit | Usage text, the status, the options |
| `.accelerator/skills/land-pr/context.md` | none yet | – | New: the ignored prefixes |

One table row for a new status takes about 80 bytes. So **something must leave
`SKILL.md` first**. The budget test's own message says where: `reference/`.
Moving the exit-status table and the watch command to a new
`reference/landing.md` frees room for all three items. Four tests read these
passages from `SKILL.md` (`test_documents.py:352-376`) and move with them.

A trap in the same tests: the check that the coordinator knows every exit status
reads only one digit (`test_documents.py:366-376`, `(\d)$`). A documented status
10 would fail the test, and one left out of the table would pass unseen. PP-1125
claims 9 by number. PP-1117 should take 10 whatever the order, and widen that
pattern.

There are no eval cases for these five skills. The only `evals.json` under
`.claude/` is `explore-pr`'s. Their tests run by hand; no CI lane covers them
(`contributing.md`, last point).

### Where PP-1117, PP-1125 and PP-1122 meet

Both siblings were read in their workspaces, `approval-commit` and
`sync-before-merge`.

| Place | PP-1125 | PP-1117 | PP-1122 |
|---|---|---|---|
| `merge_when_allowed` and the poll | Compares head and approved commit; status 9 | Turn, staleness check; status 10 | – |
| `--match-head-commit` | Gets the approved commit | Unchanged | – |
| `item_status.py` | What an approval is | – | `W13` leaves |
| `run_state.py tick` | `lapsed_approval` | The count, perhaps | Two lines for open obligations; no `W13` |
| `test_record_invariants.py` | Forms of `approved` | "As it stands", paused | No `W13`; new fields |
| `/land-pr update` | Carry-over command after the push | New reason: stale | Sync preview before the push |
| Section 5 of `SKILL.md` | Status 9 | Status 10, new watches | `W14` in place of `W13`, the correction |
| `merge_state_file.py` | Refers to it | Refers to it | Changes it |

**The order inside the watch.** Merged or closed; the record (8); the head (9);
checks, conflicts and reviews; then the turn; then a fresh read of all of these;
then staleness (10); then the merge with the approved commit. 9 comes before 10:
to re-test a commit nobody approved would waste a run.

**The order inside `update`.** Rebase; merge the sync record; preview the sync,
and sync again if needed; run the checks; push; retarget if it was stacked; run
the carry-over command; ask for approval if it lapsed.

What each needs from the others:

- **PP-1117 from PP-1125.** The item says that a re-test keeps the user's
  approval. That is true on `main` today. Under PP-1125 it holds only when the
  diff is the same, unchanged lines beside a change included. A stale pull
  request shares a file with the merge, so its context lines are the likeliest
  to change. Some re-tests will then ask the user again. With PP-1125 in place
  first, PP-1117 can say this correctly at once.
- **PP-1125 from PP-1117.** The place of the head check around the turn. A watch
  that waits for its turn must compare the head again when the turn comes.
- **PP-1117 from PP-1122.** Nothing to build. The ignored prefix
  `.accelerator/state/` and "a re-test makes no new landing sync" fit already.
- **PP-1122 from PP-1117.** Only that the staleness check stays the last act
  before the merge.
- **PP-1125 and PP-1122 disagree on one fact.** PP-1125 says that the sync
  commit comes after the approval. PP-1122 makes the landing sync before it.
  After PP-1122 the usual sync commit needs no carry-over. The carry-over is
  still needed for each rebase over another item's sync entry, which is the
  frequent case until PP-1118.
- **A landing sync made again inside `update`** is followed by `/describe-pr`,
  which commits a description. Under PP-1125 that ends the approval. PP-1122
  should say so.

**Recommended order: PP-1125, then PP-1117, then PP-1122.**

1. **PP-1125 first.** It closes the only gap of the three where something the
   user has not seen can merge without a word. It defines the approval that the
   other two rely on. It starts with the move of section 5 to
   `reference/landing.md`, as a change of its own that alters no rule.
2. **PP-1117 next.** It works at the same lines of the watch, and builds on the
   settled order there.
3. **PP-1122 last.** It waits for a plugin release with PP-1115 anyway, touches
   the watch least, and changes the most texts.

If a PP-1115 release comes early, PP-1122 can go before PP-1117: they are
independent in code. The three should not be written at the same time in
separate branches. They share section 5, the glossary, `update` and the
invariants, and git will not notice when two rules contradict each other. That
is the clash PP-1117 exists for. All three come before the trial (PP-1103).

## Code references

- `land-pr/scripts/watch_pr.py:270-277` - what the item's record allows
- `land-pr/scripts/watch_pr.py:297-334` - the loop and one poll
- `land-pr/scripts/watch_pr.py:430-451` - the one place that merges
- `orchestrate-work/scripts/item_status.py:107-125` - when a step is released,
  and the rule for a stacked item
- `orchestrate-work/scripts/item_status.py:156-169` - what ends a watch
- `orchestrate-work/scripts/run_state.py:380-396` - watch, approval or update
- `orchestrate-work/scripts/recovery.py:46-63` - what a restart puts right
- `orchestrate-work/SKILL.md:240-276` - section 5, landing
- `land-pr/SKILL.md:151-170` - the `update` stage

## Architecture insights

- The record says whether a merge is allowed; the watch only reads it. A new
  reason not to merge belongs in the record when the *run* decides it, and in
  the watch when only the *host* knows it. Staleness is of the second kind. The
  re-test limit is of the first.
- Every state must have something that moves it on. A pause or "as it stands"
  without such a thing would be a new way to get stuck.
- `update` is becoming the busiest text: three items add a step to it. A
  numbered order in one place matters more than each rule.

## Historical context

- `meta/work/PP-1014-*.md:233-235` - no merge queue, no up-to-date rule
- `meta/plans/2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills.md`
  - the decisions behind `--run`, status 8 and the invariants; also the size
    limit of `SKILL.md`
- `meta/prs/388-description.md`, `meta/prs/390-description.md` - the stack

## Related research

- `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`

## Open questions

For the plan, each with a recommendation:

1. **A margin before the run's creation?** (a) None, as the item says. (b) One
   minute. (c) Read the exact base from the job's log. Recommended: (b). It
   closes gap 1 with one constant. The item's criteria need a small change for
   it.
2. **The formerly stacked item (gap 2)?** (a) Accept it. (b) `update` keeps the
   order and fetches once more before the push, rebasing again if `main` moved.
   (c) Record in `update` the base commit it rebased onto. Recommended: (b),
   which makes the gap seconds long and needs no new field.
3. **An unreadable run state?** (a) End with 7, as `main` does. (b) Try again,
   as the item says, and change the test. Recommended: (a). The coordinator
   starts the watch again once, and a broken state file is not cured by waiting.
   The item's text then needs a correction.
4. **How is a paused item held?** (a) `paused`. (b) `blocked` with a wait whose
   unblocker is the user. Recommended: (b). It fits the glossary, and `continue`
   ends it.
5. **Where does "merge as it stands" live?** (a) A field of the item. (b) The
   text of the wait for the merge. Recommended: (a). A script can read it.
6. **Does a watch that is started again take a place in the budget?**
   Recommended: yes, as every watch does today. Say so in the text.
7. **Who moves section 5?** Recommended: the first of the three to be built.

For the coordinator and the user:

8. **Raise an item for landing several items through one pull request?**
   Recommended: yes, after the trial, at medium priority.
9. **Raise an item for a lost runner behind `CI passed`?** Recommended: yes. It
   cost this run more time than stale checks did.

[events]: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
[queue]: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue
[indirect]: https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/about-pull-request-merges
