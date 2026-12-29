---
type: "pr-description"
id: "372"
title: "[PP-1109] Capture the first round of orchestration-skills feedback as work"
date: "2026-12-29T21:07:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1109"
parent: "work-item:PP-1109"
relates_to: ["work-item:PP-1103", "work-item:PP-1102"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/372"
pr_number: 372
tags: ["skills", "orchestration"]
revision: "1dbcfeea7427348a73cea410cfd02864c9689712"
repository: "accelerator"
last_updated: "2026-12-29T21:18:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1109] Capture the first round of orchestration-skills feedback as work

## Summary

The skills' owner gave four pieces of feedback on the orchestration skills landed in PR #367 (PP-1102). This PR records them as work: a new story, PP-1109, that builds the four rules into the skills, and an extended PP-1103, the end-to-end trial, so that the trial checks those rules in a live run. Only `meta/` and the Linear sync state change; no skill, script or code changes.

## Changes

- **PP-1109 (new, ready, synced to Linear)**: applies four rules to the five orchestration skills.
  - **R1, work-item skills only**: every instruction that creates, changes, refines, splits, syncs or closes a work item names the accelerator work-item skill that does it (`/create-work-item`, `/update-work-item`, `/refine-work-item`, `/sync-work-items`), and no file in `meta/work/` is edited by hand. The rule joins the coordinator's rules for the whole run and every brief.
  - **R2, tracker key before anything is named**: an item with a draft ID gets a new pipeline step, `W1.1 Sync draft`, a targeted `/sync-work-items` push straight after `W1` (or first, for split-off and in-scope draft items), before every other step. The run state keeps a stable record key per item and holds the current work-item ID as an attribute that `W1` sets and `W1.1` updates, so nothing needs re-keying. The promotion is the first commit on the item's own branch, named after its tracker key, and an unreachable tracker leaves the item `blocked` on a wait. `land-pr`'s `L1 Raise` refuses a draft ID.
  - **R3, complete decision framing**: every decision put to the user shows a summary of its target, the context, the problem, the options with trade-offs and the recommendation. The glossary holds the one definition; `briefs.md` restates it for subagents and the `questions.md` template gains a field for each element; every other place refers to the glossary entry.
  - **R4, finish what the run adds**: every item added during a run (at scope resolution, split off, or found on the way) is settled in it unless the user explicitly defers it to a future run. This changes the finished state, the waits register, the hand-over and the closing journal entry. Deferral becomes a run item status, `deferred`, that is never dispatched; `run_state.py` and `render_progress.py` share one "closed for this run" predicate, with tests.
- **PP-1103 (extended, ready, synced)**: the trial now has five purposes, including a live check of R1 to R4. Its criteria are split into gates, which must hold for the trial to be complete, and observations, where a departure is recorded as a finding. Gates include a `land-pr` merge, the created item reaching a pull request under its tracker key, a day-one compaction and hand-over, and a hook-allowed later-turn call. The detailed evidence procedures (tables of writes and decisions, prompt classification, timing) move to a plan written and reviewed before the run.
- **Review artefacts**: `meta/reviews/work/` gains the review of PP-1109 (filed under its draft name, `draft-8nw3ds-…-review-1.md`, verdict COMMENT) and two reviews of PP-1103 (the first, on the long draft, ended REVISE; the second, on the rewritten item, COMMENT).
- **Sync state**: `.accelerator/state/integrations/linear/last-sync.json` records the PP-1109 promotion and the PP-1103 push.

## Context

- Feedback source: the skills' owner, on the skills merged in PR #367 (PP-1102).
- Feedback point 1 (use the work-item skills) → PP-1109 R1. Point 2 (no PR against a draft item) → PP-1109 R2. Point 3 (decision framing with target and problem) → PP-1109 R3. Point 4 (finish what the session adds) → PP-1109 R4, with "session" read as the run, including the sessions it hands over to.
- PP-1103 is blocked by PP-1102, PP-1109 and PP-1098 (the gating hook, still on its own branch).

## Testing

- [x] `mise run fix` exits 0
- [x] `mise run check` exits 0
- [x] `accelerator corpus frontmatter validate` passes for both work items and the three review files
- [x] `/review-work-item` reaches COMMENT on PP-1109 (five passes) and PP-1103 (second review, five passes)
- [x] `/sync-work-items --push-only --target` promoted the draft to PP-1109 and pushed PP-1103; a follow-up preview reports both in sync

## Notes for Reviewers

- PP-1103's first review went 18 passes without converging. Each pass resolved its major findings by adding evidence procedure, and the next pass found new ones in what had been added. The item was then rewritten: it now states outcomes, and a reviewed plan, written before the run, fixes the procedures. A fresh five-lens review reached COMMENT. The first review's artefact records this history.
- The PP-1109 review artefact keeps its draft-ID filename, as other promoted items' reviews do; its `target` and `work_item_id` were rewritten to PP-1109 by the promotion.
- The first `/review-pr` round (review 1, COMMENT) found the R2 and R4 design inconsistent with `run_state.py` (`created_as`, deferral, the promotion's branch, the `W4` boundary); PP-1109 was revised to the stable-key and `deferred`-status design above.
- If `last-sync.json` conflicts on merge with another branch that also synced, resolve it with the sync-state merge helper rather than by hand.
