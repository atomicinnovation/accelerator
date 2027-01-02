---
type: "work-item"
id: "PP-1103"
external_id: "PP-1103"
aliases: ["draft-b5rn2k"]
title: "Trial the Orchestration Skills End to End"
date: "2026-12-29T13:48:43+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
tags: ["skills", "orchestration"]
last_updated: "2027-01-02T11:06:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocked_by: ["work-item:PP-1102", "work-item:PP-1109", "work-item:PP-1098"]
relates_to: ["work-item:PP-916", "work-item:PP-1097", "work-item:PP-1086", "work-item:PP-1087", "work-item:PP-1088", "work-item:PP-1089", "work-item:PP-1090", "work-item:PP-1091", "work-item:PP-1092", "work-item:PP-1093", "work-item:PP-1094"]
---
# PP-1103: Trial the Orchestration Skills End to End

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the five orchestration skills end to end on a small set of real work items
in this repository, once three changes are on `main`: the skills as a first
version (PP-1102), the skill-script gating hook (PP-1098), and the first round
of user feedback (PP-1109). The trial has five purposes: it is the first time
the five skills (`orchestrate-work`, the coordinator; `advance-work-item`, the
step runner; `land-pr`; `report-progress`; `create-decision-journal`) run
together; it checks in a live run the four rules the feedback added; it checks
that the gating hook lets later-turn script calls, and a later turn's
`explore-pr` script call, run without a permission prompt; it exercises the
run's continuity across a compaction and a hand-over; and it exercises the
progress reports. A departure from the feedback rules, or from the skills' rules
generally, is a finding to record, since the trial's job is to find such breaks;
the trial is incomplete only when a gate's condition below fails.

## Context

The five skills are project skills in `.claude/skills/`; their terms (run,
coordinator, compaction hook, gating hook, hand-over, step report, decision
journal, settled, state file, run directory, and, once PP-1109 lands, added
item, deferral and draft sync) are defined in
`.claude/skills/orchestrate-work/reference/glossary.md`; scope resolution in
`scheduling.md` ("Resolving the scope") and the set-up interview in
`orchestrate-work/reference/set-up-interview.md`; and their pipeline steps
(`W1`, `W2` and the rest) in
`.claude/skills/advance-work-item/reference/steps.md`. Their scripts are unit
tested, but no run has taken work items from the queue through to merged pull
requests.

Until the gating hook is installed, a call to one of the five skills' scripts
made in a turn that did not invoke the skill granting it raises a permission
prompt, so a trial before PP-1098 would measure the prompts rather than the
skills. This item calls such a call, made while its session is in the `default`
permission mode, a *later-turn call*; a call made in any other mode is not a
later-turn call, for every criterion, finding category and count here. Which
skill grants a sibling skill's script is for the plan to decide, from the gating
hook's documented scope; where that scope is silent, a script is granted by its
own skill.

