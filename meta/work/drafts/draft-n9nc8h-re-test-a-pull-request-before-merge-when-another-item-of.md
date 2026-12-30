---
type: "work-item"
id: "draft-n9nc8h"
title: "Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files"
date: "2026-12-30T06:47:42+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1103"]
blocked_by: ["work-item:PP-1109"]
relates_to: ["work-item:PP-1014", "work-item:PP-1106"]
tags: ["skills", "orchestration"]
last_updated: "2026-12-30T06:47:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-n9nc8h: Re-Test a Pull Request Before Merge When Another Item of the Run Changed the Same Files

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the owner of an orchestration run, I want a pull request tested again before
it merges when another item of the run has merged since its last CI run and
changed the same files, so that two changes that each pass alone do not break
`main` together.

Today the merge watch (`watch_pr.py`, step `L7` of `land-pr`) merges any pull
request whose required checks passed, however old the base they passed against.
This adds one check just before the merge. Terms such as run, item, watch,
settled and merge authority are defined in
`.claude/skills/orchestrate-work/reference/glossary.md`.

## Context

On 2026-12-30 pull request #371 was green. #374 had merged seconds before it was
due to merge. #374 made an analysis read each task module once; #371 added a
scan to the same file, `tests/unit/tasks/task_source_scan.py`, that parsed the
modules itself. git merged that file without a conflict. Only a conflict in
another file showed that the two changes clashed.

Nothing in the pipeline catches this. `main` does not require a pull request to
be up to date, so the host never reports it as behind, and the watch learns of a
moved base only from a conflict. The user decided earlier against a merge queue
(PP-1014). On 2026-12-30 the user decided on this check instead.

