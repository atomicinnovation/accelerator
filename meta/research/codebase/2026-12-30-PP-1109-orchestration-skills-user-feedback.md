---
type: "codebase-research"
id: "2026-12-30-PP-1109-orchestration-skills-user-feedback"
title: "What the first round of user feedback changes in the orchestration skills"
date: "2026-12-30T03:10:33+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1109"
parent: "work-item:PP-1109"
relates_to: ["codebase-research:2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live"]
topic: "What the first round of user feedback changes in the orchestration skills"
tags: ["research", "codebase", "skills", "orchestration", "work-items", "run-state"]
revision: "406e5cc1"
repository: "accelerator"
last_updated: "2026-12-30T03:10:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What the first round of user feedback changes in the orchestration skills

**Date**: 2026-12-30T03:10:33+00:00
**Author**: Toby Clemson
**Git Commit**: 406e5cc1 (`main@origin`)
**Branch**: jj workspace `orch-feedback` (no bookmark)
**Repository**: accelerator

## Research Question

For PP-1109: which passages of the five orchestration skills must change, and
where do they contradict each other or the item? How do `run_state.py` and
`render_progress.py` model items today, and what does each new concept touch?
What do the skill script gate and the skills' own checks impose? In which order
can the work land so that the skills stay consistent? Does the item cover four
lessons from the current run?

This document does not repeat the item. It covers what the item does not say.

## Summary

- **One mapping in the item cannot be done today.** `/update-work-item` edits
  frontmatter only. It cannot apply `W3`'s or `W4`'s changes, tick a criterion
  at `W11`, or move a criterion to a follow-up. `W3` and `W4` already have a
  skill that edits the body. `W11` has none. This needs the user (Q1).
- **The scripts need less than the item suggests, but two dispatch cases are
  wrong for `deferred`.** Most `deferred` behaviour already holds, by accident
  of the status sets. Two cases do not: a stacked item is released by a
  deferred base that has a pull request, and the wait of a deferred item still
  prints and can make the item `ready` again.
- **"Closed for this run" must not replace "settled" in dispatch.** Dependents
  are released by *settled*. A deferred item is closed and releases nothing.
- **Marking the follow-up `blocked` at once stops its own `W1.1`.** The tick
  dispatches only `ready` and `landed` items.
- **A deferred added item has no route to the default branch.** Its file would
  land only through a pull request that the deferral means it never raises (Q3).
- **The gate prompts for JSON objects and lists.** One plain value per call
  runs unprompted. That decides the form of the new commands.
- **No document test or size limit covers these skills.** The checks are
  ruff over the scripts, the hand-run pytest suites, and reading.
- **Five phases** keep the skills consistent; see "Phase order".

## File names used below

Paths are relative to `.claude/skills/`. Permalink base:
`https://github.com/atomicinnovation/accelerator/blob/406e5cc1/.claude/skills/`.

| Short name | File |
|---|---|
| `OW` | `orchestrate-work/SKILL.md` |
| `glossary`, `scheduling`, `briefs`, `involvement`, `set-up`, `recovery`, `journal-pr`, `contributing` | `orchestrate-work/reference/` (`involvement-levels.md`, `set-up-interview.md`, `recovery-and-hand-over.md`, the rest by name) |
| `hand-over` | `orchestrate-work/templates/hand-over.md` |
| `AWI` | `advance-work-item/SKILL.md` |
| `steps` | `advance-work-item/reference/steps.md` |
| `questions`, `answers`, `step-report` | `advance-work-item/templates/` |
| `LP`, `RP`, `CDJ` | `land-pr/`, `report-progress/`, `create-decision-journal/` `SKILL.md` |

## Passages to change

### R1. Work-item skills only

