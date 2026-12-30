---
type: "plan"
id: "2026-12-30-PP-1109-apply-user-feedback-to-the-orchestration-skills"
title: "Apply the First Round of User Feedback to the Orchestration Skills Implementation Plan"
date: "2026-12-30T03:19:37+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1109"
parent: "work-item:PP-1109"
derived_from: ["codebase-research:2026-12-30-PP-1109-orchestration-skills-user-feedback"]
tags: ["skills", "orchestration", "work-items", "run-state"]
revision: "a6464a40df289231cdbed9344c0ad6ef8029b958"
repository: "accelerator"
last_updated: "2026-12-30T10:48:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Apply the First Round of User Feedback to the Orchestration Skills Implementation Plan

## Overview

This plan builds the owner's four rules into the five orchestration skills:

1. a run changes work items only through the work-item skills;
2. a draft gets its tracker key before anything is named after it;
3. every decision reaches the user with the same complete framing;
4. a run finishes what it adds, unless the user defers it.

It has seven phases. Phase 7 waits for PP-1115, which gives the work-item skills
the abilities it names.

## Current State Analysis

The research document lists every passage to change, by file and line, in its
tables R1 to R4. This plan does not repeat those tables: each phase names the
rows it covers and gives the wording or the design that the rows leave open.
Short file names (`OW`, `glossary`, `steps`, `LP` and the rest) are the
research's, and line numbers are those of `406e5cc1`.

- `run_state.py` stores any field and any status, so `work_item`, `added` and
  `deferred` need no new command. Three dispatch cases are wrong for the new
  rules: an item stacked on a deferred base that has a pull request is
  released, the wait of a deferred item still prints, and a landed item is
  dispatched at a step before landing.
- `render_progress.py` keeps its own settled set and names items by their
  record key in five places.
- No CI lane runs the skills' script tests. `mise run check` covers these
  skills only through ruff over the Python files.
- `OW` is 337 lines and 17,866 bytes. Every tick and every resume loads it
  whole, so its size is a cost the run pays again and again.
- The skill script gate allows a `run_state.py` call without a prompt only
  when the command holds no `{`, `[` or other shell syntax.

The script code and tests in Phases 1 and 2 were tried in a scratch copy. Each
test marked *red* failed before the change; all passed after it, together with
the existing tests and ruff.

## Desired End State

- The five skills satisfy every acceptance criterion of PP-1109, read as
  "Readings of the item" below says.
- The two scripts share one definition of "closed for this run".
- An old run-state file, with none of the new fields, gives the same tick and
  the same report as before. The one difference is intended: a landed item
  whose `next` is a step before landing is no longer dispatched.
- The item's full term search finds no passage of the kinds (a) to (d).

### Key Discoveries

- *Settled* releases dependents; *closed for this run* finishes the run. They
  differ for a deferred item, so they are two functions.
- `scope` is passed back at every involvement level
  (`involvement-levels.md:48-54`). So a `W2` split always goes through a
  questions file, which the coordinator may read. That file can carry the
  follow-up's trigger, unblocker and date.
- `/sync-work-items` with `--push-only` is documented as never writing a local
  file, which does not fit a promotion. A plain `--target <draft id>` is a push
  for a draft, because no remote side exists yet.
- `accelerator work sync --preview` reads the tracker and changes no work
  item. It can therefore test whether the tracker is reachable.
- `/create-work-item` offers to push when a tracker is configured. `W1` must
  decline, or there are two ways to get a key.
- ruff's `E402` allows an import after `sys.path.insert(…)`, but not after an
  assignment. The path must be built inside the call.

## Decisions and Open Questions

### Decided

- **2026-12-30, Q4, decided by the coordinator: yes.** A dependent of a
  deferred item may still run its preparation steps, because the item releases
  preparation regardless of dependencies. "Not dispatchable" in the third
  acceptance criterion then means its steps after preparation (`W5` onwards).
- **2026-12-30 06:26 UTC, Q1, the user decided: option 1**, "but further, allow
  stress-test-work-item to change any part of the work item". W3's changes are
  made by `/stress-test-work-item` and W4's fixes by `/review-work-item`. Ticks
  and moved criteria go through `/update-work-item`, as do the statuses. PP-1115
  gives the two skills these abilities, and blocks Phase 7, which builds this.
- **2026-12-30 06:35 UTC, Q2, the user decided: option 3.** The sync record gets
  one entry per line, through a change to the CLI in an item of its own. The
  skills keep committing the record in an item's pull request, and
  `merge_state_file.py` stays the mitigation until then. Nothing changes in this
  plan.
- **2026-12-30 06:38 UTC, Q3, the user decided: option 1.** Before an item is
  marked deferred, a small pull request with only its work item file is raised
  and merged. Phase 6 builds this.

### Open, planned on the recommendation

The questions are in
`~/.local/share/accelerator/coordinator/skill-design/orchestration-feedback-questions.md`.

| Question | Planned on | Places | What changes if the answer differs |
|---|---|---|---|
| **Q5** Do two more lessons become items? | Option 2 | None | Nothing changes in this plan. |

## Readings of the Item

These readings keep the item's intent with the smallest change. None needs a
changed criterion beyond the mapping that Q1 corrects.

- **Record keys.** "An item that joins with a tracker key uses it" covers every
  existing item with a confirmed ID, including a number under a pattern without
  a tracker. An item the run creates or splits off always gets a run-local key.
  Numbers are allocated from one workspace's files, so two items split off in
  parallel can take the same number, and the second record would replace the
  first.
- **Workspace names.** The workspace of a run-local key is named
  `<run id>-<key>`, as the journal workspace is, because `new-1` exists in
  every run. It is still named after the record key.
- **"Dispatch and the finished flow state agree on closed".** A closed item
  gets no step, except `W13` and `W14` of a landed one.
- **A journal entry is a record, not a question.** `CDJ` step 2 and the journal
  template list options with trade-offs. They stay, and are the known
  exceptions to the search's part (c).
- **The follow-up's two statuses.** The parent's `W2` sets its work-item status
  `blocked`, so that `W1.1` pushes it. `W1.1` sets its run item status
  `blocked` when it ends, because a blocked item would never reach `W1.1`.
- **The criterion that needs the wait.** `/refine-work-item` cannot move it off
  the parent. `/update-work-item` does, once PP-1115 has landed (Phase 7).
- **`OW:208-209`.** "Wait until it is `done`" is what happens once `W13` is
  running, since `running` is not settled. The text gains the missing case:
  the tick that finds an item `landed` releases its dependents.
- **A parent's list of children keeps the draft ID** when a split-off item is
  promoted in its own workspace. The alias still resolves, and nothing is named
  after the draft, so the plan accepts it.

## What We're NOT Doing

- No change to a core work-item skill, to the CLI, to the result block's format
  or to `create-decision-journal`'s template.
- No new work item. PP-1109 itself changes only to agree with the answer to Q1.
- No change to PP-1098's gating text (`OW:165-174`, `glossary:179-182`,
  `set-up:35-41`).
- No change to `LP`'s `L3` (`LP:106-118`), which PP-1087 changes. See "Working
  with PP-1087".
- No validation of statuses or keys, no migration of old run-state files and no
  reading of `created_as`. (The plan also ruled out new `run_state.py` commands;
  D53 and D54 add two.)
- No route for `W13`'s result to `main`. This fault exists today, and the answer
  to Q2 does not cover it.
- No purpose field on the record: a subagent gathers a target summary that the
  coordinator lacks (Phase 3).
- No CI lane for the skills' tests.

## Implementation Approach

The order is the research's, with its fourth and fifth phases each split so
that an open question holds up as little as possible. The deferred item's file
(Q3) and the text-changing skills (Q1) are in Phases 6 and 7.

Each phase is one commit, leaves the skills consistent, and can merge once the
phases before it have. In each phase the glossary changes first, then the
scripts test-first, then the other documents. Where a later phase completes a
rule, the earlier one says what holds until then.

Phases 1 to 6 wait for nothing and can land first. Phase 7 waits for PP-1115 to
merge. It is always last, because its search must read the final text. PP-1109
is closed only after Phase 7.

New detail goes under `reference/`. `OW` gets short sentences that point there.
A test holds it below 20,000 bytes. A draft with this plan's edits for it
came to about 19,500 bytes, so they fit with little to spare. The number is a
budget against slow growth, not a limit of Claude Code. If a phase needs more,
move detail to `reference/`; do not raise the number.

A new file, `orchestrate-work/tests/test_documents.py`, holds the document
tests. It covers only rules that a later edit could break without notice and
that a plain string check can decide. The rest is read.

**Every phase ends with these checks, from the repository root:**

```bash
uv run pytest .claude/skills/orchestrate-work/tests \
  .claude/skills/land-pr/tests .claude/skills/report-progress/tests
uv run pytest .claude/skills/report-progress/tests
mise run check
```

The second command matters: only on its own does it show that
`render_progress.py` finds the shared module by itself.

### Working with PP-1087

Phases 2, 3 and 5 edit `LP` around `L3` but never inside it. If PP-1087 merges
first, rebase and keep its `L3` as it is. `{item}` in `L3`'s path keeps its
meaning, the record key, so `L3` needs no change either way.

---

## Phase 1: Closed, Deferred and Added in the Scripts

### Overview

Both scripts learn the run item status `deferred` and the `added` flag. No
document tells anyone to defer yet, so a run behaves as before.

### Changes Required

#### 1. Glossary

**File**: `.claude/skills/orchestrate-work/reference/glossary.md`

- **Run**: it ends when it is finished, not "to the last item landed".
- **Item**: a work item in the scope, there from the start or added.
- **Added item** (new): one the run added with the user's agreement: created
  when the scope was resolved, split off at `W2`, or found on the way. Its
  record holds `added: true`.
- **Item status**: call it the **run item status**, kept in the state file and
  changed only through `run_state.py`. Say that the **work-item status**, the
  `status` field in the item's frontmatter, is a separate record. Add:
  `deferred` — the user left it to a future run: it is not dispatched,
  releases no dependents and is closed for this run.
- **Closed for this run** (new, after "Settled"): settled or deferred.
- **Deferral** (new): the user's explicit decision, recorded in the decision
  journal, to leave an item to a future run. Never the coordinator's own.
- **On hold** (new): `items/<key>/on_hold` holds a reason. The coordinator sets
  it while it defers or unstacks the item. The tick neither dispatches nor
  watches a held item, whatever its status, so a step that returns meanwhile
  cannot set it going again. It prints `held <key> <reason>` instead. No agent
  is started on a held item except by the deferral itself. An answer to one of
  its questions is written to the answers file, and acted on when the hold ends.
- **Merged base** (new): the item that `stacked_on` names has merged when it is
  settled, or when its next step is `W13` or `W14`, whatever its status.
- **finished** (flow state): every item is settled or deferred.

#### 2. The shared definition

**File**: `.claude/skills/orchestrate-work/scripts/item_status.py` (new; a
module without a shebang or an executable bit)

```python
"""What a run item's status means for the run."""

SETTLED = frozenset({"landed", "done"})
DEFERRED = "deferred"


def is_settled(item: dict[str, object]) -> bool:
    return item["status"] in SETTLED


def is_deferred(item: dict[str, object]) -> bool:
    return item["status"] == DEFERRED


def is_closed_for_this_run(item: dict[str, object]) -> bool:
    return is_settled(item) or is_deferred(item)
```

#### 3. Dispatch

**File**: `.claude/skills/orchestrate-work/scripts/run_state.py`

Remove `SETTLED` and `DISPATCHABLE`; import the three functions. Add
`POST_LANDING_STEPS = frozenset({"W13", "W14"})`.

```python
def _dispatchable(item: dict[str, object], items: dict[str, object]) -> bool:
    return (
        bool(item.get("next")) and _may_advance(item) and _released(item, items)
    )


def _may_advance(item: dict[str, object]) -> bool:
    if item.get("on_hold"):
        return False
    if is_closed_for_this_run(item):
        return _has_a_post_landing_step(item)
    return item["status"] == "ready"


def _has_a_post_landing_step(item: dict[str, object]) -> bool:
    return item["status"] == "landed" and item["next"] in POST_LANDING_STEPS


def _waits_on_a_deferred_item(
    wait: dict[str, object], items: dict[str, object]
) -> bool:
    item = items.get(wait.get("item"))
    return item is not None and is_deferred(item)
```

- `plan_tick` skips a wait for which `_waits_on_a_deferred_item` holds. Only
  *deferred* silences a wait: a landed item may still carry one. The wait stays
  in the register, where it says what the item was left waiting for.
- `plan_tick` prints `held <key> <reason>` for each held item, after the
  dispatch lines and whatever the budget, so that the coordinator goes on with
  the deferral or the unstacking at every tick.
- `_released` uses `is_settled`, and its stacking exception also requires
  `not is_deferred(items[dependency])`.

**File**: `.claude/skills/orchestrate-work/tests/test_run_state.py`

