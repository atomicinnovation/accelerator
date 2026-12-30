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
revision: "6d2b75cd4f6e494cc1e0f08c1b2a65d429949cc4"
repository: "accelerator"
last_updated: "2026-12-30T07:24:04+00:00"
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
- **Work item.** PP-1109's requirement and first criterion now map each change of
  an item's text to the skill that makes it, as the user decided, and the item is
  blocked by PP-1115. Its status and its criteria's ticks are unchanged.

## Context

- Work item:
  `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md`
- Plan, with its decision log (D1 to D47):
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
  together (275 tests), and `report-progress` passes on its own (41 tests), which
  shows that it finds the shared module by itself.
- [x] The skill script gate's own tests pass (330 tests).
- [x] `mise run fix` and `mise run check` exit 0, and the fix changed no file.
- [x] Against `main`'s scripts and documents, the new tests fail as the plan
  marks them. No existing test was changed.
- [x] Phases 1 to 6 were each checked against the plan's success criteria by
  reading the final text.
- [ ] The bare `mise run` was not run: the plan asks for it in phase 7.
- [ ] No orchestration run has used these rules yet. That trial is PP-1103.

## Notes for Reviewers

- **Phase 7 is still to come, in a later PR.** PP-1115 gives the work-item skills
  the abilities it needs. It then names the skill for the text changes of `W2`,
  `W3`, `W4` and `W11`, and searches the finished text as the item asks.
- **`W11` ticks criteria by hand until then.** No work-item skill can tick a
  criterion yet, so `steps.md` states this as the one exception to the rule. For
  the same reason, a parent item may land with the criterion that its follow-up
  verifies still unticked.
- **The `blocked_by` link to PP-1115 dangles for now.** It resolves once that
  item's file reaches `main`.
- **The Linear sync record is not in this PR yet.** PP-1109's missing record lands
  with #371. This PR changes the item's text, so it gets a record commit of its
  own after #371 merges, and should not merge before that.
- **CI does not run the skills' tests.** It runs only ruff over them, so the
  results above come from a local run.
- **Runs that are already open** need one `/orchestrate-work resume <run-id>`
  after this lands. Old state files need no change.
- **Where to look hardest:** "Deferring an item" in
  `orchestrate-work/reference/scheduling.md`, with "Open obligations" in
  `recovery-and-hand-over.md`. These rules must hold after an interruption at any
  step, and tests cover only a small part of them.