| Passage | Today | Change |
|---|---|---|
| `OW:295-316` | Section 7 has no work-item rule. | Add the rule: every change goes through a named skill; `meta/work/` is never edited by hand. |
| `briefs:8-14` | "Every step brief" carries the run-state line only. | Add the rule. `briefs:16-26` ("Every brief ends with") is the only text *every* brief carries: scope, wait-check, diagnosis and journal briefs do not carry lines 8-14. |
| `briefs:117-128` | Diagnosis brief. | Inherits the rule through the common ending. |
| `steps:10`, `:27-30` | `W1` names `/create-work-item` in the table only. | Name it in the prose; see R2. |
| `steps:11`, `:32-38` | `W2` names `/refine-work-item` in the table only. | Name it in the prose for splits and follow-ups. |
| `steps:12`, `:40`; `AWI:150-152` | `W3`'s agreed changes: "as the skill describes". | Name the skill that applies them (Q1). |
| `steps:13`, `:42-50` | `W4` fixes findings; no skill named for the edit. The `ready` status already names `/update-work-item`. | Name the skill for the fixes (Q1). |
| `steps:20`, `:69-71` | `W11` maps ticks and `done` to `/update-work-item`. | The `done` part holds; ticks do not (Q1). |
| `steps:22`, `:73-74` | `W13` runs `/sync-work-items`, with no target. | Say `--target <work_item>`; see "Traps". |
| `steps:23`, `:76-78` | "Set the item's status `done`". | Say *run item status*, through `run_state.py`. |
| `scheduling:96-97` | "Split it at `W2`". | Name `/refine-work-item`. |
| `scheduling:112-114` | "Mark the follow-up `blocked` … `ready`". | Name both `run_state.py` and `/update-work-item`, and who runs each; see contradiction 3. |
| `scheduling:118-121` | "propose a new item … add the item to the run". | Name `/create-work-item`, as step `W1` in a subagent. |
| `scheduling:19-21` | "create them only once the user agrees, as step `W1`". | Name `/create-work-item`. |
| `OW:149-152` | Tick step 3 sets the item `ready`. | For a follow-up, both records change. |
| `AWI:173-176` | "`done` only at `W14`". | Say run item status. |
| `AWI:194-205` | Rules. | Add the rule for the subagent that loads the skill. |

`LP:122-125` and `LP:159-161` fix findings in the item workspace. A finding
about the item's own file is a work-item change, so these two need the rule too;
the brief's line covers it.

### R2. Tracker key before anything is named after the item

| Passage | Change |
|---|---|
| `steps:8-23` | Add the `W1.1` row after `W1`; `W1`'s "Next" (`:10`) becomes `W1.1` for a draft. |
| `steps:27-30` | Replace `items/<id>/created_as` with `items/<key>/work_item`. This is the only `created_as` in the five skills. |
| `steps:35-37` | Follow-ups are returned "in the step report"; see contradiction 5. |
| `scheduling:23-29` | Give each item a record key; an in-scope draft gets a run-local key and `W1.1` first. |
| `scheduling:46-61` | The record example: add `work_item`, `added`, and say that `depends_on` and `stacked_on` hold record keys. |
| `scheduling:63-67` | "preparation steps (`W1`–`W4`)": list the explicit set. |
| `scheduling:69-88` | Step plan: add `W1.1`. |
| `OW:203-205` | Dispatch list `W1`–`W11`, `W13`, `W14`: name `W1.1`. |
| `OW:220-227` | Result table: `W1`/`W1.1` results, `blocked` for an unreachable tracker. |
| `OW:302-303` | "Push only an item's own branch": no branch before `W1.1` ends. |
| `glossary:79-85` | Item, record key, `W1.1` in the Step entry (it says `W1` to `W14`). |
| `glossary:98-102` | Item workspace: named after the record key. |
| `glossary:31` | The events log's subject is the record key. |
| `AWI:51`, `:60-66` | `{item}` serves as path key *and* item name. Split it: `{item}` for the record key, a new `{work item}` for the ID. |
| `AWI:81-85` | `next` is `{step}`: no change, `W1.1` passes. |
| `AWI:92-104` | "named for the item": name after the record key; for a split-off item, bring its file from the parent's workspace. |
| `AWI:108-111` | "Invoke the skill … with the item": pass the work-item ID. |
| `briefs:34`, `:51`, `:66`, `:124` | `Item: <id>`: add `Work item: <work_item>`. For a split-off item's `W1.1`, add the draft file's path. |
| `briefs:97-102` | Large scope: return ID and whether it is a draft. |
| `questions:1`, `answers:1`, `step-report:1` | `{item id}` in the headings: the work-item ID. |
| `LP:100-102` | `L1`: refuse a `draft-` ID; pass the work-item ID to `/raise-pr`, which names the branch and title from it (`raise-pr/SKILL.md:47-55`, `:107-116`). |
| `set-up:96` | `involvement.items` is keyed by `<id>`: the record key. |
| `CDJ:62` | `relates_to` names each item in scope: leave drafts out until they have a tracker key. Promotion runs in another workspace, so it never rewrites the journal. |