| Test | Kind |
|---|---|
| An item stacked on a deferred base that has a pull request is held | red |
| A wait on a deferred item is silent, for a time and for a condition | red |
| A landed item runs nothing but its post-landing steps (`W5`, `W12`, `L7`) | red |
| An item on hold is neither dispatched nor watched (`W5`, `L7`) | red |
| Each item on hold is reported with its reason, even when the budget is used up | red |
| A landed item is dispatched at each post-landing step (`W13`, `W14`) | pin |
| A wait on a landed item is still reported | pin |
| A wait on an item with no record, or on no item, is still reported | pin |
| `set items/new-1 '{…"added":true…}'` and then `set items/new-1/status deferred`, on the command line, leave a record that is added and deferred | pin |
| A deferred item is neither dispatched nor watched (`W5`, `L7`) | pin |
| A deferred item does not release its dependents at `W5` | pin |
| A dependent of a deferred item may still be prepared at `W4` (Q4) | pin |
| A done item runs nothing, even with `next` set | pin |
| An added item is dispatched once its dependencies settle | pin |

A *pin* passes before the change and guards a rule that holds today by
accident. It demands no production code. Write the red tests one at a time,
each with the code that turns it green.

Some sentences of the documents depend on this guard, so they change here too:

- `OW:260`: set `next` to `W13` (or `W14`) first and the status `landed`
  second. In the other order, an interruption leaves a landed item at `L7`,
  which the tick no longer dispatches.
- `OW:260` no longer dispatches `/land-pr update` for the items stacked on the
  merged one. That stage ends by setting an item `ready` at `L7`. It would
  revive a deferred item, and send one that is still at `W9` straight to its
  watch. The need is read from the record instead:
  - `OW` section 5, on a `watch` line: when `stacked_on` names a merged base,
    dispatch `/land-pr update` instead of the watch. The tick holds a stacked
    item's watch until its base is settled, so no watch can be running then.
  - `AWI` and `LP`'s "prepare", before the step's own work: when `stacked_on`
    names a merged base, rebase the item's branch onto the latest default
    branch, and retarget its pull request there if it has one. `next` does not
    change.
  - Both unset `stacked_on` only when the branch is rebased, and pushed and the
    pull request retargeted where there is one.
- `recovery:32-35`: an item `running` at `W13` or `W14` has merged. If its agent
  is gone, set it back to `landed` and tick. For a `landed` item whose `next` is
  a step before landing, set `next` to `W13`, or to `W14` without a tracker.
  Every other `running` item whose next step is not `L7` gets a resume agent.
  An item `running` at `L7` whose `stacked_on` names a merged base gets
  `/land-pr update`, not a watch.

The existing tests build records without the new fields. They are the check
that an old run-state file ticks as before, so none of them may change.

#### 4. The progress report

**File**: `.claude/skills/report-progress/scripts/render_progress.py`

Remove the script's own `SETTLED` and import the shared definition:

```python
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"),
)

from item_status import is_closed_for_this_run, is_deferred, is_settled
```

`flow_state` and `summarise` treat an item as open when it is not closed for
this run. After the open items, the summary prints up to three lines, each only
when it has members:

```
settled: 0041
deferred: 0042
added: 0041 (landed), 0042 (deferred), 0043 (needs-user)
```

An open added item keeps its own line as well, so what it needs stays visible.
The docstring's list of what is printed gains the two new lines.
`BOARD_COLUMNS` does not change: the board already gives any other status a
column of its own after the known ones.

**File**: `.claude/skills/report-progress/tests/test_render_progress.py`

| Test | Kind |
|---|---|
| A run of settled and deferred items is `finished` | red |
| For each of the nine statuses, an item alone at `W5` finishes the run exactly when it is `landed`, `done` or `deferred`, and `run_state.plan_tick` dispatches it exactly when it is `ready` | red |
| Deferred items, one added and one not, are marked apart from the settled ones | red |
| Added items are listed with their state | red |
| A run with an item in any open status is not `finished` | pin |
| The board shows a deferred item in its own column | pin |

The second test joins the two scripts. It takes `run_state` through a fixture
that depends on `render` and calls `importlib.import_module("run_state")`,
which works because loading the renderer adds the folder to `sys.path`.

#### 5. Report-progress documents

**File**: `.claude/skills/report-progress/SKILL.md`

In "Reading the summary", describe `deferred:` and `added:`, and say that
**finished** means every item is settled or deferred. Add both groups to the
frontmatter description.

#### 6. Contributor note and document tests

- `contributing.md`:
  - `item_status.py` is the one definition of what a run item status means, and
    `render_progress.py` imports it from its own location;
  - run the tests before every commit that touches a script *or a document* of
    these skills, since no lane runs them;
  - add the second test command below, with its reason.
- `orchestrate-work/tests/test_documents.py` (new) reads the Markdown files of
  the five skills. First tests: the glossary has an entry line for `deferred`
  (red) and for each status in `SETTLED` (pin); `OW` is below 20,000 bytes on
  disk (`stat().st_size`), with a failure message that says to move detail to
  `reference/` (pin).

### Success Criteria

#### Automated Verification

- [x] Each red test was seen to fail for the reason it names, then passes
- [x] No existing test was changed
- [x] The three check commands under "Implementation Approach" pass
- [x] `grep -n SETTLED .claude/skills/report-progress/scripts/render_progress.py`
      prints nothing

#### Manual Verification

- [x] The glossary's new entries agree with the item's Glossary criterion

---

## Phase 2: Tracker Key Before Anything Is Named After the Item

### Overview

Adds `W1.1 Sync draft`, the record key and the `work_item` attribute. It covers
all rows of R2 in the research. The rename of the key and the new step land
together, because a half-renamed key misleads.

### Changes Required

#### 1. Glossary

- **Draft ID** (new): an ID starting `draft-`. It exists only when
  `work.id_pattern` is `{tracker}` and a tracker integration is configured. The
  item's `status` field says nothing about it.
- **Record key** (new): the name of an item's record in the state file, written
  `<key>` in paths. It never changes and is never a draft ID. An existing item
  that joins with a confirmed ID uses that ID. An item with a draft ID, and
  every item the run creates or splits off, gets the next free run-local key,
  `new-1`, `new-2` and so on. Dependencies, `stacked_on`, waits,
  events, the result block's `item:` and the run directory's paths all use it.
- **`work_item`** (new): the attribute `items/<key>/work_item`, the item's
  current work-item ID. Briefs, branches, pull request titles, documents and
  reports name the item by it. When a record has none, the record key is the
  ID.
- **Draft sync** (new): `W1.1`, a targeted `/sync-work-items` push of one item
  with a draft ID, so that it takes its tracker key.
- **Step**: `W1` to `W14`, with `W1.1` and `W9.<phase>`.
- **Item workspace**: named after the record key, with the run id in front when
  the key is run-local.
- **Events log**: its subject is a record key or `run`.

Then replace `items/<id>` with `items/<key>` in every file of the five skills,
and `Item: <id>`, `item: <id>`, `--subject <id>` and `<follow-up id>` in the
same way. The tick's lines become `dispatch <key> <step>` and `watch <key>`.
`waits/<id>` stays, since it names a wait. `AWI` and `LP` keep their
placeholder `{item}`, and define it once as the record key, never the work-item
ID.

#### 2. The explicit preparation set, and dependencies by either name

**File**: `run_state.py`

```python
PREPARATION_STEPS = frozenset({"W1", "W1.1", "W2", "W3", "W4"})
```

`_released` tests `item["next"] in PREPARATION_STEPS`. Remove
`_is_preparation_step`.

An item now has two names, and the report shows only the work-item ID. A
dependency written as `PP-1200` for the record `new-1` would count as outside
the run and release its dependent with no message. So the script accepts both:

```python
def _item_named(
    name: object, items: dict[str, object]
) -> dict[str, object] | None:
    if name in items:
        return items[name]
    return next(
        (i for i in items.values() if str(i.get("work_item")) == name), None
    )
```

`_released` looks up each dependency and `stacked_on` with it, and
`_waits_on_a_deferred_item` the wait's item. A name that matches nothing is
still an item outside the run.

| Test | Kind |
|---|---|
| A step that is not a preparation step waits (`W0`, `W1.2`, `W4.1`) | red |
| A dependency given by work-item ID, as text (`PP-1200`) and as a number (`1235`), holds its dependent | red |
| With `depends_on` `new-1`, `stacked_on` `PP-1200` and a running base that has a pull request, the item is dispatched | red |
| A wait whose item is given by work-item ID is silent when that item is deferred | red |
| Each of the five preparation steps does not wait for dependencies | pin |
| A new tracker key leaves an item under its record key: after `items/new-1/work_item` changes, the keys are the same, a dependent is dispatched, the wait is `due` and the event's subject is `new-1` | pin |

#### 3. The report shows the work-item ID

**File**: `render_progress.py`

```python
def work_item_id(key: str, item: dict) -> str:
    return str(item.get("work_item") or key)
```

`str` is needed: `run_state.py set` reads its value as JSON, so an ID such as
`1234`, from a numeric pattern, is stored as a number.

Use it in the five places that show an item: `item_line`, both parts of
`_trouble`, the three group lines, `_wait_line` (which now takes the items) and
the board card. Event matching stays on the record key.

| Test | Kind |
|---|---|
| One run with `work_item` on every record, with a blocked item and one with failing checks, shows the tracker key in both parts of the flow state, item lines, groups and waits, and still finds the events under the record key | red |
| The board shows the tracker key and never the record key | red |
| A `work_item` stored as a number is shown in groups and waits | red |
| An item without a `work_item` is shown by its key | pin |
| A wait on no item is shown as `run`, and one on an item with no record by the name it holds | pin |

#### 4. The pipeline

**File**: `.claude/skills/advance-work-item/reference/steps.md`

The new table row, between `W1` and `W2`:

```markdown
| W1.1 | Sync draft | `/sync-work-items` | The item has its tracker key. Only for an item with a draft ID. | next in plan |
```

`W1`'s "Next" becomes "`W1.1` when the new ID is a draft ID, otherwise the next
step in the step plan". The prose:

> **W1 Create.** Only when the item does not exist. Take the title, kind,
> summary and dependencies from the brief and run `/create-work-item`. Where
> `work.id_pattern` is `{tracker}`, decline its offer to push: `W1.1` does
> that. Commit the new file, and name no branch yet. Record the ID with
> `run_state.py set <run dir> items/<key>/work_item <ID>`.
>
> **W1.1 Sync draft.** Only for an item whose ID starts `draft-`, whatever its
> `status` field says. Nothing is named after the item, and it has no branch,
> until this step has its tracker key. An interrupted `W1.1` that is resumed
> runs to its end, even when the ID is already a tracker key.
>
> 1. If the item is already in this workspace under its tracker key, an earlier
>    attempt was interrupted after the promotion: go to step 3. Otherwise, if
>    the brief gives an item file, copy it unchanged to the `drafts/`
>    folder of the work items directory in the item workspace, and commit it.
>    It is the item's first commit.
> 2. Run `/sync-work-items --target <draft ID>`. Never run it without the
>    target: it would promote every draft in the workspace.
> 3. Once it reports the draft `promoted` or `already-promoted`, record the
>    tracker key with `run_state.py set <run dir> items/<key>/work_item
>    <tracker key>`. Commit the promotion: the move of the file, the
>    references it rewrote and the tracker's sync record. Then, as the last
>    act, name the branch at that commit `<tracker key>-<short kebab-case slug
>    of the title>`, which `/raise-pr` adopts at `L1`.
> 4. If the waits register holds a wait for this item, set `status` `blocked`
>    instead of `ready`.
>
> If the tracker is unreachable (`tracker-unreachable`), nothing was sent:
> return `blocked` and leave `next` at `W1.1`. If the sync stops for the user,
> meets a conflict it cannot resolve or refuses for any other reason, return
> `needs-user` with the recovery the skill names. In particular, never repeat a
> run that reported `remote-may-exist`: it could create a second issue.

`W2` gains the counterpart of `W1.1`'s step 1:

> Move the file of each item you split off, unchanged, out of this workspace to
> `<run dir>/items/<this item's key>/split-off/` before you commit: it belongs
> on its own item's branch, not on this one. Name each file in the result
> block's `wrote:`. The coordinator records the item and names the file in the
> brief of its first step.

`W13` stays in its place. The rest of `W2`, `W11` and `W13` changes in
Phases 4, 5 and 7.

#### 5. Entering the workspace

**File**: `.claude/skills/advance-work-item/SKILL.md`

- Split the placeholder: `{item}` is the record key and `{work item}` the
  work-item ID. The skill is invoked with `{work item}`.
- Inputs: the brief also gives the work-item ID and, for an item whose file is
  not on the default branch, the path of the item file.
- "Enter the item workspace": name it as the glossary says. When the item has a
  draft ID or no ID yet, name no branch: use a detached worktree, or an unnamed
  change. An item with a confirmed ID and an item file copies the file in its
  first step, unchanged, to the work items directory itself (`drafts/` is for
  drafts only), and commits it as the item's first commit.
