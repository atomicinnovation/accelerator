---
type: "work-item"
id: "PP-1109"
external_id: "PP-1109"
aliases: ["draft-8nw3ds"]
title: "Apply the First Round of User Feedback to the Orchestration Skills"
date: "2026-12-29T19:55:57+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1103"]
relates_to: ["work-item:PP-1102", "work-item:PP-1092", "work-item:PP-1090", "work-item:PP-1086", "work-item:PP-1093", "work-item:PP-1098"]
tags: ["skills", "orchestration"]
last_updated: "2026-12-29T22:17:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocked_by: ["work-item:PP-1115"]
---
# PP-1109: Apply the First Round of User Feedback to the Orchestration Skills

**Kind**: Story
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the owner of the orchestration skills, I want the four rules from my first
round of feedback built into them, so that every run changes work items only
through the accelerator work-item skills, never raises a pull request, branch or
meta document under an item's draft ID, puts every decision to the user with the
same complete framing, and finishes every item it adds to the backlog unless the
user defers it to a future run.

The skills are `orchestrate-work`, `advance-work-item`, `land-pr`,
`report-progress` and `create-decision-journal`, in `.claude/skills/`, as landed
by PP-1102. Their terms (run, coordinator, brief, step, waits register,
hand-over, settled, decision journal) are defined in
`.claude/skills/orchestrate-work/reference/glossary.md`.

## Context

The skills landed as a first version without an end-to-end run. Reading them,
the skills' owner gave four pieces of feedback:

1. Work items are created with `/create-work-item`, changed with
   `/update-work-item`, refined and split with `/refine-work-item`, and synced
   with `/sync-work-items`: always the accelerator work-item skills, never a
   hand edit of a file in `meta/work/`. The pipeline table in
   `advance-work-item/reference/steps.md` names these skills for some steps, but
   other changes the run makes to items name no skill: the changes `W3` and `W4`
   apply to the item, a follow-up split off for a long external wait
   (`orchestrate-work/reference/scheduling.md`, "Long external waits", which
   marks it `blocked` and later `ready`), a new item found on the way (same
   file, "New work found on the way"), and the status set to `done` at `W14
   Clean up`, which does not say whether it is the work item's status or the
   run's record of it.
2. No pull request is raised against an item that has a draft ID. When
   `work.id_pattern` is `{tracker}` (the tracker owns every item's ID; see
   `/create-work-item`), an item no tracker has confirmed has a provisional ID
   starting `draft-` and lives in `meta/work/drafts/`. It is synced to the
   tracker first, so that it carries its tracker key before any branch, pull
   request title or meta document (research, plan, review, step report or PR
   description) is named after it. Today the pipeline syncs only at `W13`, after
   `W12 Land`, so an item created in the run reaches `/raise-pr` with its draft
   ID.
3. Every decision put to the user shows at least a summary of the target of the
   decision (the work item, plan, pull request or other subject), the context,
   the problem and the recommendation or recommendations, plus anything else
   that helps the user decide. The owner added that the target summary is there
   to help them switch between the run's parallel tasks, so it must be more
   than a work item or pull request number: it must be enough to reframe their
   thinking to the task at hand. The decision protocol in the glossary and the
   coordinator's "How to ask for any decision" cover context, options,
   trade-offs and a recommendation, but not the target summary or the problem
   statement.
4. In the feedback's words: every work item added to the backlog during a
   session is completed in that session, unless the user explicitly defers it to
   a future session. Today an item split off at `W2`, or a new item found on the
   way, can be left in the waits register or listed as "split off" in the
   closing journal entry while the run counts as finished.

## Requirements