No passage in the five skills names an item's branch today. `/raise-pr` does it
at `L1`. The new `W1.1` text should use `/raise-pr`'s form (`<ID>-<slug>`), so
that `L1` adopts the branch. "No branch is named before `W1.1` ends" means a
detached worktree in git and an unnamed change in jj.

### R3. Decision framing

| Passage | Change |
|---|---|
| `glossary:151-154` | The one definition: five elements, four-part target summary for an item, its form for the run, a worked example. |
| `glossary:137-139` | Questions file: refer to the entry. |
| `OW:119-125` | Refer; keep "never a discrete-option prompt tool" and the journalling. |
| `OW:225`, `:224`, `:239-241`, `:261`, `:264` | Questions from a subagent, checkpoints, approvals, "ask the user to merge", a closed pull request: each asks the user to decide, so each refers to the protocol. `:224` now shows only "the step's one-line summary and the paths", which the item says is not enough. |
| `OW:187-192` | The changed-settings decision: refer. |
| `set-up:3-7` | Refer. "Group related topics into one message" stays. |
| `involvement:117-131` | Live mode and fallback: refer. |
| `AWI:68-77` | Live mode restates the elements: refer. |
| `AWI:156-163` | The questions file restates them: refer to the entry and the template. |
| `LP:88-96` | Refer. |
| `briefs` | Restate the protocol. Only briefs whose subagent can ask need it: a step, a live session, landing. |
| `questions:8-20` | Fields: target summary (four prompts), context, problem, options, recommendation, other information. |

**False positives of the item's search.** `CDJ:73-76` and the journal template
(`decision-journal.md:32-38`) list options with trade-offs, a decision and a
reason. That is the shape of a *record*, not of a question, and the item puts
the template out of scope. The plan should record this reading.
`scheduling:41-43` and `set-up:20-89` name what to recommend per topic, which is
content and not the protocol.

**Where the coordinator gets the target summary.** The coordinator keeps little
context (`OW:60-83`). For an item question, the subagent writes the summary in
the questions file. For the coordinator's own decisions (approval, merge,
deferral), the four parts need: the title and purpose, the dependents and step
(state file), recent events (events log) and the artefact. Purpose is not in the
state file. Either the record gains a one-line purpose, or the last result
block's step supplies it. The first is cheap: a `purpose` string set when the
item joins. This is an implementation choice for the plan.

### R4. Finish what the run adds

| Passage | Change |
|---|---|
| `scheduling:19-29` | Agreed new items join the scope and graph, recorded as added; a declined one does not. |
| `scheduling:90-114` | Long external waits: wait or defer, put to the user; name the commands. |
| `scheduling:116-121` | Same as line 19-29, with the command. |
| `steps:32-38` | A split-off item joins the scope and graph. |
| `steps:76-78` | "unless … an open wait cites a path": also a deferred item. |
| `glossary:10-12` | "to the last item landed" contradicts deferral: the run ends when it is finished. |
| `glossary:54-57` | Hand-over carries the obligation. |
| `glossary:61`, `:79` | Scope grows; "one work item in the scope" includes added ones. |
| `glossary:88-97` | Add `deferred`; add "closed for this run" beside "Settled". |
| `glossary:183-188` | Waits register, follow-up item. |
| `glossary:189-194` | "finished — every item is settled". |
| `OW:140-142`, `:149-152`, `:226` | Waits: a wait that cannot end in the run goes to the user. |
| `OW:158-159` | "halted or finished": finished only by the new meaning. |
| `OW:227` | `failed` twice asks the user: answer or defer. |
| `OW:289-291` | Flow state wording. |
| `OW:327-335` | "what was split off, what waits remain" is the clearest breach: the run closes with waits open. Replace with the added items and their outcome or deferral. |
| `hand-over:16-24` | Add a section "Items added during the run", with state and deferral, and the obligation. |
| `recovery:77-85` | Step 2 fills that section. `recovery:21-30` reads it. |
| `recovery:61-66` | Quiet moments: no change. |
| `RP:3-7`, `:52-59` | Added group, "deferred" mark, `finished`. |
| `CDJ:68-80` | A deferral is an ordinary entry; the closing entry lists added items. |