- A brief written before this change has no work-item ID. Then use the record's
  `work_item`, or the record key, instead of failing on a missing input.
- "Record the result": `next` is the following step, unless this step must run
  again; then leave it.

#### 6. Scheduling

**File**: `.claude/skills/orchestrate-work/reference/scheduling.md`

- After resolving the scope, give each item its record key.
- "Record each item": the record goes in as one `set`, never field by field,
  since a tick needs `status` on every record. Because its value is JSON, do it
  in a tick. The example gains `"work_item": "PP-1200"` and `"added": true`.
  State that `added` is written only for an added item, and that `depends_on`
  and `stacked_on` hold record keys, never a draft ID: translate each ID from
  `blocked_by` when you record the item. A draft ID would match only until
  `W1.1`.
- Preparation steps: list `W1`, `W1.1`, `W2`, `W3` and `W4`.
- Step plan: "**`W1.1` sync draft** — for every item with a draft ID, and for
  no other. Right after `W1` for an item the run creates; first in the plan of
  an item split off at `W2` and of an item already in scope as a draft."
- "Long external waits" point 3: an item with a draft ID runs `W1.1` before it
  is marked `blocked`, because a blocked item is never dispatched. `W1.1` marks
  it when it ends. Any other follow-up is marked at once.
- Two new sections:

  > ## Releasing a wait
  >
  > When a tick reports a wait `due`, or a check finds that its condition holds:
  >
  > 1. If its item is still at `W1.1` and the wait is not for the tracker, leave
  >    it for a later tick.
  > 2. If its item is `blocked`, let the item continue (below), as if this wait
  >    were gone.
  > 3. Remove the wait. This is all there is to do when the item has any other
  >    status, or when the wait names no item.
  >
  > Keep this order: after an interruption the tick reports the wait again.
  > Never set a `running` item `ready`: it would be dispatched twice, and a
  > second `W1.1` can create a second issue.
  >
  > ## Letting an item continue
  >
  > After a released wait or a go-ahead, set the item's status to `blocked`
  > while a wait for it stands, and to `ready` otherwise. One exception: at
  > `W1.1` only a wait for the tracker holds an item. Its other waits begin
  > after that step. An item with no next step becomes `done`. None of this is
  > done to an item whose step still runs.

- A draft in scope that also exists, uncommitted, in another working copy: tell
  the user not to sync it there, and to remove that copy once the merged item
  has arrived, before the next sync. The merge does not remove it, and a second
  promotion would create a second issue. The closing report repeats this.
- An unreachable tracker: the coordinator adds a wait whose trigger is the
  condition that `accelerator work sync --preview --target <an item the tracker
  holds>` does not report the tracker unreachable. The preview changes no work
  item.

#### 7. The coordinator

**File**: `.claude/skills/orchestrate-work/SKILL.md`

- Dispatch list: "Steps `W1`, `W1.1`, `W2`–`W11`, `W13`, `W14` go to
  `/advance-work-item`".
- `OW:208-209`: "A `landed` item's `W13` and `W14` are dispatched the same way.
  The tick that finds it `landed` releases its dependents; any not dispatched
  then wait until it is `done`."
- Result table, `blocked`: add "For `W1.1`, the wait is for the tracker
  (`scheduling.md`)."
- Tick step 3: release a wait as `scheduling.md` says, instead of always
  setting the item `ready`.
- Result table, `done`: after a go-ahead, let the item continue as
  `scheduling.md` says. At level 5 a follow-up's `W1.1` ends at a checkpoint,
  and a plain `ready` would start it before its wait ends.
- `OW:260-261`, watch status 0: the last line, `merged` or `ready to merge`,
  picks the row, since after a merge by the user the watch ends with `merged`
  without `--merge`. For `ready to merge`, also set the item `blocked` when the
  wait is added, or the release rule would never let it continue.
- `recovery`: before the first tick, an item `blocked` with no wait in the
  register gets its wait again, or continues. An item `running` at `L7` that
  waits for the user's merge, from an old run, is set `blocked`. So is an item
  `running` past `W1.1` with a wait standing: its `W1.1` was interrupted after
  it set `next`, and it gets no resume agent.

#### 8. Briefs, templates and other skills

- `briefs`: the step, live and landing briefs carry
  `Item: <key>   Work item: <work_item, or "not created yet">`. The step brief
  adds `Item file: <path, only when it is not on the default branch>`. The
  diagnosis brief names both. The large-scope brief returns the ID, and whether
  it is a draft ID.