- **Work-item skills only.** Every instruction in the five skills that creates,
  changes, refines, splits, syncs or closes a work item names the accelerator
  work-item skill that does it, and states that a file in `meta/work/` is never
  edited by hand. The expected skill for each:
  - `W1` and "New work found on the way": `/create-work-item`;
  - `W2` splits and the follow-up item of "Long external waits":
    `/refine-work-item`;
  - `W3`'s agreed stress-test changes, to any part of the item:
    `/stress-test-work-item`;
  - `W4`'s review fixes: `/review-work-item`;
  - `W4`'s `ready` work-item status, the follow-up's `blocked` and `ready`
    work-item status, the move of a criterion from a split item to its
    follow-up at `W2`, and `W11`'s criterion ticks and `done` work-item status:
    `/update-work-item`; `W14`'s `done` is the run item status, set through
    `run_state.py`, and `steps.md` says so;
  - `W1.1` (below) and `W13`: `/sync-work-items`.

  Here "work-item status" is the `status` field in the item's frontmatter. The
  run item status in the run state (the glossary's `ready`, `blocked`, `landed`,
  `done` and the rest) is a separate record, changed only through
  `run_state.py`; where both change, as for the follow-up, the instruction names
  both. The rule is added to the coordinator's "Rules for the whole run"
  (section 7 of `orchestrate-work/SKILL.md`) and to the rules every brief in
  `orchestrate-work/reference/briefs.md` carries. Skills that only read an item,
  such as `/list-work-items`, are not affected.
- **Tracker key before anything is named after the item.** The rule applies to
  an item whose ID starts `draft-`, whatever its `status` field says; such IDs
  exist only when `work.id_pattern` is `{tracker}` and a tracker integration is
  configured.
  - A new pipeline step, `W1.1 Sync draft`, runs a targeted `/sync-work-items`
    push of that one item, so it takes its tracker key. It comes immediately
    after `W1` when the run creates the item; otherwise it is the first step of
    the plan of an item `W2` splits off or of an item already in scope with a
    draft ID. It comes before every other step after `W1` (`W2` onward), since
    `W4`'s review is already named after the item.
  - `W1.1` is dispatched to `/advance-work-item` like `W1`; the coordinator's
    dispatch list and the step plan in `scheduling.md` include it.
    `run_state.py` names its preparation steps (`W1`, `W1.1`, `W2`, `W3`, `W4`)
    as an explicit set, written test-first, rather than relying on its step-ID
    pattern.
  - The run state keeps one identity per item: its record key, chosen by the
    coordinator when the item joins the run, is never a draft ID (an item that
    joins with a tracker key uses it; any other gets a run-local key, such as
    `new-1`), never changes, so `depends_on`,
    `stacked_on`, waits, events and the run directory's paths need no re-keying.
    The item's current work-item ID is an attribute of the record,
    `items/<key>/work_item`, which replaces `created_as`: `W1` sets it to the
    draft ID and `W1.1` updates it to the tracker key. Briefs, branch names,
    pull request titles and documents use that attribute, and the progress
    report shows it. `run_state.py` and `render_progress.py` are changed
    test-first for the new attribute.
  - For an item with a draft ID, `W1` and `W1.1` run in an item workspace named
    after the record key, not the draft ID, and no branch is named before `W1.1`
    ends. The item's branch is then named after its tracker key, and its first
    commits are `W1`'s creation and `W1.1`'s promotion (the move of the item's
    file from `meta/work/drafts/` onto its tracker key, keeping the draft ID as
    an alias), so the promotion reaches the default branch through the item's
    own pull request, within section 7's branch rules. The same holds for an
    item `W2` splits off and for an in-scope item with a draft ID: `W1.1` runs
    in the item's own workspace, named after its record key, and the promotion
    is a commit on the item's own branch; a split-off item's file, written by
    the parent's `W2`, is committed there, not on the parent's branch. A sync
    that stops for the
    user or meets a conflict it cannot resolve is passed back to the coordinator
    with `needs-user`, as at `W13`. An unreachable tracker returns `blocked`,
    with a wait whose trigger is that the tracker is reachable, so the waits
    register retries it.
  - `W13 Sync` stays, as the sync of the item's final state after landing.
  - `land-pr`'s `L1 Raise` raises no pull request for an item whose ID starts
    `draft-`, and returns `needs-user` naming the item and the targeted sync it
    needs.
  - An item without a draft ID is unaffected.