## Contradictions between passages, and with the item

1. **`/update-work-item` cannot make the changes the item maps to it.** Every
   write is `accelerator work update`, which "only ever touches frontmatter"
   (`skills/work/update-work-item/SKILL.md`, Step 5). Its only body edits are
   the four label lines and the H1. See lesson 1.
2. **`/refine-work-item` cannot move the long-wait criterion.** Decompose never
   touches the parent's existing Requirements (`SKILL.md:492-493`). Sharpen
   keeps every testable criterion byte for byte (`:386-387`). The parent
   therefore keeps the criterion that needs the wait, and `W11` cannot set it
   `done` (`steps:69-71`). The item requires the parent to be settled in the
   run. *Settled* needs only `landed`, so the run can finish, but the parent's
   work-item status stays open. Covered by the options in Q1.
3. **A follow-up marked `blocked` never reaches `W1.1`.** `scheduling:112` marks
   it at once; `DISPATCHABLE` holds only `ready` and `landed`
   (`run_state.py:46`, `:239-244`). Order: `W1.1` first, then `blocked`. The
   item's text does not order the two.
4. **No one is assigned the follow-up's work-item status.** The coordinator
   loads no workflow skill (`OW:73-76`) and a subagent runs a step of one item.
   The least change: the parent's `W2` sets `blocked` in the frontmatter with
   `/update-work-item` right after the split, so `W1.1` pushes it. The
   coordinator sets the run item status after `W1.1`. When the wait ends, the
   coordinator sets the run item status `ready`, and the brief of the
   follow-up's next step tells the subagent to set the work-item status first.
5. **The coordinator cannot see what `W2` returns.** `steps:35-37` puts the
   trigger, unblocker and date in the step report; `OW:70-72` forbids the
   coordinator to read it. The `wrote:` line can name the draft file, whose name
   starts with the draft ID. The rest must come through a file the coordinator
   may read, such as the questions file that already carried the `scope`
   question.
6. **A step may write only its own item's record** (`OW:178`, `briefs:11-14`).
   The script checks only the `items/` prefix (`run_state.py:274-275`). So the
   coordinator, not the parent's `W2`, creates the split-off item's record and
   sets its `work_item`.
7. **`OW:208-209` against `scheduling:63-67` and `glossary:97`.** The first says
   dependents of a landed item wait until it is `done`; the others release them
   at `landed`. The script does both: `landed` releases in that tick, then
   `running` at `W13` holds again. Correct `OW:208-209` to "settled".
8. **`W13`'s changes have no route to the default branch.** The item's pull
   request has merged, no other push is allowed (`OW:302-303`), and `W14`
   removes the workspace. This is an existing fault. It belongs to Q2.
9. **"A dependent of it is not dispatchable" against "released regardless of
   dependencies".** Today a dependent of a deferred item is dispatched at `W4`.
   See Q4.
10. **The parent's file keeps a draft ID.** `/refine-work-item` links the
    new child by its draft ID in the parent's file. Promotion rewrites
    references only in the workspace it runs in, and the item puts it in the
    split-off item's workspace. The parent keeps `draft-…`. The resolver accepts
    it through `aliases`, so this is untidy and not broken. No pull request,
    branch or document is *named* after the draft, so it does not breach R2.

## How the scripts model a run today

### `run_state.py`

- An item is a free-form object under `items/<key>`. Nothing lists the statuses
  or validates a key or a field (`:85-109`). `deferred`, `added` and
  `work_item` can already be stored.
