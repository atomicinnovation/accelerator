---
type: "work-item"
id: "PP-1117"
external_id: "PP-1117"
aliases: ["draft-n9nc8h"]
title: "Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files"
date: "2026-12-30T06:47:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1103"]
blocked_by: ["work-item:PP-1109"]
relates_to: ["work-item:PP-1014", "work-item:PP-1035", "work-item:PP-1106", "work-item:PP-1125"]
tags: ["skills", "orchestration"]
last_updated: "2027-01-01T16:50:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1117: Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files

**Kind**: Story
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the owner of an orchestration run, I want a pull request tested again before
it merges when another item of the run has merged since its last CI run and
changed the same files, so that two changes that each pass alone do not break
`main` together.

Today the merge watch (`watch_pr.py`, step `L7` of `land-pr`) merges any pull
request whose required checks passed, however old the base they passed against.
This adds one test just before the merge, the *staleness check*. To make it
safe, the merges of a run also take turns, each item's re-tests are limited, and
a pull request waiting for the user's merge is checked again when another item
lands. Terms such as run, item, watch and merge authority are defined in
`.claude/skills/orchestrate-work/reference/glossary.md`.

## Context

On 2026-12-30 pull request #371 was green and about to merge, and #374 had
merged seconds earlier. #374 made an analysis read each task module once; #371
added a scan to the same file, `tests/unit/tasks/task_source_scan.py`, that
parsed the modules itself. git merged that file without a conflict. Only a
conflict in another file showed that the two changes clashed.

Nothing in the pipeline catches this. `main` does not require a pull request to
be up to date, so the host never reports it as behind, and the watch learns of a
moved base only from a conflict. The user decided earlier against a merge queue
(PP-1014). On 2026-12-30 the user decided on a check just before the merge
instead.