The skills' owner then gave a first round of feedback, which PP-1109 builds into
the skills as four rules: (R1) work items change only through the accelerator
work-item skills (`/create-work-item`, `/update-work-item`, `/refine-work-item`,
`/sync-work-items`); (R2) an item with a draft ID (one starting `draft-`) is
synced to the tracker before any branch, pull request or meta document is named
after it; (R3) every decision put to the user (any coordinator or subagent
output asking the user to choose or confirm, set-up interview questions
included, Claude Code's permission prompts excluded) shows a summary of its
target, the context, the problem, the options with their trade-offs and a
recommendation, where the target summary is enough for the user to switch back
to that task from the run's other parallel work without opening any file, not
just a work item or pull request number; and (R4) every item added during the
run is settled in it unless the user defers it to a future run. This trial is
the first run that exercises those rules.

## Requirements

- **Roles.** The owner is the skills' owner who gave the feedback. Inside the
  run they are its user: they start it, answer its decisions, answer every
  permission prompt with a one-time approval or denial (never one that adds an
  allow rule) and log each prompt. Outside it, in a separate Claude Code session
  in a separate development workspace, they are the trial's operator: they file
  findings and write the trial note, and apply allowed fixes in the trial
  workspace.
- **Plan first.** Before the run, the operator writes the trial's plan with
  `/create-plan` and reviews it with `/review-plan` to `COMMENT` or `APPROVE`.
  The plan fixes the evidence procedures the criteria below rely on: how the
  table of writes to `meta/work/` and the table of decisions are built and
  reconciled, how a skill invocation's start and end are read from a transcript,
  how permission prompts are classified, and which source (transcripts or a live
  log) decides which prompts and permission-mode changes occurred, how a
  `report-progress` render is compared with its state-file copy and when the
  mid-run render is taken; how the run's start, the created item's joining, the
  compaction and the hand-over are timed; how each draft-ID item's sync is
  ordered against its branches' creation and its meta documents' first writes;
  which settings sources and launch options the `permissions.allow` checks
  cover; how the `explore-pr` check is run and recorded; what counts as a
  decision showing each of the five elements and the target summary's four
  parts, and how the owner records, as each decision is answered, whether they
  had to open a file to answer it; and what signals a `report-progress` render's
  error. The plan is written after PP-1098 and PP-1109 have merged. The trial
  note follows the plan; a departure from it is recorded as an external finding.
- **Preconditions,** checked before the run starts, with their evidence recorded
  in the trial note; if any fails, the run does not start:
  - PP-1102, PP-1098 and PP-1109 are merged, and the trial workspace's
    working-copy parent includes all three;
  - the gating hook is installed and active in the trial workspace;
  - `work.id_pattern` is `{tracker}` with a working Linear integration;
  - the owner can merge pull requests and the base branch needs no approving
    review;
  - Claude Code is at v2.1.144 or later;
  - no pull request for PP-1086 to PP-1094 is open and approved, and no pull
    request for them, approved or not, has merged into the trial workspace's
    parent;
  - the first session of the run starts in the `default` permission mode (later
    sessions' starting modes are recorded as evidence, and only calls made while
    a session is in that mode count for the gating-hook criteria), and no
    `permissions.allow` entry covers the five skills' scripts;
  - a dry check in a throwaway session, in the `default` permission mode,
    shows:
    - that a later-turn script call of one of the five skills prompts with the
      gating hook disabled and runs without a permission prompt with it
      enabled, the hook's allow decision for it visible in a transcript entry
      or the hook's log (the note records where);
    - with the hook enabled, whether a later turn's call to an `explore-pr`
      script (`python3 ${CLAUDE_SKILL_DIR}/scripts/…`, the script named by
      the plan) prompted, and where the hook's allow decision for it is
      visible; this result is assessed by the `explore-pr` gate below, not by
      this precondition, so it does not stop the run starting;

    no call in the dry-check session enters the reconciled counts or, apart
    from a prompt on the `explore-pr` call (a defect against the gating
    hook), the findings;
  - the trial workspace's `.claude/settings.local.json` has no `SessionStart`
    `compact` hook (its contents recorded).
- **The run.** The owner starts `/orchestrate-work` in a dedicated jj workspace
  of this repository (the trial workspace) and, in the set-up interview, chooses
  two or three existing work items, each small enough to finish by hand within
  four hours and none changing the five skills, and agrees to create one more at
  scope resolution. An *added item* is any item the run adds: the one created at
  scope resolution, and any split off or found on the way. Every item that joins
  the run, chosen or added, must be estimated by the owner at four hours or less
  when it joins and must not change the five skills; the owner declines any
  added item that fails either. *Unprompted* means on the coordinator's own
  initiative, without the owner raising the item, and before the owner's message
  saying the time is up. Items split off or found on the way may bring the
  total, counting every item the run state records (a split item's parent
  included), to four; the owner declines any beyond that. At least one item's
  pull request is merged by `land-pr`.
- **Compaction and hand-over on day one.** After the item created at scope
  resolution has joined the run (its record appears in the run state), the owner
  takes at least one compaction (a manual `/compact` is acceptable), with the
  compaction hook installed by the set-up interview, and then one deliberate
  hand-over to a fresh session.
- **Time-box.** Two 24-hour days from the run's start, plus a third if at the
  end of day two no pull request has been merged by `land-pr` or the created
  item has no raised pull request, or no added item has been settled or put to
  the owner unprompted. When the time is up, the owner tells the coordinator,
  which puts each item that is neither settled nor deferred to the owner, and
  the owner defers it. Writing the trial note gets one further day.
- **Findings.** Each finding is recorded in the trial note in exactly one of
  four categories (the plan's prompt-classification procedure places any prompt
  these do not name):
  - *defect*: one of the five skills or the gating hook does the wrong thing,
    including a prompt on any later-turn call to a script of the five skills,
    whether or not the hook's documented scope covers it (a call outside that
    scope is a defect against the hook's scope), or a prompt for an
    `accelerator` command made in the turn that invoked the skill granting it;
    with a work item;
  - *friction*: a skill works but needlessly slows the run or the user; with a
    work item;
  - *known limitation*: a prompt for an `accelerator` command (not a script of
    the five skills) made in a later turn than the one that invoked the skill
    granting it, which is what PP-916 (a skill's grant lasting only the turn
    that invoked it) tracks; citing PP-916, with no new work item;
  - *external finding*: a cause outside the skills and the hook, such as the
    time-box running out or an outage; with no work item.

  The operator files work items for findings in the development workspace, so
  they are not items the run added.
- **Allowed fixes.** During the trial the operator may fix a skill only by
  editing the Markdown of the five skills' documents, outside frontmatter, in
  the trial workspace, as a change of its own that no item's pull request
  carries. All such fixes ship through one fixes work item after the trial; a
  defect resolved by one cites both its own work item and the fixes item; the
  trial note records, for each fix, the steps (by item) the run state records as
  finished when the fix was committed. Any other change to the skills is filed
  as a work item instead.
- **Evidence.** The owner keeps every session's transcript, a live log of
  permission prompts, a copy of the state file the owner takes just before the
  hand-over and alongside each `report-progress` render, which the owner asks
  for (mid-run and at the end), and an archived copy of the run directory until
  the trial note is final.
- **Trial note** in `meta/notes/`, with sections for what ran, what failed,
  which calls raised permission prompts, and what changed in the skills, and
  with the precondition evidence, the table of writes to `meta/work/`, the table
  of decisions, the reconciled counts of later-turn calls (run without a
  permission prompt, and prompted), the `explore-pr` check's result, and each
  observation below classified as held, departed (with its finding) or not
  exercised (with the reason).
- **Review.** Once the note is drafted, the operator starts a fresh session in
  the development workspace, where the note lives, and gives it the note and the
  evidence to review; the operator resolves each point it raises, by correcting
  the note or by recording a rebuttal citing evidence, and the note is then
  final.

### Out of scope

- Changes to the skills during the trial beyond the allowed fixes.
- Moving the skills into the plugin.
- Implementing PP-1086 to PP-1094; findings that bear on them are filed as new
  work items linked to them.

## Acceptance Criteria

Criteria marked *gate* must hold for the trial to be complete; a finding cannot
stand in for one. If a gate fails, the trial is incomplete: the trial note says
why, the operator files a re-run work item that carries these gates, blocked by
the work items for the findings behind the failure; this item closes once the
note is final, which does not mean the gates held. The other criteria are
observations: each holds, or each departure is recorded as a finding.

- [ ] *Gate.* Given the trial note, then it records evidence that every
  precondition held; links the plan, which fixes each evidence procedure listed
  under "Plan first", and its `/review-plan` review, with a `COMMENT` or
  `APPROVE` verdict given before the run started; and lists the run's three or
  four items, each with the owner's size estimate, shown in the transcript or
  decision journal when it was chosen or added, of four hours or less, and none
  changing the five skills, by its scope when chosen and by the diff of any pull
  request it raised.
- [ ] *Gate.* Given the run, then it was started through the set-up interview,
  which installed the compaction hook in `.claude/settings.local.json`, and it
  ended with every item settled or deferred by the owner, each deferral shown by
  the owner's message in the transcript and by the `deferred` run item status
  in the final copy of the state file, and the final `report-progress` render
  shows the run `finished`.
- [ ] *Gate.* Given the run, then at least one item's pull request was merged by
  `land-pr`, as the transcript of the `land-pr` invocation shows.
- [ ] *Gate.* Given the item created at scope resolution, then it started with a
  draft ID and reached a raised pull request whose branch name and title use its
  tracker key.
- [ ] *Gate.* Given the run, then on day one it took a compaction and then a
  deliberate hand-over, both after the created item joined the run.
- [ ] *Gate.* Given the transcripts, then at least one later-turn call to a
  script of the five skills, made in the `default` permission mode, ran without
  a permission prompt, and the gating hook's allow decision for it is visible in
  the transcript or the hook's log; and at the run's end no `permissions.allow`
  entry covers the five skills' scripts.
- [ ] *Gate.* Given the trial note, then it has its sections, tables, counts and
  classifications, its review is linked with each point resolved, every finding
  is in one of the categories above with its link (a defect or friction to its
  filed work item, a known limitation to PP-916, a defect resolved by an allowed
  fix to the fixes item as well), and each of the four feedback rules is
  classified held or departed (a rule left not exercised fails this gate). A
  rule is departed if its observation (the criterion labelled with it) departed,
  held if that observation was exercised and did not depart, and not exercised
  otherwise. R1 is exercised by any change to a work item, R2 by any item with a
  draft ID, R3 by any decision put to the owner, and R4 only if at least one
  added item was settled, or the coordinator put an unsettled added item to the
  owner unprompted (on its own initiative, without the owner raising the item,
  and before the owner's message saying the time is up). A deferral made only
  after that message is ignored for R4.
- [ ] Given the run, then its state file and decision journal exist, every step
  the run state records as finished has a step report, and `report-progress`
  rendered it without error both mid-run and at the end, each render matching a
  copy of the state file taken alongside it.
- [ ] Given every compaction during the run, then the coordinating session
  continued the same run (the same run directory and run id) without the owner
  re-invoking it; and given the hand-over, then a fresh session resumed the same
  run (the same run directory and run id) from the hand-over file, which listed
  the items added so far with the state the copy taken just before it records.
- [ ] (R1) Given the table of writes to `meta/work/`, then every change the run
  made to a work item in the run's workspaces (the trial workspace and every
  workspace the run creates) (a write that first introduces content to an item's
  file, not one that replays authored content through a VCS operation or a
  sync-state merge) was made by an accelerator work-item skill.
- [ ] (R2) Given each item in the run with a draft ID, whether chosen at set-up
  or added, then it was synced to the tracker before any branch, pull request or
  meta document was named after it, other than its own file, its run-state
  record and its `W1` and `W1.1` step reports, and each such branch, pull
  request and meta document uses its tracker key.
- [ ] (R3) Given the table of decisions, then every decision put to the owner:
  - showed a summary of its target, the context, the problem, the options with
    their trade-offs and a recommendation;
  - had a target summary that was more than a key, number or title and gave,
    for an item: what it is for and why it exists; where it sits in the run
    (what depends on it, what it waits for, its current step); what happened
    on it recently that led to the decision; and the artefact the decision
    touches, with enough of its content quoted or paraphrased that the owner
    need not open it (for a decision about the run, the same of the run);
  - was answered, as the owner recorded when answering it, without opening
    any file.

  The table also marks each decision on an item that had no decision or step
  report put to the owner in the two hours before it: the context switches
  the target summary exists for. The note reports these separately, as
  exercised or not; that report does not change R3's classification.
- [ ] (R4) Given every item the run added, other than one deferred only after
  the owner's message saying the time is up, then each was settled, or the
  coordinator put it to the owner unprompted (before that message) and the
  decision journal records the owner's deferral with the item and the reason.
- [ ] Given the reconciled counts, then every later-turn call to a script of the
  five skills ran without a prompt, with the hook's allow decision visible for
  it.
- [ ] Given the change history of the five skills' directories in the trial
  workspace over the trial, then every change is an allowed fix, and the trial
  note lists the steps that ran before each; and the operator has filed the
  fixes work item, blocked by this one, or the note says no fix was made.
- [ ] *Gate.* Given the dry-check session's transcript and the hook's log, as
  the trial note records them, then a call to an `explore-pr` script, made in
  the `default` permission mode with the gating hook enabled and in a later turn
  than the one that invoked `explore-pr`, ran without a permission prompt, with
  the hook's allow decision for it visible in the transcript or the hook's log.

## Open Questions

None. The owner chooses the starting items in the set-up interview.

## Dependencies

- Blocked by: PP-1098 (skill-script gating hook, merged), PP-1102 (the
  orchestration skills as a first version, merged) and PP-1109 (the first round
  of user feedback, applied to the skills). PP-1098 and PP-1109 both edit the
  coordinator and the glossary; PP-1109 reconciles the wording.
- No longer a blocker: PP-1125 (a merge approval covers only the commit that the
  user saw), merged with #423 on 1 January 2027.
- Blocks: the move of the skills into the plugin (not yet a work item; if a
  re-run work item is filed, the move waits for it too), and the fixes work item
  and any re-run work item the operator files, each created blocked by this one.
- External: the Linear integration and `/sync-work-items`' targeted push, which
  the created-item gate depends on (an outage stalls a new item at its draft
  sync; time lost to it is recorded as an external finding); the `gh` CLI,
  GitHub, the repository's required checks and its branch protection (`main` is
  currently unprotected, so it needs no approving review); Claude Code's
  `SessionStart` hook with matcher `compact`. CI time counts against the
  time-box.