- `SETTLED = {"landed", "done"}` (`:45`) decides only whether a dependency
  releases (`:253`). `DISPATCHABLE = {"ready", "landed"}` (`:46`) decides
  whether an item runs (`:241`). `landed` is there for `W13` and `W14`.
- Preparation is `PREPARATION_STEPS = 4` with `W(\d+)(?:\.\d+)?` (`:47`,
  `:265-267`). `W1.1` passes today, and so do `W0` and `W2.7`.
- A dependency not in the run is ignored (`:251-252`).
- A stacked item is released by its base's `pr` alone (`:255-260`).
- Waits are printed without a look at their item (`:172-178`).
- `plan_tick` reads `item["status"]` directly (`:160`, `:241`).
- The running count and budget need no change.

### `render_progress.py`

- Its own `SETTLED` tuple (`:21`) decides open items (`:77`) and the `settled:`
  line (`:133`). Any status outside it is open.
- `IN_HAND` (`:22`) and `_trouble` (`:90-113`) do not know `deferred`: a run
  with one deferred item reports `halted ()`.
- `BOARD_COLUMNS` (`:23-32`) needs `deferred`. An unknown status already gets
  a column of its own (`:169-171`), so nothing breaks before that.
- The item's name is its record key in five places: `item_line` (`:117`),
  `_trouble` (`:98-112`), `settled:` (`:134`, `:148`), `_wait_line` (`:160`) and
  the board card (`:175`). All five must show `work_item`. Event matching
  (`:141`) must stay on the record key.

### Behaviour checked by calling `plan_tick` and `flow_state`

| Case | Today | Wanted |
|---|---|---|
| Deferred item with a next step | not dispatched | same |
| Dependent of a deferred item, at `W5` | held | same |
| Dependent of a deferred item, at `W4` | **dispatched** | Q4 |
| Item stacked on a deferred base that has a `pr`, at `W5` | **dispatched** | held |
| Wait on a deferred item | **`check w`** | silent, or the wait removed |
| `depends_on` holding a tracker key for an item recorded as `new-1` | **dispatched** | see "Traps" |
| Landed item at `W5` | dispatched | only `W13`/`W14` make sense |
| Only item is `deferred` | `halted ()` | `finished` |
| Record without `status` | `KeyError` in both scripts | see "Traps" |

### What each concept touches

- **`work_item`.** `run_state.py`: no logic. Its tests pin the invariant: a set
  of `items/new-1/work_item` leaves key, dependents, waits and events as they
  were. `render_progress.py`: one display-name helper, used in the five places.
  An absent value falls back to the record key.
- **Added flag.** `run_state.py`: no logic; a test that an added item with
  dependencies dispatches like any other. `render_progress.py`: an added group.
  An absent value means not added. The item says each added item is listed
  "with its state"; an open added item should keep its normal line as well, or
  its needs and blockers are lost.
- **`deferred`.** `run_state.py`: the stacking exception must also require that
  the base is not deferred, and `plan_tick` should skip waits of deferred items.
  `render_progress.py`: closed for the flow state, its own mark, not in
  `settled:`, a board column.
- **Explicit preparation set.** Replace the constant and regular expression
  with the five steps. A test of `W1.1` alone passes before the change; the
  failing test is `W0` or `W2.7`, which must no longer be released.
- **Closed predicate.** Two functions, not one: *settled* releases dependents
  and *closed for this run* is settled or deferred. Its natural uses in
  `run_state.py` are the wait filter and the dispatch guard: a closed item runs
  nothing but `W13` and `W14` of a landed one. That guard is also what lets
  dispatch and the flow state "agree" for `landed`, which is both closed and
  dispatchable. Do not apply the wait filter to every closed item: a landed
  item may still carry a wait.

The tests that already pass before the change (deferred not dispatched, `W5`
dependent held, `W1.1` released) are pins, not red tests. The plan should say
so, because the project requires a failing test for each production change.

### Where the shared predicate lives