- **Complete decision framing.** The decision protocol requires at least: a
  summary of the decision's target, the context, the problem, the options with
  their trade-offs, and the recommendation or recommendations, plus any other
  information that helps the decision.
  - The target summary lets a user who is running several items in parallel,
    and has not looked at this one for hours, switch back to it and answer
    without opening any file. A work item key, pull request number or title
    alone is not a summary. For an item, it gives at least:
    - its current work-item ID (the `work_item` attribute, never the record
      key) and title, and in a sentence or two what it is for and why it
      exists: the problem it solves, in plain words;
    - where it sits in the run: the items that depend on it, what it waits
      for, and its current step;
    - what has happened on it recently that led to this decision;
    - the specific artefact the decision touches (the pull request, the plan
      section, the criterion's text), with enough of its content quoted or
      paraphrased that the user need not open it.
  - Where the target is the run rather than one item, as for set-up interview
    questions, the summary gives the same for the run: what it is for, its
    items, where it stands and what led to the question.
  - The glossary's "Decision protocol" entry is the protocol's one definition,
    and includes one worked example of a target summary for an item.
    `orchestrate-work/reference/briefs.md` restates it, since a subagent sees
    only its brief, and the `advance-work-item/templates/questions.md`
    template, which subagents write questions with, has a field for each of the
    five required elements, the target summary's field prompting for each of
    its four parts, and one for other helpful information.
  - Every other place that describes how to put a decision refers to the
    glossary entry rather than listing the elements: the coordinator's "How to
    ask for any decision", `orchestrate-work/reference/involvement-levels.md`,
    `orchestrate-work/reference/set-up-interview.md`, `land-pr`'s "Decisions"
    section, the "Live mode" and "The questions file" sections of
    `advance-work-item/SKILL.md`, and the glossary's "Questions file" entry.
- **Finish what the run adds.** The feedback's "session" means the run,
  including the fresh sessions it hands over to; "a future session" means a
  future run. Elsewhere in this item "session" means one Claude Code session. A
  hand-over passes the obligation to finish added items to the session that
  takes over the run; the hand-over does not end the obligation.
  - Every item added to the backlog during the run joins its scope and
    dependency graph once added. Items come from three sources, each with the
    user's agreement as today: created when the scope is resolved, split off at
    `W2`, or found on the way; all three are added items, recorded and reported
    as added. A proposed item the user declines is never added, so the rule does
    not apply to it.
  - A run is finished when every item in it, whether in scope from the start or
    added during the run, is settled (`landed` or `done`, as the glossary
    defines settled) or explicitly deferred by the user to a future run. This
    replaces "every item is settled" as the glossary's finished flow state; no
    other state counts. Deferring an item that others depend on is put to the
    user, through the decision protocol, together with its dependents, which the
    user defers too or the coordinator re-plans as the user decides. An item
    whose step result reports `needs-user`, `blocked` or `failed` is not
    finished: the coordinator puts it to the user, who answers or defers it.
  - A deferral is the user's decision, recorded in the decision journal as an
    ordinary entry naming the item, the user's words deferring it and the
    reason. `create-decision-journal`'s template does not change.
  - Deferral is a run item status, `deferred`: it is not dispatchable, it does
    not release dependents, and it closes the item for the run. One predicate,
    "closed for this run" (settled or deferred), is shared by `run_state.py`'s
    dispatch and `render_progress.py`'s finished flow state instead of each
    keeping its own copy of the settled set. Whether the run added an item is a
    separate flag on the record. Both are changed test-first, and the progress
    report shows added and deferred items.

  This changes:
  - "Resolving the scope" and "New work found on the way" in `scheduling.md`: an
    agreed new item joins the run's scope and graph;
  - "Long external waits" and the waits register: a wait that cannot end within
    the run is put to the user as a decision (keep the run open and wait, or
    defer the follow-up item that carries the wait; the parent item that
    delivers the change is still settled in the run), never carried over
    silently;
  - `W2` in `steps.md`: an item split off joins the run's scope and graph;
  - the places where an item is added or deferred each name the `run_state.py`
    command that records it;
  - the hand-over template (`orchestrate-work/templates/hand-over.md`) and
    `orchestrate-work/reference/recovery-and-hand-over.md`: the hand-over lists
    the items added during the run, each with its state and any deferral, and
    says the session that takes over the run must finish them;
  - "Finishing the run" in the coordinator and the glossary's "finished" flow
    state: as above; the closing journal entry lists the items the run added,
    with their outcome or deferral, in place of "what was split off".
- **No contradictions left.** No passage in the five skills still counts a run
  as finished with an item neither settled nor deferred, syncs an item with a
  draft ID only at `W13`, or states the decision protocol's elements outside the
  glossary, `briefs.md` and `questions.md`.
- **Glossary.** Add or update the entries for: draft ID, draft sync (`W1.1`),
  added item, deferral and the `deferred` run item status, the `work_item`
  attribute, decision protocol, finished (flow state) and hand-over.

### Out of scope

- Changing the core work-item skills themselves. PP-1115 adds the abilities that
  the mapping needs.
- Changing `create-decision-journal`'s template.
- The result-block format (PP-1090) and the involvement setting for the core
  skills (PP-1092).
- Moving the skills into the plugin.

## Acceptance Criteria

These criteria are checked by reading the skills' documents and running the
scripts' tests; PP-1103 checks the same rules in a live run.

- [ ] Given the five skills' documents, when the instructions for `W1`, `W1.1`,
  `W2` splits and the criterion `W2` moves to a follow-up item, the changes `W3`
  and `W4` apply and the status `W4` sets, the follow-up item of "Long external
  waits", "New work found on the way", `W11`, `W13` and `W14` are read,
  then each names the skill the Requirements map it to, and the follow-up's
  `blocked` and `ready` instructions name both `run_state.py` and
  `/update-work-item`; and section 7 of `orchestrate-work/SKILL.md` and the
  rules every brief in `briefs.md` carries state that a file in `meta/work/` is
  never edited by hand.
- [ ] Given the pipeline table in `steps.md`, the step plan in `scheduling.md`
  and the coordinator's dispatch list, when they are read, then `W1.1 Sync
  draft` is a targeted `/sync-work-items` push of one item with a draft ID,
  dispatched to `/advance-work-item`; it comes immediately after `W1` for an
  item the run creates, and is the first step for an item `W2` splits off and
  for an in-scope item with a draft ID; it comes before every other step after
  `W1`; `W13` remains after `W12`; `W14`'s `done` is set through `run_state.py`;
  and an item without a draft ID has no `W1.1`.
- [ ] Given `run_state.py`'s tests, when they run, then an item's record key
  never changes when its `work_item` attribute moves from a draft ID to a
  tracker key, and its dependents, waits and events still resolve to it; an item
  recorded as added, with dependencies, is dispatchable once they are settled,
  like an item in scope from the start; an item with run item status `deferred`
  is never dispatched or watched, and a dependent of it is not dispatchable; and
  `W1.1` is in the explicit set of preparation steps released regardless of
  dependencies.
- [ ] Given `W1` and `W1.1` in `steps.md` and the coordinator's handling of
  their results, when they are read, then `W1` sets `items/<key>/work_item` (no
  `created_as` remains), `W1.1` updates it to the tracker key, and briefs name
  the item by that attribute, as do the instructions naming its branch, its
  pull request title and each meta document named after it (research, plan,
  review, step report, pull request description); and given each place an item
  is added or deferred, then it names the `run_state.py` command that records
  it.
- [ ] Given `W1.1` in `steps.md`, when it is read, then for a draft item no
  branch is named before `W1.1` ends and the item workspace is named after the
  record key, which is never a draft ID, for an item the run creates, an item
  `W2` splits off and an in-scope draft alike; the promotion is a commit on the
  item's own branch, named after its tracker key; a sync that stops for the user
  or meets a conflict it cannot resolve is passed back with `needs-user`, as at
  `W13`; and an unreachable tracker returns `blocked` with a wait triggered by
  the tracker being reachable.
- [ ] Given `land-pr`'s `L1 Raise`, when it is read, then it instructs that for
  an item whose ID starts `draft-` no pull request is raised and `needs-user` is
  returned naming the item and the targeted sync it needs.
- [ ] Given the glossary's "Decision protocol" and `briefs.md`, when they are
  read, then each lists the summary of the decision's target, the context, the
  problem, the options with their trade-offs and the recommendation or
  recommendations, and invites any other helpful information; each states that
  a key, number or title alone is not a target summary, and requires the four
  parts the Requirements give for an item (what it is for and why it exists,
  where it sits in the run, what led to the decision, and the artefact touched
  with its content quoted or paraphrased) and their counterparts for the run;
  `questions.md` has a field for each of the five, the target summary's field
  prompting for each of its four parts, and one for other helpful information;
  and the coordinator's "How to ask for any decision", `involvement-levels.md`,
  `set-up-interview.md`, `land-pr`'s "Decisions" section, `advance-work-item`'s
  "Live mode" and "The questions file", and the glossary's "Questions file"
  entry each refer to the glossary entry and restate none of its elements.
- [ ] Given the glossary's worked example of a target summary, when it is given,
  with the rest of its decision and a summary of the run, to a fresh subagent
  that has not read the item, then it can say what the item is for, what depends
  on it and what it waits for, its current step, what led to the decision, and
  what the artefact it touches says, and can answer the decision, without
  opening any file.
- [ ] Given "Resolving the scope" and "New work found on the way" in
  `scheduling.md`, when they are read, then an item the user agrees to add joins
  the run's scope and graph, and a declined proposal is not added; given `W2`,
  then an item split off joins the run's scope and graph; and given "Long
  external waits" and the waits register, then a wait that cannot end within the
  run is put to the user as a decision between waiting and deferring the
  follow-up item, and is never carried over silently; the parent item that
  delivers the change is still settled in the run, whichever the user chooses.
- [ ] Given the hand-over template and `recovery-and-hand-over.md`, then the
  hand-over lists the items added during the run, each with its state and any
  deferral, and states that the session that takes over the run must finish
  them.
- [ ] Given "Finishing the run" and the glossary's "finished" flow state, when
  they are read, then a run is finished only when every item in it is settled or
  deferred by the user; an item returning `needs-user`, `blocked` or `failed` is
  put to the user, not counted as finished; deferring an item with dependents
  puts them to the user in the same decision; a deferral is recorded in the
  decision journal naming the item, the user's words deferring it and the
  reason; and the closing journal entry lists the added items with their outcome
  or deferral.
- [ ] Given `run_state.py`'s and `render_progress.py`'s tests, when they run,
  then the run state records that an item was added and that it was deferred;
  for every run item status, dispatch and the finished flow state agree on
  whether it is closed for this run; an item whose `work_item` moved from a
  draft ID to a tracker key is shown by the progress report under the tracker
  key; and the progress report lists the added items in their own group, each
  with its state; any item the user deferred, added or not, is marked
  "deferred"; a run whose items are each settled or deferred reports `finished`;
  and a run with an item neither settled nor deferred does not. Given the two
  scripts' source, then `render_progress.py` takes the "closed for this run"
  predicate from one shared definition and keeps no settled set of its own.
- [ ] Given the five skills' documents, when they are searched for "finished",
  "complete", "split off", "carried over", "waits register", `W13`, `draft-`,
  `meta/work/`, `status`, "blocked", "ready", "done", "mark", "set", "tick",
  "close", "sync", "tracker", "update", "edit", "create", "add", "move",
  "promote", "criterion", "decision", "option", "trade-off" and
  "recommendation", and every hit in the five skills' documents is read with
  its whole paragraph, as is every other instruction that mentions a work
  item, then no passage (a)
  counts a run finished with an item neither settled nor deferred, (b) makes
  `W13` the only sync of an item with a draft ID, (c) states the decision
  protocol other than in the glossary, `briefs.md` and `questions.md`, or (d)
  describes a change to a work item without naming the work-item skill that
  makes it.
- [ ] Given the glossary, then: draft ID is an ID starting `draft-`, which
  exists only when `work.id_pattern` is `{tracker}` and a tracker integration
  is configured; the `work_item` attribute is the item's current work-item ID,
  held on a record whose key never changes; `deferred` is a run item status
  that is not dispatchable, releases no dependents and closes the item for the
  run; draft sync is `W1.1`, a
  targeted `/sync-work-items` push; an added item is one the run added with the
  user's agreement; a deferral is the user's explicit decision, journalled, to
  leave an item to a future run; the decision protocol lists the five elements,
  with the target summary's four parts and a worked example;
  finished means every item is settled or deferred; and a hand-over carries the
  obligation to finish added items.
- [ ] Given the change, when `mise run check` runs from the repository root and
  the skills' script tests run as `orchestrate-work/reference/contributing.md`
  says, then both pass.

## Open Questions

None.

## Dependencies

- Blocked by: PP-1115, for the last phase only: the skills that change an item's
  text, and the full search after it. PP-1115 lets `/update-work-item` tick and
  move acceptance criteria and `/stress-test-work-item` change any part of an
  item. The earlier phases do not wait for it. PP-1102 (the skills as a first
  version) is merged.
- Blocks: PP-1103 (the end-to-end trial), which checks these rules in a live
  run.
- Coordinates with: PP-1098 (skill-script gating hook, merged) also edited the
  coordinator and the glossary; this item's new wording keeps PP-1098's gating
  text as it is and consistent with the new rules. PP-1086 (journal document
  type) will replace `create-decision-journal`'s template; deferrals are
  ordinary entries, so they carry over unchanged. PP-1093 (merge helper for
  sync-state files): promoting drafts at `W1.1` makes conflicts on the tracker's
  sync-state file between parallel items more frequent; `land-pr`'s
  `merge_state_file.py` is the mitigation until PP-1093's helper lands. PP-1090
  and PP-1092 change the core skills these skills call, not these rules.
- External: the configured tracker integration and `/sync-work-items`' targeted
  push (`--target`) and draft promotion, which `W1.1` relies on without
  changing. While the tracker is unreachable, a new item waits at `W1.1` as
  `blocked`, and the other items keep moving.

## Assumptions

- The feedback's "session" means the run, including the sessions it hands over
  to, because a hand-over continues the same run and the feedback's intent is
  that work added is not left behind.
- An item that must wait on something outside the run (a release, a date,
  another team) still needs the user's explicit deferral to be left unfinished.

## Technical Notes

- `/sync-work-items` already supports a targeted push of one item and promotes
  drafts onto their tracker keys, keeping the draft ID as an alias.
- `run_state.py` today classifies steps with `W(\d+)(?:\.\d+)?` and
  `SETTLED`/`DISPATCHABLE` sets, and `render_progress.py` keeps its own
  `SETTLED`; `W1` already records a created item's ID as
  `items/<id>/created_as`.
- The briefs in `orchestrate-work/reference/briefs.md` carry the coordinator's
  rules to subagents.

## Drafting Notes

- One story rather than four: one owner, one trial (PP-1103) that checks all
  four rules together, and the rules share the coordinator, the glossary,
  `scheduling.md` and `steps.md`. The rules can land as separate commits in the
  order listed, the largest last.
- The target summary's four parts come from the owner's later clarification
  that it serves context switching between parallel tasks. The worked example
  in the glossary makes the "without opening any file" test checkable by
  reading, before PP-1103 checks it in a live run.
- "Options with their trade-offs" stays in the decision framing: the feedback
  names a minimum set and today's protocol already has options.
- The draft sync is placed right after creation, not just before `L1`, because
  research and plan documents are named after the item before any pull request
  exists.
- The new step is `W1.1` so that existing step numbers keep their meaning; its
  preparation membership is made explicit rather than left to the step-ID
  pattern.
- Stable run-local record keys, with the work-item ID as an attribute, were
  chosen over re-keying the run state when a draft is promoted: re-keying would
  have to follow `created_as`, every dependency, wait, event and run-directory
  path, and leave a window across compaction.
- Deferral is a run item status rather than a flag, so the dispatch and finished
  predicates exclude it without separate checks.
- "Settled" (`landed` or `done`) is kept as the finished state for added items,
  so the run need not wait for `W13` and `W14` of an item that has landed.
- The feedback's "and so on" is read as every work-item skill that changes an
  item; read-only skills are not affected.

## References

- Related: PP-1102 (the orchestration skills as a first version), PP-1103
  (end-to-end trial), PP-1086, PP-1090, PP-1092, PP-1093, PP-1098
- Skills: `.claude/skills/orchestrate-work/`,
  `.claude/skills/advance-work-item/`, `.claude/skills/land-pr/`,
  `.claude/skills/report-progress/`, `.claude/skills/create-decision-journal/`
- Work-item skills: `/create-work-item`, `/update-work-item`,
  `/refine-work-item`, `/stress-test-work-item`, `/review-work-item`,
  `/sync-work-items`