- `questions`, `answers`, `step-report`: the heading uses the work-item ID.
- `set-up:96`: `involvement.items` is keyed by record key.
- `LP` `L1`: before raising, read the item's record with `run_state.py get <run
  dir> items/{item}`. The ID is its `work_item`, or the record key when it has
  none. Do not read the field by its own path: `get` fails on a missing one, as
  in an old run. "If the ID starts
  `draft-`, raise no pull request. Return `needs-user`, naming the item and the
  sync it needs: `/sync-work-items --target <draft ID>`." Otherwise invoke
  `/raise-pr` with the work-item ID.
- `scheduling`, step plan: when `L1` refuses a draft, set the item's `next` to
  `W1.1` and its status to `ready`, and let the brief name `W12` as the step
  that follows.
- `CDJ` step 3: `relates_to` names each item in scope that has a confirmed ID.
  A closing entry adds the items that joined or got their key later.

#### 9. Document tests

- No Markdown file of the five skills contains `items/<id>` or `created_as`
  (red).
- In `steps.md`'s table, `W1`, `W1.1`, `W2` are consecutive rows (red), and
  `W13` comes after `W12` (pin).
- The backticked steps in `scheduling.md`'s sentence on preparation steps are,
  as a set, `run_state.PREPARATION_STEPS` (red).

### Success Criteria

#### Automated Verification

- [x] Each red test was seen to fail for the reason it names, then passes
- [x] The three check commands pass
- [x] The phase's diff changes no line of `LP`'s `L3`

#### Manual Verification

- [x] Read `steps`, `scheduling` and `AWI` for the three kinds of draft item
      (created, split off, already in scope): each gets its tracker key before
      any branch, document or pull request
- [x] An item with a confirmed ID meets no new step

---

## Phase 3: Complete Decision Framing

### Overview

The glossary defines the decision protocol once. `briefs` and `questions`
restate it and everything else refers to it. It covers R3.

### Changes Required

#### 1. The definition

**File**: `glossary.md`. Replace the "Decision protocol" bullet with a section
of that name after "Delegation":

> ## Decision protocol
>
> How anyone in a run puts a decision to the user: in conversation, in a live
> session or in a questions file. Never through a discrete-option prompt tool.
> Give at least:
>
> 1. **Target summary** — what the decision is about (below).
> 2. **Context** — what was being done and what was found.
> 3. **Problem** — what must be decided, and why it cannot stay as it is.
> 4. **Options**, each with its trade-offs.
> 5. **Recommendation**, or recommendations, with the reason.
>
> Add anything else that helps the user decide, and invite them to discuss.
>
> **The target summary** lets a user who runs several items in parallel, and
> has not looked at this one for hours, switch back to it and answer without
> opening any file. A work item key, a pull request number or a title alone is
> not a summary. For an item, give:
>
> - **What it is for**: its work-item ID (never the record key), its title, and
>   in a sentence or two the problem it solves, in plain words.
> - **Where it sits in the run**: which items depend on it, what it waits for,
>   and its current step.
> - **What led here**: what happened on it recently that raised the decision.
> - **What the decision touches**: the pull request, plan section or criterion,
>   with enough of its content quoted or paraphrased.
>
> When the decision is about the run, give the same for the run: what it is
> for, its items, where it stands, and what led to the question.

The section ends with the worked example. It uses an invented item with a key
no tracker here has, so that no reader can know it from elsewhere:

> **Example of a target summary**
>
> - **What it is for.** DEMO-12, "Keep the form when an upload fails". Today a
>   failed upload reloads the page and the user loses everything they typed.
>   The item keeps the text and sends the file again by itself.
> - **Where it sits in the run.** DEMO-15 (upload progress bar) and DEMO-18
>   (help page) depend on it. It waits for nothing. It is at `W8`, the review
>   of its plan.
> - **What led here.** The plan was written this morning. Its review found that
>   when a file arrives but the server's reply is lost, the retry stores the
>   file twice.
> - **What the decision touches.** Phase 2 of the plan, which says: "On a
>   failed or timed-out upload, send the same file again, up to three times."
>   Nothing in the plan lets the server recognise a file it already has.

The "Questions file" entry then says only that each question follows the
decision protocol, from the template.

#### 2. The two restatements

- `briefs`, "Every step brief carries": after the run-state line, a block for
  putting a decision. It lists the five elements, the rule that a key, number
  or title alone is not a summary, the four parts for an item and their form
  for the run, "anything else that helps", and "invite discussion". It has no
  example. The new brief "Preparing a decision" (below) carries it too. Scope,
  wait-check, journal and diagnosis briefs do not, since their subagents ask
  nothing.
- `questions.md`, per question: `Class`, which is a question class or
  `checkpoint` for a go-ahead, then the headings **Target summary**
  (with its four parts as prompts), **Context**, **Problem**, **Options**,
  **Recommendation** and **Other information**.

#### 3. Where the coordinator gets its target summary

The coordinator reads questions files and nothing longer, so decisions that
start outside a step need a file too.

- **Checkpoints and approvals.** `AWI` and `LP`: when the authority block calls
  for a checkpoint, or, in `LP`, the brief says PR review was chosen, the
  subagent also writes the go-ahead as a question in the step's questions file.
  It sets `items/{item}/questions` and `items/{item}/needs_user` as for any
  question, and the status `paused` instead of `ready`. Today the coordinator
  sets `paused`, so a compaction in between would dispatch the next step without
  the go-ahead. For a follow-up's `W1.1`, `paused` wins over `blocked`. The
  outcome stays `done`, and the result block's `needs-user:` line names the
  question. No subagent resumes to clear `needs_user`, so the coordinator unsets
  it when the user has answered, and lets the item continue. `OW:224` and
  section 5's "Approval" then read the step's questions file instead of showing
  a one-line summary and paths. `involvement-levels.md` says that a checkpoint
  is no delegated question: no policy lets a subagent decide it.
- **A safeguard for checkpoints**, for a subagent that forgot and for a step
  dispatched before this change. In `OW`'s `done` row: when the brief called for
  a checkpoint and the item is not `paused`, the coordinator sets `paused`
  before any tick. Without a question on file, it prepares one (below). No
  checkpoint follows `W14`, not even at level 5, since a go-ahead would open the
  finished item again. `involvement-levels.md`, the authority block and `OW:229`
  ("At level 5 every `done` but `W14`'s is a checkpoint") say so.
- **An approval is asked for once.** On the go-ahead for a pull request, the
  coordinator sets `items/<key>/approved` to `true`. Section 5's "Approval"
  applies only when that field is missing. `/land-pr update` and `repair` unset
  it when they change the item's own code or documents, since the user has not
  seen that change.
- **The coordinator's own decisions** (a merge the user must make, a closed
  pull request, a repeated failure, a wait or a deferral). The coordinator
  writes the summary itself when it holds all four parts. Otherwise it
  dispatches a new brief in `briefs.md`, "Preparing a decision": the subagent
  reads the item's record, events, work item and the artefact, and writes one
  question to `<run dir>/items/<key>/questions/<decision>.md` from the
  template, whose path the brief gives. It changes nothing else.

#### 4. The references

Each of these refers to the glossary's section and lists none of its elements:

- `OW` "How to ask for any decision", which keeps the ban on the prompt tool,
  the invitation to discuss and the journalling, and gets shorter; `OW:187-192`,
  the result table's `done` and `failed` rows, and section 5's "Approval", "ask
  the user to merge" and "closed";
- `set-up:3-7`, which keeps grouping topics into one message, and `involvement`
  "Level 4";
- `AWI` "Live mode" and "The questions file"; `LP` "Decisions".

`set-up`'s topics and `scheduling:41-43` keep what to recommend for each topic.
That is content, not the protocol.

#### 5. Document tests

- "trade-off", in any case, occurs only in `glossary.md`, `briefs.md`,
  `questions.md`, `CDJ` and the journal template.
- `glossary.md`, `briefs.md` and `questions.md` each name the target summary,
  context, problem, options and recommendation.
- Each section that must refer contains "decision protocol": `OW` "How to ask
  for any decision", `set-up`'s opening, `involvement` "Level 4", `AWI` "Live
  mode" and "The questions file", and `LP` "Decisions". The test searches the
  section, not the file.
- The glossary's "Questions file" entry contains "decision protocol" and not
  "trade-off".

All of them fail on the old text. For the third, only `AWI`'s "Live mode" passes
already. All text checks collapse whitespace first, since the documents wrap.

#### 6. The check with a fresh subagent

Start one general-purpose subagent with no other context. Give it only the text
below and tell it to open no file and run no command:

1. This summary of the run: "The run takes three items about file uploads to
   merged pull requests: DEMO-12, DEMO-15 and DEMO-18. DEMO-12 goes first.
   DEMO-15 and DEMO-18 have finished their preparation. Nothing has merged yet."
2. The worked example, copied from the glossary.
3. The rest of the decision:
   - *Context*: the plan review traced a lost reply through the upload code.
   - *Problem*: with the plan as it is, some users would get two copies of a
     file. The plan cannot be implemented until this is settled.
   - *Options*: (1) send an ID with each upload, so the server drops a repeat:
     no duplicates, but a small change on the server. (2) Retry only when the
     server certainly did not get the file: no server change, but most failed
     uploads are not retried. (3) Accept duplicates: no work, but users must
     delete them.
   - *Recommendation*: option 1.

Ask it the questions below. The implementer compares the answers.

| Question | Expected |
|---|---|
| What is the item for, and why does it exist? | It keeps the typed text and retries, because a failed upload loses the user's input. |
| What depends on it, and what does it wait for? | DEMO-15 and DEMO-18; nothing. |
| What is its current step? | The review of its plan (`W8`). |
| What led to the decision? | The review found that a lost reply makes the retry store the file twice. |
| What does the artefact say? | Phase 2 sends the same file again up to three times, with nothing to recognise a repeat. |
| Which option do you choose, and did you lack anything? | Any reasoned choice; nothing missing. |

If an answer is wrong or something was missing, improve the example (and the
definition, if that is the cause), then repeat with a new subagent. Record the
answers in the pull request's description.

**As carried out.** The glossary's example adds four details to the text above:
the support form, that the item goes first, what the help page is about, and
that no code is written yet. Two subagents read it.

- The first gave all six expected answers and chose option 1. It noted that the
  text did not say how big the server change is, whether it touches the other
  items, or how often replies are lost. All three belong to the context and the
  options, not to the example. The protocol now asks for them (D25), and the
  decision given to the second subagent stated them: about ten lost replies a week; one column and
  one check inside this item; no change to DEMO-15 or DEMO-18.
- The second gave all six expected answers, chose option 1 and lacked nothing:
  - *What for*: the form keeps the typed text and resends the file, because a
    failed upload reloads the page and loses what the user wrote.
  - *Dependents and waits*: DEMO-15 and DEMO-18; it waits for nothing.
  - *Step*: `W8`, the review of its plan; no code yet.
  - *What led here*: the plan's review found that a lost reply makes the retry
    store the file twice.
  - *Artefact*: Phase 2 sends the same file again up to three times, with
    nothing that lets the server recognise it.
  - *Choice*: option 1, the only one that keeps the retry and prevents
    duplicates, at a small cost inside the item.

### Success Criteria

#### Automated Verification

- [x] The document tests were seen to fail on the old text, as noted above,
      then pass
- [x] The three check commands pass, with `OW` below 20,000 bytes

#### Manual Verification

- [x] The fresh subagent answers all six questions as expected
- [x] Reading the definition, `briefs` and `questions` side by side shows the
      same five elements and the same parts of the target summary
- [x] No other passage restates an element

---

## Phase 4: Finish What the Run Adds

### Overview

Every agreed new item joins the run, and only the user's deferral leaves one
unfinished. It covers R4 except the route of a deferred item's file, which is
Phase 6.

### Changes Required

#### 1. Glossary

- **Scope**: the list grows with each added item. The records under `items/`
  are the current list; `settings/scope` keeps what the user first agreed.
- **Open obligation** (new): something the user agreed or was asked that is not
  finished yet. Four fields of a record hold one: `split_off`, `proposals`,
  `on_hold`, and `needs_user` on an item that is neither `needs-user`, `paused`
  nor deferred. A run whose flow state is `finished` is not closed while one is
  open.
- **Hand-over**: it passes on the obligation to finish added items.
- **Follow-up item**: an added item, finished in the run unless the user defers
  it.

#### 2. Adding an item

**File**: `scheduling.md`, a new section "Adding an item", which "Resolving the
scope", "Long external waits" and "New work found on the way" refer to:

> Scope is the user's at every involvement level: propose, and add only what
> they agree to. A proposal they decline is not added. For each item agreed:
>
> 1. Record the decision in the journal, before anything else. After an
>    interruption it is the only trace of what the user agreed.
> 2. Choose its record key, its place in the dependency graph and its step
>    plan.
> 3. Record it with `run_state.py set <run dir> items/<key> '<json>'`, with
>    `"added": true`, and with `work_item` when it already has an ID. If
>    another record holds the same ID, put the clash to the user first. Check
>    again when a `W1` returns with a new ID.
>
> From then on it is scheduled like any other item, and the run is not finished
> until it is settled or the user defers it.

"New work found on the way" becomes: "When a step proposes an item outside its
own item's scope, put it to the user. If they agree, add it as 'Adding an item'
says; `/create-work-item` creates it, as its step `W1`."

The section also says: "A split-off item is journalled when the user agrees, and
recorded when the parent's `W2` returns `done`, from the files in its
`split_off` folder. If the user deferred it when they agreed to the split,
record it with `on_hold` already set, and defer it from step 4."

An item to create starts at `W1`. A split-off item starts at `W1.1` when it has
a draft ID, and its briefs name its item file until the file is in its own
workspace. A follow-up depends on its parent: `depends_on` holds the parent's
record key.

#### 3. `W2` splits

**File**: `steps.md`. Replace the prose of `W2`:

> **W2 Refine.** Split an item too big to finish in reasonable time. Split off
> a follow-up item when a criterion needs a long external wait: one part
> delivers the change, the follow-up verifies it. Adding items is `scope`,
> which every level passes back. The questions file gives, for each proposed
> item, its title, kind, purpose and dependencies and, for a follow-up, its
> trigger condition, who can unblock it and when it is expected.
>
> Once the user agrees, split with `/refine-work-item`. Set each follow-up's
> work-item status `blocked` with `/update-work-item`. Then move the files out,
> as Phase 2's text says.

The last sentence stands here for the paragraph that Phase 2 added; the
document keeps that paragraph, and adds: "Before you set `next`, record the
folder with `run_state.py set <run dir> items/<key>/split_off <folder>`." The
coordinator records every item in the folder and unsets the field, before the
next tick. It
takes the ID from the file's name and everything else from the questions file,
so it needs no step report. A step still writes only its own item's record.

One paragraph on `W10` and `W11`, and a clause in `W10`'s table row, let the
parent land: "A criterion that a follow-up item was split off to verify does not
stop this item at `W10` or `W11`. Leave it unticked and the work-item status as
it is, name the follow-up in the step report, and return `done`." Phase 7
replaces it when a skill can move the criterion.

#### 4. Long external waits

**File**: `scheduling.md`. The section becomes:

1. Split the item at `W2` with `/refine-work-item`. The parent delivers the
   change and is settled in this run, whatever happens to the follow-up.
2. Add its wait to the register, then the follow-up as an added item. In the
   other order, a tick between the two could dispatch it with no wait.
3. Its `blocked` is two records. The parent's `W2` sets the work-item status
   through `/update-work-item`. The run item status becomes `blocked` with
   `run_state.py set <run dir> items/<key>/status blocked`, when its `W1.1`
   ends or, without a `W1.1`, when the item is recorded.
4. When the wait ends, release it ("Releasing a wait"). This sets the run item
   status with `run_state.py set <run dir> items/<key>/status ready`. The next
   step sets the work-item status `ready` through `/update-work-item`. It needs
   no message for that: `AWI` does so at the start of a step after `W1.1` when
   the record has `added: true` and the work-item status is `blocked`.
5. A wait that cannot end within the run is never carried over silently. Put it
   to the user, by the decision protocol: keep the run open and wait, or defer
   the follow-up. Ask when the split is agreed, if the expected date is already
   later than the rest of the run needs. Otherwise ask when only such waits
   remain. Ask again only if the expected date passes.

#### 5. Deferring an item

**File**: `scheduling.md`, a new section:

> Only the user defers. Put an item to them when it reports `needs-user`, or
> `failed` twice: they answer it or defer it. A `blocked` item is reported at
> once, and becomes a choice between waiting and deferring as "Long external
> waits" says. Until then the run is not finished.
>
> 1. If other items depend on it, name them in the same decision, with those
>    stacked on it, directly or through another item. The user defers them too,
>    or says how to re-plan them. A dependent left as it is would be prepared
>    and then held at `W5` for good.
> 2. Append a journal entry that names the item, the user's words deferring it,
>    the reason, what is left open, what they decided about each dependent, and
>    where the item's file is: its workspace, or a `split-off/` folder in the
>    run directory. Whatever holds the only copy of the file is kept.
> 3. Hold the item: `run_state.py set <run dir> items/<key>/on_hold deferral`.
>    Hold each item that stays and is stacked on it, directly or through
>    another, with the reason `unstacking`.
> 4. Stop the watch of a held item, if one runs: it could still merge the pull
>    request. Let a running step of a held item return. For the item to defer,
>    do not act on the result: name any open question in a journal entry. If
>    that item has merged, it is landed, not deferred: set its `next` to `W13`
>    (or `W14`) and then its status to `landed`, say so in a new journal entry,
>    unset its `on_hold` and those with the reason `unstacking`, and stop here.
>    If dependents were to be deferred with it, ask whether that still stands,
>    and keep their hold until the user answers.
> 5. Record the deferral with `run_state.py set <run dir> items/<key>/status
>    deferred`, and unset `needs_user`. Leave the wait, the workspace and any
>    open pull request as they are.
> 6. Re-plan each dependent that stays with `run_state.py set <run dir>
>    items/<key>/depends_on '<json>'`. Unstack the held ones first, from the
>    lowest up, one at a time: their branches hold the deferred commits.
>    Dispatch "Unstacking an item" (`briefs.md`) for each, and record the agent
>    in `items/<key>/agent`. The item whose `stacked_on` names the deferred item
>    is then stacked on nothing: unset that field. Every other keeps it. Unset
>    `approved`, since the user has not seen the new branch, and `on_hold` last.
>    If the commits cannot be separated, the user decides again.
> 7. Unset the deferred item's `on_hold`. An interruption before this repeats
>    the steps from step 4, which does no harm.
>
> If the user takes a deferred item back, journal it and let it continue
> (above). The stacking rules see to a base that has merged since.
>
> An item whose change has merged is never deferred. If its `W13` or `W14`
> fails, is blocked or needs the user, and the user leaves it there, set it
> back to `landed` with `next` `null`, and unset `needs_user`.

`briefs` gains "Unstacking an item". In the item workspace, the subagent moves
the item's own commits, and no others, onto the latest default branch, or onto
the new branch of the item below it. It checks that the branch holds no commit
of the deferred item, and retargets the pull request if there is one. It then
runs the project's checks, pushes the branch by name if it was pushed before,
and runs `/describe-pr` where there is a pull request. It changes no state, and
returns `needs-user` when the commits cannot be separated.

#### 6. The coordinator

**File**: `OW`

- Result table, `done`: "When `needs-user:` is not `none`, read the questions
  file and put the question to the user. A checkpoint has `paused` the item. A
  proposal has not: tick, and once it is answered unset
  `items/<key>/proposals/<step>`. When the record holds `split_off`, add those
  items (`scheduling.md`) before you tick."
- Tick's lines: `held <key> <reason>` — go on with "Deferring an item"
  (`scheduling.md`) at step 4. Do nothing while an agent or a watch is at work
  on any item of this deferral, a wait for one stands, or one waits for the
  user. Set `needs_user` and `questions` on a held item when you ask about it,
  and unset `needs_user` on the answer, so that this can be read after a
  compaction.
- Tick step 7 and section 6: finished means every item is settled or deferred.
- Result table: `blocked` adds "If the wait cannot end within the run, ask the
  user: wait or defer". `failed` twice asks the user to answer or defer.
- "Finishing the run" keeps its steps and changes its opening:

> The run is finished only when every item in it, from the start or added, is
> settled or deferred by the user, and no obligation is open (`recovery`, "Open
> obligations"). Let any `W13` and `W14` still running return first. Then
> render the final report and append a closing entry to the decision journal:
> what landed, and each added item with its outcome or its deferral.

"What was split off, what waits remain" goes. "The user removes it", of the run
directory, gains: "but first name any only copy of a deferred item's file". The
rest stands in `recovery`, "Open obligations": tell the user which workspace, or
which folder in the run directory, holds it, and to keep it until the file is on
the default branch.

#### 7. Hand-over

- `hand-over.md`: a new section after "Waiting on the user": "Items added
  during the run", one line per item with its work-item ID, record key, status
  and any deferral with its reason, or "None". It ends: "The session that takes
  over this run must finish every added item that is not settled or deferred."
- `recovery` "Hand-over" step 2: fill that section from the report's `added:`
  line and the journal's deferrals. "After a restart" item 2: the hand-over
  lists what must still be finished.
- `recovery`, a new section "Open obligations". "After a restart" does it after
  reading the state and before it resumes an agent, restarts a watch or ticks.
  "Finishing the run" does it again:

  > Read `run_state.py get <run dir> items` once, settled items included.
  >
  > - `split_off`: record each item in that folder that has no record, and unset
  >   the field.
  > - `proposals`: put each to the user again.
  > - `on_hold`: go on with the deferral or the unstacking at step 4 of
  >   "Deferring an item". Never restart the watch of a held item. When a held
  >   item is `running` and its agent is gone, an item to defer needs no new
  >   agent: its step counts as returned. An item to unstack gets its resume
  >   agent now, and is unstacked when that returns. The general rule for
  >   `running` items does not apply to held ones.
  > - `needs_user` on an item that is neither `needs-user`, `paused` nor
  >   deferred: the question was not answered. Ask it.
  >
  > Compare the journal's entries since the last hand-over with the records. The
  > latest entry about an item counts. Record an agreed item that has no record,
  > except a split-off item whose parent is still at `W2`: it is recorded when
  > that step returns.
  > For an item deferred there and still open here, start at step 3 of
  > "Deferring an item". A settled item is never deferred.

#### 8. Other documents

- `steps` `W14`: a deferred item that cites a path also keeps the workspace.
- `CDJ`: a deferral is an ordinary entry, with the user's words. The closing
  entry lists the added items. The template does not change.
- `AWI:204-205`: a problem outside the item goes in the step report, which the
  coordinator never reads. Add: when it needs an item of its own, also propose
  the item as a `scope` question in the questions file, name it in the result
  block's `needs-user:` line, and record it with `run_state.py set <run dir>
  items/{item}/proposals/{step} <questions file>`. A proposal sets this field
  only, never `needs_user`: the item moves on, and a later step would overwrite
  it. The step's outcome does not change. The coordinator unsets the field after
  the answer.

#### 9. Document tests

- `hand-over.md` has the section on added items.
- `scheduling.md` contains the commands `items/<key>/status deferred` and
  `items/<key>/status blocked`, and its section "Adding an item" contains
  `"added": true`.

### Success Criteria

#### Automated Verification

- [x] The document tests were seen to fail on the old text, then pass
- [x] The three check commands pass, with `OW` below 20,000 bytes

#### Manual Verification

- [x] Follow a follow-up item through the text from `W2` to `done`, once with
      "wait" and once with "defer": each step names who acts and with which
      command, and none needs a file the coordinator may not read
- [x] Follow a deferral through the text for an item at each status, with and
      without a stacked dependent, and with an interruption after each write:
      the item is never merged, and the deferral is never lost
- [x] No passage closes a run with an item that is neither settled nor deferred
- [x] The parent is settled in the run in both cases

---

## Phase 5: Work-Item Skills Only

### Overview

States the first rule and names the skill in every passage whose skill is not in
doubt. The three passages that Q1 touches wait for Phase 7.

### Changes Required

- `OW` section 7, first rule: "Create, change, refine, split, sync or close a
  work item only through the accelerator work-item skills. Never edit a file in
  `meta/work/` by hand." The same rule goes into:
  - `briefs`, in the common ending, the only text every brief carries;
  - `AWI` "Rules", with the note that copying or moving a split-off item's file
    unchanged is not an edit.

  Until Phase 7 all three add "except where `steps.md` names an exception", or
  the brief would forbid what `W11` tells the same subagent to do.
- `scheduling`: "Adding an item" and "Resolving the scope" name
  `/create-work-item`, run as step `W1` in a subagent. The coordinator loads no
  workflow skill.
- `steps` `W4`: the `ready` it sets is the work-item status, through
  `/update-work-item`.
- `steps` `W11`: the `done` it sets is the work-item status, through
  `/update-work-item`. Until Phase 7 it also says: "No work-item
  skill ticks a criterion yet. Until one does, change `[ ]` to `[x]` by hand,
  and nothing else: this is the one exception to the rule." Without it, the
  rule above would leave `W11` no way to do its work.
- `steps` `W13`: `/sync-work-items --target <work_item>`, never without a
  target. An untargeted sync promotes every draft and moves the sync record's
  own timestamp, which `merge_state_file.py` reports as a conflict. How the
  result reaches `main` is not covered here.
- `steps` `W14` and `AWI:173-176`: `done` at `W14` is the run item status, set
  with `run_state.py set <run dir> items/<key>/status done`. It is not the
  work-item status, which `W11` set.
- `LP` `L4`/`L5` and "repair": the brief's common ending already carries the
  rule, so they do not change.
- Document test: `OW`, `briefs.md` and `AWI` each contain the hand-edit rule.

### Success Criteria

#### Automated Verification

- [x] The document test was seen to fail on the old text, then passes
- [x] The three check commands pass, with `OW` below 20,000 bytes

#### Manual Verification

- [x] Every passage in the research's R1 table is done, except the text changes
      of `W3`, `W4` and `W11`
- [x] Every "status" in `steps` says which of the two statuses it means

---

## Phase 6: A Deferred Item's File Reaches Main

### Overview

A deferred item raises no pull request of its own, so its file would be lost
with its workspace. Before the item is marked deferred, a small pull request
lands the file.

### Changes Required

- `scheduling` "Deferring an item", between steps 4 and 5: "If the item's file,
  or its current text, is not on the default branch, land it first: dispatch
  'Landing a deferred item's file' (`briefs.md`), and wait until that pull
  request has merged. The item stays on hold." An interruption resumes at step
  4, so it finds this again.
- `briefs`, a new brief "Landing a deferred item's file". The subagent:
  1. makes a fresh workspace from the latest default branch, so that no
     unfinished work of the item can come along;
  2. brings in the item's file unchanged from the item workspace, and nothing
     else;
  3. raises a pull request with `/raise-pr`, which also describes it, from the
     branch `<tracker key>-work-item`. The brief gives that name in full,
     because `/raise-pr` otherwise reuses the branch `W1.1` named;
  4. records the number with `run_state.py set <run dir> items/<key>/deferral_pr
     <n>`, never in `pr`, which belongs to the item's own pull request.
- When that watch ends with failing checks, a refused merge or a base that
  moved, the coordinator dispatches the same brief again, with the pull
  request's number and the watch's last line, to repair it. It never uses
  `/land-pr repair` or `update` here: both end by setting the item `ready` at
  `L7`, and the run could then merge the item the user deferred.
- `recovery`, "Open obligations", `on_hold`: when the item has a `deferral_pr`,
  check or watch that pull request, and never raise a second one.
- The coordinator runs the watch on it as for the journal PR, under the same
  merge authority and required checks. When it merges, the deferral goes on at
  step 5. A journal entry names the pull request.
- An item that still has a draft ID runs `W1.1` first: no pull request is
  raised for a draft. The coordinator dispatches it directly, since the tick
  passes over a held item. While the tracker is unreachable the item stays on
  hold, and the run stays open. Once its tracker wait is released, the `held`
  line brings the coordinator back here.
- `glossary` "Deferral": the item's file is on the default branch before the
  item is `deferred`.

### Success Criteria

#### Automated Verification

- [x] The three check commands pass, with `OW` below 20,000 bytes

#### Manual Verification

- [x] Q3 is answered, and the text follows the answer (see "Decided")
- [x] The pull request cannot carry any file but the work item's and its own
      description
- [x] The text agrees with `L1`'s refusal of draft IDs

---

## Phase 7: The Skills That Change an Item's Text, Then the Search

### Overview

Names the skill for the last three kinds of change, then searches the finished
text as the item asks.

**Before starting:** PP-1115 has merged, and PP-1109's requirement and first
criterion agree with the answer to Q1. Check the two skills' text for the
operations' real names.

### Changes Required

#### 1. The mapping

- `steps` `W3` and `AWI` section 4, step 5: `/stress-test-work-item` itself
  applies the agreed changes to the item, whichever part of it they touch.
- `steps` `W4`: `/review-work-item` itself applies the fixes; the `ready`
  work-item status still goes through `/update-work-item`.
- `steps` `W11`: `/update-work-item` ticks each criterion the validation shows
  met, and sets the work-item status `done` only when all are met. The
  interim texts of Phases 4 and 5 go, with the clause that lets the hand-edit
  rule have exceptions.
- `steps` `W2`: after the split, `/update-work-item` moves the criterion that
  needs the wait from the parent to the follow-up, so that `W11` can close the
  parent.

#### 2. The full search, as the last step

Run over the five skills' Markdown files, at the head of the finished work:

```bash
grep -rniE --include='*.md' \
  -e 'finished|complete|split off|carried over|waits register|W13|draft-' \
  -e 'meta/work/|status|blocked|ready|done|mark|set|tick|close|sync|tracker' \
  -e 'update|edit|create|add|move|promote|criterion|decision|option' \
  -e 'trade-off|recommendation' \
  .claude/skills/orchestrate-work .claude/skills/advance-work-item \
  .claude/skills/land-pr .claude/skills/report-progress \
  .claude/skills/create-decision-journal