Recommended: a new module `orchestrate-work/scripts/item_status.py` holding the
settled set and both functions, imported by the two scripts. The alternative is
to import `run_state` from `render_progress.py`, which also loads its argument
parser and `now.py`. Either way `render_progress.py` must add the sibling's
`scripts/` folder to `sys.path` from its own resolved `__file__`, never from an
argument (root `CLAUDE.md`, "Skill scripts run unprompted"). In-folder precedent:
`explore-pr/scripts/build.py:40`. No script imports from a *sibling* skill yet.
`report-progress/tests/conftest.py` adds only its own folder, so the script must
do the path work itself; that is also the real run's path. `report-progress`
already depends on `orchestrate-work` for `run_state.py` (`RP:14`, `:23`).

### Old run-state files

An old file has no `work_item`, `added` or `deferred`; the two fallbacks above
are all it needs. `created_as` could exist only in a run that created an item.
No run has happened yet (PP-1103 is the first), and the item wants no
`created_as` left, so reading it is not worth code. An old run's items keep
their keys, which are tracker keys.

## Traps for the plan

- **Record keys in `depends_on`.** A dependency given by tracker key when the
  record key is `new-1` counts as outside the run, and the dependent is
  dispatched too early with no message. `scheduling` must say that dependencies
  hold record keys. Whether the script should also match `work_item` is a
  choice; the prose rule satisfies the item.
- **A half-made record breaks the tick and the report.** Both need `status`.
  When a record is made field by field, set `status` first, and with a value
  that does not dispatch (`paused`) until the record is complete. Or set the
  whole record in one call; see the gate section for the cost.
- **`W13` must name its target.** An untargeted `/sync-work-items` promotes
  every draft in the workspace, reconciles the whole corpus and moves the
  record's top-level `timestamp`. When two branches have both done that,
  `merge_state_file.py` reports `conflict: timestamp` and writes nothing, as I
  confirmed with three small files. Targeted runs leave `timestamp` alone
  (`cli/work-adapters/src/sync/baseline_store.rs:253-257`, `:283-285`).
- **`merge_state_file.py` writes indented JSON** (`:92`). The tracker's file is
  one compact line, so its first use rewrites the whole file.
- **A split-off item's file must move between workspaces.** In jj the parent's
  working copy records it automatically, so "not on the parent's branch" needs
  an explicit step: move the file out before the parent's `W2` commit.
- **`W1.1`'s exits.** A targeted run that cannot reach the tracker exits 70 and
  wrote nothing, so a retry is clean: `blocked`. Exit 71 `remote-may-exist` may
  have created the issue: `needs-user`, never a plain retry
  (`skills/work/sync-work-items/SKILL.md:762-783`).
- **The tracker wait.** The checker "changes nothing" (`briefs:107-115`), so
  the wait's condition must say how to test the tracker without a sync.
- **Closing with `W13` and `W14` open.** A landed item makes the run finished
  while the tick still dispatches its `W13`. `OW:329` then closes the run. The
  item accepts this. The text should let steps already dispatched return first.
- **A landed item that fails `W13`** becomes `failed`, stops being settled, and
  reopens the run. Deferring it would hold its dependents, although its change
  is on the default branch. Set it back to `landed` instead.

## What the gate and the checks impose