A re-test is a full pull request run. #371's took 42 minutes, 41 of them macOS
job time across three jobs, and macOS runners are scarce. How often the check
fires therefore matters. For the 45 pull requests merged before 2026-12-30T06:30
(#329 to #376), counting any pull request that merged between the start of
another's last CI run and its merge, and leaving out `meta/` and
`.accelerator/state/`:

| "Related" means | Pull requests re-tested, of 45 | Finds #374 for #371 |
|---|---|---|
| every merge | 6 | yes |
| a file under the same top-level directory | 3 | yes |
| a file in the same directory | 1 | yes |
| the same file | 0 | yes |

A run that lands several items at once will see more of each.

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
  - it merged at or after the time the host created the CI run that supplies the
    pull request's required checks, or the earliest such run if there are
    several. A re-run of failed jobs keeps the original run's time, since it
    tests the same merged code again.
  The run state is read at the time of the check, so an item that was raised or
  landed after the watch started is included.
- **When the check runs.** The watch checks once everything else allows the
  merge, immediately before it merges or, without `--merge`, before it reports
  the pull request ready. When the base requires no check there is no CI result
  to protect, and the check does not apply.
- **What a counted, related merge does.** The watch does not merge. It prints one
  line naming each such pull request and the shared paths, and ends with an
  outcome of its own, distinct from "behind or in conflict with its base". The
  coordinator then dispatches `/land-pr update`, which rebases the branch onto
  the latest base, runs the project's checks and pushes, so CI runs again. The
  watch then starts again. No new `land-pr` stage is added.
- **Merges happen one at a time within a run.** From the check until the host
  shows the pull request merged or refuses the merge, no other watch of the run
  checks or merges. A watch waiting for its turn reads the pull request again
  before it checks. A watch that ends or is killed never leaves the others
  waiting.
- **When the re-run fails,** the pull request is not merged. The watch ends with
  failing checks and `/land-pr repair` follows, as today. The repair brief also
  names the merges that caused the re-test and the shared paths, since a clash
  with them is the likely cause.
- **When the update conflicts,** the `update` stage's rules apply unchanged: it
  resolves what it can with certainty and passes the rest back to the user.
  Nothing merges meanwhile.
- **When yet another related item merges meanwhile,** the next watch finds it by
  the same check. To bound this, an item gets at most two re-tests from this
  check. The count is kept in the item's record, so it survives a compaction and
  a hand-over. When the check would cause a third, the coordinator does not
  dispatch the update. It asks the user, by the decision protocol, whether to
  re-test once more, to merge the pull request themselves as it stands, or to
  hold the item.
- **When the check cannot be made,** because the host cannot be reached or the
  run state cannot be read, the watch does not merge. It says so and tries again
  at its next poll, until it times out as today. When the host cannot give a
  complete list of changed paths, the pull requests count as related.
- **Without merge authority,** an item can wait a long time for the user to
  merge. When another item of the run lands, the coordinator starts the watch
  again for each item that waits for the user's merge. It tells the user only if
  the item is no longer ready.
- **Documents.** `land-pr` (the watch options, exit statuses and the `update`
  stage's opening list of reasons), section 5 of `orchestrate-work`, the repair
  brief in `briefs.md`, and the glossary describe the check. The glossary
  defines "related" for pull requests once, and the others refer to it.
- The scripts' behaviour is written test-first.

### Out of scope

- A merge queue, or requiring pull requests to be up to date with `main`.
- Merges from outside the run.
- Clashes between changes that share no file, such as a helper changed in one
  and a new caller added in another. `main`'s own CI still finds these after the
  merge.
- The journal pull request, which only the journal touches.
- Changing which jobs a pull request run contains.

## Acceptance Criteria

Unless a criterion says otherwise, it is checked by the script tests of
`land-pr` and `orchestrate-work`, with the host's answers faked.

- [ ] Given a pull request whose required checks passed, when another item's
  pull request merged into the same base after that CI run was created and
  changed one of the same paths, then the watch does not merge, prints a line
  naming that pull request and the shared path, and ends with the new outcome.
- [ ] Given the changed paths of #371 at commit `a9d6826d9e` and of #374, with
  #371's CI run created at 2026-12-30T01:08:57Z and #374 merged at
  2026-12-30T03:01:36Z, when the watch checks #371, then it ends with the new
  outcome and names #374 and `tests/unit/tasks/task_source_scan.py`.
- [ ] Given each of these alone, when the watch checks, then it merges: the other
  pull request merged before the CI run was created; it shares no path; it shares
  only paths under an ignored prefix; it is not an item of the run; it merged
  into another base branch; the base requires no check.
- [ ] Given a merge at exactly the time the CI run was created, or a CI run whose
  failed jobs were re-run after the merge, when the paths overlap, then the merge
  counts.
- [ ] Given a file one pull request renamed and the other changed under its old
  path, when the watch checks, then they are related.
- [ ] Given no ignored prefixes in the watch options, when the only shared path
  is under `meta/`, then the pull requests are related.
- [ ] Given an item recorded in the run state, and merged, only after the watch
  started, when the watch checks, then that merge is considered.
- [ ] Given two watches of one run whose related pull requests are both ready,
  when they run at the same time, then exactly one merges and the other ends with
  the new outcome; and given the watch whose turn it is has been killed, then the
  other goes on.
- [ ] Given a watch without `--merge`, when a counted merge is related, then it
  ends with the new outcome and does not report the pull request ready.
- [ ] Given the host cannot be reached or the run state cannot be read during the
  check, then the watch does not merge, says why, and tries again at its next
  poll; and given an incomplete list of changed paths, then the pull requests
  count as related.
- [ ] Given section 5 of `orchestrate-work/SKILL.md`, when it is read, then the
  new outcome increases the item's re-test count in its record and dispatches
  `/land-pr update`, followed by a new watch; when the count is already two it
  dispatches nothing and asks the user, by the decision protocol, with the three
  choices the Requirements give; and when an item lands, the watch starts again
  for each item waiting for the user's merge.
- [ ] Given `land-pr/SKILL.md` and the repair brief in `briefs.md`, when they are
  read, then `update` lists the new outcome among its reasons and its conflict
  rules are unchanged; the repair brief carries the merges and shared paths that
  caused a re-test; and the watch options and exit statuses include the new
  ones.
- [ ] Given the glossary, when it is read, then it defines related pull requests
  as the Requirements do, and `land-pr` and `orchestrate-work` refer to it
  without defining the term again.
- [ ] Given this repository's customisation of `land-pr`, when
  `accelerator config context --skill land-pr` runs, then its output names
  `meta/` and `.accelerator/state/` as ignored prefixes.
- [ ] Given the change, when `mise run check` runs from the repository root and
  the skills' script tests run as `orchestrate-work/reference/contributing.md`
  says, then both pass.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1109 (first round of user feedback), not yet merged. It changes
  the same parts of `land-pr`, `orchestrate-work` section 5, the glossary, the
  briefs and `run_state.py`.
- Blocks: PP-1103 (the end-to-end trial), so that the trial runs with this check.
- External: the host must report a pull request's changed paths, its merge time
  and the creation time of its CI runs. GitHub does.

## Assumptions

- CI tests a pull request merged into its base as the base stood when the run was
  created, as GitHub's `pull_request` runs do by default. This repository's
  workflow relies on that default. It is why a merge before that time needs no
  re-test, even when the branch does not contain it.
- The coordinator runs one session at a time on one machine, so the watches of a
  run can take turns through the run directory.

## Technical Notes

- How it fits the watch: `Watch.merge_when_allowed` in
  `.claude/skills/land-pr/scripts/watch_pr.py` is the one place that merges or
  reports ready, so the check belongs there. `gh pr merge
  --match-head-commit` already protects against a changed head, but not against a
  changed base.
- How it fits PP-1109: its records are keyed by a record key, and
  `items/<key>/pr` holds the item's own pull request. A deferred item's separate
  pull request is `deferral_pr`, which this check need not read. Its `update`
  stage keeps the user's approval when a rebase changes none of the item's own
  code or documents, so a re-test does not ask for the approval again. It also
  sends a stacked item whose base has merged to `/land-pr update` before its
  watch, so that case is updated once, and it is not counted as a re-test.
- The watch takes no run directory today, only `--events` and `--subject`.
- `gh pr view --json files` may return only the first 100 files; the paged REST
  endpoint also gives a renamed file's previous path.
- A lock the operating system releases when its holder dies meets the "never
  leaves the others waiting" rule.

## Drafting Notes

- "Related files" is "the same file". It finds the clash that prompted this item
  and would have cost nothing in the last 45 merges. "Same directory" is a poor
  measure here: `tests/unit/tasks` holds the tests of most build work, so
  parallel build items would nearly always re-test each other. "Every merge" is a
  merge queue's cost without its batching. The definition can widen later if the
  trial shows clashes it misses.
- The check runs only when the pull request could merge, not at every poll.
  Several merges during one CI run then cause one re-test, not several.
- Re-tests end even without the limit: each needs another item to merge, and an
  item merges once. The limit of two keeps the extra cost of one unlucky item to about
  80 minutes of macOS time before the user is asked.
- The limit does not lead to an automatic merge, because that would give up the
  protection exactly where clashes are most likely.
- "Another item of the run" is the user's wording. Whether merges from outside
  the run should count too has been put to the user; the item is complete without
  it.

## References

- Evidence: pull requests #371 (PP-1104) and #374 (PP-1106)
- Decision: the user's answer to question 5 on PP-1109, 2026-12-30
- Related: PP-1014, PP-1103, PP-1104, PP-1106, PP-1109
- Skills: `.claude/skills/land-pr/`, `.claude/skills/orchestrate-work/`