```

The terms match most paragraphs, and phrases that wrap over two lines escape
the search. So read all of the documents (about 2,000 lines) from start to end,
and use the search to confirm that no hit was passed over. For each paragraph,
ask whether it:

- (a) counts a run finished with an item neither settled nor deferred;
- (b) makes `W13` the only sync of an item with a draft ID;
- (c) states the decision protocol outside the glossary, `briefs.md` and
  `questions.md` (the journal's record of a decision is the known exception);
- (d) describes a change to a work item without naming the skill that makes it.

Fix every breach and read the changed files again. If a fix follows, the search
is run again, so that it is truly the last step. Record in the pull request's
description the commit that was read, the breaches found and the exceptions
left.

### Success Criteria

#### Automated Verification

- [ ] The three check commands pass, with `OW` below 20,000 bytes
- [ ] The bare `mise run` exits 0

#### Manual Verification

- [ ] Each acceptance criterion of PP-1109 is checked against the text, and the
      passage that meets it is noted for the validation
- [ ] The search finds no passage of the kinds (a) to (d) at the final commit
- [ ] PP-1098's gating text and `LP`'s `L3` are the same as on `main`

---

## Testing Strategy

### Script tests

Red-green-refactor, one behaviour at a time, in the files and with the names of
behaviour the suites already use. The tables in Phases 1 and 2 mark which tests
drive code and which only pin a rule.

### Old run-state files

An old file has no `work_item`, `added` or `deferred`. A field that may be
missing is read from the whole record, never by its own path. The untouched
existing
tests cover the tick and the report for such records. The two explicit cases
are "an item without a `work_item` is shown by its key" and the absence of the
`added:` and `deferred:` lines in the existing summaries, which compare whole
lists. No run has created an item yet, so no file holds a `created_as`.

### Document tests

Plain string checks in `test_documents.py`, only where they are cheap. They do
not replace reading. A wording test that starts to block good wording should be
removed, not worked around. This does not apply to the size budget.

### Manual testing

1. The fresh subagent's reading of the worked example (Phase 3).
2. Following three draft items and one follow-up through the text (Phases 2
   and 4).
3. The full search (Phase 7).

A live run is PP-1103's job. No phase starts an orchestration run or a headless
session.

## Performance Considerations

None for the scripts. The coordinator's context is the scarce resource: `OW`
stays below 20,000 bytes, and "Preparing a decision" costs one short subagent
where the coordinator would otherwise read several files.

## Migration Notes

No file needs a change. New fields are optional, and an old record keeps its
key, which is its work-item ID. A run that is open when the change lands is
resumed once with `/orchestrate-work resume <run-id>`. The restart rules then
repair the two states that the new tick treats differently: a `landed` item at a
step before landing, and an item `running` at `L7` that waits for the user's
merge. The same resume brings the record's fields up to date once (D58).

## References

- Work item: `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md`
- Research: `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`
- Dispatch and release: `.claude/skills/orchestrate-work/scripts/run_state.py:45-47`, `:157-181`, `:239-267`
- Report: `.claude/skills/report-progress/scripts/render_progress.py:21-32`, `:73-165`
- Import after `sys.path.insert`: `.claude/skills/explore-pr/scripts/build.py:40`
- Draft promotion and its refusals: `skills/work/sync-work-items/SKILL.md:749-783`
- Related items: PP-1087 (`L3`), PP-1093 (sync-record merge helper), PP-1098
  (skill script gate), PP-1102 (first version), PP-1103 (the trial)

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Keep "settled" and "closed for this run" as two definitions

- **Decided in**: plan
- **Status**: active
- **Alternatives**: add `deferred` to the settled statuses
- **Why**: a settled item releases its dependents, and a deferred one must
  not, though both close the item for the run.
- **Cost**: a caller has to choose the right one of two similar names.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def is_closed_for_this_run(`
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `dependency is None or dependency is base or is_settled(dependency)`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_deferred_item_does_not_release_its_dependants`

### D2: A dependent of a deferred item may still be prepared

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold every step of a dependent of a deferred item
- **Why**: preparation never waits for dependencies, and a prepared item is
  useful to the future run that takes the deferred one.
- **Cost**: preparation may be spent on an item that this run cannot finish.
- **Enforced at**: `.claude/skills/orchestrate-work/scripts/item_status.py` — `if item.get("next") in STEPS_NO_DEPENDENCY_HOLDS:`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_dependant_of_a_deferred_item_may_still_be_prepared`