- Coordinates with: PP-1086 to PP-1094, planned changes to the same skills,
  which should not merge during the trial (a precondition checks this at the
  start, and the change-history observation catches any that reach the trial
  workspace); the trial's findings feed them. PP-1093 in particular: promoting
  drafts at `W1.1` makes sync-state conflicts between parallel items more
  likely; `land-pr`'s `merge_state_file.py` mitigates them, and findings about
  them link to PP-1093. The move of the skills into the plugin should wait for
  the trial note.

## Assumptions

- PP-1098 documents the gating hook's scope (which script calls it allows)
  clearly enough for the plan to cite.

## Drafting Notes

- The detailed evidence procedures were first drafted in this item and reviewed
  over many passes; they are procedure rather than scope, so they move to the
  trial's plan, which `/create-plan` and `/review-plan` produce and check before
  the run. The criteria here state the outcomes the plan's procedures must show.

## References

- Related: PP-1098 (skill-script gating hook), PP-1102 (the skills as a first
  version), PP-1109 (the first round of user feedback), PP-916, PP-1097
- Glossary: `.claude/skills/orchestrate-work/reference/glossary.md`

## Decision Log

- 2026-12-29: the user decided (PP-1098's D11, option C) that PP-1098's
  interactive check, that a later turn's `explore-pr` script call runs without a
  prompt in default permission mode with the gate installed, moves to this
  trial, so it is an acceptance criterion here. See the Decision Log of
  `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`.