- The gate (`.claude/hooks/skill_script_gate.py`) allows a command only when it
  is plain: none of `` ; | & $ ` > < ( ) { } \ * ? [ ] ~ # ^ `` or a newline,
  anywhere, quoted or not (`SHELL_SYNTAX`). I ran the new commands through it:

  | Command | Gate |
  |---|---|
  | `set RUN items/new-1/work_item PP-1200` | allowed |
  | `set RUN items/new-1/added true` | allowed |
  | `set RUN items/new-1/status deferred`, or `'"deferred"'` | allowed |
  | `event RUN new-1 "W1.1 done: synced to PP-1200"` | allowed |
  | `unset RUN waits/w1 --as coordinator` | allowed |
  | `set RUN items/new-1 '{…}'`, `…/depends_on '["PP-1"]'`, `set RUN waits/w1 '{…}'` | prompts |

  A command that prompts still runs unprompted in a turn that invoked the
  skill, through `allowed-tools`. So: flags, `work_item` and `deferred` are one
  plain `set` each, and records, dependencies and waits are written in a tick
  (`OW:165-174` already advises this). No new `run_state.py` command is needed.
- A script must sit directly in a skill's `scripts/`, `bin/` or `tools/` folder
  to be allowed. The gate judges only the command, so an imported module needs
  nothing.
- Any new or moved command form must match the skill's `allowed-tools`
  (`contributing:3-9`). `set` is covered already.
- PP-1098's text (`OW:170-174`, `glossary:179-182`, `set-up:38-41`) stays.
- **Document tests and size limits: none.** No file in `tests/`, `tasks/`,
  `.github/` or `mise.toml` names the five skills. `mise run check` covers them
  only through ruff (every rule, line length 80) over the Python. Pyrefly checks
  `tasks/` only.
- The script tests run by hand (`contributing:24-30`). They, `land-pr`'s and the
  gate's pass today: 484 tests in 39.91 s.
- Limits that exist by documentation only: a result block has at most ten lines
  (`OW:70`), and Claude Code advises under 500 lines per `SKILL.md` and
  re-attaches only the first 5,000 tokens of a skill after a compaction
  ([skills documentation](https://code.claude.com/docs/en/skills)). `OW` is 337
  lines and 17,866 bytes, so roughly 4,500 tokens before its injected context.
  Its last section is "Finishing the run", which this item changes. Put new
  detail in `reference/`, and keep `OW`'s growth near zero.
- `contributing:17-18`: a term enters the glossary before any other file uses
  it. Prose wraps at 80 columns; tables and commands already exceed it.

## The four lessons

### 1. No skill ticks a criterion: the item needs a user decision (Q1)

The item covers the area but maps it to a skill that cannot do it.

| Change | What can make it today |
|---|---|
| `W3` agreed changes | `/stress-test-work-item` itself, but only Acceptance Criteria, Dependencies, Assumptions and Technical Notes (`SKILL.md:164-170`) |
| `W4` fixes | `/review-work-item` itself, any body section (`:478-483`) |
| `ready`, `blocked`, `done` status | `/update-work-item` |
| `W11` ticks | nothing by design. `/review-work-item`'s fix step was used in this run. `/create-work-item` on an existing item can rewrite the body, after a full pass |
| Moving a criterion to a follow-up | as for ticks |

The core skills are out of the item's scope, so a tick operation needs a new
item. The corrected mapping for `W3` and `W4` needs an edit to PP-1109's
requirement and first criterion.

### 2. `/review-plan` marks no plan ready: not covered, needs a new item

The plan template lists `ready`, but `/review-plan` changes only the review
document, `/implement-plan` does not read the plan's status, and
`/validate-plan` sets `done` on a pass (`:200-202`). Nothing in the pipeline
depends on it: `steps:17` asks only for the verdict. PP-1109 is about work-item
status, so this is outside it, and it is a core-skill change. PP-1089
(autonomous mode for the review skills, a draft) touches the same skill and does
not mention status.

### 3. The sync record breaks every other pull request: a user decision (Q2)

The item knows of the conflict and accepts it: its Dependencies name
`merge_state_file.py` as the mitigation until PP-1093. Its requirement says the
promotion commit goes on the item's branch, and defines that as the move of the
item's file. It does not say whether `last-sync.json` goes with it. The current
run's practice (record kept out, one batch pull request) therefore fits the
requirement's words but not the stated mitigation.

- The mitigation is correct for targeted runs, but the forge still shows each
  other pull request as in conflict after every merge. Each needs `/land-pr
  update` and a new CI run.
- Leaving the record out has a cost. An item with no baseline entry counts as
  synced only while both sides agree; after any edit it is a *conflict*
  (`cli/work/src/sync/classify.rs`, `recover`). `main` is in that state for
  PP-1109 now. So the practice needs the saved record and a prompt batch.
- The same batch pull request would give `W13` its missing route
  (contradiction 8).

### 4. Pull requests that conflict in meaning: not covered, needs a new item

`main`'s rule set has `strict_required_status_checks_policy: false`, so GitHub
never reports `BEHIND` and `watch_pr.py:369` never fires here. A pull request
whose checks ran on an older base merges at once. Nothing in the five skills
looks at what merged since. PP-1014 records that there is no merge queue and
that pull requests need not be up to date. The run could still protect itself
in `land-pr`: update and re-check an item's pull request when another of the
run's items merged after its last CI run and the two overlap. That is a new
rule with a CI cost, so it is a new item for the user to accept.

## Phase order

Each phase is one or more commits, ends with the script tests and `mise run
check`, and leaves no term used before the glossary has it.

1. **Closed, deferred and added in the scripts.** `item_status.py`, the
   stacking and wait fixes, the report's added group and deferred mark, the
   board column. Glossary: `deferred`, closed for this run, added item,
   deferral, finished, and the Run entry (`glossary:10`). `RP`. No instruction
   defers anything yet, so old behaviour holds.
2. **Tracker key first.** `work_item` in the report, the explicit preparation
   set; `W1.1` through `steps`, `scheduling`, `OW`, `briefs`, `AWI`, the
   templates and `LP`'s `L1`; glossary: draft ID, draft sync, record key,
   `work_item`. All in one phase, because a half-renamed key misleads.
3. **Decision framing.** After phase 2, because the target summary uses the
   `work_item` attribute, and before phase 4, because deferral is put to the
   user through the protocol. Includes the worked example and its test with a
   fresh subagent.
4. **Finish what the run adds.** Scope, new work, `W2`, long waits, deferral
   with dependents, hand-over, "Finishing the run", the journal. Depends on 1 to
   3 and on Q3.
5. **Work-item skills only, then the search.** The rule in `OW` section 7, the
   briefs and `AWI`; the corrected mapping; the item's full term search over the
   finished text. Last, because it must also cover the passages phases 2 and 4
   add, and because Q1 may bring a new item that must land first. Phases 2 and 4
   name the skills in the text they write.

The item's drafting note suggests the order in which the rules are listed. That
order would name `W1.1` in rule 1 before it exists, and would do the search
before most of the new text. The largest rule is still near the end.

Phases 1 to 3 need no answer from the user, except Q4 for one test in phase 1.

## Code References

- `.claude/skills/orchestrate-work/scripts/run_state.py:45-47` - status sets and
  the preparation constant
- `.claude/skills/orchestrate-work/scripts/run_state.py:157-181` - the tick plan
- `.claude/skills/orchestrate-work/scripts/run_state.py:239-267` - dispatch,
  release and preparation
- `.claude/skills/orchestrate-work/tests/test_run_state.py:252-380` - dispatch
  tests to extend
- `.claude/skills/report-progress/scripts/render_progress.py:21-33`, `:73-165` -
  statuses, flow state, summary
- `.claude/skills/report-progress/tests/test_render_progress.py:133-154` -
  finished and settled tests
- `.claude/skills/land-pr/scripts/merge_state_file.py:40-56`, `:92` - scalar
  conflicts and indented output
- `.claude/hooks/skill_script_gate.py:10`, `:117-129` - plain commands only
- `skills/work/update-work-item/SKILL.md` Step 5 - frontmatter only
- `cli/work/src/sync/classify.rs` `recover` - an item with no baseline

## Historical Context

- `meta/reviews/prs/367-review-1.md` - the first version's review. It already
  noted the bare status strings repeated across scripts, the three copies of
  the `script` fixture, and that no CI lane runs these tests.
- `meta/reviews/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration-review-2.md` -
  the item's review, verdict `COMMENT`.
- `meta/decisions/ADR-0070-tracker-owned-work-item-identity.md` - drafts,
  promotion and aliases.
- `meta/work/PP-1093-merge-helper-for-machine-managed-sync-state-files.md` - the sync-record merge helper, a draft; its open
  question notes that GitHub never runs a custom merge driver.

## Related Research

- `meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`

## Open Questions

For the user, with options and a recommendation each, in
`~/.local/share/accelerator/coordinator/skill-design/orchestration-feedback-questions.md`:

- **Q1.** Which skill makes `W3`, `W4` and `W11`'s body changes?
- **Q2.** Does the tracker's sync record travel in an item's pull request?
- **Q3.** How does a deferred added item's file reach the default branch?
- **Q4.** May a dependent of a deferred item still run its preparation steps?
- **Q5.** Should lessons 2 and 4 become new work items?