A re-test is a full pull request run. #371's took 42 minutes from start to
finish and used 41 minutes of macOS runner time, summed over three jobs, and
macOS runners are scarce. How often the staleness check fires therefore matters.
For the 45 pull requests merged before 2026-12-30T06:30 (#329 to #376), counting
any pull request that merged between the start of another's last CI run and its
merge, and leaving out `meta/` and `.accelerator/state/`:

| "Related" means | Pull requests re-tested, of 45 | Finds #374 for #371 |
|---|---|---|
| every merge | 6 | yes |
| a file under the same top-level directory | 3 | yes |
| a file in the same directory | 1 | yes |
| the same file | 0 | yes |

Pull request #371 merged later, at 08:52Z that day, so it is not one of the 45.
Both pull requests were items of one run and targeted `main`. A run that lands
several items at once will see more re-tests under every definition.

## Requirements

- **Related files.** Two pull requests are related when at least one path is
  changed by both.
  - A pull request's changed paths are those the host lists for it: added,
    modified and deleted files, and both the old and the new path of a renamed
    one.
  - Paths under a prefix the project names as ignored do not count. The prefixes
    are a new watch option, recorded at `L6` with the others and taken from the
    project's customisation of `land-pr`. Without one, no path is ignored.
  - This repository's customisation ignores `meta/` and `.accelerator/state/`:
    documents and sync records that items often share and that CI barely reads.
- **Which merges count.** A merge counts when all of these hold:
  - it is the pull request of another item of the same run, as the run state
    records it, and it merged into the same base branch;
  - it did not merge more than a minute before the CI run was created that
    supplies the pull request's required checks, or the earliest such run if
    there are several. A re-run of failed jobs keeps the original run's time,
    since it tests the same merged code again. For a required check with no CI
    run behind it, such as an external status, the time is when the host
    recorded that check;
  - the pull request's branch does not already hold the merge;
  - the host's answer, not the run state, says whether and when it merged.
- **What the watch reads.** The coordinator already gives the watch the run
  directory (`--run`) and the item's record key (`--subject`), the key of its
  record in the run state, when it builds the watch command. The watch reads the
  run state at the time of the check, so an item that was raised or landed after
  the watch started is included.
- **When the staleness check runs.** The watch makes it once everything else
  allows the merge, immediately before it merges or, without `--merge`, before
  it reports the pull request ready. When the base requires no CI check there is
  no CI result to protect, so the watch merges without a staleness check and
  without taking a turn (below).
- **What a counted, related merge does.** The watch does not merge. It prints
  one line that names every such pull request, each with its own shared paths,
  and ends with a new outcome, *stale*, distinct from "behind or in conflict
  with its base". The coordinator then dispatches `/land-pr update`, which
  rebases the branch onto the latest base, runs the project's checks and pushes,
  so CI runs again. The watch then starts again. No new `land-pr` stage is
  added.
- **Stale-checked merges happen one at a time within a run.** Apart from the
  exemption above for a base that requires no CI check, a watch takes its turn
  for the staleness check and the merge, and keeps it until the host shows the
  pull request merged or refuses the merge. Until then no other watch that needs
  a turn makes the staleness check or merges. A watch waiting for its turn reads
  the pull request again when the turn comes. A watch gives up its turn when its
  staleness check ends without a merge attempt, so it never holds the turn
  between polls of an unanswered check. It also gives it up whenever it ends,
  for any reason: killed, or at its own time limit. A watch waiting for the turn
  then goes on at once, even if a merge was in flight (see Assumptions). A watch
  still waiting for its turn at its time limit ends as timed out, as today.
- **When the re-test fails,** the pull request is not merged. The watch ends
  with failing checks and `/land-pr repair` follows, as today. The repair brief
  also names the merges that caused the re-test and the shared paths, since a
  clash with them is the likely cause.
- **When the update conflicts,** the `update` stage's rules apply unchanged: it
  resolves what it can with certainty and passes the rest back to the user. This
  pull request does not merge meanwhile; the run's other items carry on.
- **When yet another related item merges meanwhile,** this pull request's
  restarted watch finds it by the same check. To bound this, an item gets at
  most two re-tests from the staleness check. Only those raise the count: the
  update of a stacked item after its base merged, or of a pull request behind or
  in conflict with its base, does not. The count is kept in the item's record,
  so it survives a compaction and a hand-over. When the staleness check would
  cause a third, the coordinator does not dispatch the update. It asks the user,
  by the decision protocol, whether to re-test once more, to merge the pull
  request themselves as it stands, or to pause the item (run item status
  `blocked`, with a wait for the user's release) until the user releases it. A
  release starts the watch again, and the same question follows if the pull
  request is still stale. A re-test the user allows raises the count too, and
  every later one needs the user's answer again.
- **When the staleness check cannot be made,** because the host cannot be
  reached, the watch does not merge. It says so and tries again at its next
  poll, until it times out as today. An unreadable run state ends the watch with
  its own failure status, and nothing is merged. The watch reads
  every page of a pull request's changed paths. When it gets fewer than the
  host's own count of changed files, the list is incomplete: the pull requests
  count as related, and the watch's line and the repair brief say "file list
  incomplete" in place of the shared paths.
- **Without merge authority,** an item can wait a long time for the user to
  merge. When another item of the run lands, the coordinator starts the watch
  again for each item that waits for the user's merge, except one the user chose
  to merge as it stands. What the user hears depends on how that watch ends:
  - ready: no message;
  - merged or closed: no "do not merge yet" message, and the item goes on as
    after any watch;
  - at the re-test limit: the question above, which also says that the earlier
    "ready" no longer holds;
  - any other way: a "do not merge yet" message at once, and a new request to
    merge when the pull request is ready.
- **Documents.** `land-pr` (the watch options, exit statuses and the `update`
  stage's opening list of reasons), section 5 of `orchestrate-work`, the repair
  brief in `briefs.md`, and the glossary describe the staleness check. The
  glossary defines it and "related" for pull requests once, and the others refer
  to it.
- **Order.** The scripts' behaviour is written test-first. All of it ships in
  one pull request, in this order: the staleness check with the turns, the
  re-test limit, then the watches started again for the user's merges.

### Out of scope

- A merge queue, or requiring pull requests to be up to date with `main`.
- Merges from outside the run. A run's own item counts whoever merges it. If the
  user widens the staleness check to other pull requests (see Open Questions),
  that is a separate item.
- Clashes between changes that share no file, such as a helper changed in one
  and a new caller added in another. `main`'s own CI still finds these after the
  merge.
- The journal pull request, which only the journal touches.
- Changing which jobs a pull request run contains.

## Acceptance Criteria

Unless a criterion says otherwise, it is checked by the script tests of
`land-pr` and `orchestrate-work`, with the host's answers faked. A criterion
that says "when it is read" is checked by reading the document in review.

- [x] Given a pull request whose required checks passed, when another item's
  pull request merged into the same base after that CI run was created and
  changed one of the same paths, then the watch does not merge, prints a line
  naming that pull request and the shared path, and ends with the stale outcome.
- [x] Given the changed paths of #371 at commit `a9d6826d9e` and of #374, both
  recorded as items of one run with base `main`, with #371's CI run created at
  2026-12-30T01:08:57Z and #374 merged at 2026-12-30T03:01:36Z, when the watch
  checks #371, then it ends with the stale outcome and names #374 and
  `tests/unit/tasks/task_source_scan.py`.
- [x] Given each of these alone, when the watch checks, then it merges: the
  other pull request merged more than a minute before the CI run was created; it
  shares no path; it shares only paths under an ignored prefix; it is not an
  item of the run; it merged into another base branch.
- [x] Given a merge at exactly the time the CI run was created, or a CI run
  whose failed jobs were re-run after the merge, or a merge between the creation
  of two runs that both supply required checks, when the paths overlap, then the
  merge counts.
- [x] Given a base that requires no CI check, and another watch holding the
  turn, when the watch is ready, and a related item of the run has merged since,
  then it merges without waiting for the turn.
- [x] Given two counted merges that share different paths with the pull request,
  when the watch checks, then its one line names both, each with its own shared
  paths.
- [x] Given each of these, when the watch checks, then the pull requests are
  related: one renamed a file and the other changed its old path; one renamed a
  file to a path the other changed; one deleted a file the other changed; both
  added the same path.
- [x] Given a required check that is an external status with no CI run, when a
  related item merged after the host recorded that status, then the merge
  counts.
- [x] Given two pull requests of more than 100 changed files each, whose only
  shared path is not among the first 100 of either, when the watch checks, then
  they are related and the line names that path.
- [x] Given no ignored prefixes in the watch options, when the only shared path
  is under `meta/`, then the pull requests are related.
- [x] Given an item recorded in the run state, and merged, only after the watch
  started, when the watch checks, then that merge counts, even when the run
  state does not yet show the item as landed.
- [x] Given two watches of one run, both with `--merge`, whose related pull
  requests target the same base, are both ready, and had their CI runs created
  before either merged, when the second becomes ready while the first is between
  its staleness check and its merge, then exactly one merges and the other ends
  with the stale outcome.
- [x] Given a host that accepts a merge but shows the pull request merged only
  at a later read, when a second watch is ready, then it neither checks nor
  merges until the first shows as merged.
- [x] Given a pull request whose watch waits for its turn, when a required check
  has failed by the time the turn comes, then the watch ends with the
  failing-checks outcome; and when a new head's checks are pending, then it does
  not merge, gives up the turn and goes on polling.
- [x] Given a watch whose merge was refused, whose staleness check could not be
  made, which was killed during its turn, or which reached its time limit while
  the host still did not show its merge, then the next attempt of another watch
  to take the turn succeeds, with no expiry period and no clean-up by the
  coordinator; and given a watch still waiting for its turn at its time limit,
  then it ends as timed out without merging.
- [x] Given a watch without `--merge`, when a counted merge is related, then it
  ends with the stale outcome and does not report the pull request ready; and
  when none is, then it reports the pull request ready, merges nothing, and
  leaves the turn free.
- [x] Given the host cannot be reached during the staleness check, then the
  watch does not merge, says why, and tries again at its next poll; given that
  lasts until the watch's time limit, then it ends with the existing timeout
  outcome; an unreadable run state ends the watch with its own failure status,
  and nothing is merged; and given fewer changed paths than the host's own count
  of changed files, then the pull requests count as related and the line says
  the list is incomplete.
- [ ] Given section 5 of `orchestrate-work/SKILL.md` and the landing rules that
  it names, when they are read, then the stale outcome raises the item's re-test
  count in its record and dispatches `/land-pr update`, followed by a new watch,
  and no other update raises the count.
- [ ] Given section 5 and the landing rules that it names, when they are read,
  then at a count of two or more the coordinator dispatches nothing and asks the
  user, by the decision protocol, with the three choices the Requirements give;
  and a re-test the user allows raises the count.
- [ ] Given section 5 and the landing rules that it names, when they are read,
  then an item landing starts the watch again for each item waiting for the
  user's merge; what the user hears for each way that watch ends is as the
  Requirements list; and an item the user chose to merge as it stands is not
  watched again.
- [ ] Given `land-pr/SKILL.md` and the same section, when they are read, then
  `L6` records the ignored prefixes with the other watch options, and the watch
  command passes them, the run directory and the record key.
- [x] Given `run_state.py`, when an item's re-test count is stored and the state
  is read again, then the count is the same, and an item without one counts as
  zero.
- [ ] Given `land-pr/SKILL.md` and the repair brief in `briefs.md`, when they
  are read, then `update` lists the stale outcome among its reasons and its
  conflict rules are unchanged; the repair brief carries the merges and shared
  paths that caused a re-test, or "file list incomplete" when the watch said so;
  and the watch options and exit statuses include the new ones.
- [ ] Given the glossary, when it is read, then it defines the staleness check
  and related pull requests as the Requirements do, and `land-pr` and
  `orchestrate-work` refer to it without defining either again.
- [x] Given this repository's customisation of `land-pr`, when
  `accelerator config context --skill land-pr` runs, then its output names
  `meta/` and `.accelerator/state/` as ignored prefixes.
- [x] Given the change, when `mise run check` runs from the repository root and
  the skills' script tests run as `orchestrate-work/reference/contributing.md`
  says, then both pass.

## Open Questions

- Should pull requests that belong to no item of the run, such as one the user
  raises separately while it is going, count too? Asked of the user on
  2026-12-30. It does not block this item, which counts only the run's own
  items, as the user worded the decision; a yes becomes a separate item.

## Dependencies

- Blocked by: PP-1109 (first round of user feedback). The block has ended: pull
  request #380 brought the parts that this item needs to `main` on 2026-12-30,
  though PP-1109 itself is still open for a later part. This item also relies on
  three things that PP-1109's own criteria do not state. All three are in the
  merged change: `update` can keep the user's approval over a rebase, a stacked
  item whose base merged goes to `update` before its watch, and a deferred item's
  separate pull request is not stored in `items/<key>/pr`. PP-1125 (pull request
  #423, merged on 2027-01-01) has since narrowed the first: an approval covers
  one commit, and a rebase keeps it only when the pull request's diff is still
  the approved one. A related merge often changes lines near the item's own, so
  some re-tests ask the user for the approval again.
- Order, set by the coordinator on 2026-12-30: PP-1125 (done), this item, then
  PP-1122.
- Blocks: PP-1103 (the end-to-end trial), so that the trial runs with this
  check. PP-1103 does not name this item yet. Whoever syncs PP-1103 next adds it
  to its `blocked_by`, its Summary and its preconditions, before the trial is
  planned, and corrects its statement that `main` is unprotected. That edit is
  not part of this item.
- Coordinates with: PP-1035 (stop re-running every suite on `main`), a draft.
  This item leaves clashes that share no file to `main`'s own CI, so `main` must
  still test any combination no pull request run has tested. PP-1035 records
  that constraint when it is refined.
- External: the host must report a pull request's changed paths, its merge time
  and the creation time of its CI runs. GitHub does. The base branch must
  require at least one CI check, or the staleness check never applies. `main`
  requires the check `CI passed` (its ruleset, read on 2026-12-30). Each re-test
  also takes about 41 minutes of the scarce macOS runner time.

## Assumptions

- CI tests a pull request merged into its base as the base stood when the run
  was created, as GitHub's `pull_request` runs do by default. This repository's
  workflow relies on that default. It is why a merge before that time needs no
  re-test, even when the branch does not contain it.
- The coordinator runs one session at a time on one machine, so the watches of a
  run can take turns through the run directory.
- The host answers a merge request only once the merge is done, as GitHub does,
  and its reads normally show it within moments. Waiting until they do is a
  safeguard. If a watch is killed or times out before then, the next one could
  miss that merge. That gap is accepted.

## Technical Notes

- How it fits the watch: `Watch.merge_when_allowed` in
  `.claude/skills/land-pr/scripts/watch_pr.py` is the one place that merges or
  reports ready, so the staleness check belongs there. `gh pr merge
  --match-head-commit` already protects against a changed head, but not against
  a changed base.
- How it fits PP-1109: its records are keyed by a record key, and
  `items/<key>/pr` holds the item's own pull request. A deferred item's separate
  pull request is `deferral_pr`, which the staleness check need not read. It
  also sends a stacked item whose base has merged to `/land-pr update`
  before its watch, so that case is updated once, and it is not counted as a
  re-test.
- How it fits PP-1125: `update` runs `approval.py carry-over` after its push. It
  keeps the approval when the diff is unchanged, and otherwise the approval
  lapses and the user is asked again. The watch ends with status 9 when the head
  is not the approved commit, so the staleness check takes status 10. The watch
  holds the record's lock from its last reading until the host has answered. The
  coordinator's landing rules, section 5 of `orchestrate-work` included, now
  have their detail in `orchestrate-work/reference/landing.md`.
- #371 and #374 share two paths, `tests/unit/tasks/task_source_scan.py` and
  `tests/unit/tasks/test_task_source_scan.py`. The watch's line names both.
- The watch has the run directory and the record key since PP-1109 (`--run` and
  `--subject`). With them it ends, with status 8, once the item's record no
  longer allows the merge, for example when the item is not `running`. So a
  watch that is started again for an item that waits for the user's merge needs
  the item set `running` first.
- `gh pr view --json files` may return only the first 100 files; the paged REST
  endpoint also gives a renamed file's previous path.
- A lock the operating system releases when its holder dies meets the rule that
  a watch gives up its turn whenever it ends.

## Drafting Notes

- "Related files" is "the same file". It finds the clash that prompted this item
  and would have cost nothing in the last 45 merges. "Same directory" is a poor
  measure here: `tests/unit/tasks` holds the tests of most build work, so
  parallel build items would nearly always re-test each other. "Every merge" is
  a merge queue's cost without its batching. The definition can widen later if
  the trial shows clashes it misses.
- The staleness check runs only when the pull request could merge, not at every
  poll. Several merges during one CI run then cause one re-test, not several.
- Re-tests end even without the limit: each needs another item to merge, and an
  item merges once. The limit of two keeps the extra cost of one unlucky item to
  about 80 minutes of macOS time before the user is asked.
- The limit does not lead to an automatic merge, because that would give up the
  protection exactly where clashes are most likely.
- "Another item of the run" is the user's wording.
- The watch starts again for pull requests that wait for the user's merge
  because, in a run without merge authority, that wait is where a pull request
  goes stale. Without it the staleness check would protect only runs that merge
  by themselves.

## References

- Evidence: pull requests #371 (PP-1104) and #374 (PP-1106)
- Decision: the user's answer to question 5 on PP-1109, 2026-12-30
- Related: PP-1014, PP-1035, PP-1103, PP-1104, PP-1106, PP-1109, PP-1125
- Skills: `.claude/skills/land-pr/`, `.claude/skills/orchestrate-work/`