### D3: A landed item runs only its post-landing steps

- **Decided in**: plan
- **Status**: active
- **Alternatives**: dispatch whatever `next` names, as before
- **Why**: after an interruption a landed item could be sent back to a step
  before its merge.
- **Cost**: a landed item whose `next` was not advanced waits until recovery
  repairs it, so `next` must be set before the status.
- **Enforced at**: `.claude/skills/orchestrate-work/scripts/item_status.py` — `return item["status"] == "landed" and item.get("next") in POST_LANDING_STEPS`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_landed_item_runs_nothing_but_its_post_landing_steps`

### D4: Hold an item by a field beside its status

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `held` run item status
- **Why**: a step that returns while the item is held sets its status, which
  would end a hold kept there.
- **Cost**: the coordinator must unset the field, or the item never moves;
  the `held` line at every tick is the reminder.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/run_state.py` — `if item.get("on_hold"):`
  - `.claude/skills/orchestrate-work/scripts/run_state.py` — `f"held {item_id} {item['on_hold']}"`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_an_item_on_hold_is_neither_dispatched_nor_watched`
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_each_item_on_hold_is_reported_even_without_budget`

### D5: Silence a deferred item's wait and keep it in the register

- **Decided in**: plan
- **Status**: active
- **Alternatives**: remove the wait when the item is deferred
- **Why**: the wait says what the item was left waiting for.
- **Cost**: the register of a finished run may still hold waits.
- **Enforced at**: `.claude/skills/orchestrate-work/scripts/run_state.py` — `if _waits_on_a_deferred_item(wait, items):`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_wait_on_a_deferred_item_is_silent`

### D6: Each step moves a stacked item off a merged base itself

- **Decided in**: plan
- **Status**: active
- **Alternatives**: update every stacked item when its base merges
- **Why**: that update ends with the item `ready` at `L7`, which would revive
  a deferred item and send one still being implemented to its watch.
- **Cost**: the rule stands in three documents, and no test can check it.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/run_state.py` — `def _stacked_on_a_merged_base(`
  - `.claude/skills/advance-work-item/SKILL.md` — `When the item's `stacked_on` names a merged base (read that item's record`
  - `.claude/skills/land-pr/SKILL.md` — `First, when the item's `stacked_on` names a merged base (read both records`

### D7: Never rebase an item that has itself merged

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: apply the stacking rule before `W13` and `W14` too, as the
  plan's wording would
- **Why**: a run from before this change never unset `stacked_on`, so a merged
  item could still name its merged base, and its branch would be rebased and
  pushed after its merge.
- **Cost**: such a record keeps a `stacked_on` that no longer means anything.
- **Enforced at**: `.claude/skills/advance-work-item/SKILL.md` — `unless the item itself has merged (`W13`, `W14`):`

### D8: The report imports the dispatch's definition from its own location

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a copy of the definition in each script
- **Why**: dispatch and the finished flow state must agree on what is closed,
  and two copies had already been kept by hand.
- **Cost**: `report-progress` no longer works without `orchestrate-work`
  beside it.
- **Enforced at**: `.claude/skills/report-progress/scripts/render_progress.py` — `from item_status import (`
- **Pinned by**: `.claude/skills/report-progress/tests/test_render_progress.py::test_the_report_and_the_dispatch_agree_on_what_is_closed`

### D9: List the preparation steps by name

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the step-number pattern, which already accepts `W1.1`
- **Why**: the pattern also accepts `W0` and `W2.7`, so a mistyped step would
  run before its dependencies.
- **Cost**: a new preparation step has to be added to the set and to
  `scheduling.md`.
- **Enforced at**: `.claude/skills/orchestrate-work/scripts/item_status.py` — `PREPARATION_STEPS = frozenset({"W1", "W1.1", "W2", "W3", "W4"})`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_step_outside_preparation_waits_for_dependencies`

### D10: Find an item by its record key or by its work-item ID

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept the record key only
- **Why**: the report shows only the work-item ID, so a dependency may be
  written with it; it would count as outside the run and release its dependent
  without a message.
- **Cost**: a draft ID also matches until the item takes its tracker key, so
  the documents have to forbid it.
- **Enforced at**: `.claude/skills/orchestrate-work/scripts/item_status.py` — `if str(item.get("work_item")) == key_or_work_item`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_dependency_named_by_its_work_item_holds_its_dependant`
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_base_named_by_its_work_item_releases_the_item_stacked_on_it`
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_wait_on_a_deferred_item_named_by_its_work_item_is_silent`

### D11: Show the work-item ID wherever the report names an item

- **Decided in**: plan
- **Status**: active
- **Alternatives**: show the record key beside the work-item ID
- **Why**: the user knows an item by its tracker key; `new-1` means nothing
  outside the run directory.
- **Cost**: the report does not say under which key an item's files are kept.
- **Enforced at**: `.claude/skills/report-progress/scripts/render_progress.py` — `return str(item.get("work_item") or key)`
- **Pinned by**:
  - `.claude/skills/report-progress/tests/test_render_progress.py::test_every_item_is_shown_by_its_work_item`
  - `.claude/skills/report-progress/tests/test_render_progress.py::test_the_board_shows_an_item_by_its_work_item`

### D12: Give an item one record key for the whole run

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rename the record when the draft takes its tracker key
- **Why**: dependencies, waits, events and run directory paths would all have
  to follow the rename, across an interruption too.
- **Cost**: an item has two names, and every document must say which it means.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/glossary.md` — `- **Record key** — the name of an item's record in the state file, written`
  - `.claude/skills/advance-work-item/SKILL.md` — `value. `{item}` is the item's record key, never its work-item ID: it names the`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_new_tracker_key_leaves_an_item_under_its_record_key`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_no_document_uses_a_retired_name_for_an_item`

### D13: Name the branch as the last act of the draft sync

- **Decided in**: plan
- **Status**: active
- **Alternatives**: name the branch when the workspace is made, and rename it
- **Why**: until the sync ends the only name is the draft ID, and nothing may
  be named after it.
- **Cost**: the creation and the promotion are commits without a branch, so
  only the item workspace holds them until the sync ends.
- **Enforced at**:
  - `.claude/skills/advance-work-item/reference/steps.md` — `Then, as the last act, name the branch at`
  - `.claude/skills/advance-work-item/SKILL.md` — `- When the item has a draft ID or no ID yet, name no branch: use a detached`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_draft_is_synced_between_its_creation_and_its_refinement`

### D14: Commit the tracker's sync record with the promotion

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the sync record out of the item's pull request
- **Why**: the work item assumes it, and leaving it out needs another route to
  the default branch, which is a separate item.
- **Cost**: parallel items conflict on the sync record's file.
- **Enforced at**: `.claude/skills/advance-work-item/reference/steps.md` — `promotion: the move of the file, the references it rewrote and the tracker's`

### D15: Let the draft sync mark a waiting item blocked

- **Decided in**: plan
- **Status**: active
- **Alternatives**: mark every follow-up `blocked` as soon as it is recorded
- **Why**: a blocked item is never dispatched, so it would never get its
  tracker key.
- **Cost**: the item is `ready` while its wait stands, so releasing a wait has
  to look at the item's step and status first.
