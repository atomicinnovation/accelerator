---
type: "pr-description"
id: "380"
title: "[PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)"
date: "2026-12-30T07:24:04+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1109"
parent: "work-item:PP-1109"
relates_to: ["work-item:PP-1102", "work-item:PP-1103"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/380"
pr_number: 380
tags: ["skills", "orchestration", "work-items", "run-state"]
revision: "413ecef6a2fd19cd19f4a9c9fd8e18e4fb6825a9"
repository: "accelerator"
last_updated: "2026-12-30T13:00:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1109] Build the first round of user feedback into the orchestration skills (phases 1 to 6)

## Summary

This PR builds the user's first round of feedback into the five orchestration
skills: a run changes work items only through the work-item skills, syncs a draft
before anything is named after it, puts every decision to the user with the same
complete framing, and finishes what it adds unless the user defers it. It covers
phases 1 to 6 of the plan. **PP-1109 stays open**: phase 7 waits for PP-1115.

## Changes

- **One meaning of "closed" (phase 1).** A new run item status, `deferred`,
  closes an item for the run without releasing its dependents. `run_state.py` and
  `render_progress.py` now share one definition, in the new `item_status.py`. An
  item can be put on hold, and a landed item runs only `W13` and `W14`. The
  progress report lists deferred and added items.
- **Tracker key first (phase 2).** A new step, `W1.1 Sync draft`, syncs one draft
  so that it takes its tracker key before any branch, document or pull request is
  named after it. Each item keeps one record key for the whole run, with its
  work-item ID in a `work_item` field. `/land-pr` refuses to raise a pull request
  for an item with a draft ID.
- **Complete decisions (phase 3).** The glossary defines the decision protocol
  once: target summary, context, problem, options and recommendation, with a
  worked example. The briefs and the questions template restate it, because a
  subagent sees only those. A step that ends at a checkpoint now pauses its own
  item, and a pull request's approval is asked for once.
- **Finish what the run adds (phase 4).** Every agreed new item joins the run's
  scope and graph. Only the user defers one, in steps that survive an
  interruption. A wait that outlasts the run becomes a decision, and a hand-over
  lists the added items that the next session must finish.
- **Work-item skills only (phase 5).** The coordinator's rules, every brief and
  `/advance-work-item` forbid a hand edit of a work item's file, with one stated
  exception (see the notes below).
- **A deferred item keeps its file (phase 6).** Before an item is marked
  deferred, a small pull request lands its work item file, and nothing else, on
  the default branch.
- **Rules that survive an interruption (review of this PR).** `run_state.py` now
  decides more, with a test for every status, and the documents say when to run
  it:
  - `tick` prints `approval <key>` while a pull request needs the user's
    approval, `dispatch <key> update` when its base has merged, and `stuck <key>`
    for an item that nothing in the run can move;
  - `recover` puts the records right after agents and watches were lost, and
    prints what is left to do;
  - `continue` lets an item go on in one write, and `set` and `unset` take several
    paths in one write;
  - `watch_pr.py --run` reads the item's record at each poll and again just
    before it merges. It ends with the new exit status 8 when the record no
    longer allows the merge: a hold, an open decision, a due approval, or no merge
    authority.
- **Rules that hold for every record (second review).** `contributing.md` lists
  five, such as "every open item has something that moves it". A new test,
  `test_record_invariants.py`, checks four of them over every generated
  combination of status, step, hold, question, wait, approval and base. The
  report now uses the tick's own rule for what can start.
- **No gap between two writes, and no agent after a hand-over (third review).**
  Withdrawing an approval, or a closed pull request, now ends the approval in the
  same write that opens the question. A deferral dropped after its first hold is
  handled as a take-back, so no dependent is watched beside its base. A session
  ends its agents and watches before it hands over.
- **New on the record.** Two fields: `open_decision` holds the coordinator's own
  question, and `after_sync` the step that follows a repeated draft sync. Two
  existing fields take new values: `next` can name a landing stage (`update` or
  `repair`), and `on_hold` can be `take-back`.
- **Work item.** PP-1109's requirement and first criterion now map each change of
  an item's text to the skill that makes it, as the user decided, and its
  dependencies name PP-1115. Six of its fifteen criteria are ticked, because the
  text and tests already prove every clause of them. Its status is unchanged.

## Context

- Work item:
  `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md`
- Plan, with its decision log (D1 to D72):
  `meta/plans/2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills.md`
- Research:
  `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`

### The fresh subagents' reading of the worked example

The plan asks for this check. A subagent with no other context gets the
glossary's example, a summary of the run and the rest of the decision, opens no
file, and answers six questions. Two subagents did this during phase 3. These are
the answers the plan records; the check was not repeated for this PR.

The first gave all six expected answers and chose option 1. It missed three
details of the decision around the example: how big the server change is, whether
it reaches the other items, and how often replies are lost. The protocol now asks
for them. The second was given them, also gave all six expected answers, and
lacked nothing:

| Question | Second subagent's answer |
|---|---|
| What is the item for, and why does it exist? | The form keeps the typed text and resends the file, because a failed upload reloads the page and loses what the user wrote. |
| What depends on it, and what does it wait for? | DEMO-15 and DEMO-18 depend on it; it waits for nothing. |
| What is its current step? | `W8`, the review of its plan; there is no code yet. |
| What led to the decision? | The plan's review found that a lost reply makes the retry store the file twice. |
| What does the artefact say? | Phase 2 sends the same file again up to three times, with nothing that lets the server recognise it. |
| Which option, and was anything missing? | Option 1, the only one that keeps the retry and prevents duplicates, at a small cost inside the item. Nothing was missing. |

## Testing

- [x] The suites of `orchestrate-work`, `land-pr` and `report-progress` pass
  together (531 tests), and `report-progress` passes on its own (70 tests), which
  shows that it finds the shared module by itself.
- [x] The skill script gate's own tests pass (330 tests).
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top
  of the stack, #390, which holds this PR's commits. Only the stack's PR
  descriptions changed after that run.
- [x] The eleven rules that the second review found untested, and the main rules
  the scripts gained since, were each broken on a copy. A test now fails for each.
- [x] Each document test added for the third review was seen to fail on the old
  text.
- [x] After each of the first two reviews, a fresh subagent read the changes as
  an adversary. What it found is fixed, except the points in the notes below.
- [x] Phases 1 to 6 were each checked against the plan's success criteria by
  reading the final text.
- [ ] No orchestration run has used these rules yet. That trial is PP-1103.

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389,
  #383, #387 and #390 are stacked in this order on #384. This PR sits on #386
  and holds the commits below it until they merge. #390 is merged with a merge
  commit, which brings all eight to `main`.
- **Phase 7 is still to come, in a later PR.** PP-1115 gives the work-item skills
  the abilities it needs. It then names the skill for the text changes of `W2`,
  `W3`, `W4` and `W11`, and searches the finished text as the item asks.
- **`W11` ticks criteria by hand until then.** No work-item skill can tick a
  criterion yet, so `steps.md` states this as the one exception to the rule. For
  the same reason, a parent item may land with the criterion that its follow-up
  verifies still unticked.
- **PP-1109 has no `blocked_by` link to PP-1115 yet.** That item's file is not on
  `main`, and a link to it fails the corpus check. The item's "Dependencies"
  section names it, and the link returns once the file has landed.
- **The Linear sync record** changes for PP-1109 only, in a commit of its own.
- **CI does not run the skills' tests.** It runs only ruff over them, so the
  results above come from a local run.
- **Runs that are already open** need one `/orchestrate-work resume <run-id>`
  after this lands. Its first instruction brings the records up to date.
- **Where to look hardest:** `what_ends_the_watch` in `item_status.py` with "The
  approval" in `land-pr/SKILL.md`, since together they keep unapproved code from
  merging, and "Deferring an item" in
  `orchestrate-work/reference/scheduling.md`. The order of the writes in these
  documents is still prose that an agent has to follow.
- **Four points are left open.** An approval is not tied to a commit, so a push
  by someone outside the run after the approval would merge with it. The user
  decided that this is a separate item. A subagent that forgets to pause its
  item at a checkpoint is caught only if the coordinator is not interrupted at
  that moment. `run_state.py runs` lists closed runs too. Items that depend on
  each other in a circle get no line from the tick, but the report says
  `halted`.