- **Enforced at**:
  - `.claude/skills/advance-work-item/reference/steps.md` — `instead of `ready` when the waits register (`run_state.py get <run dir>`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `1. If its item is still at `W1.1` and the wait is not for the tracker, leave it`

### D16: Remove a released wait last

- **Decided in**: plan
- **Status**: active
- **Alternatives**: remove the wait first, then set its item `ready`
- **Why**: an interruption between the two would leave a blocked item with no
  wait to release it.
- **Cost**: an interrupted release is reported and done once more.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `Keep this order: after an interruption the tick reports the wait again. Never`

### D17: Refuse a pull request for an item with a draft ID

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let `L1` sync the draft itself
- **Why**: landing is the last place where a draft ID can be caught, and the
  sync belongs to one step only.
- **Cost**: a refused item goes back for one more step before it lands.
- **Enforced at**:
  - `.claude/skills/land-pr/SKILL.md` — `has none. If the ID starts `draft-`, raise no pull request. Return`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `**Sending a draft back to `W1.1`** is needed when `L1` refuses an item because`

### D18: Give the step brief a line for the step that follows

- **Decided in**: implementation
- **Status**: superseded by D55
- **Alternatives**: change the item's `steps` for the one repeated sync
- **Why**: a sync repeated after `L1` refused the item goes on at `W12`, which
  the step plan cannot say.
- **Cost**: one more optional line in the step brief.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `Step that follows: <only when it is not the next one in the step plan>`
  - `.claude/skills/advance-work-item/SKILL.md` — `(the step that follows, from the brief or else from the item's`

### D19: Restate the decision protocol where a subagent can see it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: define it in the glossary only and refer to it everywhere
- **Why**: a subagent sees only its brief, and writes its questions from the
  template.
- **Cost**: three texts must agree; the tests check that each names every part,
  not that the wording matches.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/glossary.md` — `How anyone in a run puts a decision to the user: in conversation, in a live`
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `Putting a decision to the user: never use a discrete-option prompt tool. Give`
  - `.claude/skills/advance-work-item/templates/questions.md` — `{Write for a user who runs several items at once and has not looked at this one`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_every_statement_of_the_decision_protocol_defines_each_part`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_only_a_definition_or_a_record_of_a_decision_lists_trade_offs`

### D20: Let the step that ends at a checkpoint pause its item

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the coordinator sets `paused` when the result arrives, as
  before
- **Why**: a compaction between the result and that change would let the next
  step start without the go-ahead; and only the subagent knows enough to write
  the target summary.
- **Cost**: the coordinator still needs a safeguard, for a subagent that forgot
  and for a step dispatched before this change.
- **Enforced at**:
  - `.claude/skills/advance-work-item/SKILL.md` — ``paused`, in place of `ready` or `blocked`, for a finished step with a`
  - `.claude/skills/orchestrate-work/reference/involvement-levels.md` — `- **When a checkpoint is due and the subagent did not pause the item**, the`

### D21: Ask for a pull request's approval once

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ask at every `watch` line
- **Why**: the item returns to its watch after the go-ahead and after each
  update, and the user would be asked again about a change already approved.
- **Cost**: a landing stage must judge whether it changed something the user
  has not seen.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/SKILL.md` — `1. **On `approval <key>`**, have the question prepared, with the links to the`
  - `.claude/skills/land-pr/SKILL.md` — `push a change it left. A rebase that needed no such change, or a new`

### D22: Have a subagent gather a target summary the coordinator lacks

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep each item's purpose on its record
- **Why**: the coordinator reads questions files and nothing longer, and a
  purpose alone does not supply what led to the decision or what it touches.
- **Cost**: one more short subagent for some of the coordinator's decisions.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `## Preparing a decision`
  - `.claude/skills/orchestrate-work/SKILL.md` — `hold every part the protocol asks for; otherwise dispatch "Preparing a decision"`

### D23: Let every landing stage ask for a missing approval

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only `prepare` asks, and the coordinator prepares the
  question after an `update` or a `repair`
- **Why**: the stage that changed the pull request knows what the user has not
  seen, so its question needs no second subagent.
- **Cost**: the brief of an `update` or a `repair` has to carry the checkpoint
  and the PR review choice too, as it already does.
- **Enforced at**: `.claude/skills/land-pr/SKILL.md` — ``prepare`, `update` and `repair` each end with this, and write `next` and`

### D24: Return an item to its step when a go-ahead brings changes

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave the case to the coordinator's judgement
- **Why**: the step has already set `next` to the one that follows, so a
  request for changes would otherwise start that step without them.
- **Cost**: the coordinator writes `next`, which a step otherwise sets itself.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/involvement-levels.md` — `asks for changes, it writes them to the answers file, sets `next` back to the`

### D25: Ask for how much a problem matters and how far each option reaches

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave both to "anything else that helps the user decide"
- **Why**: a reader given only a decision text understood the item, but
  missed how often the problem occurs, how big an option is and whether it
  touches other items.
- **Cost**: every question is a little longer.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/glossary.md` — `4. **Options**, each with its trade-offs, how big it is, and whether it reaches`
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `4. Options, each with its trade-offs, how big it is, and whether it reaches`
  - `.claude/skills/advance-work-item/templates/questions.md` — `reach: {how big it is, and whether it reaches beyond this item}.`

### D26: Journal an agreed item before recording it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: record the item first, then journal the decision
- **Why**: the agreement exists only in the conversation, so an interruption
  before the journal entry would lose it; a missing record can be rebuilt from
  the entry.
- **Cost**: recovery has to compare the journal with the records.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `1. Record the decision in the journal, before anything else, with the item's`

### D27: Hand over split-off items by a folder on the parent's record

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the step that splits the item writes the new records itself
- **Why**: a step writes only its own item's record, and the coordinator reads
  no step report, so it needs the folder and the questions file to be enough.
- **Cost**: the follow-up's trigger, unblocker and date must be in the
  questions file, or the coordinator cannot schedule it.
- **Enforced at**:
  - `.claude/skills/advance-work-item/reference/steps.md` — `record the folder with `run_state.py set <run dir> items/<key>/split_off`
  - `.claude/skills/orchestrate-work/SKILL.md` — `When the record holds `split_off`, add those items (`scheduling.md`) before you tick.`

### D28: Keep the path of an item's file on its record

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - derive the path from the parent's folder each time
  - recognise a split-off item by its work-item ID alone
- **Why**: a split-off item's ID changes at `W1.1` while the copy in the folder
  keeps its old name, so a second split of the same parent would record the
  first item twice; and after a compaction the coordinator still has to name the
  file in a brief.
- **Cost**: one more optional field on a record.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `branch, `item_file` holds its absolute path: name it in the item's briefs until`

### D29: Hold a proposed item in a field of its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**: use `needs_user`, as for any other question
- **Why**: the step's item moves on while the proposal waits, and its next step
  would overwrite `needs_user`.
- **Cost**: the progress report does not show an unanswered proposal; the
  coordinator asks at once, and again after an interruption.
- **Enforced at**:
  - `.claude/skills/advance-work-item/SKILL.md` — `never `needs_user`, which a later step would overwrite. The step's outcome and`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — ``items/<key>/proposals/<step>` only when the answer is in the journal and an`

### D30: Leave the deferral's own rule in the scheduling reference

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: say in the coordinator's tick list when to do nothing on a
  `held` line
- **Why**: the coordinator loads that list at every tick, and the condition
  matters only while a deferral is under way.
- **Cost**: the coordinator opens the reference at a `held` line.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/SKILL.md` — `- `held <key> <reason>` — an item held for a deferral: go on with it`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `**On a `held` line**, go on at step 4, unless one of these holds for an item of`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_coordinator_knows_the_line_for_an_item_on_hold`

### D31: Let neither a wait nor a watch hold a deferral up

- **Decided in**: implementation
- **Status**: superseded by D43
- **Alternatives**: do nothing on a `held` line while a wait for the item stands
  or its watch runs, as the plan's wording would
- **Why**: a deferred item keeps its external wait, so an interrupted deferral
  of a waiting follow-up would never go on; and a watch that survives a
  compaction has to be stopped, not waited for.
- **Cost**: a deferral that adds a wait or a watch of its own must except it by
  name.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `this deferral, or one waits for the user (its `needs_user` is set). A question`

### D32: Defer in repeatable steps behind a hold

- **Decided in**: plan
- **Status**: active
- **Alternatives**: set `deferred` as soon as the user says so
- **Why**: a running step or a watch would still overwrite the status or merge
  the pull request, and an interruption would leave dependents on a base that
  never lands.
- **Cost**: a deferral takes several writes, and the item stays open until the
  running step has returned.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `3. Hold the items: `run_state.py set <run dir> items/<key>/on_hold <reason>`.`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `8. Unset the deferred item's `on_hold`, unless its reason is `take-back`: then`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_deferral_names_the_command_that_records_it`

### D33: Give a merged item that cannot be cleaned up no next step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the user defer it like any other item
- **Why**: its change is on the default branch, so its dependents may go on; a
  deferral would hold them.
- **Cost**: such an item stays `landed`, and its workspace may stay behind.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `**An item whose change has merged is never deferred.** If its `W13` or `W14``

### D34: Let the follow-up's next step end its blocked work-item status

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the coordinator dispatches a subagent for the change when
  the wait ends, or asks for it in the brief
- **Why**: the step already works in the item's workspace, and the record and
  the item's own status say all it needs to know.
- **Cost**: the work-item status stays `blocked` until that step starts.
- **Enforced at**:
  - `.claude/skills/advance-work-item/SKILL.md` — `When the record has `added: true`, the item's work-item status is `blocked` and`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `then sets its work-item status `ready` through `/update-work-item`; its brief`

### D35: Record the user's choice to wait in the wait itself

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the journal entry alone
- **Why**: the coordinator does not read the journal at a tick, so it would ask
  the same question again; the report also shows this field.
- **Cost**: a field meant for the user's action also holds their decision.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — ``user_action`, and ask again only if the expected date passes.`

### D36: Let a parent land with the criterion its follow-up verifies unticked

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold the parent until the follow-up is done
- **Why**: the parent delivers the change and must be settled in the run, and no
  work-item skill moves a criterion to another item yet.
- **Cost**: the parent's work-item status is not `done` when it lands.
- **Enforced at**: `.claude/skills/advance-work-item/reference/steps.md` — `**W10 and W11 with a follow-up item.** A criterion that a follow-up item was`

### D37: Settle open obligations before a resumed run ticks

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on the tick, which prints a held item
- **Why**: the tick shows neither an unrecorded split, an unanswered proposal,
  nor a decision that is only in the journal, and each would be lost without a
  message.
- **Cost**: every resume, after a compaction too, reads all the records once.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `2. Settle what only the journal holds ("Open obligations", below).`
  - `.claude/skills/orchestrate-work/SKILL.md` — `settled or deferred by the user, and no obligation is open ("Open obligations",`

### D38: Hold the stacked items before the item they are stacked on

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: hold the item to defer first, as the plan's order has it
- **Why**: an interruption between the two would go on with the deferral while a
  stacked item is free, and it could land the deferred commits.
- **Cost**: the item to defer is held a few writes later; its journal entry
  covers the gap.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `through another, with the reason `unstacking`. Last the items to defer, with`

### D39: State the work-item rule in every brief, not only in the skills

- **Decided in**: plan
- **Status**: active
- **Alternatives**: state it once, in the coordinator's rules
- **Why**: a subagent sees neither the coordinator's rules nor, for a diagnosis
  or a wait check, any skill of the run. The common ending is the only text
  that every brief carries.
- **Cost**: three statements of one rule to keep the same.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `accelerator work-item skills. Never edit a work item's file by hand, except`
  - `.claude/skills/orchestrate-work/SKILL.md` — `accelerator work-item skills. Never edit a work item's file by hand, except`
  - `.claude/skills/advance-work-item/SKILL.md` — `accelerator work-item skills. Never edit a work item's file by hand, except`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_no_agent_in_a_run_may_edit_a_work_item_by_hand`

### D40: Forbid the edit of a work item's file wherever it is

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name the folder `meta/work/`, as the plan's wording does
- **Why**: the folder is configurable, and a split-off item's file waits in the
  run directory, where the rule must hold too.
- **Cost**: the rule needs a note that a copy or a move is not an edit.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/glossary.md` — `of them, wherever its file is. To copy or move the file unchanged is not an`

### D41: Let the closing step tick criteria by hand, and nothing else

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the criteria unticked until a skill can tick them
- **Why**: no work-item skill ticks a criterion yet, and the step would have no
  way to do its work.
- **Cost**: one exception to the rule, which all its statements must allow for.
- **Enforced at**: `.claude/skills/advance-work-item/reference/steps.md` — `nothing else: this is the one exception to the rule that only the work-item`

### D42: Sync only the landed item after its merge

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a sync of every item, which also brings in other changes
- **Why**: a sync without a target promotes every draft in the workspace, and
  moves the sync record's own timestamp, which then conflicts between branches.
- **Cost**: a change that someone made to another item in the tracker is not
  brought in.
- **Enforced at**: `.claude/skills/advance-work-item/reference/steps.md` — ``/sync-work-items --target <work_item>`, and never without the target: it would`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_final_sync_names_the_one_item_it_syncs`

### D43: Let only the landing of an item's own file hold its deferral up

- **Decided in**: implementation
- **Status**: superseded by D50
- **Supersedes**: D31
- **Alternatives**:
  - let no wait and no watch hold a deferral up, as before
  - let every wait and watch of the item hold it up
- **Why**: the deferral now waits for a pull request and, for a draft, for the
  tracker, so going on at each tick would dispatch the same work twice. The
  item's own external wait and the watch of its own pull request still must not
  hold it up, for the reasons D31 gives.
- **Cost**: a further wait or watch that a deferral may add must be named in this
  list too.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `- a wait stands for the tracker, or for the merge of its `deferral_pr`.`

### D44: Land a deferred item's file before the item is deferred

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - rely on a later sync, which pulls the tracker's issue into a new file
  - put the file in the journal's pull request
- **Why**: a deferred item raises no pull request of its own, so its file would
  be lost with its workspace, and the tracker does not hold every field.
- **Cost**: one small pull request for each deferred item, and dependents that
  stay in the run are held until it has merged. The tracker's sync record does
  not come along, so a later sync may first report such an item as changed on
  both sides.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `5. Land the item's file on the default branch (below), and go on only when it is`
- **Pinned by**: `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_deferral_writes_in_the_order_that_survives_an_interruption`

### D45: Hold the deferral's pull request in a field of its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**: use `pr`, and land it through `/land-pr`
- **Why**: `/land-pr` ends by setting the item `ready` for its watch, so the run
  could merge the item the user deferred; and an item may already have a pull
  request of its own.
- **Cost**: a second brief that raises and repairs a pull request, and a field
  that the progress report does not show.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/briefs.md` — `5. Record the number with <run_state.py> set <run dir> items/<key>/deferral_pr`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `watch's last line. Never use `/land-pr update` or `repair` here: both set the`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_deferred_items_file_is_landed_under_a_field_of_its_own`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_resumed_deferral_looks_for_the_pull_request_it_already_has`

### D46: Land the file as it was before its criteria were closed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - land the current text, whatever step the item has reached
  - reset the ticks and the status through a work-item skill
- **Why**: an item can be deferred after its criteria are ticked and its status
  is `done`, but before its change has merged. That text would tell the default
  branch that the work is delivered.
- **Cost**: the item's own branch then holds a later version of the file, which
  meets the landed one when the item is taken back.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/briefs.md` — `next step is W11 or later, update and repair included, take the file as it`

### D47: Finish a deferral under way before the item is taken back

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: stop the deferral and close its pull request
- **Why**: landing the file takes as long as a merge, so the user can change
  their mind meanwhile. A pull request left without the hold would be forgotten
  after a compaction, and the file does no harm on the default branch.
- **Cost**: the item waits for that merge before it continues.
- **Enforced at**: `.claude/skills/orchestrate-work/reference/scheduling.md` — `3. Finish the deferral: go on at its step 4. What the user decided about the`

### D48: Name a landing stage in `next`, and withdraw the approval before a change

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: fix this finding first:
  after any interruption, no code that the user has not approved may merge.
- **Alternatives**: a field of its own for a stage in progress; unset the
  approval when the stage ends, as before
- **Why**: with `next` left at `L7`, a restart took an interrupted repair for a
  watch, and could merge it under an approval given for earlier code. `next`
  already says what a running item does, so no new field is needed.
- **Cost**: `next` can hold a value that is not a step of the pipeline, and the
  user is asked again when a change planned after the approval turns out not to
  be needed.
- **Enforced at**:
  - `.claude/skills/land-pr/SKILL.md` — ``items/{item}/approved` before you change the item's own code or documents, not`
  - `.claude/skills/orchestrate-work/reference/glossary.md` — ``update` or `repair`, which brings a raised pull request back to `L7`. While`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_recovery.py::test_an_interrupted_landing_stage_gets_an_agent_and_no_watch`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_repair_withdraws_the_approval_before_it_changes_anything`

### D49: Let the tick ask for a missing approval

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: where a rule can live in
  `run_state.py` with a test, prefer the script to prose that an agent must
  follow.
- **Alternatives**: leave the check to the coordinator before each watch
- **Why**: every way back to the watch goes through the tick, so one tested
  check covers them all. A run with no recorded level counts as one that needs
  the approval.
- **Cost**: one more line of the tick, and the tick reads the involvement level.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def awaits_approval(`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_an_unapproved_pull_request_is_put_to_the_user_before_its_watch`

### D50: Let only a question about the deferral itself hold it up

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Supersedes**: D43
- **2026-12-30 07:58 UTC, the coordinator decided**: narrow the list of what
  holds a deferral up, with an entry that supersedes D43.
- **Alternatives**: let any open question of a held item hold it up, as before
- **Why**: a held item's own question is acted on when the hold ends, so waiting
  for it could stop the deferral for good. A question of the coordinator's own
  about the deferral, or of a step the deferral needs, still holds it up, as do
  the watch and the waits D43 names.
- **Cost**: the coordinator has to tell a question about the deferral from any
  other.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `a question about the deferral is open on it: an `open_decision` about the`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_only_a_question_about_the_deferral_holds_it_up`

### D51: Keep a take-back on the record as a reason for the hold

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Alternatives**: a field of its own; the journal entry alone, as before
- **Why**: a deferral can wait hours for a merge, and a take-back that only the
  journal held was lost in that time. The hold is already printed at every tick
  and ends last.
- **Cost**: a third reason for a hold, and a deferred item that is on hold still
  counts as open.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `2. Set the item's `on_hold` to `take-back`. The tick prints it as a `held` line,`
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `- For an item taken back there and here still `deferred`, or on hold for`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_take_back_is_on_the_record_until_the_item_has_its_status_back`
  - `.claude/skills/report-progress/tests/test_render_progress.py::test_a_closed_item_on_hold_keeps_the_run_open`

### D52: Give the coordinator's own question a field of its own

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: the coordinator's own
  question gets its own place on the record, so that a step cannot overwrite it.
- **Alternatives**: share `needs_user` with the step, as before
- **Why**: a step that returned with a question overwrote the coordinator's, and
  an answer to one hid the other.
- **Cost**: two places can hold an open question about one item. The report
  shows both.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/glossary.md` — `- **Open decision** — a question of the coordinator's own that waits for the`
  - `.claude/skills/orchestrate-work/SKILL.md` — ``open_decision` (glossary) before you ask it. Write it yourself only when you`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_recovery.py::test_the_coordinators_own_question_is_asked_whatever_the_item_does`
  - `.claude/skills/report-progress/tests/test_render_progress.py::test_both_questions_about_an_item_are_shown`

### D53: Put the records right by script after an interruption

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Alternatives**: keep the restart rules as a list that the coordinator
  follows
- **Why**: the rules depend only on the record, and several findings came from a
  status that no rule covered. A script covers every status, and its tests show
  it.
- **Cost**: a new `run_state.py recover` command, which "What We're NOT Doing"
  had left out, and a module to go with it. What needs judgement is still prose.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/recovery.py` — `def recovery_of(`
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `3. Run `run_state.py recover <run dir> --as coordinator`, with `--live <key>``
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_recovery.py::test_an_interrupted_watch_goes_back_through_the_approval`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_recovery_rules_name_each_line_a_recovery_prints`

### D54: Change what belongs together in one write

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Alternatives**: order the writes and repeat them after an interruption
- **Why**: a go-ahead cut in two left an item with neither a question nor a way
  on, and a step cut between its next step and its status skipped a checkpoint.
- **Cost**: a new `run_state.py continue` command, and `set` and `unset` that
  take several paths.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/run_state.py` — `def continue_item(`
  - `.claude/skills/advance-work-item/SKILL.md` — `be dispatched from then on. Write `next` and `status` last and in one`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_an_answered_item_continues_in_one_write`
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_several_values_are_set_in_one_write`

### D55: Keep the step that follows a repeated draft sync on the record

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Supersedes**: D18
- **Alternatives**: name it in the brief only, as before
- **Why**: the brief is written when the step is dispatched, which a full budget
  or a compaction can delay, and nothing else said where the item goes on.
- **Cost**: one more optional field, `after_sync`.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `set the item's `after_sync` to its `next` (`W12` after `L1`), its `next` to`
  - `.claude/skills/advance-work-item/reference/steps.md` — `4. When you record the result, the next step is the record's `after_sync` when`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_repeated_draft_sync_goes_on_at_the_step_on_the_record`

### D56: Ask again for a go-ahead that a deferral cut short

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Alternatives**: record the status the item had before its deferral
- **Why**: the open question stays on the record, and whether a checkpoint is
  due follows from the level and the next step, so nothing more has to be kept.
- **Cost**: the user can be asked for a go-ahead that they gave just before the
  deferral.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `- the user's go-ahead is due before its `next`: `paused`. It is due before`

### D57: Decide about agreed split-off items together with their parent

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: agreed split-off items
  without a record are put to the user in the same decision as the parent's
  deferral.
- **Alternatives**: ask about each once the split has recorded it
- **Why**: an item the user agreed to has no record while the split still runs,
  so a deferral of the parent would strand it. The third criterion of the item
  asks that only the user defers an added item, which this keeps.
- **Cost**: the decision about the parent is longer.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `it that the user has agreed to and that have no record yet. The user defers`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_documents_and_the_scripts_agree_on_the_steps_a_deferral_needs`

### D58: Bring an open run up to date with one instruction at its resume

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: a run opened before the
  change needs one stated instruction at `resume`, not new code.
- **Alternatives**: read a missing `work_item` in the scripts and the briefs
- **Why**: no such run exists in this repository, so code for it would never
  run.
- **Cost**: a run opened before the change has to be resumed once before it
  ticks.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `1. **In a run opened under an earlier version of these skills**, once: set`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_an_older_run_records_the_work_item_of_each_existing_item`

### D59: Never take an approval from an earlier record

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **Alternatives**: look for it in the journal, as for any other answer
- **Why**: after a repair the journal still holds the approval of the version
  before it, and an unstacked branch is not the one the user approved.
- **Cost**: an interruption between the user's approval and its record means
  that they are asked twice.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `take the approval of a pull request from an earlier record: always ask for`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `so an approval given before it does not count: ask for it again.`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_recovery_never_takes_an_approval_from_an_earlier_record`
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_an_approval_given_during_an_unstacking_is_asked_for_again`

### D60: Leave a merge that was already requested to the host

- **Decided in**: the response to the review of PR #380
- **Status**: active
- **2026-12-30 07:58 UTC, the coordinator decided**: this finding gets a reply
  only.
- **Alternatives**: wait, after the watch is stopped, until the pull request has
  left the merge queue
- **Why**: this repository has no merge queue, so a requested merge either
  happens at once or is refused.
- **Cost**: a repository with a merge queue needs this rule before it uses the
  skills.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `- If its own pull request has merged after all, it is landed, not deferred.`

### D61: Let the watch itself read the record before it merges

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: tell the coordinator to stop the watch in each case that
  ends the merge; have the tick print a line to stop it
- **Why**: a demand for approval, a hold and a repair can all arrive while a
  watch runs, and each review found one more case that no document named. The
  merge is one line of code, so one check before it covers every case, with no
  time between the user's word and its effect.
- **Cost**: `watch_pr.py` reads the run's record, has a new option `--run` and a
  new exit status 8, and refuses to merge for a run that records no merge
  authority.
- **Enforced at**:
  - `.claude/skills/land-pr/scripts/watch_pr.py` — `def what_withholds_the_merge(`
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def what_ends_the_watch(`
- **Pinned by**:
  - `.claude/skills/land-pr/tests/test_watch_pr.py::test_a_change_of_the_record_ends_a_running_watch_at_its_next_poll`
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_a_running_watch_ends_as_soon_as_the_merge_must_wait`

### D62: Let an open decision about an item keep its pull request from merging

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: hold an item as soon as the user asks to defer it, before
  its dependents are discussed
- **Why**: the coordinator records its question before it asks, so the field is
  set at the right moment already. It covers every decision about the item, not
  only a deferral, and the order of the holds (D38) stays as it is.
- **Cost**: a question that has nothing to do with the merge holds it up too.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def waits_for_a_decision_before_its_watch(`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `**When the user asks to defer an item**, set its `open_decision` before you do`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_an_open_decision_keeps_its_pull_request_from_the_watch`
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_no_watch_starts_while_the_merge_must_wait`

### D63: Hold the request to merge in its wait alone

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: keep the open decision as well, and end both when the wait
  is released
- **Why**: the user answers this question by merging, which the wait sees and an
  open decision does not. With one record there is nothing left to outlive the
  other. It narrows D52, which still holds for every other question.
- **Cost**: the coordinator must remove the wait when the user answers in
  another way.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/SKILL.md` — `The wait records this question: set no `open_decision`. On any answer but the merge, remove the wait first.`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_the_request_to_merge_is_held_by_its_wait_alone`

### D64: Resume an interrupted step whatever waits stand

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: make an exception for `update` and `repair` only
- **Why**: a running item with a wait was once the trace of a draft sync cut off
  between its next step and its status. A step now writes both at once (D54), so
  a running item is always one whose step was under way. The rule for the old
  trace is removed, and an interrupted watch always goes back to `ready`.
- **Cost**: none known.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/recovery.py` — `def _correction(item: dict[str, object]) -> tuple[str, str] | None:`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_recovery.py::test_an_interrupted_step_gets_an_agent_beside_a_wait`
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_a_step_that_was_running_at_a_restart_is_never_dropped`

### D65: Name an item that nothing moves

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: name each way to such a state in the documents
- **Why**: an item taken back without its base stopped in silence while the
  report said `moving`. One line of the tick covers that way and those not yet
  thought of. An item stacked on a deferred one is never released, even when its
  dependencies no longer name that one.
- **Cost**: one more line of the tick, and one more word in the report. The line
  returns at each tick while an agent diagnoses a failed step or prepares the
  question, and the coordinator passes over it.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def is_stuck(`
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `## An item that nothing moves`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_an_item_that_nothing_moves_is_reported`
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_between_restarts_no_item_stops_without_a_line`

### D66: Write the step and `running` together at every dispatch

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: a rule for `update` and `repair` only
- **Why**: a landing stage that the tick asks for does not follow a watch, so the
  rule that stood there missed it. One command for every dispatch has no such
  exception. It carries out D48.
- **Cost**: for most steps the command repeats what `next` holds already.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/SKILL.md` — `in one write: `run_state.py set {run dir} items/<key>/next <step>`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_every_dispatch_names_its_step_and_marks_its_item_in_one_write`

### D67: Never let a go-ahead hold a deferral up

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: go by the step that asked, as D50 could be read
- **Why**: a go-ahead lets the next step start, and a deferral has already
  answered that. The scripts read the status, so the documents now do too. It
  makes D50 more exact.
- **Cost**: none known.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def is_overtaken_by_its_deferral(`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_recovery.py::test_a_go_ahead_never_holds_a_deferral_up`

### D68: Test the rules of the record over every record

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **2026-12-30 08:40 UTC, the coordinator decided**: state what must always hold,
  fix the faults through that, and turn the reviewer's sweep into a test.
- **Alternatives**: one test for each state that a review names
- **Why**: two rounds of fixes to single states each left new gaps. A test over
  the combinations finds the state that nobody named. It found one at once: an
  item stacked on another but not listed as dependent on it could be watched
  before its base merged.
- **Cost**: the test states each rule a second time, in its own words, and runs
  for some seconds.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/contributing.md` — `- **What must hold for every record is tested over every record.**`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_after_a_restart_every_open_item_has_something_that_moves_it`

### D69: Let the report ask the tick's own question about what can start

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: count every `ready` item as work in hand, as before
- **Why**: the report said `slow` when the only running lane waited for the user,
  and `finished` while a landed item still had its sync to run. The report and
  the tick now use one function, and a test compares them over every record.
- **Cost**: a run with one lane is `halted`, not `slow`, while its first item
  waits. That is what the glossary says.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `def is_released(`
  - `.claude/skills/report-progress/scripts/render_progress.py` — `def _is_in_hand(item: dict, run: Run) -> bool:`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_the_report_is_halted_exactly_when_nothing_runs_or_can_start`

### D70: Let a landed item finish whatever became of its dependencies

- **Decided in**: the response to the second review of PR #380
- **Status**: active
- **Alternatives**: hold `W13` and `W14` like any other step, as before
- **Why**: the user can merge a pull request before its dependency has landed.
  Its sync and clean-up then never ran, and nothing said so.
- **Cost**: none known.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/scripts/item_status.py` — `STEPS_NO_DEPENDENCY_HOLDS = PREPARATION_STEPS | POST_LANDING_STEPS`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_run_state.py::test_a_landed_item_goes_on_whatever_became_of_its_dependency`

### D71: Take back an item whose deferral is dropped late

- **Decided in**: the response to the third review of PR #380
- **Status**: active
- **Alternatives**: unset every hold that the deferral set, the item's own last
- **Why**: only the item's own hold was unset. Each item stacked on it stayed on
  hold as `unstacking`, was moved off its branch, and could merge before it.
  Unsetting every hold needs rules of its own for a pull request that already
  lands the file, for a step that the deferral overtook and for an item held
  for two deferrals. "Taking a deferred item back" already covers these.
- **Cost**: the item's file is landed and its dependents are unstacked, although
  the item stays in the run. The user is asked once which dependents still
  depend on it.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/scheduling.md` — `deferral before step 3 has set any hold, unset it. Later than that, take the`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_a_deferral_dropped_after_its_first_hold_is_taken_back`
  - `.claude/skills/orchestrate-work/tests/test_record_invariants.py::test_a_dependent_is_never_watched_beside_an_item_taken_back`

### D72: End every agent and watch before a hand-over

- **Decided in**: the response to the third review of PR #380
- **Status**: active
- **Alternatives**: hand over with work still running, and have the new session
  find it by the agent ids; refuse the claim of a run with a running item
- **Why**: the new session cannot see the old one's background work, so it gave
  such an item a second agent. No script can tell a lost agent from one that
  still works, and a claim after a crash finds items `running` rightly.
- **Cost**: a hand-over waits for the running steps, or stops them and has them
  resumed.
- **Enforced at**:
  - `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md` — `4. Check that no subagent or watch of this session still runs. Then tell the`
- **Pinned by**:
  - `.claude/skills/orchestrate-work/tests/test_documents.py::test_no_agent_or_watch_of_a_session_outlives_its_hand_over`
